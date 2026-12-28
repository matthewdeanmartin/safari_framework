# Port a screen from Safari Writer

The old suite is in `../safari_writer`. Read it; do not change it.

The aim is a redesign that gets the job done on a modern computer and feels like AtariWriter. It is
not a translation of the Textual screen.

1. **List what the old screen does**, from its key handler, its spec in `../safari_writer/spec/` and
   its tests. Include what happens on failure.
2. **Mark each item keep, change or drop**, with a reason of a few words. Prefer usefulness to
   faithfulness. Things to drop on sight: workarounds for terminals, keys chosen because a terminal
   swallowed the better one, and decoration. Show the list to the maintainer before writing code.
3. **Split modes into screens.** One old screen with a `view_mode` becomes several small ones.
4. **Find the reusable logic.** Take modules that import neither `textual` nor `rich`, with their
   tests. Check what else they import; leave behind what only served the old UI. Record where each
   file came from in its docstring.
5. **Build it** from step 5 of `ops/new_app.md`.
6. **Check files both ways** if the feature saves anything: old files open here, and nothing is lost
   on saving them again.
7. **Record** the keep/change/drop list in `spec/`, so nobody has to ask later why something is gone.
