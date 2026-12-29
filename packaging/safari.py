"""What the standalone program runs: Safari DOS.

``Safari.exe --check result.json`` starts every app without a window and writes down
what happened. The release uses it to refuse a build with something missing.
"""

import json
import sys
from pathlib import Path


def check(result: Path) -> None:
    from safari_apps.writer.spelling import make_speller
    from safari_ui.apps import find_apps
    from safari_ui.testing import Robot

    problems = []
    found = find_apps()
    for app in found:
        if app.info is None:
            problems.append(f"{app.entry}: {app.problem}")
        elif not Robot(app.info.start()).lines[0]:
            problems.append(f"{app.entry}: draws nothing")
    if len(found) < 8:
        problems.append(f"only {len(found)} apps were found")
    speller = make_speller(Path("no dictionary"))
    if speller is None or speller.knows("lettres") or not speller.knows("letters"):
        problems.append("spelling does not work")
    result.write_text(json.dumps(problems), encoding="utf-8")
    sys.exit(bool(problems))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        check(Path(sys.argv[2]))
    from safari_apps.dos.app import main

    main()
