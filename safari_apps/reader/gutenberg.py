"""Free books from Project Gutenberg, most popular first.

Uses the site's own category pages and its catalog feed for reading apps (OPDS). One
page is fetched for each thing the user asks for, never ahead of time.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote_plus, urljoin, urlsplit
from xml.etree import ElementTree

import requests

from safari_apps.reader.books import BookProblem
from safari_ui import plain, write_safely

__all__ = [
    "CATEGORIES",
    "Details",
    "Entry",
    "Listing",
    "category",
    "details",
    "download",
    "search",
    "subject",
    "top",
]

SITE = "https://www.gutenberg.org"
TIMEOUT = 25
PAGE_LIMIT = 5_000_000
BOOK_LIMIT = 80_000_000
PER_PAGE = 25

# From https://www.gutenberg.org/ebooks/categories, 2026-12-28: (group, number, name)
CATEGORIES = [
    ("Literature", 644, "Adventure"),
    ("Literature", 654, "American Literature"),
    ("Literature", 653, "British Literature"),
    ("Literature", 652, "French Literature"),
    ("Literature", 651, "German Literature"),
    ("Literature", 650, "Russian Literature"),
    ("Literature", 649, "Classics of Literature"),
    ("Literature", 643, "Biographies"),
    ("Literature", 645, "Novels"),
    ("Literature", 634, "Short Stories"),
    ("Literature", 637, "Poetry"),
    ("Literature", 642, "Plays/Films/Dramas"),
    ("Literature", 639, "Romance"),
    ("Literature", 638, "Science-Fiction & Fantasy"),
    ("Literature", 640, "Crime, Thrillers & Mystery"),
    ("Literature", 646, "Mythology, Legends & Folklore"),
    ("Literature", 641, "Humour"),
    ("Literature", 636, "Children & Young Adult Reading"),
    ("Literature", 633, "Literature - Other"),
    ("Science & Technology", 671, "Engineering & Technology"),
    ("Science & Technology", 672, "Mathematics"),
    ("Science & Technology", 667, "Science - Physics"),
    ("Science & Technology", 668, "Science - Chemistry/Biochemistry"),
    ("Science & Technology", 669, "Science - Biology"),
    ("Science & Technology", 670, "Science - Earth/Agricultural/Farming"),
    ("Science & Technology", 673, "Research Methods/Statistics/Information Sys"),
    ("Science & Technology", 685, "Environmental Issues"),
    ("History", 656, "History - American"),
    ("History", 657, "History - British"),
    ("History", 658, "History - European"),
    ("History", 659, "History - Ancient"),
    ("History", 660, "History - Medieval/Middle Ages"),
    ("History", 661, "History - Early Modern (c. 1450-1750)"),
    ("History", 662, "History - Modern (1750+)"),
    ("History", 663, "History - Religious"),
    ("History", 664, "History - Royalty"),
    ("History", 665, "History - Warfare"),
    ("History", 666, "History - Schools & Universities"),
    ("History", 655, "History - Other"),
    ("History", 686, "Archaeology & Anthropology"),
    ("Social Sciences & Society", 695, "Business/Management"),
    ("Social Sciences & Society", 696, "Economics"),
    ("Social Sciences & Society", 689, "Law & Criminology"),
    ("Social Sciences & Society", 690, "Gender & Sexuality Studies"),
    ("Social Sciences & Society", 688, "Psychiatry/Psychology"),
    ("Social Sciences & Society", 693, "Sociology"),
    ("Social Sciences & Society", 694, "Politics"),
    ("Social Sciences & Society", 701, "Parenthood & Family Relations"),
    ("Social Sciences & Society", 700, "Old Age & the Elderly"),
    ("Arts & Culture", 675, "Art"),
    ("Arts & Culture", 674, "Architecture"),
    ("Arts & Culture", 677, "Music"),
    ("Arts & Culture", 676, "Fashion"),
    ("Arts & Culture", 698, "Journalism/Media/Writing"),
    ("Arts & Culture", 687, "Language & Communication"),
    ("Arts & Culture", 647, "Essays, Letters & Speeches"),
    ("Religion & Philosophy", 692, "Religion/Spirituality"),
    ("Religion & Philosophy", 691, "Philosophy & Ethics"),
    ("Lifestyle & Hobbies", 678, "Cooking & Drinking"),
    ("Lifestyle & Hobbies", 680, "Sports/Hobbies"),
    ("Lifestyle & Hobbies", 679, "How To ..."),
    ("Lifestyle & Hobbies", 648, "Travel Writing"),
    ("Lifestyle & Hobbies", 683, "Nature/Gardening/Animals"),
    ("Lifestyle & Hobbies", 703, "Sexuality & Erotica"),
    ("Health & Medicine", 681, "Health & Medicine"),
    ("Health & Medicine", 682, "Drugs/Alcohol/Pharmacology"),
    ("Health & Medicine", 684, "Nutrition"),
    ("Education & Reference", 697, "Encyclopedias/Dictionaries/Reference"),
    ("Education & Reference", 704, "Teaching & Education"),
    ("Education & Reference", 702, "Reports & Conference Proceedings"),
    ("Education & Reference", 699, "Journals"),
]


@dataclass(frozen=True)
class Entry:
    number: int
    title: str
    author: str = ""
    downloads: int | None = None
    """In the last 30 days, or yesterday for the top 100. The best sign of quality
    that Project Gutenberg has."""


@dataclass
class Listing:
    entries: list[Entry]
    more: Callable[[], Listing] | None = None


@dataclass
class Details:
    number: int
    title: str
    author: str
    epub: str
    downloads: int | None = None
    summary: str = ""
    reading_level: str = ""
    subjects: list[tuple[int, str]] = field(default_factory=list)


def _get(url: str, limit: int = PAGE_LIMIT) -> bytes:
    """Fetch from Project Gutenberg and nowhere else."""
    try:
        with requests.get(
            url, timeout=TIMEOUT, stream=True, headers={"User-Agent": "safari-reader"}
        ) as answer:
            place = urlsplit(answer.url)
            host = place.hostname or ""
            trusted = host == "gutenberg.org" or host.endswith(".gutenberg.org")
            if place.scheme != "https" or not trusted:
                raise BookProblem("Project Gutenberg sent us somewhere else")
            if answer.status_code == 404:
                raise BookProblem("Project Gutenberg does not have that")
            answer.raise_for_status()
            found = bytearray()
            for part in answer.iter_content(65536):
                found += part
                if len(found) > limit:
                    raise BookProblem("That is too large to fetch")
            return bytes(found)
    except requests.HTTPError as error:
        raise BookProblem("Project Gutenberg is having trouble") from error
    except requests.RequestException as error:
        raise BookProblem("Cannot reach Project Gutenberg") from error


class _Shelf(HTMLParser):
    """Reads the books on a category page, with their download counts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.entries: list[Entry] = []
        self.following = ""
        self._number = 0
        self._words: dict[str, str] = {}
        self._part = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = {key: value or "" for key, value in attrs}
        kind, link = found.get("class", ""), found.get("href", "")
        if tag == "li":
            self._finish()
        elif tag == "a":
            if match := re.fullmatch(r"/ebooks/(\d+)", link):
                self._number = int(match[1])
            elif "start_index=" in link and found.get("title", "").startswith(
                "Go to the next"
            ):
                self.following = link
        elif tag == "span":
            self._part = kind if kind in ("title", "subtitle", "extra") else ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "span":
            self._part = ""

    def handle_data(self, data: str) -> None:
        if self._part:
            self._words[self._part] = self._words.get(self._part, "") + data

    def close(self) -> None:
        super().close()
        self._finish()

    def _finish(self) -> None:
        if self._number and "title" in self._words:
            count = re.search(r"([\d,]+) downloads", self._words.get("extra", ""))
            self.entries.append(
                Entry(
                    self._number,
                    plain(" ".join(self._words["title"].split())),
                    plain(" ".join(self._words.get("subtitle", "").split())),
                    int(count[1].replace(",", "")) if count else None,
                )
            )
        self._number, self._words = 0, {}


def _shelf(path: str, start: int) -> Listing:
    sign = "&" if "?" in path else "?"
    url = f"{SITE}{path}{sign}sort_order=downloads"
    if start > 1:
        url += f"&start_index={start}"
    reader = _Shelf()
    reader.feed(_get(url).decode("utf-8", errors="replace"))
    reader.close()
    full = len(reader.entries) >= PER_PAGE
    more = (
        (lambda: _shelf(path, start + PER_PAGE)) if full or reader.following else None
    )
    return Listing(reader.entries, more)


def category(number: int) -> Listing:
    """The most downloaded books of a category."""
    return _shelf(f"/ebooks/bookshelf/{number}", 1)


def subject(number: int) -> Listing:
    """The most downloaded books on a subject."""
    return _shelf(f"/ebooks/subject/{number}", 1)


def top() -> Listing:
    """What everyone was reading yesterday."""
    page = _get(f"{SITE}/browse/scores/top").decode("utf-8", errors="replace")
    part = page.partition('id="books-last1"')[2].partition("<h2")[0]
    entries = []
    for match in re.finditer(r'<a href="/ebooks/(\d+)">([^<]+)\((\d+)\)</a>', part):
        name = plain(" ".join(unescape(match[2]).split()))
        title, by, author = name.rpartition(" by ")
        if not by:
            title, author = name, ""
        entries.append(Entry(int(match[1]), title, author, int(match[3])))
    if not entries:
        raise BookProblem("The list of popular books has changed its shape")
    return Listing(entries)


def search(words: str, start: int = 1) -> Listing:
    """Titles and authors, most popular first. This feed does not say how popular."""
    url = f"{SITE}/ebooks/search.opds/?query={quote_plus(words)}&sort_order=downloads"
    if start > 1:
        url += f"&start_index={start}"
    entries = []
    for entry in _feed(url).findall("{*}entry"):
        match = re.search(r"/ebooks/(\d+)\.opds", entry.findtext("{*}id") or "")
        if match:
            title = plain((entry.findtext("{*}title") or "").strip())
            author = plain((entry.findtext("{*}content") or "").strip())
            entries.append(Entry(int(match[1]), title, author))
    full = len(entries) >= PER_PAGE
    more = (lambda: search(words, start + PER_PAGE)) if full else None
    return Listing(entries, more)


def _feed(url: str) -> ElementTree.Element:
    try:
        return ElementTree.fromstring(_get(url))
    except ElementTree.ParseError as error:
        raise BookProblem("Project Gutenberg gave an answer we cannot read") from error


def details(number: int) -> Details:
    feed = _feed(f"{SITE}/ebooks/{number}.opds")
    entry = feed.find("{*}entry")
    if entry is None:
        raise BookProblem("Project Gutenberg does not have that")
    notes: dict[str, str] = {}
    for paragraph in entry.findall("{*}content//{*}p"):
        name, colon, words = " ".join("".join(paragraph.itertext()).split()).partition(
            ":"
        )
        if colon:
            notes.setdefault(name, plain(words.strip()))
    epub = ""
    subjects = []
    for link in entry.findall("{*}link"):
        href = link.attrib.get("href", "")
        if link.attrib.get("type") == "application/epub+zip" and not epub:
            epub = urljoin(SITE, href)
        if match := re.search(r"/ebooks/subject/(\d+)\.opds", href):
            name = link.attrib.get("title", "").removeprefix("On ").rstrip("…")
            subjects.append((int(match[1]), plain(name)))
    if not epub:
        raise BookProblem("This one is not available as a book to read")
    count = re.search(r"\d+", notes.get("Downloads", "").replace(",", ""))
    author = notes.get("Author", "")
    return Details(
        number,
        plain((entry.findtext("{*}title") or "Untitled").strip()),
        author,
        epub,
        int(count[0]) if count else None,
        notes.get("Summary", ""),
        notes.get("Reading Level", ""),
        subjects,
    )


def download(book: Details, folder: Path) -> Path:
    """Fetch the EPUB, unless it is here already."""
    name = re.sub(r"[^\w -]+", "", book.title).strip()[:60] or "book"
    path = folder / f"{name} ({book.number}).epub"
    if path.exists():
        return path
    raw = _get(book.epub, BOOK_LIMIT)
    if not raw.startswith(b"PK"):
        raise BookProblem("What came was not a book")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        write_safely(path, raw)
    except OSError as error:
        raise BookProblem(f"The book was not kept: {error.strerror}") from error
    return path
