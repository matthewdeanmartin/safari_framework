"""A few screens compared pixel by pixel: the font, styles, inverse and pictures.

Nothing here depends on the system's fonts, so the pixels are the same everywhere.
"""

import os
from pathlib import Path

import pygame
import pytest

from safari_apps.specimen.app import Specimen
from safari_apps.writer.app import samples as writer_samples
from safari_ui import App
from safari_ui.grid import Grid
from safari_ui.palette import PALETTES
from safari_ui.splash import splash
from safari_ui.window import paint

KEPT = Path(__file__).parent / "screens"


def specimen(columns, height):
    return paint(App("S", Specimen(), columns=columns).render(), PALETTES[0], height)


def graphics():
    screen = Specimen()
    screen.next_page()
    return paint(App("S", screen).render(), PALETTES[4], 15)


def title():
    grid = Grid(80)
    splash(grid, PALETTES[0], "Safari Writer", "Write", "1.2\n.3.", True, 0.5)
    return paint(grid, PALETTES[0])


@pytest.mark.parametrize(
    ("name", "draw"),
    [
        ("specimen-40", lambda: specimen(40, 8)),
        ("specimen-80", lambda: specimen(80, 16)),
        ("specimen-80-full-screen", lambda: specimen(80, 15)),
        ("graphics-paper-full-screen", graphics),
        (
            "writer-marks",
            lambda: paint(App("W", writer_samples()[0]).render(), PALETTES[1]),
        ),
        ("splash", title),
    ],
)
def test_pixels_are_as_approved(name, draw, tmp_path):
    now = draw()
    file = KEPT / f"{name}.png"
    if os.environ.get("APPROVE_SCREENS"):
        pygame.image.save(now, file)
    before = pygame.image.load(file)
    assert now.get_size() == before.get_size()
    same = pygame.image.tobytes(now, "RGB") == pygame.image.tobytes(before, "RGB")
    if not same:
        pygame.image.save(now, tmp_path / f"{name}.png")
    assert same, f"compare {file} with {tmp_path / name}.png"
