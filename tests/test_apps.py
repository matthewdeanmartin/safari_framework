"""Every app must follow the house rules. New apps are picked up by themselves."""

from pathlib import Path

import pytest

import safari_apps
from safari_ui import cli
from safari_ui.check import check_app

ROOT = Path(safari_apps.__file__).parent
APPS = sorted(p.parent.name for p in ROOT.glob("*/app.py"))


@pytest.mark.parametrize("name", APPS)
def test_app_follows_the_house_rules(name):
    assert check_app(f"safari_apps.{name}") == []


def test_a_new_app_passes_the_check(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    parent = tmp_path / "fresh_apps"
    assert cli.main(["new", "tide_table", "--into", str(parent)]) == 0
    assert cli.main(["check", "fresh_apps.tide_table"]) == 0
    capsys.readouterr()
    assert cli.main(["look", "fresh_apps.tide_table", "h", "A", "enter"]) == 0
    assert "Hello, A." in capsys.readouterr().out


def test_the_check_catches_rule_breakers(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    folder = tmp_path / "bad_apps" / "rogue"
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text("")
    (folder / "app.py").write_text(
        "import pygame\n"
        "from safari_ui import App, Screen\n"
        "from safari_ui.window import paint\n"
        "class Wide(Screen):\n"
        "    def draw(self, area):\n"
        "        area.text(0, 0, 'x' * 60)\n"
        "def build():\n"
        "    return App('Rogue', Wide())\n"
    )
    problems = "\n".join(check_app("bad_apps.rogue"))
    for expected in ("pygame", "safari_ui.window", "40 columns", "title", "help_text"):
        assert expected in problems
    assert "80 columns" not in problems


def test_the_check_sees_sample_screens(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    folder = tmp_path / "odd_apps" / "deep"
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text("")
    (folder / "app.py").write_text(
        "from safari_ui import App, AppInfo, Screen, command\n"
        "class Top(Screen):\n"
        "    title = help_text = 'fine'\n"
        "class Deep(Top):\n"
        "    @command('ctrl+s', 'Send to all')\n"
        "    def send(self): pass\n"
        "def samples():\n"
        "    return [Deep()]\n"
        "def build():\n"
        "    return App('Odd', Top())\n"
        "APP = AppInfo('Odd', 'odd', build)\n"
    )
    assert check_app("odd_apps.deep") == [
        "Deep: ctrl+s means 'Save', not 'Send to all'",
        "Deep: label longer than two words: 'Send to all'",
    ]
