"""The creator: turns one edition into a puzzle, using its current policy."""
from __future__ import annotations

import logging
import random
from dataclasses import dataclass, replace

import numpy as np
from pydantic import BaseModel

from ..config import CreatorConfig
from ..learning.policy import LEVELS, Policy, Scorer, Traits
from ..llm.base import LLMClient, LLMError
from ..player.personas import PERSONAS
from ..schemas import WORDS, Article, Candidate, Puzzle, Source, Word, tokens
from .candidate_extraction import extract
from .grid_builder import Layout, fill, number
from .validator import PuzzleInvalid, validate

log = logging.getLogger(__name__)


class PuzzleGenerationError(RuntimeError):
    pass


class Verdict(BaseModel):
    id: str
    good_answer: bool
    supported: bool
    specific: bool
    reason: str


class Verdicts(BaseModel):
    verdicts: list[Verdict]


REVIEW = """You check clues for a news crossword before it is printed.
For each item in INPUT_JSON you get an answer, its clue and the article it came from.
- good_answer: false if the answer is not a noun or name, or is one half of a name or phrase that is not
  used alone (BOXING from Boxing Day), or is incidental to the story.
- supported: true only if everything the clue says is stated in the article AND the clue describes the
  answer itself (not some other person or thing in the story).
- specific: true only if someone who read the article would settle on this answer rather than many others.
  false if the clue has no concrete detail of the story, so that it would fit many other stories
  ("Player who scored a goal"), if it talks about the article or headline instead of the event, or if it reads as nonsense or does not fit the answer grammatically.
- reason: at most 12 words.
Judge every item on its own and be strict: a rejected clue is simply replaced."""


@dataclass
class Draft:
    puzzle: Puzzle              # plays is empty
    traits: dict[str, Traits]   # by word id
    expected: dict[str, float]  # predicted words solved, by persona
    target_chance: float
    stats: dict


@dataclass
class _Scored:
    value: float
    layout: Layout
    levels: dict[str, int]


class CreatorAgent:
    def __init__(self, llm: LLMClient, cfg: CreatorConfig, seed: int):
        self.llm, self.cfg, self.seed = llm, cfg, seed

    def create(self, puzzle_id: str, edition: list[Article], policy: Policy,
               avoid: set[str] = frozenset()) -> Draft:
        """avoid: answers used in earlier puzzles."""
        day = edition[0].published_date.isoformat()
        found, rejected = extract(edition, policy.brief.headline_share, self.llm, self.cfg)
        pool = {c.answer: c for c in found if c.answer not in avoid}
        if len(pool) < WORDS:
            raise PuzzleGenerationError(f"{day}: only {len(pool)} verified candidates, need {WORDS} "
                                        f"(rejected: {rejected})")
        traits = trait_table(pool, edition)
        rng = random.Random(f"{self.seed}-{puzzle_id}-{day}")
        articles = {a.id: a for a in edition}
        sent_back = []
        approved: set[tuple[str, str]] = set()      # (answer, clue) pairs the reviewer has passed
        for attempt in range(1, self.cfg.review_attempts + 1):
            best = None
            for per_article in (self.cfg.max_words_per_article, self.cfg.max_words_per_article + 1):
                best = best or self._search(pool, traits, policy, rng, {a for a, _ in approved}, per_article)
            if best is None:
                raise PuzzleGenerationError(f"{day}: no valid 9x9 layout of {WORDS} connected words from "
                                            f"{len(pool)} candidates")
            puzzle, by_id = assemble(puzzle_id, day, best, pool, traits, articles)
            try:
                validate(puzzle, edition)   # independent check, shares no code with the builder
            except PuzzleInvalid as exc:
                log.error("rejected an invalid puzzle: %s", exc)
                sent_back.append({"answer": None, "clue": None, "reason": f"invalid: {exc}"})
                continue
            todo = [w for w in puzzle.words if (w.answer, w.clue) not in approved]
            bad = self._review(todo, articles) if todo else {}
            approved |= {(w.answer, w.clue) for w in todo if w.id not in bad}
            if not bad:
                value, expected = Scorer(policy).evaluate(
                    np.array([Scorer(policy).logits(t) for t in by_id.values()]))
                return Draft(puzzle, by_id, dict(zip((p.name for p in PERSONAS), expected.round(2).tolist())), value,
                             {"candidates": len(pool), "rejected_candidates": rejected,
                              "clues_sent_back": sent_back, "review_attempts": attempt})
            for word_id, verdict in bad.items():
                word = next(w for w in puzzle.words if w.id == word_id)
                sent_back.append({"answer": word.answer, "clue": word.clue, "reason": verdict.reason})
                clues = list(pool[word.answer].clues)
                clues[clues.index(word.clue)] = None
                if verdict.good_answer and any(clues):
                    pool[word.answer] = pool[word.answer].model_copy(update={"clues": clues})
                else:
                    del pool[word.answer]
        raise PuzzleGenerationError(f"{day}: clue review still failing after {attempt} attempts: {sent_back}")

    def _review(self, words: list[Word], articles: dict[str, Article]) -> dict[str, Verdict]:
        by_url = {a.url: a for a in articles.values()}
        reply = self.llm.complete(REVIEW, {"task": "review", "items": [
            {"id": w.id, "answer": w.answer, "clue": w.clue, "title": w.source.title,
             "text": by_url[w.source.url].text} for w in words]}, Verdicts)
        ours = {w.id for w in words}
        verdicts = {v.id: v for v in reply.verdicts if v.id in ours}
        missing = [w for w in words if w.id not in verdicts]
        if len(missing) == len(words):
            raise LLMError(f"clue reviewer skipped {[w.id for w in missing]}")
        if missing:     # ask again about just those; an unreviewed clue is never printed
            log.warning("clue reviewer skipped %s, asking again", [w.id for w in missing])
        bad = {i: v for i, v in verdicts.items() if not (v.good_answer and v.supported and v.specific)}
        return {**bad, **self._review(missing, articles)} if missing else bad

    # --- grid search -------------------------------------------------------------------------

    def _search(self, pool, traits, policy: Policy, rng: random.Random,
                approved: set[str] = frozenset(), per_article: int = 1) -> _Scored | None:
        scorer = Scorer(policy)
        groups = {a: c.article_id for a, c in pool.items()}
        # Words that already passed review are favoured, so repeated reviews converge.
        weights = {a: plan_weight(traits[a], policy) * (3 if a in approved else 1) for a in pool}
        cache: dict[tuple[str, int, float], np.ndarray] = {}

        clue_words = {a: [set(tokens(c)) if c else None for c in pool[a].clues] for a in pool}

        def usable(a: str, answers: list[str]) -> list[int]:
            """Clue levels that exist and do not mention another answer of the same puzzle."""
            return [i for i, words in enumerate(clue_words[a]) if words is not None and not words & set(answers)]

        def rate(layout: Layout) -> _Scored | None:
            answers = [p.answer for p in layout.placed]
            topics = {pool[a].topic for a in answers}
            if not {p.reads for p in PERSONAS} <= topics:
                return None         # every fan gets at least one word from their own pages
            options = {a: usable(a, answers) for a in answers}
            if not all(options.values()):
                return None
            crossed = layout.crossed_share()

            def logits(a, level):
                key = (a, level, crossed[a])
                if key not in cache:
                    cache[key] = scorer.logits(replace(traits[a], level=level, crossed=crossed[a]))
                return cache[key]

            levels = {a: min(options[a], key=lambda i: abs(i - policy.brief.clue_level)) for a in answers}

            def value():
                v, _ = scorer.evaluate(np.array([logits(a, levels[a]) for a in answers]))
                return v

            best = value()
            return _Scored(best + quality(answers, pool, levels, crossed), layout, levels)

        def tune(s: _Scored) -> _Scored:
            """Try the other clue levels, one word at a time."""
            answers, crossed = [p.answer for p in s.layout.placed], s.layout.crossed_share()
            rows = {a: {i: scorer.logits(replace(traits[a], level=i, crossed=crossed[a]))
                        for i in usable(a, answers)} for a in answers}
            levels, best = dict(s.levels), s.value
            for a in answers:
                for i in rows[a]:
                    trial = {**levels, a: i}
                    v = scorer.evaluate(np.array([rows[x][trial[x]] for x in answers]))[0]
                    v += quality(answers, pool, trial, crossed)
                    if v > best + 1e-9:
                        best, levels = v, trial
            return _Scored(best, s.layout, levels)

        top: list[_Scored] = []
        built = 0
        for _ in range(self.cfg.layouts * 5):       # bounded: many tries get stuck
            if built >= self.cfg.layouts:
                break
            layout = fill(Layout(), weights, groups, rng, per_article)
            if layout is None:
                continue
            built += 1
            scored = rate(layout)
            if scored:
                top = sorted(top + [scored], key=lambda s: -s.value)[:12]
        if not top:
            log.warning("no usable layout with %d word(s) per article from %d candidates", per_article, len(pool))
            return None
        for _ in range(self.cfg.refine_steps):      # take out one to three words and refill
            base = rng.choice(top)
            drop = set(rng.sample([p.answer for p in base.layout.placed], rng.randint(1, 3)))
            partial = base.layout.without(drop)
            layout = partial and fill(partial, weights, groups, rng, per_article)
            scored = rate(layout) if layout else None
            if scored and all(scored.layout.letters != t.layout.letters for t in top):
                top = sorted(top + [scored], key=lambda s: -s.value)[:12]
        log.info("grid search: %d valid layouts, best value %.3f", built, top[0].value)
        return max((tune(s) for s in top[:5]), key=lambda s: s.value)


def trait_table(pool: dict[str, Candidate], edition: list[Article]) -> dict[str, Traits]:
    headline = {t for a in edition for t in tokens(a.title)}
    read = {p.name: {t for a in edition if a.category == p.reads for t in tokens(f"{a.title} {a.text}")}
            for p in PERSONAS}
    return {ans: Traits(topic=c.topic, readers=frozenset(n for n, seen in read.items() if ans in seen),
                        in_headline=ans in headline, familiarity=c.familiarity, length=len(ans))
            for ans, c in pool.items()}


def plan_weight(t: Traits, policy: Policy) -> float:
    """Sampling weight that steers the grid search towards the policy's plan."""
    b = policy.brief
    wanted = b.headline_words / 3 if t.in_headline else b.body_words.get(t.topic, 0)
    return (0.25 + wanted) * (0.6 + 0.2 * t.familiarity)


def quality(answers, pool, levels, crossed) -> float:
    """Small bonus for what makes a puzzle pleasant; too small to outweigh real difficulty differences."""
    topics = [pool[a].topic for a in answers]
    variety = len(set(topics)) / 4 - max(topics.count(t) for t in set(topics)) / WORDS
    known = sum(pool[a].familiarity for a in answers) / (5 * WORDS)
    return 0.03 * variety + 0.05 * known + 0.05 * sum(crossed.values()) / WORDS


def assemble(puzzle_id, day, s: _Scored, pool, traits, articles) -> tuple[Puzzle, dict[str, Traits]]:
    words, by_id, crossed = [], {}, s.layout.crossed_share()
    for word_id, p in number(s.layout):
        c, level = pool[p.answer], s.levels[p.answer]
        a = articles[c.article_id]
        words.append(Word(id=word_id, direction="down" if p.down else "across", row=p.row + 1, col=p.col + 1,
                          answer=p.answer, clue=c.clues[level], topic=c.topic,
                          source=Source(title=a.title, url=a.url, published_date=a.published_date.isoformat())))
        by_id[word_id] = replace(traits[p.answer], level=level, crossed=crossed[p.answer])
    return Puzzle(puzzle_id=puzzle_id, news_date=day, grid=s.layout.rows(), words=words, plays=[]), by_id


__all__ = ["CreatorAgent", "Draft", "LEVELS", "PuzzleGenerationError", "PuzzleInvalid"]
