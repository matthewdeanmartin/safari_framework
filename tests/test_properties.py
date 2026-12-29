"""Rules that must hold for any input at all. Hypothesis looks for one that breaks them."""

import csv
import io
import tempfile
from pathlib import Path

from hypothesis import example, given, settings
from hypothesis import strategies as st

from safari_apps.cards.cards import CardFile, matches, sort_key
from safari_apps.cards.labels import address
from safari_apps.cards.merge import fill
from safari_apps.fed.posts import letters_used, read_html
from safari_apps.reader.books import _read_html, _read_text
from safari_apps.writer.files import Document, load, save
from safari_apps.writer.markdown import line_format, toggle
from safari_ui import MaskedField, Paragraph, html_page, lay_out, plain, preview
from safari_ui.font import has_glyph
from safari_ui.parts import wrap

line = st.text(st.characters(exclude_characters="\r\n", exclude_categories=["Cs"]))
marked = st.text(st.sampled_from("ab *_`#-[]()>!~\\1."), max_size=60)
prose = st.text(st.sampled_from("ab  \n*_`#-[]()>|~1.<&"), max_size=200)
anything = st.text(st.characters(exclude_categories=["Cs"]), max_size=200)


@given(line, st.integers(1, 90))
def test_wrapping_loses_nothing_and_fits(text, width):
    starts = wrap(text, width)
    ends = (*starts[1:], len(text))
    rows = [text[a:b] for a, b in zip(starts, ends, strict=True)]
    assert "".join(rows) == text
    assert all(len(row) <= width for row in rows)
    assert len(rows[-1]) < width  # room for the cursor


@given(st.lists(line, max_size=8), st.integers(5, 80))
def test_laid_out_rows_cover_every_paragraph(texts, width):
    rows = lay_out([Paragraph(t, first="- ", rest="  ") for t in texts], width)
    for number, text in enumerate(texts):
        assert (
            "".join(text[r.start : r.end] for r in rows if r.number == number) == text
        )


@given(anything)
@example("\u202f")
def test_plain_text_can_always_be_shown(text):
    shown = plain(text)
    assert all(char in "\n�" or has_glyph(char) for char in shown)


@given(marked)
def test_markdown_marks_stay_inside_the_line(text):
    found = line_format(text)
    for start, end, *_ in (*found.marks, *found.hidden, *found.styles):
        assert 0 <= start <= end <= len(text)


@given(marked, st.data(), st.sampled_from(["*", "**"]))
def test_formatting_only_adds_or_takes_away_stars(text, data, mark):
    start = data.draw(st.integers(0, len(text)))
    end = data.draw(st.integers(start, len(text)))
    new, first, last = toggle(text, start, end, mark)
    assert new.replace("*", "") == text.replace("*", "")
    assert abs(len(new) - len(text)) == 2 * len(mark)
    assert 0 <= first <= last <= len(new)


@given(prose)
def test_any_document_can_be_previewed_and_exported(text):
    preview(text)
    page = html_page(text, text)
    assert "<script" not in page.lower()


@given(anything, st.sampled_from(["\n", "\r\n"]), st.booleans())
def test_saving_and_opening_gives_the_same_text(text, newline, bom):
    text = text.replace("\r", "").removeprefix("\ufeff")
    if "\n" not in text:
        newline = "\n"  # with no line ends there is nothing to remember
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "x.md"
        save(Document(path, text, newline, bom))
        assert load(path) == Document(path, text, newline, bom)


cell = st.text(
    st.characters(exclude_characters="\0\r", exclude_categories=["Cs"]), max_size=20
)


@settings(deadline=None)
@given(st.lists(st.lists(cell, min_size=3, max_size=3), min_size=1, max_size=6))
def test_cards_survive_saving(rows):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "x.csv"
        out = io.StringIO(newline="")
        csv.writer(out).writerows([["a", "b", "c"], *rows])
        path.write_bytes(out.getvalue().encode("utf-8"))
        file = CardFile.load(path)
        kept = [r for r in rows if any(c.strip() for c in r)]
        assert [list(card.values()) for card in file.cards] == kept
        file.save()
        assert CardFile.load(path).cards == file.cards


@given(line, line)
@example("", "NaN")
def test_searching_and_sorting_never_fail(rule, text):
    matches(rule, text)
    assert matches(f"={text}", text) or "|" in text
    assert sort_key(text) == sort_key(text)


@given(anything, st.dictionaries(st.sampled_from(["name", "city"]), line))
def test_merging_never_fails(letter, card):
    fill(letter + "{{name}} {{city|x}}", card)
    assert "\n\n" not in address("{{name}}\n{{city}}", card)


@given(st.text(st.sampled_from("<>/=\"' abpliubr1&;!-\n"), max_size=300))
def test_any_html_can_be_read(html):
    read_html(html)
    for paragraph in _read_html(html).paragraphs:
        assert "\n" not in paragraph.text
        for start, end, _ in paragraph.styles:
            assert 0 <= start <= end <= len(paragraph.text)


@given(anything)
@example("0\u2028")
def test_any_text_can_be_a_book(text):
    book = _read_text(text, "t")
    assert all("\n" not in p.text for c in book.chapters for p in c.paragraphs)


@given(line)
def test_counting_letters_is_never_negative(text):
    assert 0 <= letters_used(text)


@given(st.text(st.sampled_from("0123456789()- ab"), max_size=20))
def test_a_masked_answer_always_fits_the_mask_or_says_why(typed):
    field = MaskedField("phone", mask="(###) ###-####")
    shaped = field._shape(typed)
    assert field._shape(shaped) == shaped
    assert len(shaped) <= len(field.mask)
