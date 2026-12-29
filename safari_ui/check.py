"""House rules an app must pass. Run with ``safari-ui check safari_apps.NAME``."""

from __future__ import annotations

import ast
from importlib import import_module
from pathlib import Path

from safari_ui.app import App, Screen
from safari_ui.apps import AppInfo
from safari_ui.keys import Key
from safari_ui.testing import Robot

__all__ = ["build_app", "build_samples", "check_app"]

SHARED_KEYS = {
    "f7": "Spelling",
    "ctrl+p": "Preview",
    "ctrl+a": "Select all",
    "ctrl+c": "Copy",
    "ctrl+f": "Find",
    "ctrl+g": "Again",
    "ctrl+r": "Replace",
    "ctrl+s": "Save",  # to a file; see KEEP
    "ctrl+v": "Paste",
    "ctrl+x": "Cut",
    "ctrl+y": "Redo",
    "ctrl+z": "Undo",
}
"""Keys that mean the same thing in every app. See spec/DESIGN.md."""
KEEP = "Keep"
"""What ^S is called where the work goes back to a screen that still has to be saved."""

OTHER_TOOLKITS = {"pygame", "textual", "rich", "curses", "tkinter", "blessed", "urwid"}


def build_app(package: str) -> App:
    """Import ``package.app`` and call its ``build()``."""
    app = import_module(f"{package}.app").build()
    if not isinstance(app, App):
        raise TypeError(f"{package}.app.build() must return a safari_ui.App")
    return app


def build_samples(package: str) -> list[Screen]:
    """The screens from the app's optional ``samples()``, for checks and review."""
    make = getattr(import_module(f"{package}.app"), "samples", None)
    return list(make()) if make else []


def _check_info(package: str) -> list[str]:
    info = getattr(import_module(f"{package}.app"), "APP", None)
    if not isinstance(info, AppInfo):
        return ["app.py has no APP = AppInfo(...), so Safari DOS cannot list it"]
    if not info.summary or len(info.summary) > 28:
        return ["the summary in APP must have 1 to 28 characters"]
    return []


def _imports(path: Path) -> list[str]:
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                names.append("." * node.level)
            elif node.module:
                names += [node.module]
                names += [f"{node.module}.{alias.name}" for alias in node.names]
    return names


def _check_imports(package: str) -> list[str]:
    problems = []
    parent = package.rpartition(".")[0]
    folder = Path(import_module(package).__file__ or "").parent
    for path in sorted(folder.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        modules = {
            node.module
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.ImportFrom) and node.module
        }
        for name in _imports(path):
            where = f"{path.name}: "
            if name.startswith("."):
                problems.append(where + "use absolute imports")
            elif name.split(".")[0] in OTHER_TOOLKITS:
                problems.append(where + f"imports {name}; use safari_ui instead")
            elif name in modules and name.startswith("safari_ui."):
                problems.append(where + f"imports {name}; import from safari_ui")
            elif (
                parent
                and name.startswith(parent + ".")
                and name != package
                and not name.startswith(package + ".")
            ):
                problems.append(where + f"imports another app: {name}")
    return problems


def _check_screen(app: App) -> list[str]:
    """Check the screen that is showing, at both widths. Presses only F1."""
    screen = app.screen
    problems = []
    if not screen.title:
        problems.append("no title")
    if not screen.help_text.strip():
        problems.append("no help_text")
    for choice in screen.bindings():
        key, label = choice.key, choice.label
        kept = key == "ctrl+s" and label == KEEP
        if key in SHARED_KEYS and label != SHARED_KEYS[key] and not kept:
            problems.append(f"{key} means {SHARED_KEYS[key]!r}, not {label!r}")
        if len(label.split()) > 2:
            problems.append(f"label longer than two words: {label!r}")
    for columns in (40, 80):
        app.columns = columns
        for clipped in app.render().clipped:
            problems.append(f"{columns} columns: text does not fit: {clipped!r}")
        Robot(app).press("f1")
        if app.render().clipped:
            problems.append(f"{columns} columns: help does not fit")
        app.press(Key.named("esc"))
    name = type(screen).__name__
    return [f"{name}: {problem}" for problem in problems]


def check_app(package: str) -> list[str]:
    """Return the problems found in the first screen and every sample screen."""
    problems = _check_imports(package) + _check_info(package)
    problems += _check_screen(build_app(package))
    for sample in build_samples(package):
        problems += _check_screen(App("Sample", sample))
    return list(dict.fromkeys(problems))
