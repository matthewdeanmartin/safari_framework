"""Safari UI: a framework for apps that feel like pre-GEM Atari software.

Everything an app needs is imported from here. See ``APP_GUIDE.md`` in this
package, or run ``safari-ui guide``.
"""

from safari_ui.app import App, Choice, Reader, Screen, command
from safari_ui.apps import AppInfo, installed_apps
from safari_ui.folders import data_folder
from safari_ui.grid import Area, Style, column, elide
from safari_ui.keys import Key
from safari_ui.kit import EditorScreen, Menu, Picker
from safari_ui.mouse import Mouse
from safari_ui.parts import LineEdit, LineFormat, ListBox, Paragraph, TextEdit, TextView
from safari_ui.plain import plain

__all__ = [
    "App",
    "AppInfo",
    "Area",
    "Choice",
    "EditorScreen",
    "Key",
    "LineEdit",
    "LineFormat",
    "ListBox",
    "Menu",
    "Mouse",
    "Paragraph",
    "Picker",
    "Reader",
    "Screen",
    "Style",
    "TextEdit",
    "TextView",
    "column",
    "command",
    "data_folder",
    "elide",
    "installed_apps",
    "plain",
    "run",
]


def run(app: App) -> None:
    """Open a window and run the app until it quits."""
    from safari_ui.window import run as run_window  # pygame only when needed

    run_window(app)
