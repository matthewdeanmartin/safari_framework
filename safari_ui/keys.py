"""Key presses, independent of pygame."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Key", "key_label"]

_LABELS = {
    "enter": "RETURN",
    "esc": "ESC",
    "backspace": "BACKSPACE",
    "delete": "DELETE",
    "tab": "TAB",
    "space": "SPACE",
}


@dataclass(frozen=True)
class Key:
    """One key press.

    ``name`` is what commands match: ``"a"``, ``"space"``, ``"enter"``, ``"up"``,
    ``"f2"``, ``"ctrl+s"``, ``"shift+left"``, ``"ctrl+shift+end"``. ``text`` is the
    character to insert, or ``""`` for keys that do not type anything.
    """

    name: str
    text: str = ""

    @classmethod
    def named(cls, name: str) -> Key:
        """Build a key from its name; single characters also carry their text."""
        if name in ("space", " "):
            return cls("space", " ")
        return cls(name, name if len(name) == 1 else "")

    def matches(self, name: str) -> bool:
        return self.name.lower() == name.lower()


def key_label(name: str) -> str:
    """How a key is written on screen: ``ctrl+s`` is ``^S``."""
    if name.startswith("ctrl+"):
        return "^" + key_label(name.removeprefix("ctrl+"))
    return _LABELS.get(name, name.upper())
