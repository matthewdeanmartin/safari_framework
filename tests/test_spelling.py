import pytest

from safari_apps.writer import app as writer
from safari_apps.writer.spelling import Speller, make_speller, next_unknown
from safari_ui.testing import Robot

KNOWN = {"the", "cat", "sat", "naive", "don't", "see", "and"}


@pytest.fixture
def speller(tmp_path):
    return Speller(
        lambda word: word.lower() in KNOWN, lambda _: ["the", "don't"], tmp_path / "own"
    )


def unknown(text, speller, markdown=True):
    lines, at, found = text.split("\n"), (0, 0), []
    while word := next_unknown(lines, at, speller, markdown):
        found.append(word.text)
        at = (word.row, word.end)
    return found


def test_what_counts_as_a_word(speller):
    assert unknown("The cat zat. Don’t! naïve NASA cat's", speller) == ["zat"]
    text = "see http://blah.zz me@blah.zz @blah #blah x86 snake_case C:/blah/blah.txt"
    assert unknown(text, speller) == []


def test_markdown_code_and_addresses_are_skipped(speller):
    text = "`blah` [cat](blah)\n```\nblah\n```\nblib"
    assert unknown(text, speller) == ["blib"]
    assert unknown("`blah`", speller, markdown=False) == ["blah"]


def test_accepting_and_learning(speller, tmp_path):
    speller.accept("Zat")
    assert speller.knows("zat")
    speller.learn("Blib’s")
    again = Speller(lambda _: False, lambda _: [], tmp_path / "own")
    assert again.knows("blib's")
    assert not again.knows("zat")


def test_curly_apostrophes_are_kept_in_guesses(speller):
    assert speller.suggest("dont’s") == ["the", "don’t"]


def session(monkeypatch, speller, text):
    monkeypatch.setattr(writer, "make_speller", lambda _: speller)
    robot = Robot(writer.build()).press("c")
    robot.app.screen.editor.insert(text)
    return robot.press("f7")


def test_a_walk_through_the_document(monkeypatch, speller):
    robot = session(monkeypatch, speller, "teh cat zat\nzat teh blib")
    assert robot.lines[22] == "teh?  1 the  2 don't"
    robot.press("1")  # take the first guess
    assert robot.lines[22].startswith("zat?")
    robot.press("a")  # accept both
    assert robot.lines[22].startswith("teh?")
    robot.press("c", *["backspace"] * 3).type("and").press("enter")
    assert robot.lines[22].startswith("blib?")
    robot.press("s")
    assert robot.lines[22] == "Spelling checked. Words changed: 2"
    assert robot.app.screen.editor.text == "the cat zat\nzat and blib"


def test_the_word_is_shown_selected_and_esc_stops(monkeypatch, speller):
    robot = session(monkeypatch, speller, "the zat cat")
    assert robot.app.screens[1].editor.selected() == "zat"
    robot.press("esc")
    assert robot.app.screen.editor.text == "the zat cat"


def test_no_dictionary(monkeypatch):
    robot = session(monkeypatch, None, "x")
    assert "No spelling dictionary" in robot.lines[22]


def test_the_real_dictionary(tmp_path):
    real = make_speller(tmp_path / "own")
    if real is None:
        pytest.skip("Enchant or its dictionaries are not installed")
    assert unknown("This is teh naïve cat’s café.", real) == ["teh"]
    assert "the" in real.suggest("teh")
