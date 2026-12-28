"""Parts: reusable pieces a screen can hold.

Each part keeps its own state and has two methods: ``draw(area)`` and
``on_key(key)``, which returns True if it used the key. The mouse needs no code in
screens: a part asks for it when it is drawn.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache

from safari_ui.grid import Area, Style, elide
from safari_ui.keys import Key
from safari_ui.mouse import Mouse

__all__ = [
    "LineEdit",
    "LineFormat",
    "ListBox",
    "Paragraph",
    "Row",
    "TagBox",
    "TextEdit",
    "TextView",
    "lay_out",
    "wrap",
]

Pos = tuple[int, int]
Span = tuple[int, int]
UNDO_LIMIT = 200


@lru_cache(maxsize=4096)
def wrap(line: str, width: int) -> tuple[int, ...]:
    """Where each screen row of a word-wrapped line starts.

    The last row always leaves a free cell, so a cursor after the text is visible.
    """
    starts = [0]
    while len(line) - starts[-1] >= width:
        start = starts[-1]
        cut = line.rfind(" ", start, start + width) + 1
        starts.append(cut if cut > start else start + width)
    return tuple(starts)


def _plain_row(item: object, width: int) -> str:
    return elide(str(item), width)


@dataclass(frozen=True)
class LineFormat:
    """How to draw one line of a document. All positions are (start, end) pairs."""

    marks: tuple[Span, ...] = ()
    """Formatting codes, drawn in inverse."""
    hidden: tuple[Span, ...] = ()
    """What to leave out when the user hides marks."""
    styles: tuple[tuple[int, int, Style], ...] = ()


Formatter = Callable[[str], LineFormat]


@lru_cache(maxsize=4096)
def _conceal(line: str, formatter: Formatter) -> tuple[str, LineFormat]:
    """The line without its hidden parts, and its styles moved to match."""
    found = formatter(line)
    keep = [True] * len(line)
    for start, end in found.hidden:
        keep[start:end] = [False] * (end - start)
    moved = [0]
    for kept in keep:
        moved.append(moved[-1] + kept)
    text = "".join(char for char, kept in zip(line, keep, strict=True) if kept)
    styles = tuple((moved[a], moved[b], style) for a, b, style in found.styles)
    return text, LineFormat(styles=styles)


def _pattern(needle: str) -> re.Pattern[str]:
    return re.compile(re.escape(needle), re.IGNORECASE)


class ListBox[T]:
    """A scrolling list with one selected row.

    Items can be any objects. ``row(item, width)`` turns one into a line of text; it
    is called on every draw, so rows adapt when the screen changes width.
    """

    def __init__(
        self, items: Sequence[T] = (), row: Callable[[T, int], str] = _plain_row
    ) -> None:
        self.items = list(items)
        self.index = 0
        self._row = row
        self._top = 0
        self._page = 10

    @property
    def selected(self) -> T | None:
        """The chosen item, or None if the list is empty."""
        return self.items[self.index] if self.items else None

    def set_items(self, items: Sequence[T], index: int = 0) -> None:
        self.items = list(items)
        self.index = max(0, min(index, len(self.items) - 1))

    def draw(self, area: Area) -> None:
        self._page = max(area.height, 1)
        self._top = min(self._top, self.index)
        self._top = max(self._top, self.index - self._page + 1)
        area.mouse(self._on_mouse)
        visible = self.items[self._top : self._top + area.height]
        for y, item in enumerate(visible):
            area.text(0, y, self._row(item, area.width))
            if self._top + y == self.index:
                area.flip(0, y, area.width)

    def _on_mouse(self, event: Mouse) -> bool:
        """A click selects. A double click also asks for RETURN."""
        if event.kind == "wheel":
            index = self.index + event.lines
        else:
            index = self._top + event.y
            if event.kind == "press" and index >= len(self.items):
                return False
        self.index = max(0, min(index, len(self.items) - 1))
        return event.kind == "press" and event.clicks == 2

    def on_key(self, key: Key) -> bool:
        last = len(self.items) - 1
        moves = {
            "up": self.index - 1,
            "down": self.index + 1,
            "pageup": self.index - self._page,
            "pagedown": self.index + self._page,
            "home": 0,
            "end": last,
        }
        if key.name not in moves:
            return False
        self.index = max(0, min(moves[key.name], last))
        return True


@dataclass(frozen=True)
class Paragraph:
    """A stretch of text to wrap, with optional styles and hanging indent."""

    text: str = ""
    styles: tuple[tuple[int, int, Style], ...] = ()
    first: str = ""
    """Goes before the first row, such as a list bullet."""
    rest: str = ""
    """Goes before every other row."""


@dataclass(frozen=True)
class Row:
    """One screen row of a laid out text."""

    paragraph: Paragraph
    number: int
    """Which paragraph this is."""
    start: int
    end: int

    def draw(self, area: Area, y: int) -> None:
        text, lead = self.paragraph.text, self.paragraph.first
        if self.start:
            lead = self.paragraph.rest
        area.text(0, y, lead + text[self.start : self.end].rstrip())
        for left, right, style in self.paragraph.styles:
            left, right = max(left, self.start), min(right, self.end)
            area.style(len(lead) + left - self.start, y, right - left, style)


def lay_out(paragraphs: Sequence[Paragraph], width: int) -> list[Row]:
    """Wrap paragraphs into rows."""
    rows = []
    for number, paragraph in enumerate(paragraphs):
        indent = max(len(paragraph.first), len(paragraph.rest))
        starts = wrap(paragraph.text, max(width - indent, 1) + 1)
        ends = (*starts[1:], len(paragraph.text))
        spans = zip(starts, ends, strict=True)
        rows += [Row(paragraph, number, start, end) for start, end in spans]
    return rows


class TagBox[T](ListBox[T]):
    """A list in which SPACE marks items, to do something with all of them."""

    def __init__(
        self, items: Sequence[T] = (), row: Callable[[T, int], str] = _plain_row
    ) -> None:
        super().__init__(items, self._tagged_row)
        self._plain = row
        self._tags: set[int] = set()

    def _tagged_row(self, item: T, width: int) -> str:
        at = next(i for i, each in enumerate(self.items) if each is item)
        return ("* " if at in self._tags else "  ") + self._plain(item, width - 2)

    @property
    def tagged(self) -> list[T]:
        """The marked items, or the selected one if none is marked."""
        if self._tags:
            return [self.items[at] for at in sorted(self._tags)]
        return [] if self.selected is None else [self.selected]

    @property
    def tag_count(self) -> int:
        return len(self._tags)

    def set_items(self, items: Sequence[T], index: int = 0) -> None:
        super().set_items(items, index)
        self._tags.clear()

    def on_key(self, key: Key) -> bool:
        if key.name == "space" and self.items:
            self._tags ^= {self.index}
            return super().on_key(Key.named("down"))
        return super().on_key(key)


class TextView:
    """Read-only, word-wrapped, scrolling text.

    ``measure`` limits how wide the lines get, and centers them, for long reading.
    """

    def __init__(self, text: str | Sequence[Paragraph] = "", measure: int = 0) -> None:
        if isinstance(text, str):
            text = [Paragraph(line) for line in text.split("\n")]
        self.paragraphs = list(text)
        self.measure = measure
        self._top = 0
        self._page = 10

    def draw(self, area: Area) -> None:
        self._page = max(area.height, 1)
        area.mouse(self._on_mouse)
        width = min(area.width, self.measure or area.width)
        page = area.sub((area.width - width) // 2, 0, width, area.height)
        rows = lay_out(self.paragraphs, width)
        self._top = max(0, min(self._top, len(rows) - self._page))
        for y, row in enumerate(rows[self._top : self._top + area.height]):
            row.draw(page, y)

    def _on_mouse(self, event: Mouse) -> bool:
        self._top = max(0, self._top + event.lines)
        return False

    def on_key(self, key: Key) -> bool:
        moves = {
            "up": self._top - 1,
            "down": self._top + 1,
            "pageup": self._top - self._page,
            "pagedown": self._top + self._page,
            "space": self._top + self._page,
            "home": 0,
            "end": sum(len(p.text) + 1 for p in self.paragraphs),
        }
        if key.name not in moves:
            return False
        self._top = max(0, moves[key.name])
        return True


class LineEdit:
    """A one-line text field."""

    def __init__(self, value: str = "") -> None:
        self.value = value
        self.cursor = len(value)
        self._first = 0

    def insert(self, text: str) -> None:
        text = " ".join(text.splitlines())
        self.value = self.value[: self.cursor] + text + self.value[self.cursor :]
        self.cursor += len(text)

    def draw(self, area: Area) -> None:
        first = max(0, self.cursor - area.width + 1)
        self._first = first
        area.mouse(self._on_mouse)
        area.text(0, 0, self.value[first : first + area.width])
        area.flip(self.cursor - first, 0)

    def _on_mouse(self, event: Mouse) -> bool:
        if event.kind != "wheel":
            self.cursor = max(0, min(self._first + event.x, len(self.value)))
        return False

    def on_key(self, key: Key) -> bool:
        moves = {
            "left": self.cursor - 1,
            "right": self.cursor + 1,
            "home": 0,
            "end": len(self.value),
        }
        if key.text:
            self.insert(key.text)
        elif key.name in moves:
            self.cursor = max(0, min(moves[key.name], len(self.value)))
        elif key.name == "backspace":
            if self.cursor:
                self.cursor -= 1
                self.value = self.value[: self.cursor] + self.value[self.cursor + 1 :]
        elif key.name == "delete":
            self.value = self.value[: self.cursor] + self.value[self.cursor + 1 :]
        else:
            return False
        return True


class TextEdit:
    """A word-wrapping, multi-line editor with selection and undo.

    ``formatter(line)`` may say which characters are formatting codes and which words
    are bold or underlined. With ``hide_marks`` the codes disappear, except in the
    lines being edited or selected: there the user needs to see them.
    """

    def __init__(self, text: str = "", formatter: Formatter | None = None) -> None:
        self.formatter = formatter
        self.hide_marks = False
        self.lines = text.split("\n")
        self.row = 0
        self.col = 0
        self.anchor: Pos | None = None
        self.modified = False
        self._top: Pos = (0, 0)  # (line, screen row within that line)
        self._width = 80
        self._height = 20
        self._goal: int | None = None  # column that up/down tries to keep
        self._undo: list[tuple[list[str], Pos]] = []
        self._redo: list[tuple[list[str], Pos]] = []
        self._typing = False
        self._wheeled = False  # looking elsewhere: do not follow the cursor

    # -- text ------------------------------------------------------------

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    @property
    def cursor(self) -> Pos:
        return self.row, self.col

    @property
    def selection(self) -> tuple[Pos, Pos] | None:
        """Start and end of the selected text, in document order."""
        if self.anchor is None or self.anchor == self.cursor:
            return None
        return min(self.anchor, self.cursor), max(self.anchor, self.cursor)

    def selected(self) -> str:
        span = self.selection
        if span is None:
            return ""
        (r1, c1), (r2, c2) = span
        if r1 == r2:
            return self.lines[r1][c1:c2]
        middle = self.lines[r1 + 1 : r2]
        return "\n".join([self.lines[r1][c1:], *middle, self.lines[r2][:c2]])

    def _remember(self, typing: bool = False) -> None:
        """Save an undo step. A run of typed characters is a single step."""
        if not (typing and self._typing):
            self._undo.append((list(self.lines), self.cursor))
            del self._undo[:-UNDO_LIMIT]
        self._redo.clear()
        self._typing = typing
        self._goal = None
        self.modified = True

    def _cut_span(self, start: Pos, end: Pos) -> None:
        joined = self.lines[start[0]][: start[1]] + self.lines[end[0]][end[1] :]
        self.lines[start[0] : end[0] + 1] = [joined]
        self.row, self.col = start
        self.anchor = None

    def insert(self, text: str, typing: bool = False) -> None:
        """Insert at the cursor, replacing any selection."""
        span = self.selection
        self._remember(typing and span is None)
        if span:
            self._cut_span(*span)
        self.anchor = None
        line = self.lines[self.row]
        new = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        tail = line[self.col :]
        new[0] = line[: self.col] + new[0]
        end = len(new[-1])
        new[-1] += tail
        self.lines[self.row : self.row + 1] = new
        self.row += len(new) - 1
        self.col = end

    def delete(self, back: bool) -> None:
        """Delete the selection, or one character before or after the cursor."""
        span = self.selection
        if span is None:
            here = self.cursor
            there = self._step(-1 if back else 1)
            if here == there:
                return
            span = min(here, there), max(here, there)
        self._remember()
        self._cut_span(*span)

    def _swap(
        self,
        source: list[tuple[list[str], Pos]],
        target: list[tuple[list[str], Pos]],
    ) -> bool:
        if not source:
            return False
        target.append((list(self.lines), self.cursor))
        self.lines, (self.row, self.col) = source.pop()
        self.anchor = self._goal = None
        self._typing = False
        self.modified = True
        return True

    def undo(self) -> bool:
        return self._swap(self._undo, self._redo)

    def redo(self) -> bool:
        return self._swap(self._redo, self._undo)

    def move(self, row: int, col: int, anchor: Pos | None = None) -> None:
        """Put the cursor somewhere, selecting from ``anchor`` if given."""
        self._wheeled = False
        self.row, self.col, self.anchor = row, col, anchor
        self._goal, self._typing = None, False

    def find(self, needle: str, wrap_round: bool = True) -> bool:
        """Select the next match after the cursor. Ignores case."""
        if not needle:
            return False
        pattern = _pattern(needle)
        count = len(self.lines)
        steps = count + 1 if wrap_round else count - self.row
        for step in range(steps):
            row = (self.row + step) % count
            if found := pattern.search(self.lines[row], self.col if step == 0 else 0):
                self.move(row, found.end(), anchor=(row, found.start()))
                return True
        return False

    def replace_rest(self, needle: str, new: str) -> int:
        """Replace every match from the selection or cursor on, as one undo step."""
        row, col = self.selection[0] if self.selection else self.cursor
        pattern = _pattern(needle)
        head = self.lines[row][:col]
        first, count = pattern.subn(lambda _: new, self.lines[row][col:])
        changed = [head + first]
        for line in self.lines[row + 1 :]:
            text, found = pattern.subn(lambda _: new, line)
            changed.append(text)
            count += found
        if count:
            self.replace_lines(row, len(self.lines) - 1, changed)
        return count

    def replace_lines(self, first: int, last: int, new: Sequence[str]) -> None:
        """Swap lines first to last, inclusive, for new ones, as one undo step."""
        self._remember()
        self.lines[first : last + 1] = list(new) or [""]
        self.move(first, 0)

    # -- movement --------------------------------------------------------

    def _step(self, by: int) -> Pos:
        row, col = self.row, self.col + by
        if col < 0:
            return (row - 1, len(self.lines[row - 1])) if row else (0, 0)
        if col > len(self.lines[row]):
            return (row + 1, 0) if row + 1 < len(self.lines) else self.cursor
        return row, col

    def _word(self, by: int) -> Pos:
        """The start of the next or previous word."""
        line, col = self.lines[self.row], self.col
        if (by < 0 and col == 0) or (by > 0 and col == len(line)):
            return self._step(by)
        if by > 0:
            while col < len(line) and not line[col].isspace():
                col += 1
            while col < len(line) and line[col].isspace():
                col += 1
        else:
            while col and line[col - 1].isspace():
                col -= 1
            while col and not line[col - 1].isspace():
                col -= 1
        return self.row, col

    def _shown(self, row: int) -> tuple[str, LineFormat]:
        """A line as drawn, with or without its marks."""
        line = self.lines[row]
        if self.formatter is None:
            return line, LineFormat()
        first, last = self.selection or (self.cursor, self.cursor)
        if self.hide_marks and not first[0] <= row <= last[0]:
            return _conceal(line, self.formatter)
        return line, self.formatter(line)

    def _screen_row(self, pos: Pos) -> Pos:
        starts = wrap(self.lines[pos[0]], self._width)
        return pos[0], bisect_right(starts, pos[1]) - 1

    def _shift(self, at: Pos, by: int, shown: bool = True) -> Pos:
        """Move a (line, screen row) position by a number of screen rows.

        Drawing counts rows as shown. The cursor counts rows with marks, because
        the line it arrives in will show them.
        """

        def rows(line: int) -> int:
            text = self._shown(line)[0] if shown else self.lines[line]
            return len(wrap(text, self._width))

        line, sub = at
        for _ in range(abs(by)):
            if by > 0:
                if sub + 1 < rows(line):
                    sub += 1
                elif line + 1 < len(self.lines):
                    line, sub = line + 1, 0
            elif sub:
                sub -= 1
            elif line:
                line -= 1
                sub = rows(line) - 1
        return line, sub

    def _vertical(self, by: int) -> Pos:
        here = self._screen_row(self.cursor)
        if self._goal is None:
            self._goal = self.col - wrap(self.lines[self.row], self._width)[here[1]]
        goal = self._goal
        line, sub = self._shift(here, by, shown=False)
        starts = wrap(self.lines[line], self._width)
        is_last = sub + 1 == len(starts)
        end = len(self.lines[line]) if is_last else starts[sub + 1] - 1
        return line, min(starts[sub] + goal, end)

    # -- screen ----------------------------------------------------------

    def draw(self, area: Area) -> None:
        self._width, self._height = area.width, max(area.height, 1)
        here = self._screen_row(self.cursor)
        old = self._top
        # An edit or a width change can leave the old top pointing nowhere.
        line = min(self._top[0], len(self.lines) - 1)
        rows = len(wrap(self._shown(line)[0], self._width))
        top = min((line, min(self._top[1], rows - 1)), here)
        self._top = max(top, self._shift(here, 1 - self._height))
        if self._wheeled:
            self._top = line, min(old[1], rows - 1)
        area.mouse(self._on_mouse)

        span = self.selection
        at = self._top
        for y in range(area.height):
            line, sub = at
            text, how = self._shown(line)
            starts = wrap(text, self._width)
            start = starts[sub]
            end = starts[sub + 1] if sub + 1 < len(starts) else len(text)
            area.text(0, y, text[start:end])
            for left, right, style in how.styles:
                left, right = max(left, start), min(right, end)
                area.style(left - start, y, right - left, style)
            for left, right in how.marks:
                left, right = max(left, start), min(right, end)
                area.flip(left - start, y, right - left)
            if span:
                first = max(span[0], (line, start))
                last = min(span[1], (line, end))
                if first < last:
                    area.flip(first[1] - start, y, last[1] - first[1])
            if at == here:
                area.flip(self.col - start, y)
            following = self._shift(at, 1)
            if following == at:
                break
            at = following

    def _place(self, x: int, y: int) -> Pos:
        """The document position under a place on the screen."""
        row, sub = self._shift(self._top, y)
        if y > 0 and self._shift(self._top, y - 1) == (row, sub):
            return row, len(self.lines[row])  # below the end of the document
        text, _ = self._shown(row)
        starts = wrap(text, self._width)
        end = starts[sub + 1] - 1 if sub + 1 < len(starts) else len(text)
        shown = max(starts[sub], min(starts[sub] + x, end))
        if text != self.lines[row] and self.formatter:  # step over hidden marks
            hidden = self.formatter(self.lines[row]).hidden
            for first, last in sorted(hidden):
                if first <= shown:
                    shown += last - first
        return row, min(shown, len(self.lines[row]))

    def _on_mouse(self, event: Mouse) -> bool:
        if event.kind == "wheel":
            lowest = self._shift((len(self.lines) - 1, 0), 1 - self._height)
            top = self._shift(self._top, event.lines)
            self._top = min(top, max(lowest, self._top)) if event.lines > 0 else top
            self._wheeled = True
            return False
        self._wheeled = False
        row, col = self._place(event.x, event.y)
        if event.kind == "drag":
            self.move(row, col, anchor=self.anchor or self.cursor)
        elif event.clicks == 2:
            line = self.lines[row]
            first = last = col
            while first and line[first - 1].isalnum():
                first -= 1
            while last < len(line) and line[last].isalnum():
                last += 1
            self.move(row, last, anchor=(row, first))
        else:
            self.move(row, col)
        return False

    def on_key(self, key: Key) -> bool:
        self._wheeled = False
        if key.text:
            self.insert(key.text, typing=True)
            return True
        edits: dict[str, Callable[[], None]] = {
            "enter": lambda: self.insert("\n"),
            "tab": lambda: self.insert(" " * (5 - self.col % 5)),
            "backspace": lambda: self.delete(back=True),
            "delete": lambda: self.delete(back=False),
        }
        if key.name in edits:
            edits[key.name]()
            return True

        extend = "shift+" in key.name
        name = key.name.replace("shift+", "")
        moves: dict[str, Callable[[], Pos]] = {
            "left": lambda: self._step(-1),
            "right": lambda: self._step(1),
            "ctrl+left": lambda: self._word(-1),
            "ctrl+right": lambda: self._word(1),
            "home": lambda: (self.row, 0),
            "end": lambda: (self.row, len(self.lines[self.row])),
            "ctrl+home": lambda: (0, 0),
            "ctrl+end": lambda: (len(self.lines) - 1, len(self.lines[-1])),
        }
        vertical = {
            "up": -1,
            "down": 1,
            "pageup": 1 - self._height,
            "pagedown": self._height - 1,
        }
        if name in vertical:
            target = self._vertical(vertical[name])
        elif name in moves:
            target = moves[name]()
            self._goal = None
        else:
            return False
        if not extend:
            self.anchor = None
        elif self.anchor is None:
            self.anchor = self.cursor
        self.row, self.col = target
        self._typing = False
        return True

    def select_all(self) -> None:
        self.anchor = (0, 0)
        self.row, self.col = len(self.lines) - 1, len(self.lines[-1])
