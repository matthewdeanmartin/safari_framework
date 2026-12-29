"""Safari BASIC against an emulated Atari, and as an app.

``tests/basic/answers.json`` is what Altirra BASIC printed for each program in
``questions.py``. Where we differ on purpose, ``ON_PURPOSE`` says why.
"""

import json
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from safari_apps.basic.app import build
from safari_apps.basic.atascii import from_unicode, read_listing, to_unicode
from safari_apps.basic.demos import DEMOS
from safari_apps.basic.language import compile_line
from safari_apps.basic.machine import Machine
from safari_apps.basic.television import picture
from safari_apps.basic.tokens import read_saved
from safari_ui import Canvas, glyph, inverse_of
from safari_ui.testing import Robot

HERE = Path(__file__).parent / "basic"
sys.path.insert(0, str(HERE))
from questions import QUESTIONS

ANSWERS = json.loads((HERE / "answers.json").read_text(encoding="utf-8"))

ON_PURPOSE = {
    # Powers and angles that come out even are exact here. Altirra and the original each
    # had small errors of their own, and programs were written around them with INT(X+0.5).
    "powers": "4\n8\n9\n1\n1024\n100\n1\n0\n0.5\n125\n",
    "negative power": "4\n",
    "angles": "84147\n0.5 50000 45\n78539\n",
    "precedence": "4\n14\n20\n18\n64\n3\n5\n1\n1\n0\n1\n0\n1\n2\n-6\n5\n2\n1\n3\n1\n2\n5\n",
    # Altirra reads whatever is in memory; that cannot be right or wrong.
    "ASC of nothing": "0\n",
    # The manual says 6, out of data. Altirra goes on into other lines.
    "out of data": "[ERROR 6 LINE 10]\n",
    # On the Atari the cursor is really in memory, as an inverse letter.
    "screen memory": "33 0\n",
    # The question spoils the channel that the answer goes to.
    "channel open already": "[ERROR 129 LINE 10]\n",
}


def ask(source: str) -> str:
    """The same frame around the program as in scripts/atari_judge/ask.py."""
    machine = Machine()
    for line in (
        '1 OPEN #7,8,0,"H1:OUT.TXT"',
        "2 TRAP 32000",
        *source.split("\n"),
        '31990 PRINT #7;"[END]":CLOSE #7:END',
        '32000 PRINT #7;"[ERROR ";PEEK(195);" LINE ";PEEK(186)+256*PEEK(187);"]"',
        "32001 CLOSE #7:END",
    ):
        made = machine.enter_line(line)
        if made and made.wrong:  # ENTER leaves out what it cannot read
            del machine.lines[made.number]
    machine.run_command()
    machine.run(200)
    assert machine.state == "ready", machine.state
    return machine.disk.read("OUT.TXT").decode("latin-1").replace("\x9b", "\n")


@pytest.mark.parametrize("name", QUESTIONS)
def test_same_as_an_atari(name):
    wanted = ANSWERS[name]
    if name in ON_PURPOSE:
        wanted = ON_PURPOSE[name]
        wanted += "" if wanted.startswith("[ERROR") else "[END]\n"
        assert ANSWERS[name] != wanted, "no longer a difference: take it off the list"
    assert ask(QUESTIONS[name]) == wanted


def test_every_question_was_answered():
    assert set(QUESTIONS) == set(ANSWERS)


# -- files -------------------------------------------------------------------


def test_a_program_saved_by_an_atari():
    """saucer.bas is our own demo, kept with SAVE on the emulated Atari."""
    lines = read_saved((HERE / "saucer.bas").read_bytes())
    ours = DEMOS["flying-saucer"].read_text().strip().split("\n")

    def plain(line: str) -> str:
        return line.replace(" ", "")

    assert [plain(line) for line in lines[:-1]] == [plain(line) for line in ours]
    assert plain(lines[-1]) == (
        '200A=1.5E-07:B=-0.25:DIMZ$(9),T(3,4):Z$="\x01\xc1":T(1,2)=NOTAANDB<>2ORZ$>="A"'
        ":ONAGOSUB10,20:X=USR(1536,A):?#6;-A"
    )
    assert not any(
        line.wrong for line in Machine().load((HERE / "saucer.bas").read_bytes())
    )


@pytest.mark.parametrize("raw", [b"\0\0", b"\0\0" + b"\1" * 40, b"\0" * 300])
def test_damaged_files_are_explained(tmp_path, raw):
    path = tmp_path / "x.bas"
    path.write_bytes(raw)
    robot = Robot(build(path))
    assert robot.lines[0].startswith(" Safari BASIC")
    assert robot.lines[22].startswith("x.bas")


def test_listings_of_every_kind():
    wanted = ["10 PRINT", "20 REM \xc1"]
    assert read_listing(b"10 PRINT\x9b20 REM \xc1\x9b") == wanted
    assert read_listing(b"10 PRINT\r\n20 END\r\n") == ["10 PRINT", "20 END"]
    assert read_listing("10 PRINT\x9b20 REM \xc1\x9b".encode()) == wanted


def test_letters_go_to_unicode_and_back():
    every = "".join(chr(code) for code in range(256) if code != 0x9B)
    shown = to_unicode(every)
    assert len(set(shown)) == 255
    assert from_unicode(shown) == every
    assert to_unicode("\xc1") == inverse_of("A")


# -- the language ------------------------------------------------------------


@given(st.text(st.characters(max_codepoint=255), max_size=60))
def test_any_line_can_be_read_or_refused(text):
    compile_line(10, text)


@given(
    st.lists(
        st.sampled_from(
            [
                "A",
                "B$",
                "(",
                ")",
                "1",
                "2.5",
                '"X"',
                "+",
                "-",
                "*",
                "/",
                "^",
                "=",
                "<",
                ">",
                ",",
                ";",
                ":",
                "#",
                "PRINT",
                "IF",
                "THEN",
                "FOR",
                "TO",
                "STEP",
                "NEXT",
                "GOTO",
                "DIM",
                "LET",
                "NOT",
                "AND",
                "OR",
                "INT(",
                "LEN(",
                "CHR$(",
                "STR$(",
                "READ",
                "DATA",
                "ON",
                "GOSUB",
                "POKE",
                "PEEK(",
                "?",
            ]
        ),
        max_size=14,
    )
)
def test_any_words_can_run_or_fail(words):
    """Whatever is typed, there is an Atari error or a result, and never a crash."""
    machine = Machine()
    machine.enter_line("10 " + " ".join(words))
    machine.run_command()
    for _ in range(5):
        machine.run(0.2)
        for key in b"7\x9b":
            machine.press(key)


def test_kinder_than_an_atari_about_names():
    machine = Machine()
    machine.load(b"10 printer=5:notes=6\n20 print printer\n")
    machine.run_command()
    machine.run(1)
    assert not machine.message


def test_a_program_cannot_leave_its_disk():
    for name in ("D:../X", "D:C:X", "D:A/B", "D:\\X", "D:"):
        machine = Machine()
        machine.load(f'10 OPEN #1,8,0,"{name}"'.encode())
        machine.run_command()
        machine.run(1)
        assert "error 165" in machine.message
        assert machine.disk.names() == []


def test_machine_code_that_never_ends_is_stopped():
    machine = Machine()
    machine.load(b"10 POKE 1536,76:POKE 1537,0:POKE 1538,6:X=USR(1536)")
    machine.run_command()
    machine.run(20)
    assert "did not come back" in machine.message


# -- the app -----------------------------------------------------------------


def letter(code):
    """What a number in screen memory shows."""
    return chr(code + 32 if code < 64 else code - 64 if code < 96 else code)


def screen(robot):
    """The text on the Atari's screen."""
    memory = robot.app.screen.machine.memory
    base = memory[88] + 256 * memory[89]
    rows = [memory[base + 40 * y : base + 40 * y + 40] for y in range(24)]
    return ["".join(letter(code & 127) for code in row).rstrip() for row in rows]


def test_ready():
    robot = Robot(build()).press("s").play(0.1)
    robot.type("10 ? 6*7\nRUN\n").play(0.5)
    text = screen(robot)
    assert text[text.index("  RUN") + 1] == "  42"
    robot.type("? 1/0\n").play(0.5)
    assert "  ERROR-   11" in screen(robot)
    robot.type("LIST\n").play(0.5)
    assert "  10 ? 6*7" in screen(robot)


@pytest.mark.parametrize("name", DEMOS)
def test_demos_run(name):
    at = list(DEMOS).index(name)
    robot = Robot(build()).press("d", *["down"] * at, "enter").play(3)
    robot.type("5\n").play(3, "right", "space")
    assert not robot.app.screen.machine.message
    shown = robot.app.render().picture
    assert isinstance(shown, Canvas)
    assert len(shown.dots) == shown.width * shown.height
    assert len(set(shown.dots)) > 1


def test_the_joystick_and_the_console_keys():
    robot = Robot(build()).press("s").play(0.1)
    robot.type('10 PRINT STICK(0);" ";STRIG(0);" ";PEEK(53279):GOTO 10\nRUN\n')
    robot.play(0.3, "up", "left", "space", "f5")
    assert "  10 0 6" in screen(robot)


def test_esc_is_break_and_then_leaves():
    robot = Robot(build()).press("s").play(0.1).type("10 GOTO 10\nRUN\n").play(0.2)
    robot.press("esc").play(0.1)
    assert "  STOPPED AT LINE 10" in screen(robot)
    robot.press("esc")
    assert robot.lines[22] == "Lose unsaved changes?"
    assert robot.lines[1] == "10 GOTO 10"  # what it is about
    robot.press("y")
    assert "Start at READY" in robot.text


def test_edit_run_and_save(tmp_path):
    path = tmp_path / "old.lst"
    path.write_bytes(b'10 PRINT "\xc1"\x9b20 END\x9b')
    robot = Robot(build(path)).play(0.5).press("ctrl+e")
    robot.press("ctrl+end").type("\nprint 7")  # it gets a number of its own
    robot.press("ctrl+s", "enter")
    assert robot.lines[22] == "Saved old.lst"
    assert path.read_bytes() == b'10 PRINT "\xc1"\x9b20 END\x9b30 print 7\x9b'
    robot.press("ctrl+enter").play(0.3)
    assert robot.app.screen.machine.lines[30].text == "print 7"


def test_what_a_program_writes_stays_apart(tmp_path, private_home):
    (tmp_path / "SCORES.DAT").write_text("precious")
    path = tmp_path / "game.lst"
    path.write_text('10 OPEN #1,8,0,"D:SCORES.DAT":PRINT #1;"9":CLOSE #1\n')
    Robot(build(path)).play(0.5)
    assert (tmp_path / "SCORES.DAT").read_text() == "precious"
    assert (private_home / "basic" / "disk" / "SCORES.DAT").read_bytes() == b"9\x9b"


def test_sound_reaches_the_voices():
    robot = Robot(build()).press("s").play(0.1)
    robot.app.display.sound = True
    heard = []
    robot.app.toner = lambda *how: heard.append(how)
    robot.type("SOUND 0,121,10,8\n").play(0.2)
    voice, hertz, loudness, rough = next(how for how in heard if how[2])
    assert (voice, round(hertz), rough) == (0, 262, False)  # middle C
    assert 0 < loudness <= 1


def test_files_beside_the_program_can_be_read(tmp_path):
    (tmp_path / "Data.txt").write_bytes(b"42\x9b")
    path = tmp_path / "x.lst"
    path.write_text("""10 OPEN #1,4,0,"D:DATA.TXT":INPUT #1,A:CLOSE #1:PRINT A+1
20 DIM A$(40):OPEN #1,6,0,"D:*.TXT":INPUT #1,A$:PRINT A$:CLOSE #1
30 OPEN #1,8,0,"D:NEW.TXT":PRINT #1;"X":CLOSE #1:XIO 32,#1,0,0,"D:NEW.TXT,OLD.TXT"
40 XIO 33,#1,0,0,"D:OLD.TXT":TRAP 60:XIO 33,#1,0,0,"D:OLD.TXT"
60 PRINT PEEK(195):LPRINT "ON PAPER":LIST "P:"
""")
    robot = Robot(build(path)).play(1)
    text = screen(robot)
    assert text[0] == "  43"
    assert text[1] == "    DATA    TXT 001"
    assert text[2] == "  170"
    robot.press("ctrl+o")
    assert robot.lines[1] == "ON PAPER"
    assert robot.lines[2].startswith("10 OPEN")


def test_save_load_and_enter_at_ready(private_home):
    robot = Robot(build()).press("s").play(0.1)
    robot.type('10 ? "ONE"\nSAVE "D:A"\nNEW\n20 ? "TWO"\nLIST "D:B"\n').play(0.2)
    robot.type('LOAD "D:A"\nENTER "D:B"\nRUN\n').play(0.5)
    text = screen(robot)
    assert text[text.index("  ONE") + 1] == "  TWO"
    robot.type('? CHR$(125):RUN "D:A"\n').play(0.3)
    assert "  ONE" in screen(robot)
    robot.type('LOAD "D:NONE"\n').play(0.3)
    assert "  ERROR-   170" in screen(robot)


def test_typing_ahead_is_not_lost():
    robot = Robot(build()).press("s").play(0.1)
    robot.type("? 1\n? 2\n? 3\n").play(0.5)
    assert [line for line in screen(robot) if line in ("  1", "  2", "  3")] == [
        "  1",
        "  2",
        "  3",
    ]


def test_note_point_and_status():
    machine = Machine()
    machine.load(b"""10 OPEN #1,8,0,"D:X":PRINT #1;"ABCDEF":CLOSE #1:OPEN #1,4,0,"D:X"
20 GET #1,A:NOTE #1,S,B:GET #1,A:GET #1,A:POINT #1,S,B:GET #1,C
30 STATUS #1,D:LPRINT B;C;D
""")
    machine.run_command()
    machine.run(2)
    assert "".join(machine.printed) == "1661\x9b"


def test_stop_and_continue():
    robot = Robot(build()).press("s").play(0.1)
    robot.type("10 ? 1\n20 STOP\n30 ? 3\nRUN\n").play(0.3).type("CONT\n").play(0.3)
    text = screen(robot)
    assert "  STOPPED AT LINE 20" in text
    assert "  3" in text
    robot.type("BYE\n").play(0.2)
    assert robot.lines[22] == "Lose unsaved changes?"
    robot.press("n").type("? 5\n").play(0.2)
    assert "  5" in screen(robot)
    robot.type("BYE\n").play(0.2).press("y")
    assert "Start at READY" in robot.text


def test_keys_go_to_a_program_that_asks():
    robot = Robot(build()).press("s").play(0.1)
    robot.type('10 OPEN #1,4,0,"K:":GET #1,A:PRINT A:PRINT PEEK(764)\nRUN\n').play(0.3)
    robot.press("up").play(0.3)
    text = screen(robot)
    assert text[text.index("  RUN") + 1 :][:2] == ["  28", "  255"]


def test_players_touch_the_picture_and_each_other():
    machine = Machine()
    machine.load(b"""10 GRAPHICS 3+16:COLOR 1:FOR X=0 TO 39:PLOT X,12:NEXT X:POKE 53278,0
20 A=PEEK(106)-40:POKE 54279,A:P=A*256+512
30 FOR I=P-128 TO P+255:POKE I,255:NEXT I
40 POKE 704,26:POKE 705,60:POKE 559,46:POKE 53277,3:POKE 53248,100:POKE 53249,104
50 POKE 53252,100
""")
    machine.run_command()
    machine.run(20)
    assert not machine.message
    dots = picture(machine.screen).dots
    assert {8, 9} <= set(dots)  # both players are in the picture
    assert machine.memory[53252] == 1  # player 0 touches the first color
    assert machine.memory[53260] == 2  # and player 1
    machine.poke(53278, 0)
    assert not any(machine.memory[53248:53264])


@pytest.mark.parametrize("mode", range(16))
def test_every_mode_can_be_seen(mode):
    machine = Machine(shape=lambda letter: bytes(glyph(letter, 8)))
    machine.graphics(mode)
    machine.screen.color = 65 if mode in (0, 1, 2, 12, 13) else 1
    machine.screen.plot(3, 3)
    before = picture(machine.screen).dots
    assert len(before) == 352 * 240
    assert len(set(before)) > 1
    machine.memory[559] = 0  # the screen switched off
    assert set(picture(machine.screen).dots) == {0}


def test_turbo_is_faster():
    robot = Robot(build()).press("s").play(0.1).type("10 X=X+1:GOTO 10\nRUN\n")
    numbers = robot.play(0.5).app.screen.machine.numbers
    slow = numbers["X"]
    robot.press("ctrl+t").play(0.5)
    assert numbers["X"] - slow > 5 * slow


def test_files_that_cannot_be_opened(tmp_path):
    for name, words in ((".", "Cannot open"), ("none.lst", "Cannot open")):
        robot = Robot(build()).press("o").type(str(tmp_path / name)).press("enter")
        assert words in robot.lines[22]
    (tmp_path / "words.lst").write_text("just words")
    robot = Robot(build(tmp_path)).press("p", "enter")
    assert robot.lines[22] == "words.lst has no numbered lines"
    (tmp_path / "words.lst").write_text("10 PRINT\n20 FROB 7")
    robot = Robot(build(tmp_path)).press("p", "enter").play(0.2)
    assert "CANNOT READ LINES 20" in screen(robot)[0]


def test_a_listing_with_mistakes_does_not_run():
    robot = Robot(build()).press("s").play(0.1).press("ctrl+e")
    robot.type("print (\n99999 end").press("ctrl+enter")
    assert "Line 10" in robot.lines[22]
    assert "99999" in robot.lines[22]
