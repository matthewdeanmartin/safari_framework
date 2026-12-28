import pytest


@pytest.fixture(autouse=True)
def private_home(tmp_path_factory, monkeypatch):
    """Tests never touch the real recovery copies."""
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("SAFARI_HOME", str(home))
    return home
