"""Where an app keeps its own files, such as settings and recovery copies."""

from __future__ import annotations

import os
import sys
from pathlib import Path

__all__ = ["data_folder"]


def data_folder(app: str) -> Path:
    """The app's private folder. It may not exist yet. SAFARI_HOME overrides the base."""
    if home := os.environ.get("SAFARI_HOME"):
        base = Path(home)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Safari"
    else:
        state = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
        base = Path(state) / "safari"
    return base / app
