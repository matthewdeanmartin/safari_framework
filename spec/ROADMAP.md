# Roadmap

_Last updated 2026-12-29. Living document: reorder it whenever use teaches us something._

## Vision

> AtariWriter if it had kept the vibes and kept up with the times, instead of becoming culturally
> irrelevant.

Software for getting things done on a modern computer, with the look and feel of AtariWriter-era
Atari. Two things are built side by side:

- **The framework and its design system**, so that a capable LLM can make an app that belongs.
- **The Safari suite**, Writer first, then Fed, then a book reader. Real apps decide what the framework needs.

## What is left

Everything undone, most useful first. The milestones below have the details and what was built.

### Known faults, to fix next

- **BASIC forgets your program without asking.** ESC at READY, or closing the window, drops whatever was
  typed and not saved. It needs the question every other editor asks, and a recovery copy.
- **Writer's editor marks up code.** `**` inside a fenced code block is shown as bold. The preview and the
  export get it right.
- **BASIC's saved files are listings.** `SAVE` writes text that our `LOAD` understands, and an Atari does
  not. `ENTER` on an Atari reads what the editor's `^S` writes.

### Only the maintainer can do

- **Use the things.** Nobody has yet written something real in Writer, read a real Mastodon account in Fed,
  given a talk with Slides, or played a BASIC game with real keys and sound. All testing so far presses
  pretend keys. This will change the list more than anything else on it.
- **Settle the open questions** in [DESIGN.md](DESIGN.md): where the hub's menu stands, and whether the key
  bar hides while writing.
- **The first release:** the one-time steps in
  [changelog_and_release.md](../ops/changelog_and_release.md), then version `0.1.0`.

### Checks that are due

- Slides, modern BASIC and the new framework parts have run on Windows only. CI tries Linux and macOS at
  the next push.
- `make mutants` and `make deep` have not run since BASIC and Slides were added.
- Windows display scaling and a second monitor have not been tried.

### Unfinished in the apps

| App | Missing |
|---|---|
| Fed | notices; mute and block; delete and edit your own posts; quiet rules and a session budget |
| Reader | links and footnotes in a book; looking up a word; perhaps PDF |
| BASIC | watching the 6502 work, one instruction at a time; Turbo-BASIC XL; color changes in the middle of the picture; editing a listed line with the cursor |
| File | totals and reports; fields worked out from others |
| Slides | a second window for the speaker; pictures |
| DOS | several files at once; find a file; other drives; recent files. Nine apps have a number, and the tenth goes under More |
| Writer | dictionaries other than English; dated copies |

### Unfinished in the framework

- **Highlighting** in the editor, for BASIC, Markdown and code. See the wish list.
- **`SaveAs` and `FilePicker` everywhere.** Writer, Reader and File still open by typing a name or from one
  folder.
- **Installing someone else's app** without a command line, with a plain warning that it runs their code.
- **The framework as a package without the apps.**
- **A signed Windows program,** and one for macOS and Linux if anyone asks.
- **One small game,** to find out what games need. BASIC has shown that moving pictures and sound work.

### If I had to choose

1. The BASIC fault above, because it loses work.
2. Push, look at CI, run the mutants.
3. A week of real use, writing down what grates.
4. The 6502 stepper, or Fed's notices, whichever that week asks for.

## Decisions

| Date | Decision |
|---|---|
| 2026-12-28 | Own window through pygame-ce. No terminal version. |
| 2026-12-28 | Written for strong coding models. Making it work with low-end models is out of scope. |
| 2026-12-28 | Safari Writer is **redesigned, not copied**. Reuse its code that has no Textual in it; judge every feature by usefulness first and faithfulness second. |
| 2026-12-28 | Full screen gets **bigger letters**, not more rows. Still 24 rows, still whole-number scaling. |
| 2026-12-28 | Order of apps: **Writer, Fed, Reader.** |
| 2026-12-28 | Writer handles `.txt` and `.md` and exports HTML. `.sfw` is dropped; no typesetting, no printing of our own. |
| 2026-12-28 | No mail merge and no dBase **in Writer**. |
| 2026-12-28 | Mail merge after all, as part of a card file with good forms, and on CSV files. Still no dBase. |
| 2026-12-28 | Modern keys and habits (`^S`, `^C`, SHIFT to select) with Atari looks and flow. |
| 2026-12-28 | No `.env` files. Secrets live in the system credential store, or arrive through `keynest run`. |
| 2026-12-28 | Safari BASIC first runs old programs exactly, judged by an emulated Atari. Modern additions come second and must be switched on. |
| 2026-12-28 | Mouse yes. Joysticks and other rare hardware no. |

## Milestones

Each one ends with something usable. Only the next one or two are planned in detail.

### 0. Proof of concept (done 2026-12-28)

Framework, Notes, Disk, Specimen, `APP_GUIDE.md`, `safari-ui look / check / new`.

### 1. Design system and skills (first draft done 2026-12-28)

- [x] `DESIGN.md`, with real screens from an offline Safari Fed prototype.
- [x] Procedures in `ops/` with thin skills: `safari-new-app`, `safari-port-screen`,
  `safari-design-review`.
- [x] `safari-ui check` visits every screen an app lists in `samples()`.
- [ ] The maintainer marks up `DESIGN.md`; settle its open questions.

### 2. Safari Writer: write (built 2026-12-28)

Plan, formats and the keep/change/drop list: [WRITER.md](WRITER.md). Grows out of Safari Notes.

- [x] The maintainer approved the plan.
- [x] `.txt` and `.md`, with Markdown marks shown in inverse or hidden; bold and italic keys.
- [x] Replace, word count, alphabetize, recovery copy after a crash.
- [ ] The maintainer writes something in it and says what grates.

### 3. Full screen and comfort (built 2026-12-28)

- [x] Full screen that fills the screen. No new font was needed: with one row taken out of the
  8x16 letters, 80x24 is 640x360, which is exactly 1080p at 3x, 1440p at 4x and 4K at 6x. The
  15-row letters are used whenever they allow a larger scale, in windows too.
- [x] Tried on a real 1920x1080 display: entering and leaving. Sharp under Windows display scaling
  by design, but not yet tried with scaling on or with a second monitor.
- [x] Colors, columns and full screen are remembered, for all apps together.
- [x] Mouse: click, double click, drag, wheel, and the key bar.
- [x] A window fills with the picture too, at any size, bending its shape slightly. Black borders
  only appear in windows of an odd shape.
- [x] `F11  Full screen` in every first menu.

### 3b. Safari DOS (built 2026-12-28)

- [x] The front door (`make run`): starts the other apps in the same window, and survives them.
- [x] Directory: open a file in its app, view, copy, rename, new folder, sort, delete to the recycle
  bin. Nothing is overwritten.
- [ ] Later, if missed: select several files, find a file, other drives, recent files.

### 4. Safari Writer: verify and finish (built 2026-12-28)

- [x] Spelling, with a personal dictionary.
- [x] Preview, heading list, HTML export opened in the browser, which does the printing.
- [ ] Exit test: something real written, checked and printed.

### 5. Background work (built 2026-12-28)

- [x] `self.work(label, job, then)`: slow jobs in a thread, a label on the message line, errors shown,
  results dropped if the user has left.
- [x] Emoji, fancy letters and scripts the font lacks: `plain(text)`.

### 6. Safari Fed

Plan, and what was kept or dropped from the old one: [FED.md](FED.md).

- [x] Read-only (built 2026-12-28): sign in and out, home, mentions, saved, older posts, threads, read
  marks, server filters. Tested against `mastodon_mock`.
- [ ] The maintainer reads with a real account and says what grates.
- [x] Profiles, search, hashtags, follow.
- [x] Writing: reply, post, favorite, boost, save, drafts, audience, content warnings, with a wider
  permission. Never tested by posting to a real account.
- [ ] Notices; mute and block; delete and edit your own posts.
- [ ] Calm: quiet rules, session budget.
- [ ] Exit test: a week of using it instead of the web client.

### 7. Safari Reader (first version built 2026-12-28)

For long reading, in the manner of a Kindle: one page at a time, and it remembers your place.

- [x] EPUB, HTML, Markdown and text. A shelf of opened books; looking for books in a folder.
- [x] Pages, contents, bookmarks, find, percentage, minutes left in the chapter. The place survives
  restarts and a change of width.
- [x] Copy protected books are refused politely.
- [ ] Links and footnotes inside a book. They are plain text for now.
- [x] Free books from Project Gutenberg: 70 or so categories, the top 100, subjects and search, always
  most downloaded first, with the counts shown.
- [ ] Looking up a word. PDF only if its text comes out well enough.

### 7b. Memo Pad and attract mode (built 2026-12-28)

- [x] The Atari 400/800 Memo Pad, with the one thing it lacked: nothing is ever lost. One memo, saved at
  every key; no files, no second memo. Clear can be undone, even after a restart.
- [x] Attract mode for every app: after eight quiet minutes the colors dim and drift.
- [ ] Perhaps: the inverse key and the graphics characters, which Memo Pad had. Plain text cannot
  hold inverse letters, so this needs an idea first.

### 8. Sharing apps

- [x] Safari DOS starts every installed app (see 3b); an app from another package shows up too.
- [x] Plugins: any installed package can add an app through the `safari.apps` entry point. Convention
  for PyPI: `safari-app-NAME`. Proven with a package outside this repository.
- [ ] The framework published separately from the apps; a standard way to install someone's app.
  Installing one runs its code, so say so plainly.
- [x] A Windows program that needs no Python: a folder in a zip. It starts in under a second; a single
  file took three and a half.
- [ ] The same for macOS and Linux, if anyone asks. A signed program, so that Windows does not warn.

### 9. Forms, options, pictures and sound (built 2026-12-28)

- [x] Forms: ten kinds of field, masks drawn as text, letters, tables with totals, tagging.
- [x] F2 Options, the same in every app: colors, columns, full screen, attract mode, splash screens as
  pictures, text or off, sounds, key click.
- [x] Splash screens from 160x96 pictures in four colors, with rolling rainbows, and a short tune.
- [x] Widget tour: every part and screen, next, next, next. A test makes new widgets join it.
- [ ] Pictures for more than splash screens: charts, Safari View, one small game.

### 10. Safari File (first version built 2026-12-28)

Cards in plain CSV files, after Synfile+ and the Home Filing Manager.

- [x] Cards as forms, a layout editor with seven kinds of field, sorting, query by form with
  comparisons, wildcards and either-or.
- [x] Mail merge: a letter from Safari Writer, a card for each reader, a preview of every letter, and one
  page for the browser to print. Empty address lines close up, and `{{title|Friend}}` has a fallback.
- [x] Address labels, US and A4, skipping those already used, and envelopes.
- [ ] Totals and reports. Fields worked out from others.

### 11. Safari BASIC (Atari BASIC and modern BASIC built 2026-12-28)

How it works and how it is judged: [ops/basic.md](../ops/basic.md).

- [x] Runs programs for the Atari 400, 800, XL and XE: listings and files made with SAVE, with graphics,
  sound, players, redefined letters and small machine code. About 450 old programs were tried.
- [x] READY, the joystick on the arrow keys, START, SELECT and OPTION, a listing editor, five demos.
- [x] New things, switched on by `OPTION MODERN`: strings without DIM, blocks for IF and loops, procedures
  and functions with their own variables, lists, dictionaries, TRY.
- [x] Assembler inside a program, and [a guide to the 6502](../docs/understanding_6502.md).
- [ ] Watching the 6502 work: registers and memory, one instruction at a time.
- [x] Replace the interpreter in Safari Writer, part of which went back to a GPL program.
- [ ] Turbo-BASIC XL. Color changes in the middle of the picture.

### Safari Slides

- [x] [Write, arrange and present SlideMD decks](SLIDES.md), with notes and reveals.

## Wish list

- **Syntax highlighting** in the editor. With one ink color it can only mean bold, underline and
  plain, so: keywords bold, comments underlined. Pygments is the likely tool, as an optional extra. It
  is a tokenizer and not a parser, is pure Python, and knows hundreds of languages. A plain keyword
  list looks simpler but marks the "if" inside every comment and string. The hard part is ours:
  the editor formats one line at a time, and strings and comments run over several.
- **Dated copies** at every save, to bring back an older version.
- **Lost UI patterns** worth reviving. The maintainer is digging through old software.

## Open questions

- The design questions at the end of [DESIGN.md](DESIGN.md) and [WRITER.md](WRITER.md).

## Before the first release

- [x] GitHub Actions (tests on Linux, Windows and macOS; releases), all locked, and a changelog kept
  with `kaclm`.
- [x] Quality gates: [ops/quality.md](../ops/quality.md).
- [ ] The one-time steps in [ops/changelog_and_release.md](../ops/changelog_and_release.md).

## How we work

- One milestone at a time, with a short plan in `spec/` when it starts.
- If an app needs something the framework lacks, the app comes first: build it there, and move it
  into `safari_ui` when a second app wants it.
- After each milestone, use the thing for a while, then revise this file.
