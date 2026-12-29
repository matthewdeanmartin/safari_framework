import pytest

from safari_apps.dos import app as dos
from safari_apps.dos import files
from safari_ui import App, AppInfo, installed_apps
from safari_ui.testing import Robot


@pytest.fixture(autouse=True)
def fake_bin(monkeypatch, tmp_path_factory):
    """Tests must not fill the real recycle bin."""
    folder = tmp_path_factory.mktemp("bin")
    monkeypatch.setattr(files, "send2trash", lambda p: p.rename(folder / p.name))
    return folder


@pytest.fixture
def disk(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.log").write_text("hello disk")
    (tmp_path / "note.md").write_text("# Hi")
    return tmp_path


def directory(folder):
    return Robot(dos.build(folder)).press("d")


def test_all_our_apps_are_installed():
    names = [info.name for info in installed_apps()]
    assert {"Safari DOS", "Safari Writer", "Safari Fed", "Specimen"} <= set(names)


def test_browse_read_and_go_up(disk):
    robot = directory(disk).press("enter", "enter")
    assert robot.lines[1] == "hello disk"
    robot.press("esc", "backspace")
    assert robot.inverse[0].startswith("sub")


def test_a_file_opens_in_its_app_and_quitting_returns(disk):
    robot = directory(disk).press("down", "enter")
    assert robot.app.front.name == "Safari Writer"
    assert robot.lines[1] == "# Hi"
    robot.press("end").type("!").press("ctrl+s", "esc", "q")
    assert robot.app.front is robot.app
    assert (disk / "note.md").read_text() == "# Hi!"
    assert robot.inverse[0].startswith("note.md")


def test_copy_rename_and_new_folder(disk):
    robot = directory(disk).press("down", "c", "enter")
    assert (disk / "note copy.md").read_text() == "# Hi"
    assert robot.inverse[0].startswith("note copy.md")
    robot.press("r", *["backspace"] * 20).type("b.md").press("enter")
    assert (disk / "b.md").exists()
    robot.press("n").type("new").press("enter")
    assert (disk / "new").is_dir()


def test_delete_asks_and_uses_the_recycle_bin(disk, fake_bin):
    robot = directory(disk).press("down", "d")
    assert robot.lines[22] == "Delete note.md?"
    robot.press("n")
    assert (disk / "note.md").exists()
    robot.press("d", "y")
    assert (fake_bin / "note.md").exists()
    assert "recycle bin" in robot.lines[22]


def test_nothing_is_overwritten(disk):
    (disk / "other.md").write_text("precious")
    for act in (files.copy, files.rename):
        with pytest.raises(files.FileProblem, match="already exists"):
            act(disk / "note.md", "other.md")
    assert (disk / "other.md").read_text() == "precious"


@pytest.mark.parametrize("name", ["", "..", "a/b", "a\\b", "c:x"])
def test_odd_names_are_refused(disk, name):
    with pytest.raises(files.FileProblem, match="Not a usable name"):
        files.rename(disk / "note.md", name)


def test_rename_can_change_only_the_case(disk):
    files.rename(disk / "note.md", "NOTE.md")
    assert "NOTE.md" in [path.name for path in disk.iterdir()]


def test_copy_into_a_folder(disk):
    assert files.copy(disk / "note.md", "sub") == disk / "sub" / "note.md"


def test_size_labels():
    def label(size):
        return files.Entry(None, False, size).label

    assert [label(n) for n in (0, 999, 48_200, 5_000_000, 2_100_000_000)] == [
        "0",
        "999",
        "48K",
        "5M",
        "2G",
    ]


def test_an_app_that_cannot_start_leaves_dos_running(monkeypatch, disk):
    def broken(path):
        raise RuntimeError("no disk in drive 1")

    monkeypatch.setattr(dos, "installed_apps", lambda: [AppInfo("Bad", "x", broken)])
    robot = Robot(dos.build(disk)).press("1")
    assert "Bad did not start: no disk in drive 1" in robot.lines[22]
    assert isinstance(robot.app, App)


def test_a_tenth_app_goes_under_more(monkeypatch, disk):
    def make(name):
        return AppInfo(name, "x", lambda path: App(name, dos.build(disk).screen))

    apps = [make(f"App {n:02}") for n in range(12)]
    monkeypatch.setattr(dos, "installed_apps", lambda: apps)
    robot = Robot(dos.build(disk)).press("m", "end", "enter")
    assert robot.app.front.name == "App 11"


def test_order_by_name_and_by_size(tmp_path):
    (tmp_path / "zoo").mkdir()
    for name, size in (("b", 10), ("a", 5), ("C", 2000)):
        (tmp_path / name).write_bytes(b"x" * size)
    robot = directory(tmp_path)
    assert [line.split()[0] for line in robot.lines[1:5]] == ["zoo", "a", "b", "C"]
    robot.press("s")
    assert [line.split() for line in robot.lines[1:5]] == [
        ["zoo", "<DIR>"],
        ["C", "2K"],
        ["b", "10"],
        ["a", "5"],
    ]


def test_a_file_of_just_the_limit_can_be_read(tmp_path):
    path = tmp_path / "x.log"
    path.write_bytes(b"x" * files.READ_LIMIT)
    assert len(files.read_text(path)) == files.READ_LIMIT
