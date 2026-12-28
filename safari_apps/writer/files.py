"""Loading and saving documents, and recovery copies. No UI here."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

__all__ = ["Document", "Recovery", "list_documents", "load", "save", "write_safely"]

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


def write_safely(path: Path, data: bytes) -> None:
    """Write through a temporary file, so a failure cannot truncate the old one."""
    target = path.resolve()  # keep a symlink; replace what it points to
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=".safari-")
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        if target.exists():
            shutil.copymode(target, temporary)
        else:
            temporary.chmod(0o644)
        temporary.replace(target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


@dataclass
class Recovery:
    """A copy of unsaved work, kept until the work is saved or given up."""

    folder: Path
    name: str = field(default_factory=lambda: uuid.uuid4().hex)

    @property
    def path(self) -> Path:
        return self.folder / f"{self.name}.json"

    def keep(self, document: Document) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        content = {
            "path": str(document.path.absolute()) if document.path else None,
            "text": document.text,
            "newline": document.newline,
            "bom": document.bom,
        }
        write_safely(self.path, json.dumps(content).encode("utf-8"))

    def read(self) -> Document:
        """Raises OSError, or ValueError if the copy is damaged."""
        content = json.loads(self.path.read_text(encoding="utf-8"))
        try:
            path = Path(content["path"]) if content["path"] else None
            text, newline, bom = content["text"], content["newline"], content["bom"]
        except (KeyError, TypeError) as error:
            raise ValueError("damaged recovery copy") from error
        if not isinstance(text, str) or newline not in ("\n", "\r\n"):
            raise ValueError("damaged recovery copy")
        return Document(path, text, newline, bool(bom))

    def discard(self) -> None:
        self.path.unlink(missing_ok=True)

    def when(self) -> datetime:
        return datetime.fromtimestamp(self.path.stat().st_mtime)

    @classmethod
    def all(cls, folder: Path) -> list[Recovery]:
        """Every copy, newest first."""
        found = [cls(folder, path.stem) for path in folder.glob("*.json")]
        return sorted(found, key=cls.when, reverse=True)
