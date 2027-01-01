"""The three fixed readers. Nothing here may change during an experiment (see fingerprint)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Persona:
    name: str
    reads: str          # the one category read in full
    miss_limit: int
    description: str


PERSONAS: tuple[Persona, ...] = (
    Persona("sports_fan", "sports", 3, "a sports fan who follows cricket, football and other sports"),
    Persona("entertainment_fan", "entertainment", 4, "an entertainment fan who follows films, music and celebrities"),
    Persona("current_affairs_fan", "current_affairs", 6, "a current affairs fan who follows politics, business and tech"),
)
BY_NAME = {p.name: p for p in PERSONAS}
