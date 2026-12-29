"""Run BASIC programs on the emulated Atari and collect what they print. See ops/basic.md.

Runs in the container: ask.py questions.py answers.json
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

EMULATOR = (
    "-xl -xl-rev altirra -basic-rev altirra -basic -hreadwrite".split()  # noqa: SIM905
)


def ask(name: str, source: str) -> tuple[str, str]:
    folder = pathlib.Path(tempfile.mkdtemp())
    disk, home = folder / "h", folder / "home"
    disk.mkdir()
    home.mkdir()
    lines = [
        '1 OPEN #7,8,0,"H1:OUT.TXT"',
        "2 TRAP 32000",
        *source.split("\n"),
        '31990 PRINT #7;"[END]":CLOSE #7:END',
        '32000 PRINT #7;"[ERROR ";PEEK(195);" LINE ";PEEK(186)+256*PEEK(187);"]"',
        "32001 CLOSE #7:END",
    ]
    program = b"".join(line.encode("latin-1") + b"\x9b" for line in lines)
    (disk / "P.LST").write_bytes(program)
    out = disk / "OUT.TXT"
    subprocess.run(
        ["judge", "12000", str(out), *EMULATOR, "-H1", str(disk)],
        cwd=folder,
        env={**os.environ, "HOME": str(home), "LOADING": "400"},
        capture_output=True,
        timeout=200,
        check=False,
    )
    answer = out.read_bytes() if out.exists() else b"[NOTHING]"
    shutil.rmtree(folder)
    return name, answer.replace(b"\x9b", b"\n").decode("latin-1")


def main() -> None:
    questions: dict[str, dict[str, str]] = {}
    exec(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"), questions)  # noqa: S102
    asked = questions["QUESTIONS"]
    with ThreadPoolExecutor(8) as pool:
        answers = dict(pool.map(ask, asked, asked.values()))
    text = json.dumps(answers, indent=1, ensure_ascii=True)
    pathlib.Path(sys.argv[2]).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
