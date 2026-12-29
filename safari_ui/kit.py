"""Ready-made screens. Prefer these to writing your own."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from safari_ui.app import Choice, Screen, command
from safari_ui.folders import file_named
from safari_ui.grid import Area, column
from safari_ui.keys import Key
from safari_ui.parts import LineEdit, ListBox, TextEdit

__all__ = ["EditorScreen", "FilePicker", "Menu", "Picker", "SaveAs"]


class Menu(Screen):
    """Pick by letter, or with the arrow keys and RETURN."""

    def __init__(self, title: str, choices: Sequence[Choice], intro: str = "") -> None:
        keys = [choice.key.lower() for choice in choices]
        if len(set(keys)) != len(keys):
            raise ValueError(f"two menu choices share a key: {keys}")
        self.title = title
        self.intro = intro
        self.choices = list(choices)
        width = max((len(choice.label) for choice in choices), default=0)
        caps = max((len(choice.key) for choice in choices), default=0)
        self.list = ListBox([f" {c.key:<{caps}}  {c.label:<{width}} " for c in choices])

    def draw(self, area: Area) -> None:
        width = max((len(item) for item in self.list.items), default=0)
        width = min(width, area.width)
        used = len(self.choices) + (2 if self.intro else 0)
        top = max((area.height - used) // 3, 0)
        if self.intro:
            area.center(top, self.intro)
            top += 2
        left = max((area.width - width) // 2, 0)
        self.list.draw(area.sub(left, top, width, area.height - top))

    @command("enter", "Choose")
    def activate(self) -> None:
        if self.choices:
            self.choices[self.list.index].action()

    def on_key(self, key: Key) -> None:
        for i, choice in enumerate(self.choices):
            if key.matches(choice.key):
                self.list.index = i
                choice.action()
                return
        self.list.on_key(key)


class Picker[T](Screen):
    """Choose one item from a list. The result is that item.

    Items are shown with ``str``, or with ``row(item, width)`` as in ListBox.
    """

    def __init__(
        self,
        title: str,
        items: Sequence[T],
        row: Callable[[T, int], str] | None = None,
    ) -> None:
        self.title = title
        self.list = ListBox(items, row) if row else ListBox(items)

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        else:
            area.text(0, 0, "Nothing here.")

    def status(self) -> str:
        return f"{len(self.list.items)} items"

    @command("enter", "Choose")
    def activate(self) -> None:
        if self.list.selected is not None:
            self.close(self.list.selected)

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)


class _Folders(Picker[Path]):
    """Files, and the folders to walk through."""

    def __init__(self, folder: Path, suffixes: Sequence[str] = ()) -> None:
        """Only files with these endings, such as ".txt", or all if there are none."""
        super().__init__("", [], self._row)
        self.folder = folder.absolute()
        self.suffixes = tuple(suffix.lower() for suffix in suffixes)
        self.go(folder)

    def _row(self, path: Path, width: int) -> str:
        folder = path in self._folders
        name = ".." if path == self.folder.parent else path.name or str(path)
        return f"{column(name, width - 6)} {'<DIR>' if folder else ''}"

    def go(self, folder: Path, select: Path | None = None) -> None:
        """Show another folder."""
        folder = folder.absolute()
        folders, files = [], []
        try:
            for path in folder.iterdir():
                if path.name.startswith("."):
                    continue
                if path.is_dir():
                    folders.append(path)
                elif not self.suffixes or path.suffix.lower() in self.suffixes:
                    files.append(path)
        except OSError as error:
            if self._app:
                self.say(f"Cannot open {folder.name}: {error.strerror}")
            if folder != self.folder:
                return
        folders.sort(key=lambda path: path.name.lower())
        files.sort(key=lambda path: path.name.lower())
        above = [folder.parent] if folder.parent != folder else _other_drives(folder)
        self.folder, self.title = folder, str(folder)
        self._folders = {*above, *folders}
        items = [*above, *folders, *files]
        first = min(len(above) + (len(folders) if files else 0), len(items) - 1)
        self.list.set_items(items, items.index(select) if select in items else first)

    def status(self) -> str:
        count = len(self.list.items) - len(self._folders)
        return f"{count} file{'' if count == 1 else 's'}"

    @command("enter", "Open")
    def activate(self) -> None:
        path = self.list.selected
        if path is None:
            return
        if path in self._folders:
            self.go(path, self.folder if path == self.folder.parent else None)
        else:
            self.close(path)

    def go_up(self) -> None:
        self.go(self.folder.parent, self.folder)

    def on_key(self, key: Key) -> None:
        if key.name == "backspace":
            self.go_up()
        else:
            super().on_key(key)


class FilePicker(_Folders):
    """Choose a file, from this folder or any other. The result is its path."""

    help_text = (
        "RETURN opens a folder or chooses a file. U or BACKSPACE goes up to the folder "
        "around this one, and H to your home folder."
    )

    @command("enter", "Open")
    def activate(self) -> None:
        super().activate()

    @command("u", "Up")
    def up(self) -> None:
        self.go_up()

    @command("h", "Home")
    def home(self) -> None:
        self.go(Path.home())


class SaveAs(_Folders):
    """Where to save, and under which name. The result is a path that may be written to.

    It adds a missing suffix and asks before it hands over the name of a file that is
    there already, unless that is ``own``, the file being worked on.
    """

    help_text = (
        "Type a name and press RETURN. Arrow down goes to the folders below: RETURN "
        "opens one, or takes the name of a file. A name may also begin with a folder, "
        "as in letters/anna."
    )

    def __init__(
        self,
        name: str | Path,
        suffix: str,
        others: Sequence[str] = (),
        own: Path | None = None,
    ) -> None:
        """``name`` is a name to begin with, a folder, or both. ``others`` are suffixes that will do as well."""
        start = Path(name)
        if start.is_dir():
            folder, typed = start, ""
        else:
            folder, typed = start.parent, start.name
        self.field = LineEdit(typed)
        self.typing = True
        self.suffix = suffix
        self.others = tuple(others)
        self.own = own.absolute() if own else None
        super().__init__(folder if folder.is_dir() else Path.cwd(), (suffix, *others))

    def draw(self, area: Area) -> None:
        area.text(0, 0, "Save as:")
        if self.typing:
            self.field.draw(area.sub(9, 0, area.width - 9, 1))
        else:
            area.text(9, 0, column(self.field.value, area.width - 9))
        super().draw(area.sub(0, 2, area.width, area.height - 2))

    @command("enter", "Accept")
    def activate(self) -> None:
        path = self.list.selected
        if self.typing:
            self._take_name()
        elif path in self._folders:
            super().activate()
        elif path:
            self.field = LineEdit(path.name)
            self.typing = True

    def _take_name(self) -> None:
        typed = Path(self.field.value.strip()).expanduser()
        path = file_named(
            str(self.folder / typed) if self.field.value.strip() else "",
            self.suffix,
            self.others,
        )
        if path is None:
            self.say("That is not a file name")
        elif not path.parent.is_dir():
            self.say(f"There is no folder {path.parent.name}")
        elif path.exists() and path.absolute() != self.own:
            self.confirm(f"Replace {path.name}?", lambda: self.close(path))
        else:
            self.close(path)

    @command("ctrl+v", "Paste")
    def paste(self) -> None:
        self.typing = True
        self.field.insert(self.app.clipboard.get())

    def on_key(self, key: Key) -> None:
        if self.typing and key.name in ("down", "tab"):
            self.typing = False
        elif not self.typing and (
            key.name in ("tab", "shift+tab")
            or (key.name == "up" and self.list.index == 0)
        ):
            self.typing = True
        elif self.typing or key.text:
            self.typing = True
            self.field.on_key(key)
        else:
            super().on_key(key)


def _other_drives(here: Path) -> list[Path]:
    """On Windows, there is something beside the top folder."""
    if sys.platform == "win32":
        return [drive for name in os.listdrives() if (drive := Path(name)) != here]
    else:  # not a plain return: mypy calls that unreachable on one platform or the other
        return []


class EditorScreen(Screen):
    """A text editor. Subclass it and add a save command."""

    def __init__(self, title: str, text: str = "") -> None:
        self.title = title
        self.editor = TextEdit(text)
        self._needle = ""

    def draw(self, area: Area) -> None:
        self.editor.draw(area)

    def on_key(self, key: Key) -> None:
        self.editor.on_key(key)

    def unsaved(self) -> bool:
        return self.editor.modified

    def status(self) -> str:
        mark = "*" if self.editor.modified else ""
        return f"{mark}{self.editor.row + 1}:{self.editor.col + 1}"

    @command("ctrl+f", "Find")
    def find(self) -> None:
        self.ask("Find?", self._find, self._needle)

    def _find(self, needle: str) -> None:
        self._needle = needle
        self.find_next()

    @command("ctrl+g", "Again")
    def find_next(self) -> None:
        if not self.editor.find(self._needle):
            self.say("Not found")

    @command("ctrl+r", "Replace")
    def replace(self) -> None:
        self.ask("Replace?", self._replace_with, self._needle)

    def _replace_with(self, needle: str) -> None:
        if needle:
            self._needle = needle
            self.ask("With?", self._replace_from_top)

    def _replace_from_top(self, new: str) -> None:
        self.editor.move(0, 0)
        self._replace_next(new, 0)

    def _replace_next(self, new: str, done: int) -> None:
        """Step through the document, asking about each match."""
        needle = self._needle
        if not self.editor.find(needle, wrap_round=False):
            self.say(f"Replaced {done}")
            return

        def yes() -> None:
            self.editor.insert(new)
            self._replace_next(new, done + 1)

        def no() -> None:
            self._replace_next(new, done)

        def rest() -> None:
            self.say(f"Replaced {done + self.editor.replace_rest(needle, new)}")

        self.choose(
            "Replace this one?",
            [Choice("Y", "Yes", yes), Choice("N", "No", no), Choice("A", "All", rest)],
        )

    @command("ctrl+z", "Undo")
    def undo(self) -> None:
        if not self.editor.undo():
            self.say("Nothing to undo")

    @command("ctrl+y", "Redo")
    def redo(self) -> None:
        if not self.editor.redo():
            self.say("Nothing to redo")

    @command("ctrl+c", "Copy")
    def copy(self) -> None:
        if text := self.editor.selected():
            self.app.clipboard.put(text)
            self.say("Copied")

    @command("ctrl+x", "Cut")
    def cut(self) -> None:
        if text := self.editor.selected():
            self.app.clipboard.put(text)
            self.editor.delete(back=True)

    @command("ctrl+v", "Paste")
    def paste(self) -> None:
        if text := self.app.clipboard.get():
            self.editor.insert(text)

    @command("ctrl+a", "Select all")
    def select_all(self) -> None:
        self.editor.select_all()
