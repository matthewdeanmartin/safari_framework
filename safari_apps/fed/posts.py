"""Posts and what is known about them. No UI and no network here."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Protocol

from safari_ui import plain

__all__ = ["FedProblem", "Page", "Post", "ReadMarks", "Session", "Source", "read_html"]


class FedProblem(Exception):
    """Something the user should be told, in words meant for them."""


@dataclass
class Post:
    id: str
    author: str
    """The address, without the first @: ``kestrel@birds.example``."""
    text: str
    name: str = ""
    created: datetime | None = None
    entry: str = ""
    """The id of its place in a timeline. Differs from ``id`` for a boost."""
    url: str = ""
    links: tuple[str, ...] = ()
    images: tuple[tuple[str, str], ...] = ()
    """(description, address) of each picture, sound or video."""
    poll: tuple[str, ...] = ()
    warning: str = ""
    boosted_by: str = ""
    private: bool = False
    replies: int = 0
    boosts: int = 0
    favorites: int = 0
    reply_to: str = ""
    depth: int = 0
    draft: bool = False
    saved: bool = False
    boosted: bool = False
    favorite: bool = False

    def __post_init__(self) -> None:
        self.entry = self.entry or self.id

    @property
    def summary(self) -> str:
        """The post on one line. A content warning hides the text."""
        if self.warning:
            return f"[{self.warning}]"
        words = " ".join(self.text.split())
        if not words and self.images:
            words = f"[Image: {self.images[0][0]}]"
        return words or "(empty)"

    def age(self, now: datetime | None = None) -> str:
        if self.created is None:
            return ""
        seconds = ((now or datetime.now(UTC)) - self.created).total_seconds()
        for size, unit in ((86400, "d"), (3600, "h"), (60, "m")):
            if seconds >= size:
                return f"{int(seconds // size)}{unit}"
        return "now"


@dataclass
class Page:
    """Some posts, newest first, and what the source needs to find older ones."""

    posts: list[Post]
    more: Any = None


class Source(Protocol):
    """Where posts come from. Its methods are slow: call them with ``Screen.work``."""

    name: str
    boxes: Sequence[str]
    writes: bool

    def page(self, box: str, more: Any = None) -> Page:
        """The newest page of a mailbox, or the next older one."""

    def thread(self, post: Post) -> list[Post]:
        """The whole conversation, with ``depth`` set."""


# -- reading a post's HTML ---------------------------------------------------


class _Reader(HTMLParser):
    """Turns the small HTML that Mastodon sends into text and a list of links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[str] = []
        self._hidden = 0
        self._spans: list[str] = []
        self._link: tuple[str, int] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = {key: value or "" for key, value in attrs}
        kind = found.get("class", "").split()
        if tag == "br":
            self.parts.append("\n")
        elif tag == "li":
            self.parts.append("\n•  ")
        elif tag in ("p", "blockquote", "pre", "ul", "ol") and self.parts:
            self.parts.append("\n\n")
        elif tag == "span":
            role = next((k for k in ("invisible", "ellipsis") if k in kind), "")
            self._spans.append(role)
            self._hidden += role == "invisible"
        elif tag == "a":
            named = {"mention", "hashtag"} & set(kind)
            self._link = None if named else (found.get("href", ""), len(self.parts))

    def handle_endtag(self, tag: str) -> None:
        if tag == "span" and self._spans:
            role = self._spans.pop()
            self._hidden -= role == "invisible"
            if role == "ellipsis":
                self.parts.append("…")
        elif tag == "a" and self._link:
            address, start = self._link
            self._link = None
            label = "".join(self.parts[start:])
            if address.startswith(("http://", "https://")) and label[:1] not in "@#":
                if address not in self.links:
                    self.links.append(address)
                self.parts.append(f" [{self.links.index(address) + 1}]")

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self.parts.append(data)


def read_html(html: str) -> tuple[str, tuple[str, ...]]:
    """The text, with links numbered like ``example.com [1]``, and the links."""
    reader = _Reader()
    reader.feed(html)
    reader.close()
    lines = [line.rstrip() for line in "".join(reader.parts).split("\n")]
    text = "\n".join(lines).strip()
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return plain(text), tuple(reader.links)


# -- what has been read ------------------------------------------------------


def _order(entry: str) -> tuple[int, str]:
    """Ids are numbers of growing length, or other text that sorts the same way."""
    return len(entry), entry


class ReadMarks:
    """Remembers, on this computer, what has been read. The server is not told."""

    KEEP = 1000

    def __init__(self, path: Path | None = None) -> None:
        self._path = path
        self._newest: dict[str, str] = {}
        self._read: list[str] = []
        if path is None:
            return
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
            self._newest = {str(k): str(v) for k, v in stored["newest"].items()}
            self._read = [str(entry) for entry in stored["read"]]
        except OSError, ValueError, KeyError, TypeError, AttributeError:
            pass  # starting afresh only means that posts look new again

    def is_new(self, box: str, post: Post) -> bool:
        if box not in ("Home", "Mentions") or post.draft or post.id in self._read:
            return False
        return _order(post.entry) > _order(self._newest.get(box, ""))

    def read(self, post: Post) -> None:
        if post.id not in self._read:
            self._read = [*self._read, post.id][-self.KEEP :]

    def read_all(self, box: str, posts: Sequence[Post]) -> None:
        entries = [post.entry for post in posts]
        newest = max([self._newest.get(box, ""), *entries], key=_order)
        self._newest[box] = newest

    def save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        stored = {"newest": self._newest, "read": self._read}
        self._path.write_text(json.dumps(stored), encoding="utf-8")


class Session:
    """The posts fetched so far from one source."""

    def __init__(self, source: Source, marks: ReadMarks) -> None:
        self.source = source
        self.marks = marks
        self.pages: dict[str, Page] = {}

    def posts(self, box: str) -> list[Post]:
        return self.pages[box].posts if box in self.pages else []

    def new(self, box: str) -> int:
        return sum(self.marks.is_new(box, post) for post in self.posts(box))

    def add_newest(self, box: str, page: Page) -> int:
        """Merge a newest page. Returns how many posts were not there before."""
        old = self.pages.get(box)
        known = {post.entry for post in old.posts} if old else set()
        fresh = [post for post in page.posts if (post.entry) not in known]
        if old and len(fresh) < len(page.posts):  # it joins up with what we had
            current = {post.entry: post for post in page.posts}
            kept = [current.get(post.entry, post) for post in old.posts]
            self.pages[box] = Page([*fresh, *kept], old.more)
        else:
            self.pages[box] = page
        return len(fresh)

    def add_older(self, box: str, page: Page) -> int:
        old = self.pages[box]
        known = {post.entry for post in old.posts}
        fresh = [post for post in page.posts if (post.entry) not in known]
        self.pages[box] = Page([*old.posts, *fresh], page.more)
        return len(fresh)
