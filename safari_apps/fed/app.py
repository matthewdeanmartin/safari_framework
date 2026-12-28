"""Safari Fed: read and write Mastodon posts, calmly. A prototype without a network."""

from __future__ import annotations

from pathlib import Path

from safari_apps.fed.posts import BOXES, LIMIT, Mail, Post, demo_mail
from safari_ui import (
    App,
    AppInfo,
    Area,
    EditorScreen,
    Key,
    ListBox,
    Screen,
    TextView,
    column,
    command,
    run,
)

__all__ = ["APP", "build", "main", "samples"]


class Compose(EditorScreen):
    help_text = "Write a post, then ^RETURN to publish it. ^S keeps it as a draft."

    def __init__(
        self, mail: Mail, draft: Post | None = None, reply_to: str = ""
    ) -> None:
        text = draft.text if draft else f"@{reply_to} " if reply_to else ""
        super().__init__(f"Reply to {reply_to}" if reply_to else "New post", text)
        self.editor.row = len(self.editor.lines) - 1
        self.editor.col = len(self.editor.lines[-1])
        self.mail = mail
        self.post = draft

    def status(self) -> str:
        left = LIMIT - len(self.editor.text)
        return f"{left} left" if left >= 0 else f"{-left} too many"

    @command("ctrl+enter", "Publish")
    def publish(self) -> None:
        length = len(self.editor.text)
        if not self.editor.text.strip():
            self.say("Nothing to publish")
        elif length > LIMIT:
            self.say(f"Too long by {length - LIMIT}")
        else:
            self.confirm("Publish this post?", self._published)

    def _published(self) -> None:
        self._keep(draft=False)
        self.say("Published (demo: nothing was sent)")
        self.close()

    @command("ctrl+s", "Save")
    def save(self) -> None:
        self._keep(draft=True)
        self.say("Saved in Drafts")

    def _keep(self, draft: bool) -> None:
        if self.post is None:
            self.post = Post("you", "", unread=False)
            self.mail.posts.insert(0, self.post)
        self.post.text = self.editor.text
        self.post.draft = draft
        self.editor.modified = False


class PostReader(Screen):
    help_text = "Read a post. N and P move through the mailbox without going back."

    def __init__(self, mail: Mail, box: ListBox[Post]) -> None:
        self.mail = mail
        self.box = box
        self.show()

    @property
    def post(self) -> Post:
        return self.box.items[self.box.index]

    def show(self, reveal: bool = False) -> None:
        post = self.post
        post.unread = False
        self.title = post.author
        if post.warning and not reveal:
            body = [f"Content warning: {post.warning}", "Press V to view the post."]
        else:
            body = [post.text, *(f"[Image: {image}]" for image in post.images)]
        counts = [
            f"{post.replies} replies",
            f"{post.boosts} boosts" + " (you)" * post.boosted,
            f"{post.favorites} favorites" + " (you)" * post.favorite,
        ]
        body.append("   ".join(counts))
        if post.saved:
            body.append("Saved")
        self.view = TextView("\n\n".join(body))

    def status(self) -> str:
        return f"{self.post.age}  {self.box.index + 1}/{len(self.box.items)}"

    def draw(self, area: Area) -> None:
        self.view.draw(area)

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)

    def _move(self, by: int) -> None:
        index = self.box.index + by
        if 0 <= index < len(self.box.items):
            self.box.index = index
            self.show()
        else:
            self.say("That is the last post" if by > 0 else "That is the first post")

    @command("n", "Next")
    def next(self) -> None:
        self._move(1)

    @command("p", "Previous")
    def previous(self) -> None:
        self._move(-1)

    @command("r", "Reply")
    def reply(self) -> None:
        self.open(Compose(self.mail, reply_to=self.post.author))

    @command("f", "Favorite")
    def favorite(self) -> None:
        self.post.favorite = not self.post.favorite
        self.post.favorites += 1 if self.post.favorite else -1
        self.show(reveal=True)

    @command("b", "Boost")
    def boost(self) -> None:
        self.post.boosted = not self.post.boosted
        self.post.boosts += 1 if self.post.boosted else -1
        self.show(reveal=True)

    @command("s", "Save")
    def save(self) -> None:
        self.post.saved = not self.post.saved
        self.show(reveal=True)
        self.say("Saved" if self.post.saved else "No longer saved")

    @command("v", "View")
    def reveal(self) -> None:
        self.show(reveal=True)


def post_row(post: Post, width: int) -> str:
    """One line per post; the author column shrinks at 40 columns."""
    mark = "●" if post.unread and not post.draft else " "
    author = column(post.author.partition("@")[0], 9 if width < 80 else 14)
    return (
        f"{mark} {author} {column(post.summary, width - len(author) - 8)} {post.age:>4}"
    )


class Mailbox(Screen):
    help_text = "● marks posts you have not read. RETURN reads the selected one."

    def __init__(self, mail: Mail, name: str) -> None:
        self.mail = mail
        self.title = name
        self.list = ListBox[Post](mail.box(name), row=post_row)

    def status(self) -> str:
        unread = self.mail.unread(self.title)
        return f"{unread} new" if unread else "all read"

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        else:
            area.text(0, 0, "Nothing here.")

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Read")
    def read(self) -> None:
        post = self.list.selected
        if post is None:
            return
        if post.draft:
            self.open(Compose(self.mail, draft=post))
        else:
            self.open(PostReader(self.mail, self.list))

    @command("c", "Compose")
    def compose(self) -> None:
        self.open(Compose(self.mail))


class Mailboxes(Screen):
    title = "Safari Fed (demo)"
    help_text = "Choose a mailbox. These posts are invented; nothing goes online."

    def __init__(self, mail: Mail) -> None:
        self.mail = mail
        self.list = ListBox(BOXES, row=self.row)

    def row(self, name: str, width: int) -> str:
        unread = self.mail.unread(name)
        count = f"{unread} new" if unread else str(len(self.mail.box(name)))
        return f" {column(name, width - 10)}{count:>8} "

    def draw(self, area: Area) -> None:
        width = 30
        left = (area.width - width) // 2
        self.list.draw(area.sub(left, 5, width, area.height - 5))

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Open")
    def enter(self) -> None:
        self.open(Mailbox(self.mail, BOXES[self.list.index]))

    @command("c", "Compose")
    def compose(self) -> None:
        self.open(Compose(self.mail))


def samples() -> list[Screen]:
    mail = demo_mail()
    box = Mailbox(mail, "Home")
    return [
        box,
        PostReader(mail, box.list),
        Compose(mail, reply_to="bram@sectors.example"),
    ]


def build(path: Path | None = None) -> App:
    return App("Safari Fed", Mailboxes(demo_mail()))


APP = AppInfo("Safari Fed", "Mastodon (demo posts only)", build)


def main() -> None:
    run(build())
