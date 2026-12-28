from safari_apps.writer.render import headings, html_page, preview


def rows(text):
    return [p.first + p.text for p in preview(text)]


def test_preview_layout():
    text = "# Title\nOne\ntwo\n\n1. a\n2. b\n   - c\n\n> quote\n\n```\n**raw**\n```\n\n---\nend"
    assert rows(text) == [
        "Title",
        "",
        "One two",
        "",
        "1. a",
        "2. b",
        "   •  c",
        "",
        "    quote",
        "",
        "    **raw**",
        "",
        "* * *",
        "",
        "end",
    ]


def test_preview_styles_and_links():
    first, *_ = preview("a **b** *c* [d](http://x.y) <http://z.z>")
    assert first.text == "a b c d [1] http://z.z"
    assert first.styles == ((2, 3, "bold"), (4, 5, "underline"))
    assert rows("[d](http://x.y)")[-1] == "[1] http://x.y"


def test_preview_tables_images_and_breaks():
    assert rows("| a | long |\n|--|--|\n| wide | b |") == ["a     long", "wide  b"]
    assert rows("![a cat](c.png)") == ["[Image: a cat]"]
    assert rows("**a  \nb**") == ["a", "b"]
    assert [p.styles for p in preview("**a  \nb**")] == [((0, 1, "bold"),)] * 2


def test_preview_survives_odd_documents():
    for text in ("", "-", "- ", ">", "> - > x", "|a|\n|-|", "***", "[]()", "1. \n\n\n"):
        preview(text)


def test_headings_ignore_code():
    text = "# One *x*\n\n```\n# no\n```\n\n## Two"
    assert [(h.level, h.text, h.row) for h in headings(text)] == [
        (1, "One x", 0),
        (2, "Two", 6),
    ]


def test_html_cannot_run_anything():
    page = html_page(
        "<script>alert(1)</script> [x](javascript:alert(1)) **b**", "<b>&", True
    )
    assert "<script" not in page
    assert 'href="javascript' not in page
    assert "<strong>b</strong>" in page
    assert "<title>&lt;b&gt;&amp;</title>" in page
    assert "default-src 'none'" in page


def test_plain_text_stays_plain():
    assert "**a** &lt;b&gt;</pre>" in html_page("**a** <b>", "t", markdown=False)
