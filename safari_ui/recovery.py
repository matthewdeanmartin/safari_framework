"""Copies of unsaved work, for after a crash."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from safari_ui.folders import write_safely

__all__ = ["Recovery"]


@dataclass
class Recovery:
    """One copy, kept from ``idle()`` until the work is saved or given up in ``closed()``."""

    folder: Path
    name: str = field(default_factory=lambda: uuid.uuid4().hex)

    @property
    def path(self) -> Path:
        return self.folder / f"{self.name}.json"

    def keep(self, content: dict[str, Any]) -> None:
        """Anything that JSON can hold. Raises OSError."""
        self.folder.mkdir(parents=True, exist_ok=True)
        write_safely(self.path, json.dumps(content).encode("utf-8"))

    def read(self) -> dict[str, Any]:
        """Raises OSError, or ValueError if the copy is damaged."""
        content = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(content, dict):
            raise ValueError("damaged recovery copy")  # noqa: TRY004 - the file is wrong
        return content

    def discard(self) -> None:
        self.path.unlink(missing_ok=True)

    def when(self) -> datetime:
        return datetime.fromtimestamp(self.path.stat().st_mtime)

    @classmethod
    def all(cls, folder: Path) -> list[Recovery]:
        """Every copy, newest first."""
        found = [cls(folder, path.stem) for path in folder.glob("*.json")]
        return sorted(found, key=cls.when, reverse=True)

    @classmethod
    def labeled(
        cls, folder: Path, name: Callable[[dict[str, Any]], str]
    ) -> dict[str, Recovery]:
        """The copies to choose from, by date and name. Damaged ones are left out.

        ``name(content)`` raises ValueError if the content is not what the app wrote.
        """
        found: dict[str, Recovery] = {}
        for copy in cls.all(folder):
            try:
                label = f"{copy.when():%Y-%m-%d %H:%M:%S}  {name(copy.read())}"
            except OSError, ValueError:
                continue
            found[f"{label} ({copy.name[:4]})" if label in found else label] = copy
        return found
