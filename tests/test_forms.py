from datetime import date
from decimal import Decimal

import pytest

from safari_ui import (
    App,
    ChoiceField,
    DateField,
    Form,
    FormScreen,
    Heading,
    MaskedField,
    MemoField,
    MoneyField,
    NumberField,
    Reader,
    Screen,
    ShownField,
    TableForm,
    TagBox,
    TextField,
    YesNoField,
)
from safari_ui.mouse import Mouse
from safari_ui.testing import Robot


def opened(*items, columns=80, mask="", values=None):
    got = []
    app = App("T", Reader("Root", ""), columns=columns)
    app.open(FormScreen("F", items, values, mask), got.append)
    app.render()
    return Robot(app), got


def test_fill_in_and_save():
    robot, got = opened(
        TextField("name", required=True),
        NumberField("age", least=0),
        YesNoField("member"),
        ChoiceField("size", choices=["Small", "Medium", "Large"]),
        DateField("born"),
    )
    robot.type("Ann\n41\ny").press("enter", "l", "down").type("1979-11-1").press(
        "ctrl+s"
    )
    assert got == [
        {
            "name": "Ann",
            "age": 41,
            "member": True,
            "size": "Large",
            "born": date(1979, 11, 1),
        }
    ]


def test_problems_stop_the_save_and_select_the_field():
    robot, got = opened(TextField("name", required=True), NumberField("age", most=150))
    robot.press("down").type("200").press("ctrl+s")
    assert robot.lines[22] == "Name is needed"
    robot.type("x").press("ctrl+s")
    assert robot.lines[22] == "Age must be at most 150"
    assert got == []
    assert robot.lines[0].endswith("2 of 2")


def test_leaving_a_field_says_what_is_wrong_but_lets_you_go():
    robot, _ = opened(DateField("day"), TextField("x"))
    robot.type("1979-99").press("down")
    assert "must be a date" in robot.lines[22]
    assert robot.lines[0].endswith("2 of 2")


def test_changes_are_protected_until_saved():
    robot, _ = opened(TextField("a"))
    robot.type("x").press("esc")
    assert robot.lines[22] == "Lose unsaved changes?"
    robot.press("n").press("backspace", "esc")
    assert robot.lines[0].startswith(" Root")


@pytest.mark.parametrize(
    ("typed", "value", "problem"),
    [
        ("5551234567", "(555) 123-4567", ""),
        ("(555) 123-4567", "(555) 123-4567", ""),
        ("555", "(555", "must look like"),
        ("", "", ""),
    ],
)
def test_masked_field(typed, value, problem):
    robot, _ = opened(MaskedField("phone", mask="(###) ###-####"))
    robot.type(typed)
    field = robot.app.screen.form.field
    assert field.get() == value
    assert problem in field.problem()
    assert bool(problem) == bool(field.problem())


def test_money_is_exact():
    robot, got = opened(MoneyField("price"), MoneyField("tax"))
    robot.type("1,234.1\n.2").press("ctrl+s")
    assert got[0] == {"price": Decimal("1234.10"), "tax": Decimal("0.20")}
    assert MoneyField("x", value=Decimal("3.5")).edit.value == "3.50"
    assert "amount" in MoneyField("x", value="1.2.3").problem()


def test_numbers_refuse_letters():
    robot, _ = opened(NumberField("n"), NumberField("f", whole=False))
    robot.type("a4b2.\n1.5")
    assert robot.app.screen.form.values() == {"n": 42, "f": 1.5}


def test_computed_fields_follow_and_are_skipped():
    robot, got = opened(
        NumberField("count", value=2),
        ShownField("double", compute=lambda v: (v["count"] or 0) * 2),
        TextField("note"),
    )
    assert "Double  4" in robot.text
    robot.press("end").type("1")
    assert "Double  42" in robot.text
    robot.press("down").type("n").press("ctrl+s")
    assert got == [{"count": 21, "double": 42, "note": "n"}]


MASK = """
Name {name            }
City {city     } Zip {zip   }
"""


def mask_fields():
    return TextField("name"), TextField("city"), TextField("zip", limit=5)


def test_a_mask_places_the_fields():
    robot, _ = opened(
        *mask_fields(), mask=MASK, values={"city": "Reno", "zip": "89501"}
    )
    assert robot.lines[2] == " Name"
    assert robot.lines[3] == " City Reno        Zip 89501"
    form = robot.app.screen.form
    robot.press("down")
    assert form.field.name == "city"
    robot.press("tab")
    assert form.field.name == "zip"
    robot.press("up", "down")
    assert form.field.name == "city"
    robot.mouse(Mouse("press", 24, 3))
    assert form.field.name == "zip"


def test_a_mask_that_is_too_wide_becomes_a_list():
    wide = MASK.replace("{zip   }", "{zip                        }")
    robot, _ = opened(*mask_fields(), mask=wide, columns=40)
    assert [line.split()[0] for line in robot.lines[2:5]] == ["Name", "City", "Zip"]


def test_a_mask_must_match_the_fields():
    with pytest.raises(ValueError, match="slots"):
        Form(mask_fields(), mask="{name}")


def test_letters_pick_and_change():
    seen = []
    form = Form(
        [Heading("Sound"), YesNoField("beep"), ChoiceField("size", choices=["S", "L"])],
        changed=lambda field: seen.append((field.name, field.get())),
        letters=True,
    )

    class Settings(Screen):
        def draw(self, area):
            form.draw(area)

        def on_key(self, key):
            form.on_key(key)

    robot = Robot(App("T", Settings()))
    assert robot.lines[2].strip() == "A. Beep   No"
    robot.press("b", "a", "b")
    assert seen == [("size", "L"), ("beep", True), ("size", "S")]


def test_memo_field_opens_a_page():
    robot, got = opened(MemoField("notes"))
    robot.press("enter").type("one\ntwo").press("esc", "ctrl+s")
    assert got == [{"notes": "one\ntwo"}]


def test_choice_opens_a_list():
    robot, got = opened(ChoiceField("c", choices=["Red", "Green", "Blue"]))
    robot.press("enter", "end", "enter", "ctrl+s")
    assert got == [{"c": "Blue"}]


def test_a_long_form_scrolls():
    robot, _ = opened(*[TextField(f"field{n}") for n in range(40)])
    robot.press(*["down"] * 39)
    assert "Field39" in robot.text
    robot.press(*["up"] * 39)
    assert "Field0" in robot.lines[2]


def test_table_adds_rows_and_totals():
    table = TableForm(
        {
            "item": (12, lambda: TextField("item")),
            "cost": (9, lambda: MoneyField("cost")),
        },
        total="cost",
    )

    class Ledger(Screen):
        def draw(self, area):
            table.draw(area)

        def on_key(self, key):
            table.on_key(key)

    robot = Robot(App("T", Ledger()))
    robot.type("Tape").press("tab").type("4.50\nDisks").press("tab").type("20")
    assert table.values() == [
        {"item": "Tape", "cost": Decimal("4.50")},
        {"item": "Disks", "cost": Decimal("20.00")},
    ]
    assert robot.lines[21].split() == ["TOTAL", "24.50"]
    table.delete_row()
    table.delete_row()
    assert table.values() == []


def test_tagging():
    box = TagBox(["a", "b", "c"])

    class Tags(Screen):
        def draw(self, area):
            box.draw(area)

        def on_key(self, key):
            box.on_key(key)

    robot = Robot(App("T", Tags()))
    assert box.tagged == ["a"]
    robot.press("space", "down", "space")
    assert box.tagged == ["a", "c"]
    assert robot.lines[1:4] == ["* a", "  b", "* c"]


def test_questions_in_turn():
    got = []

    class Copy(Screen):
        title = "Copy"

        def go(self):
            self.ask_in_turn(["From?", "To?"], got.append)

    screen = Copy()
    robot = Robot(App("T", screen))
    screen.go()
    robot.type("a\nb\n")
    assert got == [["a", "b"]]
    screen.go()
    robot.type("a\n").press("esc")
    assert len(got) == 1
