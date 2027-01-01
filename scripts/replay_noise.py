"""Replay finished puzzles with the unchanged player to measure how much scores move by chance.

Nothing here reaches the creator. Writes noise.json to the run folder.
Usage: python scripts/replay_noise.py training/train-1 final/final-1 --repeats 3
"""
import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from crossword_engine.config import load_settings, resolve
from crossword_engine.evaluation.reports import write_json
from crossword_engine.learning.state import CreatorState
from crossword_engine.news.acquisition import NewsDesk
from crossword_engine.player.referee import play_all
from crossword_engine.schemas import Puzzle

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("puzzles", nargs="+")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--out", default="outputs")
    args = ap.parse_args()
    out, settings = resolve(args.out), load_settings()
    desk = NewsDesk(settings.news)
    state = CreatorState.load(out / "creator_state.json")
    days = [date.fromisoformat(r.news_date) for r in state.rounds]

    def edition_of(day: date):
        """The edition the puzzle was made from: articles of earlier rounds are left out."""
        used: set[str] = set()
        for d in days:
            if d >= day:
                break
            used |= {a.url for a in desk.edition(d, used)}
        return desk.edition(day, used)

    def replay(name: str) -> dict:
        data = json.loads((out / f"{name}.json").read_text())
        puzzle = Puzzle(**{**data, "plays": []})
        edition = edition_of(date.fromisoformat(puzzle.news_date))
        scores = [{p["persona"]: p["words_solved"] for p in data["plays"]}]
        for _ in range(args.repeats):
            with tempfile.TemporaryDirectory() as fresh:    # empty cache, so the model really answers again
                s = settings.model_copy(update={"llm": settings.llm.model_copy(update={"cache_dir": fresh})})
                records, _usage = play_all(puzzle, edition, s)
            scores.append({r.persona: r.words_solved for r in records})
        return {"puzzle": name, "original_then_replays": scores}

    with ThreadPoolExecutor(2) as pool:
        result = list(pool.map(replay, args.puzzles))
    write_json(out / "noise.json", result)
    print(Path(out / "noise.json").read_text())
