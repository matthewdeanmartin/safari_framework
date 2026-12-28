"""What the user chose with F9, F10 and F11. Shared by every Safari app."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from safari_ui.folders import data_folder
from safari_ui.palette import PALETTES, Palette

__all__ = ["SPLASHES", "Settings"]

SPLASHES = ("Pictures", "Text", "Off")


@dataclass
class Settings:
    columns: int = 80
    colors: str = PALETTES[0].name
    fullscreen: bool = False
    attract: bool = True
    """Dim and shift the colors when nobody has been here for a while."""
    splash: str = SPLASHES[0]
    sound: bool = False
    click: bool = False

    @property
    def palette(self) -> Palette:
        return next(p for p in PALETTES if p.name == self.colors)

    @classmethod
    def load(cls) -> Settings | None:
        """The saved settings, or None if there are none or they make no sense."""
        try:
            text = (data_folder("shared") / "settings.json").read_text(encoding="utf-8")
            found = cls(**json.loads(text))
        except OSError, ValueError, TypeError:
            return None
        names = [palette.name for palette in PALETTES]
        if found.columns not in (40, 80) or found.colors not in names:
            return None
        if found.splash not in SPLASHES:
            found.splash = SPLASHES[0]
        return found

    def save(self) -> None:
        folder = data_folder("shared")
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "settings.json"
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
