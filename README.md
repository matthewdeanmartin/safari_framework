# safari_framework

A UI framework for making apps that feel like pre-GEM Atari software: 24 rows, 40 or 80 columns,
two colors, inverse video and a keyboard, with a modern computer underneath. It opens its own
window, so there is no terminal involved.

This is young software. Safari DOS is the front door; from there you start Writer, Memo Pad, Reader,
Fed (Mastodon), and File (cards and mail merge).

## Try it

From a checkout, with [uv](https://docs.astral.sh/uv/):

```bash
make install
make run            # Safari DOS: launches the other apps, looks after files
make run-writer     # Safari Writer, for .txt and .md files
make run-memo       # Memo Pad: one memo, never lost
make run-reader     # Safari Reader, for EPUB and other books
make run-fed        # Safari Fed, a calm Mastodon client, with a demo
make run-file       # Safari File: cards, and letters to everyone on them
make run-basic      # Safari BASIC: old Atari programs, and an Atari at READY
make run-widgets    # a tour of every widget
make run-specimen   # the font and block graphics
```

F1 is help, F2 is options, ESC goes back, F9 switches between 40 and 80 columns, F10 changes colors, F11 is full
screen.

Safari BASIC has guides: [modern BASIC](docs/modern_basic.md), and
[understanding the 6502](docs/understanding_6502.md).

- `safari_ui/` is the framework.
- `safari_apps/` holds the apps.

## Make your own

Tell your LLM: *"Read safari_ui/APP_GUIDE.md and make me an app that ..."*, or run
`make new-app NAME=recipes` and edit the result.

## Credits

The font is [Unscii](http://viznut.fi/unscii/) by Viznut (public domain), with a few glyphs of our
own. Books come from
[Project Gutenberg](https://www.gutenberg.org).
