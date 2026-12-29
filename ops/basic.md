# Safari BASIC

`make run-basic`. An Atari that starts at READY, in `safari_apps/basic/`.

## The rules

1. **If it runs on an Atari, it runs here, with the same output.** An emulated Atari is the judge.
2. **Graphics, sound, players and small machine code count.** Old programs are full of them.
3. **Anything new must be switched on,** by `OPTION MODERN` in the first line, so that a listing never
   changes its meaning by accident. With it on, the old rules still hold: all questions are asked again in
   that mode, and `CHANGED` in `tests/test_modern_basic.py` lists the four answers that differ. What is new:
   [docs/modern_basic.md](../docs/modern_basic.md).
4. **A program from a stranger cannot hurt.** It writes only to a disk folder of its own, and its machine
   code runs in 64K of pretend memory.

## Where things are

| File | What |
|---|---|
| `language.py`, `statements.py` | from a line of text to functions that do it |
| `machine.py` | memory, variables, channels, the clock; runs without ever waiting |
| `screen.py` | the screen in memory |
| `television.py` | what the graphics chips made of it |
| `cpu.py` | the 6502, for `USR` and routines that run 60 times a second |
| `modern.py`, `values.py` | what `OPTION MODERN` adds to the language; lists, dictionaries, scopes |
| `blocks.py` | which ENDIF belongs to which IF; finds mistakes before the program starts |
| `assembler.py` | `ASM` blocks; uses the processor's own table of instructions |
| `programs/` | the demos |
| `tokens.py` | reading files made with SAVE |
| `numbers.py`, `atascii.py` | ten decimal digits; the Atari's letters |

It was written from the language's rules and the judge's answers. It has nothing of the interpreter that
Safari Writer had until 2026-12-29, part of which went back to a GPL program. Do not copy from that one's history.

## Safari Writer uses it too

All but `app.py`, `demos.py` and `television.py` is the engine: plain Python that imports nothing of
Safari. Keep it so. Safari Writer has a copy in `safari_basic/engine/`, made by its
`scripts/sync_safari_basic.py`; run that after a change here, and then its tests. A host can add words
(subclass `ModernParser`, set `Machine.parser`), switch the modern part on for good (`always_modern`),
and override `write`, `open`, `report` and `refuse`.

## The judge

`tests/basic/questions.py` holds about 195 small programs, and `answers.json` what an Atari printed.
To ask again, after adding a question:

```bash
docker build -t atari-judge scripts/atari_judge
MSYS_NO_PATHCONV=1 docker run -v "$(pwd -W)/tests/basic:/questions" atari-judge questions.py answers.json
```

The Atari is atari800 with AltirraOS and Altirra BASIC, which are free. Altirra BASIC is not the original:
it is about three times as fast, and has its own small errors in powers and angles. Where we differ on
purpose, `ON_PURPOSE` in `tests/test_basic.py` says why.

The assembler has a judge as well: `every_instruction.bin` is what ca65 made of `every_instruction.asm`.

## How a function can wait

Nothing in the machine may block, and a statement that waits for a key is run again when there is one. So
a call in the middle of an expression becomes a statement of its own, put before the one it is in
(`pending` in `modern.py`). It leaves its result in `machine.temps`. If `AND` or `OR` makes a call
unnecessary, a `TEST` statement steps over it.

## Trying real programs

There are thousands in books, magazines and on GitHub. Most have no license, so clone them somewhere
else and **never commit them**. On 2026-12-28 we tried 450 programs, about 21,000 lines, from:
`hubertbanas/atari-listings` (the magazine Bajtek), `jeffpiep/Atari-Basic-Computer-Games`,
`tisnik/8bit-fame`, `marianodominguez/8bit-samples`, `TheMontezuma/AtariBasic10Liners`,
`h0ck3ystyx/ataribasic` and a few more.

- Every line of Atari BASIC could be read. For the 23 programs with an undamaged listing beside the saved
  file, all 2,673 lines came out the same.
- With random keys for two minutes each, none broke the interpreter.

## What does not work yet

- Turbo-BASIC XL and other later dialects, and files they saved.
- Color changes in the middle of the picture (display list interrupts), and fine scrolling.
- Moving the cursor up to change a line that was listed. Use ^E, or type the line again.
- Machine code that takes over the whole computer.
- The exact speed. A FOR loop to 450 takes about a second, as it should; other things are estimates.
