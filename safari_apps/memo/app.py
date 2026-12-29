"""Memo Pad: what an Atari 400 or 800 showed when you gave it nothing else to do.

Theirs forgot everything when the power went off. This one has a single memo, saves it
at every key, and never asks about files.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from safari_ui import (
    App,
    AppInfo,
    Area,
    Key,
    Screen,
    TextEdit,
    command,
    data_folder,
    run,
    write_safely,
)

__all__ = ["APP", "build", "main", "samples"]

MARGIN = 2  # the first two columns stay empty, as they always did
SLOW = 0.05  # seconds; if saving takes longer, wait for a pause in the typing


class MemoFile:
    """The memo, the place of the cursor, and the last memo that was cleared."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.path = folder / "memo.txt"
        self._cleared = folder / "cleared.txt"
        self._place = folder / "place.json"
        self._known = b""

    def load(self) -> str:
        """Raises OSError if there is a memo but it cannot be read."""
        self._known = self.path.read_bytes() if self.path.exists() else b""
        try:
            return self._known.decode("utf-8-sig")
        except UnicodeDecodeError:  # another program saved it in its own way
            self._put_aside(self._known)
            return self._known.decode("cp1252", errors="replace")

    def _put_aside(self, raw: bytes) -> Path:
        """Keep what we are about to replace and did not write ourselves."""
        name, number = f"memo-{time.strftime('%Y%m%d-%H%M%S')}", 1
        path = self.folder / f"{name}.txt"
        while path.exists():
            number += 1
            path = self.folder / f"{name}-{number}.txt"
        write_safely(path, raw)
        return path

    def save(self, text: str) -> str:
        """Save the memo. Returns where another window's text went, if there was any."""
        self.folder.mkdir(parents=True, exist_ok=True)
        aside = ""
        now = self.path.read_bytes() if self.path.exists() else b""
        new = text.encode("utf-8")
        if now not in (self._known, new):  # a second Memo Pad has been writing
            aside = str(self._put_aside(now))
        write_safely(self.path, new)
        self._known = new
        return aside

    def keep_cleared(self, text: str) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        write_safely(self._cleared, text.encode("utf-8"))

    def last_cleared(self) -> str:
        try:
            return self._cleared.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            return ""

    def save_place(self, row: int, col: int) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self._place.write_text(json.dumps([row, col]), encoding="utf-8")

    def load_place(self) -> tuple[int, int]:
        try:
            row, col = json.loads(self._place.read_text(encoding="utf-8"))
            return int(row), int(col)
        except OSError, ValueError, TypeError:
            return 0, 0


class MemoPad(Screen):
    title = "SAFARI COMPUTER - MEMO PAD"
    help_text = (
        "Type. There is one memo, and it is saved at every key, so you can switch off "
        "whenever you like. Hold SHIFT and move to select."
    )
    ask_to_quit = False  # there is nothing to lose

    def __init__(self, file: MemoFile) -> None:
        self.file = file
        self.editor = TextEdit(file.load().replace("\r\n", "\n"))
        row, col = file.load_place()
        row = max(0, min(row, len(self.editor.lines) - 1))
        self.editor.move(row, max(0, min(col, len(self.editor.lines[row]))))
        self.problem = ""
        self._took = 0.0

    def status(self) -> str:
        if self.problem:
            return "NOT SAVED"
        return "" if self.editor.modified else "saved"

    def unsaved(self) -> bool:
        """Only when saving fails. Then the framework asks before leaving."""
        self.save()
        return self.editor.modified

    def draw(self, area: Area) -> None:
        self.editor.draw(area.sub(MARGIN, 0, area.width - MARGIN, area.height))

    def on_key(self, key: Key) -> None:
        self.editor.on_key(key)
        self._changed()

    def _changed(self) -> None:
        if self._took < SLOW:
            self.save()

    def save(self) -> None:
        if not self.editor.modified:
            return
        begun = time.monotonic()
        try:
            aside = self.file.save(self.editor.text)
        except OSError as error:
            self.problem = error.strerror or str(error)
            self.say(f"Not saved: {self.problem}")
            return
        self._took = time.monotonic() - begun
        self.problem = ""
        self.editor.modified = False
        if aside:
            self.say(f"Another Memo Pad wrote here too. Its text: {aside}")

    def idle(self) -> None:
        self.save()
        try:
            self.file.save_place(*self.editor.cursor)
        except OSError as error:
            self.say(f"The cursor's place was not saved: {error.strerror}")

    def closed(self) -> None:
        self.idle()

    @command("ctrl+x", "Cut")
    def cut(self) -> None:
        if text := self.editor.selected():
            self.app.clipboard.put(text)
            self.editor.delete(back=True)
            self._changed()

    @command("ctrl+c", "Copy")
    def copy(self) -> None:
        if text := self.editor.selected():
            self.app.clipboard.put(text)
            self.say("Copied")

    @command("ctrl+v", "Paste")
    def paste(self) -> None:
        if text := self.app.clipboard.get():
            self.editor.insert(text)
            self._changed()

    @command("ctrl+l", "Clear")
    def clear(self) -> None:
        """No question asked, because it can be undone, even tomorrow."""
        if not self.editor.text:
            return
        try:
            self.file.keep_cleared(self.editor.text)
        except OSError as error:
            self.say(f"Not cleared: {error.strerror}")
            return
        self.editor.select_all()
        self.editor.delete(back=True)
        self._changed()
        self.say("Cleared. ^Z brings it back")

    @command("ctrl+z", "Undo")
    def undo(self) -> None:
        if self.editor.undo():
            self._changed()
        elif not self.editor.text and (text := self.file.last_cleared()):
            self.editor.insert(text)
            self._changed()
            self.say("The memo you cleared is back")
        else:
            self.say("Nothing to undo")

    @command("ctrl+a", "Select all")
    def select_all(self) -> None:
        self.editor.select_all()


class _SampleFile(MemoFile):
    def load(self) -> str:
        return "Buy joystick.\n\nCall Mom. Tell her the TV is fine.\n"

    def load_place(self) -> tuple[int, int]:
        return 3, 0

    def save(self, text: str) -> str:
        return ""


def samples() -> list[Screen]:
    return [MemoPad(_SampleFile(Path()))]


def build(path: Path | None = None) -> App:
    """There is one memo, so ``path`` is ignored."""
    return App("Memo Pad", MemoPad(MemoFile(data_folder("memo"))))


ART = """
.1.1.1.1.1.1.1..
1111111111111111
1..............1
1.22222.2222...1
1..............1
1.222.22222222.1
1..............1
1.2222.3.......1
1......3.......1
1111111111111111
"""

APP = AppInfo("Memo Pad", "One memo, always saved", build, art=ART)


def main() -> None:
    run(APP.start())
