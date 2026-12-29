"""Safari Slides: write a talk, arrange it, and give it."""

from __future__ import annotations

import sys
import webbrowser
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

from safari_apps.slides import deck as files
from safari_apps.slides.deck import Deck, Slide, problem, spoken
from safari_apps.slides.sheet import Placed, handout, pages, title
from safari_ui import (
    App,
    AppInfo,
    Area,
    Choice,
    EditorScreen,
    FilePicker,
    Key,
    ListBox,
    Menu,
    Picker,
    Reader,
    Recovery,
    SaveAs,
    Screen,
    command,
    data_folder,
    run,
    write_safely,
)

__all__ = ["APP", "build", "main", "samples"]

EXAMPLE = [
    "# The night sky\n\nA guide for December",
    "# Finding north\n\nLook for the Big Dipper.\n\n+ Find the two outer stars of the bowl.\n+ Follow their line toward Polaris.\n\nNote:\nPoint out the Little Dipper.",
    "# Your turn\n\nWhich way is home?",
]


HEIGHT = 20  # rows on a page of the show, of 24


def recovery_folder() -> Path:
    return data_folder("slides") / "recovery"


class Show(Screen):
    title = "Slide show"
    frame = False
    help_text = (
        "SPACE, RETURN or the right arrow shows the next point or slide, and the left "
        "arrow goes back. HOME and END go to the first and last slide. S shows your "
        "notes for this slide, to the audience as well if they see this window."
    )

    def __init__(self, slides: list[str], index: int = 0) -> None:
        self.slides = slides
        self.index = index
        self.page = self.step = 0

    def layout(self) -> list[list[Placed]]:
        return pages(self.slides[self.index], min(64, self.app.columns - 4), HEIGHT)

    def draw(self, area: Area) -> None:
        sheets = self.layout()
        rows = sheets[min(self.page, len(sheets) - 1)]
        top = (area.height - len(rows)) // 2
        body = max((p.width for p in rows if not p.line.heading), default=0)
        for y, placed in enumerate(rows, top):
            if placed.line.step <= self.step:
                width = placed.width if placed.line.heading else body
                x = (area.width - width) // 2
                placed.row.draw(area.sub(x, 0, area.width - x, area.height), y)

    @command("n", "Next")
    def advance(self) -> None:
        sheets = self.layout()
        self.page = min(self.page, len(sheets) - 1)
        for placed in sheets[self.page]:
            if placed.line.step > self.step:
                self.step = placed.line.step
                return
        if self.page + 1 < len(sheets):
            self.page += 1
        elif self.index + 1 < len(self.slides):
            self.index += 1
            self.page = self.step = 0
        else:
            self.say("End of show. ESC goes back")

    @command("p", "Previous")
    def retreat(self) -> None:
        sheets = self.layout()
        self.page = min(self.page, len(sheets) - 1)
        if self.step and any(p.line.step == self.step for p in sheets[self.page]):
            self.step -= 1
        elif self.page:
            self.page -= 1
        elif self.index:
            self.index -= 1
            sheets = self.layout()
            self.page = len(sheets) - 1
            self.step = max((p.line.step for sheet in sheets for p in sheet), default=0)

    @command("s", "Speaker notes")
    def notes(self) -> None:
        self.open(Notes(self.slides, self.index))

    def on_key(self, key: Key) -> None:
        if key.name in ("space", "enter", "right", "down", "pagedown"):
            self.advance()
        elif key.name in ("left", "up", "pageup", "backspace"):
            self.retreat()
        elif key.name in ("home", "end"):
            self.index = 0 if key.name == "home" else len(self.slides) - 1
            self.page = self.step = 0

    def back(self) -> bool:
        self.close(self.index)
        return True


class Notes(Reader):
    help_text = (
        "What you meant to say, and what comes next. ESC goes back to the slide."
    )

    def __init__(self, slides: list[str], index: int) -> None:
        words = spoken(slides[index])[1] or "No notes for this slide."
        after = slides[index + 1 : index + 2]
        words += (
            f"\n\nNext: {title(after[0])}" if after else "\n\nThis is the last slide."
        )
        super().__init__(f"Notes: {title(slides[index])}", words)


class SlideEditor(EditorScreen):
    help_text = (
        "Start a heading with # and a space. Use - for a bullet, or + to show it later. "
        "Put Note: on a line of its own before what only you should see. ^S keeps the "
        "slide in the deck, and ^S in the list writes the deck to its file."
    )

    def hint(self) -> str:
        if not self.editor.modified and self.editor.text:
            return problem(self.editor.text)
        return ""

    @command("ctrl+s", "Keep")
    def keep(self) -> None:
        source = self.editor.text.strip("\n")
        if issue := problem(source):
            self.say(issue)
        else:
            self.close(source)

    @command("ctrl+p", "Preview")
    def preview(self) -> None:
        self.open(Show([self.editor.text]))

    @command("ctrl+n", "Notes")
    def notes(self) -> None:
        lines = self.editor.lines
        for i, line in enumerate(lines):
            if line.strip().lower() in ("note:", "notes:", "::: notes"):
                if i + 1 < len(lines):
                    self.editor.move(i + 1, 0)
                else:
                    self.editor.move(i, len(line))
                    self.editor.insert("\n")
                return
        self.editor.move(len(lines) - 1, len(lines[-1]))
        self.editor.insert("\n\nNote:\n")


class DeckScreen(Screen):
    help_text = (
        "RETURN edits a slide, and C makes one after it. V starts the show here; HOME "
        "goes to the first slide. ^E makes a page to print, with your notes. A * at the "
        "top means that ^S has something to save."
    )

    def __init__(
        self, folder: Path, deck: Deck, recovery: Recovery | None = None
    ) -> None:
        self.folder = folder
        self.deck = deck
        self.title = deck.path.name if deck.path else "New deck"
        self.saved = None if recovery else deck.slides.copy()
        self.recovery = recovery or Recovery(recovery_folder())
        self.editing: tuple[SlideEditor, int, int] | None = None
        """The editor that is open, and which slides its text will replace."""
        self.list = ListBox[str]()
        self.refresh(0)

    @property
    def slides(self) -> list[Slide]:
        return self.deck.slides

    def refresh(self, index: int) -> None:
        names = [f"{i:3}  {title(s.text)}" for i, s in enumerate(self.slides, 1)]
        self.list.set_items(names, index)

    def unsaved(self) -> bool:
        return self.saved != self.slides

    def status(self) -> str:
        count = len(self.slides)
        mark = "* " if self.unsaved() else ""
        return f"{mark}{count} slide{'' if count == 1 else 's'}"

    def hint(self) -> str:
        return (
            "C Create   V View   M Move   ^S Save"
            if self.slides
            else "C Create the first slide"
        )

    def draw(self, area: Area) -> None:
        if self.slides:
            self.list.draw(area)
        else:
            area.center(8, "No slides yet")

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    def changed(self, index: int) -> None:
        self.refresh(index)
        if self.unsaved():
            self.say("Deck changed. ^S saves it")

    # -- slides ----------------------------------------------------------

    def _edit(self, name: str, text: str, index: int, count: int) -> None:
        """Open an editor. Its text takes the place of ``count`` slides."""
        editor = SlideEditor(name, text)
        self.editing = (editor, index, count)
        self.open(editor, lambda words: self._put(index, words, count))

    def _put(self, index: int, text: str, count: int) -> None:
        self.deck.slides = self._with(text, index, count)
        self.changed(index)

    def _with(self, text: str, index: int, count: int) -> list[Slide]:
        old = self.slides[index : index + count]
        slide = replace(old[0], text=text) if old else Slide(text)
        return [*self.slides[:index], slide, *self.slides[index + count :]]

    @command("enter", "Edit")
    def edit(self) -> None:
        if not self.slides:
            self.create()
            return
        at = self.list.index
        self._edit(f"Slide {at + 1}", self.slides[at].text, at, 1)

    @command("c", "Create")
    def create(self) -> None:
        at = self.list.index + 1 if self.slides else 0
        self._edit(f"Slide {at + 1}", "", at, 0)

    @command("v", "View")
    def view(self) -> None:
        if self.slides:
            texts = [slide.text for slide in self.slides]
            self.open(Show(texts, self.list.index), self.refresh)

    @command("m", "Move")
    def move(self) -> None:
        if self.slides:
            self.ask("Move to slide number?", self._move_to)

    def _move_to(self, value: str) -> None:
        if (
            not value.isdecimal()
            or len(value) > 9
            or not 1 <= int(value) <= len(self.slides)
        ):
            self.say(f"Choose 1 to {len(self.slides)}")
            return
        to = int(value) - 1
        self.slides.insert(to, self.slides.pop(self.list.index))
        self.changed(to)

    @command("d", "Delete")
    def delete(self) -> None:
        if self.slides:
            self.confirm(f"Delete slide {self.list.index + 1}?", self._remove)

    def _remove(self) -> None:
        del self.slides[self.list.index]
        self.changed(self.list.index)

    # -- files -----------------------------------------------------------

    @command("ctrl+s", "Save")
    def save(self) -> None:
        if self.deck.path:
            self._write(self.deck.path)
        else:
            self.save_as()

    @command("a", "Save as")
    def save_as(self) -> None:
        path = self.deck.path
        self.open(
            SaveAs(path or self.folder, ".slidemd", [".slidemd"], own=path), self._write
        )

    def _write(self, path: Path) -> None:
        try:
            files.save(self.deck, path)
        except OSError as error:
            self.say(f"Not saved: {error.strerror}")
            return
        except ValueError as error:
            self.say(f"Not saved: {error}")
            return
        self.deck.path = path
        self.folder = path.parent
        self.title = path.name
        self.saved = self.slides.copy()
        self.say(f"Saved {path.name}")
        self.closed()

    @command("ctrl+e", "Export HTML")
    def export(self) -> None:
        path = self.deck.path or self.folder / "talk.slidemd"
        self.open(
            SaveAs(path.with_suffix(".html"), ".html", [".htm"]), self._write_html
        )

    def _write_html(self, path: Path) -> None:
        page = handout([slide.text for slide in self.slides], Path(self.title).stem)
        try:
            write_safely(path, page.encode("utf-8"))
        except OSError as error:
            self.say(f"Not exported: {error.strerror}")
            return
        self.confirm(
            f"Exported {path.name}. Open in the browser, to print?",
            partial(self._browse, path),
        )

    def _browse(self, path: Path) -> None:
        if not webbrowser.open(path.resolve().as_uri()):
            self.say("No browser could be started")

    # -- recovery --------------------------------------------------------

    def idle(self) -> None:
        """Keep a copy, with the slide that is being written in its place."""
        slides = self.slides
        if self.editing and self.editing[0] in self.app.screens:
            editor, index, count = self.editing
            if editor.unsaved():
                slides = self._with(editor.editor.text, index, count)
        if slides == self.saved:
            return
        try:
            self.recovery.keep(files.to_copy(replace(self.deck, slides=slides)))
        except OSError as error:
            self.say(f"No recovery copy: {error.strerror}")

    def closed(self) -> None:
        """Saved or given up: either way the recovery copy has done its job."""
        try:
            self.recovery.discard()
        except OSError as error:
            self.say(f"Recovery copy remains: {error.strerror}")


class MainMenu(Menu):
    help_text = (
        "Write and give a talk. Try the example, or open a .slidemd file. A Markdown "
        "file can be opened too, and is saved as a new deck."
    )

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        super().__init__(
            "Safari Slides",
            [
                Choice("C", "Create a deck", self.create),
                Choice("O", "Open a deck", self.browse),
                Choice("T", "Try the example", self.example),
                Choice("R", "Recover unsaved work", self.recover),
                Choice("F11", "Full screen", self.full_screen),
                Choice("Q", "Quit", self.leave),
            ],
        )

    def create(self) -> None:
        screen = DeckScreen(self.folder, Deck())
        self.open(screen)
        screen.create()

    def example(self) -> None:
        self.open(DeckScreen(self.folder, Deck([Slide(text) for text in EXAMPLE])))

    def browse(self) -> None:
        self.open(FilePicker(self.folder, [".slidemd", ".md"]), self.load)

    def load(self, path: Path) -> None:
        try:
            deck = files.load(path)
        except UnicodeDecodeError:
            self.say(f"Cannot open {path.name}: it is not UTF-8 text")
            return
        except OSError as error:
            self.say(f"Cannot open {path.name}: {error.strerror}")
            return
        self.folder = path.parent
        if path.suffix.lower() != ".slidemd":
            deck.path = None  # a document may become a deck, but stays as it is
        self.open(DeckScreen(self.folder, deck))

    def recover(self) -> None:
        def name(content: dict[str, Any]) -> str:
            deck = files.from_copy(content)
            return deck.path.name if deck.path else "New deck"

        found = Recovery.labeled(recovery_folder(), name)
        if not found:
            self.say("No unsaved work to recover")
            return
        self.open(
            Picker("Recover unsaved work", list(found)),
            lambda label: self._recover(found[label]),
        )

    def _recover(self, copy: Recovery) -> None:
        try:
            deck = files.from_copy(copy.read())
        except (OSError, ValueError) as error:
            self.say(f"Cannot recover: {error}")
            return
        self.open(DeckScreen(self.folder, deck, copy))
        self.say("Recovered. Save it to keep it")

    def leave(self) -> None:
        self.app.quit()


CODE = """\
# Sorting

```python
# smallest first
names.sort()
```

**Fast**, and *stable*. See [the manual](https://example.com).
"""


def samples() -> list[Screen]:
    return [
        DeckScreen(
            Path(), Deck([Slide(t) for t in [*EXAMPLE, "# Café " + "very " * 20]])
        ),
        SlideEditor("Slide 2", EXAMPLE[1]),
        Show(EXAMPLE, 1),
        Show([CODE]),
        Notes(EXAMPLE, 1),
        DeckScreen(Path(), Deck()),
        SlideEditor("Slide 1", "# An example\n\n```\nprint(42)"),
    ]


def build(path: Path | None = None) -> App:
    menu = MainMenu(path if path and path.is_dir() else Path.cwd())
    app = App("Safari Slides", menu)
    if path and not path.is_dir():
        menu.load(path)
    return app


APP = AppInfo("Safari Slides", "Make slide shows", build, (".slidemd",))


def main() -> None:
    run(APP.start(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
