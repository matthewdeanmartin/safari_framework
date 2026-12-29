"""Safari UI: a framework for apps that feel like pre-GEM Atari software.

Everything an app needs is imported from here. See ``APP_GUIDE.md`` in this
package, or run ``safari-ui guide``.
"""

from safari_ui.app import App, Choice, Reader, Screen, command
from safari_ui.apps import AppInfo, installed_apps
from safari_ui.document import Outline, headings, html_page, preview
from safari_ui.folders import data_folder, file_named, write_safely
from safari_ui.font import glyph, inverse_of
from safari_ui.forms import (
    ChoiceField,
    DateField,
    Field,
    Form,
    FormScreen,
    Heading,
    MaskedField,
    MemoField,
    MoneyField,
    NumberField,
    ShownField,
    TableForm,
    TextField,
    YesNoField,
)
from safari_ui.grid import Area, Style, column, elide
from safari_ui.keys import Key
from safari_ui.kit import EditorScreen, FilePicker, Menu, Picker, SaveAs
from safari_ui.mouse import Mouse
from safari_ui.parts import (
    LineEdit,
    LineFormat,
    ListBox,
    Paragraph,
    Row,
    TagBox,
    TextEdit,
    TextView,
    lay_out,
)
from safari_ui.picture import Canvas, Picture
from safari_ui.plain import plain
from safari_ui.recovery import Recovery

__all__ = [
    "App",
    "AppInfo",
    "Area",
    "Canvas",
    "Choice",
    "ChoiceField",
    "DateField",
    "EditorScreen",
    "Field",
    "FilePicker",
    "Form",
    "FormScreen",
    "Heading",
    "Key",
    "LineEdit",
    "LineFormat",
    "ListBox",
    "MaskedField",
    "MemoField",
    "Menu",
    "MoneyField",
    "Mouse",
    "NumberField",
    "Outline",
    "Paragraph",
    "Picker",
    "Picture",
    "Reader",
    "Recovery",
    "Row",
    "SaveAs",
    "Screen",
    "ShownField",
    "Style",
    "TableForm",
    "TagBox",
    "TextEdit",
    "TextField",
    "TextView",
    "YesNoField",
    "column",
    "command",
    "data_folder",
    "elide",
    "file_named",
    "glyph",
    "headings",
    "html_page",
    "installed_apps",
    "inverse_of",
    "lay_out",
    "plain",
    "preview",
    "run",
    "write_safely",
]


def run(app: App) -> None:
    """Open a window and run the app until it quits."""
    from safari_ui.window import run as run_window  # pygame only when needed

    run_window(app)
