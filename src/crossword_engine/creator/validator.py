"""Independent validation. Works only from the finished puzzle, shares no code with the builder."""
from __future__ import annotations

import re

from ..schemas import SIZE, WORDS, Article, Puzzle, tokens


class PuzzleInvalid(ValueError):
    pass


def leaks(answer: str, clue: str) -> bool:
    """The clue contains the answer, or a word sharing its stem (WIN/WINNER, BUDGET/BUDGETS)."""
    if answer in re.sub(r"[^A-Z]", "", clue.upper()):
        return True
    for t in tokens(clue):
        if len(t) >= 4 and (t in answer or answer in t):
            return True
        stem = min(len(t), len(answer)) - 2
        if stem >= 4 and t[:stem] == answer[:stem] and abs(len(t) - len(answer)) <= 3:
            return True
    return False


def structure_errors(p: Puzzle) -> list[str]:
    errors = []
    if len(p.grid) != SIZE or any(not re.fullmatch(rf"[A-Z#]{{{SIZE}}}", r) for r in p.grid):
        return [f"grid is not {SIZE}x{SIZE} of A-Z or #"]
    if len(p.words) != WORDS:
        errors.append(f"{len(p.words)} words, expected {WORDS}")
    if len({w.answer for w in p.words}) != len(p.words) or len({w.id for w in p.words}) != len(p.words):
        errors.append("duplicate answer or id")
    # 1. Rebuild the grid from the word list alone.
    grid = [["#"] * SIZE for _ in range(SIZE)]
    owners: dict[tuple[int, int], set[int]] = {}
    for i, w in enumerate(p.words):
        if not re.fullmatch(r"[A-Z]{3,9}", w.answer):
            errors.append(f"{w.id}: bad answer {w.answer!r}")
            continue
        for k, ch in enumerate(w.answer):
            r, c = (w.row - 1 + k, w.col - 1) if w.direction == "down" else (w.row - 1, w.col - 1 + k)
            if not (0 <= r < SIZE and 0 <= c < SIZE):
                errors.append(f"{w.id}: runs off the grid")
                break
            if grid[r][c] not in ("#", ch):
                errors.append(f"{w.id}: letter clash at row {r + 1}, col {c + 1}")
            grid[r][c] = ch
            owners.setdefault((r, c), set()).add(i)
    if ["".join(r) for r in grid] != p.grid:
        errors.append("grid does not match the word placements")
    # 2. Every word reaches every other through shared cells.
    reached, todo = {0}, [0]
    while todo:
        i = todo.pop()
        for s in owners.values():
            if i in s:
                new = s - reached
                reached |= new
                todo += new
    if len(reached) != len(p.words):
        errors.append("words are not all connected")
    # 3. Every run of two or more letters in the grid is a listed word at that place, and vice versa.
    listed = {(w.direction, w.row, w.col, w.answer) for w in p.words}
    found = set()
    for i in range(SIZE):
        for direction, line in (("across", p.grid[i]), ("down", "".join(r[i] for r in p.grid))):
            for m in re.finditer(r"[A-Z]{2,}", line):
                row, col = (i, m.start()) if direction == "across" else (m.start(), i)
                found.add((direction, row + 1, col + 1, m.group()))
    if found != listed:
        errors.append(f"unlisted or missing runs: {sorted(found ^ listed)}")
    # 4. Numbering.
    numbers = {cell: n for n, cell in enumerate(sorted({(w.row, w.col) for w in p.words}), 1)}
    for w in p.words:
        if w.id != f"{numbers[(w.row, w.col)]}{w.direction[0].upper()}":
            errors.append(f"{w.id}: wrong number")
    return errors


def grounding_errors(p: Puzzle, articles: list[Article]) -> list[str]:
    errors, by_url = [], {a.url: a for a in articles}
    answers = {w.answer for w in p.words}
    for w in p.words:
        a = by_url.get(w.source.url)
        if a is None:
            errors.append(f"{w.id}: source is not in the day's edition")
            continue
        if a.published_date.isoformat() != p.news_date or w.source.published_date != p.news_date:
            errors.append(f"{w.id}: source is not from {p.news_date}")
        if w.source.title != a.title or w.topic != a.category:
            errors.append(f"{w.id}: source metadata differs from the article")
        if w.answer not in tokens(f"{a.title} {a.text}"):
            errors.append(f"{w.id}: {w.answer} does not appear in its source")
        if leaks(w.answer, w.clue):
            errors.append(f"{w.id}: clue gives the answer away")
        if answers & set(tokens(w.clue)):
            errors.append(f"{w.id}: clue contains another answer")
        if not 3 <= len(w.clue.split()) <= 25:
            errors.append(f"{w.id}: clue length")
    return errors


def validate(p: Puzzle, articles: list[Article]) -> None:
    errors = structure_errors(p) + grounding_errors(p, articles)
    if errors:
        raise PuzzleInvalid("; ".join(errors))
