"""Bitmap glyphs, looked up by ordinary Unicode code point.

Text from the outside world needs no translation. Atari-style graphics characters
use their standard code points too: Block Elements (U+2580), Geometric Shapes
(U+25A0) and Symbols for Legacy Computing (U+1FB00).
"""

from __future__ import annotations

from functools import cache
from importlib import resources

__all__ = ["glyph", "has_glyph"]

MISSING = {
    8: (0x00, 0x7E, 0x42, 0x42, 0x42, 0x42, 0x7E, 0x00),
    16: (0, 0, 0, 0x7E, *([0x42] * 8), 0x7E, 0, 0, 0),
}


def _own_glyphs(height: int) -> dict[int, tuple[int, ...]]:
    """Hand-drawn glyphs, stored as pictures so that people can edit them."""
    source = resources.files("safari_ui") / "data" / f"safari-{height}.txt"
    table: dict[int, tuple[int, ...]] = {}
    code, rows = 0, list[int]()
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.startswith("U+"):
            digits = line.split()[0].partition("+")[2]
            code, rows = int(digits, 16), []
        elif set(line) <= {".", "#"} and len(line) == 8:
            rows.append(int(line.replace(".", "0").replace("#", "1"), 2))
            if len(rows) == height:
                table[code] = tuple(rows)
    return table


@cache
def _table(height: int) -> dict[int, tuple[int, ...]]:
    source = resources.files("safari_ui") / "data" / f"unscii-{height}.hex"
    table = {}
    for line in source.read_text(encoding="ascii").splitlines():
        code, _, bits = line.partition(":")
        if len(bits) == height * 2:  # skip the few double-width glyphs
            table[int(code, 16)] = tuple(bytes.fromhex(bits))
    table.update(_own_glyphs(height))
    return table


def _squeeze(code: int, rows: tuple[int, ...]) -> tuple[int, ...]:
    """Take one of 16 rows out, so that 80x24 exactly fills a 16:9 screen.

    The row always comes from above the baseline, so letters still line up.
    """
    if 0x2580 <= code < 0x25FF or code >= 0x1FB00:
        drop = 7  # block graphics: where the halves meet
    elif 0x2500 <= code < 0x2580:
        drop = 3  # line drawing: clear of the horizontal lines
    else:
        blank = [i for i in range(5) if not rows[i]]
        doubled = [i for i in range(3, 12) if rows[i] == rows[i + 1]]
        drop = (blank or doubled or [0])[0]
    return rows[:drop] + rows[drop + 1 :]


def has_glyph(char: str) -> bool:
    return ord(char) in _table(8) and ord(char) in _table(16)


def glyph(char: str, height: int) -> tuple[int, ...]:
    """Rows of the glyph, top first, as 8-bit masks. An empty box if missing.

    Heights are 8 for 40 columns, and 16 or 15 for 80.
    """
    if height == 15:
        return _squeeze(ord(char), glyph(char, 16))
    return _table(height).get(ord(char), MISSING[height])
