"""Order of playback: next/previous, repeat and shuffle. Pure logic."""
from __future__ import annotations

import random

REPEAT_MODES = ("off", "all", "one")


class PlayQueue:
    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self.items: list[str] = []
        self._order: list[int] = []
        self._pos = -1
        self.repeat = "off"
        self.shuffle = False

    @property
    def current(self) -> str | None:
        return self.items[self._order[self._pos]] if 0 <= self._pos < len(self._order) else None

    @property
    def index(self) -> int:
        return self._order[self._pos] if 0 <= self._pos < len(self._order) else -1

    def __len__(self) -> int:
        return len(self.items)

    def set(self, items: list[str], index: int = 0) -> str | None:
        self.items = list(items)
        if not self.items:
            self._order, self._pos = [], -1
            return None
        self._reorder(min(max(index, 0), len(self.items) - 1))
        return self.current

    def _reorder(self, current: int) -> None:
        if self.shuffle:
            rest = [i for i in range(len(self.items)) if i != current]
            self._rng.shuffle(rest)
            self._order, self._pos = [current, *rest], 0
        else:
            self._order, self._pos = list(range(len(self.items))), current

    def set_shuffle(self, value: bool) -> None:
        current = self.index
        self.shuffle = value
        if current >= 0:
            self._reorder(current)

    def set_repeat(self, mode: str) -> None:
        if mode in REPEAT_MODES:
            self.repeat = mode

    def play_next(self, path: str) -> None:
        """Put a file right after the current one, moving it if already queued."""
        if path == self.current:
            return
        if path in self.items:
            self.replace(path, None)
        at = self.index + 1 if self._pos >= 0 else len(self.items)
        self.items.insert(at, path)
        self._order = [j + (j >= at) for j in self._order]
        self._order.insert(self._pos + 1, at)
        if self._pos < 0:
            self._pos = 0

    def cycle_repeat(self) -> str:
        self.repeat = REPEAT_MODES[(REPEAT_MODES.index(self.repeat) + 1) % len(REPEAT_MODES)]
        return self.repeat

    def jump(self, index: int) -> str | None:
        if 0 <= index < len(self.items):
            self._pos = self._order.index(index)
            return self.current
        return None

    def peek(self, step: int, automatic: bool = False) -> int | None:
        """Position in play order after moving `step`, or None at either end."""
        if not self._order:
            return None
        if automatic and self.repeat == "one":
            return self._pos
        target = self._pos + step
        if 0 <= target < len(self._order):
            return target
        return target % len(self._order) if self.repeat == "all" else None

    def move(self, step: int, automatic: bool = False) -> str | None:
        target = self.peek(step, automatic)
        if target is None:
            return None
        self._pos = target
        return self.current

    def replace(self, old: str, new: str | None) -> None:
        """Follow a rename (new path) or a deletion (None)."""
        if old not in self.items:
            return
        i = self.items.index(old)
        if new is not None:
            self.items[i] = new
            return
        del self.items[i]
        at = self._order.index(i)
        self._order = [j - (j > i) for j in self._order if j != i]
        if at <= self._pos:
            self._pos -= 1
        if self._order and self._pos < 0:
            self._pos = 0
