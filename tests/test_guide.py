"""The example in the guide is what LLMs copy, so it has to work."""

import re
from importlib import resources

from safari_ui.testing import Robot


def test_the_whole_app_in_the_guide_works():
    guide = (resources.files("safari_ui") / "APP_GUIDE.md").read_text(encoding="utf-8")
    code = next(
        c for c in re.findall(r"```python\n(.*?)```", guide, re.DOTALL) if "run(" in c
    )
    names = {"__name__": "guide_example"}
    exec(code, names)  # noqa: S102 - our own file
    robot = Robot(names["build"]()).press("a").type("Tea").press("enter")
    assert robot.lines[22] == "Added Tea"
    assert robot.lines[3] == "Tea"
    robot.press("end", "d", "y")
    assert "Tea" not in robot.text


def test_the_design_document_lists_every_shared_key():
    from pathlib import Path

    from safari_ui.check import SHARED_KEYS
    from safari_ui.keys import key_label

    design = Path(__file__).parents[1] / "spec" / "DESIGN.md"
    text = design.read_text(encoding="utf-8")
    assert [k for k in SHARED_KEYS if f"`{key_label(k)}`" not in text] == []
