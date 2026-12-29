"""Every screen, as approved.

Each file in ``tests/screens`` is what one screen looked like when someone last agreed to
it. If a change is meant, run ``make screens`` and read the difference in git: that is the
design review.
"""

import os
from importlib import import_module
from pathlib import Path

import pytest

import safari_apps
from safari_ui import App, Screen
from safari_ui.check import build_app, build_samples

KEPT = Path(__file__).parent / "screens"
NAMES = sorted(
    p.parent.name for p in Path(safari_apps.__file__).parent.glob("*/app.py")
)


def screens(name):
    package = f"safari_apps.{name}"
    apps = [build_app(package), *(App("Sample", s) for s in build_samples(package))]
    help_app = build_app(package)
    from safari_ui.keys import Key

    help_app.press(Key.named("f1"))
    return [*apps, help_app]


@pytest.mark.parametrize("name", NAMES)
def test_screens_are_as_approved(name, monkeypatch, request):
    monkeypatch.setattr("safari_apps.cards.merge.today", lambda: "December 28, 2026")
    parts = []
    for number, app in enumerate(screens(name)):
        for columns in (80, 40):
            app.columns = columns
            kind = type(app.screen).__name__
            parts.append(
                f"=== {number} {kind}, {columns} columns\n{app.render().dump()}\n"
            )
    now = "\n".join(parts)
    file = KEPT / f"{name}.txt"
    if os.environ.get("APPROVE_SCREENS"):
        file.write_text(now, encoding="utf-8", newline="\n")
    assert file.exists(), "no approved screens yet: run make screens"
    assert now == file.read_text(encoding="utf-8"), "run make screens if this is meant"


@pytest.mark.parametrize("name", NAMES)
def test_no_screen_escapes_the_review(name):
    """Each kind of screen an app has must be among its samples, or be its first."""
    module = import_module(f"safari_apps.{name}.app")
    shown = {type(app.screen) for app in screens(name)}
    package = f"safari_apps.{name}."

    def ours(kind):
        for each in kind.__subclasses__():
            yield each
            yield from ours(each)

    made = {k for k in ours(Screen) if k.__module__.startswith(package)}
    bases = {base for kind in made for base in kind.__mro__[1:]}
    missing = {
        k.__name__ for k in made - shown - bases if not k.__name__.startswith("_")
    }
    assert module
    assert not missing, f"add these to samples(): {missing}"
