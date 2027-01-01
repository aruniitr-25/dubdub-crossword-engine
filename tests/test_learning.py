import numpy as np
import pytest

from crossword_engine.learning.policy import (FEATURES, PRIOR_MEAN, Scorer, Traits, derive_brief, fit, initial_policy,
                                              score_distribution, updated)
from crossword_engine.learning.state import CreatorState


def word(topic="sports", reader="sports_fan", headline=False, level=1):
    return Traits(topic, frozenset({reader}), headline, 3, 6, level)


def brute(p, limit):
    """Score distribution by enumerating all outcomes."""
    p = sorted(p, reverse=True)
    dist = np.zeros(len(p) + 1)
    for bits in range(2 ** len(p)):
        prob, solved, streak, out = 1.0, 0, 0, False
        for i, q in enumerate(p):
            hit = bits >> i & 1
            prob *= q if hit else 1 - q
            if not out:
                solved, streak = solved + hit, 0 if hit else streak + 1
                out = streak == limit
        dist[solved] += prob
    return dist


@pytest.mark.parametrize("limit", [3, 4, 6])
def test_score_distribution_matches_enumeration(limit):
    p = np.array([.9, .2, .5, .7, .1, .6, .35, .8])
    assert np.allclose(score_distribution(p, limit), brute(p, limit))


def observations(solved, n=24):
    from crossword_engine.learning.policy import features
    return [(features(word(headline=i % 2 == 0), "sports_fan"), solved) for i in range(n)]


def test_no_evidence_keeps_the_prior():
    mean, _ = fit([])
    assert np.allclose(mean, PRIOR_MEAN)


def test_all_solved_raises_beliefs_and_hardens_the_plan():
    old = initial_policy()
    new = updated(old, observations(True))
    assert new.version == old.version + 1
    i = FEATURES.index("in_headline")
    assert new.mean[i] > old.mean[i]
    words = np.array([Scorer(new).logits(word(headline=True))] * 8)
    words_old = np.array([Scorer(old).logits(word(headline=True))] * 8)
    assert Scorer(new).evaluate(words)[1][0] > Scorer(old).evaluate(words_old)[1][0]


def test_opposite_feedback_gives_opposite_plans():
    easy, hard = (updated(initial_policy(), observations(s)).brief for s in (True, False))
    assert easy != hard
    assert hard.headline_words + 0 >= easy.headline_words or hard.clue_level < easy.clue_level


def test_evidence_narrows_uncertainty():
    _, prior = fit([])
    _, cov = fit(observations(True) + observations(False))
    assert np.trace(cov) < np.trace(prior)


def test_state_round_trip(tmp_path):
    s = CreatorState(policy=updated(initial_policy(), observations(False)), used_answers=["A"])
    s.save(tmp_path / "s.json")
    assert CreatorState.load(tmp_path / "s.json") == s


def test_brief_is_deterministic():
    assert derive_brief(initial_policy()) == initial_policy().brief


def test_learner_beats_frozen_policy_on_a_mismatched_player():
    """Small version of scripts/simulate_learning.py."""
    import importlib.util
    from crossword_engine.config import ROOT
    spec = importlib.util.spec_from_file_location("sim", ROOT / "scripts/simulate_learning.py")
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    truth = sim.PLAYERS["weaker than expected"]
    late = {learning: np.mean([sim.run(truth, s, learning)[3:] for s in range(6)]) for learning in (True, False)}
    assert late[True] < late[False]
