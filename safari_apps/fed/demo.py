"""Invented people and posts, to try the app without an account. No network."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from safari_apps.fed.posts import FedProblem, Found, NewPost, Page, Post, Profile

__all__ = ["DemoSource"]


class DemoSource:
    """Lets you write as well: nothing goes anywhere."""

    name = "demo"
    boxes: Sequence[str] = ("Home", "Mentions", "Saved")
    writes = True

    def __init__(self) -> None:
        self.all = _posts()
        self.followed = {"bram@sectors.example"}

    def page(self, box: str, more: Any = None) -> Page:
        def fits(post: Post) -> bool:
            if box.startswith("@"):
                return post.author == box[1:]
            if box.startswith("#"):
                return box.lower() in post.text.lower()
            wanted = {"Mentions": "@you" in post.text, "Saved": post.saved}
            return wanted.get(box, True)

        return Page([post for post in self.all if fits(post)])

    def thread(self, post: Post) -> list[Post]:
        family = {post.id, post.reply_to} - {""}
        found = [p for p in self.all if p.id in family or p.reply_to in family]
        for each in found:
            each.depth = 1 if each.reply_to else 0
        return sorted(found, key=lambda each: int(each.id))

    def profile(self, person: str) -> Profile:
        theirs = [post for post in self.all if post.author == person.lstrip("@")]
        if not theirs:
            raise FedProblem("Nobody here has that name")
        about = "I am invented, but I have opinions."
        name = theirs[0].name or theirs[0].author
        followed = theirs[0].author in self.followed
        return Profile(
            "1", theirs[0].author, name, about, posts=len(theirs), followed=followed
        )

    def search(self, words: str) -> Found:
        low = words.lower().lstrip("@#")
        people = dict.fromkeys(f"@{p.author}" for p in self.all if low in p.author)
        tags = {word for p in self.all for word in p.text.split() if word[0] == "#"}
        return Found(list(people), sorted(t for t in tags if low in t.lower()))

    def limit(self) -> int:
        return 500

    def publish(self, post: NewPost) -> Post:
        newest = max(int(each.id) for each in self.all)
        made = Post(
            str(newest + 1),
            "you",
            post.text,
            "You",
            datetime.now(UTC),
            warning=post.warning,
            visibility=post.visibility,
            reply_to=post.reply_to,
        )
        self.all.insert(0, made)
        return made

    def set_favorite(self, post: Post, on: bool) -> None:
        pass

    def set_boost(self, post: Post, on: bool) -> None:
        pass

    def set_saved(self, post: Post, on: bool) -> None:
        pass

    def set_follow(self, person: Profile, on: bool) -> None:
        (self.followed.add if on else self.followed.discard)(person.author)


def _posts() -> list[Post]:
    now = datetime.now(UTC)

    def ago(minutes: int) -> datetime:
        return now - timedelta(minutes=minutes, seconds=5)

    return [
        Post(
            "106",
            "marguerite@tidepool.example",
            "Low tide at 6:10 this morning. Found a chiton the size of my thumb, "
            "holding on to its rock with great conviction.\n\nI have been thinking "
            "about its work ethic all day.",
            "Marguerite",
            ago(12),
            images=(("A small oval chiton on wet grey rock, beside a thumb.", ""),),
            replies=3,
            boosts=14,
            favorites=41,
        ),
        Post(
            "105",
            "bram@sectors.example",
            "@you The 1050 drive lives! It was the belt. It is always the belt. #atari",
            "Bram",
            ago(25),
            favorites=6,
        ),
        Post(
            "104",
            "ottoline@longform.example",
            "New essay: “Every tool teaches its user how to think.” 4,000 words, no "
            "pictures, and one joke, which is on page three. longform.example [1]",
            "Ottoline",
            ago(65),
            links=("https://longform.example/tools",),
            boosted_by="marguerite@tidepool.example",
            boosts=22,
            favorites=57,
        ),
        Post(
            "103",
            "kestrel@birds.example",
            "The hawk got one of the feeder doves today. Nature is allowed to do "
            "this and I am allowed to be sad about it.",
            "Kestrel",
            ago(130),
            warning="Bird death",
            replies=8,
            favorites=19,
        ),
        Post(
            "102",
            "marguerite@tidepool.example",
            "@bram We used the other forty for margins, thank you very much.",
            "Marguerite",
            ago(170),
            reply_to="101",
            favorites=12,
        ),
        Post(
            "101",
            "bram@sectors.example",
            "Unpopular opinion: 40 columns was enough. We used the rest for sidebars.",
            "Bram",
            ago(190),
            replies=1,
            boosts=88,
            favorites=140,
            saved=True,
        ),
    ]
