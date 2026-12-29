"""Opening books: EPUB, HTML, Markdown and plain text. No screens here.

Everything becomes chapters of paragraphs. HTML is the common path.
"""

from __future__ import annotations

import posixpath
import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from itertools import pairwise
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

from markdown_it import MarkdownIt

from safari_ui import Paragraph, Style, plain

__all__ = ["SUFFIXES", "Book", "BookProblem", "Chapter", "open_book"]

SUFFIXES = (".epub", ".html", ".htm", ".md", ".txt")
MEMBER_LIMIT = 30_000_000  # bytes, unpacked; a guard against booby-trapped files
FILE_LIMIT = 500_000_000


class BookProblem(Exception):
    """Something the user should be told, in words meant for them."""


@dataclass
class Chapter:
    title: str
    paragraphs: list[Paragraph]

    @property
    def words(self) -> int:
        return sum(len(p.text.split()) for p in self.paragraphs)


@dataclass
class Book:
    title: str
    author: str = ""
    chapters: list[Chapter] = field(default_factory=list)


# -- HTML --------------------------------------------------------------------

_BLOCKS = {
    *("address", "article", "aside", "blockquote", "body", "center", "dd", "div", "dl"),
    *("dt", "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6"),
    *("header", "hr", "li", "main", "nav", "ol", "p", "pre", "section", "table", "tr"),
    "ul",
}
_SKIP = {"head", "title", "script", "style", "svg", "math", "template", "rt", "rp"}
_VOID = {"br", "hr", "img", "meta", "link", "input", "col", "area", "base", "wbr"}
_BOLD, _ITALIC = {"b", "strong", "th"}, {"i", "em", "cite", "dfn", "var"}


class _Html(HTMLParser):
    """HTML to paragraphs. Headings are remembered, to find chapters in a long page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paragraphs: list[Paragraph] = []
        self.headings: list[tuple[int, int, str]] = []
        """(paragraph number, level, text)"""
        self.anchors: dict[str, int] = {}
        """The paragraph number of each place that a link can point to."""
        self._text = ""
        self._styles: list[tuple[int, int, Style]] = []
        self._starts: dict[str, list[int]] = {"bold": [], "underline": []}
        self._skip: list[str] = []
        self._lists: list[int | None] = []
        self._quotes = 0
        self._pre = 0
        self._bullet = ""
        self._heading = 0

    def handle_starttag(  # noqa: C901 - flat: one case for each kind of tag
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if self._skip or tag in _SKIP:
            if tag not in _VOID:
                self._skip.append(tag)
            return
        if tag in _BLOCKS:
            self._flush()
        found = dict(attrs)
        for name in (found.get("id"), found.get("name") if tag == "a" else None):
            if name:
                self.anchors.setdefault(name, len(self.paragraphs))
        if tag == "br":
            self._text = self._text.rstrip(" ") + "\n"
        elif tag == "hr":
            self._gap()
            self.paragraphs.append(Paragraph("* * *"))
            self._gap()
        elif tag == "img":
            if words := (found.get("alt") or "").strip():
                self._text += f"[Image: {words}]"
        elif tag in ("ul", "ol"):
            if not self._lists:
                self._gap()
            self._lists.append(1 if tag == "ol" else None)
        elif tag == "li":
            number = self._lists[-1] if self._lists else None
            self._bullet = "•  "
            if number is not None:
                self._bullet = f"{number}. ".ljust(3)
                self._lists[-1] = number + 1
        elif tag == "blockquote":
            self._gap()
            self._quotes += 1
        elif tag == "pre":
            self._gap()
            self._pre += 1
        elif tag in ("td", "th") and self._text.strip():
            self._text += "  "
        elif re.fullmatch("h[1-6]", tag):
            self._gap()
            self._heading = int(tag[1])
        elif tag == "p" and not self._lists:
            self._gap()
        self._style(tag, begin=True)

    def handle_endtag(self, tag: str) -> None:
        if self._skip:
            if tag in self._skip:  # also closes what was left open inside
                while self._skip.pop() != tag:
                    pass
            return
        self._style(tag, begin=False)
        if tag in _BLOCKS:
            self._flush()
        if tag in ("ul", "ol") and self._lists:
            self._lists.pop()
            if not self._lists:
                self._gap()
        elif tag == "blockquote" and self._quotes:
            self._quotes -= 1
            self._gap()
        elif tag == "pre" and self._pre:
            self._pre -= 1
            self._gap()
        elif re.fullmatch("h[1-6]", tag):
            self._heading = 0
            self._gap()
        elif tag == "p" and not self._lists:
            self._gap()

    def _style(self, tag: str, begin: bool) -> None:
        style: Style = "bold" if tag in _BOLD else "underline" if tag in _ITALIC else ""
        if not style:
            return
        if begin:
            self._starts[style].append(len(self._text))
        elif self._starts[style]:
            start = self._starts[style].pop()
            if start < len(self._text):
                self._styles.append((start, len(self._text), style))

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        data = plain(data.replace("\r\n", "\n").replace("\u00a0", " "))
        if self._pre:
            self._text += data.expandtabs(4)
            return
        data = re.sub(r"\s+", " ", data)
        if not self._text or self._text[-1] in " \n":
            data = data.removeprefix(" ")
        self._text += data

    def close(self) -> None:
        super().close()
        self._flush()

    def _gap(self) -> None:
        self._flush()
        if self.paragraphs and self.paragraphs[-1].text:
            self.paragraphs.append(Paragraph())

    def _flush(self) -> None:
        """End the paragraph that is being read, if it has any words."""
        text, styles = self._text, self._styles
        for style, starts in self._starts.items():  # still open: go on afterwards
            styles += [(s, len(text), style) for s in starts if s < len(text)]  # type: ignore[misc]
            self._starts[style] = [0] * len(starts)
        self._text, self._styles = "", []
        if not text.strip():
            return
        if self._heading:
            styles = [(0, len(text), "bold")]
            words = " ".join(text.split())
            self.headings.append((len(self.paragraphs), self._heading, words))
        depth = len(self._lists)
        rest = " " * (4 * self._quotes + 4 * bool(self._pre) + 3 * depth)
        first = rest
        if self._bullet:
            first = rest[: -len(self._bullet)] + self._bullet
            rest = " " * len(first)
            self._bullet = ""
        start = 0
        for line in text.strip("\n").split("\n"):
            end = start + len(line)
            inside = tuple(
                (max(a, start) - start, min(b, end) - start, style)
                for a, b, style in styles
                if a < end and b > start
            )
            self.paragraphs.append(Paragraph(line, inside, first, rest))
            first, start = rest, end + 1


def _read_html(html: str) -> _Html:
    reader = _Html()
    reader.feed(html)
    reader.close()
    while reader.paragraphs and not reader.paragraphs[-1].text:
        reader.paragraphs.pop()
    return reader


def _split(title: str, page: _Html) -> list[Chapter]:
    """Cut one long page into chapters at its main headings."""
    levels = [level for _, level, _ in page.headings]
    cut = next((n for n in (1, 2, 3) if levels.count(n) > 1), 0)
    marks = [(at, words) for at, level, words in page.headings if 0 < level <= cut]
    if not marks:
        return [Chapter(title, page.paragraphs)]
    chapters = []
    if marks[0][0] > 0:
        chapters.append(Chapter(title, page.paragraphs[: marks[0][0]]))
    ends = [at for at, _ in marks[1:]] + [len(page.paragraphs)]
    for (at, words), end in zip(marks, ends, strict=True):
        chapters.append(Chapter(words, page.paragraphs[at:end]))
    return chapters


# -- EPUB --------------------------------------------------------------------

_FONT_SCRAMBLING = {
    "http://www.idpf.org/2008/embedding",
    "http://ns.adobe.com/pdf/enc#RC",
}


class _Epub:
    def __init__(self, archive: zipfile.ZipFile) -> None:
        self._archive = archive

    def _bytes(self, name: str) -> bytes:
        info = self._archive.getinfo(name)
        if info.file_size > MEMBER_LIMIT:
            raise BookProblem("Part of this book is too large to open")
        return self._archive.read(info)

    def _xml(self, name: str) -> ElementTree.Element:
        return ElementTree.fromstring(self._bytes(name))

    def read(self, fallback: str) -> Book:
        self._refuse_locked()
        container = self._xml("META-INF/container.xml")
        rootfile = container.find(".//{*}rootfile")
        if rootfile is None:
            raise BookProblem("This EPUB has no contents")
        package_path = rootfile.attrib["full-path"]
        package = self._xml(package_path)
        folder = posixpath.dirname(package_path)

        def locate(href: str) -> str:
            path = posixpath.join(folder, unquote(href.partition("#")[0]))
            return posixpath.normpath(path)

        title = (package.findtext(".//{*}metadata/{*}title") or "").strip()
        people = [e.text or "" for e in package.findall(".//{*}metadata/{*}creator")]
        book = Book(plain(title) or fallback, plain(", ".join(filter(None, people))))
        items = {e.attrib["id"]: e for e in package.findall(".//{*}manifest/{*}item")}
        names = self._names(items, locate)
        present = set(self._archive.namelist())
        for reference in package.findall(".//{*}spine/{*}itemref"):
            item = items.get(reference.attrib.get("idref", ""))
            if item is None or reference.attrib.get("linear") == "no":
                continue
            path = locate(item.attrib.get("href", ""))
            if path not in present or "html" not in item.attrib.get("media-type", ""):
                continue
            page = _read_html(_decode(self._bytes(path)))
            if not page.paragraphs:
                continue
            self._add(book, page, names.get(path, []))
        return book

    @staticmethod
    def _add(book: Book, page: _Html, names: list[tuple[str, str]]) -> None:
        """Cut a file into chapters where the contents page points into it."""
        cuts: dict[int, str] = {}
        for anchor, words in names:
            at = page.anchors.get(anchor, 0)
            if at < len(page.paragraphs):
                cuts.setdefault(at, words)
        if not cuts and page.headings:
            cuts[0] = page.headings[0][2]
        if not book.chapters and not cuts:
            cuts[0] = book.title
        first = min(cuts, default=len(page.paragraphs))
        before = page.paragraphs[:first]
        if any(p.text for p in before):  # goes on from the file before this one
            if book.chapters:
                book.chapters[-1].paragraphs += [Paragraph(), *before]
            else:
                book.chapters.append(Chapter(book.title, before))
        for start, end in pairwise([*sorted(cuts), len(page.paragraphs)]):
            paragraphs = page.paragraphs[start:end]
            while paragraphs and not paragraphs[0].text:
                del paragraphs[0]
            if paragraphs:
                book.chapters.append(Chapter(cuts[start], paragraphs))

    def _refuse_locked(self) -> None:
        names = self._archive.namelist()
        if "META-INF/encryption.xml" in names:
            methods = {
                element.attrib.get("Algorithm", "")
                for element in self._xml("META-INF/encryption.xml").iter()
                if element.tag.endswith("}EncryptionMethod")
            }
            if methods - _FONT_SCRAMBLING:
                raise BookProblem("This book is copy protected and cannot be opened")

    def _names(
        self, items: dict[str, ElementTree.Element], locate: Callable[[str], str]
    ) -> dict[str, list[tuple[str, str]]]:
        """The book's own contents page: for each file, (anchor, chapter name)."""
        names: dict[str, list[tuple[str, str]]] = {}
        for item in items.values():
            path = locate(item.attrib.get("href", ""))
            kind = item.attrib.get("media-type", "")
            is_nav = "nav" in item.attrib.get("properties", "").split()
            if not is_nav and kind != "application/x-dtbncx+xml":
                continue
            try:
                tree = self._xml(path)
            except KeyError, ElementTree.ParseError:
                continue
            here = posixpath.dirname(path)
            links = [
                (a.attrib.get("href", ""), "".join(a.itertext()))
                for nav in tree.iterfind(".//{*}nav")
                if nav.attrib.get("{http://www.idpf.org/2007/ops}type", "toc") == "toc"
                for a in nav.iterfind(".//{*}a")
            ]
            for point in tree.iterfind(".//{*}navPoint"):
                content = point.find("{*}content")
                if content is not None:
                    words = point.findtext("{*}navLabel/{*}text") or ""
                    links.append((content.attrib.get("src", ""), words))
            for href, words in links:
                file, _, anchor = unquote(href).partition("#")
                target = posixpath.normpath(posixpath.join(here, file))
                title = plain(" ".join(words.split()))
                names.setdefault(target, []).append((anchor, title))
            if names:
                break  # books often carry an old and a new contents page
        return names


def _decode(raw: bytes) -> str:
    """UTF-8, or what the page says it is, or the old Windows encoding."""
    declared = re.search(rb"""(?:charset|encoding)=["']?([\w-]+)""", raw[:1000])
    for encoding in ("utf-8-sig", declared[1].decode("ascii") if declared else ""):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError, LookupError:
            continue
    return raw.decode("cp1252", errors="replace")


# -- all of them -------------------------------------------------------------


def _read_text(text: str, title: str) -> Book:
    """Plain text. Lines that were wrapped by hand are joined again."""
    chapter = re.compile(r"(?i)(chapter|book|part)\s+([ivxlc]+|\d+|[a-z]+)\b.{0,60}")
    chapters = [Chapter(title, [])]
    for block in re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n")):
        lines = [
            plain(line.expandtabs(4)).replace("\n", " ")
            for line in block.strip("\n").split("\n")
        ]
        if not any(line.strip() for line in lines):
            continue
        if len(lines) == 1 and chapter.fullmatch(lines[0].strip()):
            words = lines[0].strip()
            bold = Paragraph(words, ((0, len(words), "bold"),))
            chapters.append(Chapter(words, [bold]))
            continue
        paragraphs = chapters[-1].paragraphs
        if paragraphs:
            paragraphs.append(Paragraph())
        wrapped = len(lines) > 1 and all(len(line) > 45 for line in lines[:-1])
        if wrapped and not any(line.startswith("  ") for line in lines[1:]):
            paragraphs.append(Paragraph(" ".join(line.strip() for line in lines)))
        else:
            paragraphs += [Paragraph(line) for line in lines]
    return Book(title, "", [c for c in chapters if c.paragraphs])


def open_book(path: Path) -> Book:
    """Read a whole book. Slow for large ones. Raises BookProblem."""
    title = path.stem.replace("_", " ")
    suffix = path.suffix.lower()
    try:
        if path.stat().st_size > FILE_LIMIT:
            raise BookProblem("This file is too large to open")
        if suffix == ".epub":
            with zipfile.ZipFile(path) as archive:
                book = _Epub(archive).read(title)
        elif suffix in (".html", ".htm"):
            text = _decode(path.read_bytes())
            if found := re.search(r"(?is)<title[^>]*>(.*?)</title>", text):
                title = plain(" ".join(unescape(found[1]).split())) or title
            book = Book(title, "", _split(title, _read_html(text)))
        elif suffix == ".md":
            text = _decode(path.read_bytes())
            html = (
                MarkdownIt("commonmark", {"html": False}).enable("table").render(text)
            )
            book = Book(title, "", _split(title, _read_html(html)))
        elif suffix == ".txt":
            book = _read_text(_decode(path.read_bytes()), title)
        else:
            raise BookProblem(f"Safari Reader does not know {suffix or 'such'} files")
    except OSError as error:
        raise BookProblem(f"Cannot open {path.name}: {error.strerror}") from error
    except (
        zipfile.BadZipFile,
        ElementTree.ParseError,
        KeyError,
        RuntimeError,  # an encrypted zip
        NotImplementedError,  # an unusual way of packing
    ) as error:
        raise BookProblem(f"{path.name} is damaged or not really an EPUB") from error
    book.chapters = [c for c in book.chapters if any(p.text for p in c.paragraphs)]
    if not book.chapters:
        raise BookProblem(f"{path.name} has no text to read")
    return book
