# Quality gates

What stands between a mistake and a user. A gate that cries wolf gets ignored, so each one here has
earned its place; the last column says how.

## On every push: `make check`, about a minute

| Gate | Fails when | Worth it because |
|---|---|---|
| Tests, branch coverage | below 91% in all, 80% in any file, 95% where work can be lost | it pointed at untested disk errors |
| Approved screens | any screen looks different, at 40 or 80 columns | the UI cannot drift unseen |
| Approved pixels | the font, styles, inverse or pictures change | same on every system |
| No screen escapes | a new screen is missing from `samples()` | it found one at once |
| House rules (`safari-ui check`) | text is cut off, a key is misused, an app imports the wrong thing | it caught its own author |
| Rules for any input (Hypothesis) | a rule breaks for an input nobody thought of | see below |
| The monkey | 500 random keys and clicks per app crash it, trap it or break the frame | see below |
| Readable colors | a palette has less than 4.5:1 contrast | |
| mypy strict, Ruff, complexity at most 15 | | |
| Warnings are errors | a library is about to change under us | |
| Changelog format | | |

CI also runs the tests on Windows and macOS, and builds and starts the Windows program.

## Every week, or by hand

| Job | What |
|---|---|
| `make monkey MONKEY_ROUNDS=100` | the monkey, for much longer |
| `make deep` | Hypothesis with 3,000 new examples for each rule |
| `make mutants` | plants about 950 small bugs in the code that looks after people's work, and fails if the tests notice fewer than 82%. Linux only; survivors are in `build/mutants.txt` |

They are random, so they may find something on a day when nobody changed anything. That is the point.
Turn each find into an ordinary test, with a note of who found it.

## Hall of fame

Found on 2026-12-28, the day these were set up:

- **Monkey:** F1 while a post was being published ended Safari Fed.
- **Monkey:** `.` as a file name ended Safari Writer.
- **Hypothesis:** a card for someone named Nan could not be sorted.
- **Hypothesis:** narrow spaces, as in French, were shown as boxes; a letter typed into a telephone
  number left a bracket behind.
- **Mutants:** Memo Pad could overwrite a memo that another program had saved in an old encoding, and
  nothing tested that crash recovery remembers which file the work came from.

## Changing a screen on purpose

```bash
make screens          # approve how everything looks now
git diff tests/screens
```

Read the difference as a design review. For pixels, look at the changed `.png` files.

## Keeping the gates honest

- Raise a floor when the number has grown. Never lower one to get a change through.
- Rules that were tried and left out: unused arguments and reassigned loop variables. They found 26
  places and no mistakes.

## What no gate here covers

- Real keyboards, the system clipboard, a second monitor, and display scaling other than 100%.
- Whether a printed label lands on its sticker.
- Real Mastodon servers. Posting is tested only against `mastodon_mock`.
- Screen readers: a window of pixels is silent to them. That is a known limit of the design.
- Whether it is any fun. Use it.
