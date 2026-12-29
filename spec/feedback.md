# Framework feedback after building Safari Slides

## Could I find the skills?

Yes, through AGENTS.md. The session's Codex skill list contained none of the three
Safari skills. Listing .claude/skills revealed safari-new-app, safari-port-screen and
safari-design-review. All three point to ordinary Markdown in ops/. That made the
procedures usable even without automatic skill discovery.

The easiest improvement is to link [design review](../ops/design_review.md) beside
[new app](../ops/new_app.md) and [port screen](../ops/port_screen.md) in AGENTS.md.
For automatic discovery in Codex, consider adding equivalent pointers under
.agents/skills. Keep the procedures in ops/ so there is still one copy to maintain.

## What earned its keep

- Menu, FilePicker, ListBox and EditorScreen covered almost the whole authoring flow.
  Editing a slide came with undo, find, selection and clipboard support. No framework
  changes were needed. The one custom view handles the timing and layout of reveals.
- Screen.open and close(result) made it easy to cancel a new slide without inserting
  a blank row. The show returns its current index on Esc so the next edit lands on
  the slide the presenter just saw. This would make a useful APP_GUIDE example.
- Robot caught the distinction between seeing text in the editor and projecting it.
  The tests check that private notes stay out of the show and that the file still
  contains them after editing. Screen snapshots alone cannot establish either property.

## Where I spent extra effort

1. **Saving has two meanings.** Ctrl+S in the editor returns a slide to its parent.
   Ctrl+S in the list writes the deck. The framework protects both levels with
   unsaved(), but the key bar says Save for both. Slides now says “Deck changed.
   ^S saves to disk” after an edit. Document this parent/child pattern and a suggested
   message in APP_GUIDE. A second app would help decide whether it needs an API.
2. **Opening a file is simpler than saving one.** FilePicker walks directories.
   Save as still needs a name prompt, suffix handling, a base directory, overwrite
   confirmation and error reporting. A reusable destination picker would help Slides
   and other document apps. Test cancelling a replacement and retrying after a failed
   write before adopting it.
3. **Reviewing narrow screens takes many commands.** At 40 columns the deck bar ends
   at “RETURN Edit”. Create, View and Save needed a hint. In DOS the original summary
   ended at “Write and present …”. Shortening it to “Make slide shows” fixed that.
   A single look command that writes every sample at both widths, with optional F1
   and PNG output, would make this review much easier. Include the real hub too.
4. **Registration on Windows can interrupt development.** After changing the entry
   points, uv could not replace safari.exe while Safari was open. Setting
   UV_PROJECT_ENVIRONMENT=build/slides-venv let me run the checks without closing
   the live app. Mention this option in the new-app procedure.

## Compatibility check

The old suite's documentation deck used underscore separators and metadata formatted
as headings. Its parser tests used dashes. Trying the real deck exposed the wrong
first title, which is now covered by a regression test. The old parser read all 14
slides after conversion and recovered the new example's two reveals and speaker note.
This checks the text interchange used here. Vertical grouping, themes, rich Markdown
and image rendering remain outside [Slides](SLIDES.md).
