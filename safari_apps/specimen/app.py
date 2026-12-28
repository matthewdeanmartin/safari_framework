"""Specimen: judge the font, inverse video and block graphics by eye."""

from __future__ import annotations

from pathlib import Path

from safari_ui import App, AppInfo, Area, Key, Screen, TextView, command, run

__all__ = ["APP", "build", "main"]

PROSE = """\
The quick brown fox jumps over the lazy dog. 0123456789 0O 1lI| 5S 8B

"Curly" quotes: “Yes,” she said — ‘perhaps’ – and left…
Accents: façade, naïve, Zürich, señor, smørrebrød, Łódź, Dvořák
Greek: Ελληνικά    Cyrillic: Привет, мир    Money: $ £ € ¥
Arrows: ← ↑ → ↓    Math: ± × ÷ ≤ ≥ ≠ ∞    Not in the font: 漢字

In 1979 a home computer showed you 24 lines of 40 characters and a cursor. There \
was no room for toolbars, so there were none. The document was the screen.

if (x[i] != y{j}) { return ~a & b | c ^ d; }  # code sample
"""

BLOCKS = """\
Blocks     ▖ ▗ ▘ ▙ ▚ ▛ ▜ ▝ ▞ ▟ ▀ ▄ ▌ ▐ █
Bars       ▁ ▂ ▃ ▄ ▅ ▆ ▇ █ ▏ ▎ ▍ ▌ ▋ ▊ ▉
Shades     ░░░░ ▒▒▒▒ ▓▓▓▓ ████
Corners    ◢◣ ◥◤    Lines ╱╲ ╳ ┼ ─ │
Suits      ♠ ♥ ♦ ♣  Rounds ● ○ ◆ ◇
Sextants   🬀 🬁 🬂 🬃 🬄 🬅 🬆 🬇 🬈 🬉 🬊 🬋

   ◢██◣  ◢██◣      ▁▂▃▄▅▆▇█▇▆▅▄▃▂▁
   ████  ████
   ◥████████◤
     ◥████◤
       ◥◤
"""


class Specimen(Screen):
    title = "Specimen"
    help_text = "Press F9 for the 40 column face and F10 for other colors."

    def __init__(self) -> None:
        self.inverse = False
        self.pages = {"Text": PROSE, "Graphics": BLOCKS}
        self.page = "Text"
        self.view = TextView(PROSE)

    def status(self) -> str:
        return self.page

    def draw(self, area: Area) -> None:
        self.view.draw(area)
        if self.inverse:
            for y in range(area.height):
                area.flip(0, y, area.width)

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)

    @command("p", "Page")
    def next_page(self) -> None:
        self.page = "Graphics" if self.page == "Text" else "Text"
        self.view = TextView(self.pages[self.page])

    @command("i", "Inverse")
    def flip(self) -> None:
        self.inverse = not self.inverse


def build(path: Path | None = None) -> App:
    return App("Specimen", Specimen())


ART = """
......1111......
.....111111.....
....111..111....
...111....111...
..111......111..
..111222222111..
..111222222111..
..111......111..
..111......111..
..333333333333..
"""

APP = AppInfo("Specimen", "Look at the letters", build, art=ART)


def main() -> None:
    run(APP.start())
