from safari_apps.fed.app import build as build_fed
from safari_apps.writer.app import build as build_writer
from safari_ui import App, EditorScreen, Picker, Reader
from safari_ui.mouse import Mouse
from safari_ui.testing import Robot


def editor(text, columns=80):
    robot = Robot(App("T", EditorScreen("D", text), columns=columns))
    robot.app.render()
    return robot, robot.app.screen.editor


def test_click_selects_and_double_click_opens():
    robot = Robot(build_fed()).press("d").click("Mentions")
    assert robot.inverse[0].startswith("Mentions")
    robot.click("Mentions", clicks=2)
    assert robot.lines[0].startswith(" Mentions")


def test_click_below_a_list_does_nothing():
    robot = Robot(App("T", Picker("P", ["a", "b"])))
    robot.mouse(Mouse("press", 3, 15), Mouse("press", 3, 15, clicks=2))
    assert robot.inverse == ["a"]


def test_key_bar_is_clickable():
    robot = Robot(build_fed()).press("d").click("Open")
    assert robot.lines[0].startswith(" Home")
    robot.click("Back")
    assert robot.lines[0].startswith(" Safari Fed")


def test_a_question_blocks_the_page_below():
    robot = Robot(build_fed()).press("esc")
    robot.click("Demo", clicks=2)
    assert robot.lines[22] == "Quit Safari Fed?"
    robot.click("No")
    assert robot.app.running
    robot.press("esc").click("Yes")
    assert not robot.app.running


def test_click_and_drag_in_the_editor():
    robot, edit = editor("hello world\nsecond")
    robot.click("world")
    assert edit.cursor == (0, 6)
    robot.mouse(Mouse("drag", 3, 2))
    assert edit.selected() == "world\nsec"
    robot.click("second", clicks=2)
    assert edit.selected() == "second"
    robot.mouse(Mouse("press", 60, 20))
    assert edit.cursor == (1, 6)


def test_dragging_past_the_edge_scrolls():
    robot, edit = editor("\n".join(str(n) for n in range(100)))
    robot.mouse(Mouse("press", 0, 1), *[Mouse("drag", 0, 23)] * 10)
    assert edit.row > 25
    assert edit.anchor == (0, 0)


def test_wheel_looks_around_and_typing_returns():
    robot, edit = editor("\n".join(str(n) for n in range(100)))
    robot.mouse(*[Mouse("wheel", 5, 5, lines=3)] * 5)
    assert robot.lines[1] == "15"
    assert edit.cursor == (0, 0)
    robot.mouse(*[Mouse("wheel", 5, 5, lines=3)] * 100)
    assert robot.lines[21] == "99"
    robot.type("x")
    assert robot.lines[1] == "x0"


def test_wheel_scrolls_readers():
    robot = Robot(App("T", Reader("R", "\n".join(str(n) for n in range(50)))))
    robot.mouse(Mouse("wheel", 5, 5, lines=3))
    assert robot.lines[1] == "3"
    robot.mouse(*[Mouse("wheel", 5, 5, lines=-3)] * 3)
    assert robot.lines[1] == "0"


def test_click_lands_on_the_right_letter_when_marks_are_hidden():
    robot = Robot(build_writer()).press("c", "ctrl+k")
    edit = robot.app.screen.editor
    edit.insert("\na **bold** word and [link](http://x.y) end")
    robot.press("ctrl+home").click("word")
    assert edit.lines[1][edit.col :].startswith("word")
    robot.press("ctrl+home").click("end")
    assert edit.lines[1][edit.col :].startswith("end")
