"""What Safari DOS does to files. No UI here. Nothing is ever overwritten."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from send2trash import send2trash

__all__ = [
    "Entry",
    "FileProblem",
    "copy",
    "delete",
    "make_folder",
    "read_folder",
    "read_text",
    "rename",
]

READ_LIMIT = 1_000_000


class FileProblem(Exception):
    """Something the user should be told, in words meant for them."""


@dataclass(frozen=True)
class Entry:
    path: Path
    folder: bool
    size: int = 0

    @property
    def label(self) -> str:
        if self.folder:
            return "<DIR>"
        for limit, unit in ((1000, ""), (1000**2, "K"), (1000**3, "M")):
            if self.size < limit:
                return f"{self.size // (limit // 1000)}{unit}"
        return f"{self.size // 1000**3}G"


def _reason(error: OSError) -> str:
    return error.strerror or str(error)


def read_folder(folder: Path, by_size: bool = False) -> list[Entry]:
    """Folders first, then files."""
    entries = []
    try:
        for path in folder.iterdir():
            try:
                is_folder = path.is_dir()
                size = 0 if is_folder else path.stat().st_size
            except OSError:
                continue  # vanished, or a link to nowhere
            entries.append(Entry(path, is_folder, size))
    except OSError as error:
        raise FileProblem(f"Cannot open {folder.name}: {_reason(error)}") from error

    def order(entry: Entry) -> tuple[bool, int, str]:
        size = -entry.size if by_size else 0
        return not entry.folder, size, entry.path.name.lower()

    return sorted(entries, key=order)


def read_text(path: Path) -> str:
    try:
        with path.open("rb") as stream:
            raw = stream.read(READ_LIMIT + 1)
        if len(raw) > READ_LIMIT:
            raise FileProblem(f"{path.name} is too long to read here")
        return raw.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise FileProblem(f"{path.name} is not text") from error
    except OSError as error:
        raise FileProblem(f"Cannot read {path.name}: {_reason(error)}") from error


def _free(target: Path) -> Path:
    if target.exists() or target.is_symlink():
        raise FileProblem(f"{target.name} already exists")
    return target


def copy(source: Path, name: str) -> Path:
    """Copy a file. The name may be a path; a folder means the same name in there."""
    if source.is_dir():
        raise FileProblem("Only files can be copied")
    target = source.parent / Path(name).expanduser()
    if target.is_dir():
        target /= source.name
    _free(target)
    try:
        shutil.copy2(source, target)
    except OSError as error:
        raise FileProblem(f"Not copied: {_reason(error)}") from error
    return target


def _plain_name(name: str) -> str:
    if name in ("", ".", "..") or any(mark in name for mark in '/\\:*?"<>|'):
        raise FileProblem(f"Not a usable name: {name}")
    return name


def rename(source: Path, name: str) -> Path:
    target = source.with_name(_plain_name(name))
    same = target.exists() and target.samefile(source)  # only the case changes
    if not same:
        _free(target)
    try:
        return source.rename(target)
    except OSError as error:
        raise FileProblem(f"Not renamed: {_reason(error)}") from error


def make_folder(parent: Path, name: str) -> Path:
    target = _free(parent / _plain_name(name))
    try:
        target.mkdir()
    except OSError as error:
        raise FileProblem(f"Not made: {_reason(error)}") from error
    return target


def delete(path: Path) -> None:
    """Move to the recycle bin. There is no permanent delete."""
    try:
        send2trash(path)
    except OSError as error:
        raise FileProblem(f"Not deleted: {_reason(error)}") from error
