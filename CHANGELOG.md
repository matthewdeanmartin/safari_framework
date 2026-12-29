# Changelog
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]
### Added
- A framework for apps with the look and feel of pre-GEM Atari software: 24 rows of 40 or 80 letters, two colors, keyboard first, with a guide for people and LLMs, a template, and tools to look at and check an app.
- Safari DOS starts every installed app in one window and looks after files. Deleted files go to the recycle bin.
- Safari Writer edits .txt and .md files, with spelling, preview, HTML export for printing, and recovery after a crash.
- Memo Pad keeps one memo and saves it at every key.
- Safari Reader opens EPUB, HTML, Markdown and text a page at a time, and finds free books at Project Gutenberg, most downloaded first.
- Safari Fed reads Mastodon and can post, with separate sign-ins for reading and for posting.
- Safari File keeps cards in CSV files, finds them by form, and prints merged letters, address labels and envelopes.
- Widget Tour shows every part of the framework, and Specimen shows the letters.
- F2 opens options shared by all apps: colors, columns, full screen, attract mode, splash screens and sounds.
- Safari BASIC runs programs for the Atari 400, 800, XL and XE, from listings or files made with SAVE, with graphics, sound, players and small machine code. It starts at READY, too.
- Safari BASIC has a modern half, switched on by OPTION MODERN in the first line: functions and procedures with their own variables, blocks, strings without DIM, lists, dictionaries, TRY and CATCH, and programs without line numbers.
- Safari BASIC has a 6502 assembler, in ASM blocks, and docs/understanding_6502.md explains machine code from the beginning.
- Safari BASIC browses folders for programs, shows the listings of its demos, takes a pasted listing, and lists all abbreviations. A running program says how to stop it, and Ctrl+C and Break stop it too.
- FilePicker, a ready-made screen for choosing a file from any folder.
- Write, arrange and present SlideMD decks in Safari Slides, with speaker notes and one-at-a-time reveals.
- Safari Slides keeps a recovery copy, shows your notes with S during a show, uses the whole screen for slides, and exports a page to print with the notes.
- For app authors: SaveAs asks where to save, Recovery keeps copies of unsaved work, frame = False gives a screen all 24 rows, and safari-ui look --all shows every screen at both widths.

### Changed
- Save as, in Writer and BASIC, can walk through folders.

### Fixed
- Safari BASIC asks before it forgets a program you have not saved, and brings it back after a crash. ^S saves it from READY.
