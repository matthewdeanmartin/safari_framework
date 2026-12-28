"""Safari Fed: Mastodon, calmly. Nothing is fetched until you ask."""

from __future__ import annotations

import webbrowser
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from pathlib import Path

from safari_apps.fed.accounts import Account, SignIn, accounts, sign_out
from safari_apps.fed.demo import DemoSource
from safari_apps.fed.drafts import Drafts
from safari_apps.fed.posts import (
    Found,
    NewPost,
    Page,
    Post,
    Profile,
    ReadMarks,
    Source,
    letters_used,
)
from safari_apps.fed.session import Session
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

MEASURE = 66


def _browse(screen: Screen, address: str) -> None:
    """Posts come from strangers: open web pages, and nothing else."""
    if not address.startswith(("https://", "http://")):
        screen.say("There is no web page for this")
    elif not webbrowser.open(address):
        screen.say("No browser could be started")


VISIBLE = {
    "public": "everyone",
    "unlisted": "everyone, quietly",
    "private": "followers",
    "direct": "only people named",
}


class Compose(EditorScreen):
    help_text = (
        "Write a post, then ^RETURN to publish it. ^S keeps it as a draft on this "
        "computer. ^T chooses who sees it, and ^N adds a content warning."
    )

    def __init__(
        self, session: Session, post: NewPost, title: str = "New post"
    ) -> None:
        super().__init__(title, post.text)
        self.editor.move(len(self.editor.lines) - 1, len(self.editor.lines[-1]))
        self.session = session
        self.post = post
        self.limit = 500

    def ask_limit(self) -> None:
        if writer := self.session.writer:
            self.work("Asking how long a post may be", writer.limit, self._limited)

    def _limited(self, limit: int) -> None:
        self.limit = limit

    def _left(self) -> int:
        return self.limit - letters_used(self.editor.text, self.post.warning)

    def status(self) -> str:
        left = self._left()
        count = f"{left} left" if left >= 0 else f"{-left} too many"
        warned = "warned, " if self.post.warning else ""
        return f"{warned}to {VISIBLE[self.post.visibility]}  {count}"

    @command("ctrl+enter", "Publish")
    def publish(self) -> None:
        if not self.editor.text.strip():
            self.say("Nothing to publish")
        elif self._left() < 0:
            self.say(f"Too long by {-self._left()}")
        else:
            who = VISIBLE[self.post.visibility]
            self.confirm(f"Publish this to {who}?", self._publish)

    def _publish(self) -> None:
        writer = self.session.writer
        if writer is None:
            return
        self.post.text = self.editor.text
        self.work("Publishing", partial(writer.publish, self.post), self._published)

    def _published(self, made: Post) -> None:
        self.editor.modified = False
        try:
            self.session.drafts.drop(self.post)
        except OSError as error:
            self.say(f"Published, but the draft remains: {error.strerror}")
        else:
            self.say("Published")
        self.close(made)

    @command("ctrl+s", "Save")
    def save(self) -> None:
        self.post.text = self.editor.text
        try:
            self.session.drafts.keep(self.post)
        except OSError as error:
            self.say(f"Not saved: {error.strerror}")
            return
        self.editor.modified = False
        self.say("Saved in Drafts")

    @command("ctrl+t", "Who sees")
    def who_sees(self) -> None:
        def choose(visibility: str) -> None:
            self.post.visibility = visibility

        keys = {"E": "public", "Q": "unlisted", "F": "private", "N": "direct"}
        labels = {"E": "Everyone", "Q": "Quietly", "F": "Followers", "N": "Named only"}
        self.choose(
            "Who may see it?",
            [Choice(k, labels[k], partial(choose, keys[k])) for k in keys],
        )

    @command("ctrl+n", "Warning")
    def warn(self) -> None:
        def set_warning(words: str) -> None:
            self.post.warning = words.strip()

        self.ask("Content warning?", set_warning, self.post.warning)


def compose(screen: Screen, session: Session, post: NewPost, title: str) -> None:
    page = Compose(session, post, title)
    screen.open(page)
    page.ask_limit()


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
        if post is not None:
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

    @command("w", "Who")
    def who(self) -> None:
        show_profile(self, self.session, self.post.author)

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
        """Starts with the same audience and warning, and names everyone involved."""
        post = self.post
        name = self.session.source.name
        me = {"you", name, name.partition("@")[0]}
        people = dict.fromkeys([post.author, *post.mentions])
        text = "".join(f"@{person} " for person in people if person not in me)
        new = NewPost(text, post.id, post.visibility, post.warning)
        compose(self, self.session, new, f"Reply to {post.author}")

    def _change(
        self, act: Callable[[Post, bool], None], on: bool, done: Callable[[], None]
    ) -> None:
        """Tell the server first, and show the change once it agrees."""
        post = self.post

        def agreed(_: None) -> None:
            done()
            if self.post is post:
                self.show(reveal=True)

        self.work("Telling the server", partial(act, post, on), agreed)

    @command("f", "Favorite")
    def favorite(self) -> None:
        post, on = self.post, not self.post.favorite

        def done() -> None:
            post.favorite = on
            post.favorites += 1 if on else -1

        if writer := self.session.writer:
            self._change(writer.set_favorite, on, done)

    @command("b", "Boost")
    def boost(self) -> None:
        post, on = self.post, not self.post.boosted
        if post.private:
            self.say("This post is not public, so it cannot be boosted")
            return

        def done() -> None:
            post.boosted = on
            post.boosts += 1 if on else -1

        if writer := self.session.writer:
            self._change(writer.set_boost, on, done)

    @command("s", "Save")
    def save(self) -> None:
        post, on = self.post, not self.post.saved

        def done() -> None:
            post.saved = on
            self.say("Saved" if on else "No longer saved")

        if writer := self.session.writer:
            self._change(writer.set_saved, on, done)


class PersonScreen(Screen):
    help_text = "Someone's profile. RETURN shows their posts."

    def __init__(self, session: Session, person: Profile) -> None:
        self.session = session
        self.person = person
        self.title = person.author
        self.show()

    def show(self) -> None:
        person = self.person
        name = person.name or person.author
        page = [Paragraph(name, ((0, len(name), "bold"),)), Paragraph()]
        page += [Paragraph(line) for line in person.about.split("\n")]
        page += [Paragraph(), *(Paragraph(f"{k}: {v}") for k, v in person.facts)]
        page += [Paragraph(f"[{n}] {link}") for n, link in enumerate(person.links, 1)]
        counts = (
            f"{person.posts} posts   {person.following} following   "
            f"{person.followers} followers"
        )
        page += [Paragraph(), Paragraph(counts)]
        if person.followed:
            page.append(Paragraph("You follow them"))
        self.view = TextView(page, MEASURE)

    def draw(self, area: Area) -> None:
        self.view.draw(area)

    def on_key(self, key: Key) -> None:
        self.view.on_key(key)

    def bindings(self) -> list[Choice]:
        writes = self.session.source.writes
        return [c for c in super().bindings() if writes or c.key != "f"]

    @command("enter", "Posts")
    def posts(self) -> None:
        open_mailbox(self, self.session, f"@{self.person.author}")

    @command("f", "Follow")
    def follow(self) -> None:
        person, on = self.person, not self.person.followed

        def done(_: None) -> None:
            person.followed = on
            self.show()

        def tell() -> None:
            if writer := self.session.writer:
                act = partial(writer.set_follow, person, on)
                self.work("Telling the server", act, done)

        self.confirm(f"{'Follow' if on else 'Unfollow'} {person.author}?", tell)

    @command("o", "Open")
    def browse(self) -> None:
        _browse(self, self.person.url)


def show_profile(screen: Screen, session: Session, person: str) -> None:
    screen.work(
        "Looking them up",
        partial(session.source.profile, person),
        lambda found: screen.open(PersonScreen(session, found)),
    )


def open_mailbox(screen: Screen, session: Session, box: str) -> None:
    mailbox = Mailbox(session, box)
    screen.open(mailbox)
    mailbox.begin()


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
        open_mailbox(self, self.session, self.session.source.boxes[self.list.index])

    @command("f", "Find")
    def find(self) -> None:
        self.ask("Find whom, or #what?", self._find)

    def _find(self, words: str) -> None:
        words = words.strip()
        if words.startswith("#") and len(words) > 1:
            open_mailbox(self, self.session, words)
        elif words:
            job = partial(self.session.source.search, words)
            self.work("Searching", job, self._found)

    def _found(self, found: Found) -> None:
        if not (found.people or found.tags):
            self.say("Nobody and nothing by that name")
            return

        def go(name: str) -> None:
            if name.startswith("#"):
                open_mailbox(self, self.session, name)
            else:
                show_profile(self, self.session, name[1:])

        self.open(Picker("Found", [*found.people, *found.tags]), go)

    @command("c", "Compose")
    def compose(self) -> None:
        compose(self, self.session, NewPost(""), "New post")

    @command("d", "Drafts")
    def drafts(self) -> None:
        if not self.session.drafts.posts:
            self.say("No drafts")
            return

        def row(post: NewPost, width: int) -> str:
            return elide(" ".join(post.text.split()) or "(empty)", width)

        self.open(
            Picker("Drafts", self.session.drafts.posts, row),
            lambda post: compose(self, self.session, replace(post), "Draft"),
        )

    def bindings(self) -> list[Choice]:
        writes = self.session.source.writes
        return [c for c in super().bindings() if writes or c.key not in "cd"]


class Start(Menu):
    help_text = (
        "Sign in to read, and the server is asked for permission to read and nothing "
        "more. Sign in to post, and Fed can also publish, favorite, boost, save and "
        "follow. The sign-in is kept in your system's credential store."
    )

    def __init__(self) -> None:
        self.load()

    def load(self) -> None:
        """Make the menu again, with the accounts there are now."""
        self.accounts = accounts()
        choices = [
            Choice(
                str(n),
                account.name + ("" if account.writes else " (reading)"),
                partial(self.enter, account),
            )
            for n, account in enumerate(self.accounts[:9], start=1)
        ]
        if any(not account.variable for account in self.accounts):
            choices.append(Choice("X", "Sign out", self.leave_account))
        super().__init__(
            "Safari Fed",
            [
                *choices,
                Choice("S", "Sign in to read", partial(self.sign_in, False)),
                Choice("P", "Sign in to read and post", partial(self.sign_in, True)),
                Choice("D", "Demo, without an account", self.demo),
                Choice("F11", "Full screen", self.full_screen),
                Choice("Q", "Quit", self.leave),
            ],
        )

    def enter(self, account: Account) -> None:
        safe = "".join(c if c.isalnum() else "_" for c in account.name)
        marks = ReadMarks(data_folder("fed") / f"read_{safe}.json")
        drafts = Drafts(data_folder("fed") / f"drafts_{safe}.json")
        self.open(Mailboxes(Session(account.source(), marks, drafts)))

    def demo(self) -> None:
        self.open(Mailboxes(Session(DemoSource(), ReadMarks(), Drafts())))

    def sign_in(self, writes: bool) -> None:
        self.ask("Which server?", partial(self._server, writes), "mastodon.social")

    def _server(self, writes: bool, server: str) -> None:
        job = partial(SignIn, server, writes)
        self.work("Calling the server", job, self._ask_code)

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
    session = Session(source, ReadMarks(), Drafts())
    session.add_newest("Home", source.page("Home"))
    return make(session)


def samples() -> list[Screen]:
    def make(session: Session) -> list[Screen]:
        home = Mailbox(session, "Home")
        posts = session.source.thread(home.list.items[-1])
        return [
            home,
            PostReader(session, home.list),
            Compose(session, NewPost("@bram@sectors.example "), "Reply to bram"),
            PersonScreen(session, session.source.profile("bram@sectors.example")),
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


ART = """
..111111111111..
.1............1.
1..22......22..1
1..22......22..1
1..............1
1...3......3...1
.1...333333...1.
..1111111.1111..
.........1.1....
..........11....
"""

APP = AppInfo("Safari Fed", "Mastodon, calmly", build, art=ART)


def main() -> None:
    run(APP.start())
