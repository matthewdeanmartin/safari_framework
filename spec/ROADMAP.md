# Roadmap

_Last updated 2026-12-28. Living document: reorder it whenever use teaches us something._

## Vision

> AtariWriter if it had kept the vibes and kept up with the times, instead of becoming culturally
> irrelevant.

Software for getting things done on a modern computer, with the look and feel of AtariWriter-era
Atari. Two things are built side by side:

- **The framework and its design system**, so that a capable LLM can make an app that belongs.
- **The Safari suite**, Writer first, then Fed, then a book reader. Real apps decide what the framework needs.

## Decisions

| Date | Decision |
|---|---|
| 2026-12-28 | Own window through pygame-ce. No terminal version. |
| 2026-12-28 | Written for strong coding models. Making it work with low-end models is out of scope. |
| 2026-12-28 | Safari Writer is **redesigned, not copied**. Reuse its code that has no Textual in it; judge every feature by usefulness first and faithfulness second. |
| 2026-12-28 | Full screen gets **bigger letters**, not more rows. Still 24 rows, still whole-number scaling. |
| 2026-12-28 | Order of apps: **Writer, Fed, Reader.** |
| 2026-12-28 | Writer handles `.txt` and `.md` and exports HTML. `.sfw` is dropped; no typesetting, no printing of our own. |
| 2026-12-28 | No mail merge and no dBase. Both cost more than they give. |
| 2026-12-28 | Modern keys and habits (`^S`, `^C`, SHIFT to select) with Atari looks and flow. |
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

### 5. Background work

Fed cannot exist without it.

- [ ] Run a job without freezing the window: progress, cancel, errors shown with `say`.
- [ ] A policy for emoji and Chinese, Japanese and Korean text. Mastodon is full of both.

### 6. Safari Fed: a daily Mastodon client

The second app, and the one that exercises everything: long lists, reading,
writing, accounts, a slow network and other people's text. Text first, manual refresh, no
algorithmic feed. Starts from the prototype and from the Textual-free modules of `safari_fed`
(`client`, `config`, `state`, `services`).

- [ ] Keep/change/drop review of the old Fed, including its unfinished sprints 10 and 11.
- [ ] Read-only first: sign in, home, mentions, catch up from where you left off, older posts.
- [ ] Threads and profiles.
- [ ] Then writing: reply, post, favorite, boost, save. Tested against a mock server, never by
  posting to a real account.
- [ ] Links open in the browser; images appear as their descriptions.
- [ ] Exit test: a week of using it instead of the web client.

### 7. Safari Reader: books and documents

For long reading, in the manner of a Kindle: one page at a time, and it remembers your place.

- [ ] EPUB, Markdown, text and HTML. Look at the old `safari_reader` for what is reusable.
- [ ] Turn pages instead of scrolling; contents; bookmarks; search; time left.
- [ ] A comfortable line length. 80 columns of prose is too wide for long reading.
- [ ] PDF only if its text comes out well enough; a fixed layout does not suit this screen.
- [ ] No books with copy protection.

### 8. Sharing apps

- [x] Safari DOS starts every installed app (see 3b); an app from another package shows up too.
- [x] Plugins: any installed package can add an app through the `safari.apps` entry point. Convention
  for PyPI: `safari-app-NAME`. Proven with a package outside this repository.
- [ ] The framework published separately from the apps; a standard way to install someone's app.
  Installing one runs its code, so say so plainly.
- [ ] Single-file executables.

### 9. Graphics and sound

- [ ] A low-resolution pixel screen with a few colors, inside the same frame.
- [ ] Animation timer. Key click, beeps and simple tones, with an off switch.
- [ ] First users: Safari View, charts, one small game.

### Later

A card file, Slides, BASIC and the REPL. Each gets the
same keep/change/drop review before any code moves.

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

## Before the first push

- [ ] GitHub Actions, and a changelog kept with `kaclm`. Not before the local work has run out.

## How we work

- One milestone at a time, with a short plan in `spec/` when it starts.
- If an app needs something the framework lacks, the app comes first: build it there, and move it
  into `safari_ui` when a second app wants it.
- After each milestone, use the thing for a while, then revise this file.
