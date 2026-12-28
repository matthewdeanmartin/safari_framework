"""Mouse events, in characters and independent of pygame."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

__all__ = ["Mouse", "MouseHandler"]


@dataclass(frozen=True)
class Mouse:
    """One mouse event. x and y count from the corner of the area that handles it."""

    kind: Literal["press", "drag", "wheel"]
    x: int
    y: int
    clicks: int = 1
    """2 for a double click."""
    lines: int = 0
    """How far the wheel turned; positive is down."""


MouseHandler = Callable[[Mouse], bool]
"""Returns True to have RETURN pressed as well, as a double click in a list does."""
