# Make a new app

1. **Read** `safari_ui/APP_GUIDE.md` and `spec/DESIGN.md`.
2. **Plan on paper first.** One sentence saying what the app is for. Then its screens: for each, the
   screen type from `DESIGN.md`, its title, its commands, and where RETURN and ESC lead. If the
   request leaves a choice that changes the screens, ask; otherwise choose and say what you chose.
3. **Cut.** Merge or drop screens until each has one job. Four good screens beat nine.
4. **Create it:** `make new-app NAME=...`.
5. **Write the logic first**, in modules that do not import `safari_ui`, with tests.
6. **Write the screens**, then `samples()` with invented data. Include the awkward cases: an empty
   list, a very long name, an accent, a failure message.
7. **Look at every screen** at both widths: `uv run safari-ui look safari_apps.NAME --sample 1
   --columns 40`. Reading the code is not a substitute.
8. **Test the main path** with `Robot`: the keys a person would press, start to finish.
9. **Review** with `ops/design_review.md`, then `make check`.
10. **Finish:** list `APP` under `[project.entry-points."safari.apps"]` in `pyproject.toml`, so that
    Safari DOS shows it, and add a script and a `run-` target to the `Makefile`.

Report what the app does, what you left out, and anything the framework made hard.
