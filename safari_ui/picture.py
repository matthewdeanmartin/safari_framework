"""Low-resolution pictures: 160x96 fat pixels in four colors, as in GRAPHICS 7.

The Atari got more out of four colors by changing them while the beam drew the screen.
So can we: ``rainbow`` gives a color a different value on every row.
"""

from __future__ import annotations

import colorsys
from collections.abc import Sequence
from dataclasses import dataclass

from safari_ui.font import glyph
from safari_ui.palette import Rgb

__all__ = ["HEIGHT", "WIDTH", "Canvas", "Picture"]

WIDTH, HEIGHT = 160, 96


@dataclass(frozen=True)
class Canvas:
    """A picture of any size: one byte for each dot, and what color each number is.

    For programs that make whole pictures themselves, many times a second.
    """

    width: int
    height: int
    dots: bytes
    colors: Sequence[Rgb]


class Picture:
    """Pixels hold 0 to 3: the background and three pens."""

    def __init__(self, colors: Sequence[Rgb]) -> None:
        if len(colors) != 4:
            raise ValueError("a picture has exactly four colors")
        self.colors = list(colors)
        self.pixels = [bytearray(WIDTH) for _ in range(HEIGHT)]
        self._rows: dict[int, list[Rgb]] = {}

    def color(self, pen: int, y: int) -> Rgb:
        return self._rows[pen][y] if pen in self._rows else self.colors[pen]

    def plot(self, x: int, y: int, pen: int) -> None:
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            self.pixels[y][x] = pen

    def box(self, x: int, y: int, width: int, height: int, pen: int) -> None:
        for row in range(max(y, 0), min(y + height, HEIGHT)):
            for column in range(max(x, 0), min(x + width, WIDTH)):
                self.pixels[row][column] = pen

    def art(self, x: int, y: int, rows: Sequence[str], scale: int = 1) -> None:
        """Draw from text: the digits 1 to 3 are pens, anything else is left alone."""
        for dy, row in enumerate(rows):
            for dx, char in enumerate(row):
                if char in "123":
                    self.box(x + dx * scale, y + dy * scale, scale, scale, int(char))

    def text(self, x: int, y: int, text: str, pen: int, scale: int = 1) -> None:
        """Write with the 40 column letters, enlarged."""
        for number, char in enumerate(text):
            rows = [f"{bits:08b}".replace("1", str(pen)) for bits in glyph(char, 8)]
            rows = [row.replace("0", " ") for row in rows]
            self.art(x + number * 8 * scale, y, rows, scale)

    def center(self, y: int, text: str, pen: int, scale: int = 1) -> None:
        self.text((WIDTH - len(text) * 8 * scale) // 2, y, text, pen, scale)

    def rainbow(self, pen: int, shift: float = 0.0) -> None:
        """Give a pen a new hue on every row. Raise shift over time to make it roll."""
        self._rows[pen] = []
        for y in range(HEIGHT):
            red, green, blue = colorsys.hsv_to_rgb((y / HEIGHT + shift) % 1, 0.65, 0.95)
            row = round(red * 255), round(green * 255), round(blue * 255)
            self._rows[pen].append(row)
