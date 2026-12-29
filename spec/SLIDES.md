# Safari Slides

Write, arrange and give a talk without leaving Safari.

| Screen | Job |
|---|---|
| Hub | create, open, try the example, recover |
| Deck | the slides by title: edit, create, move, delete, view, save, export |
| Slide | an editor; `^P` previews, `^N` goes to the notes, `^S` keeps the slide in the deck |
| Slide show | one slide, without the frame. SPACE goes on, ESC goes back to the slide you were on |
| Notes | `S` in the show: what you meant to say, and what comes next |

## The file

SlideMD, as in the older suite: Markdown, with `---` between slides. `+ ` or `<!-- fragment -->` is shown one
key later. After a line `Note:`, or between `::: notes` and `:::`, comes what only the speaker sees.

- What we do not understand is kept: settings of the deck and of a slide, line endings, and `----`, which the
  older viewer shows below and we show next.
- Inside a code block, nothing means anything.
- Slides are written with empty lines around the breaks. Without them, other Markdown tools take the line above
  `---` for a heading.
- A `.md` file can be opened, and is saved as a new deck.

## Changed from safari_writer/safari_slides

It was a viewer, and is an editor. The notes overlay became a screen of its own, because there is one window and
the audience sees it; `^E` makes a page to print, with the notes under each slide.

Not here: images, themes, footers, PowerPoint, and a second window for the speaker.
