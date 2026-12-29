"""Developer tool: run, look at, check and create apps."""

from __future__ import annotations

import argparse
import keyword
import sys
from importlib import resources
from pathlib import Path

from safari_ui.app import App
from safari_ui.apps import find_apps
from safari_ui.check import build_app, build_samples, check_app
from safari_ui.testing import Robot

__all__ = ["main"]


def _new(name: str, parent: Path) -> int:
    if not name.isidentifier() or keyword.iskeyword(name) or name != name.lower():
        print(f"Not a usable name: {name!r}. Use lowercase letters, digits and _.")
        return 2
    folder = parent / name
    if folder.exists():
        print(f"{folder} already exists")
        return 1
    title = name.replace("_", " ").title()
    folder.mkdir(parents=True)
    for source in (resources.files("safari_ui") / "template").iterdir():
        if source.name.endswith(".txt"):
            text = source.read_text(encoding="utf-8")
            text = text.replace("{{name}}", name).replace("{{title}}", title)
            text = text.replace("{{parent}}", parent.name)
            target = folder / source.name.removesuffix(".txt")
            target.write_text(text, encoding="utf-8")
    print(f"Created {folder}. Run it: uv run python -m {parent.name}.{name}")
    return 0


def _look_at_all(package: str, folder: Path | None) -> None:
    """What a design review looks at, in one go."""
    if folder:
        folder.mkdir(parents=True, exist_ok=True)
    apps = [build_app(package)]
    apps += [App("Sample", screen) for screen in build_samples(package)]
    for number, app in enumerate(apps):
        for columns in (40, 80):
            app.columns = columns
            for part in ("", "help"):
                Robot(app).press(*(["f1"] if part else []))
                kind = type(app.screens[0]).__name__
                name = "-".join(filter(None, (str(number), kind, str(columns), part)))
                if folder:
                    from safari_ui.window import save_png

                    save_png(app, folder / f"{name}.png")
                    print(folder / f"{name}.png")
                else:
                    print(f"=== {name}\n{app.render().dump()}\n")
            Robot(app).press("esc")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="safari-ui", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("guide", help="print the guide to writing an app")
    commands.add_parser("apps", help="list the installed apps, and broken ones")
    new = commands.add_parser("new", help="create an app from the template")
    new.add_argument("name")
    new.add_argument("--into", type=Path, default=Path("safari_apps"))
    for name, text in (
        ("run", "open an app in a window"),
        ("check", "check an app against the house rules"),
        ("look", "press keys without a window, then print or save the screen"),
    ):
        sub = commands.add_parser(name, help=text)
        sub.add_argument("package", help="for example safari_apps.writer")
        if name == "look":
            sub.add_argument("keys", nargs="*", help="for example: down enter ctrl+s")
            sub.add_argument("--columns", type=int, choices=(40, 80), default=80)
            sub.add_argument("--sample", type=int, help="a screen from samples()")
            sub.add_argument("--png", type=Path, help="save an image instead of text")
            sub.add_argument(
                "--all",
                action="store_true",
                help="the first screen, every sample and their help, at both widths; "
                "with --png, images in that folder",
            )
    args = parser.parse_args(argv)

    sys.path.insert(0, str(Path.cwd()))
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    if args.command == "guide":
        guide = resources.files("safari_ui") / "APP_GUIDE.md"
        print(guide.read_text(encoding="utf-8"))
    elif args.command == "apps":
        for found in find_apps():
            state = found.info.name if found.info else f"BROKEN {found.problem}"
            print(f"{found.entry:<12} {found.package:<20} {state}")
    elif args.command == "new":
        return _new(args.name, args.into)
    elif args.command == "check":
        problems = check_app(args.package)
        print("\n".join(problems) or f"{args.package}: OK")
        return 1 if problems else 0
    elif args.command == "run":
        from safari_ui import run

        run(build_app(args.package))
    elif args.all:
        _look_at_all(args.package, args.png)
    else:
        if args.sample is None:
            app = build_app(args.package)
        else:
            samples = build_samples(args.package)
            if not 1 <= args.sample <= len(samples):
                names = [type(screen).__name__ for screen in samples]
                print(f"Samples are numbered from 1: {names}")
                return 2
            app = App("Sample", samples[args.sample - 1])
        app.columns = args.columns
        app.render()
        Robot(app).press(*args.keys)
        if args.png:
            from safari_ui.window import save_png

            save_png(app, args.png)
        else:
            print(app.render().dump())
    return 0
