"""Where an app keeps its own files, such as settings and recovery copies."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

__all__ = ["data_folder", "file_named", "write_safely"]


def file_named(typed: str, suffix: str, others: tuple[str, ...] = ()) -> Path | None:
    """The file someone typed, with a suffix if they gave none that will do.

    None if it names no file, such as "" or "." or a folder.
    """
    path = Path(typed.strip()).expanduser()
    if not typed.strip() or path.name in ("", "..") or path.is_dir():
        return None
    fits = path.suffix.lower() in (suffix, *others) if others else bool(path.suffix)
    return path if fits else path.with_name(path.name + suffix)


def data_folder(app: str) -> Path:
    """The app's private folder. It may not exist yet. SAFARI_HOME overrides the base."""
    if home := os.environ.get("SAFARI_HOME"):
        base = Path(home)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Safari"
    else:
        state = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
        base = Path(state) / "safari"
    return base / app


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
