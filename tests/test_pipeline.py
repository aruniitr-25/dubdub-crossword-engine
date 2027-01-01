"""The whole system, offline: real pipeline and player processes, fixture news, heuristic model."""
import json
from datetime import date

import pytest

from crossword_engine.creator.creator_agent import PuzzleGenerationError
from crossword_engine.learning.policy import initial_policy
from crossword_engine.learning.state import CreatorState
from crossword_engine.llm.offline import OfflineClient
from crossword_engine.pipeline import Engine, original_checker, schedule
from crossword_engine.schemas import Puzzle

TRAIN, FINAL = schedule(date(2027, 1, 3))


@pytest.fixture(scope="module")
def run(settings, tmp_path_factory):
    out = tmp_path_factory.mktemp("run")
    engine = Engine(settings, out)
    state = engine.train(TRAIN)
    summary = engine.finals(FINAL)
    return out, state, summary


def test_schedule():
    assert [d.isoformat() for d in FINAL] == ["2026-12-31", "2027-01-01", "2027-01-02"]
    assert len(set(TRAIN + FINAL)) == 8 and max(TRAIN) < min(FINAL)


def test_five_rounds_each_using_the_previous_rounds_policy(run):
    out, state, _ = run
    log = json.loads((out / "improvement_log.json").read_text())
    assert [r["round"] for r in log["rounds"]] == [1, 2, 3, 4, 5]
    assert [r["policy_version_used"] for r in log["rounds"]] == [0, 1, 2, 3, 4]
    assert len({r["news_date"] for r in log["rounds"]}) == 5
    for a, b in zip(log["rounds"], log["rounds"][1:]):
        assert a["plan_after"] == b["plan_used"] and a["parameters_changed"] and a["next_round"]
    assert state.policy.version == 5 and state.policy.mean != initial_policy().mean
    assert len({u for u in state.used_urls}) == len(state.used_urls)


def test_all_eight_puzzles_pass_the_original_checker(run):
    out, _, _ = run
    files = [f for d in ("training", "final") for f in (out / d).glob("*.json") if "details" not in f.name]
    assert len(files) == 8
    for f in files:
        data = json.loads(f.read_text())
        assert original_checker(data) == []
        Puzzle.model_validate(data)


def test_output_has_exactly_the_sample_fields(run, sample):
    def shape(x):
        return {k: shape(v) for k, v in x.items()} if isinstance(x, dict) else [shape(x[0])] if isinstance(x, list) else type(x)
    data = json.loads((run[0] / "final/final-1.json").read_text())
    assert shape(data) == shape(sample) and data["puzzle_id"] == "final-1"


def test_final_run_does_not_learn(run):
    out, state, summary = run
    assert CreatorState.load(out / "creator_state.json") == state
    assert [r["policy_version"] for r in summary["trained"]] == [5, 5, 5]
    assert [r["policy_version"] for r in summary["untrained"]] == [0, 0, 0]


def test_offline_runs_are_labelled(run):
    for name in ("training_report.md", "final_report.md"):
        assert "Not a real result" in (run[0] / name).read_text()


def test_interrupted_run_resumes_to_the_same_result(run, settings, tmp_path):
    class Dies(OfflineClient):
        def _review(self, data):
            if len(list(tmp_path.glob("training/train-?.json"))) == 1:
                raise PuzzleGenerationError("simulated crash")
            return super()._review(data)
    with pytest.raises(PuzzleGenerationError):
        Engine(settings, tmp_path, creator_llm=Dies("x")).train(TRAIN)
    with pytest.raises(FileExistsError):
        Engine(settings, tmp_path).train(TRAIN)
    resumed = Engine(settings, tmp_path).train(TRAIN[:2], resume=True)
    assert resumed.rounds == run[1].rounds[:2]


def test_refuses_training_days_in_the_final_run(run, settings):
    with pytest.raises(ValueError, match="not used in training"):
        Engine(settings, run[0]).finals([TRAIN[0], *FINAL[1:]])


def test_refuses_repeated_days(settings, tmp_path):
    with pytest.raises(ValueError, match="different"):
        Engine(settings, tmp_path).train([TRAIN[0]] * 5)


def test_training_can_start_earlier_but_not_overlap_the_finals():
    training, finals = schedule(date(2027, 1, 3), date(2026, 12, 21))
    assert training == [date(2026, 12, d) for d in range(21, 26)] and finals == FINAL
    with pytest.raises(ValueError, match="before the final days"):
        schedule(date(2027, 1, 3), date(2026, 12, 29))
