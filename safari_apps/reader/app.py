"""Safari Reader: a book, a page, and your place in it."""

from __future__ import annotations

import sys
from functools import partial
from pathlib import Path

from safari_apps.reader.books import SUFFIXES, Book, BookProblem, Chapter, open_book
from safari_apps.reader.gutenberg import Details, Entry, Listing
from safari_apps.reader.library import Library, Place, Record
from safari_apps.reader.shop import BookPage, Catalog, Categories
from safari_ui import (
    App,
    AppInfo,
    Area,
    Key,
    ListBox,
    Mouse,
    Paragraph,
    Picker,
    Row,
    Screen,
    column,
    command,
    data_folder,
    elide,
    lay_out,
    run,
)

__all__ = ["APP", "build", "main", "samples"]

MEASURE = 64  # letters in a comfortable line
WORDS_A_MINUTE = 230


class BookScreen(Screen):
    help_text = (
        "SPACE or the right arrow turns the page, the left arrow turns back. Your place "
        "is kept by itself. T lists the chapters."
    )

    def __init__(self, book: Book, record: Record, library: Library) -> None:
        self.book = book
        self.record = record
        self.library = library
        self.title = book.title
        self.place = self._valid(record.place)
        self._size = (MEASURE, 20)
        self._laid: tuple[int, int, list[Row]] = (-1, 0, [])
        self._needle = ""
        self._words = [chapter.words for chapter in book.chapters]

    def _valid(self, place: Place) -> Place:
        """The book may have changed since the place was kept."""
        chapter = min(place.chapter, len(self.book.chapters) - 1)
        last = len(self.book.chapters[chapter].paragraphs) - 1
        same = chapter == place.chapter and place.paragraph <= last
        return place if same else Place(chapter)

    # -- pages -----------------------------------------------------------

    def _rows(self) -> list[Row]:
        chapter, width = self.place.chapter, self._size[0]
        if self._laid[:2] != (chapter, width):
            rows = lay_out(self.book.chapters[chapter].paragraphs, width)
            self._laid = (chapter, width, rows)
        return self._laid[2]

    def _pages(self) -> list[int]:
        """The first row of each page. A page never begins with an empty row."""
        rows, height = self._rows(), self._size[1]
        starts: list[int] = []
        at = 0
        while at < len(rows):
            if not rows[at].paragraph.text and starts:
                at += 1
                continue
            starts.append(at)
            at += height
        return starts or [0]

    def _page(self) -> tuple[int, list[int]]:
        """The number of the page that holds our place, and all pages."""
        rows, pages = self._rows(), self._pages()
        wanted = (self.place.paragraph, self.place.letter)
        page = 0
        for number, start in enumerate(pages):
            if (rows[start].number, rows[start].start) <= wanted:
                page = number
        return page, pages

    def _go_to_page(self, number: int) -> None:
        row = self._rows()[self._pages()[number]]
        self.go(Place(self.place.chapter, row.number, row.start))

    def go(self, place: Place) -> None:
        self.place = self.record.place = self._valid(place)
        self.record.percent = self.percent()

    def turn(self, by: int) -> None:
        page, pages = self._page()
        if 0 <= page + by < len(pages):
            self._go_to_page(page + by)
        elif by > 0 and self.place.chapter + 1 < len(self.book.chapters):
            self.go(Place(self.place.chapter + 1))
        elif by < 0 and self.place.chapter > 0:
            self.go(Place(self.place.chapter - 1))
            self._go_to_page(len(self._pages()) - 1)
        elif by > 0:
            self.record.percent = 100
            self.say("The end")
        else:
            self.say("This is the first page")

    def percent(self) -> int:
        page, pages = self._page()
        done = sum(self._words[: self.place.chapter])
        done += self._words[self.place.chapter] * page // len(pages)
        return 100 * done // max(sum(self._words), 1)

    def status(self) -> str:
        page, pages = self._page()
        words = self._words[self.place.chapter] * (len(pages) - page) // len(pages)
        minutes = max(round(words / WORDS_A_MINUTE), 1)
        return f"{self.percent()}%  {minutes} min left in chapter"

    def draw(self, area: Area) -> None:
        width = min(MEASURE, area.width - 2)
        self._size = (width, area.height)
        page = area.sub((area.width - width) // 2, 0, width, area.height)
        area.mouse(self._on_mouse)
        number, pages = self._page()
        end = pages[number + 1] if number + 1 < len(pages) else len(self._rows())
        rows = self._rows()[pages[number] : end]
        for y, row in enumerate(rows[: area.height]):
            row.draw(page, y)

    def _on_mouse(self, event: Mouse) -> bool:
        """Click the right half to go on and the left half to go back."""
        if event.kind == "wheel":
            self.turn(1 if event.lines > 0 else -1)
        elif event.kind == "press":
            self.turn(1 if event.x >= self._size[0] // 2 else -1)
        return False

    def on_key(self, key: Key) -> None:
        if key.name in ("space", "right", "pagedown", "down", "enter"):
            self.turn(1)
        elif key.name in ("left", "pageup", "up", "backspace"):
            self.turn(-1)
        elif key.name == "home":
            self.go(Place(self.place.chapter))
        elif key.name == "end":
            self._go_to_page(len(self._pages()) - 1)

    # -- commands --------------------------------------------------------

    @command("n", "Next")
    def next(self) -> None:
        self.turn(1)

    @command("p", "Previous")
    def previous(self) -> None:
        self.turn(-1)

    @command("t", "Contents")
    def contents(self) -> None:
        chapters = list(enumerate(self.book.chapters))

        def row(item: tuple[int, Chapter], width: int) -> str:
            here = ">" if item[0] == self.place.chapter else " "
            return elide(f"{here} {item[1].title}", width)

        picker = Picker("Contents", chapters, row)
        picker.list.index = self.place.chapter
        self.open(picker, lambda item: self.go(Place(item[0])))

    @command("b", "Bookmark")
    def bookmark(self) -> None:
        """Mark this page, or take its mark away."""
        page, pages = self._page()
        kept = [m for m in self.record.marks if not self._on_page(m[0], page, pages)]
        if len(kept) < len(self.record.marks):
            self.record.marks = kept
            self.say("Bookmark removed")
            return
        row = self._rows()[pages[page]]
        words = " ".join(row.paragraph.text[row.start :].split())[:80]
        place = Place(self.place.chapter, row.number, row.start)
        self.record.marks = sorted([*kept, (place, words)])
        self.say("Bookmarked")

    def _on_page(self, place: Place, page: int, pages: list[int]) -> bool:
        if place.chapter != self.place.chapter:
            return False
        rows = self._rows()

        def begins(number: int) -> tuple[int, int]:
            return rows[pages[number]].number, rows[pages[number]].start

        at = (place.paragraph, place.letter)
        last = page + 1 >= len(pages)
        return begins(page) <= at and (last or at < begins(page + 1))

    @command("m", "Bookmarks")
    def bookmarks(self) -> None:
        if not self.record.marks:
            self.say("No bookmarks. B makes one")
            return
        self.open(
            Picker("Bookmarks", self.record.marks, lambda m, w: elide(m[1], w)),
            lambda mark: self.go(mark[0]),
        )

    @command("f", "Find")
    def find(self) -> None:
        self.ask("Find?", self._find, self._needle)

    def _find(self, needle: str) -> None:
        self._needle = needle.strip()
        self.find_next()

    @command("g", "Again")
    def find_next(self) -> None:
        """Look from the next page on, to the end of the book."""
        if not self._needle:
            self.find()
            return
        needle = self._needle.casefold()
        page, pages = self._page()
        if page + 1 < len(pages):
            row = self._rows()[pages[page + 1]]
            start = Place(self.place.chapter, row.number, row.start)
        else:
            start = Place(self.place.chapter + 1)
        for number in range(start.chapter, len(self.book.chapters)):
            paragraphs = self.book.chapters[number].paragraphs
            for at, paragraph in enumerate(paragraphs):
                if (number, at) < (start.chapter, start.paragraph):
                    continue
                here = (number, at) == (start.chapter, start.paragraph)
                begin = start.letter if here else 0
                found = paragraph.text.casefold().find(needle, begin)
                if found >= 0:
                    self.go(Place(number, at, min(found, len(paragraph.text))))
                    self.say("Found on this page")
                    return
        self.say("Not found from here to the end")

    # -- keeping the place -----------------------------------------------

    def idle(self) -> None:
        try:
            self.library.save()
        except OSError as error:
            self.say(f"Your place was not kept: {error.strerror}")

    def closed(self) -> None:
        self.idle()


def record_row(record: Record, width: int) -> str:
    done = "new" if not record.percent else f"{record.percent}%"
    if width < 80:
        return f"{column(record.title, width - 6)} {done:>4} "
    author = column(record.author, 24)
    return f"{column(record.title, width - 32)} {author} {done:>4}  "


class Shelf(Screen):
    title = "Safari Reader"
    help_text = (
        "The books you have opened, latest first. RETURN goes on reading where you were. "
        "O opens EPUB, HTML, Markdown and text files. Safari DOS can open books too."
    )

    def __init__(self, library: Library) -> None:
        self.library = library
        self.list = ListBox(library.records, row=record_row)

    def status(self) -> str:
        count = len(self.list.items)
        return f"{count} book" + "s" * (count != 1)

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        elif not self.busy:
            area.text(1, 1, "The shelf is empty.")
            area.text(1, 3, "G gets free books: Project Gutenberg.")
            area.text(1, 4, "O opens a book by its file name.")
            area.text(1, 5, "L looks for books in a folder.")

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Read")
    def read(self) -> None:
        if self.list.selected:
            self.load(Path(self.list.selected.path))

    @command("o", "Open")
    def ask_name(self) -> None:
        self.ask("Which file?", self._named)

    def _named(self, name: str) -> None:
        if name.strip():
            self.load(Path(name.strip().strip('"')).expanduser())

    def load(self, path: Path) -> None:
        self.work(
            "Opening the book", partial(open_book, path), partial(self.show, path)
        )

    def show(self, path: Path, book: Book) -> None:
        record = self.library.record(path, book.title, book.author)
        self.list.set_items(self.library.records)
        page = BookScreen(book, record, self.library)
        self.open(page)
        page.idle()  # on the shelf from now on, whatever happens

    @command("g", "Gutenberg")
    def gutenberg(self) -> None:
        self.open(Categories(data_folder("reader") / "books", self.load))

    @command("l", "Look")
    def look(self) -> None:
        likely = (Path.home() / "Calibre Library", Path.home() / "Downloads")
        folder = next((path for path in likely if path.is_dir()), Path.home())
        self.ask("Look in which folder?", self._look, str(folder))

    def _look(self, name: str) -> None:
        folder = Path(name.strip()).expanduser()

        def search() -> list[Path]:
            if not folder.is_dir():
                raise BookProblem(f"There is no folder {folder}")
            return sorted(folder.rglob("*.epub"), key=lambda p: p.name.lower())

        def found(paths: list[Path]) -> None:
            if not paths:
                self.say("No EPUB books there")
                return
            books = Picker("Books found", paths, lambda p, w: elide(p.stem, w))
            self.open(books, self.load)

        self.work("Looking for books", search, found)

    @command("d", "Take off")
    def forget(self) -> None:
        if record := self.list.selected:
            self.confirm(
                "Take it off the shelf? The file stays.", partial(self._drop, record)
            )

    def _drop(self, record: Record) -> None:
        self.library.forget(record)
        self.list.set_items(self.library.records, self.list.index)
        try:
            self.library.save()
        except OSError as error:
            self.say(f"Not saved: {error.strerror}")

    @command("q", "Quit")
    def leave(self) -> None:
        self.app.quit()


SAMPLE = (
    "It was the best of screens, it was the worst of screens, it was the age of forty "
    "columns, it was the age of eighty, it was the epoch of the cartridge, it was the "
    "epoch of the cassette, it was the season of Sound, it was the season of Silence."
)


def samples() -> list[Screen]:
    library = Library(Path())
    heading = Paragraph("The Period", ((0, 10, "bold"),))
    pages = [heading, Paragraph(), *[Paragraph(SAMPLE), Paragraph()] * 9]
    book = Book(
        "A Tale of Two Televisions", "C. Dixels", [Chapter("The Period", pages)]
    )
    record = Record("x", book.title, book.author, percent=41)
    library.records = [record, Record("y", "Great Explanations", "C. Dixels")]
    listed = [
        Entry(84, "Frankenstein; or, The modern Prometheus", "Mary Shelley", 113_381),
        Entry(345, "Dracula", "Bram Stoker", 73_047),
        Entry(35, "The Time Machine", "H. G. Wells", 42_349),
    ]
    catalog = Catalog("Science-Fiction & Fantasy", lambda: Listing([]), Path(), print)
    catalog.arrived(Listing(listed))
    details = Details(35, "The Time Machine", "Wells, H. G.", "", 42_349, SAMPLE)
    return [
        Shelf(library),
        BookScreen(book, record, library),
        Categories(Path(), print),
        catalog,
        BookPage(details, Path(), print),
    ]


def build(path: Path | None = None) -> App:
    shelf = Shelf(Library(data_folder("reader") / "library.json"))
    app = App("Safari Reader", shelf)
    if path and path.suffix.lower() in SUFFIXES:
        shelf.load(path)
    return app


ART = """
.11111...11111..
1.....1.1.....1.
1.222..1.222..1.
1......1......1.
1.2222.1.2222.1.
1......1......1.
1.222..1.2222.1.
1......1......1.
.11111.1.11111..
......111.......
"""

APP = AppInfo(
    "Safari Reader",
    "Read books, page by page",
    build,
    (".epub", ".html", ".htm"),
    art=ART,
)


def main() -> None:
    run(APP.start(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
