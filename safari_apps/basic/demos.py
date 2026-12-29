"""Programs to try, written for Safari BASIC. The numbered ones run on a real Atari, too."""

from __future__ import annotations

from pathlib import Path

__all__ = ["DEMOS", "FOLDER"]

FOLDER = Path(__file__).parent / "programs"
DEMOS = {path.stem: path for path in sorted(FOLDER.glob("*.lst"))}
