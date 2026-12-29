# Changelog and releases

## Changelog

One entry for each change a user would notice, added in the same sprint, with the tool and not by
hand:

```bash
uv run kaclm add -t added -m "What is now possible."     # or changed, fixed, removed, security
uv run kaclm validate
```

Entries stay in `[Unreleased]`. CI cuts releases; never run `kaclm release` here.

## What a release produces

- **PyPI**, `safari-framework`: for people with Python, and for authors of apps.
- **A zip on the GitHub release**, `Safari-vX.Y.Z-windows.zip`: for everyone else. No Python needed.

## Once, before the first release

1. On PyPI, add a pending trusted publisher: project `safari-framework`, owner `matthewdeanmartin`,
   repository `safari_framework`, workflow `release.yml`, environment `pypi`.
2. On GitHub, create the environment `pypi` (Settings, Environments).
3. On GitHub, allow Actions to create pull requests (Settings, Actions, General).

## Each release

1. Run **Prepare Release** by hand. For the first one, type the version `0.1.0`: `auto` would choose
   another number. It opens a pull request.
2. Merge the pull request. **Create Draft Release** drafts a GitHub release.
3. Read the draft and publish it. **Release** uploads to PyPI and attaches the Windows zip.

If it fails, do not bump again. Fix `main`, run `kaclm release-rollback --tag TAG --retry --yes`, and
publish the same version.

## Trying it here

```bash
make exe                       # the program, in dist-exe/Safari
uv build --no-sources          # the package
gh actions-lock --verify       # after changing a workflow, first: gh actions-lock --no-interactive
```
