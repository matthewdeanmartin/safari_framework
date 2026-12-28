"""Ready-made screens. Prefer these to writing your own."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from safari_ui.app import Choice, Screen, command
from safari_ui.grid import Area
from safari_ui.keys import Key
from safari_ui.parts import ListBox, TextEdit

__all__ = ["EditorScreen", "Menu", "Picker"]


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
