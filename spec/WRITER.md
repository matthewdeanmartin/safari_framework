# Safari Writer: plan

_Approved 2026-12-28. Step 1 is built (`make run`)._

**AtariWriter if it had kept the vibes and kept up with the times.**

A place to write prose. You see your words, the marks that format them, and nothing else.

## Files

| Format | Open | Save | Why |
|---|---|---|---|
| `.txt` | yes | yes | Everything reads it. Saved exactly as typed. |
| `.md` | yes | yes | **This is our rich text.** Headings, bold, italic, lists, quotes, links. |
| `.html` | no | export | For printing, mailing or pasting elsewhere. One way only. |
| `.docx` | no | perhaps, later | Only if someone asks for Word files, and then by handing the Markdown to Pandoc if it is installed. We never edit it. |
| `.epub` | no | perhaps, later | The Reader needs to understand EPUB anyway, so exporting to it may become cheap. |
| `.rtf`, `.odt`, `.sfw` | no | no | See below. |

**Why Markdown is enough.** It is print codes that won: plain characters in the text that mean
"bold from here to here". AtariWriter worked the same way. Editing `.docx`, `.odt` or `.rtf` means
handling styles, tables, tracked changes and embedded objects, or silently destroying them on save.
That is the tail wagging the dog. A format we can only half support is one we must not save.

`.sfw` is dropped. There are no files in it to rescue.

## Formatting on screen

Markdown marks stay visible and are drawn **in inverse**, the way AtariWriter showed its print codes.
`^B` puts bold marks around the selection, `^I` italic marks. The file holds ordinary Markdown.

```text
+----------------------------------------+
| letter.md                          4:1 |
|# Dear Atari                            |   "#" is inverse
|                                        |
|I have **one** complaint.               |   each "**" is inverse
```

`^K` hides the marks. Bold words are then simply bold and italic ones underlined. The paragraph you
are in keeps its marks, so the cursor never moves through characters you cannot see.

`^H` lists the headings, `F7` checks spelling, `^E` exports HTML.

`^P` shows a **preview**: marks hidden, headings and lists laid out, reading only. That is the
"barely WYSIWYG" part.

## Keep, change, drop

Judged by usefulness first, faithfulness second. Based on the old Safari Writer specs, which came
from the AtariWriter 80 manual.

| Feature | Verdict | Notes |
|---|---|---|
| Menu hub with letters | keep | Create, edit, open, verify spelling, export, quit |
| Word wrap, paragraphs as single lines | keep | Already in the framework |
| Spelling (Verify) | keep | See below |
| Search and replace, one or all | keep | Add ignore-case; drop the 37-character limit |
| Word count of a selection or file | keep | |
| Alphabetize selected lines | keep | Costs ten lines and is charming |
| Personal dictionary | keep | A plain text file, one word per line |
| Undelete line | change | Undo and redo |
| Mark block, then act | change | SHIFT and arrows, then `^X` `^C` `^V` |
| Bold, underline, center codes | change | Markdown bold and italic. No centering |
| Section headings | change | `#` marks. A list of headings to jump to; no automatic numbers |
| Print | change | Export HTML and open it in the browser, which prints |
| Backups | change | Automatic recovery copy, offered after a crash |
| Index of files | change | Pick from the folder; Safari DOS does the rest |
| Global format: margins, columns, justify, page length | drop | Typesetting. The HTML gets one good stylesheet |
| Headers, footers, page waits, chained files | drop | For paper, and for memory we no longer lack |
| "Bytes free", fixed line limits | drop | We have memory |
| Type-over mode | drop | Mostly met by accident |
| PostScript and direct PDF | drop | Browsers save as PDF |
| Mail merge and form blanks | drop | Not missed. If ever wanted: a CSV file and `{{name}}`, no database |
| Git, macros, running programs, code highlighting | drop | A different app |

### Spelling

A separate step you choose, like the old Proofreader, not wavy lines while you type. It walks through
the unknown words one at a time, each shown in its sentence: correct it, accept it once, accept it
throughout, or add it to your dictionary. The engine is Enchant (through `pyenchant`), as before.

It should skip Markdown links and code, and accept `don’t` with a curly apostrophe.

## No database

Neither AtariWriter's merge database nor dBase comes into Writer. dBase is a programming environment
in disguise: worth admiring, costly to learn and to build. If the suite later wants an address book
or card file, that is its own small app with cards and a list, judged on its own merits.

## What we take from the old code

Less than expected, now that `.sfw` is gone. `format_codec`, `document_io` and the exporters all
serve that format, and `TextEdit` already does what `editor/document.py` did. That leaves:

- `proofing.py` and its tests, for spelling;
- `autosave.py`, for ideas about backups;
- the tests for search and replace, as a list of awkward cases.

## Steps

Each leaves a working app. Safari Notes becomes Safari Writer at the first step.

1. **Write** (done 2026-12-28)**:** `.txt` and `.md`; inverse marks, `^B`, `^I`; replace; word count; alphabetize; recovery
   copy.
2. **Verify** (done 2026-12-28)**:** spelling and the personal dictionary.
3. **Finish** (done 2026-12-28)**:** preview, heading list, HTML export and "open in browser". Exporting must not let
   scripts in a Markdown file run in the page.

**Exit test:** write something real, check its spelling, and print it, without opening another
word processor.

## Decided

- Marks can be shown or hidden with `^K`; shown at first.
- New files are `.md` unless named otherwise.
- `^P` is Preview; Fed publishes with `^RETURN`.

## Known limits

- Marks inside a fenced code block are treated as marks in the editor. The preview and the export
  use a real Markdown parser and get it right.
- Spelling has English dictionaries only, unless others are installed for Enchant.
- Closing a crashed window can lose the last two seconds of typing, or up to thirty if you never
  pause.
