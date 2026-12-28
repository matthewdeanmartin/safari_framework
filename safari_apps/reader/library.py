"""Which books you have opened, and where you were in each. No UI here."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from safari_ui import write_safely

__all__ = ["Library", "Place", "Record"]


@dataclass(frozen=True, order=True)
class Place:
    """A spot in a book that does not depend on the size of the screen."""

    chapter: int = 0
    paragraph: int = 0
    letter: int = 0


@dataclass
class Record:
    path: str
    title: str
    author: str = ""
    place: Place = field(default_factory=Place)
    percent: int = 0
    marks: list[tuple[Place, str]] = field(default_factory=list)
    """Bookmarks: the place, and the words found there."""


class Library:
    """Most recently read first. Books stay where they are; only paths are kept."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self.records: list[Record] = []
        try:
            for row in json.loads(path.read_text(encoding="utf-8")):
                marks = [(Place(*place), str(words)) for place, words in row["marks"]]
                self.records.append(
                    Record(
                        str(row["path"]),
                        str(row["title"]),
                        str(row["author"]),
                        Place(*(int(n) for n in row["place"])),
                        int(row["percent"]),
                        marks,
                    )
                )
        except OSError, ValueError, KeyError, TypeError:
            pass  # losing the list is a nuisance, not a reason to stop

    def record(self, path: Path, title: str, author: str) -> Record:
        """The record of a book, moved to the front."""
        wanted = str(path.resolve())
        found = next((r for r in self.records if r.path == wanted), None)
        if found is None:
            found = Record(wanted, title, author)
        else:
            self.records.remove(found)
            found.title, found.author = title, author
        self.records.insert(0, found)
        return found

    def forget(self, record: Record) -> None:
        self.records.remove(record)

    def save(self) -> None:
        def flat(place: Place) -> list[int]:
            return [place.chapter, place.paragraph, place.letter]

        rows = []
        for record in self.records:
            row = asdict(record)
            row["place"] = flat(record.place)
            row["marks"] = [[flat(place), words] for place, words in record.marks]
            rows.append(row)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        write_safely(self._path, json.dumps(rows, indent=1).encode("utf-8"))
