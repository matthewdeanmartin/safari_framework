"""The ready-made screens for files, and looking at everything at once."""

from pathlib import Path

from safari_ui import App, SaveAs, Screen
from safari_ui.cli import main
from safari_ui.testing import Robot


class Desk(Screen):
    title = "Desk"
    help_text = "Under the screen that is tested."
    result = None

    def chosen(self, path):
        self.result = path


def save_as(*args, **more):
    desk = Desk()
    robot = Robot(App("T", desk))
    desk.open(SaveAs(*args, **more), desk.chosen)
    return robot, desk


def test_a_name_gets_a_suffix_and_a_folder(tmp_path):
    robot, desk = save_as(tmp_path / "", ".md")
    robot.type("letter").press("enter")
    assert desk.result == tmp_path / "letter.md"


def test_walking_to_a_folder(tmp_path):
    (tmp_path / "talks").mkdir()
    (tmp_path / "talks" / "old.md").write_text("x")
    (tmp_path / "other.txt").write_text("not shown")
    robot, desk = save_as(tmp_path / "new", ".md")
    assert "other.txt" not in robot.text
    robot.press("down")
    assert robot.lines[4].startswith("talks")
    robot.press("enter")
    assert robot.lines[4] == "old.md"
    robot.press("down", "enter")  # takes the name
    assert robot.lines[1] == "Save as: old.md"
    robot.press("enter")
    assert robot.lines[22] == "Replace old.md?"
    robot.press("n").type("er").press("enter")
    assert robot.lines[22] == ""
    assert desk.result is None or desk.result.name == "old.mder"


def test_letters_go_to_the_name_and_backspace_goes_up(tmp_path):
    (tmp_path / "in").mkdir()
    robot, _ = save_as(tmp_path / "in" / "", ".md")
    robot.press("down", "backspace")
    assert robot.lines[4].startswith("in")
    robot.type("hu")  # which are commands in FilePicker
    assert robot.lines[1] == "Save as: hu"
    robot.app.clipboard.put("ge")
    assert robot.press("ctrl+v").lines[1] == "Save as: huge"
    robot.press("tab", "tab").type("!")
    assert robot.lines[1] == "Save as: huge!"
    robot.press("down", "home", "up").type("?")
    assert robot.lines[1] == "Save as: huge!?"


def test_your_own_file_needs_no_question(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("x")
    robot, desk = save_as(path, ".md", own=path)
    robot.press("enter")
    assert desk.result == path


def test_what_will_not_do(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    robot, desk = save_as("", ".md")
    assert robot.press("enter").lines[22] == "That is not a file name"
    robot.type("nowhere/x").press("enter")
    assert robot.lines[22] == "There is no folder nowhere"
    assert desk.result is None


def test_a_screen_without_a_frame():
    class Bare(Screen):
        title = "Bare"
        help_text = "Everything is mine."
        frame = False

        def draw(self, area):
            for y in range(area.height):
                area.text(0, y, "x" * area.width)

    robot = Robot(App("T", Bare()))
    assert set(robot.lines) == {"x" * 80}
    robot.app.screen.say("Hello")
    assert robot.lines[22] == "Hello"
    assert robot.lines[23] == "x" * 80
    robot.app.screen.ask("Who?", print)
    assert robot.lines[22] == "Who?"
    assert "Accept" in robot.lines[23]
    assert "x" not in robot.lines[23]


def test_looking_at_everything(tmp_path, capsys):
    assert main(["look", "safari_apps.memo", "--all"]) == 0
    shown = capsys.readouterr().out
    assert shown.count("=== 0-") == 4
    assert "Everywhere" in shown
    main(["look", "safari_apps.memo", "--all", "--png", str(tmp_path / "new")])
    names = [path.name for path in Path(tmp_path / "new").iterdir()]
    assert len(names) == len(capsys.readouterr().out.splitlines())
