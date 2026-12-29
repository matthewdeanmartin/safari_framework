# Modern BASIC

Atari BASIC, plus what came after it. It is switched on by the first line:

```basic
OPTION MODERN
PRINT "HELLO"
REM PRINTS HELLO
```

Without that line, nothing on this page exists, and old listings mean what they always meant. With it, everything old
is still there: `GOTO`, `POKE`, `GRAPHICS`, `TRAP`, abbreviations, line numbers.

Lines need no numbers. At READY you see the ones it gave them, counting in tens, so that you can still change a line
by typing it again. Files are saved without them.

## Functions and procedures

```basic
OPTION MODERN
FUNC AREA(W, H)
  RETURN W * H
ENDFUNC

PROC GREET(NAME$)
  PRINT "HELLO, " + NAME$
ENDPROC

FUNC TWICE$(A$)
  RETURN A$ + A$
ENDFUNC

GREET(TWICE$("BO"))
PRINT AREA(3, 4)
REM PRINTS HELLO, BOBO
REM PRINTS 12
```

- A `FUNC` gives something back and a `PROC` does not. If the result is a string, the name ends in `$`.
- They can stand anywhere, before or after the lines that use them. Brackets are always needed in a call.
- **Variables stay inside.** A function can read those of the main program, but giving one a value makes a new one
  that is gone afterwards. To change the main program's, say `GLOBAL SCORE, NAME$`.
- They can call themselves, and they can use `INPUT`.

## Blocks

```basic
OPTION MODERN
FOR N = 1 TO 4
  IF N = 1 THEN
    PRINT "ONE"
  ELSEIF N = 2 THEN
    PRINT "TWO"
  ELSE
    PRINT "MANY"
  ENDIF
NEXT N
IF N > 4 THEN PRINT "DONE" ELSE PRINT "NOT DONE"
REM PRINTS MANY
REM PRINTS DONE
```

| Loop | Goes on |
|---|---|
| `WHILE X < 5` ... `WEND` | as long as it is true |
| `REPEAT` ... `UNTIL X = 5` | until it is true, and at least once |
| `DO` ... `LOOP` | for ever, or until `EXIT` |
| `FOR I = 1 TO 5` ... `NEXT` | so many times, and **not at all** for `1 TO 0`. The Atari did that once |
| `FOR EACH X IN L` ... `NEXT` | for everything in a list, dictionary or string |

`EXIT` leaves the loop it is in. `CONTINUE` goes on to its next round.

`AND` and `OR` stop as soon as the answer is known, so `IF N > 0 AND 10 / N > 2` is safe.

## Strings

No `DIM`, and up to 65,535 letters. `+` joins them. Parts are as before, counted from 1: `A$(2,4)`. A string that
does have a `DIM` keeps its size and its place in memory, as machine code likes it.

`LEFT$(A$,2)`, `RIGHT$(A$,2)`, `MID$(A$,2,3)`, `UPPER$`, `LOWER$`, `TRIM$`, `INSTR(A$,"X")` (where it is, or 0),
`HEX$(255)`, and `$FF` for numbers in sixteens. `INKEY$` is a key if one was pressed, and does not wait.

## Lists

```basic
OPTION MODERN
L = ["LAMP", "KEY"]
APPEND L, "ROPE"
L[0] = "TORCH"
SORT L
FOR EACH THING$ IN L
  PRINT THING$; " ";
NEXT
PRINT LEN(L)
REM PRINTS KEY ROPE TORCH 3
```

Items are counted from 0, as in `DIM A(10)`. A list can hold numbers, strings, lists and dictionaries. `[]` is an
empty one. `INSERT L, 0, X`, `REMOVE L, 0`, `HAS(L, X)`, `SPLIT(A$, ",")`, `JOIN$(L, ",")`, `MIN(L)`, `MAX(L)`.

`M = L` gives the same list a second name. `M = COPY(L)` makes another list.

## Dictionaries

Old programs find things by counting through `DATA` lines. This is what they were after:

```basic
OPTION MODERN
PRICE = ["SWORD": 50, "LAMP": 5]
PRICE["ROPE"] = 2
IF HAS(PRICE, "LAMP") THEN PRINT "A LAMP COSTS "; PRICE["LAMP"]
FOR EACH K$ IN PRICE
  PRINT K$; "="; PRICE[K$]; " ";
NEXT
REM PRINTS A LAMP COSTS 5
REM PRINTS SWORD=50 LAMP=5 ROPE=2
```

They use square brackets because the Atari's keyboard has no curly ones. `[:]` is an empty dictionary. `KEYS(D)` is a list
of the keys, and `REMOVE D, "LAMP"` takes one out.

## When something goes wrong

```basic
OPTION MODERN
TRY
  PRINT 1 / 0
CATCH
  PRINT ERR; ": "; ERR$
ENDTRY
REM PRINTS 11: DIVISION BY ZERO
```

An error in a function goes to the nearest `TRY` around the call. Errors at READY come with an explanation, ^E opens
the listing at that line, and `PRINT` still shows the variables of the function that stopped.

## The rest

- `INPUT "NAME"; N$` asks first.
- `PAUSE 60` waits for a second.
- `7 MOD 3` and `7 DIV 2`.
- `ASM` ... `ENDASM` is assembler: see [understanding_6502.md](understanding_6502.md).

Names can have `_` in them, and words need spaces around them only where it would be unclear.
