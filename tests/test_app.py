import pytest

from safari_ui import App, Choice, EditorScreen, Menu, Reader, Screen, command
from safari_ui.testing import Robot


def editor(text=""):
    app = App("Test", EditorScreen("Doc", text))
    robot = Robot(app)
    app.render()
    return robot, app.screen.editor


def test_frame_rows():
    robot, _ = editor("hello")
    assert robot.lines[0].startswith(" Doc")
    assert robot.lines[1] == "hello"
    assert robot.lines[23].startswith(" F1  Help")


def test_menu_by_letter_and_by_arrow():
    picked = []
    menu = Menu(
        "M",
        [
            Choice("A", "One", lambda: picked.append(1)),
            Choice("B", "Two", lambda: picked.append(2)),
        ],
    )
    Robot(App("T", menu)).press("b", "up", "enter")
    assert picked == [2, 1]


def test_menu_rejects_duplicate_keys():
    with pytest.raises(ValueError, match="share a key"):
        Menu("M", [Choice("a", "1", print), Choice("A", "2", print)])


def test_prompt_returns_text_and_esc_cancels():
    got = []

    class Asker(Screen):
        @command("a", "Ask")
        def go(self):
            self.ask("Name?", got.append, "x")

    robot = Robot(App("T", Asker())).press("a").type("yz")
    assert robot.lines[22] == "Name? xyz"
    robot.press("enter").press("a", "esc")
    assert got == ["xyz"]


def test_framework_keys_cannot_be_taken():
    with pytest.raises(ValueError, match="belongs to the framework"):
        command("esc", "Mine")


def test_subclass_can_replace_a_command():
    class Mine(EditorScreen):
        @command("ctrl+f", "Mine")
        def mine(self):
            self.say("mine")

    robot = Robot(App("T", Mine("D"))).press("ctrl+f")
    assert robot.lines[22] == "mine"
    assert "_commands" in vars(Mine)
    assert EditorScreen._commands["ctrl+f"][0] == "Find"


def test_help_lists_commands_and_closes():
    robot, _ = editor()
    robot.press("f1")
    assert "^F         Find" in robot.text
    robot.press("esc")
    assert robot.lines[0].startswith(" Doc")


def test_f9_changes_width():
    robot, _ = editor()
    robot.press("f9")
    assert robot.app.render().columns == 40
    robot.press("f9")
    assert robot.app.render().columns == 80


def test_esc_at_the_root_asks_first():
    robot = Robot(App("T", Reader("R", "text"))).press("esc")
    assert robot.lines[22] == "Quit T?"
    assert robot.app.running
    robot.press("n")
    assert robot.app.running
    robot.press("esc", "y")
    assert not robot.app.running


def test_unsaved_work_is_protected():
    robot, _ = editor()
    robot.type("a").press("esc")
    assert "lose unsaved" in robot.lines[22]
    robot.app.quit()  # closing the window as well must not ask twice
    assert len(robot.app.screens) == 2
    robot.press("esc")
    assert robot.app.running
    assert robot.lines[1] == "a"


def test_control_characters_take_one_cell():
    robot, _ = editor("a\tb\x07")
    assert robot.lines[1] == "a→b�"


def test_own_commands_lead_the_key_bar():
    class Mine(EditorScreen):
        @command("ctrl+s", "Save")
        def save(self):
            pass

    robot = Robot(App("T", Mine("D"), columns=40))
    assert "Save" in robot.lines[23]
