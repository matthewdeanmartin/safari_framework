import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from safari_apps.slides.app import build
from safari_apps.slides.deck import Slide, load, parse, problem, serialize, spoken
from safari_apps.slides.sheet import handout, pages, title, visible
from safari_ui.testing import Robot


def texts(slides):
    return [slide.text for slide in slides]


def seen(source):
    return [
        (line.paragraph.first + line.paragraph.text, line.step)
        for line in visible(source)
    ]


# -- the file ----------------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        "# A\n\n---\n\n# B\n\n----\n\n# B, below\n",
        "---\ntitle: Café\ntheme: x\n---\n\n# One\n\n---\n\n# Two\n",
        "---\ntitle: T\ntags:\n  - a\n  - b\n\nauthor: M\n---\n\n# One\n",
        "# One\n\n---\nlayout: title\n---\n# Two\n\n----\nlayout: x\n---\n# Three\n",
        "```\n---\n```\n\n---\n\n~~~python\n```\n---\n~~~\n",
        "# Open\n\n```\n---\nnever closed\n",
    ],
)
def test_a_deck_survives_a_save(source):
    header, slides = parse(source)
    assert serialize(header, slides) == source
    assert parse(serialize(header, slides)) == (header, slides)


def test_settings_with_a_list_are_not_a_slide():
    """The first --- was lost, and the settings became slide 1."""
    header, slides = parse("---\ntitle: T\ntags:\n  - a\n---\n# A\n")
    assert header == "---\ntitle: T\ntags:\n  - a\n---\n"
    assert texts(slides) == ["# A"]


def test_line_endings_and_bom_survive(tmp_path):
    path = tmp_path / "x.slidemd"
    path.write_bytes(b"\xef\xbb\xbf# A\r\n\r\n---\r\n\r\n# B\r\n")
    Robot(build(path)).press("m", "2", "enter", "ctrl+s")
    assert path.read_bytes() == b"\xef\xbb\xbf# B\r\n\r\n---\r\n\r\n# A\r\n"


def test_the_first_slide_may_have_settings():
    slides = [Slide("---\nlayout: title\n---\n# One"), Slide("# Two")]
    assert parse(serialize("", slides))[1] == slides


@given(st.lists(st.text("-#+ab: \n`~_", max_size=20), max_size=6), st.booleans())
def test_any_slides_that_are_accepted_survive(sources, below):
    slides = [
        Slide(text.strip("\n"), below and at > 0)
        for at, text in enumerate(t for t in sources if not problem(t.strip("\n")))
    ]
    assert parse(serialize("", slides))[1] == slides


@given(st.text("-#+ab: \n`~_", max_size=60))
def test_whatever_is_opened_is_stable(source):
    header, slides = parse(source)
    once = serialize(header, slides)
    assert parse(once)[1] == slides
    assert serialize(*parse(once)) == once


@pytest.mark.parametrize(
    ("text", "wrong"),
    [
        ("", "Write something"),
        ("A\n---\nB", "another slide"),
        ("```\nx", "Close the code"),
        ("class: starts at nine", "another slide"),
        ("# Fine\n\nclass: starts at nine", ""),
    ],
)
def test_what_cannot_be_one_slide(text, wrong):
    assert wrong in problem(text)
    assert bool(problem(text)) == bool(wrong)


def test_the_documentation_deck_of_the_older_suite():
    source = "__________\n## title: Example footer: Tour\n\n# Start\n__________\n## layout: center footer: End\n# Finish"
    header, slides = parse(source)
    assert [title(text) for text in texts(slides)] == ["Start", "Finish"]
    assert "footer: Tour" in serialize(header, slides)


# -- how it looks ------------------------------------------------------------


def test_code_stays_code():
    """A comment became a heading, + a point to reveal, and note: hid the rest."""
    code = "```python\n# smallest first\n+ 1\nif x:\n    **y**\nnote:\nend\n```\nAfter"
    assert seen(code) == [
        ("  # smallest first", 0),
        ("  + 1", 0),
        ("  if x:", 0),
        ("      **y**", 0),
        ("  note:", 0),
        ("  end", 0),
        ("After", 0),
    ]
    assert not any(line.heading for line in visible(code))
    assert spoken(code)[1] == ""


def test_markdown_loses_its_marks():
    line = visible("**Fast** and *stable*, see [the manual](https://example.com)")[0]
    assert line.paragraph.text == "Fast and stable, see the manual"
    assert line.paragraph.styles == ((0, 4, "bold"), (9, 15, "underline"))
    assert seen("- a\n  - b\n1. c\n<!-- d -->\n![e](e.png)\n[f]: g") == [
        ("•  a", 0),
        ("  •  b", 0),
        ("1. c", 0),
        ("[Image: e]", 0),
        ("[f]: g", 0),
    ]


def test_reveals_and_notes():
    source = "# Hello\n::: notes\nhidden\n:::\n+ first\n- last <!-- fragment -->\nNote:\nsecret"
    assert seen(source) == [("Hello", 0), ("•  first", 1), ("•  last", 2)]
    assert spoken(source)[1] == "hidden\nsecret"
    assert title("Note:\nprivate") == "Untitled"


def test_long_slides_get_pages():
    assert len(pages("x" * 800, 36, 20)) == 2
    assert pages("Note:\nonly", 36, 20) == [[]]


@given(st.text("-#+ab: \n`~_*[]()<!>|", max_size=80), st.integers(5, 60))
def test_any_slide_can_be_drawn(source, width):
    for page in pages(source, width, 20):
        assert len(page) <= 20
        for placed in page:
            assert placed.width >= 0


def test_the_handout_has_the_notes():
    page = handout(["# A\n\nNote:\nsmile", "# B\n<!-- fragment -->"], "talk")
    assert "smile" in page
    assert "fragment" not in page
    assert page.count('class="letter"') == 2


# -- the app -----------------------------------------------------------------


def test_write_and_reopen(tmp_path):
    robot = Robot(build(tmp_path)).press("f9", "c", "ctrl+s")
    assert "Write something" in robot.text
    robot.type("# Café\n\n+ Tea").press("ctrl+n").type("secret").press("ctrl+p")
    assert "secret" not in robot.text
    assert "Tea" not in robot.text
    robot.press("space")
    assert "Tea" in robot.text
    robot.press("esc", "ctrl+s", "c").type("Welcome").press("ctrl+s", "m", "9", "enter")
    assert "Choose 1" in robot.text
    robot.press("m", "1", "enter", "ctrl+s").type("talk").press("enter")
    path = tmp_path / "talk.slidemd"
    assert (
        path.read_text(encoding="utf-8")
        == "Welcome\n\n---\n\n# Café\n\n+ Tea\n\nNote:\nsecret\n"
    )
    robot.press("esc", "o", "enter", "v", "right", "n")
    assert "Tea" in robot.text
    assert "secret" not in robot.text
    robot.press("esc", "enter", "ctrl+n", "end").type("!").press("ctrl+s", "ctrl+s")
    assert "secret!" in path.read_text(encoding="utf-8")
    robot.press("d", "n", "d", "y")
    assert robot.lines[22] == "Deck changed. ^S saves it"
    robot.press("esc")
    assert "Lose unsaved" in robot.text
    robot.press("n", "a").press("enter")  # its own name needs no question
    assert path.read_text(encoding="utf-8") == "Welcome\n"


def test_the_show_has_the_whole_screen(tmp_path):
    robot = Robot(build(tmp_path)).press("t", "v")
    assert robot.lines[0] == ""
    assert robot.lines[23] == ""
    robot.press("end", "right")
    assert robot.lines[22].startswith("End of show")
    robot.press("left")
    assert "Follow their" in robot.text
    robot.press("s")
    assert "Point out the Little Dipper." in robot.text
    assert "Next: Your turn" in robot.text
    robot.press("esc", "home", "left", "s")
    assert "No notes" in robot.text
    robot.press("esc", "esc", "esc", "q")
    assert not robot.app.running


def test_a_document_is_opened_as_a_copy(tmp_path):
    path = tmp_path / "legacy.slides.md"
    path.write_text("x" * 800 + "\n---\n# Finish", encoding="utf-8")
    robot = Robot(build(path)).press("f9", "v")
    first = robot.text
    robot.press("space")
    assert robot.text != first
    robot.press("left", "f9", "space", "space")
    assert "Finish" in robot.text
    robot.press("esc", "ctrl+s").type("copy").press("enter")
    assert (tmp_path / "copy.slidemd").exists()
    assert "\n---\n# Finish" in path.read_text(encoding="utf-8")


def test_files_that_cannot_be_opened(tmp_path):
    path = tmp_path / "x.slidemd"
    path.write_bytes(b"\xff")
    assert "not UTF-8" in Robot(build(path)).lines[22]
    assert "Cannot open" in Robot(build(tmp_path / "none.slidemd")).lines[22]


def test_cancel_and_reject_breaks(tmp_path):
    robot = Robot(build(tmp_path)).press("c", "esc", "enter").type("A\n---\nB")
    assert "another slide" in robot.press("ctrl+s").text
    robot.press("ctrl+a").type("```").press("ctrl+s")
    assert "code block" in robot.text
    robot.press("esc", "y")
    assert "No slides" in robot.text


def test_a_failed_save_can_be_tried_again(tmp_path, monkeypatch):
    def full(path, data):
        raise OSError(28, "No space left on device")

    robot = Robot(build(tmp_path)).press("t")
    with monkeypatch.context() as patch:
        patch.setattr("safari_apps.slides.deck.write_safely", full)
        robot.press("a").type("talk").press("enter")
    assert robot.lines[22] == "Not saved: No space left on device"
    robot.press("a").type("talk").press("enter")
    assert len(load(tmp_path / "talk.slidemd").slides) == 3


def test_export_and_print(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url) or True)
    robot = Robot(build(tmp_path)).press("t", "ctrl+e", "enter")
    assert "Little Dipper" in (tmp_path / "talk.html").read_text(encoding="utf-8")
    robot.press("y")
    assert opened == [(tmp_path / "talk.html").as_uri()]


# -- after a crash -----------------------------------------------------------


def test_work_comes_back_after_a_crash(tmp_path, private_home):
    path = tmp_path / "talk.slidemd"
    path.write_text("# One\n\n----\n\n# Two\n")
    robot = Robot(build(path)).press("down", "enter", "ctrl+end").type(" and a half")
    robot.app.idle()
    # Nothing was closed: the power went. This is the next day.
    robot = Robot(build(tmp_path)).press("r")
    assert "talk.slidemd" in robot.lines[1]
    robot.press("enter")
    assert "Two and a half" in robot.text
    assert "*" in robot.lines[0]
    robot.press("ctrl+s")
    assert path.read_text() == "# One\n\n----\n\n# Two and a half\n"
    assert not list(private_home.rglob("*.json"))


def test_a_new_slide_is_in_the_copy_too(tmp_path, private_home):
    robot = Robot(build(tmp_path)).press("c").type("# Brand new")
    robot.app.idle()
    (copy,) = private_home.rglob("*.json")
    assert json.loads(copy.read_text())["slides"] == [["# Brand new", False]]
    robot.press("esc", "y", "esc")
    assert not copy.exists()


def test_damaged_copies_are_left_out(tmp_path, private_home):
    folder = private_home / "slides" / "recovery"
    folder.mkdir(parents=True)
    (folder / "a.json").write_text("[1")
    (folder / "b.json").write_text('{"slides": 5}')
    robot = Robot(build(tmp_path)).press("r")
    assert robot.lines[22] == "No unsaved work to recover"


def test_an_unchanged_deck_keeps_no_copy(tmp_path, private_home):
    Robot(build(tmp_path)).press("t", "enter").app.idle()
    assert not list(private_home.rglob("*.json"))
