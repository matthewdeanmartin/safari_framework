"""Small programs about the finer points of Atari BASIC.

``answers.json`` holds what an emulated Atari printed for each: Altirra BASIC 1.59 on
AltirraOS, in atari800. ``ops/basic.md`` says how to ask again. Answers go to channel 7.
An error is reported as ``[ERROR number LINE line]``.
"""


def expressions(*lines: str) -> str:
    """A program that prints each expression on a line of its own."""
    return "\n".join(f"{n * 10} PRINT #7;{line}" for n, line in enumerate(lines, 1))


QUESTIONS: dict[str, str] = {
    # -- numbers -------------------------------------------------------------
    "decimal": expressions(
        "0.1+0.2", "1/3", "2/3", "1-0.9", "100/7", "10/3*3", "0.1*3"
    ),
    "how numbers look": expressions(
        "1",
        "-1",
        "0",
        "0.5",
        "-0.25",
        "100",
        "1.50",
        "123456789",
        "1234567890",
        "9999999999",
        "10000000000",
        "12345678901",
        "0.1",
        "0.01",
        "0.001",
        "0.012",
        "0.0123",
        "0.00123",
        "1E5",
        "1E9",
        "1E10",
        "1.5E12",
        "-2.5E-7",
        "1E-2",
        "1E-3",
        "123456.789",
        "1234567.891234",
        "1E97",
        "99999999.99",
        "0.999999999999",
    ),
    "long fractions": expressions(
        "1/7",
        "10/7",
        "100/7",
        "1000/7",
        "1/70",
        "1/700",
        "22/7",
        "355/113",
        "1/9999",
        "123456/789",
        "2/30000",
    ),
    "big and small": expressions("1E50*1E40", "1E-50*1E-60", "1E20+1", "1E9+0.5"),
    "overflow": "10 A=1E60\n20 PRINT #7;A*A",
    "divide by zero": "10 PRINT #7;1/0",
    "integer": expressions(
        "INT(1.9)", "INT(-1.1)", "INT(-2)", "INT(0.99999)", "INT(1E9+0.5)"
    ),
    "sign and size": expressions("SGN(-3)", "SGN(0)", "SGN(9)", "ABS(-2.5)"),
    "roots and logs": expressions(
        "SQR(16)",
        "SQR(9)",
        "INT(EXP(1)*1E5)",
        "INT(LOG(10)*1E5)",
        "CLOG(1000)",
        "SQR(0)",
    ),
    "powers": expressions(
        "2^2",
        "2^3",
        "3^2",
        "2^0.5*2^0.5>1.99",
        "2^10",
        "10^2",
        "2^0",
        "0^2",
        "2^-1",
        "5^3",
    ),
    "negative power": "10 PRINT #7;(-2)^2",
    "root of negative": "10 PRINT #7;SQR(-1)",
    "log of zero": "10 PRINT #7;LOG(0)",
    "angles": '10 PRINT #7;INT(SIN(1)*1E5)\n20 DEG\n30 PRINT #7;SIN(30);" ";INT(COS(60)*1E5+0.5);" ";ATN(1)\n40 RAD\n50 PRINT #7;INT(ATN(1)*1E5)',
    "typed numbers": expressions(
        "1.", ".5", "+5", "1E+3", "00012", "5E-1", "- 5", "1 +2"
    ),
    # -- operators -----------------------------------------------------------
    "truth": expressions("1=1", "1=2", "1<>2", "2>1", "2<1", "2>=2", "2<=1"),
    "logic": expressions(
        "5 AND 3",
        "5 AND 0",
        "0 OR 0",
        "0 OR 7",
        "NOT 0",
        "NOT 5",
        "NOT 0 AND 0",
        "1 OR 1 AND 0",
    ),
    "precedence": expressions(
        "-2^2",
        "2+3*4",
        "(2+3)*4",
        "2*3^2",
        "2^3^2",
        "10-4-3",
        "100/10/2",
        "1+1=2",
        "NOT 1=2",
        "NOT 1+1",
        "1=1=1",
        "3>2>1",
        "1+2>2 AND 3>1",
        "-3+5",
        "2*-3",
        "2--3",
        "2^-1*4",
        "NOT NOT 5",
        "-(-3)",
        "1<2=1",
        "5-3*2^2/4",
        "--5",
    ),
    "string comparison": '10 DIM A$(9),B$(9)\n20 A$="ABC":B$="ABD"\n30 PRINT #7;A$<B$;A$=B$;A$>B$;A$<>B$;A$<="ABC";"AB"<A$;A$="abc"\n40 PRINT #7;"A"<"B"',
    "string compare then add": '10 DIM A$(9)\n20 A$="A"\n30 PRINT #7;1+A$="A"',
    # -- strings -------------------------------------------------------------
    "parts of strings": '10 DIM A$(20)\n20 A$="HELLO WORLD"\n30 PRINT #7;A$(1,5)\n40 PRINT #7;A$(7)\n50 PRINT #7;A$(3,3)\n60 PRINT #7;LEN(A$)',
    "change a part": '10 DIM A$(20)\n20 A$="HELLO WORLD"\n30 A$(1,1)="J"\n40 PRINT #7;A$\n50 A$(2,3)="XYZ"\n60 PRINT #7;A$\n70 A$(5)="!"\n80 PRINT #7;A$;LEN(A$)',
    "part longer than given": '10 DIM A$(20)\n20 A$="ABCDEFGH"\n30 A$(3,6)="X"\n40 PRINT #7;A$;"|";LEN(A$)',
    "append": '10 DIM A$(20)\n20 A$="AB"\n30 A$(LEN(A$)+1)="CD"\n40 PRINT #7;A$\n50 A$(LEN(A$)+1)=A$\n60 PRINT #7;A$',
    "cut to size": '10 DIM A$(3)\n20 A$="HELLO"\n30 PRINT #7;A$;LEN(A$)',
    "fill trick": '10 DIM A$(10)\n20 A$="*":A$(10)="*":A$(2)=A$\n30 PRINT #7;A$;LEN(A$)',
    "copy inside": '10 DIM A$(10)\n20 A$="ABCDEF"\n30 A$=A$(3)\n40 PRINT #7;A$\n50 A$="ABCDEF":A$(3)=A$(1,2)\n60 PRINT #7;A$',
    "empty string": '10 DIM A$(5)\n20 A$=""\n30 PRINT #7;LEN(A$);"[";A$;"]"',
    "never set": '10 DIM A$(5)\n20 PRINT #7;LEN(A$);A;"[";A$;"]"',
    "part beyond the end": '10 DIM A$(9)\n20 A$="ABC"\n30 PRINT #7;A$(2,5)',
    "part from zero": '10 DIM A$(9)\n20 A$="ABC"\n30 PRINT #7;A$(0,1)',
    "part backwards": '10 DIM A$(9)\n20 A$="ABC"\n30 PRINT #7;A$(3,2)',
    "start after the end": '10 DIM A$(9)\n20 A$="ABC"\n30 PRINT #7;A$(4)',
    "set beyond DIM": '10 DIM A$(3)\n20 A$(5)="X"',
    "string without DIM": '10 A$="X"',
    "DIM twice": "10 DIM A$(3)\n20 DIM A$(3)",
    "DIM zero": "10 DIM A$(0)",
    "to and from numbers": '10 DIM A$(20)\n20 PRINT #7;VAL("12.5");" ";VAL("3X");" ";STR$(1/4);" ";LEN(STR$(100));" ";VAL(" 7")\n30 PRINT #7;ASC("A");" ";CHR$(66);" ";ASC("ABC")\n40 A$=STR$(7.5):PRINT #7;A$;LEN(A$)',
    "VAL of words": '10 PRINT #7;VAL("X")',
    "ASC of nothing": '10 DIM A$(5)\n20 A$="":PRINT #7;ASC(A$)',
    "codes wrap": "10 PRINT #7;ASC(CHR$(65+256))",
    # -- arrays --------------------------------------------------------------
    "arrays": "10 DIM A(5),B(2,3)\n20 A(0)=1:A(5)=2:B(2,3)=7\n30 PRINT #7;A(0)+A(5);B(2,3);A(3)",
    "array too far": "10 DIM A(5)\n20 A(6)=1",
    "array without DIM": "10 A(1)=1",
    "array and plain name": "10 DIM A(3)\n20 A=5:A(1)=6\n30 PRINT #7;A;A(1)",
    "index is rounded": "10 DIM A(5)\n20 A(2)=2:A(3)=3\n30 PRINT #7;A(2.4);A(2.5);A(2.6)",
    # -- control -------------------------------------------------------------
    "loops": '10 FOR I=1 TO 3:PRINT #7;I;:NEXT I\n20 PRINT #7;"/";I\n30 FOR I=3 TO 1 STEP -1:PRINT #7;I;:NEXT I\n40 PRINT #7;"/";I',
    "loop runs once": "10 FOR I=5 TO 1\n20 PRINT #7;I\n30 NEXT I",
    "loop in tenths": "10 FOR I=0 TO 1 STEP 0.1:NEXT I\n20 PRINT #7;I",
    "loops in loops": '10 FOR I=1 TO 2:FOR J=1 TO 2:PRINT #7;I;J;" ";:NEXT J:NEXT I\n20 PRINT #7;""',
    "leave a loop by its outer": "10 FOR I=1 TO 2:FOR J=1 TO 5:NEXT I\n20 PRINT #7;I;J",
    "same loop again": "10 FOR I=1 TO 9:IF I=2 THEN GOTO 30\n20 NEXT I\n30 FOR I=1 TO 2:NEXT I\n40 PRINT #7;I",
    "next without for": "10 NEXT I",
    "step zero values": '10 FOR I=1 TO 2 STEP 0.5:PRINT #7;I;" ";:NEXT I\n20 PRINT #7;""',
    "subroutines": '10 GOSUB 100:PRINT #7;"BACK"\n20 GOTO 200\n100 PRINT #7;"SUB":RETURN\n200 PRINT #7;"DONE"',
    "return without gosub": "10 RETURN",
    "pop": '10 GOSUB 30\n20 PRINT #7;"NO"\n25 GOTO 60\n30 POP\n40 PRINT #7;"POPPED"\n60 PRINT #7;"X"',
    "pop with loop": '10 FOR I=1 TO 3\n20 GOSUB 50\n30 NEXT I\n40 PRINT #7;"END";I:GOTO 90\n50 FOR J=1 TO 3\n60 POP:RETURN\n90 REM',
    "loop inside sub": '10 GOSUB 50\n20 PRINT #7;"OK":GOTO 90\n50 FOR J=1 TO 3\n60 RETURN\n90 REM',
    "computed goto": '5 A=10\n10 GOTO A*3\n20 PRINT #7;"NO"\n30 PRINT #7;"YES"',
    "goto nowhere": "10 GOTO 55",
    "goto rounds": '10 GOTO 29.6\n20 PRINT #7;"NO"\n30 PRINT #7;"YES"',
    "on goto": '10 FOR I=0 TO 4\n20 ON I GOTO 100,200,300\n30 PRINT #7;"NONE";\n40 NEXT I:PRINT #7;"":GOTO 900\n100 PRINT #7;"A";:GOTO 40\n200 PRINT #7;"B";:GOTO 40\n300 PRINT #7;"C";:GOTO 40\n900 REM',
    "on gosub": '10 ON 2 GOSUB 100,200\n20 PRINT #7;"BACK":GOTO 900\n100 PRINT #7;"1":RETURN\n200 PRINT #7;"2":RETURN\n900 REM',
    "on negative": "10 ON -1 GOTO 10",
    "if": '10 IF 0 THEN PRINT #7;"A":PRINT #7;"B"\n20 IF 1 THEN PRINT #7;"C":PRINT #7;"D"\n30 IF 2 THEN 50\n40 PRINT #7;"NO"\n50 IF 0.001 THEN PRINT #7;"SMALL"',
    "if with a line": '10 A=1:IF A THEN 30:PRINT #7;"NO"\n20 PRINT #7;"NO"\n30 PRINT #7;"YES"',
    "trap": '5 TRAP 40\n10 PRINT #7;1/0\n20 PRINT #7;"NO"\n40 PRINT #7;"CAUGHT";PEEK(195);" ";PEEK(186)+256*PEEK(187)',
    "trap works once": "5 TRAP 40\n10 PRINT #7;1/0\n40 TRAP 32000:PRINT #7;1/0",
    "stop variables": "10 A=5:CLR:PRINT #7;A",
    # -- data ----------------------------------------------------------------
    "data": "10 DIM A$(20)\n20 READ A,B,A$\n30 PRINT #7;A+B;A$\n40 DATA 1, 2.5,HELLO THERE",
    "data keeps spaces and quotes": '10 DIM A$(20)\n20 FOR I=1 TO 3:READ A$:PRINT #7;"[";A$;"]":NEXT I\n40 DATA  ONE , "TWO, 2",',
    "data over lines": "10 DATA 1,2\n20 READ A,B,C:PRINT #7;A;B;C\n30 DATA 3",
    "restore": "10 DATA 1,2\n20 DATA 3,4\n30 READ A:RESTORE 20:READ B:RESTORE :READ C\n40 PRINT #7;A;B;C",
    "restore between": "10 DATA 1\n30 DATA 3\n40 RESTORE 20:READ A:PRINT #7;A",
    "out of data": "10 READ A",
    "data of the wrong kind": "10 READ A\n20 DATA HELLO",
    "data after a colon": "10 A=1:DATA 5,6:7\n20 READ A,B$",
    "data colon": "5 DIM B$(9)\n10 DATA 5,6:7\n20 READ A,B$:PRINT #7;A;B$",
    # -- printing ------------------------------------------------------------
    "commas": '10 PRINT #7;"A","B"\n20 PRINT #7;1,2,3\n30 PRINT #7;"1234567890","X"\n40 PRINT #7;"123456789","X"',
    "semicolons": '10 PRINT #7;1;2;-3;"X";4;\n20 PRINT #7;5\n30 PRINT #7;"A";;"B"',
    "comma at the end": '10 PRINT #7;"A",\n20 PRINT #7;"B"',
    # -- odd ways to type ----------------------------------------------------
    "abbreviations": '10 DI. A$(9):A$="HI":? #7;A$\n20 F. I=1 TO 2:? #7;I;:N. I:PR. #7;""\n30 GOS. 50:G. 60\n50 ? #7;"S":RET.\n60 . THIS IS A REMARK',
    "no spaces": '10 FORI=1TO3:PRINT#7;I;:NEXTI\n20 IFI=4THENPRINT#7;"OK"',
    "let is optional": "10 LET A=1:B=2\n20 PRINT #7;A+B",
    "keywords as names": "10 LET PRINT=5:LET REM=6\n20 A=PRINT\n30 PRINT #7;A;PRINT",
    "long names": "10 TOTAL1=1:TOTAL2=2\n20 PRINT #7;TOTAL1;TOTAL2",
    "names with keywords inside": "10 SCORE=1:TOP=2:LAND=3\n20 PRINT #7;SCORE;TOP;LAND",
    # -- the machine ---------------------------------------------------------
    "memory": '10 POKE 1536,200:POKE 1537,255\n20 PRINT #7;PEEK(1536);" ";PEEK(1537)',
    "poke too much": "10 POKE 1536,256",
    "poke rounds": "10 POKE 1536,1.5:PRINT #7;PEEK(1536)",
    "peek too far": "10 PRINT #7;PEEK(70000)",
    "random": "10 A=RND(0):PRINT #7;A>=0;A<1;RND(1)<>RND(1)",
    "colors in memory": "10 GRAPHICS 0:SETCOLOR 2,5,6:PRINT #7;PEEK(710)\n20 SETCOLOR 0,1,15:PRINT #7;PEEK(708)",
    "colors at the start": '10 GRAPHICS 0:FOR I=704 TO 712:PRINT #7;PEEK(I);" ";:NEXT I:PRINT #7;""',
    "colors in graphics": '10 GRAPHICS 7:FOR I=708 TO 712:PRINT #7;PEEK(I);" ";:NEXT I:PRINT #7;""',
    "machine code": "10 DIM A$(9)\n20 A$(1)=CHR$(104):A$(2)=CHR$(169):A$(3)=CHR$(42):A$(4)=CHR$(133):A$(5)=CHR$(212):A$(6)=CHR$(169):A$(7)=CHR$(0):A$(8)=CHR$(133)\n30 A$(9)=CHR$(213)\n40 PRINT #7;LEN(A$)",
    # -- the screen ----------------------------------------------------------
    "plot and locate": "10 GRAPHICS 3:COLOR 2:PLOT 5,6:LOCATE 5,6,A:LOCATE 0,0,B:PRINT #7;A;B",
    "draw": '10 GRAPHICS 3:COLOR 1:PLOT 0,0:DRAWTO 9,4\n20 FOR Y=0 TO 4:FOR X=0 TO 9:LOCATE X,Y,A:PRINT #7;A;:NEXT X:PRINT #7;"":NEXT Y',
    "draw steep": '10 GRAPHICS 3:COLOR 3:PLOT 5,8:DRAWTO 2,0\n20 FOR Y=0 TO 8:FOR X=0 TO 6:LOCATE X,Y,A:PRINT #7;A;:NEXT X:PRINT #7;"":NEXT Y',
    "draw backwards": '10 GRAPHICS 3:COLOR 1:PLOT 9,5:DRAWTO 0,2\n20 FOR Y=0 TO 6:FOR X=0 TO 10:LOCATE X,Y,A:PRINT #7;A;:NEXT X:PRINT #7;"":NEXT Y',
    "plot outside": "10 GRAPHICS 3:COLOR 1:PLOT 40,0",
    "plot below": "10 GRAPHICS 3:COLOR 1:PLOT 0,24",
    "position and print": '10 GRAPHICS 0:POSITION 5,3:PRINT "HI";:LOCATE 5,3,A:LOCATE 6,3,B:PRINT #7;A;" ";B',
    "left margin": '10 GRAPHICS 0:PRINT "AB":LOCATE 2,0,A:LOCATE 0,0,B:PRINT #7;A;" ";B',
    "screen memory": '10 GRAPHICS 0:POSITION 0,0:PRINT "A";:S=PEEK(88)+256*PEEK(89):PRINT #7;PEEK(S);" ";PEEK(S+1)',
    "poke the screen": "10 GRAPHICS 0:S=PEEK(88)+256*PEEK(89):POKE S+42,33:LOCATE 2,1,A:PRINT #7;A",
    "mode sizes": '10 FOR M=16 TO 24:GRAPHICS M:PRINT #7;PEEK(87);" ";PEEK(89);" ";PEEK(106);"/";:NEXT M:PRINT #7;""',
    "print to graphics two": '10 GRAPHICS 2:PRINT #6;"Aa";CHR$(193):LOCATE 0,0,A:LOCATE 1,0,B:LOCATE 2,0,C:PRINT #7;A;" ";B;" ";C',
    "joystick at rest": "10 PRINT #7;STICK(0);STRIG(0);PADDLE(0);PTRIG(0)",
    "console keys at rest": '10 PRINT #7;PEEK(53279);" ";PEEK(764)',
    # -- channels ------------------------------------------------------------
    "write and read a file": '10 DIM A$(20)\n20 OPEN #1,8,0,"H1:T.TXT":PRINT #1;"HELLO":PRINT #1;42:CLOSE #1\n30 OPEN #1,4,0,"H1:T.TXT":INPUT #1,A$:INPUT #1,A:CLOSE #1\n40 PRINT #7;A$;A',
    "read past the end": '10 DIM A$(20)\n20 OPEN #1,8,0,"H1:T.TXT":PRINT #1;"X":CLOSE #1\n30 OPEN #1,4,0,"H1:T.TXT":INPUT #1,A$:INPUT #1,A$',
    "bytes": '10 OPEN #1,8,0,"H1:T.TXT":PUT #1,65:PUT #1,200:CLOSE #1\n20 OPEN #1,4,0,"H1:T.TXT":GET #1,A:GET #1,B:CLOSE #1:PRINT #7;A;" ";B',
    "channel not open": "10 PRINT #3;1",
    "channel open already": '10 OPEN #7,8,0,"H1:X.TXT"',
    "no such file": '10 OPEN #1,4,0,"H1:NONE.TXT"',
    "no such device": '10 OPEN #1,4,0,"Q:"',
    "several inputs in a line": '10 OPEN #1,8,0,"H1:T.TXT":PRINT #1;"1,2":CLOSE #1\n20 OPEN #1,4,0,"H1:T.TXT":INPUT #1,A,B:PRINT #7;A;B',
    "input of words for a number": '10 OPEN #1,8,0,"H1:T.TXT":PRINT #1;"X":CLOSE #1\n20 OPEN #1,4,0,"H1:T.TXT":INPUT #1,A',
}

for _mode in range(9):
    QUESTIONS[f"display list of mode {_mode}"] = (
        f"10 GRAPHICS {_mode}:D=PEEK(560)+256*PEEK(561)\n"
        '20 PRINT #7;D;" ";PEEK(88)+256*PEEK(89);" ";PEEK(703);":";\n'
        '30 FOR I=0 TO 230:A=PEEK(D+I):PRINT #7;A;" ";:IF A<>65 THEN NEXT I\n'
        '40 PRINT #7;PEEK(D+I+1);" ";PEEK(D+I+2)'
    )
for _number, _line in enumerate(
    (
        (0, 0, 30, 7), (30, 7, 0, 0), (3, 19, 28, 2), (28, 2, 3, 19), (10, 0, 14, 19),
        (14, 19, 10, 0), (20, 3, 6, 17), (6, 17, 20, 3), (0, 0, 19, 19), (5, 5, 25, 5),
        (7, 2, 7, 15), (0, 10, 31, 9), (31, 0, 0, 19), (17, 19, 0, 3),
    )
):  # fmt: skip
    QUESTIONS[f"line {_number}"] = (
        "10 GRAPHICS 19:COLOR 1:PLOT {},{}:DRAWTO {},{}\n".format(*_line)
        + '20 FOR Y=0 TO 19:FOR X=0 TO 31:LOCATE X,Y,A:IF A THEN PRINT #7;X;",";\n'
        '30 NEXT X:PRINT #7;"/";:NEXT Y:PRINT #7;""'
    )
QUESTIONS |= {
    "part of empty": '10 DIM A$(9)\n20 A$="":PRINT #7;A$(1)',
    "part grows": '10 DIM A$(9)\n20 A$="ABC":A$(3,5)="XYZ":PRINT #7;A$;LEN(A$)\n30 A$="AB":A$(5,6)="Q":PRINT #7;LEN(A$)',
    "part too far": '10 DIM A$(5)\n20 A$="ABC":A$(4,9)="XYZ":PRINT #7;A$;LEN(A$)',
    "give nothing to a part": '10 DIM A$(9)\n20 A$="ABCDE":A$(3)="":PRINT #7;A$;LEN(A$)\n30 A$="ABCDE":A$(2,3)="":PRINT #7;A$;LEN(A$)',
    "functions are no names": "10 SINE=5:LENGTH=6:INTER=7:STICKY=8\n20 PRINT #7;SINE;LENGTH;INTER;STICKY",
    "not comes first": "10 E=5\n20 PRINT #7;NOTE",
    "text runs on": '10 GRAPHICS 0:POSITION 36,1:PRINT "ABCDEF":FOR Y=1 TO 2:FOR X=0 TO 39:LOCATE X,Y,A:IF A<>32 AND A<>160 THEN PRINT #7;X;",";Y;"=";CHR$(A);" ";\n20 NEXT X:NEXT Y:PRINT #7;""',
    "the screen moves up": '10 GRAPHICS 0:FOR I=1 TO 30:PRINT I:NEXT I:LOCATE 2,0,A:LOCATE 3,0,B:LOCATE 2,22,C:PRINT #7;A;" ";B;" ";C',
    "tab stops": '10 GRAPHICS 0:POSITION 2,2:PRINT CHR$(127);"X";CHR$(127);"Y";:PRINT #7;PEEK(85)',
    "columns on the screen": '10 GRAPHICS 0:PRINT 1,2:FOR X=0 TO 39:LOCATE X,0,A:IF A<>32 THEN PRINT #7;X;" ";\n20 NEXT X:PRINT #7;""',
    "locate moves on": '10 GRAPHICS 3:COLOR 2:PLOT 3,3:LOCATE 3,3,A:PRINT #7;PEEK(84);" ";PEEK(85);" ";PEEK(90);" ";PEEK(91)',
    "multiply in machine code": '10 FOR I=0 TO 48:READ A:POKE 1536+I,A:NEXT I\n20 PRINT #7;USR(1536,123,45);" ";USR(1536,255,257);" ";USR(1536,0,9)\n30 DATA 104,104,133,204,104,133,203,104,133,206,104,133,205,169,0,133,212,133,213,160,16,6,212,38,213,6,203,38,204,144,13,24,165,212,101,205,133,212,165,213,101,206,133,213,136,208,230,96,0',
    "decimal mode in machine code": "5 POKE 1553,96\n10 FOR I=0 TO 16:READ A:POKE 1536+I,A:NEXT I\n20 PRINT #7;USR(1536)\n30 DATA 104,248,24,169,37,105,48,133,212,56,169,82,233,19,133,213,216",
}


def looking(*lines: str) -> str:
    """A program that draws on the text screen, and then reports rows 0 to 7."""
    return "\n".join(
        [
            "10 GRAPHICS 0:POKE 752,1",
            *lines,
            "900 FOR Y=0 TO 7:FOR X=0 TO 20:LOCATE X,Y,A:PRINT #7;CHR$(A);:NEXT X",
            '910 PRINT #7;"|":NEXT Y',
        ]
    )


_ROWS = '20 FOR I=1 TO 5:PRINT "ROW ";I:NEXT I'
QUESTIONS |= {
    "delete a line": looking(_ROWS, "30 POSITION 2,2:PRINT CHR$(156);"),
    "insert a line": looking(_ROWS, "30 POSITION 2,2:PRINT CHR$(157);"),
    "delete a letter": looking(_ROWS, "30 POSITION 3,2:PRINT CHR$(254);"),
    "insert a letter": looking(_ROWS, "30 POSITION 3,2:PRINT CHR$(255);"),
    "backspace": looking('20 PRINT "ABC";CHR$(126);"D";CHR$(126);CHR$(126);"E"'),
    "clear the screen": looking(_ROWS, '30 PRINT CHR$(125);"NEW"'),
    "round the edges": looking(
        '20 POSITION 2,0:PRINT CHR$(30);"R";:POSITION 39,3:PRINT CHR$(31);"L";'
    ),
    "codes shown as letters": looking(
        '20 PRINT CHR$(27);CHR$(125);CHR$(27);CHR$(28);"X"'
    ),
    "margins": looking("20 POKE 82,5:PRINT :PRINT 1:PRINT 2"),
    "print in a window": "10 GRAPHICS 1:PRINT 1,2:PRINT #7;PEEK(40802);PEEK(40812)",
    "clear a picture": "10 GRAPHICS 3:COLOR 1:PLOT 5,5:PRINT #6;CHR$(125);:LOCATE 5,5,A:PRINT #7;A",
    "letters over the edge": '10 GRAPHICS 18:POSITION 18,1:PRINT #6;"ABCD":LOCATE 19,1,A:LOCATE 0,2,B:PRINT #7;A;" ";B',
    "add to a file": '10 DIM A$(9):OPEN #1,8,0,"H1:T.TXT":PRINT #1;"A":CLOSE #1\n20 OPEN #1,9,0,"H1:T.TXT":PRINT #1;"B":CLOSE #1\n30 OPEN #1,4,0,"H1:T.TXT":INPUT #1,A$:PRINT #7;A$;:INPUT #1,A$:PRINT #7;A$',
    "timer": "10 POKE 20,0:FOR I=1 TO 100:NEXT I:PRINT #7;PEEK(20)>1;PEEK(20)<60",
    "print from machine code": (
        '10 DIM T$(9):T$="HI!":A=ADR(T$):H=INT(A/256)\n'
        '20 OPEN #1,8,0,"H1:T.TXT":POKE 850,11:POKE 852,A-256*H:POKE 853,H\n'
        "25 POKE 856,3:POKE 857,0\n"
        "30 FOR I=0 TO 6:READ B:POKE 1536+I,B:NEXT I:A=USR(1536):CLOSE #1\n"
        '40 OPEN #1,4,0,"H1:T.TXT":FOR I=1 TO 3:GET #1,A:PRINT #7;CHR$(A);:NEXT I\n'
        '50 PRINT #7;""\n60 DATA 104,162,16,32,86,228,96'
    ),
    "sixty times a second": "10 FOR I=0 TO 17:READ B:POKE 1536+I,B:NEXT I\n20 POKE 1664,0:A=USR(1536):FOR I=1 TO 200:NEXT I:PRINT #7;PEEK(1664)>1\n30 POKE 1546,96\n40 DATA 104,160,11,162,6,169,7,76,92,228,234,238,128,6,76,98,228,96",
}


def processor(*code: int) -> str:
    """Runs a routine for several values, and shows A and the flags it leaves.

    The value is in the accumulator and at address 203; 77 is at 204, and the carry is what
    the program says.
    """
    before = [104, 104, 104, 133, 203, 169, 77, 133, 204, 162, 1, 160, 1]
    after = [8, 133, 212, 104, 41, 195, 133, 213, 216, 96]
    whole = [*before, 0, 165, 203, *code, *after]
    data = ",".join(map(str, whole))
    return (
        f"10 FOR I=0 TO {len(whole) - 1}:READ B:POKE 1536+I,B:NEXT I\n"
        "20 FOR C=24 TO 56 STEP 32:POKE 1549,C:FOR V=0 TO 255 STEP 17\n"
        '30 PRINT #7;USR(1536,V);" ";:NEXT V:PRINT #7;"":NEXT C\n'
        f"40 DATA {data}"
    )


QUESTIONS |= {
    f"6502: {name}": processor(*code)
    for name, code in {
        "add": (105, 77),
        "subtract": (233, 77),
        "add decimals": (248, 41, 119, 105, 37),
        "subtract decimals": (248, 41, 119, 233, 37),
        "and": (41, 90),
        "or": (9, 90),
        "exclusive or": (73, 90),
        "compare": (201, 102),
        "compare x and y": (166, 203, 224, 102, 8, 104, 164, 203, 192, 51),
        "shift left": (10,),
        "shift right": (74,),
        "roll left": (42, 42),
        "roll right": (106, 106),
        "test bits": (36, 204),
        "in memory": (6, 203, 230, 203, 102, 203, 198, 203, 38, 203, 165, 203),
        "by x and y": (170, 232, 138, 168, 136, 136, 152, 170, 202, 138),
        "indexed": (181, 203, 117, 202, 121, 202, 0, 125, 202, 0),
        "through a pointer": (169, 0, 133, 205, 169, 6, 133, 206, 177, 205, 97, 204),
        "store": (149, 206, 166, 207, 134, 208, 164, 208, 132, 209, 165, 209),
        "store far": (141, 128, 6, 174, 128, 6, 142, 129, 6, 172, 129, 6, 140, 130, 6)
        + (173, 130, 6, 157, 130, 6, 153, 131, 6, 238, 131, 6, 77, 132, 6),
        "branches": (48, 4, 208, 2, 169, 9, 144, 2, 169, 8, 80, 2, 169, 7, 16, 0),
        "jumps": (32, 26, 6, 76, 30, 6, 0, 0, 0, 0, 105, 1, 96, 0, 73, 255),
        "stack": (72, 169, 3, 72, 104, 104, 8, 40, 234, 186, 154),
    }.items()
}
