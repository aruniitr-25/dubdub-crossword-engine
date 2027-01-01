"""Check the submitted run from its files alone: python scripts/audit_submission.py [run folder]

Shares no code with the engine, so a bug there cannot hide here. Exits with 1 if anything fails or is missing.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


def grid_problems(p: dict) -> list[str]:
    bad = []
    if len(p["grid"]) != 9 or any(len(r) != 9 for r in p["grid"]):
        bad.append("grid is not 9x9")
    if len(p["words"]) != 8 or len({w["answer"] for w in p["words"]}) != 8:
        bad.append("not 8 different words")
    cells = {}
    for w in p["words"]:
        down = w["direction"] == "down"
        for i, letter in enumerate(w["answer"]):
            at = (w["row"] - 1 + i * down, w["col"] - 1 + i * (not down))
            cells.setdefault(at, set()).add(w["id"])
            if p["grid"][at[0]][at[1]] != letter:
                bad.append(f"{w['id']} does not match the grid")
    if {(r, c) for r in range(9) for c in range(9) if p["grid"][r][c] != "#"} != set(cells):
        bad.append("grid has letters outside the words")
    group = {p["words"][0]["id"]}
    for _ in p["words"]:
        group |= {i for ids in cells.values() if ids & group for i in ids}
    if len(group) != 8:
        bad.append("words are not all connected")
    for w in p["words"]:
        if w["source"]["published_date"] != p["news_date"]:
            bad.append(f"{w['id']} source has another date")
    return bad


def older_stories(p: dict) -> list[str]:
    """Words whose article URL carries an earlier date: first published before, updated on the news date.
    A date one day later is normal, because Australian stories are filed under the local date."""
    months, old = "jan feb mar apr may jun jul aug sep oct nov dec".split(), []
    for w in p["words"]:
        m = re.search(r"/(\d{4})/([a-z]{3})/(\d{2})/", w["source"]["url"])
        if m and f"{m[1]}-{months.index(m[2]) + 1:02}-{m[3]}" < p["news_date"]:
            old.append(f"{w['id']} comes from a story first published earlier")
    return old


def play_problems(p: dict, details: dict) -> list[str]:
    bad, answers = [], {w["id"]: w["answer"] for w in p["words"]}
    if sorted(x["persona"] for x in p["plays"]) != sorted(LIMIT):
        bad.append("not exactly the three personas")
    records = {r["persona"]: r for r in details["play_records"]}
    for x in p["plays"]:
        who, streak, solved, tried = x["persona"], 0, 0, []
        rec = records[who]
        if [(a["word"], a["guess"]) for a in x["attempts"]] != [(a["word"], a["guess"]) for a in rec["attempts"]]:
            bad.append(f"{who}: attempts differ from the detailed record")
        for a, r in zip(x["attempts"], rec["attempts"]):
            if streak >= LIMIT[who]:
                bad.append(f"{who}: played on after giving up")
            right = a["guess"] == answers[a["word"]]
            streak, solved = (0, solved + 1) if right else (streak + 1, solved)
            tried.append(a["word"])
            if (r["correct"], r["empty"], r["consecutive_misses"], r["words_solved"]) != (right, a["guess"] == "", streak, solved):
                bad.append(f"{who}: record of {a['word']} is wrong")
        if len(set(tried)) != len(tried):
            bad.append(f"{who}: tried a word twice")
        if x["words_solved"] != solved or x["gave_up"] != (streak >= LIMIT[who]):
            bad.append(f"{who}: total or gave_up is wrong")
        if not x["gave_up"] and len(tried) != 8:
            bad.append(f"{who}: stopped early without giving up")
    return bad


def main(out: Path) -> int:
    failed = 0

    def show(name, problems):
        nonlocal failed
        failed += bool(problems)
        print("FAIL" if problems else "ok  ", name, *problems)

    log = json.loads((out / "improvement_log.json").read_text())
    rounds, days = log["rounds"], []
    for n in range(1, 6):
        p = json.loads((out / f"training/train-{n}.json").read_text())
        d = json.loads((out / f"training/train-{n}.details.json").read_text())
        days.append(p["news_date"])
        problems = grid_problems(p) + play_problems(p, d)
        r = next((r for r in rounds if r["round"] == n), None)
        if r is None or r["news_date"] != p["news_date"] or r["metrics"]["words_solved"] != {x["persona"]: x["words_solved"] for x in p["plays"]}:
            problems.append("improvement log disagrees with the puzzle")
        elif r["policy_version_used"] != n - 1 or r["policy_version_after"] != n:
            problems.append("policy versions are out of order")
        show(f"training round {n} ({p['news_date']})", problems)
        for note in older_stories(p):
            print("      note:", note)
    show("improvement log has exactly rounds 1 to 5", [] if [r["round"] for r in rounds] == [1, 2, 3, 4, 5] else ["wrong rounds"])
    for n in range(1, 4):
        path = out / f"final/final-{n}.json"
        if not path.exists():
            show(f"final-{n}", ["not made yet"])
            continue
        p = json.loads(path.read_text())
        d = json.loads(path.with_suffix(".details.json").read_text())
        problems = grid_problems(p) + play_problems(p, d) + older_stories(p)
        if p["puzzle_id"] != f"final-{n}" or p["news_date"] in days:
            problems.append("wrong id, or a day already used")
        if d["policy_version"] != 5:
            problems.append("not made by the trained policy")
        days.append(p["news_date"])
        show(f"final-{n} ({p['news_date']})", problems)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "outputs"))
