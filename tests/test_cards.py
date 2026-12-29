import json

import pytest

from safari_apps.cards.app import build
from safari_apps.cards.cards import CardFile, CardProblem, Column, matches, sort_key
from safari_apps.cards.merge import fill, unknown_names
from safari_ui.testing import Robot


@pytest.fixture
def book(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text("Name,City,Paid\nAnn,Reno,120\nBob,Elko,9\nCid,,45\n")
    return path


@pytest.mark.parametrize(
    ("rule", "text", "fits"),
    [
        ("reno", "West Reno", True),
        ("DVORAK", "Dvořák", True),
        ("=reno", "West Reno", False),
        ("=Reno", "reno", True),
        ("=", "", True),
        ("!", "", False),
        ("!reno", "Elko", True),
        ("r*o", "Reno", True),
        ("r?no", "Reno", True),
        ("r*", "West Reno", False),
        ("[a]*", "[a]b", True),
        (">100", "120", True),
        (">100", "9", False),
        (">=9", "9", True),
        ("<$1,000", "$999.50", True),
        (">100", "", False),
        (">100", "many", False),
        ("<2026-01-31", "2025-12-01", True),
        ("reno | elko", "Elko", True),
        ("reno|elko", "Ely", False),
    ],
)
def test_criteria(rule, text, fits):
    assert matches(rule, text) is fits


def test_sorting_puts_numbers_by_size_and_nothing_last():
    assert sorted(["b", "10", "", "9", "Á"], key=sort_key) == ["9", "10", "Á", "b", ""]


def test_csv_goes_round_with_awkward_contents(tmp_path):
    path = tmp_path / "x.csv"
    path.write_bytes(
        '\ufeffName;Name;\r\n"a;b";"two\r\nlines";z\r\n\r\nshort\r\n'.encode("utf-8")
    )
    file = CardFile.load(path)
    assert [c.name for c in file.columns] == ["Name", "Name 2", "Field 3"]
    assert file.columns[1].kind == "Notes"
    file.save()
    again = CardFile.load(path)
    assert again.cards == file.cards
    assert again.cards[0]["Name"] == "a;b"
    assert again.delimiter == ";"


def test_old_windows_files_can_be_read(tmp_path):
    path = tmp_path / "old.csv"
    path.write_bytes("Name\nJosé\n".encode("cp1252"))
    assert CardFile.load(path).cards == [{"Name": "José"}]


@pytest.mark.parametrize("raw", [b"", b"\n\n", b"PK\0\0", None])
def test_files_that_are_not_csv(tmp_path, raw):
    path = tmp_path / "x.csv"
    if raw is not None:
        path.write_bytes(raw)
    with pytest.raises(CardProblem):
        CardFile.load(path)


def test_a_change_by_another_program_is_not_overwritten(book):
    file = CardFile.load(book)
    book.write_text("Name\nZed Zebra the Third, and more\n")
    with pytest.raises(CardProblem, match="Another program"):
        file.save()
    assert "Zed" in book.read_text()


def test_fill():
    card = {"First Name": "Ann", "Street 2": "", "Nick": "*star*"}
    letter = "Hi {{first_name}} {{nick}}\n{{street 2}}\n{{Street 2|none}}, {{ street 2 }}\nBye"
    assert fill(letter, card) == "Hi Ann \\*star\\*\nnone, \nBye"
    assert fill("{{nick}}", card, markdown=False) == "*star*"
    assert "20" in fill("{{today}}", card)
    assert unknown_names("{{first name}} {{zip|0}} {{today}}", list(card)) == ["zip"]


def opened(path):
    return Robot(build(path))


def test_edit_a_card(book):
    robot = opened(book).press("down", "enter", "e", "end").type("by").press("ctrl+s")
    assert "Bobby" in robot.text
    assert "Bobby,Elko,9" in book.read_text("utf-8-sig")
    robot.press("n")
    assert robot.lines[0].endswith("3/3")


def test_add_find_and_show_all(book):
    robot = opened(book).press("c").type("Dee\nReno\n1").press("ctrl+s")
    assert robot.lines[22] == "Card added"
    robot.press("f", "down").type("reno").press("enter")
    assert robot.lines[0].endswith("2 of 4 found")
    robot.press("f", "down", "down").type(">100").press("enter")
    assert robot.lines[0].endswith("1 of 4 found")
    robot.press("a")
    assert robot.lines[0].endswith("4 cards")


def test_sort_and_delete(book):
    robot = opened(book).press("s", "end", "enter")
    assert [line.split()[0] for line in robot.lines[1:4]] == ["Bob", "Cid", "Ann"]
    robot.press("home", "d", "y")
    assert "Bob" not in book.read_text()


def test_layout_renames_adds_and_removes(book):
    robot = opened(book).press("l", "down", "enter", "end").type(" or town")
    robot.press("ctrl+s", "c").type("Kind").press("down", "c", "ctrl+s")
    assert "needs some words" in robot.lines[22]
    robot.press("down").type("Friend, Family").press(
        "ctrl+s", "end", "d", "y", "ctrl+s"
    )
    file = CardFile.load(book)
    assert [c.name for c in file.columns] == ["Name", "City or town", "Kind"]
    assert file.columns[2].words == ["Friend", "Family"]
    assert file.cards[0] == {"Name": "Ann", "City or town": "Reno", "Kind": ""}


def test_a_reused_field_name_does_not_bring_back_old_answers(book):
    robot = opened(book).press("l", "down", "d", "y", "c").type("City")
    robot.press("ctrl+s", "ctrl+s")
    assert CardFile.load(book).cards[0]["City"] == ""


def test_opening_a_card_does_not_lose_what_a_field_cannot_show(book):
    form = [
        {"name": "Name", "kind": "Text", "choices": ""},
        {"name": "City", "kind": "Choice", "choices": "Ely, Elko"},
        {"name": "Paid", "kind": "Date", "choices": ""},
    ]
    book.with_suffix(".form.json").write_text(json.dumps(form))
    robot = opened(book).press("enter", "e", "end").type("a")
    robot.press("down", "down", *["backspace"] * 3).press("ctrl+s")
    assert CardFile.load(book).cards[0] == {"Name": "Anna", "City": "Reno", "Paid": ""}


def test_the_sample_and_its_letter(monkeypatch, private_home):
    opened_pages = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened_pages.append(url) or True)
    robot = Robot(build()).press("t")
    assert robot.lines[0].endswith("4 cards")
    robot.press("f").press("tab", "tab", "tab", "tab", "tab").type("nv").press("enter")
    robot.press("m", "enter")
    assert "Otto Dvořák" in robot.text
    assert "Missile Base 2" in robot.text
    robot.press("n")
    assert "Dear Ada," in robot.text
    robot.press("ctrl+e", "y")
    (page,) = private_home.rglob("*.html")
    html = page.read_text("utf-8")
    assert html.count('class="letter"') == 2
    assert "<strong>holiday letter</strong>" in html
    assert len(opened_pages) == 1


def test_a_letter_asking_for_unknown_fields_is_explained(book):
    (book.parent / "a.md").write_text("Dear {{nickname}}")
    robot = opened(book).press("m", "enter")
    assert robot.lines[22] == "No card has: nickname"


def test_create_a_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    robot = Robot(build()).press("c").type("Tapes").press("enter")
    assert robot.lines[0].startswith(" Card layout")
    assert CardFile.load(tmp_path / "Tapes.csv").cards == []
    robot = Robot(build())
    assert "Tapes" in robot.lines[1]


def test_columns_have_words():
    assert Column("x", "Choice", " a, ,b ").words == ["a", "b"]


def test_changes_by_others_are_noticed_after_our_own_save_too(book):
    file = CardFile.load(book)
    file.save()
    file.save()  # our own change is not someone else's
    book.write_text("Name\nSomebody else was here, writing\n")
    with pytest.raises(CardProblem, match="Another program"):
        file.save()


@pytest.mark.parametrize(
    ("rule", "fits"), [("<5", False), ("<=5", True), (">5", False), (">=5", True)]
)
def test_the_edge_of_a_comparison(rule, fits):
    assert matches(rule, "5") is fits


def test_line_ends_inside_a_card_are_kept_as_they_were(tmp_path):
    path = tmp_path / "x.csv"
    path.write_bytes(b'Name,Notes\r\nAnn,"one\r\ntwo\nthree"\r\n')
    CardFile.load(path).save()
    assert b'"one\r\ntwo\nthree"' in path.read_bytes()


def test_three_columns_of_one_name(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("A,A,A\n1,2,3\n")
    assert [c.name for c in CardFile.load(path).columns] == ["A", "A 2", "A 3"]


def test_only_lines_of_nothing_but_names_disappear():
    assert fill("Hi {{x}}\n{{x}}\n\nBye", {"x": ""}) == "Hi \n\nBye"


def test_people_named_nan_can_be_sorted(tmp_path):
    """Found by Hypothesis: "nan" is a number to Python, and cannot be compared."""
    path = tmp_path / "family.csv"
    path.write_text("Name\nZoe\nNan\nInfinity\nAnn\n")
    robot = opened(path).press("s", "enter")
    names = [line.strip() for line in robot.lines[1:5]]
    assert names == ["Ann", "Infinity", "Nan", "Zoe"]
    robot.press("f").type(">b").press("enter")
    assert robot.lines[0].endswith("3 of 4 found")
