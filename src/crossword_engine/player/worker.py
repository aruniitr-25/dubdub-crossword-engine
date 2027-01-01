"""The player. Runs as its own process: one process per persona per puzzle.

It reads PlayerView objects from stdin and writes ranked guesses to stdout. PlayerView has no field
for answers, sources, topics or scores and rejects unknown fields, so the creator's side cannot pass
them by accident. The process keeps nothing: each turn is a fresh model call built only from the view.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Literal

from pydantic import BaseModel

from ..schemas import PersonaName, Strict


class ClueView(Strict):
    id: str
    direction: Literal["across", "down"]
    length: int
    pattern: str        # e.g. "A..L.": letters already in the grid, dots elsewhere
    clue: str


class ReadArticle(Strict):
    title: str
    text: str


class PlayerView(Strict):
    persona: PersonaName
    description: str
    grid: list[str]     # "#" block, "." empty, letter = already solved
    clues: list[ClueView]           # only the words still open
    headlines: list[str]            # every headline of the day
    articles: list[ReadArticle]     # full text, this persona's category only


class Guess(BaseModel):
    clue_id: str
    recall: str         # what the persona remembers; makes the model look before it answers
    guess: str


class Guesses(BaseModel):
    guesses: list[Guess]


SYSTEM = """You are {description}, solving today's news crossword over breakfast.
This morning you read the articles in `articles` in full and only glanced at the `headlines` of the rest.

Solve like that person. Use what you read, the clue, the word length, the letters already in the
pattern, and ordinary general knowledge. Do not pretend to have read more than you did.

- For every clue, first search your articles and headlines for the story it describes. In `recall`, note
  in at most 12 words what you remember, or "nothing". Then write the guess.
- Return every clue listed, in the order you would write them in: surest first.
  `clue_id` is the clue's `id`, such as 4D.
- A guess is one word, letters only, exactly `length` letters, agreeing with `pattern`.
- If nothing you read or know points to an answer, leave the guess as an empty string. Do not
  write a word just because it fits."""


def play_turn(view: PlayerView, llm) -> list[Guess]:
    payload = {"task": "play", **view.model_dump(exclude={"persona", "description"})}
    return llm.complete(SYSTEM.format(description=view.description), payload, Guesses).guesses


def main() -> None:
    from ..config import LLMConfig
    from ..llm.providers import make_client
    llm = make_client(LLMConfig.model_validate_json(os.environ["CROSSWORD_PLAYER_LLM"]), "player")
    for line in sys.stdin:
        try:
            guesses = play_turn(PlayerView.model_validate_json(line), llm)
            reply = {"guesses": [{"word": g.clue_id, "guess": g.guess} for g in guesses], "usage": llm.usage}
        except Exception as exc:        # reported to the referee, which aborts the round
            reply = {"error": f"{type(exc).__name__}: {exc}"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
