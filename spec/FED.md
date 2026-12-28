# Safari Fed: plan

_Reading and writing built 2026-12-28 (`make run-fed`). The list below is open to markup._

A calm way to read Mastodon, and later to take part. You ask, it fetches, you finish.

## Keep, change, drop

From the old Safari Fed, including its unfinished sprints 10 (conversations) and 11 (calm).

| Feature | Verdict | Notes |
|---|---|---|
| Home, mentions, saved posts | keep | Built |
| Older posts, page by page | keep | Built. You ask with `M`; there is no endless scroll |
| Unread marks, "all caught up" | keep | Built. Remembered on this computer |
| Threads | keep | Built |
| Content warnings, polls, image descriptions | keep | Built |
| Your filters from the server | keep | Built: hidden posts are hidden, warned ones get a warning |
| Several accounts | keep | Built, as a list in the first menu |
| Reply, post, favorite, boost, save | keep | Built, for accounts signed in "to read and post". Drafts stay on this computer |
| Audience and content warning | keep | Built. A reply starts with those of the post it answers |
| Profiles, search, hashtags, follow | keep | Built. Search finds people and hashtags, not posts |
| Mute, block, delete or edit a post | keep, next | |
| Notices: who favorited, boosted, followed | keep, next | Grouped, as before |
| Quiet rules: hide some boosts and replies | keep, later | |
| Session budget | keep, later | "You wanted to stop after 50 posts" |
| Accounts from a `.env` file | drop | See below |
| Moving the server's own "last read" mark | change | Only once Fed may write |
| One screen with modes | change | Mailbox, post, thread and compose are separate screens |
| Emoji as pictures | change | Shown by name, `:party popper:`. A script the font lacks becomes `[Korean text]` |
| Read or defer posts for later | drop | Saving a post does this |
| Macros, OPML export, open in Writer | drop | Other apps, if ever |
| RSS reader | drop here | Belongs with Safari Reader |

## Safety

- Two ways to sign in. "To read" asks the server for the `read` permission alone, so the server itself
  would refuse a post. "To read and post" adds posting, favorites, bookmarks and follows, no more.
- Accounts from environment variables are always read-only here, whatever their token allows.
- `server.py` contains no call that changes anything; a test checks. Those calls are in `writing.py`.
- Publishing and following ask first. A post sent twice after a lost connection appears once.
- Replies take people's addresses from the server's list, never from the text, where `@ann` may be a
  different Ann.
- Tests write only to `mastodon_mock`.
- Fetching starts when you open a mailbox or ask for more, never by itself.
- Links open in the browser only if they are web pages. Posts are strangers' text.

## Secrets: no more `.env`

Fed never reads a `.env` file. There are two ways in:

1. **Sign in from the menu.** The token goes straight to the system credential store (on Windows, the
   Credential Manager). The list of accounts beside it holds names only. Sign out deletes the token
   and asks the server to cancel it. This is all most people need.
2. **[keynest](https://github.com/matthewdeanmartin/keynest)**, for tokens you already have. It keeps
   them in the same credential store and hands them to one program as environment variables. Fed
   understands the names Safari Writer used, `MASTODON_ID_MAIN_BASE_URL` and
   `MASTODON_ID_MAIN_ACCESS_TOKEN`.

```bash
uv tool install C:/github/keynest          # your checkout: the published 0.1.0 has no "adopt"
cd /c/github/safari_writer
keynest adopt --file .env --map fed         # preview; prints where it will go
keynest adopt --file .env --map fed --apply
cd /c/github/safari_framework
keynest run matthewdeanmartin.safari_writer/fed -- uv run safari
```

The folder name comes from the repository; use the one that `adopt` prints. When it works, delete the
`.env` file yourself. A token that has sat in a file for a long time is worth replacing: remove the old
one on the server, under Preferences, Development or Authorized apps.

Rule for every Safari app: secrets go in the credential store through `keyring`, or arrive as
environment variables. Never in a file, a log, an error message or a `repr`.
