import random

import pytest

from crossword_engine.creator.creator_agent import CreatorAgent, PuzzleGenerationError
from crossword_engine.creator.grid_builder import Layout, Placed, fill, number
from crossword_engine.creator.validator import leaks, structure_errors, validate
from crossword_engine.learning.policy import initial_policy
from crossword_engine.llm.offline import OfflineClient
from crossword_engine.pipeline import original_checker
from crossword_engine.schemas import Puzzle

WORDS = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER ACTOR SINGER STADIUM CONCERT TARIFF MINISTER GOAL OPERA LEAGUE".split()


def place(*words):
    layout = Layout()
    for w in words:
        layout.add(Placed(*w))
    return layout


def test_fifty_random_layouts_are_valid():
    for seed in range(50):
        rng = random.Random(seed)
        layout = None
        while layout is None:
            layout = fill(Layout(), dict.fromkeys(WORDS, 1.0), {w: w for w in WORDS}, rng)
        words = [dict(id=i, direction="down" if p.down else "across", row=p.row + 1, col=p.col + 1, answer=p.answer,
                      clue="x", topic="other", source=dict(title="", url="http://x", published_date="2026-12-30"))
                 for i, p in number(layout)]
        puzzle = Puzzle(puzzle_id="p", news_date="2026-12-30", grid=layout.rows(), words=words, plays=[])
        assert structure_errors(puzzle) == []
        assert [e for e in original_checker(puzzle.model_dump()) if "persona" not in e] == []


def test_illegal_placements_are_refused():
    base = place(("ALBUM", 2, 0, False))
    assert base.crossings(Placed("MEDAL", 2, 4, True)) == 1
    assert base.crossings(Placed("WICKET", 2, 4, True)) is None         # letter clash
    assert base.crossings(Placed("GOAL", 3, 0, False)) is None          # lies alongside
    assert base.crossings(Placed("MERGER", 2, 4, False)) is None        # overlaps same direction
    assert base.crossings(Placed("MINISTER", 2, 4, True)) is None       # off the grid
    assert base.crossings(Placed("TEAM", 2, 5, False)) is None          # would extend ALBUM


def test_numbering_shares_a_number_when_two_words_start_together():
    ids = [i for i, _ in number(place(("MEDAL", 0, 0, False), ("MERGER", 0, 0, True), ("LEAGUE", 0, 4, True)))]
    assert ids == ["1A", "1D", "2D"]


def test_same_article_limit():
    layout = fill(Layout(), dict.fromkeys(WORDS, 1.0), dict.fromkeys(WORDS, "one-article"), random.Random(0))
    assert layout is None


@pytest.mark.parametrize("change,message", [
    (lambda p: p["words"].pop(), "7 words"),
    (lambda p: p["words"][0].update(row=4), "off the grid"),
    (lambda p: p["words"][0].update(answer="TROILER"), "clash"),
    (lambda p: p["words"][0].update(id="9D"), "wrong number"),
    (lambda p: p["grid"].__setitem__(8, "#########"), "does not match"),
    (lambda p: p["grid"].pop(), "9x9"),
])
def test_validator_catches_damage(sample, change, message):
    assert structure_errors(Puzzle.model_validate(sample)) == []
    change(sample)
    assert message in "; ".join(structure_errors(Puzzle.model_validate(sample)))


def test_validator_catches_disconnected_words(sample):
    sample["grid"] = ["CAT######", "#########"] * 4 + ["#########"]
    w = sample["words"][0]
    sample["words"] = [{**w, "id": f"{i + 1}A", "direction": "across", "row": 2 * i + 1, "col": 1, "answer": "CAT"}
                       for i in range(4)]
    assert "not all connected" in "; ".join(structure_errors(Puzzle.model_validate(sample)))


@pytest.mark.parametrize("answer,clue,bad", [
    ("WIN", "A late win for the hosts", True), ("BUDGET", "Budgets were cut", True), ("ACTOR", "Impact or not", True),
    ("MINISTER", "Ministry head", True), ("MEDAL", "A teenage sprinter won her first one", False)])
def test_clue_leaks(answer, clue, bad):
    assert leaks(answer, clue) is bad


def test_created_puzzle_is_valid_and_grounded(draft, edition):
    validate(draft.puzzle, edition)
    assert len(draft.puzzle.words) == 8
    urls = {a.url: a for a in edition}
    for w in draft.puzzle.words:
        a = urls[w.source.url]
        assert w.answer in f"{a.title} {a.text}".upper()
        assert w.source.published_date == draft.puzzle.news_date == a.published_date.isoformat()
    assert len({w.source.url for w in draft.puzzle.words}) == 8


def test_creation_is_deterministic(settings, edition, draft):
    again = CreatorAgent(OfflineClient("offline"), settings.creator, 1).create("t", edition, initial_policy())
    assert again.puzzle == draft.puzzle


def test_impossible_grid_fails_clearly(settings, edition, monkeypatch):
    monkeypatch.setattr("crossword_engine.creator.creator_agent.fill", lambda *a, **k: None)
    with pytest.raises(PuzzleGenerationError, match="no valid 9x9 layout"):
        CreatorAgent(OfflineClient("offline"), settings.creator, 1).create("t", edition, initial_policy())
