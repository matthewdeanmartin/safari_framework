"""What has been fetched so far, for one account. No UI and no network here."""

from __future__ import annotations

from typing import cast

from safari_apps.fed.drafts import Drafts
from safari_apps.fed.posts import Page, Post, ReadMarks, Source, WritingSource

__all__ = ["Session"]


class Session:
    """The posts fetched so far from one source."""

    def __init__(self, source: Source, marks: ReadMarks, drafts: Drafts) -> None:
        self.source = source
        self.drafts = drafts
        self.marks = marks
        self.pages: dict[str, Page] = {}

    @property
    def writer(self) -> WritingSource | None:
        """The source again, if this account may change things."""
        return cast(WritingSource, self.source) if self.source.writes else None

    def posts(self, box: str) -> list[Post]:
        return self.pages[box].posts if box in self.pages else []

    def new(self, box: str) -> int:
        return sum(self.marks.is_new(box, post) for post in self.posts(box))

    def add_newest(self, box: str, page: Page) -> int:
        """Merge a newest page. Returns how many posts were not there before."""
        old = self.pages.get(box)
        known = {post.entry for post in old.posts} if old else set()
        fresh = [post for post in page.posts if (post.entry) not in known]
        if old and len(fresh) < len(page.posts):  # it joins up with what we had
            current = {post.entry: post for post in page.posts}
            kept = [current.get(post.entry, post) for post in old.posts]
            self.pages[box] = Page([*fresh, *kept], old.more)
        else:
            self.pages[box] = page
        return len(fresh)

    def add_older(self, box: str, page: Page) -> int:
        old = self.pages[box]
        known = {post.entry for post in old.posts}
        fresh = [post for post in page.posts if (post.entry) not in known]
        self.pages[box] = Page([*old.posts, *fresh], page.more)
        return len(fresh)
