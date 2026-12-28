"""F2, the OPTION key: settings shared by every Safari app. Changes count at once."""

from __future__ import annotations

from safari_ui.app import Screen
from safari_ui.forms import ChoiceField, Field, Form, Heading, YesNoField
from safari_ui.grid import Area
from safari_ui.keys import Key
from safari_ui.palette import PALETTES
from safari_ui.settings import SPLASHES, Settings
from safari_ui.splash import JINGLE

__all__ = ["OptionsScreen"]


class OptionsScreen(Screen):
    title = "Options"
    help_text = (
        "These options are shared by all Safari apps and are remembered. Press a letter, "
        "or use the arrows. There is nothing to save: every change counts at once."
    )

    def __init__(self, display: Settings) -> None:
        self.display = display
        columns = ["40", "80"]
        self.form = Form(
            [
                Heading("Screen"),
                ChoiceField("colors", choices=[p.name for p in PALETTES]),
                ChoiceField(
                    "columns", choices=columns, help="F9 changes this anywhere"
                ),
                YesNoField(
                    "fullscreen", "Full screen", help="F11 changes this anywhere"
                ),
                YesNoField(
                    "attract",
                    "Attract mode",
                    help="Dim and drift the colors after 8 quiet minutes",
                ),
                Heading(""),
                Heading("Starting an app"),
                ChoiceField("splash", "Splash screen", choices=list(SPLASHES)),
                Heading(""),
                Heading("Sound"),
                YesNoField("sound", "Sounds", help="Beeps, and a tune at the start"),
                YesNoField("click", "Key click", help="Needs sounds to be on"),
            ],
            changed=self._changed,
            letters=True,
        )
        self._fill()

    def _fill(self) -> None:
        shown = vars(self.display) | {"columns": str(self.display.columns)}
        self.form.fill(shown)

    def _changed(self, field: Field) -> None:
        value = field.get()
        setattr(
            self.display, field.name, int(value) if field.name == "columns" else value
        )
        if field.name == "sound":
            self.app.play(JINGLE)

    def hint(self) -> str:
        return self.form.field.help

    def draw(self, area: Area) -> None:
        self._fill()  # F9, F10 and F11 may have changed something meanwhile
        self.form.draw(area.sub(1, 1, area.width - 2, area.height - 1))

    def on_key(self, key: Key) -> None:
        if key.name != "enter":
            self.form.on_key(key)
        elif not self.form.field.open(self, self.form.note_change):
            self.form.move(1)
