"""Shared data contracts. The puzzle models mirror sample_puzzle.json exactly."""
from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Topic = Literal["sports", "entertainment", "current_affairs", "other"]
PersonaName = Literal["sports_fan", "entertainment_fan", "current_affairs_fan"]
TOPICS: tuple[str, ...] = ("sports", "entertainment", "current_affairs", "other")
SIZE = 9
WORDS = 8
TARGET = (5, 6)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def tokens(text: str) -> list[str]:
    """Upper-case A-Z words. Possessives lose their 's; other punctuation separates."""
    text = re.sub(r"['’]s\b", "", text)
    return [t.upper() for t in re.findall(r"[A-Za-z]+", text)]


class Article(Strict):
    id: str
    title: str
    url: str
    published_date: date
    category: Topic
    section: str = ""
    text: str


class Candidate(Strict):
    """A grounded answer. clues holds one clue per level: 0 direct, 1 standard, 2 oblique."""
    answer: str
    article_id: str
    topic: Topic
    kind: str
    familiarity: int = Field(ge=1, le=5)
    evidence: str
    clues: list[str | None]


class Source(Strict):
    title: str
    url: str
    published_date: str


class Word(Strict):
    id: str
    direction: Literal["across", "down"]
    row: int
    col: int
    answer: str
    clue: str
    topic: Topic
    source: Source


class Attempt(Strict):
    word: str
    guess: str


class Play(Strict):
    persona: PersonaName
    attempts: list[Attempt]
    gave_up: bool
    words_solved: int


class Puzzle(Strict):
    puzzle_id: str
    news_date: str
    grid: list[str]
    words: list[Word]
    plays: list[Play]


class AttemptRecord(Strict):
    """Detailed play record kept beside the puzzle (the puzzle schema has no room for it)."""
    word: str
    guess: str
    correct: bool
    empty: bool
    consecutive_misses: int
    words_solved: int
    gave_up: bool


class PlayRecord(Strict):
    persona: PersonaName
    miss_limit: int
    attempts: list[AttemptRecord]
    unattempted: list[str]
    gave_up: bool
    words_solved: int
