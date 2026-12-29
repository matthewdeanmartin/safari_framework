"""Forms: labels on the left, answers on the right, one line each."""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from safari_ui.app import Screen, command
from safari_ui.grid import Area, elide
from safari_ui.keys import Key
from safari_ui.kit import EditorScreen, Picker
from safari_ui.mouse import Mouse
from safari_ui.parts import LineEdit

__all__ = [
    "ChoiceField",
    "DateField",
    "Field",
    "Form",
    "FormScreen",
    "Heading",
    "MaskedField",
    "MemoField",
    "MoneyField",
    "NumberField",
    "ShownField",
    "TableForm",
    "TextField",
    "YesNoField",
]

LABEL_LIMIT = 16


class Heading:
    """A line of words between fields."""

    def __init__(self, label: str) -> None:
        self.label = label


class Field:
    """One question. Subclasses decide how it is shown and answered.

    ``check(value)`` may return a sentence saying what is wrong, or "" if all is well.
    ``help`` is shown at the bottom of the screen while the field is selected.
    """

    fixed = False
    """True if the user cannot change it."""

    def __init__(
        self,
        name: str,
        label: str = "",
        *,
        value: Any = None,
        help: str = "",
        required: bool = False,
        check: Callable[[Any], str] | None = None,
    ) -> None:
        self.name = name
        self.label = label or name.replace("_", " ").capitalize()
        self.help = help
        self.required = required
        self.check = check
        self.set(value)

    def get(self) -> Any:
        """The answer, or None if there is none."""
        raise NotImplementedError

    def set(self, value: Any) -> None:
        raise NotImplementedError

    def draw(self, area: Area, focused: bool) -> None:
        raise NotImplementedError

    def on_key(self, key: Key) -> bool:
        return False

    def click(self, x: int) -> None:
        """The mouse was pressed x letters into the answer."""

    def open(self, screen: Screen, changed: Callable[[], None]) -> bool:
        """RETURN was pressed. True if that opened something."""
        return False

    def problem(self) -> str:
        """What is wrong with the answer, or ""."""
        value = self.get()
        if value in (None, ""):
            return f"{self.label} is needed" if self.required else ""
        return self.check(value) if self.check else ""


class TextField(Field):
    """A line of text. ``limit`` is the most letters it takes."""

    def __init__(
        self, name: str, label: str = "", *, limit: int = 0, **how: Any
    ) -> None:
        self.limit = limit
        self.edit = LineEdit()
        super().__init__(name, label, **how)

    def get(self) -> Any:
        return self.edit.value.strip()

    def set(self, value: Any) -> None:
        self.edit = LineEdit("" if value is None else str(value))

    def draw(self, area: Area, focused: bool) -> None:
        width = min(self.limit + 1, area.width) if self.limit else area.width
        line = area.sub(0, 0, width, 1)
        if focused:
            self.edit.draw(line)
        else:
            line.text(0, 0, elide(self.edit.value, width))
        line.style(0, 0, width, "underline")

    def accepts(self, text: str) -> bool:
        return not self.limit or len(self.edit.value) + len(text) <= self.limit

    def on_key(self, key: Key) -> bool:
        if key.text and not self.accepts(key.text):
            return True  # it is ours, but there is no room or no use for it
        return self.edit.on_key(key)

    def paste(self, text: str) -> None:
        text = " ".join(text.splitlines())
        if self.limit:
            text = text[: max(self.limit - len(self.edit.value), 0)]
        self.edit.insert(text)

    def click(self, x: int) -> None:
        self.edit.cursor = max(0, min(x, len(self.edit.value)))


class NumberField(TextField):
    """A number: an int, or a float unless ``whole``."""

    def __init__(
        self,
        name: str,
        label: str = "",
        *,
        whole: bool = True,
        least: float | None = None,
        most: float | None = None,
        **how: Any,
    ) -> None:
        self.whole, self.least, self.most = whole, least, most
        super().__init__(name, label, **({"limit": 12} | how))

    def accepts(self, text: str) -> bool:
        allowed = "0123456789-" + ("" if self.whole else ".")
        return all(char in allowed for char in text) and super().accepts(text)

    def get(self) -> Any:
        text = self.edit.value.strip()
        try:
            return int(text) if self.whole else float(text)
        except ValueError:
            return None

    def problem(self) -> str:
        if self.edit.value.strip() and self.get() is None:
            return f"{self.label} must be a number"
        value = self.get()
        if value is not None and self.least is not None and value < self.least:
            return f"{self.label} must be at least {self.least}"
        if value is not None and self.most is not None and value > self.most:
            return f"{self.label} must be at most {self.most}"
        return super().problem()


class DateField(TextField):
    """A date, written 2026-12-28. T fills in today."""

    def __init__(self, name: str, label: str = "", **how: Any) -> None:
        how.setdefault("help", "Year-month-day. T for today")
        super().__init__(name, label, **({"limit": 10} | how))

    def set(self, value: Any) -> None:
        super().set(value.isoformat() if isinstance(value, date) else value)

    def accepts(self, text: str) -> bool:
        return all(char in "0123456789-/." for char in text) and super().accepts(text)

    def on_key(self, key: Key) -> bool:
        if key.matches("t"):
            self.set(date.today())
            return True
        return super().on_key(key)

    def get(self) -> Any:
        text = self.edit.value.strip().replace("/", "-").replace(".", "-")
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            return None

    def problem(self) -> str:
        if self.edit.value.strip() and self.get() is None:
            return f"{self.label} must be a date such as 2026-12-28"
        return super().problem()


class YesNoField(Field):
    def get(self) -> bool:
        return self._value

    def set(self, value: Any) -> None:
        self._value = bool(value)

    def draw(self, area: Area, focused: bool) -> None:
        word = "Yes" if self._value else "No"
        area.text(0, 0, f" {word} ", inverse=focused)

    def on_key(self, key: Key) -> bool:
        if key.matches("y") or key.matches("n"):
            self._value = key.matches("y")
        elif key.name in ("space", "left", "right"):
            self._value = not self._value
        else:
            return False
        return True

    def click(self, x: int) -> None:
        self._value = not self._value


class ChoiceField(Field):
    """One of a few words. Arrows change it, its first letter picks, RETURN lists all."""

    def __init__(
        self, name: str, label: str = "", *, choices: Sequence[str], **how: Any
    ) -> None:
        self.choices = list(choices)
        how.setdefault("value", self.choices[0])
        super().__init__(name, label, **how)

    def get(self) -> str:
        return self._value

    def set(self, value: Any) -> None:
        self._value = str(value) if value in self.choices else self.choices[0]

    def draw(self, area: Area, focused: bool) -> None:
        room = area.width - 4
        text = f"◄ {elide(self._value, room)} ►" if focused else f"  {self._value}"
        area.text(0, 0, elide(text, area.width), inverse=focused)

    def _step(self, by: int) -> None:
        at = self.choices.index(self._value) + by
        self._value = self.choices[at % len(self.choices)]

    def on_key(self, key: Key) -> bool:
        if key.name in ("right", "space"):
            self._step(1)
        elif key.name == "left":
            self._step(-1)
        elif len(key.text) == 1:
            at = self.choices.index(self._value)
            order = self.choices[at + 1 :] + self.choices[: at + 1]
            letter = key.text.lower()
            hits = [word for word in order if word.lower().startswith(letter)]
            self._value = hits[0] if hits else self._value
        else:
            return False
        return True

    def click(self, x: int) -> None:
        self._step(-1 if x < 2 else 1)

    def open(self, screen: Screen, changed: Callable[[], None]) -> bool:
        def chosen(word: str) -> None:
            self._value = word
            changed()

        picker = Picker(self.label, self.choices)
        picker.list.index = self.choices.index(self._value)
        screen.open(picker, chosen)
        return True


class _MemoScreen(EditorScreen):
    help_text = "Write as much as you like, then press ESC to go back to the form."

    def __init__(self, title: str, text: str, done: Callable[[str], None]) -> None:
        super().__init__(title, text)
        self._done = done

    def unsaved(self) -> bool:
        return False  # going back keeps the text

    def closed(self) -> None:
        self._done(self.editor.text)


class MemoField(Field):
    """Text of any length. RETURN opens a whole page for it."""

    def get(self) -> str:
        return self._value

    def set(self, value: Any) -> None:
        self._value = "" if value is None else str(value)

    def draw(self, area: Area, focused: bool) -> None:
        text = " ".join(self._value.split()) or "(empty)"
        area.text(0, 0, elide(text, area.width))
        if focused:
            area.flip(0, 0, area.width)

    def open(self, screen: Screen, changed: Callable[[], None]) -> bool:
        def done(text: str) -> None:
            if text != self._value:
                self._value = text
                changed()

        screen.open(_MemoScreen(self.label, self._value, done))
        return True


class MoneyField(TextField):
    """An amount, kept as an exact Decimal."""

    def __init__(
        self, name: str, label: str = "", *, sign: str = "$", **how: Any
    ) -> None:
        self.sign = sign
        super().__init__(name, label, **({"limit": 12} | how))

    def set(self, value: Any) -> None:
        super().set(
            f"{value:.2f}" if isinstance(value, (Decimal, int, float)) else value
        )

    def accepts(self, text: str) -> bool:
        return all(char in "0123456789.,-" for char in text) and super().accepts(text)

    def get(self) -> Any:
        try:
            amount = Decimal(self.edit.value.strip().replace(",", ""))
            return amount.quantize(Decimal("0.01"))
        except InvalidOperation:
            return None

    def draw(self, area: Area, focused: bool) -> None:
        area.text(0, 0, self.sign)
        room = area.width - len(self.sign)
        super().draw(area.sub(len(self.sign), 0, room, 1), focused)

    def click(self, x: int) -> None:
        super().click(x - len(self.sign))

    def problem(self) -> str:
        if self.edit.value.strip() and self.get() is None:
            return f"{self.label} must be an amount such as 12.50"
        return super().problem()


class MaskedField(TextField):
    """Text of a fixed shape, such as ``(###) ###-####``.

    In ``mask``, # is a digit and @ a letter. The rest is filled in for you.
    """

    def __init__(self, name: str, label: str = "", *, mask: str, **how: Any) -> None:
        self.mask = mask
        how.setdefault("help", f"Looks like {mask}")
        super().__init__(name, label, **({"limit": len(mask)} | how))

    def _shape(self, text: str) -> str:
        """Put the letters and digits of a text into the mask, as far as they go."""
        left = [char for char in text if char.isalnum()]
        out, waiting = "", ""  # signs wait until something follows them
        for mark in self.mask:
            if mark not in "#@":
                waiting += mark
                if left and left[0] == mark:
                    left.pop(0)
                continue
            while left and not (
                left[0].isdigit() if mark == "#" else left[0].isalpha()
            ):
                left.pop(0)
            if not left:
                return out
            out, waiting = out + waiting + left.pop(0), ""
        return out + waiting

    def on_key(self, key: Key) -> bool:
        used = super().on_key(key)
        at_end = self.edit.cursor == len(self.edit.value)
        if used and key.text and at_end:
            self.edit = LineEdit(self._shape(self.edit.value))
        return used

    def problem(self) -> str:
        text = self.get()
        if text and (self._shape(text) != text or len(text) != len(self.mask)):
            return f"{self.label} must look like {self.mask}"
        return super().problem()


class ShownField(Field):
    """An answer the user cannot change.

    With ``compute``, it is worked out from the others: ``compute(values)``.
    """

    fixed = True

    def __init__(
        self,
        name: str,
        label: str = "",
        *,
        compute: Callable[[dict[str, Any]], Any] | None = None,
        **how: Any,
    ) -> None:
        self.compute = compute
        super().__init__(name, label, **how)

    def get(self) -> Any:
        return self._value

    def set(self, value: Any) -> None:
        self._value = value

    def draw(self, area: Area, focused: bool) -> None:
        text = "" if self._value is None else str(self._value)
        area.text(0, 0, elide(text, area.width))


_SLOT = re.compile(r"\{(\w+) *\}")


@dataclass(frozen=True)
class _Place:
    """Where a field's answer goes."""

    field: Field
    x: int
    y: int
    width: int


class Form:
    """A part: fields to fill in. Up, down and TAB move between them.

    Fields go one below another, unless ``mask`` draws the form as text, with a slot
    for each field that is as wide as its answer may be::

        Name  {name                      }
        City  {city          }  Zip {zip  }

    If the screen is too narrow for the mask, the fields go one below another after all.
    With ``letters``, each field has a letter that picks it and changes a choice: good
    for settings, and only for forms where nobody types.
    """

    def __init__(
        self,
        items: Sequence[Field | Heading],
        changed: Callable[[Field], None] | None = None,
        mask: str = "",
        letters: bool = False,
    ) -> None:
        self.items = list(items)
        self.fields = [item for item in items if isinstance(item, Field)]
        if all(field.fixed for field in self.fields):
            raise ValueError("a form needs at least one field to fill in")
        names = [field.name for field in self.fields]
        if len(set(names)) != len(names):
            raise ValueError(f"two fields share a name: {names}")
        self._mask = mask.strip("\n").split("\n") if mask.strip() else []
        slots = [name for line in self._mask for name in _SLOT.findall(line)]
        if self._mask and sorted(slots) != sorted(names):
            raise ValueError(f"the mask has slots {slots} but the fields are {names}")
        self.letters = letters
        self.index = next(i for i, field in enumerate(self.fields) if not field.fixed)
        self.changed = changed
        self._top = 0
        self._places: list[_Place] = []
        self._compute()
        self._begun = self.values()

    @property
    def field(self) -> Field:
        """The selected one."""
        return self.fields[self.index]

    def values(self) -> dict[str, Any]:
        return {field.name: field.get() for field in self.fields}

    def fill(self, values: Mapping[str, Any]) -> None:
        """Put answers in, and count them as not yet changed."""
        for field in self.fields:
            if field.name in values:
                field.set(values[field.name])
        self._compute()
        self._begun = self.values()

    def _compute(self) -> None:
        for field in self.fields:
            if isinstance(field, ShownField) and field.compute:
                field.set(field.compute(self.values()))

    @property
    def modified(self) -> bool:
        return self.values() != self._begun

    def settled(self) -> None:
        """What is there now has been saved."""
        self._begun = self.values()

    def first_problem(self) -> str:
        """Select the first field that has something wrong, and say what."""
        for number, field in enumerate(self.fields):
            if words := field.problem():
                self.index = number
                return words
        return ""

    def note_change(self) -> None:
        self._compute()
        if self.changed:
            self.changed(self.field)

    # -- layout ----------------------------------------------------------

    def _lay_out(self, width: int) -> tuple[list[tuple[int, int, str]], int]:
        """Find a place for every field. Returns the fixed words, and the height."""
        by_name = {field.name: field for field in self.fields}
        words: list[tuple[int, int, str]] = []
        self._places = []
        if self._mask and max(len(line) for line in self._mask) <= width:
            for y, line in enumerate(self._mask):
                words.append((0, y, _SLOT.sub(lambda m: " " * len(m[0]), line)))
                for slot in _SLOT.finditer(line):
                    size = len(slot[0])
                    place = _Place(by_name[slot[1]], slot.start(), y, size)
                    self._places.append(place)
            return words, len(self._mask)
        labels = min(max(len(field.label) for field in self.fields), LABEL_LIMIT)
        lead = 4 if self.letters else 0
        for y, item in enumerate(self.items):
            if isinstance(item, Heading):
                words.append((0, y, elide(item.label, width)))
                continue
            label = elide(item.label, labels)
            if self.letters:
                letter = chr(ord("A") + self.fields.index(item))
                words.append((1, y, f"{letter}. {label}"))
            else:
                words.append((0, y, label.rjust(labels)))
            left = lead + labels + 2
            self._places.append(_Place(item, left, y, width - left - 1))
        return words, len(self.items)

    def _place(self, field: Field) -> _Place:
        return next(place for place in self._places if place.field is field)

    def draw(self, area: Area) -> None:
        words, height = self._lay_out(area.width)
        here = self._place(self.field).y
        first = min(place.y for place in self._places if not place.field.fixed)
        self._top = min(self._top, 0 if here == first else here)
        self._top = max(self._top, here - area.height + 1)
        self._top = max(0, min(self._top, height - 1))
        area.mouse(self._on_mouse)
        for x, y, text in words:
            if 0 <= y - self._top < area.height:
                area.text(x, y - self._top, text)
        for place in self._places:
            if 0 <= place.y - self._top < area.height:
                answer = area.sub(place.x, place.y - self._top, place.width, 1)
                place.field.draw(answer, focused=place.field is self.field)

    # -- moving and answering --------------------------------------------

    def _on_mouse(self, event: Mouse) -> bool:
        if event.kind == "wheel":
            self.move(1 if event.lines > 0 else -1)
            return False
        y = self._top + event.y
        row = [p for p in self._places if p.y == y and not p.field.fixed]
        hit = [p for p in row if p.x <= event.x < p.x + p.width] or row[:1]
        if event.kind != "press" or not hit:
            return False
        place = hit[0]
        already = place.field is self.field
        self.index = self.fields.index(place.field)
        before = place.field.get()
        inside = event.x >= place.x
        if inside and (already or isinstance(place.field, TextField)):
            place.field.click(event.x - place.x)
        if place.field.get() != before:
            self.note_change()
        return event.clicks == 2 and isinstance(place.field, MemoField)

    def move(self, by: int) -> None:
        """Go some fields on or back, stepping over the fixed ones."""
        free = [i for i, field in enumerate(self.fields) if not field.fixed]
        at = free.index(self.index) + by
        self.index = free[max(0, min(at, len(free) - 1))]

    def _vertical(self, by: int) -> None:
        """Up or down: the nearest field on the next row that has one."""
        if not self._places:
            self.move(by)
            return
        here = self._place(self.field)
        free = [
            p for p in self._places if not p.field.fixed and (p.y - here.y) * by > 0
        ]
        if free:
            row = min(free, key=lambda p: abs(p.y - here.y)).y
            near = min((p for p in free if p.y == row), key=lambda p: abs(p.x - here.x))
            self.index = self.fields.index(near.field)

    def _letter(self, key: Key) -> bool:
        """In a form with letters: go to the field, and change it if it is a choice."""
        number = ord(key.text.upper()) - ord("A") if len(key.text) == 1 else -1
        if not 0 <= number < len(self.fields) or self.fields[number].fixed:
            return False
        self.index = number
        self.field.on_key(Key.named("space"))
        self.note_change()
        return True

    def on_key(self, key: Key) -> bool:
        if key.name in ("up", "down"):
            self._vertical(-1 if key.name == "up" else 1)
        elif key.name in ("tab", "shift+tab"):
            self.move(1 if key.name == "tab" else -1)
        elif key.name in ("pageup", "pagedown"):
            self.move(-10 if key.name == "pageup" else 10)
        elif self.letters and self._letter(key):
            pass
        else:
            before = self.field.get()
            used = self.field.on_key(key)
            if used and self.field.get() != before:
                self.note_change()
            return used
        return True


class TableForm:
    """A part: rows of cells to fill in, like a small ledger.

    ``columns`` maps a name to (width, a function that makes the column's field).
    ``total`` names a column of numbers or money to add up below.
    """

    def __init__(
        self,
        columns: Mapping[str, tuple[int, Callable[[], Field]]],
        rows: Sequence[Mapping[str, Any]] = (),
        total: str = "",
    ) -> None:
        self.columns = dict(columns)
        self.total = total
        self.rows: list[list[Field]] = []
        for row in rows:
            self.insert_row(len(self.rows), row)
        if not self.rows:
            self.insert_row(0)
        self.row = self.column = 0
        self._top = 0

    def insert_row(self, at: int, values: Mapping[str, Any] | None = None) -> None:
        cells = [make() for _, make in self.columns.values()]
        for cell, name in zip(cells, self.columns, strict=True):
            if values and name in values:
                cell.set(values[name])
        self.rows.insert(at, cells)

    def delete_row(self) -> None:
        del self.rows[self.row]
        if not self.rows:
            self.insert_row(0)
        self.row = min(self.row, len(self.rows) - 1)

    @property
    def cell(self) -> Field:
        return self.rows[self.row][self.column]

    def values(self) -> list[dict[str, Any]]:
        """The rows that have anything in them."""
        rows = [
            {name: cell.get() for name, cell in zip(self.columns, row, strict=True)}
            for row in self.rows
        ]
        return [row for row in rows if any(v not in (None, "") for v in row.values())]

    def sum(self) -> Any:
        found = [row[self.total] for row in self.values()]
        return sum((v for v in found if v is not None), start=0)

    def draw(self, area: Area) -> None:
        room = area.height - (3 if self.total else 1)
        self._top = max(min(self._top, self.row), self.row - room + 1)
        area.mouse(self._on_mouse)
        self._starts: list[int] = []
        x = 0
        for number, (name, (width, _)) in enumerate(self.columns.items()):
            width = max(min(width, area.width - x), 0)
            self._starts.append(x)
            area.text(x, 0, elide(name.replace("_", " ").upper(), width))
            for y, row in enumerate(self.rows[self._top : self._top + room], start=1):
                here = (self._top + y - 1, number) == (self.row, self.column)
                row[number].draw(area.sub(x, y, width, 1), focused=here)
            if name == self.total:
                area.text(x, area.height - 1, elide(str(self.sum()), width))
                area.text(0, area.height - 1, "TOTAL")
            x += width + 1

    def _on_mouse(self, event: Mouse) -> bool:
        if event.kind == "wheel":
            self.row = max(0, min(self.row + event.lines, len(self.rows) - 1))
        elif event.kind == "press":
            row = self._top + event.y - 1
            if event.y >= 1 and 0 <= row < len(self.rows):
                self.row = row
                self.column = max(bisect_right(self._starts, event.x) - 1, 0)
        return False

    def on_key(self, key: Key) -> bool:
        """RETURN goes down, and makes a new row at the end. TAB goes across."""
        if key.name == "up":
            self.row = max(self.row - 1, 0)
        elif key.name in ("down", "enter"):
            if self.row + 1 == len(self.rows) and key.name == "enter":
                self.insert_row(self.row + 1)
                self.column = 0
            self.row = min(self.row + 1, len(self.rows) - 1)
        elif key.name in ("tab", "shift+tab"):
            at = self.row * len(self.columns) + self.column
            at += 1 if key.name == "tab" else -1
            at = max(0, min(at, len(self.rows) * len(self.columns) - 1))
            self.row, self.column = divmod(at, len(self.columns))
        else:
            return self.cell.on_key(key)
        return True


class FormScreen(Screen):
    """A form and a way to finish it. The result is a dict of the answers.

    Override ``save(values)`` to do something else; return a sentence if it failed.
    """

    help_text = (
        "Fill in the fields. RETURN, TAB and the arrows move. In a field with a choice, "
        "the left and right arrows change it and RETURN lists everything."
    )

    def __init__(
        self,
        title: str,
        items: Sequence[Field | Heading],
        values: Mapping[str, Any] | None = None,
        mask: str = "",
    ) -> None:
        self.title = title
        self.form = Form(items, mask=mask)
        if values:
            self.form.fill(values)

    def save(self, values: dict[str, Any]) -> str:
        """Called with good answers. Return what went wrong, or "" to finish."""
        return ""

    def draw(self, area: Area) -> None:
        self.form.draw(area.sub(1, 1, area.width - 2, area.height - 1))

    def hint(self) -> str:
        return self.form.field.help

    def status(self) -> str:
        return f"{self.form.index + 1} of {len(self.form.fields)}"

    def unsaved(self) -> bool:
        return self.form.modified

    def on_key(self, key: Key) -> None:
        field = self.form.field
        if key.name == "enter":
            if not field.open(self, self.form.note_change):
                self.form.move(1)
                if self.form.field is field:
                    self.say("That was the last field. ^S saves")
        else:
            self.form.on_key(key)
        if self.form.field is not field and (words := field.problem()):
            self.say(words)

    @command("ctrl+s", "Save")
    def finish(self) -> None:
        problem = self.form.first_problem()
        values = self.form.values()
        problem = problem or self.save(values)
        if problem:
            self.say(problem)
            return
        self.form.settled()
        self.close(values)

    @command("ctrl+v", "Paste")
    def paste(self) -> None:
        if isinstance(self.form.field, TextField):
            self.form.field.paste(self.app.clipboard.get())
            self.form.note_change()
