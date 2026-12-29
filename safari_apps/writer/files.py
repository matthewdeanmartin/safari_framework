"""Loading and saving documents. No UI here."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from safari_ui import write_safely

__all__ = ["Document", "from_copy", "list_documents", "load", "save", "to_copy"]

SUFFIXES = {".txt", ".md"}


@dataclass
class Document:
    """A text and the details needed to write it back unchanged."""

    path: Path | None = None
    text: str = ""
    newline: str = "\n"
    bom: bool = False

    @property
    def markdown(self) -> bool:
        """Untitled documents are Markdown; other files only if named so."""
        return self.path is None or self.path.suffix.lower() == ".md"


def list_documents(folder: Path) -> list[str]:
    return sorted(
        (p.name for p in folder.iterdir() if p.suffix.lower() in SUFFIXES),
        key=str.lower,
    )


def load(path: Path) -> Document:
    """Read a UTF-8 file. Raises OSError or UnicodeDecodeError."""
    raw = path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    return Document(path, text.replace("\r\n", "\n"), newline, bom)


def save(document: Document) -> None:
    if document.path is None:
        raise ValueError("the document has no path")
    text = document.text.replace("\n", document.newline)
    encoding = "utf-8-sig" if document.bom else "utf-8"
    write_safely(document.path, text.encode(encoding))


def to_copy(document: Document) -> dict[str, Any]:
    """For the recovery copy."""
    return {
        "path": str(document.path.absolute()) if document.path else None,
        "text": document.text,
        "newline": document.newline,
        "bom": document.bom,
    }


def from_copy(content: dict[str, Any]) -> Document:
    """Raises ValueError if the copy is damaged."""
    try:
        path = Path(content["path"]) if content["path"] else None
        text, newline, bom = content["text"], content["newline"], content["bom"]
    except (KeyError, TypeError) as error:
        raise ValueError("damaged recovery copy") from error
    if not isinstance(text, str) or newline not in ("\n", "\r\n"):
        raise ValueError("damaged recovery copy")
    return Document(path, text, newline, bool(bom))
