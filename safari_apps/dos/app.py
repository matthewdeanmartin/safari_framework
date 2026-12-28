"""Safari DOS: starts the other apps and looks after files."""

from __future__ import annotations

import sys
from functools import partial
from pathlib import Path

from safari_apps.dos import files
from safari_apps.dos.files import Entry, FileProblem
from safari_ui import (
    App,
    AppInfo,
    Area,
    Choice,
    Key,
    ListBox,
    Menu,
    Picker,
    Reader,
    Screen,
    column,
    command,
    installed_apps,
    run,
)

__all__ = ["APP", "build", "main", "samples"]


def start(screen: Screen, info: AppInfo, path: Path | None = None) -> None:
    """Run an app in this window. ESC or Quit there comes back here."""
    try:
        guest = info.start(path)
    except Exception as error:  # noqa: BLE001 - whatever it is, DOS stays up
        screen.say(f"{info.name} did not start: {error}")
    else:
        screen.app.launch(guest)


def entry_row(entry: Entry, width: int) -> str:
    return f"{column(entry.path.name, width - 8)} {entry.label:>6} "


class Directory(Screen):
    help_text = (
        "RETURN opens a folder, or a file in the app that handles it. V reads any text "
        "file without changing it. Deleted files go to the recycle bin."
    )

    def __init__(self, folder: Path, apps: list[AppInfo]) -> None:
        self.folder = folder
        self.title = str(folder)
        self.apps = apps
        self.by_size = False
        self.problem = ""
        self.list = ListBox[Entry](row=entry_row)
        self.refresh()

    def refresh(self, select: str = "") -> None:
        """Read the folder again, keeping or choosing the selected name."""
        chosen = self.list.selected
        select = select or (chosen.path.name if chosen else "")
        try:
            entries = files.read_folder(self.folder, self.by_size)
            self.problem = ""
        except FileProblem as problem:
            entries, self.problem = [], str(problem)
        names = [entry.path.name for entry in entries]
        index = names.index(select) if select in names else self.list.index
        self.list.set_items(entries, index)

    def go(self, folder: Path, select: str = "") -> None:
        try:
            files.read_folder(folder)
        except FileProblem as problem:
            self.say(str(problem))
            return
        self.folder, self.title = folder, str(folder)
        self.list.index = 0
        self.refresh(select)

    def status(self) -> str:
        return f"{len(self.list.items)} items"

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        else:
            area.text(0, 0, column(self.problem or "This folder is empty.", area.width))

    def on_key(self, key: Key) -> None:
        if key.name == "backspace":
            self.up()
        else:
            self.list.on_key(key)

    @command("enter", "Open")
    def enter(self) -> None:
        entry = self.list.selected
        if entry is None:
            return
        if entry.folder:
            self.go(entry.path)
            return
        suffix = entry.path.suffix.lower()
        for info in self.apps:
            if suffix in info.opens:
                start(self, info, entry.path)
                return
        self.view()

    @command("v", "View")
    def view(self) -> None:
        entry = self.list.selected
        if entry is None or entry.folder:
            return
        try:
            self.open(Reader(entry.path.name, files.read_text(entry.path)))
        except FileProblem as problem:
            self.say(str(problem))

    @command("u", "Up")
    def up(self) -> None:
        if self.folder.parent != self.folder:
            self.go(self.folder.parent, select=self.folder.name)

    @command("c", "Copy")
    def copy(self) -> None:
        if entry := self.list.selected:
            path = entry.path
            name = f"{path.stem} copy{path.suffix}"
            self.ask("Copy to?", partial(self._copy, path), name)

    def _copy(self, path: Path, name: str) -> None:
        try:
            target = files.copy(path, name.strip())
        except FileProblem as problem:
            self.say(str(problem))
            return
        here = target.parent.resolve() == self.folder.resolve()
        self.refresh(target.name if here else "")
        self.say(f"Copied to {target.name if here else target}")

    @command("r", "Rename")
    def rename(self) -> None:
        if entry := self.list.selected:
            path = entry.path
            self.ask("New name?", partial(self._rename, path), path.name)

    def _rename(self, path: Path, name: str) -> None:
        try:
            target = files.rename(path, name.strip())
        except FileProblem as problem:
            self.say(str(problem))
            return
        self.refresh(target.name)
        self.say(f"Renamed to {target.name}")

    @command("d", "Delete")
    def delete(self) -> None:
        if entry := self.list.selected:
            what = f"folder {entry.path.name}" if entry.folder else entry.path.name
            self.confirm(f"Delete {what}?", partial(self._delete, entry.path))

    def _delete(self, path: Path) -> None:
        try:
            files.delete(path)
        except FileProblem as problem:
            self.say(str(problem))
            return
        self.refresh()
        self.say(f"Moved {path.name} to the recycle bin")

    @command("n", "New folder")
    def new_folder(self) -> None:
        self.ask("New folder?", self._new_folder)

    def _new_folder(self, name: str) -> None:
        try:
            target = files.make_folder(self.folder, name.strip())
        except FileProblem as problem:
            self.say(str(problem))
            return
        self.refresh(target.name)

    @command("s", "Sort")
    def sort(self) -> None:
        self.by_size = not self.by_size
        self.refresh()
        self.say(f"Sorted by {'size' if self.by_size else 'name'}")

    @command("l", "List again")
    def list_again(self) -> None:
        self.refresh()


class MainMenu(Menu):
    help_text = "Press a number to start an app, or a letter to look after files."

    def __init__(self, folder: Path, apps: list[AppInfo]) -> None:
        self.folder = folder
        self.apps = apps
        super().__init__(
            "Safari DOS",
            [
                *(
                    Choice(
                        str(number),
                        f"{info.name:<14} {info.summary}",
                        partial(start, self, info),
                    )
                    for number, info in enumerate(apps[:9], start=1)
                ),
                *([Choice("M", "More apps", self.more)] if len(apps) > 9 else []),
                Choice("D", "Disk directory", self.directory),
                Choice("H", "Home folder", self.home),
                Choice("O", "Options", self.options),
                Choice("F11", "Full screen", self.full_screen),
                Choice("Q", "Quit", self.leave),
            ],
        )

    def more(self) -> None:
        def row(info: AppInfo, width: int) -> str:
            return column(f"{info.name:<20} {info.summary}", width)

        self.open(Picker("Apps", self.apps, row), partial(start, self))

    def directory(self) -> None:
        self.open(Directory(self.folder, self.apps))

    def home(self) -> None:
        self.open(Directory(Path.home(), self.apps))

    def options(self) -> None:
        self.app.press(Key.named("f2"))

    def leave(self) -> None:
        self.app.quit()


def samples() -> list[Screen]:
    screen = Directory(Path(), [])
    screen.title = "C:\\safari"
    screen.list.set_items(
        [
            Entry(Path("letters"), True),
            Entry(
                Path("a very long name for a file about nothing much.txt"), False, 12
            ),
            Entry(Path("Ærøskøbing.md"), False, 48_200),
            Entry(Path("holiday.mov"), False, 2_100_000_000),
        ]
    )
    return [screen]


def build(path: Path | None = None) -> App:
    others = [info for info in installed_apps() if info.name != "Safari DOS"]
    return App("Safari DOS", MainMenu((path or Path.cwd()).resolve(), others))


ART = """
1111111111111111
1111122222211111
1111122222211111
1111111111111111
1111111..1111111
111111....111111
1111111..1111111
1111111111111111
1111111331111111
1111111331111111
"""

APP = AppInfo("Safari DOS", "Start apps, manage files", build, art=ART)


def main() -> None:
    run(APP.start(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
