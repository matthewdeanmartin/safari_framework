"""Making other people's text readable with the characters we have.

For showing text, not for editing it: the result is not the original.
"""

from __future__ import annotations

import re
import unicodedata

from safari_ui.font import has_glyph

__all__ = ["plain"]

_SCRIPTS = {
    "CJK": "Chinese or Japanese",
    "HIRAGANA": "Japanese",
    "KATAKANA": "Japanese",
    "HANGUL": "Korean",
    "DEVANAGARI": "Hindi",
}
_EMOJI_NAMES = {"👍": "thumbs up", "👎": "thumbs down", "➡": "right arrow"}


def plain(text: str) -> str:
    """Replace what the font lacks.

    Emoji become their names, ``:party popper:``. Fancy letters become plain ones. A
    stretch in a script we cannot show becomes a note, ``[Korean text]``.
    """
    text = unicodedata.normalize("NFC", text)
    if all(char == "\n" or has_glyph(char) for char in text):
        return text
    out: list[str] = []
    for part in re.split(r"(\s+)", text):  # word by word, keeping the spaces
        out.append(_space(part) if part.isspace() else _word(part))
    return _merge("".join(out))


def _space(space: str) -> str:
    """Thin, wide and unbreakable spaces become ordinary ones."""
    for line_end in "\u2028\u2029":
        space = space.replace(line_end, "\n")
    return "".join(c if c == "\n" or has_glyph(c) else " " for c in space)


def _word(word: str) -> str:
    out: list[str] = []
    for char in word:
        new = char if has_glyph(char) else _replace(char)
        if new and out and (_is_name(new) or _is_name(out[-1])):
            sign = new[0] if not _is_name(new) else ""
            if new != out[-1] and (not sign or sign.isalnum()):
                out.append(" ")  # so that names do not run into words
            elif _is_name(new):
                out.append(" ")
        if new:
            out.append(new)
    return "".join(out)


def _is_name(text: str) -> bool:
    return len(text) > 2 and text[0] in ":[" and text[-1] in ":]"


def _replace(char: str) -> str:
    code, kind = ord(char), unicodedata.category(char)
    if kind in ("Mn", "Me", "Cf", "Cc") or 0x1F3FB <= code <= 0x1F3FF:
        return ""  # leftover accents, joiners, "show as emoji" signs, skin tones
    if 0x1F1E6 <= code <= 0x1F1FF:
        return chr(ord("A") + code - 0x1F1E6)  # a flag is a pair of letters
    simple = unicodedata.normalize("NFKC", char)
    if simple != char and all(has_glyph(c) for c in simple):
        return simple
    name = _EMOJI_NAMES.get(char) or unicodedata.name(char, "").lower()
    if kind[0] in "LN" or kind == "Mc":
        script = name.split(" ")[0].split("-")[0]
        known = _SCRIPTS.get(script.upper(), script.capitalize() or "Other")
        return f"[{known} text]"
    if kind[0] == "P":
        return "."
    return f":{name}:" if name else "�"


_FOREIGN = r"\[(?:[A-Z][a-z]+ or )?[A-Z][a-z]+ text\]"
_RUN = re.compile(rf"{_FOREIGN}(?:[\s.,!?]*{_FOREIGN})+")


def _merge(text: str) -> str:
    """One note for a whole foreign sentence, not one for each letter."""

    def once(match: re.Match[str]) -> str:
        notes = list(dict.fromkeys(re.findall(_FOREIGN, match[0])))
        if "[Japanese text]" in notes:  # Japanese uses Chinese characters as well
            notes = [n for n in notes if n != "[Chinese or Japanese text]"]
        return " ".join(notes)

    return _RUN.sub(once, text)
