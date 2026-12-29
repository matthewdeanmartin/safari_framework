"""Card files: an ordinary CSV file, and beside it a note on what kind each field is.

No UI here. Answers are kept as text, exactly as they stand in the CSV file.
"""

from __future__ import annotations

import csv
import fnmatch
import io
import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from safari_ui import write_safely

__all__ = ["KINDS", "Card", "CardFile", "CardProblem", "Column", "matches", "sort_key"]

KINDS = ("Text", "Number", "Money", "Date", "Yes or no", "Choice", "Notes")
Card = dict[str, str]


class CardProblem(Exception):
    """Something the user should be told, in words meant for them."""


@dataclass
class Column:
    name: str
    kind: str = "Text"
    choices: str = ""
    """For a Choice: the words, with commas between them."""

    @property
    def words(self) -> list[str]:
        return [word.strip() for word in self.choices.split(",") if word.strip()]


@dataclass
class CardFile:
    path: Path
    columns: list[Column]
    cards: list[Card] = field(default_factory=list)
    delimiter: str = ","
    _stamp: tuple[int, int] | None = None

    @property
    def form_path(self) -> Path:
        return self.path.with_suffix(".form.json")

    @classmethod
    def create(cls, path: Path, columns: Sequence[Column]) -> CardFile:
        if path.exists():
            raise CardProblem(f"{path.name} already exists")
        made = cls(path, list(columns))
        made.save()
        return made

    @classmethod
    def load(cls, path: Path) -> CardFile:
        try:
            raw = path.read_bytes()
            stamp = _stamp(path)
        except OSError as error:
            raise CardProblem(f"Cannot open {path.name}: {error.strerror}") from error
        if b"\0" in raw:
            raise CardProblem(f"{path.name} is not a CSV file")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")  # as older programs write it
        delimiter = _delimiter(text)
        try:
            rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
        except csv.Error as error:
            raise CardProblem(f"{path.name} is not a CSV file: {error}") from error
        rows = [row for row in rows if any(cell.strip() for cell in row)]
        if not rows:
            raise CardProblem(f"{path.name} is empty")
        width = max(len(row) for row in rows)
        names = _names(rows[0], width)
        cards = [
            dict(zip(names, [*row, *[""] * (width - len(row))], strict=True))
            for row in rows[1:]
        ]
        made = cls(path, [Column(name) for name in names], cards, delimiter, stamp)
        made._read_form()
        return made

    def _read_form(self) -> None:
        """What kind each field is, or a guess that notes have several lines."""
        known: dict[str, Column] = {}
        try:
            for row in json.loads(self.form_path.read_text(encoding="utf-8")):
                column = Column(str(row["name"]), str(row["kind"]), str(row["choices"]))
                if column.kind in KINDS:
                    known[column.name] = column
        except OSError, ValueError, KeyError, TypeError:
            pass
        for number, column in enumerate(self.columns):
            if column.name in known:
                self.columns[number] = known[column.name]
            elif any("\n" in card[column.name] for card in self.cards):
                column.kind = "Notes"

    def save(self) -> None:
        if self._stamp and self.path.exists() and _stamp(self.path) != self._stamp:
            raise CardProblem("Another program changed this file. Please open it again")
        out = io.StringIO(newline="")
        names = [column.name for column in self.columns]
        writer = csv.DictWriter(out, names, delimiter=self.delimiter)
        writer.writeheader()
        writer.writerows(self.cards)
        form = json.dumps([asdict(column) for column in self.columns], indent=1)
        try:
            write_safely(self.path, out.getvalue().encode("utf-8-sig"))
            write_safely(self.form_path, form.encode("utf-8"))
            self._stamp = _stamp(self.path)
        except OSError as error:
            raise CardProblem(f"Not saved: {error.strerror}") from error

    def change_columns(
        self, columns: Sequence[Column], renamed: Mapping[str, str]
    ) -> None:
        """Use these fields from now on. ``renamed`` maps new names to old ones."""
        self.cards = [
            {c.name: card.get(renamed.get(c.name, c.name), "") for c in columns}
            for card in self.cards
        ]
        self.columns = list(columns)

    def find(self, wanted: Mapping[str, str]) -> list[Card]:
        """The cards that fit every criterion."""
        return [
            card
            for card in self.cards
            if all(matches(rule, card[name]) for name, rule in wanted.items() if rule)
        ]


def _stamp(path: Path) -> tuple[int, int]:
    found = path.stat()
    return found.st_mtime_ns, found.st_size


def _delimiter(text: str) -> str:
    first = text.partition("\n")[0]
    return max(",;\t", key=first.count)


def _names(header: Sequence[str], width: int) -> list[str]:
    """Every column needs a name of its own."""
    names: list[str] = []
    for number in range(width):
        name = " ".join(header[number].split()) if number < len(header) else ""
        name = name or f"Field {number + 1}"
        unique, count = name, 2
        while unique in names:
            unique, count = f"{name} {count}", count + 1
        names.append(unique)
    return names


# -- finding and sorting -----------------------------------------------------


def _fold(text: str) -> str:
    """Without case and accents, so that dvorak finds Dvořák."""
    letters = unicodedata.normalize("NFKD", text.strip())
    return "".join(c for c in letters if not unicodedata.combining(c)).casefold()


def sort_key(text: str) -> tuple[int, Decimal, str]:
    """Numbers and amounts first, by size; then words, by letter; then nothing.

    Dates written year first sort correctly as words.
    """
    plain = text.strip()
    if not plain:
        return 2, Decimal(0), ""
    try:
        number = Decimal(plain.replace(",", "").lstrip("$€£"))
    except InvalidOperation:
        return 1, Decimal(0), _fold(plain)
    if not number.is_finite():  # Nan is somebody's grandmother, not a number
        return 1, Decimal(0), _fold(plain)
    return 0, number, ""


_COMPARE = re.compile(r"(<=|>=|<|>|=|!)\s*(.*)", re.DOTALL)


def matches(rule: str, text: str) -> bool:
    """Whether an answer fits what was asked for.

    ``reno`` is anywhere in it, ``=reno`` is all of it, ``!reno`` is not in it, ``r*o``
    has wildcards, ``>100`` and ``<=2026-01-31`` compare, ``=`` alone means empty, and
    ``reno | elko`` is either.
    """
    if "|" in rule:
        return any(matches(part, text) for part in rule.split("|") if part.strip())
    rule = rule.strip()
    if found := _COMPARE.fullmatch(rule):
        sign, wanted = found[1], found[2]
        if sign == "=":
            return _fold(wanted) == _fold(text)
        if sign == "!":
            return not matches(wanted or "=", text)
        if not text.strip():
            return False
        left, right = sort_key(text), sort_key(wanted)
        if left[0] != right[0]:
            return False  # a number and a word cannot be compared
        return {
            "<": left < right,
            ">": left > right,
            "<=": left <= right,
            ">=": left >= right,
        }[sign]
    if "*" in rule or "?" in rule:
        return fnmatch.fnmatchcase(_fold(text), _fold(rule).replace("[", "[[]"))
    return _fold(rule) in _fold(text)


def today() -> str:
    return f"{date.today():%B} {date.today().day}, {date.today().year}"
