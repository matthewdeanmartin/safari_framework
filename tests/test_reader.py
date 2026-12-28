import zipfile

import pytest

from safari_apps.reader.app import build
from safari_apps.reader.books import BookProblem, open_book
from safari_apps.reader.library import Library, Place
from safari_ui.testing import Robot

CONTAINER = (
    '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
    '<rootfile full-path="OPS/book.opf"/></rootfiles></container>'
)
PACKAGE = """<package xmlns="http://www.idpf.org/2007/opf">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:title>Star Raiders</dc:title><dc:creator>D. Neubauer</dc:creator></metadata>
<manifest>
<item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>
<item id="a" href="text/one%20a.xhtml" media-type="application/xhtml+xml"/>
<item id="b" href="text/two.xhtml" media-type="application/xhtml+xml"/>
<item id="c" href="text/three.xhtml" media-type="application/xhtml+xml"/>
</manifest>
<spine><itemref idref="a"/><itemref idref="b"/><itemref idref="c"/>
<itemref idref="gone"/></spine></package>"""
NAV = """<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body><nav epub:type="toc"><ol><li><a href="text/one%20a.xhtml#x">Launch</a></li>
<li><a href="text/three.xhtml">Dock</a></li></ol></nav></body></html>"""


def page(body):
    return f"<html><head><title>no</title></head><body>{body}</body></html>"


@pytest.fixture
def epub(tmp_path):
    def make(name="book.epub", **extra):
        path = tmp_path / name
        long = "".join(f"<p>Sector {n} is <b>clear</b>.</p>" for n in range(60))
        files = {
            "mimetype": "application/epub+zip",
            "META-INF/container.xml": CONTAINER,
            "OPS/book.opf": PACKAGE,
            "OPS/nav.xhtml": NAV,
            "OPS/text/one a.xhtml": page(f"<h1>One</h1>{long}"),
            "OPS/text/two.xhtml": page("<p>Still launching.</p>"),
            "OPS/text/three.xhtml": page("<p>The <i>Zylon</i> base.</p>"),
        }
        with zipfile.ZipFile(path, "w") as archive:
            for member, text in (files | extra).items():
                archive.writestr(member, text)
        return path

    return make


def test_epub(epub):
    book = open_book(epub())
    assert (book.title, book.author) == ("Star Raiders", "D. Neubauer")
    assert [chapter.title for chapter in book.chapters] == ["Launch", "Dock"]
    texts = [p.text for p in book.chapters[0].paragraphs]
    assert texts[0] == "One"
    assert "Still launching." in texts
    assert book.chapters[1].paragraphs[0].styles == ((4, 9, "underline"),)


def test_several_chapters_in_one_file(epub):
    nav = NAV.replace("text/three.xhtml", "text/one%20a.xhtml#s30")
    body = "".join(f"<p id='s{n}'>Sector {n}.</p>" for n in range(60))
    files = {
        "OPS/nav.xhtml": nav,
        "OPS/text/one a.xhtml": page(f"<h1 id='x'>1</h1>{body}"),
    }
    book = open_book(epub(**files))
    assert [chapter.title for chapter in book.chapters] == ["Launch", "Dock"]
    assert book.chapters[1].paragraphs[0].text == "Sector 30."
    assert book.chapters[1].paragraphs[-1].text == "The Zylon base."


def test_locked_books_are_refused_but_scrambled_fonts_are_fine(epub):
    def encryption(method):
        return (
            '<encryption xmlns:enc="http://www.w3.org/2001/04/xmlenc#">'
            f'<enc:EncryptionMethod Algorithm="{method}"/></encryption>'
        )

    name = "META-INF/encryption.xml"
    fonts = encryption("http://www.idpf.org/2008/embedding")
    assert open_book(epub(**{name: fonts})).chapters
    locked = encryption("http://www.w3.org/2001/04/xmlenc#aes128-cbc")
    with pytest.raises(BookProblem, match="copy protected"):
        open_book(epub(**{name: locked}))


def test_damaged_files_are_explained(tmp_path, epub):
    bad = tmp_path / "bad.epub"
    bad.write_bytes(b"PK nonsense")
    with pytest.raises(BookProblem, match="damaged"):
        open_book(bad)
    with pytest.raises(BookProblem, match="damaged"):
        open_book(epub(**{"OPS/book.opf": "<oops"}))
    with pytest.raises(BookProblem, match="Cannot open"):
        open_book(tmp_path / "none.epub")
    with pytest.raises(BookProblem, match="does not know"):
        empty = tmp_path / "x.pdf"
        empty.write_bytes(b"")
        open_book(empty)


def read_html(tmp_path, body):
    path = tmp_path / "x.html"
    path.write_text(body, encoding="utf-8")
    return open_book(path)


def test_html_layout(tmp_path):
    book = read_html(
        tmp_path,
        "<title>T &amp; U</title><script>no()</script><p>One\n  two <b>bold <i>both</i>"
        "</b></p><ul><li>a<li>b</ul><ol><li><p>c</p></li></ol><blockquote><p>q</p>"
        "</blockquote><pre>x\n  y</pre><img alt='a cat'><p>line<br>break 🎉",
    )
    assert book.title == "T & U"
    rows = [p.first + p.text for p in book.chapters[0].paragraphs if p.text]
    assert rows == [
        "One two bold both",
        "•  a",
        "•  b",
        "1. c",
        "    q",
        "    x",
        "      y",
        "[Image: a cat]",
        "line",
        "break :party popper:",
    ]
    first = book.chapters[0].paragraphs[0]
    assert set(first.styles) == {(8, 17, "bold"), (13, 17, "underline")}


def test_long_pages_are_cut_at_headings(tmp_path):
    book = read_html(tmp_path, "<p>intro<h2>A</h2><p>a<h3>x</h3><p>b<h2>B</h2><p>c")
    assert [chapter.title for chapter in book.chapters] == ["x", "A", "B"]


def test_plain_text_joins_wrapped_lines_and_finds_chapters(tmp_path):
    path = tmp_path / "old_book.txt"
    line = "This line was wrapped by hand at about sixty columns wide,"
    path.write_text(f"{line}\n{line}\nend.\n\nCHAPTER II\n\nRoses\nViolets\n")
    book = open_book(path)
    assert book.title == "old book"
    assert [chapter.title for chapter in book.chapters] == ["old book", "CHAPTER II"]
    assert book.chapters[0].paragraphs[0].text == f"{line} {line} end."
    assert [p.text for p in book.chapters[1].paragraphs][-2:] == ["Roses", "Violets"]


def opened(path):
    return Robot(build(path)).wait()


def test_turning_pages_visits_every_paragraph_once(epub):
    robot = opened(epub())
    seen = []
    for _ in range(50):
        seen += [line.strip() for line in robot.lines[1:22] if line.strip()]
        robot.press("space")
        if robot.lines[22] == "The end":
            break
    assert [s for s in seen if s.startswith("Sector")] == [
        f"Sector {n} is clear." for n in range(60)
    ]
    assert seen[-1] == "The Zylon base."
    for _ in range(50):
        robot.press("left")
    assert robot.lines[22] == "This is the first page"
    assert "One" in robot.lines[1]


def test_your_place_is_kept_across_restarts_and_widths(epub):
    path = epub()
    robot = opened(path).press("space", "space", "space")
    top = robot.lines[1].strip()
    robot.app.idle()  # and the power fails
    robot = Robot(build())
    assert "Star Raiders" in robot.lines[1]
    robot.press("f9", "enter").wait()
    assert top in robot.text
    robot.press("f9")
    assert robot.lines[1].strip() == top


def test_contents_bookmarks_and_find(epub):
    robot = opened(epub()).press("t", "down", "enter")
    assert "Zylon" in robot.text
    robot.press("b", "home", "p", "m", "enter")
    assert "Zylon" in robot.text
    robot.press("b")
    assert robot.lines[22] == "Bookmark removed"
    robot.press("t", "home", "enter", "f").type("sector 40").press("enter")
    assert "Sector 40" in robot.text
    robot.press("f", *["backspace"] * 9).type("zylon").press("enter")
    assert "Zylon" in robot.text
    robot.press("g")
    assert robot.lines[22].startswith("Not found")


def test_the_shelf_forgets_a_book_but_keeps_the_file(epub):
    path = epub()
    robot = opened(path).press("esc", "d", "y")
    assert "The shelf is empty." in robot.text
    assert path.exists()


def test_looking_in_a_folder(epub, tmp_path, monkeypatch):
    epub("found me.epub")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    robot = Robot(build()).press("l", "enter").wait()
    assert robot.lines[1] == "found me"
    robot.press("enter").wait()
    assert robot.lines[0].startswith(" Star Raiders")


def test_a_damaged_library_starts_empty(tmp_path):
    path = tmp_path / "library.json"
    for text in ("", "{}", '[{"path": 1}]'):
        path.write_text(text)
        assert Library(path).records == []


def test_a_place_beyond_the_end_is_put_right(epub):
    path = epub()
    robot = opened(path)
    robot.app.screen.record.place = Place(9, 9, 9)
    robot.press("esc", "enter").wait()
    assert robot.app.screen.place == Place(1)
