"""Posts and mailboxes. No UI here. All sample people and posts are invented."""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["BOXES", "LIMIT", "Mail", "Post", "demo_mail"]

BOXES = ("Home", "Mentions", "Saved", "Drafts")
LIMIT = 500


@dataclass
class Post:
    author: str
    text: str
    age: str = "now"
    images: tuple[str, ...] = ()
    warning: str = ""
    replies: int = 0
    boosts: int = 0
    favorites: int = 0
    mention: bool = False
    draft: bool = False
    unread: bool = True
    saved: bool = False
    boosted: bool = False
    favorite: bool = False

    @property
    def summary(self) -> str:
        """The post on one line. A content warning hides the text."""
        if self.warning:
            return f"[{self.warning}]"
        return " ".join(self.text.split()) or "(empty)"


@dataclass
class Mail:
    posts: list[Post] = field(default_factory=list)

    def box(self, name: str) -> list[Post]:
        keep = {
            "Home": lambda post: not post.draft,
            "Mentions": lambda post: post.mention,
            "Saved": lambda post: post.saved,
            "Drafts": lambda post: post.draft,
        }[name]
        return [post for post in self.posts if keep(post)]

    def unread(self, name: str) -> int:
        return sum(post.unread for post in self.box(name) if not post.draft)


def demo_mail() -> Mail:
    return Mail(
        [
            Post(
                "marguerite@tidepool.example",
                "Low tide at 6:10 this morning. Found a chiton the size of my thumb, "
                "holding on to its rock with great conviction.\n\nI have been thinking "
                "about its work ethic all day.",
                "12m",
                images=("A small oval chiton on wet grey rock, beside a thumb.",),
                replies=3,
                boosts=14,
                favorites=41,
            ),
            Post(
                "bram@sectors.example",
                "@you The 1050 drive lives! It was the belt. It is always the belt.",
                "25m",
                replies=1,
                favorites=6,
                mention=True,
            ),
            Post(
                "ottoline@longform.example",
                "New essay: “Every tool teaches its user how to think.” 4,000 words, "
                "no pictures, and one joke, which is on page three.",
                "1h",
                boosts=22,
                favorites=57,
            ),
            Post(
                "kestrel@birds.example",
                "The hawk got one of the feeder doves today. Nature is allowed to do "
                "this and I am allowed to be sad about it.",
                "2h",
                warning="Bird death",
                replies=8,
                favorites=19,
            ),
            Post(
                "bram@sectors.example",
                "Unpopular opinion: 40 columns was enough. We used the rest for "
                "sidebars.",
                "3h",
                replies=31,
                boosts=88,
                favorites=140,
                saved=True,
                unread=False,
            ),
            Post(
                "you", "Things I miss about floppy disks:\n\n1. The noise", draft=True
            ),
        ]
    )
