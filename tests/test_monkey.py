"""A monkey at the keyboard: every app must survive any keys, and stay in shape."""

import os
import random
import socket
from pathlib import Path

import pytest

from safari_ui.apps import installed_apps
from safari_ui.mouse import Mouse
from safari_ui.testing import Robot

APPS = {info.name: info for info in installed_apps()}
KEYS = [
    "up",
    "down",
    "left",
    "right",
    "home",
    "end",
    "pageup",
    "pagedown",
    "enter",
    "enter",
    "tab",
    "shift+tab",
    "space",
    "backspace",
    "delete",
    "esc",
    "f1",
    "f2",
    "f9",
    "f10",
    "shift+down",
    "shift+right",
    "ctrl+left",
    "ctrl+end",
]
LETTERS = "abcdefghijklmnopqrstuvwxyzABC0123456789 .,-*#[]()é“漢"
ROUNDS = int(os.environ.get("MONKEY_ROUNDS", "2"))


@pytest.fixture(autouse=True)
def cage(tmp_path, monkeypatch):
    """A folder of its own, no network, no browser, and a pretend recycle bin."""
    (tmp_path / "desk" / "sub").mkdir(parents=True)
    (tmp_path / "desk" / "note.md").write_text("# Hi\n\n**bold** and *it*\n" * 9)
    (tmp_path / "desk" / "cards.csv").write_text("Name,City\nAnn,Reno\nBob,\n")
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path / "desk")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "desk")
    monkeypatch.setattr("webbrowser.open", lambda url: True)

    def no_network(*args, **kwargs):
        raise OSError("the monkey may not telephone")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    count = iter(range(10**6))
    monkeypatch.setattr(
        "safari_apps.dos.files.send2trash",
        lambda path: Path(path).rename(tmp_path / "bin" / str(next(count))),
    )


def mash(robot, rng, history):
    choices = [choice.key for choice in robot.app.front.screen.bindings()]
    kind = rng.random()
    if kind < 0.05:
        event = Mouse("press", rng.randrange(80), rng.randrange(24), rng.choice([1, 2]))
        history.append(event)
        robot.mouse(event)
        if rng.random() < 0.5:
            robot.mouse(Mouse("drag", rng.randrange(-5, 90), rng.randrange(-5, 30)))
        return
    if kind < 0.08:
        history.append("wheel")
        robot.mouse(Mouse("wheel", 9, 9, lines=rng.choice([-3, 3])))
        return
    if kind < 0.40 and choices:
        key = rng.choice(choices)
    elif kind < 0.75:
        key = rng.choice(KEYS)
    else:
        key = rng.choice(LETTERS)
    history.append(key)
    robot.press(key)


def look(robot, history):
    grid = robot.app.render()
    where = f"after {history[-15:]}\n{grid.dump()}"
    assert not grid.clipped, f"does not fit: {grid.clipped} {where}"
    if grid.picture is None and robot.app.front.screen.frame:
        assert grid.inverse[0] == [True] * grid.columns, f"no title bar {where}"
        assert grid.inverse_runs(23), f"no key bar {where}"


@pytest.mark.parametrize("seed", range(ROUNDS))
@pytest.mark.parametrize("name", APPS)
def test_monkey(name, seed):
    rng = random.Random(f"{name} {seed}")
    robot, history = Robot(APPS[name].start()), []
    for _ in range(500):
        if not robot.app.running:
            robot = Robot(APPS[name].start())
            history.append("(started again)")
        mash(robot, rng, history)
        assert "stopped. See crash.txt" not in robot.app.message, history[-15:]
        if robot.app.running:
            if rng.random() < 0.1:
                robot.app.idle()
            if rng.random() < 0.3:
                robot.wait()
            look(robot, history)
    leave(robot, history)


def leave(robot, history):
    """ESC always leads out: no screen is a trap."""
    for _ in range(80):
        if not robot.app.running:
            return
        question = robot.lines[22]
        robot.press("y" if "?" in question and "Lose" in question else "esc")
        if robot.app.running and robot.lines[22].startswith("Quit"):
            robot.press("y")
    raise AssertionError(f"no way out after {history[-15:]}\n{robot.text}")
