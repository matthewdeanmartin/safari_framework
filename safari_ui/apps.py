"""How an app describes itself, and how installed apps are found and started."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from safari_ui.app import App

__all__ = ["AppInfo", "Found", "find_apps", "installed_apps"]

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
    art: str = ""
    """A small drawing for the splash screen: rows of the digits 1, 2 and 3."""

    def start(self, path: Path | None = None) -> App:
        """Make the app, and tell it what its splash screen should say."""
        app = self.build(path)
        app.summary, app.art = self.summary, self.art
        return app


@dataclass(frozen=True)
class Found:
    """An entry point that claims to be an app."""

    entry: str
    package: str
    info: AppInfo | None
    problem: str = ""


def find_apps() -> list[Found]:
    """Look at every installed package. Loading an app imports its code."""
    found = []
    for entry in entry_points(group=GROUP):
        package = entry.dist.name if entry.dist else "?"
        try:
            info = entry.load()
        except Exception as error:  # noqa: BLE001 - somebody else's broken app
            problem = f"{type(error).__name__}: {error}"
            found.append(Found(entry.name, package, None, problem))
            continue
        if isinstance(info, AppInfo):
            found.append(Found(entry.name, package, info))
        else:
            found.append(Found(entry.name, package, None, "is not an AppInfo"))
    return found


def installed_apps() -> list[AppInfo]:
    """Every app that can be started, by name. Broken ones are left out."""
    infos = [found.info for found in find_apps() if found.info]
    return sorted(infos, key=lambda info: info.name)
