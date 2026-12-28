"""The screen you see for a moment while an app starts. Any key skips it."""

from __future__ import annotations

import textwrap

from safari_ui.grid import Grid
from safari_ui.palette import Palette
from safari_ui.picture import HEIGHT, WIDTH, Picture

__all__ = ["JINGLE", "SECONDS", "splash"]

SECONDS = 2.0
JINGLE = ((262, 90), (330, 90), (392, 90), (523, 220))
"""(pitch in hertz, milliseconds)"""


def splash(
    grid: Grid,
    palette: Palette,
    name: str,
    summary: str,
    art: str,
    pictures: bool,
    at: float,
) -> None:
    """Draw on an empty grid. ``at`` is how many seconds have gone by."""
    if pictures:
        grid.picture = _picture(palette, name, summary, art, at)
        return
    area = grid.area()
    area.center(9, " ".join(name.upper()) if len(name) < 20 else name.upper())
    area.center(12, summary)


def _picture(palette: Palette, name: str, summary: str, art: str, at: float) -> Picture:
    picture = Picture((palette.paper, palette.ink, palette.ink, palette.ink))
    picture.rainbow(2, -at * 0.4)
    words = name.upper().split()
    longest = max(len(word) for word in words)
    drawing = art.strip("\n").split("\n") if art.strip() else []
    notes = textwrap.wrap(summary, WIDTH // 8)[:2]

    room = HEIGHT - 6 - 10 * len(notes) - (len(drawing) * 2 + 4 if drawing else 0)
    scale = min(WIDTH // (8 * longest), room // (9 * len(words)), 4)
    scale = max(scale, 1)
    used = len(words) * 9 * scale + (len(drawing) * 2 + 4 if drawing else 0)
    y = max((HEIGHT - 10 * len(notes) - used) // 2, 1)
    if drawing:
        picture.art((WIDTH - len(drawing[0]) * 2) // 2, y, drawing, 2)
        y += len(drawing) * 2 + 4
    for word in words:
        picture.center(y, word, 2, scale)
        y += 9 * scale
    for number, line in enumerate(notes):
        picture.center(HEIGHT - 10 * (len(notes) - number), line, 1)
    return picture
