"""Turning a Markdown document into a preview or a web page. No screens here."""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from itertools import pairwise

from markdown_it import MarkdownIt
from markdown_it.token import Token

from safari_ui import Paragraph, Style

__all__ = ["Heading", "headings", "html_page", "preview"]

# HTML inside a document is shown as text, so nothing in it can run.
_MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])

_PAGE = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; img-src * data: file:; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width">
<title>{title}</title>
<style>
body {{ font: 12pt/1.5 Georgia, serif; max-width: 38em; margin: 3em auto; padding: 0 1em; }}
h1, h2, h3, h4, h5, h6 {{ line-height: 1.2; break-after: avoid; }}
pre, code {{ font-family: Consolas, Menlo, monospace; font-size: 0.9em; }}
pre {{ white-space: pre-wrap; break-inside: avoid; }}
.plain {{ font: inherit; }}
blockquote {{ margin-left: 0; padding-left: 1.5em; border-left: 3px solid #999; }}
table {{ border-collapse: collapse; }}
th, td {{ padding: 0.2em 0.8em; border-bottom: 1px solid #999; text-align: left; }}
img {{ max-width: 100%; }}
@page {{ margin: 2cm; }}
@media print {{ body {{ margin: 0; max-width: none; padding: 0; }} }}
</style>
</head>
<body>
{body}</body>
</html>
"""


def html_page(text: str, title: str, markdown: bool = True) -> str:
    """A complete page that prints well."""
    if markdown:
        body = _MARKDOWN.render(text)
    else:
        body = f'<pre class="plain">{html.escape(text)}</pre>\n'
    return _PAGE.format(title=html.escape(title), body=body)


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    row: int


def headings(text: str) -> list[Heading]:
    tokens = _MARKDOWN.parse(text)
    found = []
    for token, inline in pairwise(tokens):
        if token.type == "heading_open" and token.map:
            words = _Inline([]).read(inline).text
            found.append(Heading(int(token.tag[1:]), words, token.map[0]))
    return found


class _Inline:
    """Collects the words and styles of one block. Links are numbered as they come."""

    def __init__(self, links: list[str]) -> None:
        self.links = links
        self.text = ""
        self.styles: list[tuple[int, int, Style]] = []
        self._open: list[int] = []
        self._addresses: list[str] = []

    def read(self, token: Token) -> _Inline:
        for child in token.children or []:
            match child.type:
                case "text" | "code_inline":
                    self.text += child.content
                case "softbreak":
                    self.text += " "
                case "hardbreak":
                    self.text += "\n"
                case "image":
                    self.text += f"[Image: {child.content or child.attrGet('src')}]"
                case "strong_open" | "em_open":
                    self._open.append(len(self.text))
                case "strong_close":
                    self.styles.append((self._open.pop(), len(self.text), "bold"))
                case "em_close":
                    self.styles.append((self._open.pop(), len(self.text), "underline"))
                case "s_open" | "s_close":
                    self.text += "~~"
                case "link_open":
                    self._addresses.append(str(child.attrGet("href") or ""))
                case "link_close":
                    self._close_link(self._addresses.pop())
        return self

    def _close_link(self, address: str) -> None:
        if self.text.endswith(address.removeprefix("mailto:")):
            return  # the address is already there to read
        if address not in self.links:
            self.links.append(address)
        self.text += f" [{self.links.index(address) + 1}]"


@dataclass
class _Page:
    """Builds the preview, keeping track of lists and quotes we are inside."""

    rows: list[Paragraph] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    indents: list[str] = field(default_factory=list)
    counters: list[int] = field(default_factory=list)
    bullet: str = ""

    def gap(self) -> None:
        if self.rows and self.rows[-1] != Paragraph():
            self.rows.append(Paragraph())

    def add(
        self, text: str, styles: list[tuple[int, int, Style]] | None = None
    ) -> None:
        """Add text at the current indent. Line breaks start new rows."""
        rest = "".join(self.indents)
        first = "".join(self.indents[:-1]) + self.bullet if self.bullet else rest
        self.bullet = ""
        start = 0
        for line in text.split("\n"):
            end = start + len(line)
            inside = tuple(
                (max(a, start) - start, min(b, end) - start, style)
                for a, b, style in styles or []
                if a < end and b > start
            )
            self.rows.append(Paragraph(line, inside, first, rest))
            first, start = rest, end + 1

    def item(self, ordered: bool) -> None:
        self.bullet = "•  "
        if ordered:
            self.bullet = f"{self.counters[-1]}. ".ljust(3)
            self.counters[-1] += 1
        self.indents.append(" " * len(self.bullet))


def preview(text: str) -> list[Paragraph]:
    """The document laid out for reading, with its links listed at the end."""
    page = _Page()
    tokens = _MARKDOWN.parse(text)
    ordered: list[bool] = []
    table: list[list[str]] = []
    for at, token in enumerate(tokens):
        match token.type:
            case "heading_open":
                page.gap()
            case "paragraph_open" if not token.hidden and not page.bullet:
                page.gap()
            case "inline":
                block = _Inline(page.links).read(token)
                before = tokens[at - 1].type
                if before in ("th_open", "td_open"):
                    table[-1].append(block.text.replace("\n", " "))
                    continue
                if before == "heading_open":
                    block.styles = [(0, len(block.text), "bold")]
                page.add(block.text, block.styles)
            case "bullet_list_open" | "ordered_list_open":
                if not ordered:
                    page.gap()
                ordered.append(token.type == "ordered_list_open")
                page.counters.append(int(token.attrGet("start") or 1))
            case "bullet_list_close" | "ordered_list_close":
                ordered.pop()
                page.counters.pop()
                if not ordered:
                    page.gap()
            case "list_item_open":
                page.item(ordered[-1])
            case "list_item_close":
                if page.bullet:
                    page.add("")  # an empty item
                page.indents.pop()
            case "blockquote_open":
                page.gap()
                page.indents.append("    ")
            case "blockquote_close":
                page.indents.pop()
                page.gap()
            case "fence" | "code_block":
                page.gap()
                page.indents.append("    ")
                page.add(token.content.rstrip("\n").expandtabs(4))
                page.indents.pop()
                page.gap()
            case "hr":
                page.gap()
                page.add("* * *")
                page.gap()
            case "table_open":
                page.gap()
                table = []
            case "tr_open":
                table.append([])
            case "table_close":
                _add_table(page, table)
                page.gap()
    if page.links:
        page.gap()
        for number, address in enumerate(page.links, start=1):
            page.add(f"[{number}] {address}")
    if page.rows and page.rows[-1] == Paragraph():
        page.rows.pop()
    return page.rows


def _add_table(page: _Page, table: list[list[str]]) -> None:
    widths = [max(len(cell) for cell in column) for column in zip(*table, strict=True)]
    for number, row in enumerate(table):
        cells = zip(row, widths, strict=True)
        line = "  ".join(cell.ljust(width) for cell, width in cells).rstrip()
        page.add(line, [(0, len(line), "bold")] if number == 0 else None)
