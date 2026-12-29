"""When the disk or the network says no: work is kept, and the user is told."""

import os
import sys
from pathlib import Path

import pytest
from mastodon.errors import (
    MastodonAPIError,
    MastodonNotFoundError,
    MastodonRatelimitError,
    MastodonServerError,
)

from safari_apps.dos import app as dos
from safari_apps.dos import files
from safari_apps.fed.posts import FedProblem, NewPost
from safari_apps.fed.server import told_plainly
from safari_apps.fed.writing import WritingServerSource
from safari_apps.memo.app import build as memo
from safari_apps.writer.app import build as writer
from safari_ui import cli, data_folder, write_safely
from safari_ui.testing import Robot

FULL = OSError(28, "No space left on device")


def refuse(*args, **kwargs):
    raise FULL


# -- write_safely ------------------------------------------------------------


def test_a_failed_write_leaves_the_old_file_and_no_litter(tmp_path, monkeypatch):
    path = tmp_path / "a.txt"
    path.write_text("old")
    monkeypatch.setattr(Path, "replace", refuse)
    with pytest.raises(OSError, match="No space"):
        write_safely(path, b"new")
    assert path.read_text() == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has other permissions")
def test_permissions_are_kept(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("x")
    path.chmod(0o600)
    write_safely(path, b"y")
    assert path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(
    ("platform", "variables", "expected"),
    [
        ("win32", {"LOCALAPPDATA": "L"}, Path("L/Safari/x")),
        ("linux", {"XDG_STATE_HOME": "S"}, Path("S/safari/x")),
        ("linux", {}, Path.home() / ".local/state/safari/x"),
        ("win32", {"SAFARI_HOME": "H", "LOCALAPPDATA": "L"}, Path("H/x")),
    ],
)
def test_where_data_goes(monkeypatch, platform, variables, expected):
    for name in ("SAFARI_HOME", "LOCALAPPDATA", "XDG_STATE_HOME"):
        monkeypatch.delenv(name, raising=False)
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(sys, "platform", platform)
    assert data_folder("x") == expected


# -- Safari DOS --------------------------------------------------------------


@pytest.fixture
def note(tmp_path):
    path = tmp_path / "note.txt"
    path.write_text("words")
    return path


@pytest.mark.parametrize(
    ("target", "act", "message"),
    [
        ("shutil.copy2", lambda p: files.copy(p, "b.txt"), "Not copied: No space"),
        ("pathlib.Path.rename", lambda p: files.rename(p, "b.txt"), "Not renamed: No"),
        ("pathlib.Path.mkdir", lambda p: files.make_folder(p.parent, "b"), "Not made"),
        ("safari_apps.dos.files.send2trash", files.delete, "Not deleted: No space"),
        ("pathlib.Path.open", files.read_text, "Cannot read note.txt: No space"),
        ("pathlib.Path.iterdir", lambda p: files.read_folder(p.parent), "Cannot open"),
    ],
)
def test_file_work_that_fails_is_explained(monkeypatch, note, target, act, message):
    monkeypatch.setattr(target, refuse)
    with pytest.raises(files.FileProblem, match=message):
        act(note)
    assert note.exists()


def test_dos_says_so_and_stays_where_it_is(monkeypatch, tmp_path, note):
    robot = Robot(dos.build(tmp_path)).press("d")
    for name in ("copy", "rename", "make_folder", "delete"):

        def fail(*args, name=name):
            raise files.FileProblem(f"{name} failed")

        monkeypatch.setattr(files, name, fail)
    for keys in (["c", "enter"], ["r", "enter"], ["n", "x", "enter"], ["d", "y"]):
        robot.press(*keys)
        assert robot.lines[22].endswith("failed")
        assert "note.txt" in robot.lines[1]


def test_what_cannot_be_read_as_text(tmp_path):
    (tmp_path / "a.bin").write_bytes(b"\xff\xfe\0")
    (tmp_path / "big.log").write_bytes(b"x" * (files.READ_LIMIT + 1))
    robot = Robot(dos.build(tmp_path)).press("d", "enter")
    assert robot.lines[22] == "a.bin is not text"
    robot.press("down", "v")
    assert robot.lines[22] == "big.log is too long to read here"


def test_only_files_are_copied_and_dead_links_are_skipped(tmp_path):
    (tmp_path / "sub").mkdir()
    with pytest.raises(files.FileProblem, match="Only files"):
        files.copy(tmp_path / "sub", "x")
    try:
        (tmp_path / "dead").symlink_to(tmp_path / "nowhere")
    except OSError:
        pytest.skip("no permission to make links")
    assert [e.path.name for e in files.read_folder(tmp_path)] == ["sub"]


# -- Memo Pad and Writer -----------------------------------------------------


def test_memo_is_not_cleared_unless_it_was_kept(monkeypatch):
    robot = Robot(memo()).type("precious")
    monkeypatch.setattr("safari_apps.memo.app.write_safely", refuse)
    robot.press("ctrl+l")
    assert robot.lines[22] == "Not cleared: No space left on device"
    assert robot.lines[1] == "  precious"


def test_memo_edges():
    robot = Robot(memo()).press("ctrl+l", "ctrl+z")
    assert robot.lines[22] == "Nothing to undo"
    robot.press("ctrl+c", "ctrl+x", "ctrl+v")
    assert robot.lines[1] == ""
    robot.type("a").press("ctrl+a", "ctrl+c")
    assert robot.app.clipboard.get() == "a"


def test_memo_place_that_cannot_be_kept_is_mentioned(monkeypatch):
    robot = Robot(memo()).type("a")
    monkeypatch.setattr(Path, "write_text", refuse)
    robot.app.idle()
    assert "place was not saved" in robot.lines[22]


def test_slow_disks_are_written_at_a_pause(monkeypatch, private_home):
    monkeypatch.setattr("safari_apps.memo.app.SLOW", -1.0)
    robot = Robot(memo()).type("abc")
    path = private_home / "memo" / "memo.txt"
    assert not path.exists()
    robot.app.idle()
    assert path.read_text() == "abc"


def test_writer_says_when_recovery_does_not_work(monkeypatch):
    robot = Robot(writer()).press("c").type("words")
    monkeypatch.setattr("safari_apps.writer.files.write_safely", refuse)
    robot.app.idle()
    assert robot.lines[22] == "No recovery copy: No space left on device"
    assert robot.lines[1] == "words"


# -- Safari Fed --------------------------------------------------------------


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (MastodonRatelimitError(), "wait a few minutes"),
        (MastodonNotFoundError(), "no longer there"),
        (MastodonServerError(), "having trouble"),
        (MastodonAPIError(), "do not understand"),
    ],
)
def test_server_errors_become_sentences(error, message):
    with pytest.raises(FedProblem, match=message), told_plainly("example.social"):
        raise error


class Odd:
    """A server that answers strangely."""

    def instance_v2(self):
        return {"configuration": {}}

    def status_post(self, *args, **kwargs):
        hidden = {"filter": {"filter_action": "hide"}}
        return {"id": 1, "account": {"acct": "me"}, "filtered": [hidden]}


def test_writing_to_an_odd_server(monkeypatch):
    source = WritingServerSource("me", "https://example.social", lambda: "t")
    monkeypatch.setattr(source, "_client", Odd)
    assert source.limit() == 500
    assert source.limit() == 500  # remembered
    with pytest.raises(FedProblem, match="your own filters hide it"):
        source.publish(NewPost("x"))


# -- the developer tool ------------------------------------------------------


def test_tool_answers(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["guide"]) == 0
    assert "Writing a Safari app" in capsys.readouterr().out
    assert cli.main(["apps"]) == 0
    assert "Safari Writer" in capsys.readouterr().out
    assert cli.main(["new", "Not Good"]) == 2
    assert cli.main(["new", "fine"]) == 0
    assert cli.main(["new", "fine"]) == 1
    assert cli.main(["look", "safari_apps.memo", "--sample", "9"]) == 2
    picture = tmp_path / "x.png"
    assert (
        cli.main(["look", "safari_apps.memo", "--sample", "1", "--png", str(picture)])
        == 0
    )
    assert picture.stat().st_size > 100
    assert os.listdir(tmp_path / "safari_apps" / "fine")


def test_tool_runs_apps_and_reports_problems(monkeypatch, capsys):
    ran = []
    monkeypatch.setattr("safari_ui.window.run", ran.append)
    assert cli.main(["run", "safari_apps.memo"]) == 0
    assert ran[0].name == "Memo Pad"
    monkeypatch.setattr(cli, "check_app", lambda package: ["too pretty"])
    assert cli.main(["check", "x"]) == 1
    assert "too pretty" in capsys.readouterr().out


def test_the_new_file_is_prepared_beside_the_old_one(tmp_path, monkeypatch):
    """On another drive the last step could not be done in one go."""
    seen = []
    really = Path.replace
    monkeypatch.setattr(
        Path, "replace", lambda self, to: (seen.append((self, to)), really(self, to))[1]
    )
    write_safely(tmp_path / "a.txt", b"x")
    ((temporary, target),) = seen
    assert temporary.parent == target.parent
