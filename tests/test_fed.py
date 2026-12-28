from safari_apps.fed.app import build
from safari_apps.fed.posts import LIMIT, demo_mail
from safari_ui.testing import Robot


def home():
    return Robot(build()).press("enter")


def test_reading_marks_posts_read_and_next_moves_on():
    robot = home()
    assert robot.lines[0].endswith("4 new")
    robot.press("enter", "n")
    assert robot.lines[0].startswith(" bram@")
    robot.press("esc")
    assert robot.lines[0].endswith("2 new")
    assert robot.inverse[0].startswith("bram")  # the index follows the reader


def test_content_warnings_hide_the_post_until_asked():
    robot = home()
    assert "hawk" not in robot.text
    robot.press("down", "down", "down", "enter")
    assert "Content warning: Bird death" in robot.text
    assert "hawk" not in robot.text
    robot.press("v")
    assert "hawk" in robot.text


def test_favorite_can_be_taken_back():
    robot = home().press("enter", "f")
    assert "42 favorites (you)" in robot.text
    robot.press("f")
    assert "41 favorites" in robot.text


def test_publishing_asks_first():
    robot = Robot(build()).press("c").type("Hello").press("ctrl+enter")
    assert robot.lines[22] == "Publish this post?"
    robot.press("n")
    assert robot.lines[1] == "Hello"
    robot.press("ctrl+enter", "y", "enter")
    assert "Hello" in robot.lines[1]


def test_too_long_is_refused():
    robot = Robot(build()).press("c")
    robot.app.screen.editor.insert("x" * (LIMIT + 3))
    robot.press("ctrl+enter")
    assert robot.lines[0].endswith("3 too many")
    assert robot.lines[22] == "Too long by 3"


def test_a_draft_is_kept_once_and_can_be_published():
    mail = demo_mail()
    robot = Robot(build())
    robot.app.screen.mail = mail
    robot.press("c").type("One").press("ctrl+s").type("!").press("ctrl+s", "esc")
    drafts = [post.text for post in mail.box("Drafts")]
    assert drafts[0] == "One!"
    assert len(drafts) == 2
