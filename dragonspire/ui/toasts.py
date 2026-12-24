"""Messages at the top of the screen: a few at a time, the rest wait their turn."""

from __future__ import annotations

from .theme import ALARM, CREAM

SHOWN, WAITING = 3, 9


class Toasts(list):
    """[words, seconds left, colour] in the order in which they are shown."""

    def add(self, words: str, color=CREAM, seconds: float = 3.5) -> None:
        for t in self:
            if t[0] == words:                      # said already: it just stays a little longer
                t[1] = max(t[1], seconds)
                return
        if color == ALARM:
            self.insert(0, [words, seconds, color])
        else:
            self.append([words, seconds, color])
            del self[:-WAITING]

    @property
    def shown(self) -> list:
        return self[:SHOWN]

    def update(self, dt: float) -> None:
        """The time of a message begins when it is seen."""
        for t in self.shown:
            t[1] -= dt
        self[:] = [t for t in self if t[1] > 0]
