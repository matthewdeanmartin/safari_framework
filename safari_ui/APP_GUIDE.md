# Writing a Safari app

This is for people and LLMs. Follow it and your app will fit in with the others.

## The machine

- A fixed screen: 80x24 or 40x24 characters. The user switches with F9 at any time.
- One paper color and one ink color, chosen by the user. Emphasis is **inverse video**.
- Keyboard first. The mouse works too, and you write nothing for it: lists, text, prompts and the
  key bar handle it themselves. Never add something that only a mouse can do.
- Text is ordinary Unicode, one cell per character. Characters missing from the font
  (emoji, Chinese, Japanese, Korean) show as an empty box.

Memory, speed, files and the network are a modern computer's. Use them freely.

## The frame

| Row | Owner | Holds |
|---|---|---|
| 0 | framework | title bar: `title` on the left, `status()` on the right |
| 1-21 | **your screen** | the body, passed to `draw(area)` |
| 22 | framework | messages (`say`) and questions (`ask`, `confirm`) |
| 23 | framework | key bar, written from your `@command`s |

F1, F2, ESC, F9, F10 and F11 belong to the framework. ESC always goes back. F1 help is
written for you from `help_text` and your commands.

## Start

```bash
make new-app NAME=recipes            # creates safari_apps/recipes
uv run safari-ui look safari_apps.recipes down enter               # see it as text
uv run safari-ui look safari_apps.recipes --columns 40 --png x.png # see it as pixels
uv run safari-ui look safari_apps.recipes --all                    # every sample, both widths
uv run safari-ui check safari_apps.recipes                         # house rules
uv run python -m safari_apps.recipes                               # use it
```

`look` really runs the app: keys that save or delete files do so.

## A whole app

```python
from pathlib import Path

from safari_ui import App, AppInfo, Area, Key, ListBox, Screen, command, run


class Shopping(Screen):
    title = "Shopping"
    help_text = "Keep a list. It is forgotten when you quit."

    def __init__(self) -> None:
        self.list = ListBox(["Eggs", "Floppy disks"])

    def draw(self, area: Area) -> None:
        self.list.draw(area)

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("a", "Add")
    def add(self) -> None:
        self.ask("Add what?", self.added)

    def added(self, item: str) -> None:
        self.list.items.append(item)
        self.say(f"Added {item}")

    @command("d", "Delete")
    def delete(self) -> None:
        if self.list.items:
            self.confirm("Delete this item?", self.deleted)

    def deleted(self) -> None:
        del self.list.items[self.list.index]
        self.list.set_items(self.list.items, self.list.index)


def build(path: Path | None = None) -> App:
    return App("Shopping", Shopping())


APP = AppInfo("Shopping", "Keep a list", build)


def main() -> None:
    run(build())
```

## What to use

**Whole screens.** Reach for these first.

| Need | Use |
|---|---|
| A list of things to do | `Menu(title, [Choice("C", "Create", self.create)])` |
| Choose one of many | `self.open(Picker(title, names), self.chosen)` |
| Choose a file | `self.open(FilePicker(folder, [".txt"]), self.load)`; people can walk to other folders |
| Ask where to save | `self.open(SaveAs("letter", ".md", own=self.path), self.write)`; it adds the suffix and asks before replacing |
| Show text | `self.open(Reader(title, text))` |
| Fill in a form | `self.open(FormScreen("Order", [TextField("name", required=True), ...]), self.ordered)`; the result is a dict |
| Edit text | subclass `EditorScreen`, add a `ctrl+s` command, clear `editor.modified` |

**On any screen.**

| Need | Use |
|---|---|
| Ask for a line of text | `self.ask("Name?", self.named)` |
| Ask with a few answers | `self.choose("Replace?", [Choice("Y", "Yes", self.yes), ...])` |
| Ask yes or no | `self.confirm("Delete it?", self.delete)` (runs only on yes) |
| Ask several things in turn | `self.ask_in_turn(["From?", "To?"], self.copy)` |
| Report a result or an error | `self.say("Saved")` |
| Open another screen | `self.open(screen, then)`; `then(result)` is skipped if the user backs out |
| Finish, returning something | `self.close(result)`; a result of `None` means backed out |
| Do something slow | `self.work("Fetching", job, then)`: `job()` runs in a thread and only returns a result; `then(result)` runs on the screen |
| Show text from the internet | `plain(text)`: names for emoji, notes for scripts the font lacks |
| Keep a recovery copy | `Recovery(folder)`: `keep(content)` in `idle()` (the user paused), `discard()` in `closed()` (they left on purpose); see below |
| Use the whole screen, to show and not to work | `frame = False`: no title, no key bar, 24 rows |
| Find a place for the app's own files | `data_folder("recipes")`, and `write_safely(path, data)` so that a power cut cannot leave half a file |
| Show a picture | override `picture()` and return a `Picture`: 160x96, four colors, `rainbow` for more |
| Move things | set `frames = 30` and override `tick(seconds)`; `self.app.held` has the keys that are down; in tests, `robot.play(2, "left")` |
| Make every dot yourself | return a `Canvas` from `picture()` |
| Hold a tone | `self.app.tone(voice, hertz, loudness)`, until told otherwise |
| Use ESC for something first | override `back()` and return True when it was yours |
| Beep | `self.app.play([(440, 100)])`, heard only if the user wants sounds |
| Leave without a question on ESC | `ask_to_quit = False`, when nothing can be lost |
| Lay out long text yourself | `lay_out(paragraphs, width)` gives `Row`s; Safari Reader builds its pages on it |
| Protect unsaved work | override `unsaved()`; the framework does the asking |

**Fields** for forms: `TextField`, `NumberField`, `MoneyField`, `DateField`, `MaskedField`,
`YesNoField`, `ChoiceField`, `MemoField`, and `ShownField` for what is worked out from the others. All
take `help`, `required` and `check`. `spec/DESIGN.md` says which kind of form suits what, and the
widget tour (`make run-widgets`, `safari_apps/widgets/app.py`) has an example of everything here.

**Parts**, for your own screens: `ListBox`, `TagBox`, `TextView`, `TextEdit`, `LineEdit`, `Form`,
`TableForm`. Each has
`draw(area)` and `on_key(key)`. `ListBox(items, row=f)` holds any objects; `f(item, width)` returns
the line to show, so columns adapt to the screen. `list.selected` is the chosen item or `None`.

An area you draw yourself can take the mouse with `area.mouse(handler)`; the handler gets a `Mouse`
and returns True to have RETURN pressed as well.

**Drawing**: `area.text(x, y, s, inverse=False)`, `area.center(y, s)`, `area.right(y, s)`,
`area.flip(x, y, width)`, `area.sub(x, y, w, h)`, `elide(s, width)` for text that may be too
long, `area.style(x, y, width, "bold")` for the words of documents, and `column(s, width)` to pad or shorten it to an exact width. Block graphics are ordinary characters: `█ ▄ ▀ ◢ ◣ ♥` and U+1FB00 onwards.

## Other people's work

An app that edits something can lose it. Three things are expected of every editor:

- **It comes back after a crash.** Keep a `Recovery` copy in `idle()`, discard it in `closed()` and after
  a save, and put `R  Recover unsaved work` in the first menu. `Recovery.labeled(folder, name)` gives the
  list to choose from. `safari_apps/slides/app.py` and `safari_apps/writer/app.py` show how.
- **A file survives being opened and saved.** Keep what you do not understand, and the line endings. Test
  it with awkward files: `parse` then `serialize` gives the same text.
- **A failed save loses nothing.** Say what went wrong, and leave the work unsaved so that it can be
  tried again.

If your screen hands its work to another one that writes the file, call its `^S` "Keep", not "Save", and
have the other say "Changed. ^S saves it".

## House rules

1. **Import only from `safari_ui`**, never from its submodules, pygame or another toolkit.
2. **Apps never import each other.** Shared things move into `safari_ui`.
3. **`draw` only draws.** Change state in commands and `on_key`.
4. **Everything works at 40 columns.** Use `area.width`; never assume 80.
5. **No boxes, panels, sidebars, toolbars, pop-ups or splash art.** One screen, one job. If it
   does not fit, open another screen.
6. **Every action is a `@command`** or a menu choice, so the user can find it. Use letters on
   lists and menus, `ctrl+` letters where the user types. Common keys: `^S` save, `^F` find,
   `^RETURN` send.
7. **Labels are one or two words.** Messages are one short sentence, without an exclamation mark.
8. **Ask before destroying anything.** Report failures with `say`; never let an expected
   error, such as a missing file, escape.
9. **Keep logic out of screens.** Files, parsing and sums go in their own module without
   `safari_ui`.
10. **Never freeze.** Anything that waits, such as the network, goes through `work`. In tests, call
    `robot.wait()`.
11. **No secrets in files.** Use the `keyring` package, or read environment variables. Never read
    `.env`.
12. **`app.py` has `build(path=None) -> App`, `main()` and `APP = AppInfo(...)`.** `build()` works
    without arguments and changes nothing. `path` is a file or folder to open.
13. **The first menu offers `F11  Full screen`** with `self.full_screen`, and `Q  Quit`.

`safari-ui check` tests rules 1, 2, 4 and 12, label length, and that shared keys keep their meaning.
It sees the first screen and whatever the optional `samples()` in `app.py` returns: a list of your
other screens, filled with invented data and touching no files or network. Write one. It also lets
you look at a deep screen directly: `safari-ui look safari_apps.recipes --sample 2`.

The reasons behind the rules, the full key table and worked examples are in `spec/DESIGN.md` of the
safari_framework repository.

## Being launched

Safari DOS lists every installed app that has an entry point, and runs it in the same window. Colors,
columns and the clipboard carry over, and quitting returns to DOS. You write nothing for this except:

```toml
[project.entry-points."safari.apps"]
recipes = "safari_apps.recipes.app:APP"
```

That entry point is the whole plugin system. It works for an app in any package, so to publish one:

- Name the package `safari-app-recipes`, give it the keyword `safari-app`, and depend on
  `safari-framework`. Name your import package after the app, not `safari_apps`.
- People install it next to Safari: `uv tool install safari-framework --with safari-app-recipes`.
- `safari-ui apps` lists what was found, and says why an app that is missing from DOS did not load.

An installed app is ordinary Python with all of the user's permissions. Say so in your README.

`AppInfo(..., art=ART)` gives the splash screen a small drawing: rows of the digits 1 to 3, about 16x10.
`AppInfo(name, summary, build, opens=(".rcp",))` also makes DOS open those files in your app. If your
app crashes, DOS stays up and the details go to `crash.txt`; `idle()` is called first, so keep
recovery copies there.

## Tests

```python
from safari_ui.testing import Robot


def test_add():
    robot = Robot(build()).press("a").type("Tea").press("enter")
    assert "Tea" in robot.text
```

`robot.lines[1]` is the first body row and `robot.lines[22]` the message line. Tests are the one
place that may import `safari_ui.testing`.
