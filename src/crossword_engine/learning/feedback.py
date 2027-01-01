"""Turns play records into evidence, a diagnosis, and an updated policy."""
from __future__ import annotations

from ..creator.creator_agent import Draft
from ..schemas import TARGET, PlayRecord
from .policy import FEATURES, LEVELS, Policy, Traits, features, solve_probability, updated
from .state import CreatorState, Observation, RoundSummary

ACCESS_TEXT = {"read_article": "answers they had read about in full", "headline_only": "answers seen only in a headline",
               "not_seen": "answers missing from everything they read"}


def access(t: Traits, persona: str) -> str:
    return "read_article" if persona in t.readers else "headline_only" if t.in_headline else "not_seen"


def assess(score: int) -> str:
    return "too_hard" if score < TARGET[0] else "too_easy" if score > TARGET[1] else "on_target"


def distance(score: int) -> int:
    return max(TARGET[0] - score, score - TARGET[1], 0)


def observe(round_no: int, draft: Draft, records: list[PlayRecord], policy: Policy, untrained: Policy) -> list[Observation]:
    """Words never attempted (after giving up) are left out: they are unknown, not missed."""
    answers = {w.id: w.answer for w in draft.puzzle.words}
    out = []
    for r in records:
        for a in r.attempts:
            t = draft.traits[a.word]
            out.append(Observation(
                round=round_no, persona=r.persona, answer=answers[a.word], topic=t.topic, access=access(t, r.persona),
                clue_level=LEVELS[t.level], features=features(t, r.persona),
                predicted=round(solve_probability(policy, t, r.persona), 4),
                predicted_untrained=round(solve_probability(untrained, t, r.persona), 4),
                solved=a.correct, blank=a.empty))
    return out


def diagnose(observations: list[Observation], records: list[PlayRecord]) -> list[str]:
    """Plain findings from this round's attempts, each with its counts."""
    notes = []
    for r in records:
        verdict = assess(r.words_solved)
        obs = [o for o in observations if o.persona == r.persona]
        parts = []
        for kind, text in ACCESS_TEXT.items():
            group = [o for o in obs if o.access == kind]
            if group:
                parts.append(f"{sum(o.solved for o in group)} of {len(group)} {text}")
        end = f"; gave up with {len(r.unattempted)} words untried" if r.gave_up else ""
        notes.append(f"{r.persona} solved {r.words_solved} ({verdict}): {', '.join(parts)}{end}")
    missed = [o for o in observations if not o.solved]
    if missed:
        blank = sum(o.blank for o in missed)
        notes.append(f"{blank} of {len(missed)} misses were blanks (no idea), {len(missed) - blank} were wrong "
                     f"guesses (clue pointed elsewhere)")
    return notes


def explain_changes(old: Policy, new: Policy, observations: list[Observation]) -> list[dict]:
    """What moved in the policy, with the observed-versus-expected counts that moved it."""
    changes = []
    for name, before, after in (
            ("plan.headline_words", old.brief.headline_words, new.brief.headline_words),
            *((f"plan.body_only_words.{t}", old.brief.body_words[t], new.brief.body_words[t])
              for t in old.brief.body_words),
            ("plan.clue_level", LEVELS[old.brief.clue_level], LEVELS[new.brief.clue_level])):
        if before != after:
            changes.append({"parameter": name, "from": before, "to": after,
                            "reason": "best predicted chance of all three personas landing on 5 or 6 "
                                      "under the updated beliefs below"})
    for i, name in enumerate(FEATURES):
        if abs(new.mean[i] - old.mean[i]) < 0.1:
            continue
        group = [o for o in observations if o.features[i] > 0] or observations
        solved, expected = sum(o.solved for o in group), sum(o.predicted for o in group)
        changes.append({"parameter": f"belief.{name}", "from": round(old.mean[i], 2), "to": round(new.mean[i], 2),
                        "reason": f"attempts where this applies: {solved} of {len(group)} solved, "
                                  f"{expected:.1f} expected"})
    return changes


def learn(state: CreatorState, round_no: int, draft: Draft, records: list[PlayRecord],
          untrained: Policy) -> tuple[CreatorState, list[Observation], list[dict]]:
    """Return the next state. The policy is refitted on all rounds played so far, and only those."""
    obs = observe(round_no, draft, records, state.policy, untrained)
    everything = state.observations + obs
    policy = updated(state.policy, [(o.features, o.solved) for o in everything])
    changes = explain_changes(state.policy, policy, obs)
    summary = RoundSummary(
        round=round_no, news_date=draft.puzzle.news_date, policy_version=state.policy.version,
        solved={r.persona: r.words_solved for r in records}, gave_up={r.persona: r.gave_up for r in records},
        expected=draft.expected)
    new = CreatorState(
        policy=policy, history=state.history + [state.policy], rounds=state.rounds + [summary],
        observations=everything, used_urls=state.used_urls,
        used_answers=state.used_answers + [w.answer for w in draft.puzzle.words])
    return new, obs, changes


