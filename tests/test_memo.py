import pytest

from safari_apps.memo.app import MemoFile, build
from safari_ui import write_safely
from safari_ui.testing import Robot


@pytest.fixture
def memo(private_home):
    return private_home / "memo" / "memo.txt"


def test_every_key_is_saved_without_a_pause(memo):
    robot = Robot(build())
    for n, letter in enumerate("hello", start=1):
        robot.press(letter)
        assert memo.read_text() == "hello"[:n]
    assert robot.lines[0].endswith("saved")


def test_the_memo_survives_the_power_going_off(memo):
    Robot(build()).type("Dear Mom,\nthe TV is fine")
    robot = Robot(build())  # nobody quit, nobody saved
    assert robot.lines[1:3] == ["  Dear Mom,", "  the TV is fine"]


def test_the_cursor_is_where_you_left_it():
    robot = Robot(build()).type("one\ntwo").press("up", "home", "right")
    robot.app.idle()
    assert Robot(build()).app.screen.editor.cursor == (0, 1)


def test_esc_leaves_without_a_question():
    robot = Robot(build()).type("x").press("esc")
    assert not robot.app.running


def test_clear_and_undo(memo):
    robot = Robot(build()).type("precious").press("ctrl+l")
    assert memo.read_text() == ""
    robot.press("ctrl+z")
    assert memo.read_text() == "precious"


def test_a_cleared_memo_comes_back_even_after_a_restart(memo):
    Robot(build()).type("precious").press("ctrl+l", "esc")
    robot = Robot(build()).press("ctrl+z")
    assert robot.lines[1] == "  precious"
    assert memo.read_text() == "precious"


def test_cut_copy_paste(memo):
    robot = Robot(build()).type("ab").press("ctrl+a", "ctrl+x")
    assert memo.read_text() == ""
    robot.press("ctrl+v", "ctrl+v")
    assert memo.read_text() == "abab"


def test_a_failed_save_is_loud_and_leaving_asks(monkeypatch):
    def fail(path, data):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("safari_apps.memo.app.write_safely", fail)
    robot = Robot(build()).type("x")
    assert robot.lines[0].endswith("NOT SAVED")
    assert "No space left" in robot.lines[22]
    robot.press("esc")
    assert "lose unsaved" in robot.lines[22]


def test_two_memo_pads_lose_nothing(private_home):
    first, second = Robot(build()), Robot(build())
    first.type("from the first")
    second.type("s")
    kept = [p.read_text() for p in (private_home / "memo").glob("memo*.txt")]
    assert sorted(kept) == ["from the first", "s"]


def test_an_unreadable_place_is_ignored(private_home):
    file = MemoFile(private_home / "memo")
    file.save("a")
    for text in ("{}", "[99, 99]", "x"):
        write_safely(private_home / "memo" / "place.json", text.encode())
        build().render()


def test_a_memo_from_an_old_editor_is_read_and_its_original_kept(memo):
    """Found through mutation testing: the first key used to destroy it."""
    memo.parent.mkdir()
    memo.write_bytes("Café".encode("cp1252"))
    robot = Robot(build())
    assert robot.lines[1] == "  Café"
    robot.press("end").type("!")
    assert memo.read_text("utf-8") == "Café!"
    (kept,) = memo.parent.glob("memo-*.txt")
    assert kept.read_bytes() == "Café".encode("cp1252")


def test_one_memo_pad_leaves_one_memo(memo):
    robot = Robot(build()).type("abc").press("ctrl+l").type("d")
    robot.app.idle()
    names = sorted(path.name for path in memo.parent.iterdir())
    assert names == ["cleared.txt", "memo.txt", "place.json"]
