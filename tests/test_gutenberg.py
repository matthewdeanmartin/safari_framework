"""Against saved answers; the tests never ask the real site."""

import io
import zipfile

import pytest

from safari_apps.reader import gutenberg
from safari_apps.reader.app import build
from safari_apps.reader.books import BookProblem
from safari_apps.reader.shop import bar
from safari_ui.testing import Robot

SHELF = """<ul><li class="booklink"><a class="link" href="/ebooks/84">
<span class="cell content"><span class="title">Frankenstein; or, The
 modern Prometheus</span><span class="subtitle">Mary Shelley</span>
<span class="extra">113381 downloads</span></span></a></li>
<li class="booklink"><a class="link" href="/ebooks/345"><span class="title">Dracula</span>
<span class="subtitle">Bram Stoker</span><span class="extra">73,047 downloads</span></a></li>
<li class="statusline"><a href="/ebooks/bookshelf/638?start_index=26">Next</a></li></ul>"""
TOP = """<h2 id="books-last1">Top</h2><ol><li><a href="/ebooks/11">Alice &amp; Co by the Sea
 by Lewis Carroll (7918)</a></li><li><a href="/ebooks/12">Beowulf (3)</a></li></ol>
<h2 id="authors-last1">Authors</h2><a href="/ebooks/13">No by No (1)</a>"""
BOOK = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Dracula</title>
<content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">
<p>Summary: A count: moves house.</p><p>Author: Stoker, Bram</p><p>Downloads: 73047</p>
</div></content>
<link type="application/epub+zip" href="https://www.gutenberg.org/ebooks/345.epub.noimages"/>
<link type="application/atom+xml" href="/ebooks/subject/9.opds" title="On Horror tales…"/>
</entry></feed>"""
FOUND = """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>https://www.gutenberg.org/ebooks/345.opds</id><title>Dracula</title>
<content type="text">Bram Stoker</content></entry>
<entry><id>https://www.gutenberg.org/ebooks/author/1.opds</id><title>x</title></entry></feed>"""


def epub():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr(
            "META-INF/container.xml",
            '<container xmlns="urn:x"><rootfiles><rootfile full-path="b.opf"/></rootfiles>'
            "</container>",
        )
        archive.writestr(
            "b.opf",
            '<package xmlns="urn:y"><metadata><title>Dracula</title></metadata><manifest>'
            '<item id="a" href="a.html" media-type="application/xhtml+xml"/></manifest>'
            '<spine><itemref idref="a"/></spine></package>',
        )
        archive.writestr("a.html", "<h1>I</h1><p>3 May. Bistritz.</p>")
    return out.getvalue()


@pytest.fixture(autouse=True)
def site(monkeypatch):
    asked = []

    def get(url, limit=0):
        asked.append(url)
        for part, answer in (
            ("scores/top", TOP),
            ("search.opds", FOUND),
            (".epub", epub()),
            ("345.opds", BOOK),
            ("sort_order=downloads", SHELF),
        ):
            if part in url:
                return answer if isinstance(answer, bytes) else answer.encode()
        raise AssertionError(url)

    monkeypatch.setattr(gutenberg, "_get", get)
    return asked


def test_category_with_download_counts(site):
    first, second = gutenberg.category(638).entries
    assert first.title == "Frankenstein; or, The modern Prometheus"
    assert (first.number, first.downloads) == (84, 113381)
    assert (second.author, second.downloads) == ("Bram Stoker", 73047)
    assert site == [
        "https://www.gutenberg.org/ebooks/bookshelf/638?sort_order=downloads"
    ]


def test_top_and_search():
    entries = gutenberg.top().entries
    assert [(e.title, e.author, e.downloads) for e in entries] == [
        ("Alice & Co by the Sea", "Lewis Carroll", 7918),
        ("Beowulf", "", 3),
    ]
    assert [e.number for e in gutenberg.search("a & b").entries] == [345]


def test_details():
    book = gutenberg.details(345)
    assert (book.downloads, book.summary) == (73047, "A count: moves house.")
    assert book.subjects == [(9, "Horror tales")]


def test_the_category_list_is_whole():
    numbers = [number for _, number, _ in gutenberg.CATEGORIES]
    assert len(numbers) == len(set(numbers)) > 70


def test_bars():
    assert [bar(part, 4) for part in (1, 0.5, 0.0, 0.28)] == ["████", "██", "▏", "█▏"]


def test_from_the_shelf_to_the_first_page():
    robot = Robot(build()).press("g", "down", "enter").wait()
    assert "113,381" in robot.lines[1]
    assert "█" in robot.lines[1]
    robot.press("down", "enter").wait()
    assert "Fetched 73,047 times" in robot.text
    robot.press("enter").wait().wait()
    assert "3 May. Bistritz." in robot.text
    robot = Robot(build())  # it stays on the shelf
    assert "Dracula" in robot.lines[1]


def test_like_this_and_find():
    robot = Robot(build()).press("g", "f").type("dracula").press("enter").wait()
    assert "Dracula" in robot.lines[1]
    robot.press("enter").wait().press("l", "enter").wait()
    assert robot.lines[0].startswith(" Horror tales")


def test_what_is_not_a_book_is_refused(monkeypatch, tmp_path):
    book = gutenberg.details(345)
    monkeypatch.setattr(gutenberg, "_get", lambda url, limit=0: b"<html>")
    with pytest.raises(BookProblem, match="not a book"):
        gutenberg.download(book, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_names_cannot_leave_the_folder(tmp_path):
    book = gutenberg.details(345)
    book.title = "../../etc: passwd?"
    assert gutenberg.download(book, tmp_path).parent == tmp_path
