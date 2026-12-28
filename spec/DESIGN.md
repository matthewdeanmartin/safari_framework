# Safari design system

_Draft 1, 2026-12-28. Mark it up._

Why Safari apps look and behave as they do, for anyone, human or LLM, designing one.
`safari_ui/APP_GUIDE.md` is the short how-to. The screens below are from Safari Fed
(`make run-fed`, then D for the demo), with empty rows left out.

## The idea

In 1982 the document filled the screen because there was no room for anything else. Losing that was
an accident of having space to spare. We keep the discipline and drop the hardship: files of any
size, real Unicode, undo, the network, modern keys.

1. **The content is the interface.** Frame: three rows. Content: twenty-one.
2. **One screen, one job.** Need another job? Go to another screen, and ESC brings you back.
3. **Everything can be found.** The key bar shows the main commands and F1 shows them all.
4. **Calm.** Nothing blinks, badges, counts up or arrives uninvited.
5. **Atari looks, modern habits.** Where they conflict, looks follow the Atari and hands follow
   what people already know: `^S` saves, `^C` copies, SHIFT selects.

## Types of screen

Use one of these. If none fits, first ask whether the screen has two jobs.

### Hub

Where an app starts: a short list in the middle of the screen. Use `Menu`, or a `ListBox` when the
rows show live counts.

```text
+--------------------------------------------------------------------------------+
| Safari Fed (demo)                                                              |
|                                                                                |
|                          Home                   4 new                          |
|                          Mentions               1 new                          |
|                          Saved                      1                          |
|                          Drafts                     1                          |
|                                                                                |
| F1  Help  ESC  Back  RETURN  Open  C  Compose                                  |
+--------------------------------------------------------------------------------+
```

### Index

Many things, one line each, full width. The title says what the list is, the status sums it up.
Put the column people scan for first, and let the least important one shrink.

```text
+--------------------------------------------------------------------------------+
| Home                                                                     3 new |
|  marguerite     Low tide at 6:10 this morning. Found a chiton the size of…  12m|
|● bram           @you The 1050 drive lives! It was the belt. It is always …  25m|
|● ottoline       New essay: “Every tool teaches its user how to think.” 4,…   1h|
|● kestrel        [Bird death]                                                 2h|
|  bram           Unpopular opinion: 40 columns was enough. We used the res…   3h|
|                                                                                |
| F1  Help  ESC  Back  RETURN  Read  C  Compose                                  |
+--------------------------------------------------------------------------------+
```

The same screen at 40 columns loses width, not meaning:

```text
+----------------------------------------+
| Home                             3 new |
|  margueri… Low tide at 6:10 this …  12m|
|● bram      @you The 1050 drive li…  25m|
|● ottoline  New essay: “Every tool…   1h|
|● kestrel   [Bird death]              2h|
|  bram      Unpopular opinion: 40 …   3h|
|                                        |
| F1  Help  ESC  Back  RETURN  Read      |
+----------------------------------------+
```

### Reader

One thing, in full. `N` and `P` step to the next and previous without going back to the index.
Details such as counts come after the text, in words, not icons.

```text
+--------------------------------------------------------------------------------+
| marguerite@tidepool.example                                           12m  1/5 |
|Low tide at 6:10 this morning. Found a chiton the size of my thumb, holding on  |
|to its rock with great conviction.                                              |
|                                                                                |
|I have been thinking about its work ethic all day.                              |
|                                                                                |
|[Image: A small oval chiton on wet grey rock, beside a thumb.]                  |
|                                                                                |
|3 replies   14 boosts   41 favorites                                            |
|                                                                                |
| F1  Help  ESC  Back  N  Next  P  Previous  R  Reply  F  Favorite  B  Boost     |
+--------------------------------------------------------------------------------+
```

### Editor

The page is blank and all yours. The status shows the one number that matters: line and column in
Writer, characters left in Fed.

```text
+--------------------------------------------------------------------------------+
| Reply to bram@sectors.example                                         478 left |
|@bram@sectors.example                                                           |
|                                                                                |
| F1  Help  ESC  Back  ^RETURN  Publish  ^S  Save  ^F  Find  ^G  Again           |
+--------------------------------------------------------------------------------+
```

### Form

_Not built yet._ One field per line, label on the left, value on the right: global format, account
settings, a card in Safari File. The first app to need one designs it.

### Page

For long reading: one page at a time, never scrolling. SPACE and the right arrow go on, the left arrow
goes back, and the reader's place is kept without asking. Lines are at most about 65 letters.

### Pad

One document, always there, saved at every key. No files, no names, no "save". See Memo Pad. Use it
when the user would be surprised that anything could be lost.

### Questions

Never a screen and never a box. They use the message line, so you can still see what you are being
asked about.

## Keys

Letters act on lists and readers, where nobody is typing. `^` letters act where they are.

| Key | Everywhere it appears, it means |
|---|---|
| `F1` `ESC` `F9` `F10` `F11` | help, back, columns, colors, full screen (framework) |
| `RETURN` | go into the selected thing, or accept |
| Arrows, `PAGE UP/DOWN`, `HOME`, `END` | move |
| `^S` | Save |
| `^F` `^G` `^R` | Find, Again, Replace |
| `^Z` `^Y` | Undo, Redo |
| `^X` `^C` `^V` | Cut, Copy, Paste |
| `^A` | Select all |
| `^B` `^I` | Bold, Italic, where text can have them |
| `^P` | Preview |
| `F7` | Spelling |
| `^RETURN` | send or publish, always with a question |
| `N` `P` | next, previous, in a reader |
| `C` | create or compose; in a directory, copy |
| `V` | view: show without changing |
| `F` `G` | find, again, where nobody is typing (in a post, `F` is favorite) |
| `T` | contents, or a thread |
| `^L` | clear, in Memo Pad; alphabetize, in Writer |
| `D` | delete, always with a question |
| `Q` | quit, in a hub menu only |

`safari-ui check` enforces the `^` rows and `F7`. A screen's own commands come before inherited ones in the
key bar; define the most useful first.

## Mouse

A convenience, never a requirement, and nothing on screen exists only for it. Click selects or places
the cursor, double click opens or takes a word, drag selects text, the wheel scrolls, and the key bar
can be clicked. The pointer hides while you type.

## Size

The letters fill the screen, as they did on the family television. A window may bend the picture by a
few percent to leave no border; full screen on a 16:9 monitor is exact and perfectly sharp.

## Inverse video

It is the only emphasis, so spend it carefully. It marks the title bar, key caps, the selected row,
selected text and the cursor. In a document it also marks
formatting codes, as AtariWriter did. Do not use it for headings, warnings or decoration. For a heading, use
a blank line and plain words.

## Bold and underline

For the words of a document only: a heading, a bold phrase, italics (underlined, as on a typewriter).
Never for labels, titles, messages or lists of things.

## Characters as graphics

One symbol may carry meaning in a list, such as `●` for unread. Explain it in F1. Block graphics are
for pictures and charts, where the picture is the content. Never draw frames, dividers or logos.

## When nobody is there

After about eight quiet minutes the colors dim and drift, as on the Atari, until a key or the mouse
moves. It spares the screen. Safari DOS can switch it off. Apps do nothing for it.

## Words

| Write | Not |
|---|---|
| Saved letter.txt | File saved successfully! |
| Cannot open a.txt: No such file | Error 2: FileNotFoundError |
| Delete this note? | Are you sure you want to delete this note? |
| Nothing here. | No items found to display |
| Again | Find next occurrence |

Labels start with a capital and have one or two words. Use the same word for the same thing across
apps: *save*, *open*, *delete*, *mailbox*, *note*.

## Trust

- Ask before destroying, publishing or sending. Do not ask before anything that can be undone.
- Never lose typing. Report unsaved work through `unsaved()`.
- Say what really happened. A demo that sends nothing says so.
- A failure leaves the user where they were, with their work, and one sentence about why.

## Seen in the wild: do not

- One screen with modes, where the same key does different things. Safari Writer's old Fed screen
  held index, reader, thread and compose, with about 25 single keys. Here they are separate screens.
- A border around the whole screen. The monitor has one.
- A splash screen. It is a toll booth.
- Three columns of menu items. Make a second menu.

## Open questions for the maintainer

1. **Hub placement:** centered, as above, or at the top left as a real AtariWriter menu might be?
2. **Key bar:** always visible, or hidden while writing so that the page gets another row?
3. **Sound:** should a key click be part of the design, off by default?
