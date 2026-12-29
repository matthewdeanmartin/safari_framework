"""BASIC forgot programs without asking. Never again."""

import pytest
from test_basic import screen

from safari_apps.basic.app import build
from safari_apps.basic.demos import DEMOS
from safari_ui.testing import Robot

QUESTION = "Lose unsaved changes?"


def ready(*lines):
    robot = Robot(build()).press("s").play(0.1)
    for line in lines:
        robot.type(f"{line}\n").play(0.2)
    return robot


def test_closing_the_window_asks():
    robot = ready("10 PRINT 1")
    robot.app.quit()
    assert robot.app.running
    assert robot.lines[22] == "Quit and lose unsaved changes?"
    robot.press("n")
    assert robot.app.running


def test_closing_the_window_asks_while_editing():
    robot = ready().press("ctrl+e").type("10 PRINT 1")
    robot.app.quit()
    assert robot.app.running


@pytest.mark.parametrize("line", [None, 'SAVE "D:A"', 'LIST "D:A"', "NEW"])
def test_no_question_without_a_reason(line):
    robot = ready("10 PRINT 1", line) if line else ready("? 5")
    robot.press("esc")
    assert "Start at READY" in robot.text


@pytest.mark.parametrize("name", DEMOS)
def test_a_program_that_only_ran_needs_no_question(name):
    robot = Robot(build(DEMOS[name])).play(0.5).press("ctrl+c", "ctrl+e", "esc", "esc")
    assert "Start at READY" in robot.text


def test_part_of_a_listing_is_not_a_save():
    robot = ready("10 PRINT 1", "20 PRINT 2", 'LIST "D:A",10').press("esc")
    assert robot.lines[22] == QUESTION


def test_a_changed_file_asks_and_can_be_saved_from_ready(tmp_path, private_home):
    path = tmp_path / "game.lst"
    path.write_text("10 PRINT 1\n")
    robot = Robot(build(path)).play(0.5).type("20 PRINT 2\n").play(0.1).press("esc")
    assert robot.lines[22] == QUESTION
    robot.app.idle()
    assert list(private_home.rglob("*.json"))
    robot.press("n", "ctrl+s", "enter").play(0.1)
    assert path.read_bytes() == b"10 PRINT 1\x9b20 PRINT 2\x9b"
    assert not list(private_home.rglob("*.json"))
    robot.press("esc")
    assert "Start at READY" in robot.text


def test_saving_in_the_editor_settles_it(tmp_path):
    robot = ready().press("ctrl+e").type("print 7").press("ctrl+s")
    robot.press("end", *["backspace"] * 20).type(str(tmp_path / "new")).press("enter")
    assert robot.lines[22] == "Saved new.lst"
    robot.press("esc", "esc")
    assert "Start at READY" in robot.text


def test_a_program_comes_back_after_a_crash(private_home):
    robot = ready('10 PRINT "KEEP ME"', "RUN")
    robot.app.idle()
    # Nothing was closed: the power went.
    robot = Robot(build()).press("r", "enter")
    assert robot.lines[1] == '10 PRINT "KEEP ME"'
    assert robot.lines[22] == "Recovered. Save it to keep it"
    robot.press("ctrl+enter").play(0.5)
    assert "  KEEP ME" in screen(robot)
    robot.press("esc")
    assert robot.lines[22] == QUESTION
    robot.press("y")
    assert not list(private_home.rglob("*.json"))


def test_what_was_in_the_editor_comes_back_whatever_it_was(private_home):
    text = "OPTION MODERN\n5 X=1\nY=2\n6 Z=3"  # which BASIC cannot even hold
    robot = ready().press("ctrl+e").type(text)
    robot.app.idle()
    robot = Robot(build()).press("r", "enter")
    assert robot.lines[1:5] == text.split("\n")


def test_damaged_and_missing_copies(private_home, monkeypatch):
    folder = private_home / "basic" / "recovery"
    folder.mkdir(parents=True)
    (folder / "a.json").write_text('{"text": 5}')
    robot = Robot(build()).press("r")
    assert robot.lines[22] == "No unsaved work to recover"

    def full(path, data):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("safari_ui.recovery.write_safely", full)
    monkeypatch.setattr("safari_apps.basic.app.write_safely", full)
    robot = ready("10 PRINT 1")
    robot.app.idle()
    robot.press("ctrl+s", "enter").play(0.1).press("esc")
    assert robot.lines[22] == QUESTION  # a failed save has not saved
