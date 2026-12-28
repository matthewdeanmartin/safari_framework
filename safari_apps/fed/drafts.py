"""Posts you have not finished. They stay on this computer."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from safari_apps.fed.posts import NewPost
from safari_ui import write_safely

__all__ = ["Drafts"]


class Drafts:
    """Newest first. Without a path they last until you quit."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path
        self.posts: list[NewPost] = []
        if path is None:
            return
        try:
            for row in json.loads(path.read_text(encoding="utf-8")):
                self.posts.append(NewPost(**{k: str(v) for k, v in row.items()}))
        except OSError, ValueError, TypeError, AttributeError:
            pass

    def keep(self, post: NewPost) -> None:
        self.posts = [post, *(p for p in self.posts if p.key != post.key)]
        self._save()

    def drop(self, post: NewPost) -> None:
        if any(p.key == post.key for p in self.posts):
            self.posts = [p for p in self.posts if p.key != post.key]
            self._save()

    def _save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        rows = json.dumps([asdict(post) for post in self.posts])
        write_safely(self._path, rows.encode("utf-8"))
