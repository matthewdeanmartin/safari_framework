"""Screens and the app that runs them.

The framework owns the frame: row 0 is the title bar, the last two rows are the
message line and the key bar. A screen only ever draws in the 21 rows between.
"""

from __future__ import annotations

import contextlib
import threading
import time
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from queue import Empty, SimpleQueue
from typing import Any, ClassVar

from safari_ui.folders import data_folder
from safari_ui.grid import ROWS, Area, Grid, elide
from safari_ui.keys import Key, key_label
from safari_ui.mouse import Mouse, MouseHandler
from safari_ui.palette import PALETTES, Palette
from safari_ui.parts import LineEdit, Paragraph, TextView
from safari_ui.picture import Canvas, Picture
from safari_ui.settings import Settings
from safari_ui.splash import JINGLE, SECONDS, splash

__all__ = ["App", "Choice", "Confirm", "Prompt", "Reader", "Screen", "command"]

Then = Callable[[Any], None]
EVERYWHERE = [
    ("f1", "Help"),
    ("f2", "Options"),
    ("esc", "Go back"),
    ("f9", "40 or 80 columns"),
    ("f10", "Change colors"),
    ("f11", "Full screen"),
]


def command[F: Callable[..., None]](key: str, label: str) -> Callable[[F], F]:
    """Bind a Screen method to a key. It appears in the key bar and in F1 help."""
    if key in dict(EVERYWHERE):
        raise ValueError(f"{key} belongs to the framework")

    def mark(method: F) -> F:
        setattr(method, "_safari_command", (key, label))  # noqa: B010
        return method

    return mark


@dataclass(frozen=True)
class Choice:
    """The key that picks it, a label, and what it does."""

    key: str
    label: str
    action: Callable[[], None]


class Screen:
    """One full screen of an app. Subclass it, or use one from the kit."""

    title = ""
    help_text = ""
    """Shown by F1, above the automatic list of keys."""

    frames = 0
    """How many times a second ``tick`` is called while this screen is in front."""
    frame = True
    """False: no title, no key bar, and all 24 rows for ``draw``. For showing, not for working."""
    ask_to_quit = True
    """Whether ESC on an app's first screen asks before quitting."""

    _commands: ClassVar[dict[str, tuple[str, str]]] = {}
    _app: App | None = None
    _working = ""  # what a background job is doing, for the message line
    _job = 0  # the number of the latest job; results of older ones are dropped

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        # A screen's own commands come first, so the key bar shows them first.
        found: dict[str, tuple[str, str]] = {}
        for base in cls.__mro__:
            for name, value in vars(base).items():
                if marked := getattr(value, "_safari_command", None):
                    found.setdefault(marked[0], (marked[1], name))
        cls._commands = found

    # -- override these --------------------------------------------------

    def draw(self, area: Area) -> None:
        """Draw the body. Called after every key; draw everything, every time."""

    def on_key(self, key: Key) -> None:
        """Handle a key that no command claimed."""

    def status(self) -> str:
        """Short text for the right end of the title bar."""
        return ""

    def picture(self) -> Picture | Canvas | None:
        """Return a picture to show it instead of letters. The frame goes as well."""
        return None

    def hint(self) -> str:
        """Shown on the message line while there is no message."""
        return ""

    def unsaved(self) -> bool:
        """If True, the framework asks before leaving this screen."""
        return False

    def back(self) -> bool:
        """ESC was pressed. Return True if it was for something inside this screen."""
        return False

    def tick(self, seconds: float) -> None:
        """Move on by this much time. Only for screens with ``frames``."""

    def idle(self) -> None:
        """Called once when the user pauses after pressing keys. Keep it quick."""

    def closed(self) -> None:
        """Called when the user leaves this screen or quits. Not called in a crash."""

    def bindings(self) -> list[Choice]:
        """This screen's commands, in the order the key bar shows them."""
        found = self._commands.items()
        return [Choice(key, label, getattr(self, name)) for key, (label, name) in found]

    # -- call these ------------------------------------------------------

    @property
    def app(self) -> App:
        if self._app is None:
            raise RuntimeError("this screen is not open yet")
        return self._app

    def open(self, screen: Screen, then: Then | None = None) -> None:
        """Show another screen. ``then(result)`` runs if it finishes with one.

        If the user backs out with ESC, ``then`` is not called.
        """
        self.app.open(screen, then)

    def close(self, result: Any = None) -> None:
        """Leave this screen, handing a result to whoever opened it."""
        self.app.close(self, result)

    def say(self, message: str) -> None:
        """Show a message until the next key press."""
        self.app.message = message

    def work[T](
        self,
        label: str,
        job: Callable[[], T],
        then: Callable[[T], None],
        failed: Callable[[Exception], None] | None = None,
    ) -> None:
        """Do something slow without freezing the screen.

        ``job()`` runs in a thread: it must not touch screens, only return a result.
        ``then(result)`` runs back here. Errors go to ``failed``, or are shown. The
        label, such as "Fetching posts", stays on the message line meanwhile. If the
        user leaves the screen, the result is dropped.
        """
        if self._working:
            self.say(f"Still busy: {self._working}")
            return
        self._job += 1
        self._working = label
        self.app._start(self, self._job, job, then, failed)

    @property
    def busy(self) -> bool:
        return bool(self._working)

    def ask(self, question: str, then: Callable[[str], None], value: str = "") -> None:
        """Ask for a line of text on the message line."""
        self.open(Prompt(question, value), then)

    def ask_in_turn(
        self, questions: Sequence[str], then: Callable[[list[str]], None]
    ) -> None:
        """Ask several things, one after another, as Atari DOS did. ESC drops it all."""

        def ask_next(answers: list[str]) -> None:
            if len(answers) == len(questions):
                then(answers)
            else:
                following = questions[len(answers)]
                self.ask(following, lambda answer: ask_next([*answers, answer]))

        ask_next([])

    def confirm(self, question: str, then: Callable[[], None]) -> None:
        """Ask a yes/no question. ``then()`` runs only on yes."""
        self.open(Confirm(question), lambda _: then())

    def full_screen(self) -> None:
        """Same as F11. Put it in your first menu, where people will find it."""
        self.app.press(Key.named("f11"))

    def choose(self, question: str, choices: Sequence[Choice]) -> None:
        """Ask a question with a few one-letter answers. ESC picks none of them."""
        self.open(Question(question, choices), lambda choice: choice.action())


class LineScreen(Screen):
    """Takes over only the message line. The screen below stays visible."""


class Prompt(LineScreen):
    def __init__(self, question: str, value: str = "") -> None:
        self.question = question
        self.field = LineEdit(value)

    def draw(self, area: Area) -> None:
        question = elide(self.question, area.width // 2)
        area.text(0, 0, question)
        left = len(question) + 1
        self.field.draw(area.sub(left, 0, area.width - left, 1))

    @command("enter", "Accept")
    def accept(self) -> None:
        self.close(self.field.value)

    @command("ctrl+v", "Paste")
    def paste(self) -> None:
        self.field.insert(self.app.clipboard.get())

    def on_key(self, key: Key) -> None:
        self.field.on_key(key)


class Confirm(LineScreen):
    def __init__(self, question: str) -> None:
        self.question = question

    def draw(self, area: Area) -> None:
        area.text(0, 0, elide(self.question, area.width))

    @command("y", "Yes")
    def yes(self) -> None:
        self.close(True)

    @command("n", "No")
    def no(self) -> None:
        self.close()


class Question(LineScreen):
    def __init__(self, question: str, choices: Sequence[Choice]) -> None:
        self.question = question
        self.choices = choices

    def draw(self, area: Area) -> None:
        area.text(0, 0, elide(self.question, area.width))

    def bindings(self) -> list[Choice]:
        return [
            Choice(choice.key.lower(), choice.label, partial(self.close, choice))
            for choice in self.choices
        ]


class Reader(Screen):
    """Scrolling read-only text."""

    def __init__(
        self, title: str, text: str | Sequence[Paragraph], measure: int = 0
    ) -> None:
        self.title = title
        self.view = TextView(text, measure)

    def draw(self, area: Area) -> None:
        self.view.draw(area)

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)


class Clipboard:
    """In-memory clipboard. The window replaces it with the system one."""

    def __init__(self) -> None:
        self._text = ""

    def get(self) -> str:
        return self._text

    def put(self, text: str) -> None:
        self._text = text


class App:
    """A stack of screens plus the settings they share. Knows nothing of pygame."""

    def __init__(self, name: str, root: Screen, *, columns: int = 80) -> None:
        if columns not in (40, 80):
            raise ValueError("columns must be 40 or 80")
        self.name = name
        self.display = Settings(columns=columns)
        self.summary = ""
        self.art = ""
        """Shown by the splash screen. ``AppInfo.start`` fills these in."""
        self.live = False
        """Whether there is a window, and so time for a splash screen."""
        self.player: Callable[[Sequence[tuple[int, int]]], None] = lambda notes: None
        self.toner: Callable[[int, float, float, bool], None] = lambda *how: None
        self.held: set[str] = set()
        """The names of the keys that are down right now, such as "left" and "space"."""
        self._ticked = 0.0
        self._splash_from = 0.0
        self.message = ""
        self.clipboard = Clipboard()
        self.running = True
        self._stack: list[tuple[Screen, Then | None]] = []
        self._quitting: Screen | None = None
        self._grid = Grid(columns)
        self._held: tuple[Area, MouseHandler] | None = None
        self._guest: App | None = None
        self._done: SimpleQueue[Callable[[], None]] = SimpleQueue()
        self.wake: Callable[[], None] = lambda: None
        """Called from a thread when a job is done. The window sets it."""
        self._leaving = False  # the window was closed while a guest was running
        self.open(root)

    @property
    def columns(self) -> int:
        return self.display.columns

    @columns.setter
    def columns(self, columns: int) -> None:
        self.display.columns = columns

    @property
    def palette(self) -> Palette:
        return self.display.palette

    @property
    def front(self) -> App:
        """The app the user sees: this one, or the one it launched."""
        return self._guest.front if self._guest else self

    @property
    def screen(self) -> Screen:
        """The screen that has the keyboard."""
        return self._stack[-1][0]

    @property
    def screens(self) -> list[Screen]:
        return [screen for screen, _ in self._stack]

    def open(self, screen: Screen, then: Then | None = None) -> None:
        screen._app = self
        self._stack.append((screen, then))

    def close(self, screen: Screen, result: Any = None) -> None:
        if screen not in self.screens:
            raise RuntimeError("this screen is not open")
        # A background job may finish a screen while help or a question is on top of
        # it. Those go too, without a result.
        while self.screen is not screen:
            above, _ = self._stack.pop()
            above.closed()
        _, then = self._stack.pop()
        screen.closed()
        if not self._stack:
            self.running = False
        if then is not None and result is not None:
            then(result)

    # -- background work ------------------------------------------------

    def _start(
        self,
        screen: Screen,
        number: int,
        job: Callable[[], Any],
        then: Then,
        failed: Callable[[Exception], None] | None,
    ) -> None:
        def finish(act: Callable[[], None]) -> None:
            if screen in self.screens and screen._job == number:
                screen._working = ""
                act()

        def run() -> None:
            try:
                act = partial(then, job())
            except Exception as error:  # noqa: BLE001 - reported on the screen
                show = failed or (lambda e: screen.say(str(e) or type(e).__name__))
                act = partial(show, error)
            self._done.put(partial(finish, act))
            self.wake()

        # A daemon thread cannot keep the program from closing.
        threading.Thread(target=run, daemon=True).start()

    def collect(self) -> None:
        """Hand finished jobs to their screens. The window calls this after wake."""
        self._hand_over(App.collect)
        while True:
            try:
                act = self._done.get_nowait()
            except Empty:
                return
            act()

    # -- the splash screen, and sound -------------------------------------

    def begin(self) -> None:
        """Show the splash screen, if there is a window and the user wants one."""
        if self.live and self.display.splash != "Off":
            self._splash_from = time.monotonic()
            self.play(JINGLE)

    def next_tick(self) -> float | None:
        """When the window should call ``tick``, or None if nothing moves."""
        if self._guest:
            return self._guest.next_tick()
        if not self._splash_from:
            frames = self.screen.frames if self._stack else 0
            return self._ticked + 1 / frames if frames else None
        step = 0.06 if self.display.splash == "Pictures" else SECONDS
        return min(time.monotonic() + step, self._splash_from + SECONDS)

    def tick(self) -> None:
        if self._guest:
            self._hand_over(App.tick)
            return
        now = time.monotonic()
        if self._splash_from:
            if now >= self._splash_from + SECONDS:
                self._splash_from = 0.0
        elif self._stack and (frames := self.screen.frames):
            # After a pause, such as another screen, do not try to catch up.
            passed = min(now - self._ticked, 3 / frames)
            if passed >= 0.9 / frames:
                self._ticked = now
                self.screen.tick(passed)

    def play(self, notes: Sequence[tuple[int, int]]) -> None:
        """Beep: (pitch in hertz, milliseconds) after each other. 0 hertz is silence."""
        if self.display.sound:
            self.player(notes)

    def tone(
        self, voice: int, hertz: float, loudness: float, rough: bool = False
    ) -> None:
        """Hold a tone until told otherwise. ``loudness`` is 0 to 1, and 0 is silence.

        There are four voices, 0 to 3. ``rough`` is noise in place of a clear tone.
        """
        self.toner(voice, hertz, loudness if self.display.sound else 0.0, rough)

    # -- launching other apps --------------------------------------------

    def launch(self, guest: App) -> None:
        """Run another app in this window. When it quits, this one is back."""
        guest.display = self.display
        guest.clipboard = self.clipboard
        guest.wake = lambda: self.wake()
        guest.player = self.player
        guest.toner = self.toner
        guest.held = self.held
        guest.live = self.live
        self._guest = guest
        guest.begin()

    def _hand_over(self, act: Callable[[App], object]) -> None:
        """Let the guest act. If it fails, it goes and this app stays."""
        guest = self._guest
        if guest is None:
            return
        try:
            act(guest)
        except Exception:  # noqa: BLE001 - a broken guest must not take us along
            self._guest = None
            self.message = f"{guest.name} stopped. See crash.txt in {_log_crash()}"
            with contextlib.suppress(Exception):
                guest.idle()  # a last chance to keep a recovery copy
        if not guest.running:
            self._guest = None
        if self._leaving:
            if self._guest is None:
                self.quit()
            elif guest._quitting not in guest.screens:
                self._leaving = False  # the user chose to stay

    def quit(self) -> None:
        """Leave the app, asking first if any screen has unsaved work."""
        if self._guest:
            self._leaving = True
            self._hand_over(App.quit)
            return
        if not any(screen.unsaved() for screen in self.screens):
            self._stop()
        elif self._quitting not in self.screens:
            self._quitting = Confirm("Quit and lose unsaved changes?")
            self.open(self._quitting, lambda _: self._stop())

    def _stop(self) -> None:
        self.running = False
        for screen in reversed(self.screens):
            screen.closed()

    def idle(self) -> None:
        """The user has paused. The window calls this."""
        self._hand_over(App.idle)
        for screen in self.screens:
            screen.idle()

    # -- keys ------------------------------------------------------------

    def press(self, key: Key) -> None:
        if not self.running:
            return
        if self._guest:
            self._hand_over(lambda guest: guest.press(key))
            return
        if self._splash_from:
            self._splash_from = 0.0  # any key will do
            return
        self.message = ""
        screen = self.screen
        if key.name == "f1":
            if not isinstance(screen, (LineScreen, _Help)):
                self.open(_Help(screen))
        elif key.name == "f2":
            from safari_ui.options import OptionsScreen  # it is built on this module

            if not isinstance(screen, (LineScreen, _Help, OptionsScreen)):
                self.open(OptionsScreen(self.display))
        elif key.name == "f9":
            self.columns = 120 - self.columns
        elif key.name == "f10":
            at = (PALETTES.index(self.palette) + 1) % len(PALETTES)
            self.display.colors = PALETTES[at].name
            self.message = f"Colors: {self.palette.name}"
        elif key.name == "f11":
            self.display.fullscreen = not self.display.fullscreen
        elif key.name == "esc":
            self._back(screen)
        else:
            for choice in screen.bindings():
                if key.matches(choice.key):
                    choice.action()
                    return
            screen.on_key(key)

    def _back(self, screen: Screen) -> None:
        if screen.back():
            return
        if len(self._stack) == 1:
            if screen.unsaved() or not screen.ask_to_quit:
                self.quit()
            else:
                screen.confirm(f"Quit {self.name}?", self._stop)
        elif screen.unsaved():
            screen.confirm("Lose unsaved changes?", lambda: self.close(screen))
        else:
            self.close(screen)

    # -- mouse -----------------------------------------------------------

    def point(self, event: Mouse) -> None:
        """Pass a mouse event to whatever was drawn there."""
        if not self.running:
            return
        if self._guest:
            self._hand_over(lambda guest: guest.point(event))
            return
        if event.kind == "press":
            if self._splash_from:
                self._splash_from = 0.0
                return
            self.message = ""
        if event.kind != "drag":
            target = self._grid.handler_at(event.x, event.y)
            self._held = target if event.kind == "press" else self._held
        else:
            target = self._held  # a drag stays with what was pressed
        if target:
            area, handler = target
            if handler(area.localize(event)):
                self.press(Key.named("enter"))

    # -- drawing ---------------------------------------------------------

    def render(self) -> Grid:
        """Draw the current state on a fresh grid."""
        if self._guest:
            drawn: list[Grid] = []
            self._hand_over(lambda guest: drawn.append(guest.render()))
            if drawn:
                return drawn[0]
        grid = self._grid = Grid(self.columns)
        if not self._stack:
            return grid
        if self._splash_from:
            pictures = self.display.splash == "Pictures"
            at = time.monotonic() - self._splash_from
            words = (self.name, self.summary, self.art)
            splash(grid, self.palette, *words, pictures, at)
            return grid
        area = grid.area()
        top = self.screen
        page = next(s for s in reversed(self.screens) if not isinstance(s, LineScreen))

        if page is top and (picture := page.picture()):
            grid.picture = picture
            return grid

        if not page.frame:
            page.draw(area)
            if isinstance(top, LineScreen) or self.message:
                self._draw_line(area, page, top)
            if isinstance(top, LineScreen):
                self._draw_keys(area.sub(0, ROWS - 1, area.width, 1), top)
            return grid

        status = page.status()
        room = area.width - 2 - (len(status) + 1 if status else 0)
        area.text(1, 0, elide(page.title or self.name, room))
        if status:
            area.text(area.width - 1 - len(status), 0, status)
        area.flip(0, 0, area.width)

        page.draw(area.sub(0, 1, area.width, ROWS - 3))
        self._draw_line(area, page, top)
        self._draw_keys(area.sub(0, ROWS - 1, area.width, 1), top)
        return grid

    def _draw_line(self, area: Area, page: Screen, top: Screen) -> None:
        """The message, or the question."""
        line = area.sub(0, ROWS - 2, area.width, 1)
        if not page.frame:
            line.text(0, 0, " " * area.width)
        if isinstance(top, LineScreen):
            self._grid.handlers.clear()  # the page below is only there to be seen
            top.draw(line)
        else:
            working = f"{page._working}..." if page._working else ""
            line.text(0, 0, elide(self.message or working or page.hint(), line.width))

    def _on_key_bar(self, key: Key, event: Mouse) -> bool:
        if event.kind == "press":
            self.press(key)
        return False

    def _draw_keys(self, area: Area, screen: Screen) -> None:
        """Fill the key bar with as many commands as fit; F1 lists the rest."""
        area.text(0, 0, " " * area.width)
        line_screen = isinstance(screen, LineScreen)
        keys = [("esc", "Cancel" if line_screen else "Back")]
        if not line_screen and not isinstance(screen, _Help):
            keys.insert(0, ("f1", "Help"))
        keys += [(choice.key, choice.label) for choice in screen.bindings()]
        if screen is self.screens[0]:
            keys.append(("f11", "Full screen"))
        x = 0
        for key, label in keys:
            cap = f" {key_label(key)} "
            if x + len(cap) + 1 + len(label) > area.width:
                break
            area.text(x, 0, cap, inverse=True)
            area.text(x + len(cap) + 1, 0, label)
            width = len(cap) + 1 + len(label)
            area.sub(x, 0, width, 1).mouse(partial(self._on_key_bar, Key.named(key)))
            x += width + 1


def _log_crash() -> str:
    """Write down what went wrong. Returns the folder, for the message."""
    folder = data_folder("shared")
    with contextlib.suppress(OSError):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "crash.txt").write_text(traceback.format_exc(), encoding="utf-8")
    return str(folder)


class _Help(Reader):
    """F1. Written from the screen's own commands, so it cannot drift."""

    def __init__(self, screen: Screen) -> None:
        own = [(choice.key, choice.label) for choice in screen.bindings()]
        parts = [screen.help_text.strip()] if screen.help_text.strip() else []
        for heading, keys in (("This screen", own), ("Everywhere", EVERYWHERE)):
            if keys:
                rows = [f"  {key_label(key):<10} {label}" for key, label in keys]
                parts.append("\n".join([heading, *rows]))
        super().__init__(f"Help: {screen.title}", "\n\n".join(parts))
