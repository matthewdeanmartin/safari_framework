import json
from datetime import UTC, datetime, timedelta
from typing import ClassVar

import pytest

from safari_apps.fed import accounts as accounts_module
from safari_apps.fed import app as fed
from safari_apps.fed.accounts import Account, SignIn, accounts, clean_server, sign_out
from safari_apps.fed.drafts import Drafts
from safari_apps.fed.posts import (
    FedProblem,
    NewPost,
    Page,
    Post,
    ReadMarks,
    letters_used,
    read_html,
)
from safari_apps.fed.server import to_post
from safari_apps.fed.session import Session
from safari_ui.testing import Robot


def demo():
    return Robot(fed.build()).press("d")


def home():
    return demo().press("enter").wait()


# -- the demo ----------------------------------------------------------------


def test_reading_marks_posts_read_and_next_moves_on():
    robot = home()
    assert robot.lines[0].endswith("6 new")
    robot.press("enter", "n")
    assert robot.lines[0].startswith(" bram@")
    robot.press("esc")
    assert robot.lines[0].endswith("4 new")
    assert "bram" in robot.inverse[0]  # the index follows the reader


def test_all_read():
    robot = home().press("a")
    assert robot.lines[22] == "You are all caught up"
    assert robot.lines[0].endswith("all read")


def test_content_warnings_hide_the_post_until_asked():
    robot = home()
    assert "hawk" not in robot.text
    robot.press("down", "down", "down", "enter")
    assert "Content warning: Bird death" in robot.text
    assert "hawk" not in robot.text
    robot.press("v")
    assert "hawk" in robot.text


def test_thread_opens_at_the_post():
    robot = home().press("end", "enter", "t").wait()
    assert robot.lines[0].startswith(" Thread")
    assert "bram" in robot.lines[1]
    assert "   @bram" in robot.lines[2]


def test_publishing_asks_first():
    robot = demo().press("c").wait().type("Hello").press("ctrl+enter")
    assert robot.lines[22] == "Publish this to everyone?"
    robot.press("n")
    assert robot.lines[1] == "Hello"
    robot.press("ctrl+enter", "y").wait()
    assert robot.lines[22] == "Published"
    robot.press("enter").wait()
    assert "Hello" in robot.lines[1]


def test_too_long_is_refused():
    robot = demo().press("c").wait()
    robot.app.screen.editor.insert("x" * 503)
    robot.press("ctrl+enter")
    assert robot.lines[0].endswith("3 too many")
    assert robot.lines[22] == "Too long by 3"


def test_letters_are_counted_as_mastodon_does():
    assert letters_used("see https://example.com/" + "x" * 80) == 27
    assert letters_used("@me@a.very.long.server.example hi") == 6
    assert letters_used("a@b.example", "cw") == 13


def test_a_draft_is_kept_once_and_goes_when_published():
    robot = demo().press("c").wait().type("One").press("ctrl+s").type("!")
    robot.press("ctrl+s", "esc", "d")
    assert robot.lines[1:3] == ["One!", ""]
    robot.press("enter").wait().press("ctrl+enter", "y").wait().press("d")
    assert robot.lines[22] == "No drafts"


def test_drafts_survive_a_restart_and_damage(tmp_path):
    path = tmp_path / "d.json"
    Drafts(path).keep(NewPost("words", "7", "private", "cw"))
    (kept,) = Drafts(path).posts
    assert (kept.text, kept.reply_to, kept.visibility) == ("words", "7", "private")
    path.write_text('[{"odd": 1}]')
    assert Drafts(path).posts == []


def test_audience_and_warning():
    robot = demo().press("c").wait().press("ctrl+t", "f", "ctrl+n")
    robot.type("Cats").press("enter").type("x")
    assert "warned, to followers" in robot.lines[0]
    robot.press("ctrl+enter")
    assert robot.lines[22] == "Publish this to followers?"


def test_a_reply_keeps_audience_and_warning_and_names_everyone():
    robot = home()
    post = robot.app.screen.list.items[0]
    post.visibility, post.warning, post.mentions = "private", "Sea", ("you", "bram@b.c")
    robot.press("enter", "r").wait()
    assert robot.lines[1] == "@marguerite@tidepool.example @bram@b.c"
    assert "warned, to followers" in robot.lines[0]


def test_a_retry_is_recognized_but_an_edit_is_new():
    post = NewPost("a")
    first = post.fingerprint
    assert post.fingerprint == first
    post.text = "b"
    assert post.fingerprint != first != NewPost("a").fingerprint


def test_a_failed_publish_keeps_the_text(monkeypatch):
    def fail(self, post):
        raise FedProblem("Cannot reach example.social")

    monkeypatch.setattr("safari_apps.fed.demo.DemoSource.publish", fail)
    robot = demo().press("c").wait().type("Hello").press("ctrl+enter", "y").wait()
    assert robot.lines[22] == "Cannot reach example.social"
    assert robot.lines[1] == "Hello"
    assert robot.app.screen.unsaved()


def test_favorite_can_be_taken_back_and_private_posts_are_not_boosted():
    robot = home().press("enter", "f").wait()
    assert "42 favorites (you)" in robot.text
    robot.press("f").wait()
    assert "41 favorites" in robot.text
    robot.app.screen.post.visibility = "private"
    robot.press("b")
    assert "cannot be boosted" in robot.lines[22]


def test_profile_posts_and_follow():
    robot = home().press("down", "enter", "w").wait()
    assert "You follow them" in robot.text
    robot.press("f", "y").wait()
    assert "You follow them" not in robot.text
    robot.press("enter").wait()
    assert robot.lines[0].startswith(" @bram@sectors.example")
    assert len([line for line in robot.lines[1:22] if "bram" in line]) == 2


def test_find_people_and_tags():
    robot = demo().press("f").type("kest").press("enter").wait()
    assert robot.lines[1] == "@kestrel@birds.example"
    robot.press("enter").wait()
    assert robot.lines[0].startswith(" kestrel@birds.example")
    robot.press("esc", "f").type("#atari").press("enter").wait()
    assert "1050 drive" in robot.lines[1]
    robot.press("esc", "f").type("zzz").press("enter").wait()
    assert robot.lines[22] == "Nobody and nothing by that name"


# -- reading posts -----------------------------------------------------------


def test_html_from_mastodon():
    text, links = read_html(
        '<p>Hi <span class="h-card"><a href="https://a.b/@x" class="u-url mention">@'
        '<span>x</span></a></span>, see <a href="https://example.com/a/long/path">'
        '<span class="invisible">https://</span><span class="ellipsis">example.com/a'
        '</span><span class="invisible">/long/path</span></a></p><p>Two<br>three &amp; '
        '<a href="javascript:alert(1)">bad</a> 🎉</p>'
    )
    assert text == "Hi @x, see example.com/a… [1]\n\nTwo\nthree & bad :party popper:"
    assert links == ("https://example.com/a/long/path",)


def status(**changes):
    base = {
        "id": 7,
        "account": {"acct": "a@b.c", "display_name": "A"},
        "content": "<p>x</p>",
        "visibility": "public",
    }
    return base | changes


def test_boosts_polls_and_filters():
    outer = status(id=9, reblog=status(id=3), account={"acct": "booster"})
    post = to_post(outer)
    assert (post.id, post.entry, post.boosted_by) == ("3", "9", "booster")
    poll = {"options": [{"title": "Yes", "votes_count": 3}, {"title": "No"}]}
    assert to_post(status(poll=poll)).poll == ("Poll, 3 votes", "100%  Yes", "  0%  No")
    rule = {"filter": {"filter_action": "hide", "title": "t"}}
    assert to_post(status(filtered=[rule])) is None
    rule["filter"]["filter_action"] = "warn"
    assert to_post(status(filtered=[rule])).warning == "Filtered: t"


def test_age():
    now = datetime.now(UTC)
    ages = [
        Post("1", "a", "", created=now - timedelta(minutes=m)).age(now)
        for m in (0, 5, 90, 3000)
    ]
    assert ages == ["now", "5m", "1h", "2d"]


def posts(*numbers):
    return [Post(str(n), "a", f"post {n}") for n in numbers]


def test_pages_join_up_or_start_again():
    session = Session(None, ReadMarks(), Drafts())
    session.add_newest("Home", Page(posts(5, 4), "older than 4"))
    assert session.add_newest("Home", Page(posts(7, 6, 5), "older than 5")) == 2
    assert [p.id for p in session.posts("Home")] == ["7", "6", "5", "4"]
    assert session.pages["Home"].more == "older than 4"
    session.add_newest("Home", Page(posts(20, 19), "older than 19"))  # a gap
    assert [p.id for p in session.posts("Home")] == ["20", "19"]
    session.add_older("Home", Page(posts(19, 18), None))
    assert [p.id for p in session.posts("Home")] == ["20", "19", "18"]


def test_read_marks_are_remembered_and_survive_damage(tmp_path):
    path = tmp_path / "x" / "marks.json"
    marks = ReadMarks(path)
    marks.read_all("Home", posts(9, 10))
    marks.read(posts(12)[0])
    marks.save()
    again = ReadMarks(path)
    new = [again.is_new("Home", post) for post in posts(9, 10, 11, 12, 100)]
    assert new == [False, False, True, False, True]
    path.write_text("[]")
    assert ReadMarks(path).is_new("Home", posts(1)[0])


def test_new_posts_do_not_replace_the_one_being_read():
    robot = home().press("down", "enter")
    title = robot.lines[0]
    mailbox = robot.app.screens[2]
    mailbox.session.source.all.insert(0, Post("200", "new", "fresh"))
    mailbox.get_new()
    robot.wait()
    assert robot.lines[0].split()[0] == title.split()[0]
    assert "3/7" in robot.lines[0]


def test_only_web_pages_are_opened(monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url) or True)
    robot = home()
    first = robot.app.screen.list.items[0]
    first.url = "file:///C:/Windows/notepad.exe"
    robot.press("enter", "o")
    assert opened == []
    first.url = "https://ok.example/1"
    robot.press("o")
    assert opened == ["https://ok.example/1"]


# -- accounts ----------------------------------------------------------------


@pytest.mark.parametrize(
    "typed", ["Example.social", "https://example.social/about", "@me@example.social"]
)
def test_server_names(typed):
    assert clean_server(typed) == "example.social"


@pytest.mark.parametrize("typed", ["", "localhost", "a b.c", "x.y:80", "http://x.y"])
def test_bad_server_names(typed):
    with pytest.raises(FedProblem):
        clean_server(typed)


def test_accounts_from_the_environment(monkeypatch):
    monkeypatch.setenv("MASTODON_ID_MAIN_BASE_URL", "https://example.social/")
    monkeypatch.setenv("MASTODON_ID_MAIN_ACCESS_TOKEN", "sesame")
    monkeypatch.setenv("MASTODON_ID_BAD_BASE_URL", "http://plain.example")
    monkeypatch.setenv("MASTODON_ID_BAD_ACCESS_TOKEN", "sesame")
    (account,) = accounts()
    assert account.name == "main on example.social"
    assert "sesame" not in repr(account)
    robot = Robot(fed.build())  # a single account opens at once, fetching nothing
    assert "main on example.social" in robot.lines[0]


class FakeMastodon:
    asked: ClassVar[list] = []

    def __init__(self, **how):
        self.how = how

    @classmethod
    def create_app(cls, name, scopes, **how):
        cls.asked.append(scopes)
        return "id", "secret"

    def auth_request_url(self, scopes, redirect_uris):
        self.asked.append(scopes)
        return "https://example.social/oauth"

    def log_in(self, code, scopes, redirect_uri):
        self.asked.append(scopes)
        return f"token-for-{code}"

    def account_verify_credentials(self):
        return {"username": "me"}

    def revoke_access_token(self):
        self.asked.append(["revoked", self.how["access_token"]])


WRITING = "read write:statuses write:favourites write:bookmarks write:follows"


@pytest.mark.parametrize(("key", "scopes"), [("s", "read"), ("p", WRITING)])
def test_signing_in_and_out(monkeypatch, fake_keyring, private_home, key, scopes):
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url) or True)
    monkeypatch.setattr(accounts_module, "Mastodon", FakeMastodon)
    FakeMastodon.asked.clear()
    robot = Robot(fed.build()).press(key, *["backspace"] * 20)
    robot.type("example.social").press("enter").wait()
    assert opened == ["https://example.social/oauth"]
    robot.type("abc").press("enter").wait()
    assert "me@example.social" in robot.lines[0]
    assert FakeMastodon.asked == [scopes.split()] * 3
    assert ("Compose" in robot.lines[23]) == (key == "p")
    (account,) = accounts()  # and it is still so after a restart
    assert account.writes == account.source().writes == (key == "p")

    kept = json.loads(fake_keyring.get_password("safari-fed", "me@example.social"))
    assert kept["token"] == "token-for-abc"
    for path in private_home.rglob("*"):
        assert path.is_dir() or "token-for" not in path.read_text()

    robot.press("esc", "x", "enter", "y").wait()
    assert robot.lines[22] == "Signed out"
    assert FakeMastodon.asked[-1] == ["revoked", "token-for-abc"]
    assert accounts() == []
    assert fake_keyring.kept == {}


def test_a_lost_token_is_explained():
    robot = Robot(fed.build())
    robot.app.screen.enter(Account("me@example.social", "https://example.social"))
    robot.press("enter").wait()
    assert robot.lines[22] == "The sign-in is gone. Please sign in again"


def test_sign_out_without_a_token():
    sign_out(Account("gone@example.social", "https://example.social"))


def test_sign_in_refuses_odd_servers():
    with pytest.raises(FedProblem):
        SignIn("not a server")
