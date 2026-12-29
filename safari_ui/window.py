"""The only module that imports pygame: pixels out, keys in."""

from __future__ import annotations

import contextlib
import os
import random
import time
from array import array
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from math import ceil
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
# Without this, Windows blurs the picture when display scaling is on.
os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")

import pygame

from safari_ui.app import App, Clipboard
from safari_ui.font import glyph
from safari_ui.grid import Grid, Style
from safari_ui.keys import Key
from safari_ui.mouse import Mouse
from safari_ui.palette import Palette, Rgb, attract
from safari_ui.picture import HEIGHT as picture_height
from safari_ui.picture import WIDTH as picture_width
from safari_ui.picture import Canvas, Picture
from safari_ui.settings import Settings

__all__ = ["fit", "paint", "run", "save_png"]

CELL_WIDTH = 8
STRETCH = 1.18
PAUSE = 2.0  # seconds without a key before the app is told of a pause
DOUBLE_CLICK = 400  # milliseconds
WHEEL_LINES = 3
CLICK = ((1800, 4),)
_WAKE = pygame.event.custom_type()
ATTRACT_AFTER = 8 * 60.0  # seconds, close to what the Atari took
ATTRACT_STEP = 8.0  # seconds between color changes
LONGEST = 30.0  # tell it anyway after this long, for people who never pause

_NAMES = {
    pygame.K_RETURN: "enter",
    pygame.K_KP_ENTER: "enter",
    pygame.K_ESCAPE: "esc",
    pygame.K_BACKSPACE: "backspace",
    pygame.K_DELETE: "delete",
    pygame.K_TAB: "tab",
    pygame.K_UP: "up",
    pygame.K_DOWN: "down",
    pygame.K_LEFT: "left",
    pygame.K_RIGHT: "right",
    pygame.K_HOME: "home",
    pygame.K_END: "end",
    pygame.K_PAGEUP: "pageup",
    pygame.K_PAGEDOWN: "pagedown",
    pygame.K_PAUSE: "pause",  # the PC's Break key
    **{getattr(pygame, f"K_F{n}"): f"f{n}" for n in range(1, 13)},
}
_HELD = _NAMES | {
    pygame.K_SPACE: "space",
    pygame.K_LCTRL: "ctrl",
    pygame.K_RCTRL: "ctrl",
    pygame.K_LSHIFT: "shift",
    pygame.K_RSHIFT: "shift",
}
_TAKES_SHIFT = {
    "tab",
    "up",
    "down",
    "left",
    "right",
    "home",
    "end",
    "pageup",
    "pagedown",
}


@lru_cache(maxsize=2048)
def _cell(char: str, height: int, style: Style, ink: Rgb, paper: Rgb) -> pygame.Surface:
    """One drawn character. Cached, because drawing pixels in Python is slow."""
    cell = pygame.Surface((CELL_WIDTH, height), depth=32)
    cell.fill(paper)
    for y, bits in enumerate(glyph(char, height)):
        if style == "bold":
            bits |= bits >> 1  # struck twice, one dot apart, like a printer
        elif style == "underline" and y == height - 1:
            bits = 0xFF
        for x in range(CELL_WIDTH):
            if bits & (0x80 >> x):
                cell.set_at((x, y), ink)
    return cell


def _paint_canvas(canvas: Canvas) -> pygame.Surface:
    size = (canvas.width, canvas.height)
    surface = pygame.image.frombuffer(canvas.dots, size, "P")
    surface.set_palette(list(canvas.colors))
    return surface.convert(32)


def _paint_picture(picture: Picture) -> pygame.Surface:
    surface = pygame.Surface((picture_width, picture_height), depth=32)
    with pygame.PixelArray(surface) as pixels:
        for y, row in enumerate(picture.pixels):
            inks = [surface.map_rgb(picture.color(pen, y)) for pen in range(4)]
            for x, pen in enumerate(row):
                pixels[x, y] = inks[pen]
    return surface


def paint(grid: Grid, palette: Palette, height: int = 0) -> pygame.Surface:
    """The grid at its natural size: 320x192 or 640x384 pixels.

    A height of 15 gives 640x360, which fills a 16:9 screen exactly.
    """
    if isinstance(grid.picture, Canvas):
        return _paint_canvas(grid.picture)
    if grid.picture:
        return _paint_picture(grid.picture)
    height = height or (8 if grid.columns == 40 else 16)
    size = (grid.columns * CELL_WIDTH, grid.rows * height)
    surface = pygame.Surface(size, depth=32)
    ink, paper = palette.ink, palette.paper
    for y, chars in enumerate(grid.chars):
        for x, char in enumerate(chars):
            inverse, style = grid.inverse[y][x], grid.styles[y][x]
            colors = (paper, ink) if inverse else (ink, paper)
            cell = _cell(char, height, style, *colors)
            surface.blit(cell, (x * CELL_WIDTH, y * height))
    return surface


@dataclass
class _View:
    """Where the picture is in the window, to turn pixels into characters."""

    place: pygame.Rect
    columns: int

    def character(self, at: tuple[int, int]) -> tuple[int, int]:
        x, y = at[0] - self.place.x, at[1] - self.place.y
        return x * self.columns // self.place.width, y * 24 // self.place.height


def fit(columns: int, width: int, height: int) -> tuple[int, tuple[int, int]]:
    """The best letter height, and the size to draw the picture at.

    The picture fills the window, as it filled a television. Its shape may bend by up
    to STRETCH to do so; past that there is a border.
    """
    width, height = max(width, 1), max(height, 1)
    across = columns * CELL_WIDTH
    wanted = width / height
    heights = (8,) if columns == 40 else (16, 15)
    letters = min(heights, key=lambda h: abs(across / (24 * h) - wanted))
    shape = across / (24 * letters)
    shape = max(shape / STRETCH, min(wanted, shape * STRETCH))
    if wanted > shape:
        return letters, (max(round(height * shape), 1), height)
    return letters, (width, max(round(width / shape), 1))


def _enlarge(picture: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """Whole-number scales stay perfectly sharp. Others are softened at the edges only."""
    across, down = size[0] / picture.width, size[1] / picture.height
    whole = (picture.width * ceil(across), picture.height * ceil(down))
    big = pygame.transform.scale(picture, whole)
    return big if whole == size else pygame.transform.smoothscale(big, size)


def _present(window: pygame.Surface, app: App, palette: Palette | None = None) -> _View:
    palette = palette or app.palette
    letters, size = fit(app.columns, window.width, window.height)
    picture = _enlarge(paint(app.render(), palette, letters), size)
    place = pygame.Rect((0, 0), size)
    place.center = window.get_rect().center
    window.fill(palette.border)
    window.blit(picture, place)
    pygame.display.flip()
    return _View(place, app.columns)


def save_png(app: App, path: Path, scale: int = 2) -> None:
    """Save the current screen as an image, without opening a window."""
    picture = paint(app.render(), app.palette)
    size = (640 * scale, 384 * scale)
    pygame.image.save(pygame.transform.scale(picture, size), path)


def _to_key(event: pygame.Event) -> Key | None:
    if event.type == pygame.TEXTINPUT:
        return Key.named(event.text) if len(event.text) == 1 else Key("", event.text)
    if event.type != pygame.KEYDOWN:
        return None
    ctrl = bool(event.mod & pygame.KMOD_CTRL)
    alt = bool(event.mod & pygame.KMOD_ALT)
    prefix = ("ctrl+" if ctrl else "") + ("alt+" if alt else "")
    name = _NAMES.get(event.key)
    if name:
        if event.mod & pygame.KMOD_SHIFT and name in _TAKES_SHIFT:
            prefix += "shift+"
        return Key(prefix + name)
    # Ctrl and Alt together is AltGr, which arrives as TEXTINPUT instead.
    letter = pygame.key.name(event.key)
    if ctrl != alt and len(letter) == 1:
        return Key(prefix + letter)
    return None


class _Beeper:
    """Square waves, which is what the Atari's sound chip made.

    Silent if there is no sound device.
    """

    RATE = 22050
    LOUDNESS = 2600  # of 32767

    def __init__(self) -> None:
        self._ready = False
        self._made: dict[tuple[tuple[int, int], ...], pygame.mixer.Sound] = {}

    def __call__(self, notes: Sequence[tuple[int, int]]) -> None:
        with contextlib.suppress(pygame.error):
            self.wake()
            wanted = tuple(notes)
            if wanted not in self._made:
                self._made[wanted] = pygame.mixer.Sound(buffer=self._wave(wanted))
            self._made[wanted].play()

    def wake(self) -> None:
        if not self._ready:
            pygame.mixer.init(self.RATE, -16, 1, 512)
            pygame.mixer.set_reserved(4)  # for tones that are held
            self._ready = True

    def _wave(self, notes: Sequence[tuple[int, int]]) -> bytes:
        wave = array("h")
        for pitch, milliseconds in notes:
            count = self.RATE * milliseconds // 1000
            for n in range(count):
                level = self.LOUDNESS * (count - n) // count  # fade out
                high = int(2 * pitch * n / self.RATE) % 2 == 0
                wave.append((level if high else -level) if pitch else 0)
        return wave.tobytes()


class _Tones:
    """Four voices that hold a tone each. A tone is a short wave, played round and round."""

    def __init__(self, beeper: _Beeper) -> None:
        self._beeper = beeper
        self._now: dict[int, tuple[float, float, bool]] = {}
        self._waves: dict[tuple[int, bool], pygame.mixer.Sound] = {}

    def __call__(self, voice: int, hertz: float, loudness: float, rough: bool) -> None:
        wanted = (
            (hertz, loudness, rough)
            if loudness > 0 and hertz > 0
            else (0.0, 0.0, False)
        )
        if self._now.get(voice, (0.0, 0.0, False)) == wanted:
            return
        self._now[voice] = wanted
        with contextlib.suppress(pygame.error):
            self._beeper.wake()
            channel = pygame.mixer.Channel(voice)
            if not wanted[1]:
                channel.stop()
                return
            channel.play(self._wave(round(hertz), rough), loops=-1)
            channel.set_volume(min(loudness, 1.0))

    def _wave(self, hertz: int, rough: bool) -> pygame.mixer.Sound:
        if (hertz, rough) not in self._waves:
            rate, loud = _Beeper.RATE, _Beeper.LOUDNESS
            # A whole number of waves, so that the end meets the beginning.
            count = max(1, hertz // 10)
            length = max(round(count * rate / max(hertz, 1)), 2)
            level = [random.choice((-loud, loud)) for _ in range(2 * count + 2)]
            wave = array("h")
            for n in range(length):
                half = 2 * count * n // length
                wave.append(level[half] if rough else loud if half % 2 else -loud)
            if len(self._waves) > 400:
                self._waves.clear()
            self._waves[hertz, rough] = pygame.mixer.Sound(buffer=wave.tobytes())
        return self._waves[hertz, rough]


class _SystemClipboard(Clipboard):
    def get(self) -> str:
        return pygame.scrap.get_text()

    def put(self, text: str) -> None:
        pygame.scrap.put_text(text)


class _Pointer:
    """Turns pygame's mouse events into ours. Counts double clicks."""

    def __init__(self) -> None:
        self._last: tuple[int, tuple[int, int], int] = (0, (-1, -1), 0)

    def read(self, event: pygame.Event, view: _View) -> Mouse | None:
        if event.type == pygame.MOUSEWHEEL:
            x, y = view.character(pygame.mouse.get_pos())
            return Mouse("wheel", x, y, lines=-event.y * WHEEL_LINES)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            at = view.character(event.pos)
            now = pygame.time.get_ticks()
            then, where, count = self._last
            again = at == where and now - then < DOUBLE_CLICK and count == 1
            self._last = (now, at, 2 if again else 1)
            return Mouse("press", *at, clicks=self._last[2])
        if event.type == pygame.MOUSEMOTION and event.buttons[0]:
            return Mouse("drag", *view.character(event.pos))
        return None


def _wake() -> None:
    """Called from other threads, so that the loop looks for finished work."""
    with contextlib.suppress(pygame.error):  # the window may be gone already
        pygame.event.post(pygame.Event(_WAKE))


def _open_window(size: tuple[int, int] | None) -> pygame.Surface:
    if size is None:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    return pygame.display.set_mode(size, pygame.RESIZABLE)


def _first_size() -> tuple[int, int]:
    """Most of the desktop, in the shape of the screen."""
    width, height = pygame.display.get_desktop_sizes()[0]
    tall = min(int(height * 0.85), int(width * 0.95 * 9 / 16))
    return tall * 16 // 9, tall


class _Session:
    """One run of an app in a window."""

    def __init__(self, app: App) -> None:
        self.app = app
        self.size = _first_size()
        if saved := Settings.load():
            app.display = saved
        app.live = True
        beeper = _Beeper()
        app.player = beeper
        app.toner = _Tones(beeper)
        app.begin()
        self.fullscreen = app.display.fullscreen
        self.window = _open_window(None if self.fullscreen else self.size)
        self.kept = replace(app.display)
        self.caption = ""
        self.view = _present(self.window, app)
        self.pointer = _Pointer()
        self.touched = time.monotonic()  # when someone last did something
        self.attracting = 0  # how many color changes since attract mode began
        self.first = self.last = 0.0  # when typing started, and the latest key

    def _follow(self) -> None:
        """Bring the window and the saved settings in line with the app."""
        display = self.app.display
        if display.fullscreen != self.fullscreen:
            self.fullscreen = display.fullscreen
            self.window = _open_window(None if self.fullscreen else self.size)
        if display != self.kept:
            self.kept = replace(display)
            try:
                display.save()
            except OSError as error:
                self.app.message = f"Settings not saved: {error.strerror}"
        if self.caption != self.app.front.name:
            self.caption = self.app.front.name
            pygame.display.set_caption(self.caption)

    def step(self) -> None:
        """Sleep until something happens, so an idle app uses no CPU."""
        now = time.monotonic()
        pause = min(self.last + PAUSE, self.first + LONGEST) if self.first else None
        shift = None
        if self.app.display.attract:
            shift = self.touched + ATTRACT_AFTER + self.attracting * ATTRACT_STEP
        tick = self.app.next_tick()
        due = [moment for moment in (pause, shift, tick) if moment is not None]
        if pause is not None and pause <= now:
            self.first = 0.0
            self.app.idle()
        elif shift is not None and shift <= now:
            self.attracting += 1
        else:
            wait = int((min(due) - now) * 1000) + 1 if due else 0
            waited = pygame.event.wait(max(wait, 1) if due else 0)
            handled = [self._handle(e) for e in [waited, *pygame.event.get()]]
            if tick is not None:
                self._look_at_keys()
                self.app.tick()
            elif not any(handled):
                return
        self._follow()
        dim = attract(self.app.palette, self.attracting) if self.attracting else None
        self.view = _present(self.window, self.app, dim)

    def _look_at_keys(self) -> None:
        """Which keys are down, for screens that move."""
        down = pygame.key.get_pressed()
        held = self.app.front.held
        held.clear()
        if pygame.key.get_focused():
            held.update(name for code, name in _HELD.items() if down[code])
        if held:
            self._awake()

    def _awake(self) -> bool:
        """Someone is here. Returns whether that changes the screen."""
        self.touched = time.monotonic()
        was, self.attracting = self.attracting, 0
        return bool(was)

    def _handle(self, event: pygame.Event) -> bool:
        """Returns whether the screen may have changed."""
        if event.type == pygame.QUIT:
            self.app.quit()
        elif event.type == _WAKE:
            self.app.collect()
        elif event.type in (pygame.VIDEORESIZE, pygame.VIDEOEXPOSE):
            if event.type == pygame.VIDEORESIZE and not self.fullscreen:
                self.size = event.size
            self.window = pygame.display.get_surface() or self.window
        elif key := _to_key(event):
            pygame.mouse.set_visible(False)  # out of the way while typing
            if self.app.display.click:
                self.app.play(CLICK)
            self.app.press(key)
            self._acted()
        elif mouse := self.pointer.read(event, self.view):
            self.app.point(mouse)
            self._acted()
        else:
            if event.type == pygame.MOUSEMOTION:
                pygame.mouse.set_visible(True)
                return self._awake()
            return False
        return True

    def _acted(self) -> None:
        self._awake()
        self.last = time.monotonic()
        self.first = self.first or self.last


def run(app: App) -> None:
    """Open a window and run the app until it quits."""
    pygame.display.init()
    try:
        pygame.display.set_caption(app.name)
        session = _Session(app)
        app.clipboard = _SystemClipboard()
        app.wake = _wake
        app.collect()
        pygame.key.set_repeat(400, 35)
        pygame.key.start_text_input()
        while app.running:
            session.step()
    except Exception:
        with contextlib.suppress(Exception):
            app.idle()  # a last chance to keep a recovery copy
        raise
    finally:
        pygame.display.quit()
