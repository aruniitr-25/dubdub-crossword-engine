"""Did the trained policy predict the player better than the untrained one? Usage: compare_runs.py runs/run-1 outputs"""
import json
import statistics
import sys
from pathlib import Path

from crossword_engine.learning.policy import log_loss

for run in map(Path, sys.argv[1:]):
    obs = [o for o in json.loads((run / "creator_state.json").read_text())["observations"] if o["round"] > 1]
    gain = [log_loss(o["predicted_untrained"], o["solved"]) - log_loss(o["predicted"], o["solved"]) for o in obs]
    rounds = json.loads((run / "improvement_log.json").read_text())["rounds"]
    hits = sum(a == "on_target" for r in rounds for a in r["metrics"]["assessment"].values())
    print(f"{run}: rounds 2-5, {len(gain)} attempts, trained loss lower by {statistics.mean(gain):.3f} "
          f"(standard error {statistics.stdev(gain) / len(gain) ** 0.5:.3f}); {hits} of {3 * len(rounds)} scores on target")
