"""The part of Safari Fed that can change things. Used only by accounts that allow it."""

from __future__ import annotations

from mastodon.errors import MastodonError

from safari_apps.fed.posts import FedProblem, NewPost, Post, Profile
from safari_apps.fed.server import ServerSource, to_post, told_plainly

__all__ = ["WritingServerSource"]

USUAL_LIMIT = 500


class WritingServerSource(ServerSource):
    writes = True

    def limit(self) -> int:
        """Asked once. Servers may allow more than the usual 500."""
        if not self._limit:
            try:
                rules = self._client().instance_v2()["configuration"]["statuses"]
                self._limit = int(rules["max_characters"])
            except MastodonError, KeyError, TypeError, ValueError:
                self._limit = USUAL_LIMIT
        return self._limit

    def publish(self, post: NewPost) -> Post:
        with told_plainly(self._host):
            row = self._client().status_post(
                post.text,
                in_reply_to_id=post.reply_to or None,
                visibility=post.visibility,
                spoiler_text=post.warning or None,
                idempotency_key=post.fingerprint,
            )
        made = to_post(row)
        if made is None:
            raise FedProblem("Published, but your own filters hide it")
        return made

    def set_favorite(self, post: Post, on: bool) -> None:
        client = self._client()
        with told_plainly(self._host):
            (client.status_favourite if on else client.status_unfavourite)(post.id)

    def set_boost(self, post: Post, on: bool) -> None:
        client = self._client()
        with told_plainly(self._host):
            (client.status_reblog if on else client.status_unreblog)(post.id)

    def set_saved(self, post: Post, on: bool) -> None:
        client = self._client()
        with told_plainly(self._host):
            (client.status_bookmark if on else client.status_unbookmark)(post.id)

    def set_follow(self, person: Profile, on: bool) -> None:
        client = self._client()
        with told_plainly(self._host):
            (client.account_follow if on else client.account_unfollow)(person.id)
