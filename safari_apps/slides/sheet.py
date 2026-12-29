"""How a slide looks: lines with their styles, the order they appear in, and pages."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from safari_apps.slides.deck import spoken, with_code
from safari_ui import Paragraph, Row, html_page, lay_out, preview

__all__ = ["Line", "Placed", "handout", "pages", "title", "visible"]

_FRAGMENT = "<!-- fragment -->"
_UNSEEN = re.compile(r"<!--.*?-->|</?center>")
_LINK = re.compile(r"(?<!!)\[([^\]]+)\]\([^)]*\)")


@dataclass(frozen=True)
class Line:
    paragraph: Paragraph
    step: int = 0
    """0 is there from the start, 1 comes with the next key, and so on."""
    heading: bool = False


@dataclass(frozen=True)
class Placed:
    """One row of a page."""

    row: Row
    line: Line

    @property
    def width(self) -> int:
        paragraph = self.line.paragraph
        lead = paragraph.rest if self.row.start else paragraph.first
        return len(lead + paragraph.text[self.row.start : self.row.end].rstrip())


def visible(source: str) -> list[Line]:
    """The lines that the audience sees."""
    found = []
    step = 0
    for text, kind in with_code(spoken(source)[0]):
        if kind == "fence":
            continue
        if kind == "code":
            code = text.rstrip().expandtabs(4)
            found.append(Line(Paragraph(code, (), "  ", "    ")))
            continue
        reveal = text.lstrip().startswith("+ ") or _FRAGMENT in text
        step += reveal
        shown = _UNSEEN.sub("", text).rstrip()
        if text.strip() and not shown.strip():
            continue  # it was only a comment
        heading = re.match(r"#{1,6}\s", shown) is not None
        found.append(Line(_styled(shown), step if reveal else 0, heading))
    return found


def _styled(text: str) -> Paragraph:
    """One line of Markdown, without its marks. The audience cannot follow links."""
    words = _LINK.sub(r"\1", text).lstrip()
    indent = " " * (len(text) - len(text.lstrip()))
    made = [row for row in preview(words) if row != Paragraph()]
    if len(made) != 1:
        return Paragraph(text)
    return replace(made[0], first=indent + made[0].first, rest=indent + made[0].rest)


def title(source: str) -> str:
    texts = (line.paragraph.text.strip() for line in visible(source))
    return next((text for text in texts if text), "Untitled")


def pages(source: str, width: int, height: int) -> list[list[Placed]]:
    lines = visible(source)
    while lines and lines[-1].paragraph == Paragraph():
        lines.pop()
    rows = [
        Placed(row, lines[row.number])
        for row in lay_out([line.paragraph for line in lines], width)
    ]
    return [rows[at : at + height] for at in range(0, len(rows), height)] or [[]]


def handout(slides: list[str], name: str) -> str:
    """A page to print: each slide on a sheet, with its notes for the speaker."""
    sheets = []
    for source in slides:
        seen, notes = spoken(source)
        kept = [
            line if kind != "text" else _UNSEEN.sub("", line)
            for line, kind in with_code(seen)
        ]
        sheets.append("\n".join(kept) + (f"\n\n* * *\n\n{notes}" if notes else ""))
    return html_page(sheets, name)
