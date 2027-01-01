"""What the creator believes about its players, and the strategy it derives from that.

Model: P(persona solves word) = sigmoid(theta . x). theta has a Gaussian prior, and after each round
the posterior is refitted (Laplace approximation) on every attempt seen so far. A round gives up to 24
attempts, which is enough to move a dozen parameters; reinforcement learning would need far more.

The creator knows each persona's published reading rule, so x can say whether that persona will have
read the answer. It never sees what the persona guessed, only whether a word was solved.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np
from pydantic import Field

from ..player.personas import PERSONAS
from ..schemas import TARGET, WORDS, Strict

FEATURES = ("base", "read_article", "in_headline", "clue_obliqueness", "familiarity", "length", "crossings",
            "sports_fan", "entertainment_fan", "current_affairs_fan")
# Starting beliefs, set by reasoning before any puzzle was played: reading helps most, a headline
# mention helps, oblique clues hurt. Spreads are wide so that data can overrule them.
PRIOR_MEAN = np.array([-0.5, 1.5, 1.0, -0.6, 0.4, 0.0, 0.3, 0.0, 0.0, 0.0])
PRIOR_SD = np.array([1.5, 1.0, 1.0, 0.7, 0.5, 0.5, 0.5, 0.6, 0.6, 0.6])
DRAWS = 24
LEVELS = ("direct", "standard", "oblique")


@dataclass(frozen=True)
class Traits:
    """What the creator knows about a word when it is placed in a puzzle."""
    topic: str
    readers: frozenset[str]     # personas whose full articles contain the answer
    in_headline: bool           # the answer is in some headline of the day
    familiarity: int
    length: int
    level: int = 1              # index into LEVELS
    crossed: float = 0.25       # share of its letters that are crossings


def features(t: Traits, persona: str) -> list[float]:
    return [1.0, float(persona in t.readers), float(t.in_headline), t.level - 1.0, (t.familiarity - 3) / 2,
            (t.length - 6) / 3, (t.crossed - 0.25) * 4, *(float(persona == p.name) for p in PERSONAS)]


class Brief(Strict):
    """The plan handed to candidate extraction and grid search for the next puzzle."""
    headline_words: int = 4             # words whose answer is in a headline
    body_words: dict[str, int] = Field(default_factory=lambda: {
        "sports": 2, "entertainment": 1, "current_affairs": 1})
    clue_level: int = 1

    @property
    def headline_share(self) -> float:
        return self.headline_words / WORDS


class Policy(Strict):
    version: int = 0
    mean: list[float] = Field(default_factory=PRIOR_MEAN.tolist)
    cov: list[list[float]] = Field(default_factory=lambda: np.diag(PRIOR_SD ** 2).tolist())
    brief: Brief = Field(default_factory=Brief)

    def draws(self) -> np.ndarray:
        """Fixed-seed posterior samples, so a policy always scores a puzzle the same way."""
        z = np.random.default_rng(0).standard_normal((DRAWS // 2, len(FEATURES)))
        z = np.concatenate([z, -z])
        root = np.linalg.cholesky(np.array(self.cov) + 1e-9 * np.eye(len(FEATURES)))
        return np.array(self.mean) + z @ root.T


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def score_distribution(p: np.ndarray, limit: int) -> np.ndarray:
    """P(words solved = 0..8) for solve probabilities p[..., 8], including the give-up rule.

    Personas answer their surest clues first, so the words are taken in descending p.
    """
    p = -np.sort(-p, axis=-1)
    n = p.shape[-1]
    state = np.zeros(p.shape[:-1] + (n + 1, limit + 1))     # [solved, current miss streak]
    state[..., 0, 0] = 1
    for i in range(n):
        q = p[..., i, None]
        new = np.zeros_like(state)
        new[..., :, limit] = state[..., :, limit]           # already gave up
        live = state[..., :, :limit]
        new[..., 1:, 0] += live[..., :-1, :].sum(-1) * q
        new[..., :, 1:] += live * (1 - q)[..., None]
        state = new
    return state.sum(-1)


class Scorer:
    """Scores sets of words under one policy. Averages over posterior draws, so a policy that is
    still unsure of its players does not pretend to hit the target precisely."""

    def __init__(self, policy: Policy):
        self.theta = policy.draws()

    def logits(self, t: Traits) -> np.ndarray:
        """[persona, draw]"""
        return np.array([features(t, p.name) for p in PERSONAS]) @ self.theta.T

    def evaluate(self, logits: np.ndarray) -> tuple[float, np.ndarray]:
        """logits[word, persona, draw] -> (mean chance of landing in target, expected words solved)."""
        p = sigmoid(np.moveaxis(logits, 0, -1))             # [persona, draw, word]
        hit, expected = [], []
        for k, persona in enumerate(PERSONAS):
            dist = score_distribution(p[k], persona.miss_limit).mean(0)
            hit.append(dist[TARGET[0]:TARGET[1] + 1].sum())
            expected.append(float(dist @ np.arange(len(dist))))
        return float(np.mean(hit)), np.array(expected)


def solve_probability(policy: Policy, t: Traits, persona: str) -> float:
    return float(sigmoid(policy.draws() @ np.array(features(t, persona))).mean())


def fit(observations: list[tuple[list[float], bool]]) -> tuple[np.ndarray, np.ndarray]:
    """Posterior mean and covariance given (features, solved) pairs."""
    precision = np.diag(1 / PRIOR_SD ** 2)
    theta = PRIOR_MEAN.copy()
    if not observations:
        return theta, np.linalg.inv(precision)
    x = np.array([o[0] for o in observations])
    y = np.array([float(o[1]) for o in observations])

    def loss(t):
        z = x @ t
        return np.logaddexp(0, z).sum() - y @ z + 0.5 * (t - PRIOR_MEAN) @ precision @ (t - PRIOR_MEAN)

    for _ in range(100):
        p = sigmoid(x @ theta)
        grad = x.T @ (p - y) + precision @ (theta - PRIOR_MEAN)
        step = np.linalg.solve((x.T * (p * (1 - p))) @ x + precision, grad)
        scale = 1.0
        while loss(theta - scale * step) > loss(theta) + 1e-12 and scale > 1e-6:
            scale /= 2
        theta = theta - scale * step
        if np.abs(step).max() < 1e-8:
            break
    p = sigmoid(x @ theta)
    return theta, np.linalg.inv((x.T * (p * (1 - p))) @ x + precision)


def derive_brief(policy: Policy) -> Brief:
    """Try every mix of headline words, body-only words per topic and clue level on typical words,
    and keep the mix most likely to put all three personas in the target range."""
    scorer = Scorer(policy)
    reader = {p.reads: p.name for p in PERSONAS}
    topics = tuple(reader)
    best: tuple[float, Brief] | None = None
    for level in range(3):
        head = [scorer.logits(Traits(t, frozenset({reader[t]}), True, 3, 6, level)) for t in topics]
        body = {t: scorer.logits(Traits(t, frozenset({reader[t]}), False, 3, 6, level)) for t in topics}
        for counts in itertools.product(range(4), repeat=3):
            n_head = WORDS - sum(counts)
            if n_head < 0:
                continue
            words = [head[i % 3] for i in range(n_head)]
            words += [body[t] for t, c in zip(topics, counts) for _ in range(c)]
            value, _ = scorer.evaluate(np.array(words))
            # Prefer the balanced mix when two are about equally good.
            value -= 0.004 * (max(counts) - min(counts)) + 0.002 * abs(level - 1)
            if best is None or value > best[0]:
                best = (value, Brief(headline_words=n_head, body_words=dict(zip(topics, counts)),
                                     clue_level=level))
    return best[1]


def initial_policy() -> Policy:
    """Policy v0: starting beliefs and the plan they imply. No hand-picked handicap."""
    p = Policy()
    return p.model_copy(update={"brief": derive_brief(p)})


def updated(policy: Policy, observations: list[tuple[list[float], bool]]) -> Policy:
    mean, cov = fit(observations)
    new = Policy(version=policy.version + 1, mean=mean.tolist(), cov=((cov + cov.T) / 2).tolist())
    return new.model_copy(update={"brief": derive_brief(new)})


def log_loss(p: float, solved: bool) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if solved else 1 - p)
