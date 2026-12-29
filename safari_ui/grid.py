"""The simulated screen: a fixed grid of characters, each normal or inverse.

There is no per-character colour, no box drawing helper and no layout engine, on
purpose. Those limits are what make every app look like it came from one machine.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Literal

from safari_ui.mouse import Mouse, MouseHandler

if TYPE_CHECKING:
    from safari_ui.picture import Canvas, Picture

__all__ = ["ROWS", "Area", "Grid", "Style", "column", "elide"]

Style = Literal["", "bold", "underline"]

ROWS = 24


def elide(text: str, width: int) -> str:
    """Shorten text to width, ending in an ellipsis if anything was cut."""
    if len(text) <= width:
        return text
    return text[: max(width - 1, 0)] + "…" if width > 0 else ""


def column(text: str, width: int) -> str:
    """Exactly width characters: shortened or padded. For lining up lists."""
    return elide(text, width).ljust(width)


def _visible(char: str) -> str:
    """Map control characters to something that occupies one cell."""
    if char == "\t":
        return "→"
    return char if char.isprintable() or ord(char) >= 0xF0000 else "�"


class Grid:
    """The whole screen, 40 or 80 columns by 24 rows."""

    def __init__(self, columns: int) -> None:
        self.columns = columns
        self.rows = ROWS
        self.chars = [[" "] * columns for _ in range(ROWS)]
        self.inverse = [[False] * columns for _ in range(ROWS)]
        self.styles: list[list[Style]] = [[""] * columns for _ in range(ROWS)]
        """Bold and underline: for the words of a document, never for controls."""
        self.picture: Picture | Canvas | None = None
        """If set, this is shown instead of the letters."""
        self.handlers: list[tuple[Area, MouseHandler]] = []
        """What wants the mouse, and where. Rebuilt with every drawing."""
        self.clipped: list[str] = []
        """Text that did not fit. ``safari-ui check`` reports it."""

    def area(self) -> Area:
        return Area(self, 0, 0, self.columns, self.rows)

    def handler_at(self, x: int, y: int) -> tuple[Area, MouseHandler] | None:
        """What was drawn last at this place and wants the mouse."""
        for area, handler in reversed(self.handlers):
            if area.contains(x, y):
                return area, handler
        return None

    def lines(self) -> list[str]:
        return ["".join(row) for row in self.chars]

    def inverse_runs(self, y: int) -> list[str]:
        """The stretches of inverse text on row y."""
        runs: list[str] = []
        previous = False
        for char, inverse in zip(self.chars[y], self.inverse[y], strict=True):
            if inverse:
                if previous:
                    runs[-1] += char
                else:
                    runs.append(char)
            previous = inverse
        return runs

    def dump(self) -> str:
        """The screen as text. Inverse stretches are listed right of each row."""
        if self.picture:
            return "(a picture; use --png to see it)"
        out = ["+" + "-" * self.columns + "+"]
        for y, line in enumerate(self.lines()):
            runs = [run.strip() or "(blank)" for run in self.inverse_runs(y)]
            note = f"  inverse: {runs}" if runs else ""
            for style in ("bold", "underline"):
                cells = zip(line, self.styles[y], strict=True)
                if words := "".join(c if s == style else " " for c, s in cells).split():
                    note += f"  {style}: {words}"
            out.append(f"|{line}|{note}")
        out.append("+" + "-" * self.columns + "+")
        return "\n".join(out)


class Area:
    """A rectangle of the grid. Coordinates start at 0,0; drawing is clipped."""

    def __init__(self, grid: Grid, x: int, y: int, width: int, height: int) -> None:
        self._grid = grid
        self._x = x
        self._y = y
        self.width = max(width, 0)
        self.height = max(height, 0)

    def sub(self, x: int, y: int, width: int, height: int) -> Area:
        """A smaller area inside this one."""
        x, y = max(x, 0), max(y, 0)
        return Area(
            self._grid,
            self._x + x,
            self._y + y,
            min(width, self.width - x),
            min(height, self.height - y),
        )

    def mouse(self, handler: MouseHandler) -> None:
        """Send clicks, drags and the wheel in this area to handler."""
        self._grid.handlers.append((self, handler))

    def contains(self, x: int, y: int) -> bool:
        """Whether a place on the screen is in this area."""
        across = self._x <= x < self._x + self.width
        return across and self._y <= y < self._y + self.height

    def localize(self, event: Mouse) -> Mouse:
        """The same event, counted from this area's corner."""
        return replace(event, x=event.x - self._x, y=event.y - self._y)

    def text(self, x: int, y: int, text: str, inverse: bool = False) -> None:
        """Write one line of text. Newlines are not special: split them yourself."""
        fits = 0 <= y < self.height and x >= 0 and x + len(text) <= self.width
        if text.strip() and not fits:
            self._grid.clipped.append(text)
        if not 0 <= y < self.height:
            return
        for i, char in enumerate(text, start=x):
            if 0 <= i < self.width:
                self._grid.chars[self._y + y][self._x + i] = _visible(char)
                self._grid.inverse[self._y + y][self._x + i] = inverse
                self._grid.styles[self._y + y][self._x + i] = ""

    def center(self, y: int, text: str, inverse: bool = False) -> None:
        self.text(max((self.width - len(text)) // 2, 0), y, text, inverse)

    def right(self, y: int, text: str, inverse: bool = False) -> None:
        self.text(self.width - len(text), y, text, inverse)

    def style(self, x: int, y: int, width: int, style: Style) -> None:
        """Make text that is already drawn bold or underlined. Documents only."""
        if 0 <= y < self.height:
            for i in range(max(x, 0), min(x + width, self.width)):
                self._grid.styles[self._y + y][self._x + i] = style

    def flip(self, x: int, y: int, width: int = 1) -> None:
        """Swap normal and inverse. This is how cursors and selections are drawn."""
        if 0 <= y < self.height:
            for i in range(max(x, 0), min(x + width, self.width)):
                row = self._grid.inverse[self._y + y]
                row[self._x + i] = not row[self._x + i]
