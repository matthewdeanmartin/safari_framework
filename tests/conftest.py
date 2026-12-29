import os

import keyring
import pytest
from hypothesis import settings
from keyring.backend import KeyringBackend

# Every day the same examples, so that a push never fails by chance. HYPOTHESIS_PROFILE=deep,
# which the weekly checks use, looks for new ones, and for longer.
settings.register_profile("everyday", derandomize=True, deadline=None)
settings.register_profile("deep", max_examples=3000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "everyday"))


class FakeKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.kept = {}

    def get_password(self, service, username):
        return self.kept.get((service, username))

    def set_password(self, service, username, password):
        self.kept[service, username] = password

    def delete_password(self, service, username):
        del self.kept[service, username]


@pytest.fixture(autouse=True)
def fake_keyring(monkeypatch):
    """Tests never see the real credential store or the user's real accounts."""
    for name in list(os.environ):
        if name.startswith("MASTODON_"):
            monkeypatch.delenv(name)
    real, fake = keyring.get_keyring(), FakeKeyring()
    keyring.set_keyring(fake)
    yield fake
    keyring.set_keyring(real)


@pytest.fixture(autouse=True)
def private_home(tmp_path_factory, monkeypatch):
    """Tests never touch the real recovery copies."""
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("SAFARI_HOME", str(home))
    return home
