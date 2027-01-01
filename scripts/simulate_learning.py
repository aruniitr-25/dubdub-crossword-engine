"""Does the learning rule itself work? A check against simulated players whose true behaviour is known.

No news, LLM or grid: each round offers 40 random words, the policy picks 8, and a player with hidden
true parameters attempts them. The learner is compared with the same picker that never updates.
This tests the algorithm, not the real creator; real results are in outputs/.
"""
import argparse
import random

import numpy as np

from crossword_engine.learning.feedback import distance
from crossword_engine.learning.policy import (PRIOR_MEAN, Scorer, Traits, features, initial_policy, sigmoid, updated)
from crossword_engine.player.personas import PERSONAS

# Hidden truths, deliberately unlike the starting beliefs.
PLAYERS = {
    "stronger than expected": PRIOR_MEAN + np.array([1.5, 1, 1, .3, 0, 0, 0, 0, 0, 0]),
    "weaker than expected": PRIOR_MEAN + np.array([-1.0, .5, -.5, -.3, 0, 0, 0, 0, 0, 0]),
    "as expected": PRIOR_MEAN,
}


def random_word(rng):
    topic = rng.choice(["sports", "entertainment", "current_affairs", "other"])
    return Traits(topic, frozenset(p.name for p in PERSONAS if p.reads == topic), rng.random() < 0.45,
                  rng.randint(1, 5), rng.randint(3, 9), 1, rng.choice([.15, .25, .35]))


def pick(policy, pool, rng, steps=120):
    scorer = Scorer(policy)
    logits = {(i, lv): scorer.logits(Traits(**{**t.__dict__, "level": lv})) for i, t in enumerate(pool) for lv in range(3)}
    cur = [(i, 1) for i in rng.sample(range(len(pool)), 8)]
    best = scorer.evaluate(np.array([logits[k] for k in cur]))[0]
    for _ in range(steps):
        trial = cur[:]
        slot = rng.randrange(8)
        trial[slot] = (rng.choice([i for i in range(len(pool)) if i not in {c[0] for c in cur}] + [cur[slot][0]]), rng.randrange(3))
        value = scorer.evaluate(np.array([logits[k] for k in trial]))[0]
        if value >= best:
            cur, best = trial, value
    return [Traits(**{**pool[i].__dict__, "level": lv}) for i, lv in cur]


def play(words, truth, rng):
    """Persona scores and observations, surest words first, with the give-up rule."""
    scores, obs = [], []
    for p in PERSONAS:
        x = [(float(sigmoid(np.dot(truth, features(t, p.name)))), features(t, p.name)) for t in words]
        solved = streak = 0
        for prob, f in sorted(x, key=lambda a: -a[0]):
            hit = rng.random() < prob
            obs.append((f, hit))
            solved, streak = solved + hit, 0 if hit else streak + 1
            if streak == p.miss_limit:
                break
        scores.append(solved)
    return scores, obs


def run(truth, seed, learning, rounds=6):
    rng, policy, seen, out = random.Random(seed), initial_policy(), [], []
    for _ in range(rounds):
        scores, obs = play(pick(policy, [random_word(rng) for _ in range(40)], rng), truth, rng)
        out.append(np.mean([distance(s) for s in scores]))
        seen += obs
        if learning:
            policy = updated(policy, seen)
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--repeats", type=int, default=30)
    n = a.parse_args().repeats
    print("Mean distance from target (words, lower is better); round 6 follows five updates.")
    for name, truth in PLAYERS.items():
        for label, learning in (("learner", True), ("frozen ", False)):
            r = np.array([run(truth, s, learning) for s in range(n)])
            print(f"{name:24s} {label} rounds 1-6: {' '.join(f'{v:.2f}' for v in r.mean(0))}"
                  f"   last three {r[:, 3:].mean():.2f} +/- {r[:, 3:].mean(1).std() / n ** .5:.2f}")
