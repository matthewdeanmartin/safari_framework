"""Pixels and key translation. Needs no display."""

import itertools

import pygame
import pytest

from safari_ui import App, Canvas, EditorScreen, Reader, Screen, window
from safari_ui.font import glyph, has_glyph
from safari_ui.grid import Grid
from safari_ui.palette import PALETTES, attract
from safari_ui.settings import Settings
from safari_ui.window import _to_key, paint, save_png


@pytest.fixture(autouse=True)
def no_splash(monkeypatch):
    """It would swallow the first key of the loop tests."""
    monkeypatch.setattr(App, "begin", lambda self: None)


def test_every_everyday_character_has_a_glyph():
    wanted = [chr(c) for c in (*range(32, 127), *range(0xA1, 0x180))]
    wanted += "“”‘’–—…•€←↑→↓≠█▀▄◢◣◤◥♠♥♦♣🬀"
    assert [c for c in wanted if not has_glyph(c)] == []


def test_missing_glyph_is_a_box():
    assert glyph("漢", 8) == glyph("字", 8) != glyph(" ", 8)


@pytest.mark.parametrize(("columns", "size"), [(40, (320, 192)), (80, (640, 384))])
def test_paint(columns, size):
    app = App("T", Reader("T", "█"), columns=columns)
    surface = paint(app.render(), app.palette)
    assert surface.get_size() == size
    height = size[1] // 24
    assert surface.get_at((0, height))[:3] == app.palette.ink
    assert surface.get_at((8, height))[:3] == app.palette.paper


def test_window_loop_runs_and_quits(monkeypatch):
    """The real loop, on SDL's dummy display."""
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.quit()
    app = App("T", EditorScreen("T"))
    opened = window._open_window

    def open_then_type(size):
        surface = opened(size)
        for event in (
            pygame.Event(pygame.TEXTINPUT, text="hi"),
            pygame.Event(pygame.KEYDOWN, key=pygame.K_F9, mod=0),
            pygame.Event(pygame.QUIT),
            pygame.Event(pygame.TEXTINPUT, text="y"),
            pygame.Event(pygame.TEXTINPUT, text="z"),  # after the end: ignored
        ):
            pygame.event.post(event)
        return surface

    monkeypatch.setattr(window, "_open_window", open_then_type)
    window.run(app)
    assert app.screens[0].editor.text == "hi"
    assert app.columns == 40
    assert not app.running


def test_save_png(tmp_path):
    save_png(App("T", Reader("T", "x")), tmp_path / "x.png")
    assert (tmp_path / "x.png").stat().st_size > 100


def key(code, mod=0):
    return _to_key(pygame.Event(pygame.KEYDOWN, key=code, mod=mod))


def test_key_translation():
    assert key(pygame.K_s, pygame.KMOD_LCTRL).name == "ctrl+s"
    assert key(pygame.K_h, pygame.KMOD_LCTRL).name == "ctrl+h"  # not backspace
    assert key(pygame.K_LEFT, pygame.KMOD_LSHIFT).name == "shift+left"
    assert key(pygame.K_BACKSPACE, pygame.KMOD_LSHIFT).name == "backspace"
    assert key(pygame.K_a) is None  # arrives as text instead
    assert key(pygame.K_q, pygame.KMOD_LCTRL | pygame.KMOD_RALT) is None  # AltGr
    typed = _to_key(pygame.Event(pygame.TEXTINPUT, text="é"))
    assert (typed.name, typed.text) == ("é", "é")


def luminance(rgb):
    parts = [c / 255 for c in rgb]
    r, g, b = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts
    ]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@pytest.mark.parametrize("palette", PALETTES, ids=lambda p: p.name)
def test_palettes_are_readable(palette):
    dark, light = sorted([luminance(palette.paper), luminance(palette.ink)])
    assert (light + 0.05) / (dark + 0.05) >= 4.5


def test_a_pause_is_reported_once(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.quit()
    pauses = []

    class Watcher(EditorScreen):
        def idle(self):
            pauses.append(self.editor.text)
            pygame.event.post(pygame.Event(pygame.QUIT))

        def unsaved(self):
            return False

    monkeypatch.setattr(window, "PAUSE", 0.05)
    opened = window._open_window

    def open_then_type(size):
        surface = opened(size)
        pygame.event.post(pygame.Event(pygame.TEXTINPUT, text="hi"))
        return surface

    monkeypatch.setattr(window, "_open_window", open_then_type)
    window.run(App("T", Watcher("T")))
    assert pauses == ["hi"]


def test_bold_adds_ink_and_underline_fills_the_last_row():
    app = App("T", Reader("T", "l"))
    grid = app.render()

    def ink():
        surface = paint(grid, app.palette)
        cells = [(x, y) for x in range(8) for y in range(16, 32)]
        return sum(surface.get_at(at)[:3] == app.palette.ink for at in cells)

    plain = ink()
    grid.styles[1][0] = "bold"
    assert ink() > plain
    grid.styles[1][0] = "underline"
    assert ink() == plain + 8


@pytest.mark.parametrize("size", [(1920, 1080), (2560, 1440), (3840, 2160)])
def test_wide_screens_are_filled_exactly(size):
    letters, drawn = window.fit(80, *size)
    assert (letters, drawn) == (15, size)
    assert size[0] % 640 == size[1] % 360 == 0  # whole-number scale: sharp


@pytest.mark.parametrize("columns", [40, 80])
@pytest.mark.parametrize("size", [(1920, 991), (1920, 1080), (1920, 1200), (1366, 768)])
def test_common_windows_have_no_border(columns, size):
    assert window.fit(columns, *size)[1] == size


@pytest.mark.parametrize("size", [(3440, 1440), (800, 1200), (300, 200), (1, 1)])
def test_odd_windows_keep_the_picture_in_shape(size):
    letters, (width, height) = window.fit(80, *size)
    assert 1 <= width <= size[0]
    assert 1 <= height <= size[1]
    assert width == size[0] or height == size[1]
    if min(size) > 100:
        natural = 640 / (24 * letters)
        assert natural / 1.2 < width / height < natural * 1.2


def test_shorter_letters_keep_the_baseline_and_lose_no_marks():
    for char in map(chr, (*range(33, 127), *range(0xC0, 0x180))):
        tall, short = glyph(char, 16), glyph(char, 15)
        assert len(short) == 15
        assert tall[13:] == short[12:], char  # below the baseline nothing moves
        assert bool(tall[0]) <= any(short[:2]), char


def test_blocks_still_meet_when_shorter():
    upper, lower = glyph("▀", 15), glyph("▄", 15)
    assert [a ^ b for a, b in zip(upper, lower, strict=True)] == [0xFF] * 15


def test_settings_are_remembered(monkeypatch, private_home):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.quit()
    opened = window._open_window

    def open_then_press(size):
        surface = opened(size)
        for code in (pygame.K_F9, pygame.K_F10):
            pygame.event.post(pygame.Event(pygame.KEYDOWN, key=code, mod=0))
        pygame.event.post(pygame.Event(pygame.QUIT))
        return surface

    monkeypatch.setattr(window, "_open_window", open_then_press)
    window.run(App("One", Reader("T", "")))
    saved = Settings.load()
    assert (saved.columns, saved.colors) == (40, PALETTES[1].name)

    monkeypatch.setattr(window, "_open_window", opened)
    pygame.display.init()
    other = App("Two", Reader("T", ""))
    window._Session(other)
    assert (other.columns, other.palette) == (40, PALETTES[1])


@pytest.mark.parametrize("text", ["", "[]", '{"columns": 50}', '{"odd": 1}'])
def test_damaged_settings_are_ignored(private_home, text):
    (private_home / "shared").mkdir()
    (private_home / "shared" / "settings.json").write_text(text)
    assert Settings.load() is None


def test_pixels_become_characters_and_double_clicks_are_counted(monkeypatch):
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 1000)
    view = window._View(pygame.Rect(32, 32, 1280, 768), 80)
    pointer = window._Pointer()
    press = pygame.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(32 + 16 * 5, 32 + 40))
    first, second, third = [pointer.read(press, view) for _ in range(3)]
    assert (first.x, first.y) == (5, 1)
    assert [first.clicks, second.clicks, third.clicks] == [1, 2, 1]


def test_attract_mode_comes_and_goes(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.quit()
    pygame.display.init()
    monkeypatch.setattr(window, "ATTRACT_AFTER", 0.05)
    monkeypatch.setattr(window, "ATTRACT_STEP", 0.02)
    session = window._Session(App("T", Reader("T", "x")))
    pygame.event.clear()

    def paper():
        return session.window.get_at((5, session.window.height // 2))[:3]

    usual = paper()
    while session.attracting < 2:
        session.step()
    dimmed = paper()
    assert dimmed != usual
    assert max(dimmed) <= 128
    # From here on only the key may change the colors, however slow this computer is.
    monkeypatch.setattr(window, "ATTRACT_AFTER", 1000)
    pygame.event.post(pygame.Event(pygame.KEYDOWN, key=pygame.K_LEFT, mod=0))
    session.step()
    assert paper() == usual


def test_attract_colors_are_never_bright():
    for palette in PALETTES:
        for step in range(1, 40):
            colors = attract(palette, step)
            assert max(*colors.paper, *colors.ink) <= 128


@pytest.fixture
def pretend_speaker(monkeypatch):
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.mixer.quit()
    yield
    pygame.mixer.quit()


def test_beeps_and_held_tones(pretend_speaker):
    beeper = window._Beeper()
    beeper([(440, 20), (0, 10), (880, 20)])
    assert len(beeper._wave([(440, 100)])) == 2 * 2205
    tones = window._Tones(beeper)
    tones(1, 440.0, 0.5, False)
    channel = pygame.mixer.Channel(1)
    assert channel.get_busy()
    playing = channel.get_sound()
    tones(1, 440.0, 0.5, False)  # the same again changes nothing
    assert channel.get_sound() is playing
    tones(1, 440.0, 0.5, True)
    assert channel.get_sound() is not playing
    tones(1, 0.0, 0.0, False)
    assert not channel.get_busy()


def test_a_tone_ends_where_it_begins(pretend_speaker):
    beeper = window._Beeper()
    beeper.wake()
    raw = window._Tones(beeper)._wave(440, False).get_raw()
    samples = [
        int.from_bytes(raw[n : n + 2], "little", signed=True)
        for n in range(0, len(raw), 2)
    ]
    assert samples[0] == -samples[-1]  # so there is no click when it goes round
    ups = sum(a < b for a, b in itertools.pairwise(samples))
    assert abs(ups / (len(samples) / 22050) - 440) < 25


def test_a_canvas_is_painted_dot_for_dot():
    canvas = Canvas(
        3, 2, bytes([0, 1, 2, 2, 1, 0]), [(1, 2, 3), (40, 50, 60), (7, 8, 9)]
    )
    grid = Grid(80)
    grid.picture = canvas
    surface = paint(grid, PALETTES[0])
    assert surface.get_size() == (3, 2)
    assert surface.get_at((1, 0))[:3] == (40, 50, 60)
    assert surface.get_at((0, 1))[:3] == (7, 8, 9)


def test_a_moving_screen_moves_and_sees_held_keys(monkeypatch, pretend_speaker):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.quit()
    moved = []

    class Moving(Screen):
        title = "M"
        frames = 60

        def tick(self, seconds):
            moved.append((round(seconds, 3), set(self.app.held)))
            self.app.play([(440, 1)])
            if len(moved) == 5:
                self.app.quit()

    app = App("M", Moving())
    app.display.sound = True
    monkeypatch.setattr(pygame.key, "get_focused", lambda: True)
    monkeypatch.setattr(
        pygame.key,
        "get_pressed",
        lambda: {code: code == pygame.K_LEFT for code in window._HELD},
    )
    window.run(app)
    assert len(moved) == 5
    assert all(held == {"left"} for _, held in moved)
    assert all(0 < seconds <= 0.051 for seconds, _ in moved)


def test_the_window_follows_the_app(monkeypatch, private_home):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.quit()
    pygame.display.init()
    app = App("Host", EditorScreen("T"))
    session = window._Session(app)
    pygame.event.clear()

    def give(*events):
        for event in events:
            pygame.event.post(event)
        session.step()

    give(pygame.Event(pygame.KEYDOWN, key=pygame.K_F11, mod=0))
    assert session.fullscreen
    assert Settings.load().fullscreen
    give(pygame.Event(pygame.KEYDOWN, key=pygame.K_F11, mod=0))
    assert not session.fullscreen
    app.launch(App("Guest", Reader("G", "")))
    give(pygame.Event(pygame.MOUSEMOTION, pos=(5, 5), rel=(1, 1), buttons=(1, 0, 0)))
    assert pygame.display.get_caption()[0] == "Guest"
    session.first, session.last = 1.0, 1.0  # typed long ago
    session.step()
    assert session.first == 0.0


def test_a_crash_still_gives_a_chance_to_keep_work(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    kept = []

    class Bad(EditorScreen):
        frames = 30

        def tick(self, seconds):
            raise RuntimeError("guru meditation")

        def idle(self):
            kept.append(True)

    with pytest.raises(RuntimeError, match="guru"):
        window.run(App("T", Bad("T")))
    assert kept
