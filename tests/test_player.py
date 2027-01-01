import json

import pytest
from pydantic import ValidationError

from crossword_engine.player import referee
from crossword_engine.player.personas import BY_NAME, PERSONAS
from crossword_engine.player.referee import Session, build_view, fingerprint, play_all, play_persona, to_play
from crossword_engine.player.worker import Guess, PlayerView, combine
from crossword_engine.schemas import Puzzle, tokens


@pytest.fixture
def puzzle(sample):
    return Puzzle.model_validate({**sample, "plays": []})


def scripted(puzzle, right):
    """A player that solves exactly the words in `right` and blanks the rest, in puzzle order."""
    answers = {w.id: w.answer for w in puzzle.words}
    return lambda view: [{"word": c.id, "guess": answers[c.id] if c.id in right else "WRONG"} for c in view.clues]


@pytest.mark.parametrize("name,limit", [("sports_fan", 3), ("entertainment_fan", 4), ("current_affairs_fan", 6)])
def test_miss_limits(puzzle, name, limit):
    assert BY_NAME[name].miss_limit == limit
    r = play_persona(BY_NAME[name], puzzle, [], scripted(puzzle, set()), 3)
    assert len(r.attempts) == limit and r.gave_up and r.words_solved == 0
    assert len(r.unattempted) == 8 - limit


def test_correct_guess_resets_the_streak(puzzle):
    ids = [w.id for w in puzzle.words]
    r = play_persona(BY_NAME["sports_fan"], puzzle, [], scripted(puzzle, {ids[2], ids[5]}), 8)
    assert [a.consecutive_misses for a in r.attempts] == [1, 2, 0, 1, 2, 0, 1, 2]
    assert r.words_solved == 2 and not r.gave_up


def test_blanks_and_skipped_clues_count_as_misses(puzzle):
    r = play_persona(BY_NAME["sports_fan"], puzzle, [], lambda v: [{"word": v.clues[0].id, "guess": ""}], 3)
    assert [a.empty for a in r.attempts] == [True] * 3 and r.gave_up


def test_only_solved_letters_are_revealed(puzzle):
    w = puzzle.words[0]
    view = build_view(PERSONAS[0], puzzle, {w.id}, [x.id for x in puzzle.words[1:]], [])
    shown = {ch for row in view.grid for ch in row} - {"#", "."}
    assert shown == set(w.answer)
    blank = build_view(PERSONAS[0], puzzle, set(), [x.id for x in puzzle.words], [])
    assert {ch for row in blank.grid for ch in row} == {"#", "."}


def test_each_persona_reads_only_its_category(puzzle, edition):
    for p in PERSONAS:
        view = build_view(p, puzzle, set(), [], edition)
        assert {a.title for a in view.articles} == {a.title for a in edition if a.category == p.reads}
        assert len(view.headlines) == len(edition)
        other = next(a for a in edition if a.category != p.reads)
        assert other.text not in view.model_dump_json()


def test_view_cannot_carry_answers_or_sources(draft, edition):
    view = build_view(PERSONAS[0], draft.puzzle, set(), [w.id for w in draft.puzzle.words], edition)
    data = json.loads(view.model_dump_json())
    assert set(data) == {"persona", "description", "grid", "clues", "headlines", "articles"}
    assert set(data["clues"][0]) == {"id", "direction", "length", "pattern", "clue"}
    own_text = tokens(json.dumps({k: data[k] for k in ("grid", "clues")}))
    assert not [w.answer for w in draft.puzzle.words if w.answer in own_text]
    assert not [w.source.url for w in draft.puzzle.words if w.source.url in json.dumps(data)]
    with pytest.raises(ValidationError):
        PlayerView.model_validate({**data, "answers": ["X"]})


def test_player_process_environment_is_clean(settings, monkeypatch):
    monkeypatch.setenv("CREATOR_SECRET", "ANSWERS")
    seen = {}
    monkeypatch.setattr(referee.subprocess, "Popen", lambda cmd, **kw: seen.update(kw) or (_ for _ in ()).throw(OSError()))
    with pytest.raises(OSError):
        Session(settings)
    assert "CREATOR_SECRET" not in seen["env"] and "outputs" not in json.dumps(seen["env"])
    assert str(seen["cwd"]) not in str(referee.Path.cwd())


def test_real_processes_play_and_match_the_checker(settings, draft, edition):
    records, _ = play_all(draft.puzzle, edition, settings)
    again, _ = play_all(draft.puzzle, edition, settings)
    assert records == again                         # no memory between puzzles
    assert [r.persona for r in records] == [p.name for p in PERSONAS]
    for r in records:
        play = to_play(r)
        answers = {w.id: w.answer for w in draft.puzzle.words}
        assert play.words_solved == sum(a.guess == answers[a.word] for a in play.attempts)


def test_fingerprint_changes_with_the_player(settings):
    other = settings.model_copy(update={"player": settings.player.model_copy(update={"guesses_per_turn": 1})})
    assert fingerprint(settings) == fingerprint(settings) != fingerprint(other)


def test_votes_pick_the_most_common_guess_and_rank_by_confidence():
    def ballot(*pairs):
        return [Guess(clue_id=c, recall="", guess=g) for c, g in pairs]
    merged = combine([ballot(("1A", "ROOT"), ("2D", "SPURS")), ballot(("2D", "Spurs"), ("1A", "")),
                      ballot(("2D", "FOREST"), ("1A", "ROOT"))])
    assert merged == [{"word": "2D", "guess": "SPURS"}, {"word": "1A", "guess": "ROOT"}]
