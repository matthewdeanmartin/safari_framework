"""Safari Writer: AtariWriter, had it kept the vibes and kept up with the times."""

from __future__ import annotations

import sys
import webbrowser
from functools import partial
from pathlib import Path

from safari_apps.writer import markdown
from safari_apps.writer.files import (
    Document,
    Recovery,
    list_documents,
    load,
    save,
)
from safari_apps.writer.spelling import Speller, Word, make_speller, next_unknown
from safari_ui import (
    App,
    AppInfo,
    Choice,
    EditorScreen,
    Menu,
    Outline,
    Picker,
    Reader,
    Screen,
    command,
    data_folder,
    elide,
    headings,
    html_page,
    preview,
    run,
    write_safely,
)

__all__ = ["APP", "build", "main", "samples"]


def recovery_folder() -> Path:
    return data_folder("writer") / "recovery"


MEASURE = 66  # letters in a comfortable line, for the preview


def dictionary_path() -> Path:
    return data_folder("writer") / "dictionary.txt"


class Preview(Reader):
    help_text = (
        "The document as it will read, without marks. Numbers in brackets are links, "
        "listed at the end. Export it from the editor with ^E to print it."
    )

    def __init__(self, title: str, text: str) -> None:
        super().__init__(f"Preview: {title}", preview(text), MEASURE)


class Writer(EditorScreen):
    help_text = (
        "Type to write. Hold SHIFT and move to select. In .md files, formatting marks "
        "are shown in inverse: # heading, **bold**, *italic*, - list, > quote. "
        "^K hides them, except in the paragraph you are in."
    )

    def __init__(self, document: Document, recovery: Recovery | None = None) -> None:
        super().__init__("", document.text)
        self.document = document
        self.recovery = recovery or Recovery(recovery_folder())
        self.editor.modified = recovery is not None
        self.speller: Speller | None = None
        self._name()

    def _name(self) -> None:
        path = self.document.path
        self.title = path.name if path else "Untitled"
        self.editor.formatter = markdown.line_format if self.document.markdown else None

    # -- saving ----------------------------------------------------------

    @command("ctrl+s", "Save")
    def save(self) -> None:
        if self.document.path is None:
            self.save_as()
        else:
            self._write(self.document.path)

    @command("ctrl+w", "Save as")
    def save_as(self) -> None:
        self.ask("Save as?", self._save_as, str(self.document.path or ""))

    def _save_as(self, name: str) -> None:
        if not name.strip():
            self.say("Not saved: no file name")
            return
        path = Path(name.strip()).expanduser()
        if not path.suffix:
            path = path.with_name(path.name + ".md")
        if path != self.document.path and path.exists():
            self.confirm(f"Replace {path.name}?", lambda: self._write(path))
        else:
            self._write(path)

    def _write(self, path: Path) -> None:
        old = self.document
        new = Document(path, self.editor.text, old.newline, old.bom)
        try:
            save(new)
        except OSError as error:
            self.say(f"Not saved: {error.strerror}")
            return
        self.document = new
        self.editor.modified = False
        self._name()
        self.say(f"Saved {path.name}")
        self.closed()

    # -- recovery --------------------------------------------------------

    def idle(self) -> None:
        if not self.editor.modified:
            return
        self.document.text = self.editor.text
        try:
            self.recovery.keep(self.document)
        except OSError as error:
            self.say(f"No recovery copy: {error.strerror}")

    def closed(self) -> None:
        """Saved or given up: either way the recovery copy has done its job."""
        try:
            self.recovery.discard()
        except OSError as error:
            self.say(f"Recovery copy remains: {error.strerror}")

    # -- the finished document -------------------------------------------

    @command("ctrl+p", "Preview")
    def preview(self) -> None:
        if self.document.markdown:
            self.open(Preview(self.title, self.editor.text))
        else:
            self.say("Only .md files have formatting to preview")

    @command("ctrl+e", "Export HTML")
    def export(self) -> None:
        path = self.document.path or Path("untitled.md")
        self.ask("Export as?", self._export, str(path.with_suffix(".html")))

    def _export(self, name: str) -> None:
        if not name.strip():
            self.say("Not exported: no file name")
            return
        path = Path(name.strip()).expanduser()
        if path.suffix.lower() not in (".html", ".htm"):
            path = path.with_name(path.name + ".html")
        if path.exists():
            self.confirm(f"Replace {path.name}?", partial(self._write_html, path))
        else:
            self._write_html(path)

    def _write_html(self, path: Path) -> None:
        page = html_page(
            self.editor.text, Path(self.title).stem, self.document.markdown
        )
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

    @command("ctrl+h", "Headings")
    def headings(self) -> None:
        found = headings(self.editor.text) if self.document.markdown else []
        if not found:
            self.say("No headings. Start a line with # to make one")
            return

        def row(heading: Outline, width: int) -> str:
            return elide("  " * (heading.level - 1) + heading.text, width)

        self.open(
            Picker("Headings", found, row),
            lambda heading: self.editor.move(heading.row, 0),
        )

    # -- spelling --------------------------------------------------------

    @command("f7", "Spelling")
    def spelling(self) -> None:
        """Go through the words the dictionary does not know, one at a time."""
        if self.speller is None:
            self.speller = make_speller(dictionary_path())
        if self.speller is None:
            self.say("No spelling dictionary was found")
            return
        self.editor.move(0, 0)
        self._next_word(self.speller, 0)

    def _next_word(self, speller: Speller, changed: int) -> None:
        editor = self.editor
        code = self.document.markdown
        word = next_unknown(editor.lines, editor.cursor, speller, code)
        if word is None:
            editor.move(*editor.cursor)
            self.say(f"Spelling checked. Words changed: {changed}")
            return
        editor.move(word.row, word.end, anchor=(word.row, word.start))
        go_on = partial(self._next_word, speller, changed)

        def change(new: str) -> None:
            editor.insert(new)
            self._next_word(speller, changed + 1)

        def accept() -> None:
            speller.accept(word.text)
            go_on()

        def learn() -> None:
            try:
                speller.learn(word.text)
            except OSError as error:
                self.say(f"Not added: {error.strerror}")
                return
            go_on()

        guesses = speller.suggest(word.text)[:5]
        self.choose(
            self._question(word, guesses),
            [
                Choice("S", "Skip", go_on),
                Choice(
                    "C", "Change", lambda: self.ask("Change to?", change, word.text)
                ),
                Choice("A", "Accept all", accept),
                Choice("D", "Add word", learn),
                *(
                    Choice(str(n), guess, partial(change, guess))
                    for n, guess in enumerate(guesses, start=1)
                ),
            ],
        )

    @staticmethod
    def _question(word: Word, guesses: list[str]) -> str:
        numbered = [f"{n} {guess}" for n, guess in enumerate(guesses, start=1)]
        return "  ".join([f"{word.text}?", *numbered])

    # -- writing ---------------------------------------------------------

    @command("ctrl+b", "Bold")
    def bold(self) -> None:
        self._format("**")

    @command("ctrl+i", "Italic")
    def italic(self) -> None:
        self._format("*")

    @command("ctrl+k", "Marks")
    def marks(self) -> None:
        """Show or hide formatting marks."""
        if not self.document.markdown:
            self.say("Only .md files have formatting")
            return
        self.editor.hide_marks = not self.editor.hide_marks
        shown = "hidden, except where you are" if self.editor.hide_marks else "shown"
        self.say(f"Marks {shown}")

    def _format(self, mark: str) -> None:
        editor = self.editor
        if not self.document.markdown:
            self.say("Only .md files have formatting")
            return
        (row, start), (last, end) = editor.selection or (editor.cursor, editor.cursor)
        if row != last:
            self.say("Select words in one paragraph")
            return
        line, start, end = markdown.toggle(editor.lines[row], start, end, mark)
        editor.replace_lines(row, row, [line])
        editor.move(row, end, anchor=(row, start))

    @command("ctrl+t", "Count words")
    def count(self) -> None:
        chosen = self.editor.selected()
        words = markdown.count_words(chosen or self.editor.text)
        self.say(f"{words} words" + (" selected" if chosen else ""))

    @command("ctrl+l", "Alphabetize")
    def alphabetize(self) -> None:
        if self.editor.selection is None:
            self.say("Select the lines first")
            return
        (first, _), (last, end) = self.editor.selection
        if end == 0:
            last -= 1  # the selection stops before this line begins
        lines = self.editor.lines[first : last + 1]
        self.editor.replace_lines(first, last, markdown.alphabetize(lines))
        self.editor.move(last, len(self.editor.lines[last]), anchor=(first, 0))


class MainMenu(Menu):
    help_text = "Safari Writer edits .txt and .md files. Press a letter to choose."

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        super().__init__(
            "Safari Writer",
            [
                Choice("C", "Create a document", self.create),
                Choice("E", "Edit a file in this folder", self.pick),
                Choice("O", "Open by file name", self.ask_name),
                Choice("R", "Recover unsaved work", self.recover),
                Choice("F11", "Full screen", self.full_screen),
                Choice("Q", "Quit", self.leave),
            ],
        )

    def create(self) -> None:
        self.open(Writer(Document()))

    def pick(self) -> None:
        try:
            names = list_documents(self.folder)
        except OSError as error:
            self.say(f"Cannot read folder: {error.strerror}")
            return
        self.open(
            Picker("Edit a file", names), lambda name: self.edit(self.folder / name)
        )

    def ask_name(self) -> None:
        self.ask("Open file?", self._open_name)

    def _open_name(self, name: str) -> None:
        if name.strip():
            self.edit(Path(name.strip()).expanduser())

    def edit(self, path: Path) -> None:
        try:
            document = load(path)
        except UnicodeDecodeError:
            self.say(f"{path.name} is not UTF-8 text")
        except OSError as error:
            self.say(f"Cannot open {path.name}: {error.strerror}")
        else:
            self.open(Writer(document))

    def recover(self) -> None:
        """Offer each copy by date and file name."""
        found: dict[str, Recovery] = {}
        for copy in Recovery.all(recovery_folder()):
            try:
                document = copy.read()
                when = f"{copy.when():%Y-%m-%d %H:%M:%S}"
            except OSError, ValueError:
                continue
            name = document.path.name if document.path else "Untitled"
            label = f"{when}  {name}"
            if label in found:
                label += f" ({copy.name[:4]})"
            found[label] = copy
        if not found:
            self.say("No unsaved work to recover")
            return
        self.open(
            Picker("Recover unsaved work", list(found)),
            lambda label: self._recover(found[label]),
        )

    def _recover(self, copy: Recovery) -> None:
        try:
            document = copy.read()
        except (OSError, ValueError) as error:
            self.say(f"Cannot recover: {error}")
            return
        self.open(Writer(document, copy))
        self.say("Recovered. Save it to keep it")

    def leave(self) -> None:
        self.app.quit()


SAMPLE = """\
# Dear Atari

Thank you for the 24 lines. I have **one** complaint, and it is *small*: the
`BREAK` key was next to nothing in particular, and I still pressed it.

- [Manuals](https://example.com/manuals) with actual jokes
- A cursor that waited politely

> The document was the screen.
"""


def samples() -> list[Screen]:
    plain = Document(Path("a-long-file-name-for-a-shopping-list.txt"), "Eggs\nÅpples")
    clean = Writer(Document(Path("letter.md"), SAMPLE))
    clean.editor.hide_marks = True
    clean.editor.move(1, 0)
    return [
        Writer(Document(Path("letter.md"), SAMPLE)),
        clean,
        Writer(plain),
        Preview("letter.md", SAMPLE),
    ]


def build(path: Path | None = None) -> App:
    menu = MainMenu(Path.cwd())
    app = App("Safari Writer", menu)
    if path:
        menu.edit(path)
    elif any(recovery_folder().glob("*.json")):
        menu.say("Unsaved work was found. Press R to recover it")
    return app


ART = """
..111111111111..
..1..........1..
..1.2222222..1..
..1.2222.....1..
..1.22222222.1..
1111111111111111
1.3.3.3.3.3.3.31
1..3.3.3.3.3.3.1
1....333333....1
1111111111111111
"""

APP = AppInfo(
    "Safari Writer", "Write .txt and .md files", build, (".txt", ".md"), art=ART
)


def main() -> None:
    run(APP.start(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
