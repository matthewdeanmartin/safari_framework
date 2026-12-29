"""Safari File: cards, finding them by form, and letters to everyone on them.

In the spirit of Synfile+ and the Home Filing Manager, on top of plain CSV files.
"""

from __future__ import annotations

import json
import sys
import webbrowser
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Any

from safari_apps.cards.cards import KINDS, Card, CardFile, CardProblem, Column, sort_key
from safari_apps.cards.labels import (
    FORMATS,
    Envelope,
    Sheet,
    address,
    guess_template,
    labels_page,
)
from safari_apps.cards.merge import fill, unknown_names
from safari_ui import (
    App,
    AppInfo,
    Area,
    Choice,
    ChoiceField,
    DateField,
    Field,
    FormScreen,
    Key,
    ListBox,
    MemoField,
    MoneyField,
    NumberField,
    Paragraph,
    Picker,
    Screen,
    TextField,
    TextView,
    YesNoField,
    column,
    command,
    data_folder,
    elide,
    html_page,
    preview,
    run,
    write_safely,
)

__all__ = ["APP", "build", "main", "samples"]

MEASURE = 66
SAMPLE_COLUMNS = [
    Column("First name"),
    Column("Last name"),
    Column("Street"),
    Column("Street 2"),
    Column("City"),
    Column("State"),
    Column("Zip"),
    Column("Group", "Choice", "Family, Friend, User group"),
    Column("Since", "Date"),
    Column("Holiday card", "Yes or no"),
    Column("Notes", "Notes"),
]
SAMPLE_ROWS = """\
Mary|Johnson|456 West Avenue||Phoenix|AZ|85001|User group|1983-04-02|Yes|Runs the BBS.
Otto|Dvořák|12 Player Lane|Missile Base 2|Reno|NV|89501|Friend|1985-11-20|Yes|
Ada|Okafor|9 Cartridge Road||Elko|NV|89801|User group|1986-01-15|No|Has a 1450XLD!
Sam|Lee|700 Joystick Court|Apt 4|Sunnyvale|CA|94086|Family|1979-11-01|Yes|
"""
SAMPLE_LETTER = """\
{{today}}

{{first name}} {{last name}}
{{street}}
{{street 2}}
{{city}}, {{state}} {{zip}}

Dear {{first name|friend}},

It is time for the **holiday letter**. This year the drive belt broke only once, and we wrote this in *Safari Writer*.

If you are ever near our town, bring a cartridge.

Yours,

The family
"""


def field_for(col: Column) -> Field:
    """The right way to ask for this kind of answer."""
    how: dict[str, Any] = {"name": col.name, "label": col.name}
    if col.kind == "Number":
        return NumberField(**how, whole=False, limit=20)
    if col.kind == "Money":
        return MoneyField(**how)
    if col.kind == "Date":
        return DateField(**how)
    if col.kind == "Yes or no":
        return YesNoField(**how)
    if col.kind == "Choice":
        return ChoiceField(**how, choices=["", *col.words])
    if col.kind == "Notes":
        return MemoField(**how)
    return TextField(**how)


def to_answer(col: Column, text: str) -> Any:
    return (
        text.strip().lower() in ("yes", "y", "true", "1")
        if col.kind == "Yes or no"
        else text
    )


def to_text(form_field: Field) -> str:
    """How an answer is written in the CSV file."""
    if isinstance(form_field, YesNoField):
        return "Yes" if form_field.get() else "No"
    value = form_field.get()
    if isinstance(form_field, NumberField) or (
        value is None and isinstance(form_field, TextField)
    ):
        return form_field.edit.value.strip()  # as typed: 7 stays 7, not 7.0
    return "" if value is None else str(value)


class EditCard(FormScreen):
    help_text = (
        "Fill in the card. ^S puts it in the file. RETURN opens notes and choices."
    )

    def __init__(self, file: CardFile, card: Card | None) -> None:
        self.file = file
        self.card = card
        old = (
            {c.name: to_answer(c, card[c.name]) for c in file.columns} if card else None
        )
        title = "Edit card" if card else "New card"
        super().__init__(title, [field_for(c) for c in file.columns], old)
        # What a field cannot show, such as a word that is not among the choices,
        # must not vanish just because the card was opened.
        self.shown = {f.name: to_text(f) for f in self.form.fields}

    def save(self, values: dict[str, Any]) -> str:
        now = {f.name: to_text(f) for f in self.form.fields}
        before = dict(self.card) if self.card is not None else None
        if before is not None and self.card is not None:
            changed = {k: v for k, v in now.items() if v != self.shown[k]}
            self.card.update(changed)
        else:
            self.file.cards.append(now)
        try:
            self.file.save()
        except CardProblem as problem:
            if before is not None and self.card is not None:
                self.card.update(before)
            else:
                self.file.cards.pop()
            return str(problem)
        return ""


class Query(FormScreen):
    """Query by form: the card itself is the question."""

    help_text = (
        "Fill in only what you are looking for. reno is anywhere in the answer, =reno is "
        "all of it, !reno is not in it. r*o has a wildcard. >100 and <2026-01-31 compare. "
        "= alone finds empty answers, and reno | elko finds either."
    )

    def __init__(self, columns: list[Column], old: Mapping[str, str]) -> None:
        hint = "Part of a word, or =all  !not  >more  <less  a|b  (F1 for more)"
        fields = [TextField(c.name, c.name, help=hint) for c in columns]
        super().__init__("Find cards", fields, old)

    def unsaved(self) -> bool:
        return False

    def bindings(self) -> list[Choice]:
        return [c for c in super().bindings() if c.key != "ctrl+s"]  # nothing to save

    @command("enter", "Search")
    def search(self) -> None:
        self.close(self.form.values())


def card_text(file: CardFile, card: Card) -> list[Paragraph]:
    width = min(max(len(c.name) for c in file.columns), 16)
    rows = []
    for col in file.columns:
        lines = card[col.name].split("\n")
        first = elide(col.name, width).rjust(width) + "  "
        for line in lines:
            rows.append(Paragraph(line, first=first, rest=" " * (width + 2)))
            first = " " * (width + 2)
    return rows


class CardScreen(Screen):
    help_text = "One card. N and P go through the cards that were found."

    def __init__(self, file: CardFile, cards: ListBox[Card]) -> None:
        self.file = file
        self.cards = cards
        self.show()

    def show(self) -> None:
        card = self.cards.items[self.cards.index]
        self.title = (
            " ".join(card[c.name] for c in self.file.columns[:2]).strip() or "Card"
        )
        self.view = TextView(card_text(self.file, card))

    def status(self) -> str:
        count = len(self.cards.items)
        return f"{self.cards.index + 1:0{len(str(count))}}/{count}"

    def draw(self, area: Area) -> None:
        self.view.draw(area.sub(1, 1, area.width - 2, area.height - 1))

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)

    def _move(self, by: int) -> None:
        index = self.cards.index + by
        if 0 <= index < len(self.cards.items):
            self.cards.index = index
            self.show()
        else:
            self.say("That is the last card" if by > 0 else "That is the first card")

    @command("n", "Next")
    def next(self) -> None:
        self._move(1)

    @command("p", "Previous")
    def previous(self) -> None:
        self._move(-1)

    @command("e", "Edit")
    def edit(self) -> None:
        card = self.cards.items[self.cards.index]
        self.open(EditCard(self.file, card), lambda _: self.show())


class CardIndex(Screen):
    help_text = (
        "All cards, one line each. F finds cards with a form like the card itself; A "
        "shows them all again. M writes a letter to every card in the list."
    )

    def __init__(self, file: CardFile) -> None:
        self.file = file
        self.title = file.path.stem
        self.wanted: dict[str, str] = {}
        self.list = ListBox[Card](row=self.row)
        self.refresh()

    def refresh(self, select: Card | None = None) -> None:
        cards = self.file.find(self.wanted)
        at = next(
            (i for i, card in enumerate(cards) if card is select), self.list.index
        )
        self.list.set_items(cards, at)

    def row(self, card: Card, width: int) -> str:
        """As many fields as fit, in equal columns."""
        shown = [c for c in self.file.columns if c.kind != "Notes"][
            : max(width // 19, 1)
        ]
        each = width // len(shown) if shown else width
        return "".join(column(card[c.name], each - 1) + " " for c in shown)

    def status(self) -> str:
        shown, count = len(self.list.items), len(self.file.cards)
        return f"{shown} of {count} found" if self.wanted else f"{count} cards"

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        elif self.wanted:
            area.text(0, 0, "No card fits. A shows them all.")
        else:
            area.text(0, 0, "No cards yet. C makes the first one.")

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Open")
    def read(self) -> None:
        if self.list.selected is not None:
            self.open(CardScreen(self.file, self.list))

    @command("c", "Create")
    def create(self) -> None:
        self.open(EditCard(self.file, None), lambda _: self._created())

    def _created(self) -> None:
        self.wanted = {}
        self.refresh(self.file.cards[-1])
        self.say("Card added")

    @command("f", "Find")
    def find(self) -> None:
        self.open(Query(self.file.columns, self.wanted), self._found)

    def _found(self, wanted: dict[str, str]) -> None:
        self.wanted = {name: rule for name, rule in wanted.items() if rule}
        self.list.index = 0
        self.refresh()
        self.say(f"{len(self.list.items)} found")

    @command("a", "All")
    def all(self) -> None:
        chosen = self.list.selected
        self.wanted = {}
        self.refresh(chosen)

    @command("m", "Merge")
    def merge(self) -> None:
        if not self.list.items:
            self.say("There are no cards to write to")
            return
        folder = self.file.path.parent
        letters = sorted([*folder.glob("*.md"), *folder.glob("*.txt")])
        if not letters:
            self.say("Put a letter in this folder first. Safari Writer can write it")
            return
        picker = Picker("Which letter?", letters, lambda p, w: elide(p.name, w))
        self.open(picker, self._merge)

    def _merge(self, path: Path) -> None:
        try:
            letter = path.read_text(encoding="utf-8-sig")
        except OSError, UnicodeDecodeError:
            self.say(f"{path.name} cannot be read")
            return
        names = [c.name for c in self.file.columns]
        if missing := unknown_names(letter, names):
            self.say(f"No card has: {', '.join(missing)}")
            return
        self.open(Letters(path, letter, list(self.list.items)))

    @command("p", "Print labels")
    def labels(self) -> None:
        if not self.list.items:
            self.say("There are no cards to make labels for")
            return
        names = [c.name for c in self.file.columns]
        self.open(LabelForm(names), self._labels)

    def _labels(self, values: dict[str, Any]) -> None:
        addresses = [address(values["lines"], card) for card in self.list.items]
        full = [words for words in addresses if words]
        if not full:
            self.say("None of these cards has an address")
            return
        self.open(Addresses(self.file.path, full, values))
        if missing := len(addresses) - len(full):
            self.say(f"Left out {missing} without an address")

    @command("s", "Sort")
    def sort(self) -> None:
        names = [c.name for c in self.file.columns]
        self.open(Picker("Sort by", names), self._sort)

    def _sort(self, name: str) -> None:
        chosen = self.list.selected
        old = list(self.file.cards)
        self.file.cards.sort(key=lambda card: sort_key(card[name]))
        self._save(f"Sorted by {name}", undo=lambda: self._put_back(old))
        self.refresh(chosen)

    def _put_back(self, cards: list[Card]) -> None:
        self.file.cards = cards

    def _save(self, done: str, undo: Callable[[], None]) -> None:
        try:
            self.file.save()
        except CardProblem as problem:
            undo()
            self.say(str(problem))
        else:
            self.say(done)

    @command("d", "Delete")
    def delete(self) -> None:
        if (card := self.list.selected) is not None:
            self.confirm("Delete this card?", partial(self._delete, card))

    def _delete(self, card: Card) -> None:
        old = list(self.file.cards)
        self.file.cards = [each for each in old if each is not card]
        self._save("Card deleted", undo=lambda: self._put_back(old))
        self.refresh()

    @command("l", "Layout")
    def layout(self) -> None:
        """Change which fields a card has."""
        self.open(Layout(self.file), lambda _: self.refresh())


def _label_memory() -> Path:
    return data_folder("cards") / "labels.json"


class LabelForm(FormScreen):
    help_text = (
        "Choose the paper and check the address lines, then press ^S to see the "
        "addresses. Names in double braces are fields of the card. The paper and your "
        "own address are remembered."
    )

    def __init__(self, names: list[str]) -> None:
        self.names = names

        def known(template: str) -> str:
            missing = unknown_names(template, names)
            return f"No card has: {', '.join(missing)}" if missing else ""

        super().__init__(
            "Labels and envelopes",
            [
                ChoiceField("paper", choices=list(FORMATS)),
                MemoField(
                    "lines",
                    "Address lines",
                    value=guess_template(names),
                    required=True,
                    check=known,
                ),
                NumberField(
                    "used",
                    "Labels used",
                    value=0,
                    least=0,
                    most=29,
                    help="How many labels of the first sheet are gone already",
                ),
                MemoField(
                    "sender", "Your address", help="For envelopes, at the top left"
                ),
            ],
        )
        try:
            kept = json.loads(_label_memory().read_text(encoding="utf-8"))
            self.form.fill({name: kept[name] for name in ("paper", "sender")})
        except OSError, ValueError, KeyError, TypeError:
            pass

    def unsaved(self) -> bool:
        return False

    def save(self, values: dict[str, Any]) -> str:
        kept = json.dumps({name: values[name] for name in ("paper", "sender")})
        try:
            _label_memory().parent.mkdir(parents=True, exist_ok=True)
            write_safely(_label_memory(), kept.encode("utf-8"))
        except OSError as error:
            return f"Your address was not kept: {error.strerror}"
        return ""


class Letters(Screen):
    help_text = (
        "The letter as each person will get it. N and P look at the others. ^E makes a "
        "page of all letters, one to a sheet, for your browser to print."
    )

    def __init__(self, path: Path, letter: str, cards: list[Card]) -> None:
        self.path = path
        self.letter = letter
        self.cards = cards
        self.index = 0
        self.title = f"Letters: {path.stem}"
        self.markdown = path.suffix.lower() == ".md"
        self.show()

    def filled(self, card: Card) -> str:
        return fill(self.letter, card, self.markdown)

    def show(self) -> None:
        text = self.filled(self.cards[self.index])
        page = preview(text, breaks=True) if self.markdown else text
        self.view = TextView(page, MEASURE)

    def status(self) -> str:
        return f"{self.index + 1}/{len(self.cards)}"

    def draw(self, area: Area) -> None:
        self.view.draw(area)

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)

    @command("n", "Next")
    def next(self) -> None:
        if self.index + 1 < len(self.cards):
            self.index += 1
            self.show()
        else:
            self.say("That is the last letter")

    @command("p", "Previous")
    def previous(self) -> None:
        if self.index:
            self.index -= 1
            self.show()
        else:
            self.say("That is the first letter")

    @command("ctrl+e", "Export HTML")
    def export(self) -> None:
        path = self.path.with_name(f"{self.path.stem} letters.html")
        if path.exists():
            self.confirm(f"Replace {path.name}?", partial(self._export, path))
        else:
            self._export(path)

    def _export(self, path: Path) -> None:
        texts = [self.filled(card) for card in self.cards]
        page = html_page(texts, self.path.stem, self.markdown, breaks=True)
        try:
            write_safely(path, page.encode("utf-8"))
        except OSError as error:
            self.say(f"Not exported: {error.strerror}")
            return
        self.confirm(
            f"{len(texts)} letters are ready. Open in the browser, to print?",
            lambda: self._browse(path),
        )

    def _browse(self, path: Path) -> None:
        if not webbrowser.open(path.resolve().as_uri()):
            self.say("No browser could be started")


class Addresses(Letters):
    help_text = (
        "The addresses, one at a time. ^E makes a page for your browser to print. Print "
        "it at 100% with no margins, on plain paper first, and hold that against the "
        "labels."
    )

    def __init__(
        self, path: Path, addresses: list[str], values: dict[str, Any]
    ) -> None:
        self.addresses = addresses
        self.values = values
        cards = [{"address": words} for words in addresses]
        super().__init__(path, "", cards)
        self.title = str(values["paper"])

    def filled(self, card: Card) -> str:
        return card["address"]

    @command("ctrl+e", "Export HTML")
    def export(self) -> None:
        form = FORMATS[self.values["paper"]]
        kind = "envelopes" if isinstance(form, Envelope) else "labels"
        path = self.path.with_name(f"{self.path.stem} {kind}.html")
        if path.exists():
            self.confirm(f"Replace {path.name}?", partial(self._export, path))
        else:
            self._export(path)

    def _export(self, path: Path) -> None:
        form = FORMATS[self.values["paper"]]
        used = (self.values["used"] or 0) if isinstance(form, Sheet) else 0
        page = labels_page(self.addresses, form, path.stem, used, self.values["sender"])
        try:
            write_safely(path, page.encode("utf-8"))
        except OSError as error:
            self.say(f"Not exported: {error.strerror}")
            return
        self.confirm(
            "Open in the browser? Print at 100%, no margins",
            partial(self._browse, path),
        )


class FieldForm(FormScreen):
    """What one field of the cards is like."""

    help_text = "Name the field and choose what kind of answer it takes."

    def __init__(self, col: Column, taken: list[str]) -> None:
        def free(name: str) -> str:
            low = [each.casefold() for each in taken]
            return "Another field has that name" if name.casefold() in low else ""

        super().__init__(
            "Field",
            [
                TextField("name", required=True, limit=30, check=free),
                ChoiceField("kind", choices=KINDS),
                TextField(
                    "choices", help="For a choice: the words, with commas between them"
                ),
            ],
            vars(col),
        )

    def save(self, values: dict[str, Any]) -> str:
        if values["kind"] == "Choice" and not values["choices"]:
            return "A choice needs some words to choose from"
        return ""


class Layout(Screen):
    title = "Card layout"
    help_text = (
        "The fields of every card, from top to bottom. ^S puts the new layout to use. "
        "Taking a field off removes its answers from every card."
    )

    def __init__(self, file: CardFile) -> None:
        self.file = file
        self.list = ListBox([Column(**vars(c)) for c in file.columns], row=self.row)
        self.old = {id(col): col.name for col in self.list.items}
        self.changed = False

    def row(self, col: Column, width: int) -> str:
        return f"{column(col.name, 24)} {elide(col.kind, width - 25)}"

    def unsaved(self) -> bool:
        return self.changed

    def draw(self, area: Area) -> None:
        self.list.draw(area)

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    def _edit(self, col: Column, done: Callable[[], None]) -> None:
        taken = [each.name for each in self.list.items if each is not col]

        def use(values: dict[str, Any]) -> None:
            col.name = values["name"]
            col.kind, col.choices = values["kind"], values["choices"]
            self.changed = True
            done()

        self.open(FieldForm(col, taken), use)

    @command("enter", "Change")
    def change(self) -> None:
        if self.list.selected:
            self._edit(self.list.selected, lambda: None)

    @command("c", "Create")
    def create(self) -> None:
        col = Column("")

        def add() -> None:
            at = self.list.index + 1
            self.list.set_items([*self.list.items[:at], col, *self.list.items[at:]], at)

        self._edit(col, add)

    @command("u", "Move up")
    def raise_(self) -> None:
        at = self.list.index
        if at:
            items = self.list.items
            items[at - 1], items[at] = items[at], items[at - 1]
            self.list.index = at - 1
            self.changed = True

    @command("d", "Take off")
    def remove(self) -> None:
        if len(self.list.items) == 1:
            self.say("A card needs at least one field")
        elif col := self.list.selected:
            self.confirm(
                f"Take off {col.name} and its answers?", partial(self._drop, col)
            )

    def _drop(self, col: Column) -> None:
        kept = [each for each in self.list.items if each is not col]
        self.list.set_items(kept, self.list.index)
        self.changed = True

    @command("ctrl+s", "Save")
    def save(self) -> None:
        file = self.file
        before = file.columns, file.cards
        renamed = {
            c.name: self.old[id(c)] for c in self.list.items if id(c) in self.old
        }
        for col in self.list.items:
            renamed.setdefault(col.name, "")  # a new field starts empty
        file.change_columns(self.list.items, renamed)
        try:
            file.save()
        except CardProblem as problem:
            file.columns, file.cards = before
            self.say(str(problem))
            return
        self.changed = False
        self.close(True)


class Files(Screen):
    title = "Safari File"
    help_text = (
        "The card files you have used, latest first. They are ordinary CSV files, which "
        "spreadsheets also read. T makes a small address book and a letter to try."
    )

    def __init__(self, recent: Path) -> None:
        self.recent = recent
        try:
            paths = [Path(str(p)) for p in json.loads(recent.read_text("utf-8"))]
        except OSError, ValueError, TypeError:
            paths = []
        self.list = ListBox(paths, row=self.row)

    def row(self, path: Path, width: int) -> str:
        return f"{column(path.stem, 26)} {elide(str(path.parent), width - 27)}"

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        else:
            area.text(1, 1, "No card files yet.")
            area.text(1, 3, "C creates one, O opens a CSV file,")
            area.text(1, 4, "and T makes a sample to try.")

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    def _remember(self, paths: list[Path]) -> None:
        self.list.set_items(paths)
        try:
            self.recent.parent.mkdir(parents=True, exist_ok=True)
            write_safely(self.recent, json.dumps([str(p) for p in paths]).encode())
        except OSError as error:
            self.say(f"The list was not kept: {error.strerror}")

    def load(self, path: Path) -> None:
        path = path.resolve()
        try:
            file = CardFile.load(path)
        except CardProblem as problem:
            self.say(str(problem))
            return
        self._remember([path, *(p for p in self.list.items if p != path)])
        self.open(CardIndex(file))

    @command("enter", "Open")
    def enter(self) -> None:
        if self.list.selected:
            self.load(self.list.selected)

    @command("o", "Other file")
    def other(self) -> None:
        self.ask("Which CSV file?", self._named)

    def _named(self, name: str) -> None:
        if name.strip():
            self.load(Path(name.strip().strip('"')).expanduser())

    @command("c", "Create")
    def create(self) -> None:
        self.ask("Name of the new file?", self._create)

    def _create(self, name: str) -> None:
        if not name.strip():
            return
        path = Path(name.strip()).expanduser()
        path = path if path.suffix.lower() == ".csv" else Path(f"{path}.csv")
        try:
            CardFile.create(path, [Column("Name"), Column("Notes", "Notes")])
        except CardProblem as problem:
            self.say(str(problem))
            return
        self.load(path)
        if isinstance(self.app.screen, CardIndex):
            self.app.screen.layout()
            self.say("Now add the fields a card should have")

    @command("t", "Try sample")
    def sample(self) -> None:
        folder = self.recent.parent / "sample"
        path, letter = folder / "Address book.csv", folder / "Holiday letter.md"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if not letter.exists():
                write_safely(letter, SAMPLE_LETTER.encode("utf-8"))
            if not path.exists():
                CardFile(path, SAMPLE_COLUMNS, sample_cards()).save()
        except (OSError, CardProblem) as error:
            self.say(f"The sample was not made: {error}")
            return
        self.load(path)

    @command("d", "Take off")
    def forget(self) -> None:
        """Only the list forgets. The file stays."""
        if path := self.list.selected:
            self._remember([p for p in self.list.items if p != path])

    @command("q", "Quit")
    def leave(self) -> None:
        self.app.quit()


def sample_cards() -> list[Card]:
    names = [c.name for c in SAMPLE_COLUMNS]
    rows = [line.split("|") for line in SAMPLE_ROWS.splitlines()]
    return [dict(zip(names, row, strict=True)) for row in rows]


def samples() -> list[Screen]:
    file = CardFile(Path("Address book.csv"), SAMPLE_COLUMNS, sample_cards())
    index = CardIndex(file)
    return [
        index,
        CardScreen(file, index.list),
        EditCard(file, file.cards[1]),
        Query(file.columns, {"State": "NV"}),
        Letters(Path("Holiday letter.md"), SAMPLE_LETTER, file.cards),
        Layout(file),
        LabelForm([c.name for c in SAMPLE_COLUMNS]),
        Addresses(
            file.path, ["Mary Johnson\n456 West Avenue"], {"paper": "Envelope, DL"}
        ),
        FieldForm(SAMPLE_COLUMNS[7], []),
    ]


def build(path: Path | None = None) -> App:
    files = Files(data_folder("cards") / "recent.json")
    app = App("Safari File", files)
    if path and path.is_file():
        files.load(path)
    return app


ART = """
..11111111111...
.1.........11...
11111111111.11..
1.........1.1.1.
1.222222..1.1.1.
1.........1.1.1.
1.2222222.1.1.1.
1.2222....1.1.1.
1.........1.11..
11111111111.....
"""

APP = AppInfo("Safari File", "Cards and mail merge", build, (".csv",), ART)


def main() -> None:
    run(APP.start(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
