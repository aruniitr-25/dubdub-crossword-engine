"""Run the original check_puzzle.py and this project's stricter checks on every puzzle in a run folder."""
import json
import subprocess
import sys
from pathlib import Path

from crossword_engine.config import ROOT
from crossword_engine.creator.validator import leaks, structure_errors
from crossword_engine.schemas import Puzzle

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "outputs")
    files = sorted(f for d in ("training", "final", "final_untrained") for f in (out / d).glob("*.json")
                   if not f.name.endswith(".details.json"))
    if not files:
        sys.exit(f"no puzzles in {out}")
    code = subprocess.run([sys.executable, str(ROOT / "check_puzzle.py"), *map(str, files)]).returncode
    for f in files:
        p = Puzzle.model_validate(json.loads(f.read_text()))
        errors = structure_errors(p) + [f"{w.id}: clue leaks" for w in p.words if leaks(w.answer, w.clue)]
        print("STRICT", "FAIL" if errors else "PASS", f, *errors)
        code |= bool(errors)
    sys.exit(code)
