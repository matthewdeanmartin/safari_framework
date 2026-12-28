"""Finding and changing Markdown marks, one line at a time. No screens here.

A line does not know whether it is inside a fenced code block, so marks are also
shown there.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from safari_ui import LineFormat, Style

__all__ = ["alphabetize", "count_words", "line_format", "toggle"]

Span = tuple[int, int]

_START = re.compile(r"#{1,6}(?=\s|$)|(?:>\s?)+|\s*(?:[-*+]|\d{1,9}[.)])(?=\s)")
_RULE = re.compile(r"\s*([-*_])(?:\s*\1){2,}\s*")
_FENCE = re.compile(r"\s*(?:```+|~~~+).*")
_INLINE = re.compile(
    r"\\."
    r"|(?P<code>`+)(?P<in_code>.+?)(?<!`)(?P=code)(?!`)"
    r"|(?P<open>!?\[)(?P<in_link>[^\]]*)(?P<middle>\]\()[^)\s]*(?P<close>\))"
    r"|(?P<star>\*{1,3}|~~)(?=\S)(?P<in_star>.+?)(?<=\S)(?P=star)(?!\*)"
    r"|(?<!\w)(?P<low>_{1,3})(?=\S)(?P<in_low>.+?)(?<=\S)(?P=low)(?!\w)"
)


class _Found:
    """Collects what is found in a line."""

    def __init__(self) -> None:
        self.marks: list[Span] = []
        self.hidden: list[Span] = []
        self.styles: list[tuple[int, int, Style]] = []

    def mark(self, *spans: Span, hide: bool) -> None:
        self.marks += spans
        if hide:
            self.hidden += spans


@lru_cache(maxsize=4096)
def line_format(line: str) -> LineFormat:
    """Marks, and the bold and italic words. Italic is drawn underlined, as on a typewriter.

    Hiding marks removes only what the style makes plain: a list dash, a quote sign,
    code quotes and the brackets round a link stay, because they carry meaning.
    """
    found = _Found()
    if _RULE.fullmatch(line) or _FENCE.fullmatch(line):
        return LineFormat(marks=((0, len(line)),))
    offset = 0
    if start := _START.match(line):
        offset = start.end()
        heading = start[0].startswith("#")
        first = offset - len(start[0].lstrip())
        found.mark((first, len(start[0].rstrip())), hide=False)
        if heading:
            words = len(line) - len(line[offset:].lstrip())
            found.hidden.append((0, words))
            found.styles.append((words, len(line), "bold"))
    _inline(line, offset, len(line), found)
    return LineFormat(
        tuple(sorted(found.marks)), tuple(found.hidden), tuple(found.styles)
    )


def _inline(line: str, start: int, end: int, found: _Found) -> None:
    for match in _INLINE.finditer(line, start, end):
        if match["code"]:
            closing = (match.end("in_code"), match.end())
            found.mark(match.span("code"), closing, hide=False)
        elif match["open"]:
            middle, close = match.span("middle"), match.span("close")
            found.mark(match.span("open"), middle, close, hide=False)
            found.hidden.append((middle[0] + 1, close[1]))  # "](address)" becomes "]"
            _inline(line, *match.span("in_link"), found)
        else:
            for mark, inside in (("star", "in_star"), ("low", "in_low")):
                if not match[mark]:
                    continue
                first, last = match.span(inside)
                struck = match[mark] == "~~"
                found.mark(match.span(mark), (last, match.end()), hide=not struck)
                if not struck:
                    style: Style = "underline" if len(match[mark]) == 1 else "bold"
                    found.styles.append((first, last, style))
                _inline(line, first, last, found)


def toggle(line: str, start: int, end: int, mark: str) -> tuple[str, int, int]:
    """Put ``*`` or ``**`` around line[start:end], or take it away if it is there.

    Returns the new line and where the same words are in it.
    """
    chosen = line[start:end]
    if chosen.strip():  # marks must touch the words: "**word **" is not bold
        start += len(chosen) - len(chosen.lstrip())
        end -= len(chosen) - len(chosen.rstrip())
    before = len(line[:start]) - len(line[:start].rstrip("*"))
    after = len(line[end:]) - len(line[end:].lstrip("*"))
    around = min(before, after)
    size = len(mark)
    marked = around in (1, 3) if size == 1 else around >= 2
    if marked:
        text = line[: start - size] + line[start:end] + line[end + size :]
        return text, start - size, end - size
    text = line[:start] + mark + line[start:end] + mark + line[end:]
    return text, start + size, end + size


def count_words(text: str) -> int:
    """Marks standing alone, such as # and -, are not words."""
    return sum(any(char.isalnum() for char in word) for word in text.split())


def alphabetize(lines: list[str]) -> list[str]:
    """Sort as a person would: ignoring case and accents."""

    def key(line: str) -> tuple[str, str]:
        plain = unicodedata.normalize("NFKD", line.strip())
        letters = "".join(char for char in plain if not unicodedata.combining(char))
        return letters.casefold(), line

    return sorted(lines, key=key)
