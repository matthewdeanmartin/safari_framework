from safari_apps.widgets.app import PAGES, build
from safari_ui.testing import Robot


def test_next_next_next_visits_every_page():
    robot = Robot(build()).press("n")
    for number in range(1, len(PAGES) + 1):
        assert robot.lines[0].endswith(f"{number}/{len(PAGES)}")
        robot.press("ctrl+n")
    assert "last one" in robot.lines[22]
    robot.press(*["esc"] * len(PAGES))
    assert robot.lines[0].startswith(" Widget tour")


def test_every_part_and_kit_screen_is_on_the_tour():
    """A new widget must join the tour."""
    from pathlib import Path

    import safari_apps.widgets.app as tour
    from safari_ui import forms, kit, parts

    source = Path(tour.__file__).read_text(encoding="utf-8")
    skipped = {"wrap", "Row", "Field", "TextEdit"}  # inside other widgets
    for module in (forms, kit, parts):
        for name in set(module.__all__) - skipped:
            assert name in source, name


def test_pictures_replace_the_letters():
    robot = Robot(build()).press("l", *["down"] * 16, "enter", "p")
    assert robot.app.render().picture is not None
    robot.press("space")
    assert robot.app.render().picture is None
