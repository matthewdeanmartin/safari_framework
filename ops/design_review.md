# Review an app's design

Look at the screens, not the code: `uv run safari-ui look safari_apps.NAME --all` prints the first screen,
every sample and their help, at 40 and 80 columns. Add `--png build/look` for images, and look at those
as well. If a screen is missing from `samples()`, add it.

Ask of each screen:

- **Job:** can you say in one sentence what it is for? If you need "and", split it.
- **First glance:** is the most important thing the largest or first? Is anything there only to
  decorate or fill space?
- **Type:** is it one of the types in `spec/DESIGN.md`? If not, is there a good reason?
- **Keys:** do shared keys mean what the table says? Does the key bar show the most useful commands
  first, at 40 columns too?
- **Inverse:** does it mark only the frame, the selection, the cursor and key caps?
- **Words:** labels of one or two words, plain messages, no exclamation marks, no jargon.
- **Awkward cases:** empty list, long text, missing glyph, failure, unsaved work.
- **Way out:** does ESC always go one step back without losing anything?

Then compare with a neighboring app. Would a user believe the same people made both?

Report problems by screen, worst first, with the text of the screen. Say which ones you fixed. If two
apps have the same problem, the fix belongs in `safari_ui`.
