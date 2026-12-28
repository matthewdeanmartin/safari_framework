"""Looking for free books at Project Gutenberg."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path

from safari_apps.reader import gutenberg
from safari_apps.reader.gutenberg import Details, Entry, Listing
from safari_ui import (
    Area,
    Key,
    ListBox,
    Paragraph,
    Picker,
    Screen,
    TextView,
    column,
    command,
    elide,
)

__all__ = ["BookPage", "Catalog", "Categories", "bar"]

MEASURE = 66
Fetch = Callable[[], Listing]
Read = Callable[[Path], None]


def bar(part: float, width: int) -> str:
    """A bar drawn in eighths of a letter."""
    eighths = max(round(part * width * 8), 1)
    whole, rest = divmod(eighths, 8)
    return "█" * whole + ("", *"▏▎▍▌▋▊▉")[rest]


class Categories(Screen):
    title = "Project Gutenberg"
    help_text = (
        "Free books, out of copyright in the USA. Every list shows the most downloaded "
        "books first, which is the best guide to quality there is here. F finds a title "
        "or an author."
    )

    def __init__(self, folder: Path, read: Read) -> None:
        self.folder = folder
        self.read = read
        everything: list[tuple[str, Fetch]] = [("Top 100 yesterday", gutenberg.top)]
        self.list = ListBox(everything, row=self.row)
        for group, number, name in gutenberg.CATEGORIES:
            fetch = partial(gutenberg.category, number)
            self.list.items.append((f"{group}|{name}", fetch))

    @staticmethod
    def row(item: tuple[str, Fetch], width: int) -> str:
        group, _, name = item[0].rpartition("|")
        if width < 80:
            return elide(f" {name}", width)
        return f" {column(name, 46)}{elide(group, width - 48)}"

    def draw(self, area: Area) -> None:
        self.list.draw(area)

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Look")
    def look(self) -> None:
        if self.list.selected:
            name, fetch = self.list.selected
            self._open(name.rpartition("|")[2], fetch)

    def _open(self, title: str, fetch: Fetch) -> None:
        catalog = Catalog(title, fetch, self.folder, self.read)
        self.open(catalog)
        catalog.begin()

    @command("f", "Find")
    def find(self) -> None:
        self.ask("Title or author?", self._find)

    def _find(self, words: str) -> None:
        if words.strip():
            self._open(f"Found: {words}", partial(gutenberg.search, words.strip()))


class Catalog(Screen):
    help_text = (
        "Most downloaded first. The number and the bar say how often each book was "
        "fetched in the last 30 days, or yesterday for the top 100. M gets more."
    )

    def __init__(self, title: str, fetch: Fetch, folder: Path, read: Read) -> None:
        self.title = title
        self.fetch = fetch
        self.folder = folder
        self.read = read
        self.listing = Listing([])
        self.list = ListBox[Entry](row=self.row)

    def begin(self) -> None:
        self.work("Asking Project Gutenberg", self.fetch, self.arrived)

    def arrived(self, listing: Listing) -> None:
        first = len(self.list.items)
        self.listing = listing
        self.list.set_items([*self.list.items, *listing.entries], first)
        if not self.list.items:
            self.say("Nothing by that name")

    def row(self, entry: Entry, width: int) -> str:
        count = entry.downloads
        most = max((e.downloads or 0 for e in self.list.items), default=0)
        if width < 80:
            number = "" if count is None else f"{count:,}"
            return f"{column(entry.title, width - 9)} {number:>7} "
        if count is None:
            return f"{column(entry.title, 50)} {column(entry.author, width - 52)}"
        words = f"{column(entry.title, 40)} {column(entry.author, 20)} {count:>8,} "
        return words + bar(count / max(most, 1), width - len(words) - 1)

    def status(self) -> str:
        return f"{len(self.list.items)} books" if self.list.items else ""

    def draw(self, area: Area) -> None:
        self.list.draw(area)

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Look")
    def look(self) -> None:
        if entry := self.list.selected:
            self.work(
                "Asking about the book",
                partial(gutenberg.details, entry.number),
                lambda book: self.open(BookPage(book, self.folder, self.read)),
            )

    @command("m", "More")
    def more(self) -> None:
        if self.listing.more is None:
            self.say("That is everything")
        else:
            self.work("Getting more", self.listing.more, self.arrived)


class BookPage(Screen):
    help_text = (
        "About a book. RETURN fetches it, puts it on your shelf and opens it. L lists "
        "other popular books on one of its subjects."
    )

    def __init__(self, book: Details, folder: Path, read: Read) -> None:
        self.book = book
        self.folder = folder
        self.read = read
        self.title = book.title
        page = [Paragraph(book.title, ((0, len(book.title), "bold"),))]
        page += [Paragraph(book.author), Paragraph()]
        if book.downloads is not None:
            times = f"Fetched {book.downloads:,} times in the last 30 days"
            page += [Paragraph(times), Paragraph()]
        if book.summary:
            page += [Paragraph(book.summary), Paragraph()]
        if book.reading_level:
            page += [Paragraph(book.reading_level), Paragraph()]
        for _, name in book.subjects:
            page.append(Paragraph(name, first="•  ", rest="   "))
        self.view = TextView(page, MEASURE)

    def draw(self, area: Area) -> None:
        self.view.draw(area)

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)

    @command("enter", "Get")
    def get(self) -> None:
        job = partial(gutenberg.download, self.book, self.folder)
        self.work("Fetching the book", job, self.read)

    @command("l", "Like this")
    def similar(self) -> None:
        if not self.book.subjects:
            self.say("No subjects are listed for this book")
            return

        def go(subject: tuple[int, str]) -> None:
            fetch = partial(gutenberg.subject, subject[0])
            catalog = Catalog(subject[1], fetch, self.folder, self.read)
            self.open(catalog)
            catalog.begin()

        subjects = Picker(
            "More like this", self.book.subjects, lambda s, w: elide(s[1], w)
        )
        self.open(subjects, go)
