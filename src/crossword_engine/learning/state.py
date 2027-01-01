"""The creator's memory. Lives in its own file; the player process is never given the path."""
from __future__ import annotations

from pathlib import Path

from pydantic import Field

from ..schemas import Strict
from .policy import Policy, initial_policy


class Observation(Strict):
    """One attempt as the creator sees it: traits of its own word and whether it was solved."""
    round: int
    persona: str
    answer: str
    topic: str
    access: str         # read_article | headline_only | not_seen
    clue_level: str
    features: list[float]
    predicted: float            # by the policy that made the puzzle
    predicted_untrained: float  # by policy v0
    solved: bool
    blank: bool


class RoundSummary(Strict):
    round: int
    news_date: str
    policy_version: int
    solved: dict[str, int]
    gave_up: dict[str, bool]
    expected: dict[str, float]


class CreatorState(Strict):
    policy: Policy = Field(default_factory=initial_policy)
    history: list[Policy] = Field(default_factory=list)     # earlier policies, oldest first
    rounds: list[RoundSummary] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    used_urls: list[str] = Field(default_factory=list)
    used_answers: list[str] = Field(default_factory=list)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(self.model_dump_json(indent=1))
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "CreatorState":
        return cls.model_validate_json(path.read_text())
