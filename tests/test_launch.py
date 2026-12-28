"""One app running inside another."""

from safari_ui import App, EditorScreen, Key, Reader, Screen
from safari_ui.testing import Robot


def pair(guest_screen):
    host = App("Host", Reader("Host", "host text"))
    guest = App("Guest", guest_screen)
    host.launch(guest)
    return Robot(host), guest


def test_the_guest_shares_display_and_clipboard():
    robot, guest = pair(EditorScreen("G", "guest text"))
    robot.press("f9", "f10", "f11", "ctrl+a", "ctrl+c")
    host = robot.app
    assert host.columns == guest.columns == 40
    assert host.display.colors == guest.palette.name != "Blue"
    assert host.display.fullscreen
    assert host.clipboard.get() == "guest text"
    assert host.front is guest


def test_quitting_the_guest_returns_to_the_host():
    robot, _ = pair(Reader("G", "x"))
    robot.press("esc", "y")
    assert robot.app.running
    assert robot.lines[1] == "host text"


def test_mouse_reaches_the_guest():
    robot, guest = pair(EditorScreen("G", "one two"))
    robot.click("two")
    assert guest.screen.editor.cursor == (0, 4)


def test_closing_the_window_asks_the_guest_first():
    robot, guest = pair(EditorScreen("G"))
    robot.type("x")
    robot.app.quit()
    assert "lose unsaved" in robot.lines[22]
    robot.press("n")
    assert robot.app.front is guest
    robot.press("esc", "y")  # leaving the guest later is not leaving the host
    assert robot.app.running
    assert robot.app.front is robot.app


def test_closing_the_window_and_agreeing_ends_both():
    robot, guest = pair(EditorScreen("G"))
    robot.type("x")
    robot.app.quit()
    robot.press("y")
    assert not guest.running
    assert not robot.app.running


def test_a_crashing_guest_is_removed_and_logged(private_home):
    kept = []

    class Bad(Screen):
        title = "Bad"

        def on_key(self, key: Key):
            raise RuntimeError("guru meditation")

        def idle(self):
            kept.append("recovery copy")

    robot, _ = pair(Bad())
    robot.press("a")
    assert robot.app.front is robot.app
    assert robot.lines[22].startswith("Guest stopped.")
    assert "guru meditation" in (private_home / "shared" / "crash.txt").read_text()
    assert kept == ["recovery copy"]
