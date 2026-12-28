"""Screen palettes. Like GRAPHICS 0: one paper, one ink, one border. No more."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["PALETTES", "Palette", "Rgb"]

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
