"""Why did training not help? Recomputes the numbers in docs/learning_investigation.md from the saved runs.

Makes no model calls. --designs also rebuilds puzzles under the untrained and trained policies from cached
candidates; it needs .cache/llm from the run 2 machine and takes a few minutes.
Usage: python scripts/analyse_learning.py [--designs]
"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np

from crossword_engine.config import ROOT, load_settings
from crossword_engine.creator.candidate_extraction import extract
from crossword_engine.creator.creator_agent import trait_table
from crossword_engine.learning.policy import (PRIOR_MEAN, PRIOR_SD, Policy, fit, initial_policy, log_loss,
                                              score_distribution, sigmoid)
from crossword_engine.news.acquisition import NewsDesk
from crossword_engine.pipeline import Engine
from crossword_engine.player.personas import BY_NAME, PERSONAS
from crossword_engine.schemas import tokens

RUNS = {"run 1": ROOT / "runs/run-1", "run 2": ROOT / "outputs"}
ACCESS = ("nowhere", "story's headline", "story read in full")


def access(word: dict, persona: str) -> int:
    """What the persona saw of the clue's own story, which is not quite what the creator records (see the doc)."""
    return 2 if word["topic"] == BY_NAME[persona].reads else int(word["answer"] in tokens(word["source"]["title"]))


def attempts() -> list[dict]:
    out = []
    for run, folder in RUNS.items():
        words = {(n, w["answer"]): w for n in range(1, 6)
                 for w in json.loads((folder / f"training/train-{n}.json").read_text())["words"]}
        for o in json.loads((folder / "creator_state.json").read_text())["observations"]:
            out.append({**o, "run": run, "seen": access(words[o["round"], o["answer"]], o["persona"])})
    return out


def mean_se(x) -> str:
    return f"{np.mean(x):+.3f} (se {np.std(x, ddof=1) / len(x) ** 0.5:.3f})"


def report(obs: list[dict]) -> dict[int, float]:
    print("Solved / attempts, and solves the untrained policy expected")
    for run in RUNS:
        for s, name in enumerate(ACCESS):
            g = [o for o in obs if o["run"] == run and o["seen"] == s]
            print(f"  {run}, {name}: {sum(o['solved'] for o in g)}/{len(g)}, expected "
                  f"{sum(o['predicted_untrained'] for o in g):.1f}")
    wrong = [o for o in obs if o["seen"] < 2 and o["features"][1] == 1 or o["seen"] == 0 and o["features"][2] == 1]
    lost = [o for o in wrong if o["seen"] == 0]
    print(f"  creator thought the persona had seen the answer, but not in the clue's story: {len(lost)} attempts, "
          f"{sum(o['solved'] for o in lost)} solved, {sum(o['predicted_untrained'] for o in lost):.1f} expected")
    print("Clue level, where the persona had seen the story")
    for level in ("direct", "standard", "oblique"):
        g = [o for o in obs if o["seen"] and o["clue_level"] == level]
        print(f"  {level}: {sum(o['solved'] for o in g)}/{len(g)}")
    print("Prediction loss saved by training (positive is better)")
    groups = sorted({(o["run"], o["round"]) for o in obs})
    saved = []
    for g in groups:
        theta, _ = fit([(o["features"], o["solved"]) for o in obs if (o["run"], o["round"]) != g])
        test = [o for o in obs if (o["run"], o["round"]) == g]
        saved.append(np.mean([log_loss(float(sigmoid(np.dot(PRIOR_MEAN, o["features"]))), o["solved"])
                              - log_loss(float(sigmoid(np.dot(theta, o["features"]))), o["solved"]) for o in test]))
    print(f"  trained on the other nine rounds, by round: {mean_se(saved)}")
    for train, test in (("run 1", "run 2"), ("run 2", "run 1")):
        theta, _ = fit([(o["features"], o["solved"]) for o in obs if o["run"] == train])
        print(f"  trained on {train}, tested on {test}: " + mean_se([
            log_loss(float(sigmoid(np.dot(PRIOR_MEAN, o["features"]))), o["solved"])
            - log_loss(float(sigmoid(np.dot(theta, o["features"]))), o["solved"]) for o in obs if o["run"] == test]))
    return {s: np.mean([o["solved"] for o in obs if o["seen"] == s]) for s in range(3)}


def chances(seen: list[int], limit: int, rates: dict[int, float]) -> np.ndarray:
    return score_distribution(np.array([[rates[s] for s in seen]]), limit)[0]


def played(rates) -> None:
    print("Chance of 5 or 6 given what each persona had seen, using the measured solve rates above")
    best = [chances([2] * 3 + [1] * (5 - n) + [0] * n, 6, rates)[5:7].sum() for n in range(6)]
    print("  by number of words seen nowhere, 0 to 5:", np.round(best, 2).tolist())
    for run, folder in RUNS.items():
        hit = []
        for f in [f"training/train-{n}" for n in range(1, 6)] + ["final/final-1", "final_untrained/final-1"]:
            p = json.loads((folder / f"{f}.json").read_text())
            d = {x["persona"]: chances([access(w, x["persona"]) for w in p["words"]],
                                       BY_NAME[x["persona"]].miss_limit, rates) for x in p["plays"]}
            hit += [v[5:7].sum() for v in d.values()] if "train" in f.split("/")[0] else []
            if "final" in f:
                print(f"  {run} {f}: " + ", ".join(
                    f"{x['words_solved']} (expected {d[x['persona']] @ np.arange(9):.1f}, chance of this or lower "
                    f"{d[x['persona']][:x['words_solved'] + 1].sum():.2f})" for x in p["plays"]))
        print(f"  {run}: average chance over the 15 training scores {np.mean(hit):.2f}")


def design(job) -> dict | None:
    """Puzzles built from one day's candidates under each policy, with nothing else changed."""
    day_index, seed, rates = job
    settings = load_settings()
    state = json.loads((ROOT / "outputs/creator_state.json").read_text())
    days = [r["news_date"] for r in state["rounds"]] + ["2026-12-31"]
    engine, used = Engine(settings, Path("unused")), set()
    for d in days[:day_index + 1]:
        edition = NewsDesk(settings.news).edition(date.fromisoformat(d), used)
        used |= {a.url for a in edition}
    by_id = {a.id: a for a in edition}
    share = 0.75 if day_index >= 4 else 0.625       # as in the real run, so the replies are in the cache
    found = extract(edition, share, engine.llm, settings.creator)[0]
    pool = {c.answer: c for c in found}
    traits = trait_table(pool, edition)
    trained, out = Policy(**state["policy"]), {}
    for name, policy, s in (("untrained", initial_policy(), seed), ("untrained, other seed", initial_policy(), seed + 50),
                            ("trained", trained, seed)):
        best = engine.creator._search(pool, traits, policy, random.Random(str(s)))
        seen = {p.name: [2 if pool[a].topic == p.reads else int(a in tokens(by_id[pool[a].article_id].title))
                         for a in best.levels] for p in PERSONAS}
        out[name] = {"words": set(best.levels), "direct": list(best.levels.values()).count(0),
                     "headline": sum(traits[a].in_headline for a in best.levels),
                     "chance": np.mean([chances(seen[p.name], p.miss_limit, rates)[5:7].sum() for p in PERSONAS])}
    return {n: {**v, "shared": len(v["words"] & out["untrained"]["words"])} for n, v in out.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--designs", action="store_true")
    args = ap.parse_args()
    rates = report(attempts())
    played(rates)
    if args.designs:
        # Dec 25 is left out: one of its extraction replies used the other word mix and is not cached.
        with ProcessPoolExecutor() as pool:
            rows = list(pool.map(design, [(d, s, rates) for d in (0, 1, 2, 3, 5) for s in (1, 2)]))
        print("Same candidates, different policy: mean over 10 puzzles")
        for n in rows[0]:
            print(f"  {n}: chance of 5 or 6 {np.mean([r[n]['chance'] for r in rows]):.3f}, direct clues "
                  f"{np.mean([r[n]['direct'] for r in rows]):.1f}, headline words {np.mean([r[n]['headline'] for r in rows]):.1f}, "
                  f"words shared with untrained {np.mean([r[n]['shared'] for r in rows]):.1f} of 8")
