"""Posts and what is known about them. No UI and no network here."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Protocol

from safari_ui import plain

__all__ = [
    "FedProblem",
    "Found",
    "NewPost",
    "Page",
    "Post",
    "Profile",
    "ReadMarks",
    "Source",
    "WritingSource",
    "letters_used",
    "read_html",
]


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
    visibility: str = "public"
    replies: int = 0
    boosts: int = 0
    favorites: int = 0
    reply_to: str = ""
    mentions: tuple[str, ...] = ()
    """Addresses of the people named in it."""
    depth: int = 0
    saved: bool = False
    boosted: bool = False
    favorite: bool = False

    def __post_init__(self) -> None:
        self.entry = self.entry or self.id

    @property
    def private(self) -> bool:
        return self.visibility in ("private", "direct")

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


@dataclass
class Profile:
    """A person."""

    id: str
    author: str
    name: str
    about: str
    url: str = ""
    links: tuple[str, ...] = ()
    facts: tuple[tuple[str, str], ...] = ()
    posts: int = 0
    following: int = 0
    followers: int = 0
    followed: bool = False
    """Whether you follow them."""


@dataclass
class Found:
    """What a search turned up."""

    people: list[str]
    tags: list[str]


@dataclass
class NewPost:
    text: str
    reply_to: str = ""
    visibility: str = "public"
    warning: str = ""
    key: str = field(default_factory=lambda: uuid.uuid4().hex)
    """Tells one draft from another."""

    @property
    def fingerprint(self) -> str:
        """The same for the same post, and different once anything was edited.

        So a server can drop a second copy when we try again.
        """
        parts = (self.key, self.text, self.reply_to, self.visibility, self.warning)
        return hashlib.sha256("\0".join(parts).encode("utf-8")).hexdigest()


def letters_used(text: str, warning: str = "") -> int:
    """How Mastodon counts: any address is 23, and a person's server is free."""
    text = re.sub(r"https?://\S+", "x" * 23, text)
    text = re.sub(r"(?<![\w/])@(\w+)@[\w.-]+\w", r"@\1", text)
    return len(text) + len(warning)


class Source(Protocol):
    """Where posts come from. Its methods are slow: call them with ``Screen.work``."""

    name: str
    boxes: Sequence[str]
    writes: bool

    def page(self, box: str, more: Any = None) -> Page:
        """The newest page of a mailbox, or the next older one.

        Besides ``boxes``, ``#tag`` and ``@person`` are mailboxes too.
        """

    def thread(self, post: Post) -> list[Post]:
        """The whole conversation, with ``depth`` set."""

    def profile(self, person: str) -> Profile:
        """Look someone up by address."""

    def search(self, words: str) -> Found: ...


class WritingSource(Source, Protocol):
    """A source that may also change things."""

    def limit(self) -> int:
        """How long a post may be."""

    def publish(self, post: NewPost) -> Post: ...

    def set_favorite(self, post: Post, on: bool) -> None: ...

    def set_boost(self, post: Post, on: bool) -> None: ...

    def set_saved(self, post: Post, on: bool) -> None: ...

    def set_follow(self, person: Profile, on: bool) -> None: ...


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
        if box not in ("Home", "Mentions") or post.id in self._read:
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
