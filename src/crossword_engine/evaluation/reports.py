"""Writes the improvement log and the readable reports. Every number comes from recorded plays."""
from __future__ import annotations

import json
from pathlib import Path


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def banner(run: dict) -> str:
    notes = []
    if run["news_provider"] == "fixture":
        notes.append("made-up fixture news")
    if run["llm_provider"] == "offline":
        notes.append("an offline heuristic instead of an LLM")
    return f"> **Not a real result.** This run used {' and '.join(notes)}.\n\n" if notes else ""


def improvement_log(run: dict, entries: list[dict]) -> dict:
    """Fill in whether each round was followed by a better one."""
    for cur, nxt in zip(entries, entries[1:]):
        a, b = cur["metrics"]["mean_distance_from_target"], nxt["metrics"]["mean_distance_from_target"]
        cur["next_round"] = {"distance_from_target_now": a, "distance_from_target_next": b,
                             "result": "closer to target" if b < a else "further from target" if b > a else "same distance"}
    if entries:
        entries[-1]["next_round"] = None
    return {"run": run, "rounds": entries}


def training_report(log: dict) -> str:
    run, rounds = log["run"], log["rounds"]
    out = ["# Training report\n", banner(run),
           f"Creator `{run['creator_model']}`, player `{run['player_model']}`, player fingerprint "
           f"`{run['player_fingerprint']}`, seed {run['seed']}. Target is 5 or 6 words solved per persona.\n",
           "| Round | News date | Policy | Sports | Entertainment | Current affairs | Distance from target | Prediction loss (untrained) |",
           "|---|---|---|---|---|---|---|---|"]
    for r in rounds:
        m, p = r["metrics"], r["prediction"]
        s = [f"{v}{' (gave up)' if m['gave_up'][k] else ''}" for k, v in m["words_solved"].items()]
        out.append(f"| {r['round']} | {r['news_date']} | v{r['policy_version_used']} | {' | '.join(s)} | "
                   f"{m['mean_distance_from_target']} | {p['log_loss_policy']} ({p['log_loss_untrained']}) |")
    out.append("\nPrediction loss is measured before the creator sees the result; lower is better. In round 1 "
               "the policy is the untrained one, so the two numbers match.\n")
    for r in rounds:
        out.append(f"## Round {r['round']}: {r['news_date']}\n")
        out += [f"- {n}" for n in r["observed_issues"]]
        out.append("\nChanged for the next puzzle:\n" if r["parameters_changed"] else "\nNothing changed.\n")
        out += [f"- `{c['parameter']}`: {c['from']} to {c['to']} ({c['reason']})" for c in r["parameters_changed"]]
        out.append(f"\nNext round: {r['next_round']['result'] if r['next_round'] else 'training ends here'}.\n")
    return "\n".join(out)


def final_report(summary: dict) -> str:
    out = ["# Final run report\n", banner(summary["run"]),
           "The trained policy is frozen here: nothing below was used for learning.\n",
           "| Puzzle | News date | Policy | Sports | Entertainment | Current affairs | Distance from target |",
           "|---|---|---|---|---|---|---|"]
    for label, rows in (("trained", summary["trained"]), ("untrained", summary["untrained"])):
        for r in rows:
            out.append(f"| {r['puzzle_id']} | {r['news_date']} | {label} | "
                       f"{' | '.join(str(v) for v in r['metrics']['words_solved'].values())} | "
                       f"{r['metrics']['mean_distance_from_target']} |")
    out.append("")
    for label in ("trained", "untrained"):
        if summary[f"{label}_mean"]:
            m = summary[f"{label}_mean"]
            out.append(f"- **{label.capitalize()}**: {m['share_on_target']:.0%} of persona scores on target, "
                       f"mean distance {m['mean_distance_from_target']}")
    out.append("\nThree puzzles and nine persona scores are a small sample; treat differences as indicative.")
    return "\n".join(out) + "\n"
