"""Training loop and final run."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .config import ROOT, Settings
from .creator.creator_agent import CreatorAgent, Draft
from .evaluation import metrics, reports
from .learning.feedback import diagnose, learn, observe
from .learning.policy import Policy, initial_policy
from .learning.state import CreatorState
from .llm.providers import make_client
from .news.acquisition import NewsDesk
from .player.referee import fingerprint, play_all, to_play
from .schemas import Article, PlayRecord, Puzzle

log = logging.getLogger(__name__)
ROUNDS, FINALS = 5, 3


def schedule(submission: date, training_start: date | None = None) -> tuple[list[date], list[date]]:
    """Final days are the three before submission. Training uses five days in a row, by default those just before the finals."""
    finals = [submission - timedelta(days=d) for d in (3, 2, 1)]
    start = training_start or finals[0] - timedelta(days=ROUNDS)
    training = [start + timedelta(days=d) for d in range(ROUNDS)]
    if training[-1] >= finals[0]:
        raise ValueError("training days must all come before the final days")
    return training, finals


def original_checker(puzzle: dict) -> list[str]:
    """The assignment's own check_puzzle.py, unmodified."""
    spec = importlib.util.spec_from_file_location("check_puzzle", ROOT / "check_puzzle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check(puzzle)


class Engine:
    def __init__(self, settings: Settings, out: Path, *, desk: NewsDesk | None = None, creator_llm=None):
        self.s, self.out = settings, out
        self.desk = desk or NewsDesk(settings.news)
        self.llm = creator_llm or make_client(settings.llm, "creator")
        self.creator = CreatorAgent(self.llm, settings.creator, settings.seed)
        self.player = fingerprint(settings)

    def run_info(self) -> dict:
        llm = self.s.llm
        offline = llm.provider == "offline"
        return {"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seed": self.s.seed,
                "llm_provider": llm.provider,
                "creator_model": "offline-heuristic" if offline else llm.creator_model,
                "player_model": "offline-heuristic" if offline else llm.player_model,
                "player_fingerprint": self.player, "news_provider": self.desk.provider.name,
                "settings": self.s.model_dump(mode="json")}

    def make_and_play(self, puzzle_id: str, edition: list[Article], policy: Policy, folder: Path,
                      avoid: set[str] = frozenset()) -> tuple[Draft, list[PlayRecord]]:
        draft = self.creator.create(puzzle_id, edition, policy, avoid)
        if fingerprint(self.s) != self.player:
            raise RuntimeError("the player changed during the run")
        records, usage = play_all(draft.puzzle, edition, self.s)
        puzzle = Puzzle(**{**draft.puzzle.model_dump(), "plays": [to_play(r).model_dump() for r in records]})
        data = puzzle.model_dump()
        errors = original_checker(data)
        if errors:
            raise RuntimeError(f"{puzzle_id} fails check_puzzle.py: {errors}")
        reports.write_json(folder / f"{puzzle_id}.json", data)
        reports.write_json(folder / f"{puzzle_id}.details.json", {
            "policy_version": policy.version, "predicted_words_solved": draft.expected,
            "predicted_chance_on_target": round(draft.target_chance, 3), "creation": draft.stats,
            "word_traits": {k: {"in_headline": t.in_headline, "read_in_full_by": sorted(t.readers),
                                "familiarity": t.familiarity, "clue_level": t.level, "crossed_share": round(t.crossed, 2)}
                            for k, t in draft.traits.items()},
            "play_records": [r.model_dump() for r in records],
            "player_usage": usage, "creator_usage_so_far": self.llm.usage})
        log.info("%s (%s): %s", puzzle_id, draft.puzzle.news_date, {r.persona: r.words_solved for r in records})
        return draft, records

    def train(self, days: list[date], resume: bool = False) -> CreatorState:
        if len(set(days)) != len(days):
            raise ValueError("training days must all be different")
        state_path, log_path = self.out / "creator_state.json", self.out / "improvement_log.json"
        state, run, entries = CreatorState(), self.run_info(), []
        if state_path.exists():
            if not resume:
                raise FileExistsError(f"{state_path} exists. Use --resume to continue it, or --out for a new run.")
            state = CreatorState.load(state_path)
            previous = json.loads(log_path.read_text())
            if previous["run"]["player_fingerprint"] != self.player:
                raise RuntimeError("the player differs from the one this run started with")
            if [r.news_date for r in state.rounds] != [d.isoformat() for d in days[:len(state.rounds)]]:
                raise ValueError("the saved rounds used different days")
            run, entries = previous["run"], previous["rounds"]
        untrained = initial_policy()
        for n, day in enumerate(days, 1):
            if n <= len(state.rounds):
                continue
            log.info("round %d: %s, policy v%d", n, day, state.policy.version)
            edition = self.desk.edition(day, set(state.used_urls))
            draft, records = self.make_and_play(f"train-{n}", edition, state.policy, self.out / "training",
                                                set(state.used_answers))
            used_version, plan = state.policy.version, state.policy.brief.model_dump()
            state, obs, changes = learn(state, n, draft, records, untrained)
            state.used_urls += [a.url for a in edition]
            entries.append({
                "round": n, "news_date": day.isoformat(), "policy_version_used": used_version, "plan_used": plan,
                "metrics": metrics.round_metrics(records), "predicted_words_solved": draft.expected,
                "prediction": metrics.prediction_metrics(obs), "observed_issues": diagnose(obs, records),
                "parameters_changed": changes, "policy_version_after": state.policy.version,
                "plan_after": state.policy.brief.model_dump()})
            # The log is written first so a crash between the two can only repeat a round, not lose one.
            data = reports.improvement_log(run, entries)
            reports.write_json(log_path, data)
            (self.out / "training_report.md").write_text(reports.training_report(data))
            state.save(state_path)
        return state

    def finals(self, days: list[date], compare_untrained: bool = True, only: set[int] | None = None) -> dict:
        """Play unseen days with the frozen policy. Never writes creator_state.json."""
        state_path = self.out / "creator_state.json"
        before = hashlib.sha256(state_path.read_bytes()).hexdigest()
        state = CreatorState.load(state_path)
        if len(state.rounds) != ROUNDS:
            raise RuntimeError(f"training has {len(state.rounds)} of {ROUNDS} rounds")
        trained_on = {r.news_date for r in state.rounds}
        if len(set(days)) != FINALS or trained_on & {d.isoformat() for d in days}:
            raise ValueError("final days must be three different days that were not used in training")
        if json.loads((self.out / "improvement_log.json").read_text())["run"]["player_fingerprint"] != self.player:
            raise RuntimeError("the player differs from the one used in training")
        path = self.out / "final_report.json"
        summary = json.loads(path.read_text()) if path.exists() else {"trained": [], "untrained": []}
        summary["run"] = self.run_info()
        for i, day in enumerate(days, 1):
            if only and i not in only:
                continue
            edition = self.desk.edition(day, set(state.used_urls))
            for label, policy in (("trained", state.policy), ("untrained", initial_policy())):
                if label == "untrained" and not compare_untrained:
                    continue
                folder = self.out / ("final" if label == "trained" else "final_untrained")
                draft, records = self.make_and_play(f"final-{i}", edition, policy, folder, set(state.used_answers))
                row = {"puzzle_id": f"final-{i}", "news_date": day.isoformat(), "policy_version": policy.version,
                       "metrics": metrics.round_metrics(records), "predicted_words_solved": draft.expected,
                       "prediction": metrics.prediction_metrics(
                           observe(0, draft, records, policy, initial_policy()))}
                summary[label] = sorted([r for r in summary[label] if r["puzzle_id"] != row["puzzle_id"]] + [row],
                                        key=lambda r: r["puzzle_id"])
            for label in ("trained", "untrained"):
                rows = [r["metrics"] for r in summary[label]]
                summary[f"{label}_mean"] = metrics.aggregate(rows) if rows else None
            reports.write_json(path, summary)
            (self.out / "final_report.md").write_text(reports.final_report(summary))
        if hashlib.sha256(state_path.read_bytes()).hexdigest() != before:
            raise RuntimeError("creator state changed during the final run")
        return summary
