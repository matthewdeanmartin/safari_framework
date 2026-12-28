"""Talking to a Mastodon server. Read-only: nothing here can post or change anything."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from mastodon import Mastodon
from mastodon.errors import (
    MastodonError,
    MastodonNetworkError,
    MastodonNotFoundError,
    MastodonRatelimitError,
    MastodonServerError,
    MastodonUnauthorizedError,
)

from safari_apps.fed.posts import FedProblem, Found, Page, Post, Profile, read_html
from safari_ui import plain

__all__ = ["TIMEOUT", "ServerSource", "to_post", "told_plainly"]

TIMEOUT = 20  # seconds
PAGE = 40


@contextmanager
def told_plainly(server: str) -> Iterator[None]:
    """Turn the library's errors into sentences."""
    try:
        yield
    except MastodonUnauthorizedError as error:
        raise FedProblem(f"{server} did not accept the sign-in") from error
    except MastodonRatelimitError as error:
        raise FedProblem(f"{server} asks us to wait a few minutes") from error
    except MastodonNotFoundError as error:
        raise FedProblem("That is no longer there") from error
    except MastodonServerError as error:
        raise FedProblem(f"{server} is having trouble") from error
    except MastodonNetworkError as error:
        raise FedProblem(f"Cannot reach {server}") from error
    except MastodonError as error:
        raise FedProblem(f"{server} gave an answer we do not understand") from error


class ServerSource:
    """One account on one server."""

    boxes: Sequence[str] = ("Home", "Mentions", "Saved")
    writes = False

    def __init__(self, name: str, base_url: str, token: Callable[[], str]) -> None:
        self.name = name
        self._base_url = base_url
        self._host = base_url.partition("://")[2]
        self._token = token
        self._made: Mastodon | None = None
        self._limit = 0

    def _client(self) -> Mastodon:
        """Made at first use, in the background: finding the token may be slow."""
        if self._made is None:
            self._made = Mastodon(
                access_token=self._token(),
                api_base_url=self._base_url,
                request_timeout=TIMEOUT,
                ratelimit_method="throw",
                user_agent="safari-fed",
            )
        return self._made

    def page(self, box: str, more: Any = None) -> Page:
        with told_plainly(self._host):
            client = self._client()
            if more is not None:
                rows = client.fetch_next(more)
            elif box == "Home":
                rows = client.timeline_home(limit=PAGE)
            elif box == "Mentions":
                rows = client.notifications(limit=PAGE, types=["mention"])
            elif box.startswith("#"):
                rows = client.timeline_hashtag(box[1:], limit=PAGE)
            elif box.startswith("@"):
                person = client.account_lookup(box[1:])
                rows = client.account_statuses(person["id"], limit=PAGE)
            else:
                rows = client.bookmarks(limit=PAGE)
        return Page(list(_posts(rows or [])), rows or None)

    def thread(self, post: Post) -> list[Post]:
        with told_plainly(self._host):
            around = self._client().status_context(post.id)
        before = list(_posts(around["ancestors"]))
        after = list(_posts(around["descendants"]))
        depths: dict[str, int] = {}
        posts = [*before, post, *after]
        for each in posts:
            each.depth = depths.get(each.reply_to, -1) + 1
            depths[each.id] = each.depth
        return posts

    def profile(self, person: str) -> Profile:
        with told_plainly(self._host):
            client = self._client()
            found = client.account_lookup(person)
            (relation,) = client.account_relationships(found["id"])
        about, links = read_html(str(found.get("note") or ""))
        return Profile(
            id=str(found["id"]),
            author=str(found["acct"]),
            name=plain(str(found.get("display_name") or "")),
            about=about,
            url=str(found.get("url") or ""),
            links=links,
            facts=tuple(
                (plain(str(fact.get("name") or "")), read_html(str(fact["value"]))[0])
                for fact in found.get("fields") or []
            ),
            posts=int(found.get("statuses_count") or 0),
            following=int(found.get("following_count") or 0),
            followers=int(found.get("followers_count") or 0),
            followed=bool(relation.get("following")),
        )

    def search(self, words: str) -> Found:
        with told_plainly(self._host):
            found = self._client().search_v2(words, resolve=True, limit=20)
        people = [f"@{account['acct']}" for account in found["accounts"]]
        return Found(people, [f"#{tag['name']}" for tag in found["hashtags"]])


def _posts(rows: Iterable[Mapping[str, Any]]) -> Iterator[Post]:
    for row in rows:
        if "status" in row and "account" in row and "content" not in row:
            row = row["status"]  # a notification
            if row is None:
                continue
        post = to_post(row)
        if post:
            yield post


def to_post(row: Mapping[str, Any]) -> Post | None:
    """Read one status. None if the user's own filters say to hide it."""
    status = row.get("reblog") or row
    warning = plain(str(status.get("spoiler_text") or ""))
    for result in status.get("filtered") or row.get("filtered") or []:
        rule = result.get("filter") or {}
        if rule.get("filter_action") == "hide":
            return None
        warning = warning or f"Filtered: {plain(str(rule.get('title') or ''))}"
    account = status["account"]
    text, links = read_html(str(status.get("content") or ""))
    created = status.get("created_at")
    return Post(
        id=str(status["id"]),
        entry=str(row["id"]),
        author=str(account.get("acct") or account.get("username") or "?"),
        name=plain(str(account.get("display_name") or "")),
        text=text,
        created=created if isinstance(created, datetime) else None,
        url=str(status.get("url") or status.get("uri") or ""),
        links=links,
        images=tuple(
            (
                plain(str(item.get("description") or "no description")),
                str(item.get("url") or item.get("remote_url") or ""),
            )
            for item in status.get("media_attachments") or []
        ),
        poll=_poll(status.get("poll")),
        warning=warning,
        boosted_by=str(row["account"].get("acct") or "") if row.get("reblog") else "",
        visibility=str(status.get("visibility") or "public"),
        replies=int(status.get("replies_count") or 0),
        boosts=int(status.get("reblogs_count") or 0),
        favorites=int(status.get("favourites_count") or 0),
        reply_to=str(status.get("in_reply_to_id") or ""),
        mentions=tuple(str(p["acct"]) for p in status.get("mentions") or []),
        saved=bool(status.get("bookmarked")),
        boosted=bool(status.get("reblogged")),
        favorite=bool(status.get("favourited")),
    )


def _poll(poll: Mapping[str, Any] | None) -> tuple[str, ...]:
    if not poll:
        return ()
    options = poll.get("options") or []
    votes = [int(option.get("votes_count") or 0) for option in options]
    total = sum(votes)
    lines = [f"Poll, {total} votes" + (", closed" if poll.get("expired") else "")]
    for option, count in zip(options, votes, strict=True):
        share = round(100 * count / total) if total else 0
        lines.append(f"{share:>3}%  {plain(str(option.get('title') or ''))}")
    return tuple(lines)
