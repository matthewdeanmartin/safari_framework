import os
import random
from pathlib import Path

import pytest

from safari_apps.writer import files
from safari_apps.writer.app import build
from safari_ui import Recovery, file_named
from safari_ui.testing import Robot


@pytest.fixture(autouse=True)
def in_tmp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def test_create_save_and_reopen(tmp_path):
    robot = Robot(build()).press("c").type("Dear Atari,\nhi")
    robot.press("ctrl+s").type("letter.txt").press("enter")
    assert robot.lines[22] == "Saved letter.txt"
    assert (tmp_path / "letter.txt").read_bytes() == b"Dear Atari,\nhi"
    robot.press("esc", "e", "enter")
    assert robot.lines[1] == "Dear Atari,"


def test_line_endings_and_bom_survive(tmp_path):
    path = tmp_path / "dos.txt"
    path.write_bytes(b"\xef\xbb\xbfone\r\ntwo\r\n")
    Robot(build(path)).type("x").press("ctrl+s")
    assert path.read_bytes() == b"\xef\xbb\xbfxone\r\ntwo\r\n"


def test_save_as_asks_before_replacing(tmp_path):
    (tmp_path / "old.txt").write_text("precious")
    robot = Robot(build()).press("c", "x", "ctrl+w").type("old.txt").press("enter")
    assert robot.lines[22] == "Replace old.txt?"
    robot.press("n", "esc")
    assert (tmp_path / "old.txt").read_text() == "precious"
    assert robot.app.screen.unsaved()


def test_failed_save_keeps_the_text(monkeypatch):
    def fail(note):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr("safari_apps.writer.app.save", fail)
    robot = Robot(build()).press("c", "x", "ctrl+s").type("a.txt").press("enter")
    assert "Not saved" in robot.lines[22]
    assert robot.app.screen.unsaved()


def test_binary_files_are_refused(tmp_path):
    (tmp_path / "x.bin").write_bytes(b"\xff\xfe\x00")
    robot = Robot(build(tmp_path / "x.bin"))
    assert "not UTF-8" in robot.lines[22]


def test_save_leaves_no_temporary_files(tmp_path):
    files.save(files.Document(tmp_path / "a.txt", "hi"))
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


def write(robot, text):
    robot.app.screen.editor.insert(text)
    return robot


def test_name_without_a_suffix_becomes_markdown(tmp_path):
    robot = Robot(build()).press("c", "x", "ctrl+s").type("memo").press("enter")
    assert robot.lines[22] == "Saved memo.md"
    assert (tmp_path / "memo.md").read_text() == "x"


def test_bold_key_formats_the_selection_and_undoes():
    robot = write(Robot(build()).press("c"), "make it so")
    robot.press("ctrl+shift+left", "ctrl+b")
    assert robot.app.screen.editor.text == "make it **so**"
    robot.press("ctrl+z")
    assert robot.app.screen.editor.text == "make it so"


def test_text_files_have_no_formatting(tmp_path):
    (tmp_path / "a.txt").write_text("**x**")
    robot = Robot(build(tmp_path / "a.txt")).press("ctrl+b")
    assert "Only .md" in robot.lines[22]
    assert robot.app.screen.editor.text == "**x**"


def test_hiding_marks_spares_the_line_being_edited():
    robot = write(Robot(build()).press("c"), "**one**\n**two**")
    robot.press("ctrl+k")
    assert robot.lines[1:3] == ["one", "**two**"]
    assert robot.app.render().styles[1][:4] == ["bold", "bold", "bold", ""]
    robot.press("up")
    assert robot.lines[1:3] == ["**one**", "two"]
    robot.press("ctrl+k")
    assert robot.lines[1:3] == ["**one**", "**two**"]


def test_random_keys_with_hidden_marks_keep_the_cursor_on_screen():
    rng = random.Random(9)
    line = "Some **bold words** and [a link](http://example.com/long/address) *here* "
    robot = write(Robot(build()).press("c", "ctrl+k"), "\n".join([line * 5, ""] * 30))
    editor = robot.app.screen.editor
    before = editor.text
    keys = [
        "up",
        "down",
        "pageup",
        "pagedown",
        "left",
        "right",
        "home",
        "end",
        "ctrl+home",
        "ctrl+end",
        "f9",
    ]
    for _ in range(1500):
        robot.press(rng.choice(keys))
        grid = robot.app.render()
        editor.formatter, kept = None, editor.formatter
        plain = robot.app.render()
        editor.formatter = kept
        assert sum(sum(row) for row in plain.inverse[1:22]) == 1
        assert not grid.clipped
        row, col = editor._screen_row(editor.cursor)
        assert editor._top <= (row, col)
        assert editor._shift(editor._top, 20) >= (row, col)
    assert editor.text == before


def test_replace_one_by_one_and_all():
    robot = write(Robot(build()).press("c"), "cat Cat\ncat\ncat")
    robot.press("ctrl+r").type("cat").press("enter").type("catfish").press("enter")
    assert robot.lines[22] == "Replace this one?"
    robot.press("y", "n", "a")
    assert robot.app.screen.editor.text == "catfish Cat\ncatfish\ncatfish"
    assert robot.lines[22] == "Replaced 3"
    robot.press("ctrl+z")
    assert robot.app.screen.editor.text == "catfish Cat\ncat\ncat"


def test_replacement_is_plain_text_and_may_be_empty():
    robot = write(Robot(build()).press("c"), "a.b axb")
    robot.press("ctrl+r").type("a.b").press("enter").type(r"\1").press("enter", "a")
    assert robot.app.screen.editor.text == r"\1 axb"
    robot.press("ctrl+r").press(*["backspace"] * 3).type(" axb").press("enter", "enter")
    robot.press("y")
    assert robot.app.screen.editor.text == r"\1"


def test_alphabetize_selected_lines_only():
    robot = write(Robot(build()).press("c"), "z\nb\na\nq")
    robot.press("ctrl+home", "shift+down", "shift+down", "shift+down", "ctrl+l")
    assert robot.app.screen.editor.text == "a\nb\nz\nq"


def test_word_count():
    robot = write(Robot(build()).press("c"), "one two\n\n- three").press("ctrl+t")
    assert robot.lines[22] == "3 words"


def test_unsaved_work_survives_a_crash(private_home):
    robot = write(Robot(build()).press("c"), "precious “words”")
    robot.app.idle()  # and then the power fails
    after = Robot(build())
    assert "Press R" in after.lines[22]
    after.press("r", "enter")
    assert after.lines[1] == "precious “words”"
    assert after.app.screen.unsaved()
    after.press("ctrl+s").type("saved").press("enter")
    assert not list(private_home.rglob("*.json"))


def test_giving_up_work_removes_the_recovery_copy(private_home):
    robot = write(Robot(build()).press("c"), "x")
    robot.app.idle()
    robot.press("esc")
    assert len(list(private_home.rglob("*.json"))) == 1
    robot.press("y")
    assert not list(private_home.rglob("*.json"))


def test_a_damaged_recovery_copy_is_skipped(private_home):
    folder = private_home / "writer" / "recovery"
    folder.mkdir(parents=True)
    (folder / "bad.json").write_text("[1")
    (folder / "odd.json").write_text("[]")
    robot = Robot(build()).press("r")
    assert robot.lines[22] == "No unsaved work to recover"


def test_nothing_is_kept_when_nothing_changed(private_home):
    Robot(build()).press("c").app.idle()
    assert not list(private_home.rglob("*.json"))


def test_preview_and_headings(tmp_path):
    robot = write(Robot(build()).press("c"), "# One\n\ntext **bold**\n\n## Two")
    robot.press("ctrl+p")
    assert robot.lines[0].startswith(" Preview")
    assert "text bold" in robot.text
    robot.press("esc", "ctrl+h", "down", "enter")
    assert robot.app.screen.editor.cursor == (4, 0)


def test_export_asks_before_replacing_and_offers_the_browser(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url) or True)
    (tmp_path / "a.md").write_text("**hi**")
    robot = Robot(build(tmp_path / "a.md")).press("ctrl+e", "enter")
    assert robot.lines[22].startswith("Exported a.html. Open")
    assert "<strong>hi</strong>" in (tmp_path / "a.html").read_text("utf-8")
    robot.press("y")
    assert opened == [(tmp_path / "a.html").as_uri()]
    robot.press("ctrl+e", "enter")
    assert robot.lines[22] == "Replace a.html?"


@pytest.mark.parametrize("name", ["", " ", ".", "..", "/", "folder"])
def test_what_is_not_a_file_name_is_refused(tmp_path, name):
    """Found by the monkey: "." ended the app."""
    (tmp_path / "folder").mkdir()
    for key in ("ctrl+s", "ctrl+e"):
        robot = write(Robot(build()).press("c"), "words").press(key, "end")
        robot.press(*["backspace"] * 20).type(name).press("enter")
        assert robot.lines[22] == "That is not a file name"
        assert robot.press("esc").lines[1] == "words"


def test_file_names_get_the_suffix_they_need():
    assert file_named("a", ".md").name == "a.md"
    assert file_named("a.txt", ".md").name == "a.txt"
    assert file_named("v1.2", ".html", (".htm",)).name == "v1.2.html"
    assert file_named("a.HTM", ".html", (".htm",)).name == "a.HTM"


def test_a_document_without_a_path_cannot_be_saved():
    with pytest.raises(ValueError, match="no path"):
        files.save(files.Document(None, "x"))


def test_a_recovery_copy_with_odd_contents_is_refused(tmp_path):
    copy = Recovery(tmp_path, "a")
    for newline, text in (("\\r", "x"), ("\\n", 5)):
        copy.path.write_text(
            f'{{"path": null, "text": {text!r}, "newline": "{newline}", "bom": false}}'.replace(
                "'", '"'
            )
        )
        with pytest.raises(ValueError, match="damaged"):
            files.from_copy(copy.read())


def test_recovery_remembers_the_file_and_its_ways(tmp_path):
    path = tmp_path / "dos.md"
    path.write_bytes(b"\xef\xbb\xbfone\r\ntwo\r\n")
    robot = Robot(build(path)).type("x")
    robot.app.idle()
    after = Robot(build()).press("r", "enter")
    assert after.lines[0].startswith(" dos.md")
    after.press("ctrl+s")
    assert path.read_bytes() == b"\xef\xbb\xbfxone\r\ntwo\r\n"


def test_several_recovery_copies_newest_first(private_home):
    for age, word in ((100, "older"), (50, "newer")):
        copy = Recovery(private_home / "writer" / "recovery")
        copy.keep(files.to_copy(files.Document(Path(word), word)))
        then = copy.path.stat().st_mtime - age
        os.utime(copy.path, (then, then))
    robot = Robot(build()).press("r")
    assert "newer" in robot.lines[1]
    assert "older" in robot.lines[2]
