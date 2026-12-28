"""Finding words the dictionary does not know. No UI here."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

__all__ = ["Speller", "Word", "make_speller", "next_unknown"]

_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_FENCE = re.compile(r"\s{0,3}(```+|~~~+)")
_NOT_WORDS = re.compile(
    r"\w+://\S+|www\.\S+"  # addresses
    r"|\S+@\S+"  # mail, and Mastodon names
    r"|[@#]\w+"  # mentions and hashtags
    r"|\w*[\d_]\w*"  # part numbers and code names
    r"|\S*\w[/\\]\S*\.\w+\S*"  # file paths
)
_NOT_MARKDOWN_WORDS = re.compile(r"(`+).+?\1|(?<=\])\([^)\s]*\)|<[^>\s][^>]*>")


@dataclass(frozen=True)
class Word:
    text: str
    row: int
    start: int
    end: int


class Speller:
    """A dictionary, plus the user's own words and the ones accepted for now."""

    def __init__(
        self,
        check: Callable[[str], bool],
        suggest: Callable[[str], Sequence[str]],
        personal: Path,
    ) -> None:
        self._check = check
        self._suggest = suggest
        self._personal = personal
        self._known: set[str] = set()
        self._seen: dict[str, bool] = {}
        try:
            words = personal.read_text(encoding="utf-8").split()
        except OSError, UnicodeDecodeError:
            words = []
        self._known.update(word.casefold() for word in words)

    def knows(self, word: str) -> bool:
        if word not in self._seen:
            self._seen[word] = self._look_up(word.replace("’", "'"))
        return self._seen[word]

    def _look_up(self, word: str) -> bool:
        if word.isupper() and len(word) > 1:
            return True  # an abbreviation
        base = word.removesuffix("'s")
        if {word.casefold(), base.casefold()} & self._known:
            return True
        if self._check(word) or self._check(base):
            return True
        # Dictionaries often lack the accents in borrowed words, such as naïve.
        letters = unicodedata.normalize("NFKD", word)
        plain = "".join(char for char in letters if not unicodedata.combining(char))
        return plain != word and self._check(plain)

    def suggest(self, word: str) -> list[str]:
        found = list(self._suggest(word.replace("’", "'")))
        if "’" in word:
            found = [guess.replace("'", "’") for guess in found]
        return found

    def accept(self, word: str) -> None:
        """Take the word as right until the document is closed."""
        self._known.add(word.replace("’", "'").casefold())
        self._seen.clear()

    def learn(self, word: str) -> None:
        """Add the word to the user's own dictionary, one word to a line."""
        self._personal.parent.mkdir(parents=True, exist_ok=True)
        with self._personal.open("a", encoding="utf-8") as stream:
            stream.write(word.replace("’", "'") + "\n")
        self.accept(word)


def make_speller(personal: Path) -> Speller | None:
    """The dictionary for the user's language, else English, else None."""
    try:
        import enchant
    except ImportError:  # the package is there but the Enchant library is not
        return None
    wanted = enchant.get_default_language("en_US")
    for language in (wanted, "en_US", "en_GB"):
        if language and enchant.dict_exists(language):
            words = enchant.Dict(language)
            return Speller(words.check, words.suggest, personal)
    return None


def next_unknown(
    lines: Sequence[str], start: tuple[int, int], speller: Speller, markdown: bool
) -> Word | None:
    """The first unknown word at or after a (row, column) position."""
    fence = ""
    for row, line in enumerate(lines):
        if markdown and (mark := _FENCE.match(line)):
            if not fence:
                fence = mark[1]
                continue
            if mark[1].startswith(fence):
                fence = ""
                continue
        if fence or row < start[0]:
            continue
        skip = [match.span() for match in _NOT_WORDS.finditer(line)]
        if markdown:
            skip += [match.span() for match in _NOT_MARKDOWN_WORDS.finditer(line)]
        for match in _WORD.finditer(line, start[1] if row == start[0] else 0):
            if any(a < match.end() and match.start() < b for a, b in skip):
                continue
            if not speller.knows(match[0]):
                return Word(match[0], row, match.start(), match.end())
    return None
