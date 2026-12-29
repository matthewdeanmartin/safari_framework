"""Decks as SlideMD text: slides with ``---`` between them. No UI here.

What is not understood is kept: settings, line endings, and ``----`` before a slide that
the older viewer shows below the one before it.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from safari_ui import write_safely

__all__ = [
    "Deck",
    "Slide",
    "from_copy",
    "load",
    "parse",
    "problem",
    "save",
    "serialize",
    "spoken",
    "to_copy",
    "with_code",
]

# Settings at the top of a file: --- and a first line such as "title: x", up to the next ---.
_HEADER = re.compile(
    r"---\n\s*[A-Za-z][\w-]*:(?:[ \t][^\n]*)?\n(?:[^\n]*\n)*?---(?:\n|$)"
)
_SETTING = re.compile(r"(layout|footer|transition|background|class|autoplay):")
_FENCE = re.compile(r"\s*(`{3,}|~{3,})")


@dataclass(frozen=True)
class Slide:
    text: str
    below: bool = False
    """It came after ``----``: the older viewer goes down to it, not right."""


@dataclass
class Deck:
    slides: list[Slide] = field(default_factory=list)
    header: str = ""
    path: Path | None = None
    newline: str = "\n"
    bom: bool = False


def with_code(text: str) -> Iterator[tuple[str, str]]:
    """Each line, and whether it is "text", "code", or the "fence" around code."""
    fence = ""
    for line in text.split("\n"):
        match = _FENCE.match(line)
        if not fence and match:
            fence = match[1]
            yield line, "fence"
        elif (
            fence and match and match[1].startswith(fence) and line.strip() == match[1]
        ):
            fence = ""
            yield line, "fence"
        else:
            yield line, "code" if fence else "text"


def _only_settings(text: str) -> bool:
    lines = text.splitlines()
    return bool(_SETTING.match(text)) and all(":" in line for line in lines)


def parse(source: str) -> tuple[str, list[Slide]]:
    """The settings of the deck, as they are, and its slides."""
    header = ""
    if match := _HEADER.match(source):
        header = match[0]
        source = source[match.end() :]
    found: list[Slide] = []
    lines: list[str] = []
    below = False

    def finish() -> None:
        if body := "\n".join(lines).strip("\n"):
            found.append(Slide(body, below))
        lines.clear()

    for line, kind in with_code(source):
        mark = line.strip()
        if kind == "text" and (mark in ("---", "----") or re.fullmatch("_{10,}", mark)):
            finish()
            below = mark == "----"
        else:
            lines.append(line)
    finish()
    return header, _join_settings(found)


def _join_settings(slides: list[Slide]) -> list[Slide]:
    """``layout: title`` between two breaks belongs to the slide after it."""
    made: list[Slide] = []
    settings: Slide | None = None
    for slide in slides:
        if settings:
            text = f"---\n{settings.text}\n---\n{slide.text}"
            made.append(Slide(text, settings.below))
            settings = None
        elif _only_settings(slide.text):
            settings = slide
        else:
            made.append(slide)
    return [*made, settings] if settings else made


def serialize(header: str, slides: Sequence[Slide]) -> str:
    """Breaks stand apart, or other Markdown tools take the line above for a heading."""
    parts = []
    for number, slide in enumerate(slides):
        own_break = slide.text.startswith("---\n")
        mark = "----" if slide.below and number else "---"
        if own_break and number:
            parts.append(mark + slide.text[3:])
        elif own_break and not header:  # or its settings would be the deck's
            header = "---\ntitle: Untitled\n---\n"
            parts.append(slide.text)
        elif number:
            parts.append(f"{mark}\n\n{slide.text}")
        else:
            parts.append(slide.text)
    top = [header.rstrip("\n")] if header else []
    return "\n\n".join([*top, *parts]) + "\n"


def problem(text: str) -> str:
    """Why this cannot be one slide in the middle of a deck, or ""."""
    if not text.strip():
        return "Write something on the slide"
    fences = sum(kind == "fence" for _, kind in with_code(text))
    if fences % 2:
        return "Close the code block with ```"
    around = [Slide("x"), Slide(text), Slide("x")]
    if parse(serialize("", around))[1] != around:
        return "C in the list makes another slide, not ---"
    return ""


def load(path: Path) -> Deck:
    """Raises OSError or UnicodeDecodeError."""
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    header, slides = parse(text.replace("\r\n", "\n"))
    return Deck(slides, header, path, newline, raw.startswith(b"\xef\xbb\xbf"))


def save(deck: Deck, path: Path) -> None:
    """Raises OSError, or ValueError if the file would not read back the same."""
    text = serialize(deck.header, deck.slides)
    # The first slide has nothing to be below of.
    wanted = [replace(s, below=s.below and n > 0) for n, s in enumerate(deck.slides)]
    if parse(text)[1] != wanted:
        raise ValueError("a slide has a break or an open code block in it")
    encoding = "utf-8-sig" if deck.bom else "utf-8"
    write_safely(path, text.replace("\n", deck.newline).encode(encoding))


def spoken(text: str) -> tuple[str, str]:
    """What the audience sees, and the notes."""
    seen: list[str] = []
    notes: list[str] = []
    inside = ""
    for line, kind in with_code(_HEADER.sub("", text, count=1)):
        mark = line.strip().lower() if kind == "text" else ""
        if inside == ":::" and mark == ":::":
            inside = ""
        elif inside:
            notes.append(line)
        elif mark in ("note:", "notes:"):
            inside = "rest"
        elif mark == "::: notes":
            inside = ":::"
        # The older suite's own deck has settings that look like headings.
        elif not (
            mark.startswith(("## title: ", "## layout: ")) and "footer: " in mark
        ):
            seen.append(line)
    return "\n".join(seen), "\n".join(notes).strip("\n")


# -- recovery ----------------------------------------------------------------


def to_copy(deck: Deck) -> dict[str, Any]:
    return {
        "path": str(deck.path.absolute()) if deck.path else None,
        "header": deck.header,
        "slides": [[slide.text, slide.below] for slide in deck.slides],
        "newline": deck.newline,
        "bom": deck.bom,
    }


def from_copy(content: dict[str, Any]) -> Deck:
    """Raises ValueError if the copy is damaged."""
    try:
        slides = [Slide(str(text), bool(below)) for text, below in content["slides"]]
        path = Path(content["path"]) if content["path"] else None
        newline = "\r\n" if content["newline"] == "\r\n" else "\n"
        return Deck(slides, str(content["header"]), path, newline, bool(content["bom"]))
    except (KeyError, TypeError) as error:
        raise ValueError("damaged recovery copy") from error
