"""Safari BASIC: an Atari that starts at READY."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from safari_apps.basic.atascii import EOL, from_unicode, to_unicode
from safari_apps.basic.blocks import is_modern
from safari_apps.basic.demos import DEMOS, FOLDER
from safari_apps.basic.language import STATEMENTS, shortest
from safari_apps.basic.machine import Machine, MemoryDisk
from safari_apps.basic.modern import MODERN_WORDS
from safari_apps.basic.numbers import BasicError
from safari_apps.basic.television import HEIGHT, WIDTH, picture
from safari_apps.basic.values import FUNCTIONS
from safari_ui import (
    App,
    AppInfo,
    Area,
    Canvas,
    Choice,
    EditorScreen,
    FilePicker,
    Key,
    Menu,
    Picker,
    Reader,
    Recovery,
    SaveAs,
    Screen,
    command,
    data_folder,
    elide,
    glyph,
    run,
    write_safely,
)

__all__ = ["APP", "build", "main", "samples"]

SUFFIXES = (".bas", ".lst", ".atb")
# The number of a key in the Atari's keyboard, which programs read from address 764.
_SCAN = dict(
    zip(
        "lj;kopu-+*ivcbxz4362510,./mn/reywqtw97908fhdgsa",
        [
            0,
            1,
            2,
            5,
            8,
            10,
            11,
            14,
            6,
            7,
            13,
            16,
            18,
            21,
            22,
            23,
            24,
            26,
            27,
            30,
            29,
            31,
            50,
        ]
        + [
            32,
            34,
            38,
            37,
            35,
            38,
            40,
            42,
            43,
            46,
            47,
            45,
            46,
            48,
            51,
            50,
            48,
            53,
            56,
            57,
        ]
        + [58, 61, 62, 63],
        strict=False,
    )
)
_SPECIAL = {
    "enter": (0x9B, 12),
    "backspace": (126, 52),
    "tab": (127, 44),
    "up": (28, 142),
    "down": (29, 143),
    "left": (30, 134),
    "right": (31, 135),
}


def _shape(letter: str) -> bytes:
    return bytes(glyph(letter, 8))


class FolderDisk(MemoryDisk):
    """Reads from the program's own folder, but writes only to a disk of our own.

    A program from a stranger can keep its high scores, and cannot touch your files.
    """

    def __init__(self, own: Path, beside: Path | None = None) -> None:
        super().__init__()
        self.own = own
        self.beside = beside

    def _find(self, name: str) -> Path | None:
        for folder in (self.own, self.beside):
            if folder is None or not folder.is_dir():
                continue
            for path in folder.iterdir():
                if path.name.upper() == name and path.is_file():
                    return path
        return None

    def read(self, name: str) -> bytes | None:
        path = self._find(name)
        try:
            return path.read_bytes() if path else None
        except OSError as error:
            raise BasicError(144, error.strerror or "") from error

    def write(self, name: str, data: bytes) -> None:
        try:
            self.own.mkdir(parents=True, exist_ok=True)
            write_safely(self.own / name, data)
        except OSError as error:
            raise BasicError(144, error.strerror or "") from error

    def delete(self, name: str) -> None:
        try:
            (self.own / name).unlink(missing_ok=True)
        except OSError as error:
            raise BasicError(144, error.strerror or "") from error

    def names(self) -> list[str]:
        found = set()
        for folder in (self.own, self.beside):
            if folder is not None and folder.is_dir():
                found |= {
                    path.name.upper() for path in folder.iterdir() if path.is_file()
                }
        return sorted(found)


def recovery_folder() -> Path:
    return data_folder("basic") / "recovery"


STOPS = "ESC STOPS THE PROGRAM"


class Console(Screen):
    """The Atari itself. It fills the window; F1 lists its keys."""

    frames = 30
    title = "Safari BASIC"
    help_text = (
        "An Atari with BASIC. At READY, type a line with a number to add it to the "
        'program, or without one to do it now: RUN, LIST, NEW, SAVE "D:NAME", LOAD '
        '"D:NAME". ESC or ^C stops a program, and at READY ESC leaves. The arrow keys are the '
        "joystick, and SPACE or CTRL is its button. F2, then F, turns sounds on. What a "
        "program writes to disk goes to a folder of its own, never over your files. ^S "
        "saves the program itself, wherever you like."
    )

    def __init__(
        self,
        machine: Machine,
        source: Path | None = None,
        recovery: Recovery | None = None,
    ) -> None:
        self.machine = machine
        self.recovery = recovery or Recovery(recovery_folder())
        self.listing: Listing | None = None
        """The editor, once it was opened."""
        self.source = source
        """Where the program came from, to save it again from the editor."""
        self.name = source.name if source else "program.lst"
        if source and source.is_relative_to(FOLDER):
            self.source = None  # a demo stays as it is
        self._note, self._note_left = "", 0.0
        self._was_running = False

    def note(self, words: str, seconds: float = 4) -> None:
        """Under the picture, where a program cannot write."""
        self._note, self._note_left = words, seconds

    def picture(self) -> Canvas:
        waiting = self.machine.state in ("ready", "line")
        canvas = picture(self.machine.screen, cursor=waiting)
        stopped = self._note == STOPS and self.machine.state in ("ready", "left")
        if self._note_left > 0 and not stopped:
            return _with_note(canvas, self._note)
        if self.machine.state == "ready":
            return _with_note(canvas, "F1 HELP  ^E EDIT  ESC MENU")
        return canvas

    def tick(self, seconds: float) -> None:
        machine, held = self.machine, self.app.held
        self._note_left -= seconds
        if machine.running_program and not self._was_running:
            self.note(STOPS)
        self._was_running = machine.running_program
        machine.greet()
        stick = 15
        for bit, name in enumerate(("up", "down", "left", "right")):
            if name in held:
                stick &= ~(1 << bit)
        machine.memory[632] = stick
        machine.memory[644] = 0 if held & {"space", "ctrl"} else 1
        keys = 7
        for bit, name in enumerate(("f5", "f4", "f3")):
            if name in held:
                keys &= ~(1 << bit)
        machine.memory[53279] = keys
        machine.memory[53775] = 251 if held - {"ctrl", "shift"} else 255
        machine.run(seconds * (8 if machine.fast else 1))
        self._sound()
        if machine.state == "left":
            machine.state = "ready"
            if self.unsaved():
                self.confirm("Lose unsaved changes?", self.close)
            else:
                self.close()

    def _sound(self) -> None:
        for voice, (pitch, shape, volume) in enumerate(self.machine.voices):
            clear = shape in (10, 14)
            hertz = 31960 / (pitch + 1) if clear else 6000 / (pitch / 8 + 1)
            self.app.tone(voice, hertz, volume / 30 if shape & 1 == 0 else 0, not clear)

    def _silence(self) -> None:
        for voice in range(4):
            self.app.tone(voice, 0, 0)

    def draw(self, area: Area) -> None:
        """Only seen under a question: the program that it is about."""
        lines = to_unicode(EOL.join(self.machine.listing(bare=False))).split("\n")
        for y, line in enumerate(lines[: area.height]):
            area.text(0, y, elide(line, area.width))

    def on_key(self, key: Key) -> None:
        # What people try, and it is what they mean.
        if key.name in ("ctrl+c", "pause", "ctrl+pause"):
            self.machine.break_key()
            return
        if self.machine.state == "run" and self.machine.running_program:
            self.note(STOPS)
        if key.name in _SPECIAL:
            code, scan = _SPECIAL[key.name]
            waiting = self.machine.state in ("ready", "line")
            if not waiting or key.name in ("enter", "backspace"):
                self.machine.press(code, scan)
        elif len(key.text) == 1:
            code = ord(from_unicode(key.text))
            low = key.text.lower()
            self.machine.press(
                code, _SCAN.get(low, 33) + (64 if low != key.text else 0)
            )

    # -- keeping the program ---------------------------------------------

    def _program(self) -> list[str]:
        """The program as it is now, also while it is being edited."""
        listing = self.listing
        if listing and listing in self.app.screens and listing.editor.modified:
            return [from_unicode(line) for line in listing.editor.lines]
        return self.machine.listing()

    def unsaved(self) -> bool:
        return self._program() != self.machine.saved

    def idle(self) -> None:
        if not self.unsaved():
            return
        path = self.source
        content = {
            "path": str(path.absolute()) if path else None,
            "name": self.name,
            "text": to_unicode(EOL.join(self._program())),
        }
        try:
            self.recovery.keep(content)
        except OSError as error:
            self.note(f"NO RECOVERY COPY: {error.strerror}")

    def closed(self) -> None:
        """Saved or given up: either way the recovery copy has done its job."""
        self._silence()
        self._discard()

    def _discard(self) -> None:
        try:
            self.recovery.discard()
        except OSError as error:
            self.note(f"RECOVERY COPY REMAINS: {error.strerror}")

    @command("ctrl+s", "Save")
    def save(self) -> None:
        self._silence()  # a running program waits meanwhile
        self.ask_where(self, lambda path: self.note(self.write(path)))

    def ask_where(self, screen: Screen, then: Callable[[Path], None]) -> None:
        old = self.source
        name = old.with_suffix(".lst") if old else self.name
        screen.open(SaveAs(name, ".lst", own=old), then)

    def write(self, path: Path) -> str:
        """In the Atari's own letters, so that a real one can ENTER it."""
        lines = self.machine.listing()
        data = "".join(line + EOL for line in lines).encode("latin-1", "replace")
        try:
            write_safely(path, data)
        except OSError as error:
            return f"Not saved: {error.strerror}"
        self.source, self.name = path, path.name
        self.machine.saved = lines
        self._discard()
        return f"Saved {path.name}"

    # -- keys ------------------------------------------------------------

    def back(self) -> bool:
        """ESC is the BREAK key while a program runs."""
        if self.machine.state in ("ready", "left"):
            return False
        self.machine.break_key()
        return True

    @command("ctrl+t", "Turbo")
    def turbo(self) -> None:
        """Eight times as fast, or as fast as an Atari."""
        self.machine.fast = not self.machine.fast
        self.note("EIGHT TIMES AS FAST" if self.machine.fast else "AS FAST AS AN ATARI")

    @command("ctrl+v", "Paste")
    def paste(self) -> None:
        """A whole listing, or whatever could have been typed."""
        lines = self.app.clipboard.get().replace("\r\n", "\n").split("\n")
        first = next((line for line in lines if line.strip()), "")
        if self.machine.state == "ready" and is_modern(first):
            try:
                self.machine.take([from_unicode(line) for line in lines])
            except BasicError as error:
                self.note(error.detail)
                return
            self.source = None
            self.note("TAKEN. TYPE RUN")
            return
        for code in from_unicode("\n".join(line.strip() for line in lines)):
            self.machine.press(ord(code))

    @command("ctrl+e", "Edit listing")
    def edit(self) -> None:
        self.machine.break_key()
        self._silence()
        self.listing = Listing(self)
        self.open(self.listing)

    @command("ctrl+o", "Printer")
    def printer(self) -> None:
        """What LPRINT wrote."""
        words = to_unicode("".join(self.machine.printed)) or "Nothing was printed."
        self.open(Reader("Printer", words))

    @command("f3", "OPTION")
    def option(self) -> None: ...

    @command("f4", "SELECT")
    def select(self) -> None: ...

    @command("f5", "START")
    def start(self) -> None: ...


class Listing(EditorScreen):
    help_text = (
        "The program as text. ^RETURN runs it, and ESC goes back to READY with your "
        "changes. Inverse letters are kept, and small letters outside quotes will do. "
        "If the first line is OPTION MODERN, lines need no numbers."
    )

    def __init__(self, console: Console, text: str | None = None) -> None:
        """``text`` is what was being edited when the power went."""
        self.console = console
        self.refused = self.wrong = ""
        machine = console.machine
        super().__init__("Listing", text or to_unicode(EOL.join(machine.listing())))
        self.editor.modified = text is not None
        if machine.stopped_line in machine.lines:
            self._go_to(machine.stopped_line)

    def _go_to(self, number: int) -> None:
        self.editor.move(sorted(self.console.machine.lines).index(number), 0)

    def unsaved(self) -> bool:
        return False  # going back keeps the changes in the machine

    def _take(self) -> str:
        """Give the program to the machine. Returns what it cannot read."""
        if self.editor.modified:
            self.wrong = self._take_text()
        return self.wrong

    def _take_text(self) -> str:
        machine = self.console.machine
        lines = [from_unicode(line) for line in self.editor.lines]
        if not is_modern(next((line for line in lines if line.strip(" ")), "")):
            return self._take_old(lines)
        try:
            machine.take(lines)
        except BasicError as error:
            self.refused = error.detail
            return error.detail
        machine.link()
        machine.clear_variables()
        if not machine.trouble:
            return ""
        trouble = machine.trouble[0]
        self._go_to(trouble.line)
        return f"{trouble.detail} (here)"

    def _take_old(self, lines: list[str]) -> str:
        machine = self.console.machine
        wrong, last = [], 0
        saved = machine.saved
        machine.new()
        machine.saved = saved
        for line in lines:
            words = line.strip(" ")
            if words and not words[0].isdigit():
                words = f"{last + 10} {words}"  # a line without a number gets one
            if not words:
                continue
            try:
                made = machine.enter_line(words)
            except BasicError as error:
                wrong.append(f"{to_unicode(words[:20])}: {error.detail}")
                continue
            last = made.number if made else last
            if made and made.wrong:
                wrong.append(f"Line {made.number}")
        machine.link()
        return f"Cannot read: {', '.join(wrong)}" if wrong else ""

    def _refused(self) -> bool:
        """The machine cannot even hold the lines, so what is here would be lost."""
        self.refused = ""
        self._take()
        if self.refused:
            self.say(self.refused)
        return bool(self.refused)

    def back(self) -> bool:
        return self._refused()

    def closed(self) -> None:
        self._take()

    @command("ctrl+enter", "Run")
    def run(self) -> None:
        if wrong := self._take():
            self.say(wrong)
            return
        self.editor.modified = False
        self.close()
        self.console.machine.run_command()

    @command("ctrl+s", "Save")
    def save(self) -> None:
        if self._refused():  # other mistakes can be saved
            return
        self.console.ask_where(self, self._write)

    def _write(self, path: Path) -> None:
        message = self.console.write(path)
        if message.startswith("Saved"):
            self.editor.modified = False
        self.say(message)


class Programs(FilePicker):
    """Programs in a folder, to run or to read."""

    help_text = (
        "RETURN opens a folder, or runs a program. E shows its listing first. U goes up "
        "to the folder around this one, H to your home folder, and D to the demos."
    )

    def __init__(self, folder: Path) -> None:
        super().__init__(folder, SUFFIXES)
        self.editing = False

    def go(self, folder: Path, select: Path | None = None) -> None:
        super().go(folder, select)
        if self.folder == FOLDER:
            self.title = "Demos"

    @command("e", "Edit")
    def edit(self) -> None:
        self.editing = True
        self.activate()  # which hands the program over, if it is one
        self.editing = False

    @command("d", "Demos")
    def demos(self) -> None:
        self.go(FOLDER)


class Words(Reader):
    help_text = "All the words of the language, with the shortest way to type each."

    def __init__(self) -> None:
        super().__init__("Words and abbreviations", word_list())


def word_list() -> str:
    """Made from the language itself, so that it cannot be wrong."""
    rows = [
        'Every abbreviation of Atari BASIC works, as in 10 GR.0:POS.2,5:?"HI".',
        "LIST writes them out.",
        "",
    ]
    for word in sorted({w.replace("_", " ") for w in STATEMENTS} - {"?", "GO TO"}):
        short = shortest(word)
        also = " or ?" if word == "PRINT" else ""
        rows.append(f"{word:<12}{short if short != word else ''}{also}")
    rows += ["", "After OPTION MODERN there are these as well.", ""]
    rows += _in_columns(sorted(set(MODERN_WORDS) - set(STATEMENTS)))
    rows += ["", "And these functions.", ""]
    rows += _in_columns(sorted([*FUNCTIONS, "INKEY$", "ERR", "ERR$"]))
    return "\n".join(rows)


def _in_columns(words: list[str]) -> list[str]:
    return [
        "".join(f"{w:<12}" for w in words[n : n + 3]) for n in range(0, len(words), 3)
    ]


def _with_note(canvas: Canvas, words: str) -> Canvas:
    """Letters in the lower border."""
    dots, left = bytearray(canvas.dots), (WIDTH - 8 * len(words)) // 2
    ink = len(canvas.colors)
    for down in range(8):
        for at, letter in enumerate(words):
            shape = glyph(letter, 8)[down]
            for bit in range(8):
                if shape & 128 >> bit:
                    dots[(HEIGHT - 16 + down) * WIDTH + left + 8 * at + bit] = ink
    dark = sum(canvas.colors[0]) < 380
    color = (190, 190, 190) if dark else (40, 40, 40)
    return Canvas(WIDTH, HEIGHT, bytes(dots), [*canvas.colors, color])


class MainMenu(Menu):
    help_text = (
        "Runs programs for the Atari 400, 800, XL and XE: listings (.LST or text) and "
        "files made with SAVE (.BAS). Try the demos, or start with an empty Atari. A "
        "program that begins with OPTION MODERN can use functions, blocks, lists, "
        "dictionaries and assembler."
    )

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        super().__init__(
            "Safari BASIC",
            [
                Choice("S", "Start at READY", self.start),
                Choice("D", "Demos", self.demos),
                Choice("P", "Programs in your folders", self.pick),
                Choice("O", "Open by file name", self.ask_name),
                Choice("R", "Recover unsaved work", self.recover),
                Choice("W", "Words and abbreviations", self.words),
                Choice("F11", "Full screen", self.full_screen),
                Choice("Q", "Quit", self.leave),
            ],
        )

    def _machine(self, beside: Path | None = None) -> Machine:
        return Machine(FolderDisk(data_folder("basic") / "disk", beside), _shape)

    def start(self) -> None:
        self.open(Console(self._machine()))

    def demos(self) -> None:
        self._browse(FOLDER)

    def pick(self) -> None:
        self._browse(self.folder)

    def _browse(self, folder: Path) -> None:
        programs = Programs(folder)

        def chosen(path: Path) -> None:
            if path.parent != FOLDER:
                self.folder = path.parent
            self.load(path, edit=programs.editing)

        self.open(programs, chosen)

    def words(self) -> None:
        self.open(Words())

    def ask_name(self) -> None:
        self.ask("Which file?", self._named)

    def _named(self, name: str) -> None:
        if name.strip():
            self.load(Path(name.strip().strip('"')).expanduser())

    def load(self, path: Path, edit: bool = False) -> None:
        machine = self._machine(path.parent)
        try:
            wrong = machine.load(path.read_bytes())
        except OSError as error:
            self.say(f"Cannot open {path.name}: {error.strerror}")
            return
        except BasicError as error:
            self.say(f"{path.name}: {error.detail}")
            return
        if not machine.lines:
            self.say(f"{path.name} has no numbered lines")
            return
        console = Console(machine, path)
        self.open(console)
        if edit:
            console.edit()
        elif wrong and not machine.outline.modern:
            lines = ", ".join(str(line.number) for line in wrong[:8])
            machine.write(0, f"CANNOT READ LINES {lines}{EOL}")
        else:
            machine.run_command()

    def recover(self) -> None:
        found = Recovery.labeled(recovery_folder(), lambda content: _kept(content)[1])
        if not found:
            self.say("No unsaved work to recover")
            return
        self.open(
            Picker("Recover unsaved work", list(found)),
            lambda label: self._recover(found[label]),
        )

    def _recover(self, copy: Recovery) -> None:
        """Into the editor, which can show lines that BASIC would refuse."""
        try:
            path, name, text = _kept(copy.read())
        except (OSError, ValueError) as error:
            self.say(f"Cannot recover: {error}")
            return
        machine = self._machine(path.parent if path else None)
        console = Console(machine, path, copy)
        console.name = name
        self.open(console)
        console.listing = Listing(console, text)
        console.open(console.listing)
        console.listing.say("Recovered. Save it to keep it")

    def leave(self) -> None:
        self.app.quit()


def _kept(content: dict[str, Any]) -> tuple[Path | None, str, str]:
    """Path, name and text from a recovery copy. ValueError if it is damaged."""
    path, name, text = (content.get(key) for key in ("path", "name", "text"))
    if not isinstance(name, str) or not isinstance(text, str):
        raise ValueError("damaged recovery copy")  # noqa: TRY004 - the file is wrong
    return Path(path) if isinstance(path, str) else None, name, text


def samples() -> list[Screen]:
    machine = Machine(shape=_shape)
    machine.load(DEMOS["hello"].read_bytes())
    machine.run_command()
    machine.run(1)
    console = Console(machine)
    return [
        console,
        Listing(console),
        Programs(FOLDER),
        Words(),
    ]


def build(path: Path | None = None) -> App:
    menu = MainMenu(Path.cwd())
    app = App("Safari BASIC", menu)
    if path and path.is_file():
        menu.load(path)
    elif path and path.is_dir():
        menu.folder = path
    return app


ART = """
1111111111111111
1..............1
1.2222.........1
1..............1
1.22.22222.....1
1.22.222.......1
1.3............1
1111111111111111
.11..........11.
1111111111111111
"""

APP = AppInfo("Safari BASIC", "Old programs and new", build, SUFFIXES, ART)


def main() -> None:
    run(APP.start(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
