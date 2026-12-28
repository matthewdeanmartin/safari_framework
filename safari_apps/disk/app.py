"""Safari Disk: look through folders and read text files. Changes nothing."""

from __future__ import annotations

import sys
from pathlib import Path

from safari_ui import App, Area, Key, ListBox, Reader, Screen, column, command, run

__all__ = ["build", "main"]

READ_LIMIT = 1_000_000


def size_label(size: int) -> str:
    if size < 1000:
        return f"{size}"
    if size < 1_000_000:
        return f"{size // 1000}K"
    return f"{size // 1_000_000}M"


def entry_row(entry: tuple[Path, str], width: int) -> str:
    path, label = entry
    return f"{column(path.name, width - 8)} {label:>6} "


class DiskIndex(Screen):
    help_text = "RETURN opens a folder or reads a text file. Nothing is changed."

    def __init__(self, folder: Path) -> None:
        self.list = ListBox[tuple[Path, str]](row=entry_row)
        self.by_size = False
        self.folder = folder
        self.load(folder)

    def load(self, folder: Path, select: str = "") -> str:
        """Show a folder. Returns an error message, or "" if all is well."""
        found = []
        try:
            for path in folder.iterdir():
                try:
                    is_folder = path.is_dir()
                    size = 0 if is_folder else path.stat().st_size
                except OSError:
                    continue  # vanished, or a link to nowhere
                order = -size if self.by_size else 0
                key = (not is_folder, order, path.name.lower())
                label = "<DIR>" if is_folder else size_label(size)
                found.append((key, path, label))
        except OSError as error:
            return f"Cannot open {folder.name}: {error.strerror}"
        found.sort(key=lambda entry: entry[0])
        self.folder = folder
        self.title = str(folder)
        entries = [(path, label) for _, path, label in found]
        names = [path.name for path, _ in entries]
        self.list.set_items(entries, names.index(select) if select in names else 0)
        return ""

    def status(self) -> str:
        return f"{len(self.list.items)} items"

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        else:
            area.text(0, 0, "This folder is empty.")

    def on_key(self, key: Key) -> None:
        if key.name == "backspace":
            self.up()
        else:
            self.list.on_key(key)

    @command("enter", "Open")
    def enter(self) -> None:
        if self.list.selected is None:
            return
        path = self.list.selected[0]
        if path.is_dir():
            self.say(self.load(path))
            return
        try:
            with path.open("rb") as stream:
                raw = stream.read(READ_LIMIT + 1)
            if len(raw) > READ_LIMIT:
                self.say(f"{path.name} is too long to read here")
                return
            text = raw.decode("utf-8-sig").replace("\r\n", "\n")
        except UnicodeDecodeError:
            self.say(f"{path.name} is not text")
        except OSError as error:
            self.say(f"Cannot read {path.name}: {error.strerror}")
        else:
            self.open(Reader(path.name, text))

    @command("u", "Up")
    def up(self) -> None:
        if self.folder.parent != self.folder:
            self.say(self.load(self.folder.parent, select=self.folder.name))

    @command("s", "Sort")
    def sort(self) -> None:
        self.by_size = not self.by_size
        error = self.load(self.folder)
        self.say(error or f"Sorted by {'size' if self.by_size else 'name'}")


def build(folder: Path | None = None) -> App:
    return App("Safari Disk", DiskIndex((folder or Path.cwd()).resolve()))


def main() -> None:
    run(build(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
