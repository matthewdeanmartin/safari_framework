# Safari Framework

What comes next, and what has been decided: [spec/ROADMAP.md](spec/ROADMAP.md).

A Python UI framework for apps that feel like pre-GEM Atari software, and sample apps.
pygame-ce draws the window. `uv` manages the environment.

## Layout

- `safari_ui/`: **the framework.** Reusable and composable. Never imports an app.
  - `grid.py` (screen of characters), `parts.py` (list, text and line editors), `app.py`
    (screens, frame, app), `kit.py` (ready-made screens), `font.py`, `palette.py`, `keys.py`.
  - `window.py` is the only module that imports pygame.
  - `apps.py`: how apps describe themselves and are found and launched.
  - `check.py`, `cli.py`, `testing.py`, `template/`: tools for app authors.
  - `__init__.py` is the whole public API for apps.
- `safari_apps/<name>/`: **the apps.** Each imports only `safari_ui` and itself.
- `spec/`: `DESIGN.md` (the design system), `ROADMAP.md`.
- `ops/`: procedures for people and agents. Skills in `.claude/skills/` and `.agents/skills/` only point to them: edit the
  `ops/` file, not the skill.
- `tests/`: the boundaries above are tested. New apps are checked automatically.

## Making or changing an app

Read [safari_ui/APP_GUIDE.md](safari_ui/APP_GUIDE.md) first and follow its house rules. [ops/new_app.md](ops/new_app.md) is the procedure; to bring over a Safari Writer screen,
use [ops/port_screen.md](ops/port_screen.md); when the screens are there, review them with
[ops/design_review.md](ops/design_review.md). Look at every screen with `uv run safari-ui look` at both 40 and 80
columns.

If an app needs something the framework lacks, do not work around it in the app. Add it to
`safari_ui` if a second app would plausibly use it; otherwise keep it as a small class in the app.

## Safari BASIC

Read [ops/basic.md](ops/basic.md) first. An emulated Atari decides what is right, not memory. Never commit
other people's programs, and do not copy from the old `safari_basic` in Safari Writer's history. The engine
imports nothing of Safari, because Safari Writer has a copy of it.

## Changing the framework

- Do not add colors per character, borders, panels or overlapping windows. The
  limits are the product.
- Update `APP_GUIDE.md` and `template/` with any API change.

## Secrets

No `.env` files, ever: see "Secrets" in [spec/FED.md](spec/FED.md). Do not open or print a user's
tokens. Tests use a fake credential store and `mastodon_mock`, never a real account.

## Workflow

- User-visible changes get a changelog entry: [ops/changelog_and_release.md](ops/changelog_and_release.md).
- After changing a workflow: `gh actions-lock --no-interactive`, then `actionlint`.
- `make check` before calling work done. What it checks, and why: [ops/quality.md](ops/quality.md).
- A screen changed on purpose? `make screens`, then read `git diff tests/screens` as a review.
- A bug found by the monkey, Hypothesis or a mutant becomes an ordinary test.
- `make` lists the jobs.
- Always `uv run ...`, never bare `python`. Git Bash syntax.
- Commit once per sprint (one conversational round), after `make check` passes. This is a standing
  rule from the maintainer. No co-author or AI attribution lines. Push only when asked.
