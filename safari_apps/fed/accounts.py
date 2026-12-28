"""Who is signed in, and signing in and out.

Tokens are kept in the system's credential store. The file next to it lists only
account names. Accounts may also come from environment variables, for example through
``keynest run``; ``.env`` files are never read.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import keyring
from keyring.errors import KeyringError
from mastodon import Mastodon

from safari_apps.fed.posts import FedProblem
from safari_apps.fed.server import TIMEOUT, ServerSource, told_plainly
from safari_apps.fed.writing import WritingServerSource
from safari_ui import data_folder

__all__ = ["Account", "SignIn", "accounts", "clean_server", "sign_out"]

SERVICE = "safari-fed"
READING = ["read"]  # the server itself will refuse to let us post
WRITING = [  # and no more than Safari Fed uses
    "read",
    "write:statuses",
    "write:favourites",
    "write:bookmarks",
    "write:follows",
]
NO_REDIRECT = "urn:ietf:wg:oauth:2.0:oob"  # the browser shows a code to copy
_HOST = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z0-9-]{2,}")
_VARIABLE = re.compile(r"MASTODON_ID_(.+)_BASE_URL")


@dataclass(frozen=True)
class Account:
    name: str
    """``me@example.social``, or a label for one from the environment."""
    base_url: str
    variable: str = ""
    """The environment variable that holds the token, if that is where it is."""
    writes: bool = False

    def source(self) -> ServerSource:
        kind = WritingServerSource if self.writes else ServerSource
        return kind(self.name, self.base_url, self._token)

    def _token(self) -> str:
        if self.variable:
            return os.environ[self.variable]
        return str(_secret(self.name)["token"])


def _list_path() -> Path:
    return data_folder("fed") / "accounts.json"


def _signed_in() -> list[Account]:
    try:
        stored = json.loads(_list_path().read_text(encoding="utf-8"))
        return [
            Account(str(a["name"]), str(a["base_url"]), writes=a.get("writes") is True)
            for a in stored
        ]
    except OSError, ValueError, KeyError, TypeError:
        return []


def _store(accounts: list[Account]) -> None:
    path = _list_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    stored = [
        {"name": a.name, "base_url": a.base_url, "writes": a.writes} for a in accounts
    ]
    path.write_text(json.dumps(stored, indent=2), encoding="utf-8")


def _from_environment(environ: Mapping[str, str]) -> list[Account]:
    """The names Safari Writer used: MASTODON_ID_MAIN_BASE_URL and _ACCESS_TOKEN."""
    pairs = [("", "MASTODON_BASE_URL", "MASTODON_ACCESS_TOKEN")]
    for key in sorted(environ):
        if match := _VARIABLE.fullmatch(key):
            pairs.append((match[1], key, f"MASTODON_ID_{match[1]}_ACCESS_TOKEN"))
    found = []
    for label, address, variable in pairs:
        base_url = environ.get(address, "").strip().rstrip("/")
        if base_url.startswith("https://") and environ.get(variable):
            host = base_url.removeprefix("https://")
            name = f"{label.lower()} on {host}" if label else host
            found.append(Account(name, base_url, variable))
    return found


def accounts() -> list[Account]:
    return [*_signed_in(), *_from_environment(os.environ)]


def _secret(name: str) -> dict[str, str]:
    try:
        stored = keyring.get_password(SERVICE, name)
    except KeyringError as error:
        raise FedProblem("The system credential store cannot be opened") from error
    if not stored:
        raise FedProblem("The sign-in is gone. Please sign in again")
    found: dict[str, str] = json.loads(stored)
    return found


def clean_server(typed: str) -> str:
    """Accepts ``example.social``, a web address, or ``@me@example.social``."""
    host = typed.strip().lower().removeprefix("https://").partition("/")[0]
    host = host.rpartition("@")[2]
    if not _HOST.fullmatch(host):
        raise FedProblem(f"That is not a server name: {typed.strip()}")
    return host


class SignIn:
    """Two steps with a browser between them. Both are slow."""

    def __init__(self, server: str, writes: bool = False) -> None:
        """Introduce ourselves to the server and get the page to open."""
        self.server = clean_server(server)
        self.writes = writes
        self._scopes = WRITING if writes else READING
        self.base_url = f"https://{self.server}"
        with told_plainly(self.server):
            self._id, self._secret = Mastodon.create_app(
                "Safari Fed",
                scopes=self._scopes,
                redirect_uris=NO_REDIRECT,
                api_base_url=self.base_url,
                request_timeout=TIMEOUT,
                user_agent="safari-fed",
            )
            self._client = Mastodon(
                client_id=self._id,
                client_secret=self._secret,
                api_base_url=self.base_url,
                request_timeout=TIMEOUT,
                ratelimit_method="throw",
                user_agent="safari-fed",
            )
            self.page = str(
                self._client.auth_request_url(
                    scopes=self._scopes, redirect_uris=NO_REDIRECT
                )
            )

    def finish(self, code: str) -> Account:
        """Trade the code for a token, and keep it."""
        with told_plainly(self.server):
            token = self._client.log_in(
                code=code.strip(), scopes=self._scopes, redirect_uri=NO_REDIRECT
            )
            me = self._client.account_verify_credentials()
        account = Account(
            f"{me['username']}@{self.server}", self.base_url, writes=self.writes
        )
        secret = {"token": token, "id": self._id, "secret": self._secret}
        try:
            keyring.set_password(SERVICE, account.name, json.dumps(secret))
        except KeyringError as error:
            raise FedProblem("The system credential store refused the token") from error
        others = [a for a in _signed_in() if a.name != account.name]
        _store([*others, account])
        return account


def sign_out(account: Account) -> None:
    """Forget the token here, and ask the server to cancel it. Slow."""
    try:
        secret = _secret(account.name)
    except FedProblem:
        secret = {}
    _store([a for a in _signed_in() if a.name != account.name])
    if not secret:
        return
    try:
        keyring.delete_password(SERVICE, account.name)
    except KeyringError as error:
        raise FedProblem("The token could not be deleted") from error
    host = account.base_url.partition("://")[2]
    with told_plainly(host):
        Mastodon(
            client_id=secret["id"],
            client_secret=secret["secret"],
            access_token=secret["token"],
            api_base_url=account.base_url,
            request_timeout=TIMEOUT,
            user_agent="safari-fed",
        ).revoke_access_token()
