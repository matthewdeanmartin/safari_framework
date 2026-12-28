"""Safari Fed against a real HTTP server on this computer (mastodon_mock)."""

import inspect

import pytest
from mastodon_mock.config import SeedAccount, SeedConfig, SeedFollow, SeedStatus
from mastodon_mock.testing import MockServer

from safari_apps.fed import app as fed
from safari_apps.fed import server as server_module
from safari_apps.fed.drafts import Drafts
from safari_apps.fed.posts import FedProblem, NewPost, ReadMarks
from safari_apps.fed.server import ServerSource
from safari_apps.fed.session import Session
from safari_apps.fed.writing import WritingServerSource
from safari_ui.testing import Robot

SEED = SeedConfig(
    accounts=[
        SeedAccount(username="me", display_name="Me", access_token="mine"),
        SeedAccount(username="friend", display_name="A Friend 🎉", access_token="f"),
    ],
    follows=[SeedFollow(follower="me", following="friend")],
    statuses=[
        *[SeedStatus(account="friend", text=f"post number {n}") for n in range(50)],
        SeedStatus(account="friend", text="a question for all", ref="q"),
        SeedStatus(account="friend", text="@me an answer", reply_to="q"),
    ],
)


@pytest.fixture(scope="module")
def base_url():
    with MockServer(seed=SEED) as server:
        yield server.base_url


@pytest.fixture
def source(base_url):
    return ServerSource("me", base_url, lambda: "mine")


def test_home_and_older_posts(source):
    page = source.page("Home")
    assert len(page.posts) == 40
    assert page.posts[0].text == "@me an answer"
    assert page.posts[0].name == "A Friend :party popper:"
    older = source.page("Home", page.more)
    assert older.posts
    assert not {p.entry for p in page.posts} & {p.entry for p in older.posts}


def test_other_boxes_can_be_read(source):
    source.page("Mentions")
    assert source.page("Saved").posts == []


def test_thread(source):
    answer = source.page("Home").posts[0]
    found = source.thread(answer)
    assert [(p.text, p.depth) for p in found] == [
        ("a question for all", 0),
        ("@me an answer", 1),
    ]


def test_a_wrong_token_is_explained(base_url):
    with pytest.raises(FedProblem, match="did not accept the sign-in"):
        ServerSource("me", base_url, lambda: "wrong").page("Home")


def test_no_connection_is_explained():
    with pytest.raises(FedProblem, match="Cannot reach"):
        ServerSource("me", "http://127.0.0.1:9", lambda: "x").page("Home")


def test_the_whole_way_through_the_app(source):
    robot = Robot(fed.build())
    robot.app.open(fed.Mailboxes(Session(source, ReadMarks(), Drafts())))
    robot.press("enter").wait()
    assert robot.lines[22] == "40 more"
    robot.press("m").wait()
    assert robot.lines[22] == "12 older"
    robot.press("home", "enter")
    assert "@me an answer" in robot.text
    assert "Reply" not in robot.lines[23]
    robot.press("r", "f", "b", "s", "t").wait()
    assert robot.lines[0].startswith(" Thread")


def test_the_server_code_cannot_write():
    code = inspect.getsource(server_module)
    for word in (
        "status_post",
        "favourite(",
        "reblog(",
        "bookmark(",
        "account_follow",
        "_set(",
    ):
        assert word not in code


def test_profile_search_and_a_persons_posts(source):
    person = source.profile("friend")
    assert (person.author, person.followed) == ("friend", True)
    assert "@friend" in source.search("friend").people
    assert source.page("@friend").posts[0].author == "friend"
    with pytest.raises(FedProblem, match="no longer there"):
        source.profile("nobody_at_all")


def test_writing():
    """Everything that can change something, on a mock server of its own."""
    with MockServer(seed=SEED) as server:
        write_everything(server.base_url)


def write_everything(base_url):
    writer = WritingServerSource("me", base_url, lambda: "mine")
    assert writer.limit() >= 500
    question = next(p for p in writer.page("Home").posts if p.text.startswith("a ques"))
    new = NewPost("my answer", question.id, "unlisted", "Opinion")
    made = writer.publish(new)
    assert (made.text, made.reply_to) == ("my answer", question.id)
    assert (made.visibility, made.warning) == ("unlisted", "Opinion")
    for act, field in (
        (writer.set_favorite, "favorite"),
        (writer.set_boost, "boosted"),
        (writer.set_saved, "saved"),
    ):
        for on in (True, False):
            act(question, on)
            again = next(p for p in writer.thread(question) if p.id == made.id)
            assert again
            fresh = [p for p in writer.page("@friend").posts if p.id == question.id]
            assert getattr(fresh[0], field) is on
    friend = writer.profile("friend")
    writer.set_follow(friend, False)
    assert not writer.profile("friend").followed
    writer.set_follow(friend, True)
    assert writer.profile("friend").followed
