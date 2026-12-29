"""Coverage by risk: more where a mistake loses someone's work.

Reads the report made by ``make coverage``. Raise a floor when the number has grown; never
lower one to get a change through.
"""

import json
import sys
from pathlib import Path

EVERY_FILE = 80
WORK_AT_STAKE = 95
CAREFUL = (
    "safari_apps/cards/cards.py",
    "safari_apps/dos/files.py",
    "safari_apps/fed/drafts.py",
    "safari_apps/fed/writing.py",
    "safari_apps/memo/app.py",
    "safari_apps/slides/deck.py",
    "safari_apps/writer/files.py",
    "safari_ui/folders.py",
    "safari_ui/parts.py",
    "safari_ui/recovery.py",
)


def main() -> int:
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    found = {
        name.replace("\\", "/"): entry["summary"]["percent_covered"]
        for name, entry in report["files"].items()
    }
    if gone := set(CAREFUL) - set(found):
        print(f"Not in the report: {sorted(gone)}. Was a file renamed?")
        return 1
    low = [
        f"{name}: {percent:.0f}%, and it needs {floor}%"
        for name, percent in sorted(found.items())
        if percent < (floor := WORK_AT_STAKE if name in CAREFUL else EVERY_FILE)
    ]
    print("\n".join(low) or "Coverage is above every floor")
    return 1 if low else 0


if __name__ == "__main__":
    sys.exit(main())
