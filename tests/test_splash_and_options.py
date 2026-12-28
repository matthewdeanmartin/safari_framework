import pytest

from safari_ui import App, Picture, Reader
from safari_ui import app as app_module
from safari_ui.testing import Robot
from safari_ui.window import paint


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(app_module.time, "monotonic", lambda: now[0])
    return now


def started(kind):
    app = App("Star Raiders", Reader("Home", "home text"))
    app.summary, app.art = "Defend the galaxy", "1.2\n3.1"
    app.live, app.display.splash = True, kind
    app.begin()
    return app


def test_picture_splash_moves_and_ends_by_itself(clock):
    app = started("Pictures")
    first = app.render().picture
    clock[0] += 0.5
    assert app.render().picture.color(2, 10) != first.color(2, 10)
    assert app.next_tick() is not None
    clock[0] += 2
    app.tick()
    assert app.next_tick() is None
    assert app.render().picture is None


def test_any_key_skips_the_splash_and_does_nothing_else(clock):
    robot = Robot(started("Text"))
    assert "S T A R   R A I D E R S" in robot.text
    assert "Defend the galaxy" in robot.text
    robot.press("esc")
    assert "home text" in robot.text
    assert robot.lines[22] == ""


def test_no_splash_when_off_or_without_a_window(clock):
    assert "home text" in Robot(started("Off")).text
    app = App("T", Reader("Home", "home text"))
    app.begin()
    assert "home text" in Robot(app).text


@pytest.mark.parametrize("name", ["A", "Safari Writer", "Extraordinarily long name"])
def test_splash_fits_any_name(clock, name):
    app = started("Pictures")
    app.name, app.summary = name, "Some twenty-eight letters yes"
    assert paint(app.render(), app.palette).get_size() == (160, 96)


def test_a_picture_has_four_colors_but_a_rainbow_has_more():
    with pytest.raises(ValueError, match="four"):
        Picture([(0, 0, 0)])
    picture = Picture([(0, 0, 0)] * 4)
    picture.box(0, 0, 160, 96, 2)
    picture.rainbow(2)
    surface = paint_picture(picture)
    assert len({tuple(surface.get_at((0, y))) for y in range(96)}) > 50


def paint_picture(picture):
    app = App("T", Reader("T", ""))
    grid = app.render()
    grid.picture = picture
    return paint(grid, app.palette)


def test_options_change_at_once_and_work_in_any_app():
    robot = Robot(App("T", Reader("Home", ""))).press("f2")
    assert robot.lines[0].startswith(" Options")
    display = robot.app.display
    robot.press("a", "b", "e", "e")
    assert (display.colors, display.columns, display.splash) == ("Green", 40, "Off")
    robot.press("f9")
    assert "80" in next(line for line in robot.lines if "Columns" in line)
    robot.press("f2", "esc")
    assert robot.lines[0].startswith(" Home")


def test_sound_plays_only_when_wanted():
    app = App("T", Reader("Home", ""))
    heard = []
    app.player = heard.append
    app.play([(440, 10)])
    assert heard == []
    Robot(app).press("f2", "f")
    assert app.display.sound
    assert len(heard) == 1
