"""The framework never knows about apps, and only one module knows about pygame."""

import ast
from pathlib import Path

import safari_ui

FRAMEWORK = Path(safari_ui.__file__).parent


def imported(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_framework_does_not_import_apps():
    for path in FRAMEWORK.rglob("*.py"):
        assert "safari_apps" not in imported(path), path


def test_only_the_window_imports_pygame():
    users = {p.name for p in FRAMEWORK.rglob("*.py") if "pygame" in imported(p)}
    assert users == {"window.py"}
