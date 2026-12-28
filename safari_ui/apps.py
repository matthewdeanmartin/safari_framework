"""How an app describes itself, and how installed apps are found and started."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from safari_ui.app import App

__all__ = ["AppInfo", "installed_apps"]

GROUP = "safari.apps"


@dataclass(frozen=True)
class AppInfo:
    """Put one in ``app.py`` as ``APP``, and list it in ``pyproject.toml``::

    [project.entry-points."safari.apps"]
    recipes = "safari_apps.recipes.app:APP"
    """

    name: str
    summary: str
    """A few words for a menu, such as "Write .txt and .md files"."""
    build: Callable[[Path | None], App]
    """Makes the app, opening a file or folder if one is given."""
    opens: tuple[str, ...] = ()
    """File suffixes this app edits or shows, in lowercase, such as ".md"."""


def installed_apps() -> list[AppInfo]:
    """Every app listed by an installed package. One that cannot load is left out."""
    found = []
    for entry in entry_points(group=GROUP):
        try:
            info = entry.load()
        except Exception:  # noqa: BLE001, S112 - somebody else's broken app is not our crash
            continue
        if isinstance(info, AppInfo):
            found.append(info)
    return sorted(found, key=lambda info: info.name)
