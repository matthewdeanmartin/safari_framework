import pytest

from safari_apps.writer.markdown import alphabetize, count_words, line_format, toggle


def shown(line):
    """The line with marks in <> and without its hidden parts."""
    found = line_format(line)
    marked = {i for a, b in found.marks for i in range(a, b)}
    hidden = {i for a, b in found.hidden for i in range(a, b)}
    marks = "".join(c for i, c in enumerate(line) if i in marked)
    return marks, "".join(c for i, c in enumerate(line) if i not in hidden)


@pytest.mark.parametrize(
    ("line", "marks", "clean"),
    [
        ("plain words", "", "plain words"),
        ("## Title", "##", "Title"),
        ("a **b** *c* d", "******", "a b c d"),
        ("**bold *both***", "******", "bold both"),
        ("_low_ snake_case_name", "__", "low snake_case_name"),
        ("- item *x*", "-**", "- item x"),
        ("12. item", "12.", "12. item"),
        ("> quote", ">", "> quote"),
        ("---", "---", "---"),
        ("`a * b * c`", "``", "`a * b * c`"),
        ("see [the *docs*](http://x.y)", "[**]()", "see [the docs]"),
        (r"2 \* 3 \* 4", "", r"2 \* 3 \* 4"),
        ("2 * 3 * 4", "", "2 * 3 * 4"),
        ("#hashtag", "", "#hashtag"),
        ("~~gone~~", "~~~~", "~~gone~~"),
        ("", "", ""),
    ],
)
def test_marks_and_hidden_marks(line, marks, clean):
    assert shown(line) == (marks, clean)


def test_styles():
    assert line_format("a **b** *c*").styles == ((4, 5, "bold"), (9, 10, "underline"))


@pytest.mark.parametrize("mark", ["*", "**"])
def test_toggle_twice_changes_nothing(mark):
    line, start, end = toggle("one two three", 4, 7, mark)
    assert line == f"one {mark}two{mark} three"
    assert line[start:end] == "two"
    assert toggle(line, start, end, mark) == ("one two three", 4, 7)


def test_bold_and_italic_combine():
    line, start, end = toggle("x **two** y", 4, 7, "*")
    assert line == "x ***two*** y"
    assert toggle(line, start, end, "**")[0] == "x *two* y"


def test_toggle_leaves_outer_spaces_outside():
    assert toggle("one two three", 3, 8, "**")[0] == "one **two** three"


def test_count_and_alphabetize():
    assert count_words("# A title\n\n- one, two\n- three\n---") == 5
    assert alphabetize(["pear", "Éclair", "apple", "Date"]) == [
        "apple",
        "Date",
        "Éclair",
        "pear",
    ]
