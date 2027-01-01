"""How much do scores move when the same puzzle is played again? Compares player settings.

Uses finished puzzles from days outside the experiment. Every play uses an empty cache, so the model really answers again.
Usage: python scripts/player_noise.py --out noise.json --repeats 3 --setting null,minimal,1 --setting null,minimal,3 trial-a.json
"""
import argparse
import json
import statistics
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from crossword_engine.config import load_settings
from crossword_engine.evaluation.reports import write_json
from crossword_engine.news.acquisition import NewsDesk
from crossword_engine.player.referee import play_all
from crossword_engine.schemas import Puzzle

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("puzzles", nargs="+", type=Path)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--setting", action="append", required=True, help="temperature,thinking,votes such as null,minimal,3")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    settings = load_settings()
    desk = NewsDesk(settings.news)

    def measure(path: Path) -> list[dict]:
        puzzle = Puzzle(**{**json.loads(path.read_text()), "plays": []})
        edition = desk.edition(date.fromisoformat(puzzle.news_date))
        rows = []
        for setting in args.setting:
            temperature, thinking, votes = setting.split(",")
            temperature = None if temperature == "null" else float(temperature)
            scores: dict[str, list[int]] = {}
            for _ in range(args.repeats):
                with tempfile.TemporaryDirectory() as fresh:
                    llm = settings.llm.model_copy(update={"cache_dir": fresh, "player_temperature": temperature,
                                                              "player_thinking": thinking})
                    for r in play_all(puzzle, edition, settings.model_copy(update={
                        "llm": llm, "player": settings.player.model_copy(update={"votes": int(votes)})}))[0]:
                        scores.setdefault(r.persona, []).append(r.words_solved)
            rows.append({"puzzle": f"{path.parent.name} {puzzle.news_date}", "setting": setting,
                         "scores": scores, "mean_sd": round(statistics.mean(map(statistics.stdev, scores.values())), 2)})
        return rows

    with ThreadPoolExecutor(2) as pool:
        rows = [r for rs in pool.map(measure, args.puzzles) for r in rs]
    write_json(args.out, rows)
    for r in rows:
        print(r)
