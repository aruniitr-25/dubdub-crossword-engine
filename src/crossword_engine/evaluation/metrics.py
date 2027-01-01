from __future__ import annotations

from ..learning.feedback import assess, distance
from ..learning.policy import log_loss
from ..learning.state import Observation
from ..schemas import PlayRecord


def round_metrics(records: list[PlayRecord]) -> dict:
    scores = {r.persona: r.words_solved for r in records}
    n = len(scores)
    verdicts = [assess(s) for s in scores.values()]
    return {"words_solved": scores, "gave_up": {r.persona: r.gave_up for r in records},
            "assessment": dict(zip(scores, verdicts)),
            "mean_words_solved": round(sum(scores.values()) / n, 2),
            "mean_distance_from_target": round(sum(map(distance, scores.values())) / n, 2),
            "share_on_target": round(verdicts.count("on_target") / n, 2),
            "share_too_hard": round(verdicts.count("too_hard") / n, 2),
            "share_too_easy": round(verdicts.count("too_easy") / n, 2)}


def prediction_metrics(observations: list[Observation]) -> dict:
    """How well solves were predicted before they happened: policy in use against untrained policy v0.

    This is the most sensitive test of learning here: up to 24 predictions a round instead of 3 scores.
    """
    n = len(observations)
    return {"attempts": n,
            "log_loss_policy": round(sum(log_loss(o.predicted, o.solved) for o in observations) / n, 3),
            "log_loss_untrained": round(sum(log_loss(o.predicted_untrained, o.solved) for o in observations) / n, 3)}


def aggregate(rounds: list[dict]) -> dict:
    keys = ("mean_words_solved", "mean_distance_from_target", "share_on_target", "share_too_hard", "share_too_easy")
    return {k: round(sum(r[k] for r in rounds) / len(rounds), 2) for k in keys}
