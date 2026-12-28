"""Safari Fed: read Mastodon, calmly. Nothing is fetched until you ask."""

from __future__ import annotations

import webbrowser
from collections.abc import Callable
from functools import partial
from pathlib import Path

from safari_apps.fed.accounts import Account, SignIn, accounts, sign_out
from safari_apps.fed.demo import DemoSource
from safari_apps.fed.posts import Page, Post, ReadMarks, Session, Source
from safari_ui import (
    App,
    AppInfo,
    Area,
    Choice,
    EditorScreen,
    Key,
    ListBox,
    Menu,
    Paragraph,
    Picker,
    Screen,
    TextView,
    column,
    command,
    data_folder,
    elide,
    run,
)

__all__ = ["APP", "build", "main", "samples"]

LIMIT = 500
MEASURE = 66


def _browse(screen: Screen, address: str) -> None:
    """Posts come from strangers: open web pages, and nothing else."""
    if not address.startswith(("https://", "http://")):
        screen.say("There is no web page for this")
    elif not webbrowser.open(address):
        screen.say("No browser could be started")


class Compose(EditorScreen):
    """Only the demo can write, for now."""

    help_text = "Write a post, then ^RETURN to publish it. ^S keeps it as a draft."

    def __init__(
        self, demo: DemoSource, draft: Post | None = None, reply_to: str = ""
    ) -> None:
        text = draft.text if draft else f"@{reply_to} " if reply_to else ""
        super().__init__(f"Reply to {reply_to}" if reply_to else "New post", text)
        self.editor.move(len(self.editor.lines) - 1, len(self.editor.lines[-1]))
        self.demo = demo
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
        self.post = self.demo.keep(self.post, self.editor.text, draft=False)
        self.editor.modified = False
        self.say("Published (demo: nothing was sent)")
        self.close(self.post)

    @command("ctrl+s", "Save")
    def save(self) -> None:
        self.post = self.demo.keep(self.post, self.editor.text, draft=True)
        self.editor.modified = False
        self.say("Saved in Drafts")


class PostList(Screen):
    """What a mailbox and a thread have in common."""

    def __init__(self, session: Session, box: str) -> None:
        self.session = session
        self.box = box
        self.list = ListBox[Post](row=self.row)

    def row(self, post: Post, width: int) -> str:
        """One line per post; the author column shrinks at 40 columns."""
        mark = "●" if self.session.marks.is_new(self.box, post) else " "
        author = column(post.author.partition("@")[0], 9 if width < 80 else 14)
        lead = f"{mark} {author} {'  ' * min(post.depth, 6)}"
        return f"{lead}{column(post.summary, width - len(lead) - 5)} {post.age():>4}"

    def draw(self, area: Area) -> None:
        if self.list.items:
            self.list.draw(area)
        else:
            area.text(0, 0, "" if self.busy else "Nothing here.")

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Read")
    def read(self) -> None:
        post = self.list.selected
        if post is None:
            return
        demo = self.session.source
        if post.draft and isinstance(demo, DemoSource):
            self.open(Compose(demo, draft=post))
        else:
            self.open(PostReader(self.session, self.list))


class Mailbox(PostList):
    help_text = (
        "● marks posts you have not read. Nothing is fetched until you ask: G gets new "
        "posts and M gets more, older ones."
    )

    def __init__(self, session: Session, box: str) -> None:
        super().__init__(session, box)
        self.title = box
        self.list.set_items(session.posts(box))

    def begin(self) -> None:
        """Fetch, if this mailbox was never opened before."""
        if self.box not in self.session.pages:
            self.get_new()

    def status(self) -> str:
        if self.box not in self.session.pages:
            return ""
        new = self.session.new(self.box)
        return f"{new} new" if new else "all read"

    @command("g", "Get new")
    def get_new(self) -> None:
        job = partial(self.session.source.page, self.box)
        self.work("Getting posts", job, self._got_new)

    def _got_new(self, page: Page) -> None:
        count = self.session.add_newest(self.box, page)
        self._fill()
        self.say(f"{count} more" if count else "Nothing new")

    def _fill(self) -> None:
        """Show what the session has, staying on the same post: it may be open."""
        chosen = self.list.selected
        posts = self.session.posts(self.box)
        at = [i for i, p in enumerate(posts) if chosen and p.entry == chosen.entry]
        self.list.set_items(posts, at[0] if at and chosen and chosen.entry else 0)

    @command("m", "More")
    def get_older(self) -> None:
        more = self.session.pages[self.box].more if self.list.items else None
        if more is None:
            self.say("That is everything")
            return
        job = partial(self.session.source.page, self.box, more)
        self.work("Getting older posts", job, self._got_older)

    def _got_older(self, page: Page) -> None:
        first = len(self.list.items)
        count = self.session.add_older(self.box, page)
        self._fill()
        if count and self.app.screen is self:
            self.list.index = first
        self.say(f"{count} older" if count else "That is everything")

    @command("a", "All read")
    def all_read(self) -> None:
        self.session.marks.read_all(self.box, self.list.items)
        self.say("You are all caught up")

    @command("c", "Compose")
    def compose(self) -> None:
        demo = self.session.source
        if isinstance(demo, DemoSource):
            self.open(Compose(demo), lambda _: self.get_new())

    def bindings(self) -> list[Choice]:
        writes = self.session.source.writes
        return [c for c in super().bindings() if writes or c.key != "c"]

    def closed(self) -> None:
        try:
            self.session.marks.save()
        except OSError as error:
            self.say(f"What you read was not remembered: {error.strerror}")


class Thread(PostList):
    title = "Thread"
    help_text = "A conversation, oldest first. Replies are indented."

    def __init__(self, session: Session, posts: list[Post], post: Post) -> None:
        super().__init__(session, "Thread")
        at = next((i for i, each in enumerate(posts) if each.id == post.id), 0)
        self.list.set_items(posts, at)

    def status(self) -> str:
        return f"{len(self.list.items)} posts"


class PostReader(Screen):
    help_text = (
        "Read a post. N and P move through the list without going back. O opens links, "
        "pictures or the post itself in your browser."
    )

    def __init__(self, session: Session, posts: ListBox[Post]) -> None:
        self.session = session
        self.posts = posts
        self.show()

    @property
    def post(self) -> Post:
        return self.posts.items[self.posts.index]

    def show(self, reveal: bool = False) -> None:
        post = self.post
        self.session.marks.read(post)
        self.title = post.author
        page: list[Paragraph] = []
        heading = post.name or post.author
        page.append(Paragraph(heading, ((0, len(heading), "bold"),)))
        if post.boosted_by:
            page.append(Paragraph(f"Boosted by {post.boosted_by}"))
        if post.private:
            page.append(Paragraph("Not public: only some people can see this"))
        page.append(Paragraph())
        if post.warning and not reveal:
            page.append(Paragraph(f"Content warning: {post.warning}"))
            page.append(Paragraph("Press V to view the post."))
        else:
            page += [Paragraph(line) for line in post.text.split("\n")]
            for description, _ in post.images:
                page += [Paragraph(), Paragraph(f"[Image: {description}]")]
            if post.poll:
                page += [Paragraph(), *map(Paragraph, post.poll)]
            if post.links:
                page.append(Paragraph())
            for number, link in enumerate(post.links, start=1):
                page.append(Paragraph(f"[{number}] {link}", rest="    "))
        counts = [
            f"{post.replies} replies",
            f"{post.boosts} boosts" + " (you)" * post.boosted,
            f"{post.favorites} favorites" + " (you)" * post.favorite,
        ]
        page += [Paragraph(), Paragraph("   ".join(counts))]
        if post.saved:
            page.append(Paragraph("Saved"))
        self.view = TextView(page, MEASURE)

    def status(self) -> str:
        return f"{self.post.age()}  {self.posts.index + 1}/{len(self.posts.items)}"

    def draw(self, area: Area) -> None:
        self.view.draw(area)

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)

    def bindings(self) -> list[Choice]:
        writes = self.session.source.writes
        return [c for c in super().bindings() if writes or c.key not in "rfbs"]

    def _move(self, by: int) -> None:
        index = self.posts.index + by
        if 0 <= index < len(self.posts.items):
            self.posts.index = index
            self.show()
        else:
            self.say("That is the last post" if by > 0 else "That is the first post")

    @command("n", "Next")
    def next(self) -> None:
        self._move(1)

    @command("p", "Previous")
    def previous(self) -> None:
        self._move(-1)

    @command("t", "Thread")
    def thread(self) -> None:
        post = self.post
        self.work(
            "Getting the thread",
            partial(self.session.source.thread, post),
            lambda posts: self.open(Thread(self.session, posts, post)),
        )

    @command("o", "Open")
    def browse(self) -> None:
        post = self.post
        places = [("The post", post.url)] if post.url else []
        places += [(f"[{n}] {link}", link) for n, link in enumerate(post.links, 1)]
        places += [(f"Image: {words}", link) for words, link in post.images if link]
        if len(places) == 1:
            _browse(self, places[0][1])
        elif places:
            self.open(
                Picker("Open in the browser", places, lambda p, w: elide(p[0], w)),
                lambda place: _browse(self, place[1]),
            )
        else:
            self.say("There is no web page for this")

    @command("v", "View")
    def reveal(self) -> None:
        self.show(reveal=True)

    @command("r", "Reply")
    def reply(self) -> None:
        demo = self.session.source
        if isinstance(demo, DemoSource):
            self.open(Compose(demo, reply_to=self.post.author))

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


class Mailboxes(Screen):
    help_text = "Choose a mailbox. Its posts are fetched when you first open it."

    def __init__(self, session: Session) -> None:
        self.session = session
        self.title = "Safari Fed"
        self.list = ListBox(session.source.boxes, row=self.row)

    def status(self) -> str:
        return elide(self.session.source.name, 28)

    def row(self, box: str, width: int) -> str:
        new = self.session.new(box)
        opened = box in self.session.pages
        count = f"{new} new" if new else str(len(self.session.posts(box)))
        return f" {column(box, width - 10)}{count if opened else '':>8} "

    def draw(self, area: Area) -> None:
        width = 30
        left = (area.width - width) // 2
        self.list.draw(area.sub(left, 5, width, area.height - 5))

    def on_key(self, key: Key) -> None:
        self.list.on_key(key)

    @command("enter", "Open")
    def enter(self) -> None:
        mailbox = Mailbox(self.session, self.session.source.boxes[self.list.index])
        self.open(mailbox)
        mailbox.begin()


class Start(Menu):
    help_text = (
        "Safari Fed only reads: when you sign in, the server is asked for permission to "
        "read and nothing more. The sign-in is kept in your system's credential store."
    )

    def __init__(self) -> None:
        self.load()

    def load(self) -> None:
        """Make the menu again, with the accounts there are now."""
        self.accounts = accounts()
        choices = [
            Choice(str(n), account.name, partial(self.enter, account))
            for n, account in enumerate(self.accounts[:9], start=1)
        ]
        if any(not account.variable for account in self.accounts):
            choices.append(Choice("X", "Sign out", self.leave_account))
        super().__init__(
            "Safari Fed",
            [
                *choices,
                Choice("S", "Sign in to a server", self.sign_in),
                Choice("D", "Demo, without an account", self.demo),
                Choice("F11", "Full screen", self.full_screen),
                Choice("Q", "Quit", self.leave),
            ],
        )

    def enter(self, account: Account) -> None:
        safe = "".join(c if c.isalnum() else "_" for c in account.name)
        marks = ReadMarks(data_folder("fed") / f"read_{safe}.json")
        self.open(Mailboxes(Session(account.source(), marks)))

    def demo(self) -> None:
        self.open(Mailboxes(Session(DemoSource(), ReadMarks())))

    def sign_in(self) -> None:
        self.ask("Which server?", self._server, "mastodon.social")

    def _server(self, server: str) -> None:
        self.work("Calling the server", partial(SignIn, server), self._ask_code)

    def _ask_code(self, attempt: SignIn) -> None:
        _browse(self, attempt.page)
        self.ask("Code from the browser?", partial(self._code, attempt))

    def _code(self, attempt: SignIn, code: str) -> None:
        if code.strip():
            self.work("Signing in", partial(attempt.finish, code), self._signed_in)

    def _signed_in(self, account: Account) -> None:
        self.load()
        self.enter(account)

    def leave_account(self) -> None:
        mine = [account for account in self.accounts if not account.variable]
        self.open(
            Picker("Sign out", mine, lambda a, width: elide(a.name, width)),
            lambda account: self.confirm(
                f"Sign out {account.name}?", partial(self._sign_out, account)
            ),
        )

    def _sign_out(self, account: Account) -> None:
        def done(message: str) -> None:
            self.load()
            self.say(message)

        self.work(
            "Signing out",
            partial(sign_out, account),
            lambda _: done("Signed out"),
            lambda error: done(str(error)),
        )

    def leave(self) -> None:
        self.app.quit()


def _demo_screens(make: Callable[[Session], list[Screen]]) -> list[Screen]:
    source: Source = DemoSource()
    session = Session(source, ReadMarks())
    session.add_newest("Home", source.page("Home"))
    return make(session)


def samples() -> list[Screen]:
    def make(session: Session) -> list[Screen]:
        home = Mailbox(session, "Home")
        posts = session.source.thread(home.list.items[-1])
        return [
            home,
            PostReader(session, home.list),
            Compose(DemoSource(), reply_to="bram@sectors.example"),
            Thread(session, posts, posts[0]),
            Mailboxes(session),
        ]

    return _demo_screens(make)


def build(path: Path | None = None) -> App:
    start = Start()
    app = App("Safari Fed", start)
    if len(start.accounts) == 1:
        start.enter(start.accounts[0])
    return app


APP = AppInfo("Safari Fed", "Read Mastodon", build)


def main() -> None:
    run(build())
