# Understanding the 6502

Enough to read the machine code in old programs, and to write some of your own. Every example here
runs: `make run-basic`, press S, copy one, and paste it with ^V. Then type `RUN`. To change it, press ^E.

## Why is there a 6502 in a BASIC?

The Atari had one chip that did the thinking, the 6502. BASIC itself was a program running on it, reading
your lines one at a time, which is slow. So people wrote the parts that had to be fast as 6502
instructions, put those in `DATA` lines or odd-looking strings, and called them with `USR`. About 75 of the
450 old programs we tried do this.

To run them, Safari BASIC has a pretend 6502: `safari_apps/basic/cpu.py`, some 400 lines of Python. It
reads a number from pretend memory, does the small thing that number stands for, and goes on to the next.
That is all a processor does.

## The whole machine

**Memory** is 65,536 boxes in a row, numbered from 0. Each holds a number from 0 to 255. A box's number is
its *address*. `PEEK` looks in a box and `POKE` changes it. Everything is in there: your program, the
letters on the screen, the colors.

**The processor** has three boxes of its own, called *registers*:

| Register | What it is for |
|---|---|
| **A** | the one that can add, subtract and compare |
| **X** and **Y** | counting, and saying "that many boxes further on" |

Moving a number from one place to another means loading it into a register and storing it again.

It also remembers a few yes-or-no facts about the last result, the *flags*. Two matter most: **Z**, it was
zero, and **C**, there was a carry (or, after a comparison, it was at least as large).

And it knows the address of the next instruction. A jump changes that address.

## Numbers with a dollar sign

`$` means the number is written in sixteens: after 9 come A to F, so `$10` is 16 and `$FF` is 255. It is
handy because one box is always two digits. Address `$0600` is box 6 times 256, plus 0. In modern BASIC
you can write `$0600` as well, and `HEX$(1536)` gives `600`.

An address needs two boxes, and the 6502 puts **the small half first**. The address `$1234` is kept as `$34`,
then `$12`. That is also why BASIC programs say `PEEK(88)+256*PEEK(89)`.

## The first program

```basic
OPTION MODERN
ASM SEVEN
      PLA          ; how many numbers USR sent: none
      LDA #7       ; put 7 in A
      STA 212      ; and A in box 212
      LDA #0
      STA 213      ; the large half of the answer is 0
      RTS          ; go back to BASIC
ENDASM
PRINT USR(SEVEN)
REM PRINTS 7
```

Line by line:

- `ASM SEVEN` ... `ENDASM` is assembler, a readable way of writing the numbers. `SEVEN` becomes the address
  where the first number ends up.
- `LDA #7` is "load A". **The `#` means the number itself.** Without it, `LDA 7` would load what is in box 7.
  Forgetting the `#` is the mistake everyone makes.
- `STA 212` is "store A". Boxes 212 and 213 are where `USR` looks for its answer, small half first.
- `RTS` is "return from subroutine", the machine's `RETURN`. Without it the processor runs on into
  whatever comes next. Here you get an error; a real Atari froze.
- Everything after `;` is a comment.

And `PLA`? `USR` leaves you a note, on the *stack*.

## The stack, and why USR starts with PLA

The stack is a pile of numbers. `PHA` puts A on top, and `PLA` ("pull A") takes the top one off. `USR(CODE, 1000, 5)`
piles up, from the top down:

1. how many values there are: 2
2. the first value: its large half (3), then its small half (232)
3. the second value: 0, then 5
4. where to go back to in BASIC

You must take off all the values, because `RTS` uses what is left as its way home. The count is there even when there
are no values. That is the reason for the lonely `PLA` above, and for the `104` at the start of so many
`DATA` lines.

This one adds two numbers:

```basic
OPTION MODERN
ASM ADD
      PLA          ; the count, which we know is 2
      PLA          ; first number, large half
      STA 213
      PLA          ; first number, small half
      STA 212
      PLA          ; second number, large half
      TAX          ; keep it in X for a moment
      PLA          ; second number, small half
      CLC          ; no carry yet
      ADC 212      ; add the small halves
      STA 212
      TXA          ; the large half again
      ADC 213      ; add, and the carry too, if there was one
      STA 213
      RTS
ENDASM
PRINT USR(ADD, 1000, 234)
REM PRINTS 1234
```

It is how you add on paper: the small digits first, then the large ones and what you carried. Always `CLC` before the
first `ADC`, and `SEC` before the first `SBC`.

## Loops

There is no `FOR`. You count in X or Y, and jump back while there is something left.

```basic
OPTION MODERN
ASM HELLO
      PLA
      LDY #0        ; count in Y
NEXT  LDA WORDS,Y   ; the letter at WORDS plus Y
      BEQ DONE      ; a 0 means that was all
      STA (88),Y    ; put it on the screen
      INY           ; one further
      BNE NEXT      ; and again
DONE  RTS
WORDS .BYTE 40,37,44,44,47,0
ENDASM
GRAPHICS 0
X = USR(HELLO)
REM PRINTS HELLO
```

- `NEXT`, `DONE` and `WORDS` are *labels*, names for addresses. The assembler works out the numbers.
- `LDA WORDS,Y` looks Y boxes past `WORDS`.
- `STA (88),Y` looks in boxes 88 and 89, finds an address there, and goes Y boxes past *that*. Box 88 is where the
  Atari keeps the address of the screen. This is the most useful thing the 6502 can do, and it works only with
  boxes 0 to 255 and with Y. Boxes 203 to 209 are free for you.
- `BEQ` is "branch if equal", meaning if the last result was zero. `BNE` is the opposite.
- The letters are not in `ASC` order. The screen has numbers of its own: for capitals, digits and signs, take
  32 from the `ASC` code.

A branch can reach only about 127 boxes either way. For further, use `JMP`.

## The dozen or so to learn first

| Instruction | What it does |
|---|---|
| `LDA` `LDX` `LDY` | load a register |
| `STA` `STX` `STY` | store it in memory |
| `TAX` `TXA` `TAY` `TYA` | copy between registers |
| `INX` `DEX` `INY` `DEY` `INC` `DEC` | one more, or one less |
| `CLC`+`ADC` `SEC`+`SBC` | add, subtract |
| `CMP` `CPX` `CPY` | compare, which only sets the flags |
| `BEQ` `BNE` | jump if equal, or not |
| `BCC` `BCS` | after a comparison: jump if smaller, or if not |
| `JMP` `JSR` `RTS` | `GOTO`, `GOSUB`, `RETURN` |
| `PHA` `PLA` | put A on the stack, take it off |
| `AND` `ORA` `EOR` `ASL` `LSR` | work on single bits |

There are 56 in all, and this assembler knows every one.

## Ways to say which box

| Written | Means |
|---|---|
| `LDA #5` | the number 5 |
| `LDA 5` | what is in box 5 |
| `LDA 5,X` | what is in box 5 plus X |
| `LDA (5),Y` | boxes 5 and 6 hold an address; go there, plus Y |
| `LDA #<PLACE` | the small half of the address `PLACE` |
| `LDA #>PLACE` | the large half |

## Reading code in an old listing

Old programs carry the numbers without the words:

```basic
10 FOR I=0 TO 6:READ B:POKE 1536+I,B:NEXT I
20 X=USR(1536)
30 PRINT PEEK(710)
40 DATA 104,169,66,141,198,2,96
50 REM PRINTS 66
```

Line 10 puts seven numbers in memory from box 1536 on, and line 20 runs them. Look them up:

| Numbers | Instruction | Why |
|---|---|---|
| 104 | `PLA` | throw away the count |
| 169, 66 | `LDA #66` | 169 means "load A with the next number" |
| 141, 198, 2 | `STA 710` | small half first: 198 + 256 times 2 = 710, the background color |
| 96 | `RTS` | back to BASIC |

104 at the start and 96 at the end: that is how you recognize it. In strings the same numbers are letters: 104 is
`h`, and 96 is a diamond.

Page 6, boxes 1536 to 1791, was left free by both BASIC and the system, so most routines live there.

## When it goes wrong

| What you see | Most likely |
|---|---|
| `Machine code did not come back` | a loop that never ends, or a missing `RTS` |
| `no such instruction` | it ran on into data, or the stack was not as it was at the start |
| a strange answer | a forgotten `#`, or no `CLC` |

Nothing you do can hurt the computer. The code runs in 64K of pretend memory, and is stopped after ten seconds.

## Where to go from here

- Press D in Safari BASIC and open `modern-machine-code.lst`, which fills the screen from BASIC and then from machine
  code. The second takes one sixtieth of a second.
- `cpu.py` is short enough to read. `_adc` is the only hard part.
- *Atari Roots* and *Machine Language for Beginners* are on atariarchives.org, free to read.

Not here yet: seeing the registers change, one instruction at a time. Routines that change the
colors in the middle of the picture do not work yet either.
