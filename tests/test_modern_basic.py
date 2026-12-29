"""Modern BASIC, its assembler, and that switching it on breaks nothing."""

import re
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from safari_apps.basic.app import build
from safari_apps.basic.assembler import AssemblyError, assemble
from safari_apps.basic.atascii import from_unicode
from safari_apps.basic.demos import DEMOS
from safari_apps.basic.language import shortest
from safari_apps.basic.machine import Machine
from safari_apps.basic.numbers import BasicError
from safari_ui.testing import Robot

HERE = Path(__file__).parent / "basic"
sys.path.insert(0, str(HERE))
from questions import QUESTIONS
from test_basic import ANSWERS, ON_PURPOSE, letter, screen

DOCS = Path(__file__).parent.parent / "docs"


def start(source: str) -> Machine:
    machine = Machine()
    machine.load(f"OPTION MODERN\n{source}".encode())
    machine.run_command()
    return machine


def run(source: str, seconds: float = 60) -> str:
    """What a modern program prints on paper, and its error."""
    machine = start(source)
    machine.run(seconds)
    return "".join(machine.printed).replace("\x9b", "\n") + machine.message


# -- nothing old is lost -----------------------------------------------------

CHANGED = {
    # These are what the switch is for.
    "string without DIM": "[END]\n",
    "data after a colon": "[END]\n",
    "loop runs once": "[END]\n",  # FOR I=5 TO 1 is skipped
    # A string beside a + is joined, so this is not (1+A$)="A" but a mistake.
    "string compare then add": "[ERROR 3 LINE 30]\n",
}


@pytest.mark.parametrize("name", QUESTIONS)
def test_old_programs_mean_the_same_when_switched_on(name):
    wanted = ANSWERS[name]
    if name in ON_PURPOSE:
        wanted = ON_PURPOSE[name]
        wanted += "" if wanted.startswith("[ERROR") else "[END]\n"
    machine = Machine()
    lines = [
        "0 OPTION MODERN",
        '1 OPEN #7,8,0,"H1:OUT.TXT"',
        "2 TRAP 32000",
        *QUESTIONS[name].split("\n"),
        '31990 PRINT #7;"[END]":CLOSE #7:END',
        '32000 PRINT #7;"[ERROR ";PEEK(195);" LINE ";PEEK(186)+256*PEEK(187);"]"',
        "32001 CLOSE #7:END",
    ]
    machine.take(lines)
    machine.link()
    for number in [n for n, line in machine.lines.items() if line.wrong]:
        machine.enter_line(str(number))
    machine.run_command()
    machine.run(200)
    found = machine.disk.read("OUT.TXT").decode("latin-1").replace("\x9b", "\n")
    assert found == CHANGED.get(name, wanted)


# -- functions ---------------------------------------------------------------


def test_the_example_that_was_agreed_on():
    assert (
        run("""FUNC AREA(W, H)
  RETURN W * H
ENDFUNC
IF AREA(3, 4) > 10 THEN
  LPRINT "BIG " + "ROOM"
ELSE
  LPRINT "SMALL"
ENDIF""")
        == "BIG ROOM\n"
    )


def test_functions_call_themselves_and_each_other():
    assert (
        run("""LPRINT FACT(10); " "; FIB(12); " "; FACT(FIB(4)) + FIB(FACT(3))
FUNC FACT(N)
  IF N < 2 THEN RETURN 1
  RETURN N * FACT(N - 1)
ENDFUNC
FUNC FIB(N)
  IF N < 2 THEN RETURN N ELSE RETURN FIB(N - 1) + FIB(N - 2)
ENDFUNC""")
        == "3628800 144 14\n"
    )


def test_and_and_or_stop_early():
    """Without that, DOWN would call itself for ever."""
    assert (
        run("""FUNC DOWN(N)
  RETURN N = 0 OR DOWN(N - 1)
ENDFUNC
FUNC NOISY(N)
  LPRINT "!";
  RETURN N
ENDFUNC
LPRINT DOWN(20); (0 AND NOISY(1)); (1 AND NOISY(1)); (1 OR NOISY(1)); NOISY(0) OR 5
IF 0 AND 1 / 0 THEN LPRINT "NO\"""")
        == "!!10111\n"
    )


def test_variables_stay_inside_unless_global():
    assert (
        run("""SCORE = 5: N$ = "OUT": L = [1]
PROC INSIDE()
  SCORE = SCORE + 1: N$ = N$ + "!": APPEND L, 2
  LPRINT SCORE; N$; " ";
ENDPROC
PROC OUTSIDE()
  GLOBAL SCORE, N$
  SCORE = SCORE + 1: N$(4) = "?"
ENDPROC
INSIDE(): LPRINT SCORE; N$; L
OUTSIDE(): LPRINT SCORE; N$""")
        == "6OUT! 5OUT[1, 2]\n6OUT?\n"
    )


def test_a_function_leaves_loops_and_subroutines_behind():
    assert (
        run("""FUNC FIRST(L, WANTED)
  FOR I = 0 TO LEN(L) - 1
    IF L[I] = WANTED THEN RETURN I
  NEXT I
  RETURN -1
ENDFUNC
FOR I = 1 TO 2
  LPRINT FIRST([5, 6, 7], 5 + I); FIRST([], 1);
NEXT I
LPRINT I""")
        == "1-12-13\n"
    )


def test_a_function_can_wait_for_an_answer():
    machine = start("""FUNC WHO$()
  INPUT "NAME"; A$
  RETURN A$
ENDFUNC
LPRINT "HI " + WHO$() + WHO$()""")
    machine.run(1)
    assert machine.state == "line"
    for key in b"BO\x9b":
        machine.press(key)
    machine.run(1)
    for key in b"B\x9b":
        machine.press(key)
    machine.run(1)
    assert machine.printed == ["HI BOB", "\x9b"]


@pytest.mark.parametrize(
    ("source", "problem"),
    [
        ("WHILE 1\nPRINT", "WHILE has no WEND (error 17 at line 20)"),
        ("PRINT\nWEND", "WEND without WHILE (error 17 at line 30)"),
        ("IF 1 THEN\nELSE\nELSE\nENDIF", "ELSE after ELSE (error 17 at line 40)"),
        ("ENDIF", "ENDIF without IF"),
        ("EXIT", "EXIT is not in a loop"),
        ("FOR I=1 TO 2\nEXIT", "This FOR has no NEXT"),
        ("TRY\nENDTRY", "This TRY has no CATCH"),
        ("TRY\nCATCH\nCATCH\nENDTRY", "A second CATCH"),
        ("IF 1 THEN\nPROC A\nENDPROC\nENDIF", "PROC A is inside another block"),
        ("PROC A\nENDPROC\nPROC A\nENDPROC", "A is there twice"),
        ("PROC A(X)\nENDPROC\nA()", "A takes 1 values, not 0"),
        ("PROC A()\nENDPROC\nX=A()", "A is a PROC, which has no result"),
        ("FROB 3", "Cannot read this from letter 1 on"),
        ("PROC LEFT$(X)\nENDPROC", "Cannot read"),
        ("PROC PRINT(X)\nENDPROC", "Cannot read"),
        ("FUNC A(X,X)\nENDFUNC", "Cannot read"),
        ("ASM X\nRTS", "Cannot read"),
        ("ASM X\n LDQ #1\nENDASM", "No instruction LDQ (error 17 at line 30)"),
        ("X=$12345", "Cannot read"),
        ('X=LEFT$("A")', "Cannot read"),
        ("IF 1", "IF has no ENDIF"),
        ("FOR EACH X[1] IN Y\nNEXT", "Cannot read"),
    ],
)
def test_mistakes_are_found_before_it_starts(source, problem):
    machine = start(f'{source}\nLPRINT "RAN"')
    assert machine.state == "ready"
    assert problem in machine.message
    assert not machine.printed


@pytest.mark.parametrize(
    ("source", "problem"),
    [
        ('X = "A"', "X cannot hold a string, but X$ can"),
        ("X$ = 5", "This needs a string, not a number"),
        ('X = 1 + "A"', "A string and a number: use STR$ or VAL"),
        ('IF 1 < "A" THEN X = 1', "Only two numbers or two strings"),
        ('IF "A" = 1 THEN X = 1', "Only two numbers or two strings"),
        ("IF [1] < [2] THEN X = 1", "Only two numbers or two strings"),
        ("X = [1][1]", "No item 1: the list has 0 to 0"),
        ("X = [][0]", "nothing in it yet"),
        ("X = [1][-1]", "No item -1"),
        ('X = ["A": 1]["B"]', 'There is no "B" in the dictionary'),
        ("X = [:]: X[[1]] = 2", "A key is a string or a number, not a list"),
        ("X = 5: Y = X[0]", "and this is a number"),
        ("X = 5: X[0] = 1", "Begin with A = []"),
        ('X$ = "AB": Y$ = X$[0]', "counted from 1"),
        ("APPEND 5, 1", "This needs a list, not a number"),
        ('SORT [1, "A"]', "SORT needs all numbers or all strings"),
        ("X = KEYS([1])", "KEYS needs a dictionary"),
        ("X = MIN([])", "There is nothing in the list"),
        ("FOR EACH X IN 5\nNEXT", "FOR EACH needs"),
        ("X = 1 MOD 0", "Division by zero"),
        ("RETURN 5", "RETURN with a value belongs in a FUNC"),
        ("PROC A()\nA()\nENDPROC\nA()", "A calls itself too often"),
        ("PROC A()\nGOTO 100\nENDPROC\nA()\n100 END", "stay inside their function"),
        ("FUNC A$()\nRETURN 5\nENDFUNC\nX$=A$()", "This needs a string"),
        ('X$="AB": X$(4)="C"', "String part out of range"),
        ('X$="AB": Y$=X$(3)', "String part out of range"),
        ('X$="A"\nDO\nX$=X$+X$\nLOOP', "A string can have 65535 letters"),
        ("L=[]: APPEND L,L: M=[]: APPEND M,M: X=L=M", "Lists inside each other"),
    ],
)
def test_errors_say_what_is_wrong(source, problem):
    assert problem in run(source)


# -- blocks ------------------------------------------------------------------


def test_loops():
    assert (
        run("""I = 0
WHILE I < 10
  I = I + 1
  IF I = 3 THEN CONTINUE
  IF I = 6 THEN EXIT
  LPRINT I;
WEND
REPEAT
  I = I - 1
  IF I = 4 THEN CONTINUE
  LPRINT "-"; I;
UNTIL I <= 2
FOR X = 1 TO 3
  FOR Y = 1 TO 3
    IF X = 2 THEN CONTINUE
    IF Y = 2 THEN EXIT
    LPRINT "/"; X; Y;
  NEXT Y
NEXT
DO
  I = I + 1: IF I > 9 THEN EXIT
LOOP
FOR Q = 1 TO 0: LPRINT "NEVER": NEXT Q
LPRINT "="; I""")
        == "1245-5-3-2/11/31=10\n"
    )


@pytest.mark.parametrize(
    ("i", "wanted"), [(1, "ONE"), (2, "TWO"), (3, "THREE"), (4, "MANY")]
)
def test_if_blocks(i, wanted):
    assert (
        run(f"""I = {i}
IF I = 1 THEN
  LPRINT "ONE"
ELSEIF SAME(I) = 2 THEN
  LPRINT "TWO"
ELSE IF I = 3
  IF 1 THEN
    LPRINT "THREE"
  END IF
ELSE
  LPRINT "MANY"
ENDIF
FUNC SAME(X)
  RETURN X
ENDFUNC""")
        == f"{wanted}\n"
    )


def test_if_on_one_line():
    source = """FOR I = 1 TO 3
IF I = 1 THEN LPRINT "A": LPRINT "B" ELSE IF I = 2 THEN LPRINT "C" ELSE LPRINT "D"
NEXT I
IF 0 THEN 100 ELSE 200
100 LPRINT "NO"
200 LPRINT "YES\""""
    assert run(source) == "A\nB\nC\nD\nYES\n"


def test_try_and_catch():
    assert (
        run("""PROC BAD(D)
  FOR I = 1 TO 3: X = 1 / D: NEXT I
ENDPROC
TRY
  TRY
    BAD(0)
  CATCH
    LPRINT ERR; " "; ERR$
    BAD(0)
  ENDTRY
CATCH
  LPRINT "OUTER"
ENDTRY
TRY
  LPRINT "FINE"
CATCH
  LPRINT "NO"
ENDTRY
TRAP 100
BAD(0)
100 LPRINT "TRAPPED"
""")
        == "11 Division by zero\nOUTER\nFINE\nTRAPPED\n"
    )


def test_line_numbers_still_work():
    assert (
        run("""100 X = X + 1
IF X < 3 THEN 100
GOSUB 200
ON 2 GOTO 100, 300
200 LPRINT "SUB"; X
RETURN
300 LPRINT "END\"""")
        == "SUB3\nEND\n"
    )


# -- lists and dictionaries --------------------------------------------------


def test_lists():
    assert (
        run("""L = []
APPEND L, "B": APPEND L, "A": INSERT L, 0, "C": INSERT L, 3, "D"
LPRINT L; LEN(L);
REMOVE L, 0: SORT L
LPRINT JOIN$(L, "-"); HAS(L, "D"); HAS(L, "C")
M = [1, [2, 3], ["K": L]]
M[1][0] = 9: M[2]["K"][0] = "Z"
LPRINT M; L[0]
N = COPY(L): N[0] = "Q": LPRINT L[0]; N[0]
FOR EACH X IN [1, 2, 3]: LPRINT X * X;: NEXT X
FOR EACH C$ IN "AB": LPRINT C$; ".";: NEXT
FOR EACH X IN []: LPRINT "NEVER": NEXT
APPEND L, L: LPRINT : LPRINT L""")
        == '["C", "B", "A", "D"]4A-B-D10\n[1, [9, 3], ["K": ["Z", "B", "D"]]]Z\nZQ\n'
        '149A.B.\n["Z", "B", "D", ["Z", "B", "D", ["Z", "B", "D", ["Z", "B", "D", '
        '["Z", "B", "D", [...]]]]]]\n'
    )


def test_dictionaries():
    assert (
        run("""D = ["GOLD": 5, 7: "SEVEN"]
D["LAMP"] = 1: D["GOLD"] = D["GOLD"] + 1
FOR EACH K$ IN KEYS(["A": 1])
NEXT
LPRINT D; LEN(D); HAS(D, "GOLD"); HAS(D, "X"); [:]
REMOVE D, "GOLD": LPRINT KEYS(D)
IF HAS(D, "X") AND D["X"] > 1 THEN LPRINT "NO"
""")
        == '["GOLD": 6, 7: "SEVEN", "LAMP": 1]310[:]\n[7, "LAMP"]\n'
    )


def test_data_goes_into_lists():
    assert (
        run("""L = [0, 0]: READ L[0], L[1], A, B$
LPRINT L; A; B$
DATA SIX, 7, 8, NINE""")
        == '["SIX", 7]8 NINE\n'
    )


def test_functions_for_strings_and_numbers():
    assert run("""LPRINT LEFT$("HELLO", 2); RIGHT$("HELLO", 2); MID$("HELLO", 2, 3); MID$("AB", 2)
LPRINT UPPER$("aBc"); LOWER$("DeF"); TRIM$("  G "); INSTR("HELLO", "LL"); HAS("AB", "B")
LPRINT MIN(3, 1, 2); MAX([4, 9]); 7 MOD 3; -7 MOD 3; 7 DIV 2; $FF; HEX$(255)
LPRINT SPLIT("A,B", ","); SPLIT("AB", ""); LEFT$("AB", 99); RIGHT$("AB", 0); "."
TOTAL_COST = 3: NOTES = 4: ORDER = 1: LPRINT TOTAL_COST + NOTES * ORDER
A$ = "ABCDEF": A$(3, 4) = "xy": LPRINT A$; A$(2, 3);: A$(4) = "Z": LPRINT A$""") == (
        'HELOELLB\nABCdefG31\n19123255FF\n["A", "B"]["A", "B"]AB.\n7\nABxyEFBxABxZ\n'
    )


def test_keys_and_pauses():
    machine = start("""LPRINT INKEY$ = "";
PAUSE 60
LPRINT INKEY$; INT(PEEK(20) / 10)""")
    machine.run(0.5)
    machine.press(ord("K"))
    machine.run(0.1)
    assert "".join(machine.printed) == "1"
    machine.run(1)
    assert "".join(machine.printed) == "1K6\x9b"


# -- at READY, and in the editor ---------------------------------------------


def test_modern_at_ready():
    robot = Robot(build()).press("s").play(0.1)
    robot.type("option modern\n10 func two(x)\n20 return x*2\n30 endfunc\n")
    robot.type("? two(21)\nl=[1]:for each x in l:? x+6:next\nwhile 1\n").play(1)
    text = screen(robot)
    assert "  42" in text
    assert "  7" in text
    assert "  ERROR-   WHILE has no WEND" in text
    robot.type("LIST\n").play(0.5)
    assert "  0 option modern" in screen(robot)


def test_looking_around_after_an_error_in_a_function():
    path = "OPTION MODERN\nPROC P(A)\n  B = A + 1\n  STOP\n  LPRINT B\nENDPROC\nP(6)"
    machine = Machine()
    machine.load(path.encode())
    machine.run_command()
    machine.run(1)
    machine.direct("LPRINT B")
    machine.run(1)
    machine.direct("CONT")
    machine.run(1)
    assert "".join(machine.printed) == "7\x9b7\x9b"
    machine.direct("LPRINT B")
    machine.run(1)
    assert machine.printed[-2] == "0"


def test_a_file_keeps_its_shape(tmp_path):
    source = 'OPTION MODERN\n\nWHILE X < 2\n    X = X + 1\nWEND\n100 PRINT "X"\n'
    path = tmp_path / "new.lst"
    path.write_text(source)
    robot = Robot(build(path)).play(0.5).press("ctrl+e")
    assert robot.lines[1:7] == source.rstrip("\n").split("\n")
    robot.press("ctrl+end").type("\nWEND").press("ctrl+enter")
    assert robot.lines[22] == "WEND without WHILE (here)"
    assert robot.lines[0].endswith("7:1")
    robot.press("ctrl+s", "enter")
    assert path.read_bytes() == from_unicode(source + "WEND\n").encode("latin-1")


def test_the_editor_opens_at_the_mistake(tmp_path):
    path = tmp_path / "x.lst"
    path.write_text("OPTION MODERN\nX = 1\nX = X / 0\n")
    robot = Robot(build(path)).play(0.5)
    assert "  ERROR-   11 AT LINE 30" in screen(robot)
    assert "  Division by zero" in screen(robot)
    assert robot.press("ctrl+e").lines[0].endswith("3:1")


def test_lines_that_do_not_fit_are_not_lost():
    robot = Robot(build()).press("s").play(0.1).press("ctrl+e")
    robot.type("OPTION MODERN\n5 X=1\nY=2\n6 Z=3").press("esc")
    assert robot.lines[22] == "No room for the lines after 5"
    assert robot.lines[3] == "Y=2"
    robot.press("ctrl+s")
    assert robot.lines[22] == "No room for the lines after 5"
    robot.press("home").type("1").press("esc").play(0.1)
    assert sorted(robot.app.screen.machine.lines) == [2, 5, 10, 16]


def test_numbers_fit_between_numbers():
    machine = Machine()
    machine.load(b"OPTION MODERN\nA=1\n8 B=2\nC=3\nD=4\n10000 E=5\nF=6")
    assert sorted(machine.lines) == [2, 4, 8, 18, 28, 10000, 10010]
    machine = Machine()
    machine.load(b"OPTION MODERN\nA=1\n8\n10 B=2\n9999 X=1")
    assert sorted(machine.lines) == [2, 4, 10, 9999]


def test_saving_and_loading_at_ready():
    machine = start("X = 5\nLPRINT X")
    for line in ('SAVE "D:A"', "NEW", 'ENTER "D:A"', "RUN"):
        machine.direct(line)
        machine.run(1)
    assert machine.printed == ["5", "\x9b"]
    assert machine.disk.read("A") == b"OPTION MODERN\x9bX = 5\x9bLPRINT X\x9b"


# -- the app -----------------------------------------------------------------


def note(robot):
    """How many dots there are in the lower border, where hints are written."""
    canvas = robot.app.render().picture
    return sum(dot == len(canvas.colors) - 1 for dot in canvas.dots[-20 * 352 :])


@pytest.mark.parametrize("key", ["ctrl+c", "pause", "ctrl+pause", "esc"])
def test_a_program_without_end_can_be_stopped(key):
    """Reported as a hang: nothing said how, and ^C did nothing."""
    robot = Robot(build()).press("s").play(0.2)
    robot.type('10 print "lo ";\n20 goto 10\nrun\n').play(1)
    assert note(robot) > 100
    robot.play(5)
    assert note(robot) == 0
    robot.press("x")
    assert note(robot) > 100
    robot.press(key).play(0.2)
    assert robot.app.screen.machine.state == "ready"
    assert any("STOPPED AT LINE" in line for line in screen(robot))


def test_abbreviations_are_written_out():
    robot = Robot(build()).press("s").play(0.1)
    robot.type('10 GR.0:POS.2,5:? "HI":.THE END\n20 F.I=1TO3:N.I\nL.\n').play(0.5)
    text = screen(robot)
    assert '  10 GRAPHICS 0:POSITION 2,5:? "HI":REM' in text
    assert "  20 FOR I=1TO3:NEXT I" in text
    robot.type("30 FROB\n").play(0.1)
    assert "  30 ERROR-   FROB" in screen(robot)


def test_abbreviations_are_those_of_the_manual():
    known = [
        "REM",
        ".",
        "DATA",
        "D.",
        "INPUT",
        "I.",
        "COLOR",
        "C.",
        "LIST",
        "L.",
        "ENTER",
        "E.",
        "LET",
        "LE.",
        "FOR",
        "F.",
        "NEXT",
        "N.",
        "GOTO",
        "G.",
        "GOSUB",
        "GOS.",
        "TRAP",
        "T.",
        "BYE",
        "B.",
        "CONT",
        "CON.",
        "CLOSE",
        "CL.",
        "DEG",
        "DE.",
        "DIM",
        "DI.",
        "OPEN",
        "O.",
        "LOAD",
        "LO.",
        "SAVE",
        "S.",
        "STATUS",
        "ST.",
        "NOTE",
        "NO.",
        "POINT",
        "P.",
        "XIO",
        "X.",
        "POKE",
        "POK.",
        "PRINT",
        "PR.",
        "READ",
        "REA.",
        "RESTORE",
        "RES.",
        "RETURN",
        "RET.",
        "RUN",
        "RU.",
        "STOP",
        "STO.",
        "GET",
        "GE.",
        "PUT",
        "PU.",
        "GRAPHICS",
        "GR.",
        "PLOT",
        "PL.",
        "POSITION",
        "POS.",
        "DOS",
        "DO.",
        "DRAWTO",
        "DR.",
        "SETCOLOR",
        "SE.",
        "LOCATE",
        "LOC.",
        "SOUND",
        "SO.",
        "LPRINT",
        "LP.",
        "CSAVE",
        "CS.",
        "CLOAD",
        "CLOA.",
    ]
    for word, short in zip(known[::2], known[1::2], strict=True):
        assert shortest(word) == short


def test_walking_through_folders(tmp_path):
    (tmp_path / "games").mkdir()
    (tmp_path / "games" / "one.bas").write_text("10 PRINT 1")
    (tmp_path / "other.txt").write_text("not a program")
    robot = Robot(build(tmp_path)).press("p")
    assert robot.lines[0].endswith("0 files")
    assert robot.lines[2].startswith("games")
    robot.press("home", "down", "enter")
    assert robot.lines[2] == "one.bas"
    robot.press("backspace")
    assert "games" in "".join(robot.inverse)
    robot.press("enter", "e")
    assert robot.lines[1] == "10 PRINT 1"
    robot.press("esc", "esc", "p")  # and it remembers where you were
    assert robot.lines[2] == "one.bas"


def test_the_listings_of_the_demos_can_be_read():
    robot = Robot(build()).press("p", "d", "e")
    assert robot.lines[1].startswith("10 REM A PLAYER")
    robot.press("ctrl+s")
    assert robot.lines[1] == "Save as: flying-saucer.lst"
    assert "programs" not in robot.lines[0]  # our own folder is not offered


def test_pasting_a_listing():
    robot = Robot(build()).press("s").play(0.1)
    robot.app.clipboard.put('10 ? "OLD"\r\n  20 END\r\nRUN\r\n')
    robot.press("ctrl+v").play(0.5)
    assert "  OLD" in screen(robot)
    robot.app.clipboard.put('OPTION MODERN\nPROC P()\n? "NEW"\nENDPROC\nP()')
    robot.press("ctrl+v").type("RUN\n").play(0.5)
    assert "  NEW" in screen(robot)
    robot.app.clipboard.put("OPTION MODERN\n1 X=1\n2 Y=1\n40000 X=2")
    robot.press("ctrl+v")
    assert len(robot.app.screen.machine.lines) == 5


def test_the_cave_can_be_left():
    robot = Robot(build(DEMOS["modern-cave"])).play(1)
    for words in ("dance", "open", "take key", "n", "take key", "e", "open"):
        robot.type(f"{words}\n").play(1)
    assert "  You need a key." not in screen(robot)
    assert "  The gate opens. Daylight! You are out." in screen(robot)


# -- the assembler -----------------------------------------------------------


def test_every_instruction_as_another_assembler_makes_it():
    """``every_instruction.bin`` is what ca65 made of the same lines."""
    lines = (HERE / "every_instruction.asm").read_text().splitlines()
    made = assemble(list(enumerate(lines)), 0x2000, {})
    assert made.data == (HERE / "every_instruction.bin").read_bytes()


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("LDA #300", "300 is too large here. Put < or > before it"),
        ("LDA (300),Y", "300 is too large here."),
        ("STA #5", "STA cannot be used like that"),
        ("LDA", "LDA needs a value"),
        ("RTS 5", "RTS stands alone"),
        ("JMP NOWHERE", "There is no NOWHERE"),
        ("BNE 5", "BNE can jump 127 bytes"),
        (".BYTE 256", "256 is too large for a byte"),
        (".FROB 1", "There is no .FROB"),
        ("X FROB", "No instruction FROB"),
        ("LDA 5!", "Cannot read !"),
        ("LDA #", "Cannot read #"),
        ("LDA 5/0", "Division by zero"),
        ("LDA 1-2", "-1 is not between"),
        ("?", "Cannot read ?"),
        ("*=$FFFF\n .BYTE 1,2", "Past the end"),
        ("A1 NOP\nA1 NOP", "A1 is there twice"),
    ],
)
def test_mistakes_in_assembler(line, problem):
    with pytest.raises(AssemblyError, match=re.escape(problem)):
        assemble(list(enumerate(line.split("\n"))), 0x2000, {})


@given(st.text(st.characters(max_codepoint=255), max_size=40))
def test_any_line_of_assembler_is_read_or_refused(text):
    try:
        assemble([(1, text)], 0x2000, {})
    except AssemblyError as error:
        assert error.detail


def test_blocks_can_call_each_other_and_say_where_they_go():
    source = """ASM ONE
      LDA #7
      STA 212
      LDA #0
      STA 213
      RTS
ENDASM
ASM TWO
      *=$600
      PLA
      JSR ONE
      INC 212
      RTS
      *=*+2
TEXT  .BYTE "Hi",'a ; and not code
ENDASM
LPRINT USR(TWO); TWO; CHR$(PEEK($609)); CHR$(PEEK($60B))
A$ = CHR$(104) + CHR$(96): X = USR(ADR(A$)): LPRINT PEEK(ADR(A$))"""
    assert run(source) == "81536Ha\n104\n"


# -- whatever is typed -------------------------------------------------------

WORDS = [
    *[
        "A",
        "B$",
        "L",
        "D",
        "(",
        ")",
        "[",
        "]",
        ":",
        ",",
        ";",
        "1",
        "0",
        "2.5",
        '"X"',
        "+",
        "-",
        "*",
        "=",
        "<",
        ">",
        "$F",
        "MOD",
        "NOT",
        "AND",
        "OR",
        "F(",
        "P(",
        "IN",
        "EACH",
    ],
    *[
        "IF",
        "THEN",
        "ELSE",
        "ELSEIF",
        "ENDIF",
        "WHILE",
        "WEND",
        "REPEAT",
        "UNTIL",
        "DO",
        "LOOP",
        "EXIT",
        "CONTINUE",
    ],
    *[
        "FOR",
        "TO",
        "NEXT",
        "PRINT",
        "RETURN",
        "GLOBAL",
        "TRY",
        "CATCH",
        "ENDTRY",
        "APPEND",
        "INSERT",
        "REMOVE",
        "SORT",
    ],
    *[
        "LEFT$(",
        "MID$(",
        "LEN(",
        "KEYS(",
        "JOIN$(",
        "HAS(",
        "SPLIT(",
        "INKEY$",
        "ERR$",
        "INPUT",
        "READ",
        "DIM",
        "END",
        "GOTO",
    ],
]


@given(st.lists(st.lists(st.sampled_from(WORDS), max_size=8), max_size=8))
def test_any_program_runs_or_is_explained(lines):
    """Never a crash, and never a wait that the window would notice."""
    machine = Machine()
    source = (
        "OPTION MODERN\nFUNC F(X)\nRETURN X\nENDFUNC\nPROC P(X)\nENDPROC\nL=[1,2]\nD=[1:2]\n"
        + "\n".join(" ".join(line) for line in lines)
    )
    try:
        machine.load(source.encode())
    except BasicError as error:  # a number at the start of a line leaves no room
        assert "No room" in error.detail
        return
    machine.run_command()
    for _ in range(4):
        machine.run(0.2)
        for key in b"7\x9b":
            machine.press(key)


# -- the guides --------------------------------------------------------------


def examples(name: str) -> list[str]:
    text = (DOCS / name).read_text(encoding="utf-8")
    return re.findall(r"```basic\n(.*?)```", text, re.DOTALL)


@pytest.mark.parametrize(
    ("name", "number", "source"),
    [
        (name, number, source)
        for name in ("understanding_6502.md", "modern_basic.md")
        for number, source in enumerate(examples(name))
    ],
)
def test_the_examples_in_the_guides_run(name, number, source):
    """A comment such as ``REM PRINTS 42`` is a promise, and is kept."""
    machine = Machine()
    machine.load(source.encode())
    machine.run_command()
    machine.run(20)
    assert not machine.message, f"{name}, example {number}"
    assert not machine.trouble
    shown = [bytes(machine.memory[40000 + 40 * y : 40040 + 40 * y]) for y in range(24)]
    text = "\n".join("".join(letter(c & 127) for c in row) for row in shown)
    for promise in re.findall(r"REM PRINTS (.*)", source):
        assert promise.strip() in text.upper()


def test_the_engine_stands_alone():
    """Safari Writer has a copy of it, without the framework."""
    from safari_apps.basic import app

    folder = Path(app.__file__).parent
    for path in folder.glob("*.py"):
        if path.stem not in ("app", "demos", "television", "__main__"):
            assert "safari_ui import" not in path.read_text(encoding="utf-8"), path.name
