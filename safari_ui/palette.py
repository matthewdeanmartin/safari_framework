"""Screen palettes. Like GRAPHICS 0: one paper, one ink, one border. No more."""

from __future__ import annotations

import colorsys
from dataclasses import dataclass

__all__ = ["PALETTES", "Palette", "Rgb", "attract"]

Rgb = tuple[int, int, int]


@dataclass(frozen=True)
class Palette:
    name: str
    paper: Rgb
    ink: Rgb
    border: Rgb


PALETTES = (
    Palette("Blue", (10, 62, 128), (168, 212, 255), (0, 0, 0)),
    Palette("Green", (10, 48, 24), (150, 232, 140), (0, 0, 0)),
    Palette("Amber", (48, 28, 0), (255, 190, 80), (0, 0, 0)),
    Palette("Gray", (32, 32, 32), (216, 216, 216), (0, 0, 0)),
    Palette("Paper", (232, 228, 212), (40, 40, 56), (184, 178, 160)),
)
"""Approximations of the look, not measured from a real machine."""


def attract(palette: Palette, step: int) -> Palette:
    """The colors of attract mode: other hues at no more than half brightness.

    The Atari did this so that a still picture would not burn into the television. It
    still helps an OLED screen, and it still looks like someone left the Atari on.
    """

    def shift(color: Rgb, spread: float) -> Rgb:
        hue, _, value = colorsys.rgb_to_hsv(*(part / 255 for part in color))
        hue = (hue + step * 0.13 + spread) % 1
        red, green, blue = colorsys.hsv_to_rgb(hue, 0.6, value / 2)
        return round(red * 255), round(green * 255), round(blue * 255)

    border = shift(palette.border, 0)
    return Palette("Attract", shift(palette.paper, 0), shift(palette.ink, 0.08), border)
