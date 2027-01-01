"""News understanding: the LLM proposes answers, evidence and clues; code decides what to keep.

Entities, answers, evidence and clues come from one call per batch of articles, because they need the
same reading and separate calls would resend the same text. Nothing the model says is trusted: see check().
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel

from ..config import CreatorConfig
from ..llm.base import LLMClient, LLMError
from ..schemas import Article, Candidate, tokens
from .validator import leaks

log = logging.getLogger(__name__)

SYSTEM = """You write entries for a daily news crossword.
For every article in INPUT_JSON, propose entries: single-word answers with clues.

Answer rules:
- One word, 3 to 9 letters, A-Z only, copied exactly as it appears in the article (title or text).
- Central to the story and recognisable: a person's surname, team, place, company, product, work or
  key term. Nouns and names only. Never filler such as SAID, YEAR, PEOPLE, and never one half of a fixed
  name or phrase: not BOXING from Boxing Day, WORLD from World Championship or BEST from a best-of list.
- `from_title` entries use a word that is in the title. `from_text` entries use a word that is in the
  text but NOT in the title. Aim for the requested count of each for every article and never exceed
  it. Return fewer, even none, rather than an incidental word such as REASON, SPOILERS or CONTROL.

Clue rules:
- Every fact in a clue must be stated in that article. Add nothing from your own knowledge.
- Never use the answer, part of it, or a word from the same family.
- At most 14 words. A phrase, not a question. It must point to one answer, not hundreds.
- Every clue, the oblique one too, carries at least one concrete detail of the story: a name, number,
  place, title or distinctive event. "Player who scored a goal" or "Aide who offered a choice" is useless.
- Clue the event, never the newspaper: do not mention the article, headline, title, guide or list.
- The clue describes the answer itself and fits it grammatically: a person's clue describes a person,
  a place's clue a place.
- Write three clues for each answer, all accurate:
  direct: names the story plainly and includes its most identifying detail.
  standard: identifies the answer by what happened, with fewer names.
  oblique: a playful, sideways hint from a secondary but distinctive detail of the same story.
  For MEDAL in a story about sprinter Ana Cole, 17, winning her first in Lima:
  direct "Ana Cole, 17, won her first one in the Lima sprint"; standard "A teenage sprinter's first
  prize"; oblique "New item around a 17-year-old's neck".

Also give for each entry:
- evidence: one sentence or clause copied word for word from the article that contains the answer and
  supports the clues.
- kind: person, organisation, place, team, product, work, event or term.
- familiarity: 1 (only specialists know the word) to 5 (everybody knows it)."""


class Entry(BaseModel):
    article_id: str
    answer: str
    kind: Literal["person", "organisation", "place", "team", "product", "work", "event", "term"]
    familiarity: int
    evidence: str
    direct: str
    standard: str
    oblique: str


class Entries(BaseModel):
    entries: list[Entry]


STOPWORDS = set("""THE AND FOR THAT THIS WITH FROM HAVE HAS HAD WAS WERE WILL WOULD SAID SAYS YEAR YEARS PEOPLE
AFTER BEFORE ABOUT THEIR THERE THEY THEM WHEN WHAT WHICH WHO WHILE ALSO MORE MOST OVER INTO THAN THEN ONE TWO THREE
FIRST LAST NEW NOT BUT HIS HER HERS ITS OUR YOUR SHE HIM YOU ARE BEEN BEING COULD SHOULD MANY SOME SUCH ONLY VERY JUST
DAY DAYS WEEK MONTH TIME MONDAY TUESDAY WEDNESDAY THURSDAY FRIDAY SATURDAY SUNDAY
KEEP FEARS REASON SPOILERS OBITUARY REVIEW TONIGHT GUIDE""".split())      # headline furniture, never the story


def squash(text: str) -> str:
    return " ".join(tokens(text))


def clue_problem(answer: str, clue: str, article: Article) -> str | None:
    """Cheap factual and leak checks on one clue."""
    if not 3 <= len(clue.split()) <= 20:
        return "clue_length"
    if leaks(answer, clue):
        return "clue_leaks_answer"
    if {"HEADLINE", "HEADLINES", "ARTICLE", "NEWSPAPER", "FAMILIARITY"} & set(tokens(clue)):
        return "clue_about_the_newspaper"
    source = f"{article.title} {article.text}"
    if set(re.findall(r"\d+", clue)) - set(re.findall(r"\d+", source)):
        return "clue_number_not_in_source"
    # Capitalised words after the first are names; each must be in the article.
    names = {t for w in clue.split()[1:] if w[:1].isupper() for t in tokens(w)}
    if names - set(tokens(source)):
        return "clue_name_not_in_source"
    return None


def check(entry: Entry, article: Article) -> tuple[Candidate | None, str]:
    """Return (candidate, "") or (None, reason)."""
    answer = entry.answer.strip().upper()
    if not re.fullmatch(r"[A-Z]{3,9}", answer) or answer in STOPWORDS:
        return None, "bad_answer"
    if answer not in tokens(f"{article.title} {article.text}"):
        return None, "answer_not_in_source"
    evidence = squash(entry.evidence)
    if answer not in evidence.split() or evidence not in squash(f"{article.title} . {article.text}"):
        return None, "evidence_not_verbatim"
    clues = [c.strip().rstrip(".") for c in (entry.direct, entry.standard, entry.oblique)]
    problems = [clue_problem(answer, c, article) for c in clues]
    if all(problems):
        return None, problems[0]
    return Candidate(answer=answer, article_id=article.id, topic=article.category, kind=entry.kind,
                     familiarity=min(5, max(1, entry.familiarity)), evidence=entry.evidence,
                     clues=[None if bad else c for c, bad in zip(clues, problems)]), ""


def extract(articles: list[Article], headline_share: float, llm: LLMClient,
            cfg: CreatorConfig) -> tuple[list[Candidate], dict]:
    """Verified candidates plus counts of why others were rejected."""
    n = cfg.candidates_per_article
    from_title = min(n - 1, max(1, round(n * headline_share)))
    by_id = {a.id: a for a in articles}
    found: dict[str, Candidate] = {}
    rejected: Counter[str] = Counter()
    failures = []
    for i in range(0, len(articles), cfg.articles_per_call):
        batch = articles[i:i + cfg.articles_per_call]
        try:
            reply = llm.complete(SYSTEM, {
                "task": "extract", "from_title": from_title, "from_text": n - from_title,
                "articles": [{"article_id": a.id, "title": a.title, "text": a.text} for a in batch]}, Entries)
        except LLMError as exc:
            log.warning("batch of %d articles failed: %s", len(batch), exc)
            failures.append(str(exc))
            rejected["failed_batches"] += 1
            continue
        for e in reply.entries:
            article = by_id.get(e.article_id)
            candidate, reason = check(e, article) if article else (None, "unknown_article")
            if candidate and candidate.answer not in found:
                found[candidate.answer] = candidate
            else:
                rejected[reason or "duplicate_answer"] += 1
    if not found and failures:
        raise LLMError(failures[0])
    return list(found.values()), dict(rejected)
