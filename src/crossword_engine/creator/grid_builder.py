"""Deterministic crossword construction. No LLM is involved in placing letters.

Randomised greedy construction with restarts: each layout starts from one word and repeatedly adds a
word that crosses what is already there. Every intermediate state is a valid crossword, so there is
nothing to repair afterwards. Many cheap layouts are sampled and the caller scores them.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..schemas import SIZE, WORDS

Cell = tuple[int, int]


@dataclass(frozen=True)
class Placed:
    answer: str
    row: int        # zero-based
    col: int
    down: bool

    def cells(self) -> list[Cell]:
        if self.down:
            return [(self.row + i, self.col) for i in range(len(self.answer))]
        return [(self.row, self.col + i) for i in range(len(self.answer))]


@dataclass
class Layout:
    placed: list[Placed] = field(default_factory=list)
    letters: dict[Cell, str] = field(default_factory=dict)
    across: set[Cell] = field(default_factory=set)
    down: set[Cell] = field(default_factory=set)

    def copy(self) -> "Layout":
        return Layout(self.placed[:], dict(self.letters), set(self.across), set(self.down))

    def add(self, p: Placed) -> None:
        self.placed.append(p)
        self.letters.update(zip(p.cells(), p.answer))
        (self.down if p.down else self.across).update(p.cells())

    def crossings(self, p: Placed) -> int | None:
        """Number of crossings if p fits legally, else None."""
        n, (dr, dc) = len(p.answer), ((1, 0) if p.down else (0, 1))
        if p.row < 0 or p.col < 0 or p.row + dr * (n - 1) >= SIZE or p.col + dc * (n - 1) >= SIZE:
            return None
        if (p.row - dr, p.col - dc) in self.letters or (p.row + dr * n, p.col + dc * n) in self.letters:
            return None
        same = self.down if p.down else self.across
        count = 0
        for i, letter in enumerate(p.answer):
            cell = (p.row + dr * i, p.col + dc * i)
            if cell in self.letters:
                if self.letters[cell] != letter or cell in same:
                    return None
                count += 1
            elif (cell[0] + dc, cell[1] + dr) in self.letters or (cell[0] - dc, cell[1] - dr) in self.letters:
                return None     # would touch a neighbour and create an unlisted word
        return count

    def options(self, answer: str) -> list[tuple[int, Placed]]:
        seen, out = set(), []
        for (r, c), letter in self.letters.items():
            for i, ch in enumerate(answer):
                if ch != letter:
                    continue
                down = (r, c) in self.across
                p = Placed(answer, r - i if down else r, c if down else c - i, down)
                if p in seen:
                    continue
                seen.add(p)
                count = self.crossings(p)
                if count:
                    out.append((count, p))
        return out

    def without(self, drop: set[str]) -> "Layout | None":
        """The layout minus some words, or None if what is left falls apart."""
        rest = [p for p in self.placed if p.answer not in drop]
        if not rest:
            return None
        cells = {p: set(p.cells()) for p in rest}
        group, todo = {rest[0]}, [rest[0]]
        while todo:
            cur = todo.pop()
            for p in rest:
                if p not in group and cells[p] & cells[cur]:
                    group.add(p)
                    todo.append(p)
        if len(group) != len(rest):
            return None
        out = Layout()
        for p in rest:
            out.add(p)
        return out

    def rows(self) -> list[str]:
        return ["".join(self.letters.get((r, c), "#") for c in range(SIZE)) for r in range(SIZE)]

    def crossed_share(self) -> dict[str, float]:
        both = self.across & self.down
        return {p.answer: sum(c in both for c in p.cells()) / len(p.answer) for p in self.placed}


def fill(layout: Layout, weights: dict[str, float], groups: dict[str, str], rng: random.Random,
         max_per_group: int = 1, words: int = WORDS) -> Layout | None:
    """Add weighted-random words until there are `words` of them. None when stuck.

    groups maps answer -> source article, so one story cannot dominate a puzzle.
    """
    layout = layout.copy()
    # Weighted random order without replacement (Efraimidis-Spirakis).
    order = sorted((a for a in weights if weights[a] > 0),
                   key=lambda a: -(rng.random() ** (1 / weights[a])))
    used = {p.answer for p in layout.placed}
    count: dict[str, int] = {}
    for a in used:
        count[groups[a]] = count.get(groups[a], 0) + 1
    if not layout.placed:
        first = next((a for a in order if 5 <= len(a) <= SIZE), order[0] if order else None)
        if first is None:
            return None
        down = rng.random() < 0.5
        line, start = rng.randint(2, 6), rng.randint(0, SIZE - len(first))
        layout.add(Placed(first, start if down else line, line if down else start, down))
        used.add(first)
        count[groups[first]] = 1
    for _ in range(3):      # a word that did not fit early may fit once more letters are down
        for a in order:
            if len(layout.placed) == words:
                return layout
            if a in used or count.get(groups[a], 0) >= max_per_group:
                continue
            options = layout.options(a)
            if not options:
                continue
            best = max(c for c, _ in options)
            layout.add(rng.choice([p for c, p in options if c == best]))
            used.add(a)
            count[groups[a]] = count.get(groups[a], 0) + 1
    return layout if len(layout.placed) == words else None


def number(layout: Layout) -> list[tuple[str, Placed]]:
    """Standard numbering: left to right, top to bottom; a cell starting two words shares a number."""
    starts: dict[Cell, list[Placed]] = {}
    for p in layout.placed:
        starts.setdefault((p.row, p.col), []).append(p)
    out = []
    for n, cell in enumerate(sorted(starts), 1):
        for p in sorted(starts[cell], key=lambda p: p.down):
            out.append((f"{n}{'D' if p.down else 'A'}", p))
    return out
