"""Runs the three personas against one puzzle and keeps score.

The referee holds the answers so the player does not have to. It sends each persona a PlayerView and
writes correct guesses into the grid; a wrong guess is a miss and that word is not retried.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from ..config import Settings, resolve
from ..schemas import Article, AttemptRecord, Attempt, Play, PlayRecord, Puzzle, Word
from .personas import PERSONAS, Persona
from .worker import ClueView, PlayerView, ReadArticle

# The only environment the player process inherits: how to reach the model, nothing about the run.
ENV_ALLOWED = ("PATH", "HOME", "LANG", "SYSTEMROOT", "GEMINI_API_KEY", "OPENAI_COMPATIBLE_API_KEY",
               "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy",
               "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE")


class PlayerError(RuntimeError):
    pass


def cells(w: Word) -> list[tuple[int, int]]:
    return [(w.row - 1 + (i if w.direction == "down" else 0), w.col - 1 + (i if w.direction == "across" else 0))
            for i in range(len(w.answer))]


def build_view(persona: Persona, puzzle: Puzzle, solved: set[str], open_ids: list[str],
               edition: list[Article]) -> PlayerView:
    shown = {c for w in puzzle.words if w.id in solved for c in cells(w)}
    grid = [["#" if ch == "#" else ch if (r, c) in shown else "." for c, ch in enumerate(row)]
            for r, row in enumerate(puzzle.grid)]
    return PlayerView(
        persona=persona.name, description=persona.description, grid=["".join(r) for r in grid],
        clues=[ClueView(id=w.id, direction=w.direction, length=len(w.answer), clue=w.clue,
                        pattern="".join(grid[r][c] for r, c in cells(w)))
               for w in puzzle.words if w.id in open_ids],
        headlines=[a.title for a in edition],
        articles=[ReadArticle(title=a.title, text=a.text) for a in edition if a.category == persona.reads])


class Session:
    """One persona process."""

    def __init__(self, settings: Settings):
        llm = settings.llm.model_copy(update={"cache_dir": str(resolve(settings.llm.cache_dir)),
                                              "creator_model": "", "creator_thinking": None, "creator_temperature": None})
        env = {k: os.environ[k] for k in ENV_ALLOWED if k in os.environ}
        env["CROSSWORD_PLAYER_LLM"] = llm.model_dump_json()
        env["CROSSWORD_PLAYER_VOTES"] = str(settings.player.votes)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
        self._dir = tempfile.TemporaryDirectory()
        self._p = subprocess.Popen([sys.executable, "-m", "crossword_engine.player.worker"], env=env,
                                   cwd=self._dir.name, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.usage: dict = {}

    def ask(self, view: PlayerView) -> list[dict]:
        try:
            self._p.stdin.write(view.model_dump_json() + "\n")
            self._p.stdin.flush()
            line = self._p.stdout.readline()
        except BrokenPipeError:
            line = ""
        if not line:
            raise PlayerError("player process died")
        reply = json.loads(line)
        if "error" in reply:
            raise PlayerError(reply["error"])
        self.usage = reply["usage"]
        return reply["guesses"]

    def close(self) -> None:
        self._p.stdin.close()
        self._p.wait(timeout=30)
        self._p.stdout.close()
        self._dir.cleanup()


def play_persona(persona: Persona, puzzle: Puzzle, edition: list[Article], ask, per_turn: int) -> PlayRecord:
    """ask(view) returns ranked guesses [{"word", "guess"}]."""
    answers = {w.id: w.answer for w in puzzle.words}
    open_ids = [w.id for w in puzzle.words]
    solved: set[str] = set()
    attempts: list[AttemptRecord] = []
    streak = 0
    while open_ids and streak < persona.miss_limit:
        ranked: dict[str, str] = {}
        for g in ask(build_view(persona, puzzle, solved, open_ids, edition)):
            if g["word"] in open_ids:
                ranked.setdefault(g["word"], re.sub(r"[^A-Z]", "", g["guess"].upper()))
        # Blanks go last, and clues the player skipped count as blanks.
        order = [w for w in ranked if ranked[w]] + [w for w in open_ids if not ranked.get(w)]
        for word in order[:per_turn]:
            guess = ranked.get(word, "")
            correct = guess == answers[word]
            streak = 0 if correct else streak + 1
            if correct:
                solved.add(word)
            open_ids.remove(word)
            attempts.append(AttemptRecord(word=word, guess=guess, correct=correct, empty=not guess,
                                          consecutive_misses=streak, words_solved=len(solved),
                                          gave_up=streak >= persona.miss_limit))
            if streak >= persona.miss_limit:
                break
    return PlayRecord(persona=persona.name, miss_limit=persona.miss_limit, attempts=attempts,
                      unattempted=open_ids, gave_up=streak >= persona.miss_limit, words_solved=len(solved))


def play_all(puzzle: Puzzle, edition: list[Article], settings: Settings) -> tuple[list[PlayRecord], dict]:
    """Every persona gets its own process, so none can see another's guesses."""
    records, usage = [], {}
    for persona in PERSONAS:
        session = Session(settings)
        try:
            records.append(play_persona(persona, puzzle, edition, session.ask, settings.player.guesses_per_turn))
            for k, v in session.usage.items():
                usage[k] = usage.get(k, 0) + v
        finally:
            session.close()
    return records, usage


def to_play(r: PlayRecord) -> Play:
    return Play(persona=r.persona, gave_up=r.gave_up, words_solved=r.words_solved,
                attempts=[Attempt(word=a.word, guess=a.guess) for a in r.attempts])


def fingerprint(settings: Settings) -> str:
    """Hash of everything that defines the player. The pipeline checks it before every round."""
    h = hashlib.sha256()
    for name in ("personas.py", "worker.py", "referee.py"):
        h.update((Path(__file__).parent / name).read_bytes())
    llm = settings.llm
    h.update(json.dumps([llm.provider, llm.player_model, llm.player_thinking, llm.player_temperature,
                         settings.player.model_dump()]).encode())
    return h.hexdigest()[:16]
