from safari_apps.disk.app import build
from safari_ui.testing import Robot


def test_browse_read_and_go_up(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.txt").write_text("hello disk")
    robot = Robot(build(tmp_path)).press("enter", "enter")
    assert robot.lines[1] == "hello disk"
    robot.press("esc", "backspace")
    assert robot.lines[1].startswith("sub")
    assert "<DIR>" in robot.lines[1]


def test_empty_folder(tmp_path):
    robot = Robot(build(tmp_path)).press("enter", "s")
    assert robot.lines[1] == "This folder is empty."
