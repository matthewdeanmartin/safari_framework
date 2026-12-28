import random

from safari_ui import App, EditorScreen
from safari_ui.parts import TextEdit, wrap
from safari_ui.testing import Robot


def make(text="", columns=40):
    app = App("T", EditorScreen("D", text), columns=columns)
    app.render()
    return Robot(app), app.screen.editor


def test_wrap_breaks_at_spaces_and_covers_everything():
    line = "the quick brown fox jumps"
    starts = wrap(line, 10)
    rows = [line[a:b] for a, b in zip(starts, (*starts[1:], None), strict=True)]
    assert rows == ["the quick ", "brown fox ", "jumps"]
    assert wrap("x" * 25, 10) == (0, 10, 20)
    assert wrap("", 10) == (0,)


def test_typing_is_drawn_and_stored():
    robot, edit = make()
    robot.type("one\ntwo")
    assert edit.text == "one\ntwo"
    assert robot.lines[1:3] == ["one", "two"]


def test_undo_groups_typing_and_redo():
    robot, edit = make()
    robot.type("hello").press("enter").type("x")
    robot.press("ctrl+z")
    assert edit.text == "hello\n"
    robot.press("ctrl+z", "ctrl+z")
    assert edit.text == ""
    robot.press("ctrl+y")
    assert edit.text == "hello"


def test_selection_copy_cut_paste_across_lines():
    robot, edit = make("abc\ndef")
    robot.press("right", "shift+down")
    assert edit.selected() == "bc\nd"
    robot.press("ctrl+x")
    assert edit.text == "aef"
    robot.press("end", "ctrl+v")
    assert edit.text == "aefbc\nd"


def test_vertical_moves_follow_wrapped_rows_and_keep_the_column():
    robot, edit = make("a" * 60 + "\nb\n" + "c" * 30)
    robot.press("end", "home", *["right"] * 15, "down")
    assert edit.cursor == (0, 55)
    robot.press("down", "down")
    assert edit.cursor == (2, 15)
    robot.press("up", "up", "up")
    assert edit.cursor == (0, 15)


def test_word_moves_and_delete_joins_lines():
    robot, edit = make("one two\nthree")
    robot.press("ctrl+right")
    assert edit.cursor == (0, 4)
    robot.press("end", "delete")
    assert edit.text == "one twothree"


def test_find_wraps_round_and_ignores_case():
    robot, edit = make("Fox\ncat\nfox")
    robot.press("ctrl+f").type("fox").press("enter")
    assert edit.cursor == (0, 3)
    robot.press("ctrl+g")
    assert edit.cursor == (2, 3)
    robot.press("ctrl+g")
    assert edit.cursor == (0, 3)


def test_random_keys_match_a_plain_string_and_keep_the_cursor_visible():
    rng = random.Random(4)
    names = "a|b|space|enter|backspace|delete|left|right|up|down|pageup|pagedown"
    names += "|home|end|ctrl+home|ctrl+end|ctrl+left|ctrl+right|shift+up|f9"
    robot, edit = make("lorem ipsum dolor " * 30 + "\n\n" + "word " * 200)

    def flat():
        return sum(len(s) + 1 for s in edit.lines[: edit.row]) + edit.col

    for _ in range(3000):
        name = rng.choice(names.split("|"))
        before, at, selected = edit.text, flat(), bool(edit.selected())
        robot.press(name)
        if not selected:
            typed = {"a": "a", "b": "b", "space": " ", "enter": "\n"}.get(name)
            if typed:
                assert edit.text == before[:at] + typed + before[at:]
            elif name == "backspace":
                assert edit.text == before[: max(at - 1, 0)] + before[at:]
            elif name == "delete":
                assert edit.text == before[:at] + before[at + 1 :]
            else:
                assert edit.text == before
        if not edit.selected():
            grid = robot.app.render()
            cells = sum(sum(row) for row in grid.inverse[1:22])
            assert cells == 1, f"cursor not visible after {name}"


def test_long_documents_scroll_without_laying_out_every_line():
    edit = TextEdit("\n".join(["some words"] * 100_000))
    app = App("T", EditorScreen("D"))
    app.screen.editor = edit
    wrap.cache_clear()
    Robot(app).press("down", "pagedown", "a")
    assert wrap.cache_info().misses < 50
