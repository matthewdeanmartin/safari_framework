import re

import pytest

from safari_apps.cards.app import build
from safari_apps.cards.labels import (
    FORMATS,
    Sheet,
    address,
    guess_template,
    labels_page,
)
from safari_ui.testing import Robot


@pytest.mark.parametrize(
    ("names", "template"),
    [
        (
            ["First name", "Last name", "Street", "Street 2", "City", "State", "Zip"],
            (
                "{{First name}} {{Last name}}\n{{Street}}\n{{Street 2}}\n"
                "{{City}}, {{State}} {{Zip}}"
            ),
        ),
        (
            ["Name", "Address", "Town", "Postcode", "Country"],
            "{{Name}}\n{{Address}}\n{{Town}}, {{Postcode}}\n{{Country}}",
        ),
        (["Title", "Year"], ""),
    ],
)
def test_guess(names, template):
    assert guess_template(names) == template


def test_empty_fields_leave_no_commas_or_gaps():
    template = "{{a}} {{b}}\n{{c}}\n{{d}}, {{e}} {{f}}"
    empty = dict.fromkeys("abcdef", "")
    assert address(template, empty | {"b": "Ann", "d": "Reno"}) == "Ann\nReno"
    assert address(template, empty | {"f": "89501"}) == "89501"
    assert address(template, empty) == ""


@pytest.mark.parametrize(
    "name", [n for n, f in FORMATS.items() if isinstance(f, Sheet)]
)
def test_labels_stay_on_the_paper(name):
    sheet = FORMATS[name]
    page = {"letter": (8.5, 11.0), "A4": (210.0, 297.0)}[sheet.paper]
    right = sheet.left + sheet.across * (sheet.width + sheet.gap) - sheet.gap
    assert right <= page[0]
    assert page[0] - right == pytest.approx(sheet.left, abs=0.05 * page[0] / 8.5)
    assert sheet.top + sheet.down * sheet.height <= page[1]


def test_used_labels_are_skipped_and_sheets_follow():
    sheet = FORMATS["30 on US Letter (Avery 5160)"]
    page = labels_page([f"Person {n}" for n in range(30)], sheet, "t", skip=4)
    assert page.count('<section class="page">') == 2
    first = re.search(r'left:([\d.]+)in;top:([\d.]+)in">Person 0<', page)
    assert (float(first[1]), float(first[2])) == (2.9375, 1.5)


def test_addresses_are_text_not_html():
    page = labels_page(["<b>Ann</b> & Co"], FORMATS["Envelope, DL"], "t", sender="Me")
    assert "&lt;b&gt;Ann&lt;/b&gt; &amp; Co" in page
    assert page.count('class="from"') == 1


def test_from_cards_to_a_page(monkeypatch, private_home):
    pages = []
    monkeypatch.setattr("webbrowser.open", lambda url: pages.append(url) or True)
    robot = Robot(build()).press("t", "p")
    robot.press("end", "right", "right", "right", "right")
    robot.press("down", "down", "down", "enter").type("The Taris\nReno").press("esc")
    robot.press("ctrl+s")
    assert robot.lines[0].startswith(" Envelope, US No. 10")
    assert "Mary Johnson" in robot.text
    robot.press("n")
    assert "Missile Base 2" in robot.text
    robot.press("ctrl+e", "y")
    (page,) = private_home.rglob("*envelopes.html")
    assert page.read_text("utf-8").count("The Taris") == 4
    assert len(pages) == 1
    robot.press("esc", "p")  # the paper and the sender are remembered
    assert robot.app.screen.form.values()["sender"] == "The Taris\nReno"


def test_unknown_fields_and_cards_without_addresses(tmp_path):
    path = tmp_path / "games.csv"
    path.write_text("Title,City\nStar Raiders,\nM.U.L.E.,Reno\n")
    robot = Robot(build(path)).press("p", "down", "enter", "ctrl+a")
    robot.type("{{city}}{{zip}}").press("esc", "ctrl+s")
    assert robot.lines[22] == "No card has: zip"
    robot.press("enter", "ctrl+a").type("{{city}}").press("esc", "ctrl+s")
    assert robot.lines[22] == "Left out 1 without an address"
    assert "1/1" in robot.lines[0]
