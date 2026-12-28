"""Mail merge: a letter with ``{{first name}}`` in it, and a card to fill it in from."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from safari_apps.cards.cards import today

__all__ = ["fill", "unknown_names"]

_SLOT = re.compile(r"\{\{\s*([^{}|]+?)\s*(?:\|([^{}]*))?\}\}")
_MARKS = re.compile(r"([\\`*_\[\]<>#|~])")


def _plain(name: str) -> str:
    """``First_Name`` and ``first name`` are the same field."""
    return re.sub(r"[\W_]+", "", name).casefold()


def unknown_names(letter: str, names: Sequence[str]) -> list[str]:
    """What the letter asks for that no card has."""
    known = {_plain(name) for name in names} | {"today"}
    asked = dict.fromkeys(match[1] for match in _SLOT.finditer(letter))
    return [name for name in asked if _plain(name) not in known]


def fill(letter: str, card: Mapping[str, str], markdown: bool = True) -> str:
    """The letter for one card.

    ``{{title|Friend}}`` falls back to Friend. A line that held only names, all of them
    empty, disappears: no gap where the second line of an address would be.
    """
    answers = {_plain(name): value.strip() for name, value in card.items()}
    answers.setdefault("today", today())

    def answer(match: re.Match[str]) -> str:
        value = answers.get(_plain(match[1]), "") or (match[2] or "").strip()
        return _MARKS.sub(r"\\\1", value) if markdown else value

    lines = []
    for line in letter.split("\n"):
        filled = _SLOT.sub(answer, line)
        only_names = _SLOT.search(line) and not re.search(r"\w", _SLOT.sub("", line))
        if only_names and not re.search(r"\w", filled):
            continue
        lines.append(filled)
    return "\n".join(lines)
