"""Widget tour: every part and ready-made screen in the framework, one after another.

^N goes to the next, ESC goes back. Each page is also an example to copy from.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

from safari_ui import (
    App,
    AppInfo,
    Area,
    Choice,
    ChoiceField,
    DateField,
    EditorScreen,
    FilePicker,
    Form,
    FormScreen,
    Heading,
    Key,
    LineEdit,
    LineFormat,
    ListBox,
    MaskedField,
    MemoField,
    Menu,
    MoneyField,
    NumberField,
    Paragraph,
    Picker,
    Picture,
    SaveAs,
    Screen,
    ShownField,
    TableForm,
    TagBox,
    TextField,
    TextView,
    YesNoField,
    column,
    command,
    lay_out,
    plain,
    preview,
    run,
)

__all__ = ["APP", "build", "main", "samples"]


class Stop(Screen):
    """What every page of the tour shares: its number, and the way to the next."""

    about = ""
    help_text = "^N goes on to the next page of the tour, and ESC goes back."

    def status(self) -> str:
        return f"{PAGES.index(type(self)) + 1}/{len(PAGES)}"

    def hint(self) -> str:
        return self.about

    @command("ctrl+n", "Next")
    def go_on(self) -> None:
        at = PAGES.index(type(self)) + 1
        if at < len(PAGES):
            self.open(PAGES[at]())
        else:
            self.say("That was the last one. ESC goes back")


class PartStop(Stop):
    """A page that shows one part, with the rest of the screen left alone."""

    part: ListBox[str] | LineEdit | TextView | Form | TableForm

    def draw(self, area: Area) -> None:
        self.part.draw(area.sub(2, 1, area.width - 4, area.height - 1))

    def on_key(self, key: Key) -> None:
        self.part.on_key(key)


class Letters(Stop):
    title = "Letters: normal, inverse, bold, underline"
    about = "area.text, center, right, flip and style"

    def draw(self, area: Area) -> None:
        area.text(2, 1, "Normal text at the left")
        area.right(2, "and at the right")
        area.center(3, "and in the middle")
        area.text(2, 5, "Inverse is for selections and keys", inverse=True)
        area.text(2, 7, "Bold and underline are for documents")
        area.style(2, 7, 4, "bold")
        area.style(11, 7, 9, "underline")
        area.text(2, 9, "Graphics:  ▖▗▘▝ ◢◣◥◤ ♠♥♦♣")
        area.text(2, 11, "▁▂▃▄▅▆▇█▇▆▅▄▃▂▁")
        area.text(2, 13, plain("Emoji have names: 🎉"))


class Lists(PartStop):
    title = "ListBox"
    about = "Arrows, page keys, wheel and mouse all work"

    def __init__(self) -> None:
        self.part = ListBox([f"Item number {n}" for n in range(1, 61)])


class Columns(PartStop):
    title = "ListBox with columns"
    about = "row= makes the line, so it adapts to the width: try F9"

    def __init__(self) -> None:
        self.part = ListBox(
            ["Star Raiders|1979|9", "Miner 2049er|1982|8", "M.U.L.E.|1983|10"],
            row=self.row,
        )

    @staticmethod
    def row(item: str, width: int) -> str:
        name, year, stars = item.split("|")
        return f"{column(name, width - 18)} {year}  {'★' * int(stars):<10}"


class Tags(Stop):
    title = "TagBox"
    about = "SPACE marks items, to do something with all of them"

    def __init__(self) -> None:
        names = ["README.TXT", "REPORT.DAT", "ADDRESS.DAT", "CONFIG.SYS", "BACKUP.BAK"]
        self.list = TagBox(names)

    def draw(self, area: Area) -> None:
        self.list.draw(area.sub(2, 1, 30, 10))
        area.text(2, 12, f"{self.list.tag_count} files selected")

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)


class MenuStop(Stop, Menu):
    title = "Menu"
    about = "A letter picks, and so do the arrows and RETURN"

    def __init__(self) -> None:
        Menu.__init__(
            self,
            "Menu",
            [
                Choice("C", "Create file", partial(self.picked, "Create")),
                Choice("E", "Edit file", partial(self.picked, "Edit")),
                Choice("V", "Verify spelling", partial(self.picked, "Verify")),
            ],
            intro="The first screen of most apps",
        )

    def picked(self, what: str) -> None:
        self.say(f"You picked {what}")


class PickerStop(Stop):
    title = "Picker"
    about = "A screen that returns what was chosen"
    chosen = "nothing yet"

    def draw(self, area: Area) -> None:
        area.text(2, 1, "RETURN opens a picker.")
        area.text(2, 3, f"Chosen: {self.chosen}")
        area.text(2, 5, "O opens a FilePicker, and S a SaveAs.")

    @command("s", "Save as")
    def pick_name(self) -> None:
        self.open(SaveAs("letter", ".md"), lambda path: self.picked(path.name))

    @command("o", "File")
    def pick_file(self) -> None:
        self.open(FilePicker(Path.cwd()), lambda path: self.picked(path.name))

    @command("enter", "Pick")
    def pick(self) -> None:
        colors = ["Red", "Orange", "Yellow", "Green", "Blue", "Violet"]
        self.open(Picker("Pick a color", colors), self.picked)

    def picked(self, color: str) -> None:
        self.chosen = color


class Questions(Stop):
    title = "Questions"
    about = "They use this line, so you still see what they are about"
    answer = ""

    def draw(self, area: Area) -> None:
        for y, line in enumerate(
            (
                "A  ask for a line of text",
                "C  confirm: yes or no",
                "R  choose: a few answers",
                "S  several in turn, as DOS did",
                "",
                self.answer,
            ),
            start=1,
        ):
            area.text(2, y, line)

    def got(self, answer: object) -> None:
        self.answer = f"Answer: {answer}"

    @command("a", "Ask")
    def ask_one(self) -> None:
        self.ask("Your name?", self.got, "Nolan")

    @command("c", "Confirm")
    def ask_yes_no(self) -> None:
        self.confirm("Format the disk?", lambda: self.got("yes, but we will not"))

    @command("r", "Retry")
    def ask_choice(self) -> None:
        self.choose(
            "Drive not ready.",
            [
                Choice("R", "Retry", lambda: self.got("retry")),
                Choice("A", "Abort", lambda: self.got("abort")),
            ],
        )

    @command("s", "Sequence")
    def ask_several(self) -> None:
        self.ask_in_turn(["Copy from?", "Copy to?"], self.got)


class Lines(PartStop):
    title = "LineEdit"
    about = "One line of text"

    def __init__(self) -> None:
        self.part = LineEdit("Change me")


class Reading(PartStop):
    title = "TextView and Paragraph"
    about = "Wrapped text with styles, hanging indents and a comfortable width"

    def __init__(self) -> None:
        words = "The document filled the screen, because there was no room for more. "
        self.part = TextView(
            [
                Paragraph("A heading", ((0, 9, "bold"),)),
                Paragraph(),
                Paragraph(words * 3),
                Paragraph(),
                Paragraph(words * 2, first="•  ", rest="   "),
                Paragraph(words * 2, first="•  ", rest="   "),
            ],
            measure=50,
        )


class Rows(Stop):
    title = "lay_out and Row"
    about = "For screens that arrange long text themselves: here, two columns"

    def draw(self, area: Area) -> None:
        width = (area.width - 6) // 2
        text = "Newspaper columns were the pride of every word processor. " * 9
        rows = lay_out([Paragraph(text)], width)
        half = area.height - 2
        for at, row in enumerate(rows[: half * 2]):
            across, down = divmod(at, half)
            row.draw(area.sub(2 + across * (width + 2), 1, width, half), down)


class Editing(Stop, EditorScreen):
    title = "EditorScreen"
    about = "Wrapping, selection, undo, find and replace come with it"

    def __init__(self) -> None:
        EditorScreen.__init__(
            self,
            "EditorScreen",
            "Select with SHIFT. !Marks! can be drawn in inverse.\n",
        )
        self.editor.formatter = self.marks

    @staticmethod
    def marks(line: str) -> LineFormat:
        return LineFormat(
            tuple((at, at + 1) for at, char in enumerate(line) if char == "!")
        )

    def unsaved(self) -> bool:
        return False


class Fields(PartStop):
    title = "Form: the kinds of field"
    about = "TAB and arrows move; RETURN opens choices and notes"

    def __init__(self) -> None:
        self.part = Form(
            [
                Heading("Typing"),
                TextField("name", value="Ann Tari"),
                NumberField("quantity", value=3),
                MoneyField("price", value=39.95),
                DateField("ordered"),
                MaskedField("phone", mask="(###) ###-####"),
                Heading(""),
                Heading("Choosing"),
                YesNoField("in_stock", value=True),
                ChoiceField("media", choices=["Cassette", "Diskette", "Cartridge"]),
                MemoField("notes", value="RETURN opens a page for these"),
                Heading(""),
                Heading("Worked out"),
                ShownField("total", compute=self.total),
            ]
        )

    @staticmethod
    def total(values: dict[str, object]) -> str:
        quantity, price = values["quantity"], values["price"]
        if isinstance(quantity, int) and price is not None:
            return f"${quantity * float(str(price)):.2f}"
        return "?"

    def hint(self) -> str:
        return self.part.field.help if isinstance(self.part, Form) else ""

    def on_key(self, key: Key) -> None:
        form = self.part
        if isinstance(form, Form) and key.name == "enter":
            if not form.field.open(self, form.note_change):
                form.move(1)
        else:
            super().on_key(key)


MASK = """
            NEW CUSTOMER

Name   {name                       }
Street {street                     }
City   {city          } State {state}
Zip    {zip    }

Terms  {terms         }
"""


class MaskStop(Stop, FormScreen):
    title = "Form drawn as a mask"
    about = "The layout is a picture made of text. ^S checks and saves"

    def __init__(self) -> None:
        FormScreen.__init__(
            self,
            "Form drawn as a mask",
            [
                TextField("name", required=True),
                TextField("street"),
                TextField("city"),
                TextField("state", limit=2),
                MaskedField("zip", mask="#####"),
                ChoiceField("terms", choices=["Cash", "Check", "Barter"]),
            ],
            mask=MASK,
        )

    def hint(self) -> str:
        return self.about

    def unsaved(self) -> bool:
        return False

    def save(self, values: dict[str, object]) -> str:
        return f"It would be saved now: {values['name']}"  # a sentence keeps us here


class Parameters(PartStop):
    title = "Form with letters"
    about = "For settings: a letter picks and changes. F2 is made this way"

    def __init__(self) -> None:
        self.part = Form(
            [
                ChoiceField("baud", "Baud rate", choices=["300", "1200", "2400"]),
                ChoiceField("parity", choices=["None", "Even", "Odd"]),
                ChoiceField("duplex", choices=["Full", "Half"]),
                YesNoField("echo"),
                YesNoField("feeds", "Line feeds", value=True),
            ],
            letters=True,
        )


class Table(PartStop):
    title = "TableForm"
    about = "TAB goes across, RETURN down; the last row makes another"

    def __init__(self) -> None:
        self.part = TableForm(
            {
                "date": (11, partial(DateField, "date")),
                "for": (18, partial(TextField, "for")),
                "amount": (11, partial(MoneyField, "amount")),
            },
            [
                {"date": "2026-12-01", "for": "Blank disks", "amount": 24.95},
                {"date": "2026-12-04", "for": "Joystick", "amount": 9.99},
                {"date": "2026-12-11", "for": "ANALOG, one year", "amount": 28},
            ],
            total="amount",
        )


class Waiting(Stop):
    title = "Work in the background"
    about = "W starts a slow job. The screen stays alive: try F10 meanwhile"
    done = 0

    def draw(self, area: Area) -> None:
        area.text(2, 1, f"Jobs finished: {self.done}")
        area.text(2, 3, "Working..." if self.busy else "Nothing to do.")

    @command("w", "Work")
    def start(self) -> None:
        self.work("Loading from cassette", partial(time.sleep, 2), self.finished)

    @command("f", "Fail")
    def fail(self) -> None:
        def job() -> None:
            time.sleep(0.5)
            raise RuntimeError("I/O error 143: checksum")

        self.work("Loading from cassette", job, self.finished)

    def finished(self, _: None) -> None:
        self.done += 1
        self.say("Done")


class Pictures(Stop):
    title = "Picture"
    about = "160x96 fat pixels, four colors. P shows one, any key returns"

    def draw(self, area: Area) -> None:
        area.text(2, 1, "P shows a picture.")
        area.text(2, 3, "Splash screens are made this way.")

    @command("p", "Picture")
    def show(self) -> None:
        self.open(Painting())


class Painting(Screen):
    title = "A picture"
    help_text = "Any key goes back."

    def __init__(self) -> None:
        sky, land, sun = (20, 20, 70), (30, 110, 60), (255, 210, 90)
        self.scene = Picture((sky, land, sun, (240, 240, 240)))
        for y in range(96):
            for x in range(160):
                if (x - 110) ** 2 + (y - 36) ** 2 < 20**2:
                    self.scene.plot(x, y, 2)
        self.scene.box(0, 66, 160, 30, 1)
        self.scene.rainbow(2)
        self.scene.text(8, 74, "FOUR COLORS", 3)

    def picture(self) -> Picture:
        return self.scene

    def on_key(self, key: Key) -> None:
        self.close()


class Sounds(Stop):
    title = "Sound"
    about = "Only heard if sounds are on: F2, then F"

    def draw(self, area: Area) -> None:
        area.text(2, 1, "1 to 8 play a scale.")
        area.text(2, 3, "Sounds are " + ("on." if self.app.display.sound else "off."))

    def on_key(self, key: Key) -> None:
        scale = (262, 294, 330, 349, 392, 440, 494, 523)
        if key.text in "12345678" and key.text:
            self.app.play([(scale[int(key.text) - 1], 180)])


class Documents(PartStop):
    title = "Markdown preview"
    about = "preview() makes paragraphs, and html_page() a page to print"

    def __init__(self) -> None:
        self.part = TextView(
            preview(
                "# Markdown\n\n**Bold**, *italic* and [links](https://example.com).\n\n"
                "1. Numbered\n2. Lists\n\n> A quote\n\n| Year | Machine |\n|--|--|\n"
                "| 1979 | Atari 800 |\n| 1983 | 800XL |"
            )
        )


PAGES: list[Callable[[], Stop]] = [
    Letters,
    Lists,
    Columns,
    Tags,
    MenuStop,
    PickerStop,
    Questions,
    Lines,
    Reading,
    Rows,
    Editing,
    Fields,
    MaskStop,
    Parameters,
    Table,
    Waiting,
    Pictures,
    Sounds,
    Documents,
]


class Tour(Menu):
    help_text = (
        "Every widget in the framework. N starts at the first; L lists them all."
    )

    def __init__(self) -> None:
        super().__init__(
            "Widget tour",
            [
                Choice("N", "Next, next, next", lambda: self.open(PAGES[0]())),
                Choice("L", "List of pages", self.contents),
                Choice("F11", "Full screen", self.full_screen),
                Choice("Q", "Quit", self.leave),
            ],
        )

    def contents(self) -> None:
        pages = [make() for make in PAGES]
        picker = Picker("Pages", pages, lambda page, width: column(page.title, width))
        self.open(picker, self.open)

    def leave(self) -> None:
        self.app.quit()


def samples() -> list[Screen]:
    return [*(make() for make in PAGES), Painting()]


def build(path: Path | None = None) -> App:
    return App("Widget Tour", Tour())


ART = """
1111111111111111
1..............1
1.22.111111111.1
1..............1
1.22.111111....1
1..............1
1.22.11111111..1
1..............1
1.....3333.333.1
1111111111111111
"""

APP = AppInfo("Widget Tour", "See every widget", build, art=ART)


def main() -> None:
    run(APP.start())
