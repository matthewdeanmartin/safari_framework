"""Address labels and envelopes, as a web page that prints in exactly the right places.

No UI here.
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from safari_apps.cards.merge import fill

__all__ = ["FORMATS", "Envelope", "Sheet", "address", "guess_template", "labels_page"]


@dataclass(frozen=True)
class Sheet:
    """A sheet of sticky labels. Sizes are CSS lengths."""

    paper: str
    across: int
    down: int
    width: float
    height: float
    top: float
    left: float
    gap: float
    unit: str

    @property
    def count(self) -> int:
        return self.across * self.down


@dataclass(frozen=True)
class Envelope:
    width: float
    height: float
    unit: str


FORMATS: dict[str, Sheet | Envelope] = {
    "30 on US Letter (Avery 5160)": Sheet(
        "letter", 3, 10, 2.625, 1.0, 0.5, 0.1875, 0.125, "in"
    ),
    "10 on US Letter (Avery 5163)": Sheet(
        "letter", 2, 5, 4.0, 2.0, 0.5, 0.15625, 0.1875, "in"
    ),
    "21 on A4 (Avery L7160)": Sheet("A4", 3, 7, 63.5, 38.1, 15.15, 7.25, 2.5, "mm"),
    "14 on A4 (Avery L7163)": Sheet("A4", 2, 7, 99.1, 38.1, 15.15, 4.65, 2.5, "mm"),
    "Envelope, US No. 10": Envelope(9.5, 4.125, "in"),
    "Envelope, DL": Envelope(220, 110, "mm"),
}

_KNOWN = {
    "first": ("firstname", "first", "givenname", "forename"),
    "last": ("lastname", "last", "surname", "familyname"),
    "name": ("name", "fullname"),
    "company": ("company", "organization", "organisation"),
    "street": ("street", "address", "address1", "street1", "streetaddress"),
    "street2": ("street2", "address2", "apartment", "apt", "unit"),
    "city": ("city", "town", "cityortown"),
    "state": ("state", "province", "region", "county"),
    "zip": ("zip", "zipcode", "postalcode", "postcode", "postal"),
    "country": ("country",),
}


def guess_template(names: Sequence[str]) -> str:
    """Address lines made from the fields that these cards seem to have."""
    plain = {re.sub(r"[\W_]+", "", name).casefold(): name for name in names}
    found = {
        part: f"{{{{{plain[word]}}}}}"
        for part, words in _KNOWN.items()
        for word in reversed(words)
        if word in plain
    }

    def join(*parts: str) -> str:
        return " ".join(found[part] for part in parts if part in found)

    town = join("city")
    region = join("state", "zip")
    lines = [
        join("first", "last") or join("name"),
        join("company"),
        join("street"),
        join("street2"),
        ", ".join(part for part in (town, region) if part),
        join("country"),
    ]
    return "\n".join(line for line in lines if line)


def address(template: str, card: Mapping[str, str]) -> str:
    """One card's address, without the commas and gaps that empty fields leave."""
    lines = []
    for line in fill(template, card, markdown=False).split("\n"):
        line = re.sub(r"\s+", " ", line)
        line = re.sub(r"^[\s,]+|[\s,]+$", "", re.sub(r"\s+,", ",", line))
        if line:
            lines.append(line)
    return "\n".join(lines)


_PAGE = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title}</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font: 11pt/1.2 Arial, Helvetica, sans-serif; }}
.page {{ position: relative; overflow: hidden; break-after: page; }}
.page:last-child {{ break-after: auto; }}
.label {{ position: absolute; overflow: hidden; display: flex; align-items: center; }}
.label, .from, .to {{ white-space: pre; }}
.small {{ font-size: 9pt; }}
{style}
@media screen {{
 body {{ background: #888; }}
 .page {{ background: #fff; margin: 1em auto; }}
 .label {{ outline: 1px dotted #aaa; }}
}}
</style>
</head>
<body>
{body}</body>
</html>
"""


def _text(words: str) -> str:
    return html.escape(words)


def labels_page(
    addresses: Sequence[str],
    form: Sheet | Envelope,
    title: str,
    skip: int = 0,
    sender: str = "",
) -> str:
    """The page to print. ``skip`` labels on the first sheet have been used already."""
    if isinstance(form, Envelope):
        style, body = _envelopes(addresses, form, sender)
    else:
        style, body = _sheets(addresses, form, skip)
    return _PAGE.format(title=html.escape(title), style=style, body=body)


def _sheets(addresses: Sequence[str], sheet: Sheet, skip: int) -> tuple[str, str]:
    unit = sheet.unit
    # A hair shorter than the paper, or some browsers add an empty page after each.
    height = "10.99in" if sheet.paper == "letter" else "296.8mm"
    width = "8.5in" if sheet.paper == "letter" else "210mm"
    pad = "0.1in" if unit == "in" else "3mm"
    style = (
        f"@page {{ size: {sheet.paper}; margin: 0; }}\n"
        f".page {{ width: {width}; height: {height}; }}\n"
        f".label {{ width: {sheet.width}{unit}; height: {sheet.height}{unit}; "
        f"padding: 0 {pad}; }}"
    )
    slots = [""] * (skip % sheet.count) + list(addresses)
    body = ""
    for first in range(0, len(slots), sheet.count):
        body += '<section class="page">\n'
        for at, words in enumerate(slots[first : first + sheet.count]):
            if not words:
                continue
            down, across = divmod(at, sheet.across)
            left = sheet.left + across * (sheet.width + sheet.gap)
            top = sheet.top + down * sheet.height
            lines = words.split("\n")
            small = len(lines) > 4 or max(map(len, lines)) > 28
            kind = "label small" if small else "label"
            body += (
                f'<div class="{kind}" style="left:{left:.4f}{unit};'
                f'top:{top:.4f}{unit}">{_text(words)}</div>\n'
            )
        body += "</section>\n"
    return style, body


def _envelopes(
    addresses: Sequence[str], envelope: Envelope, sender: str
) -> tuple[str, str]:
    unit = envelope.unit
    edge = "0.35in" if unit == "in" else "9mm"
    style = (
        f"@page {{ size: {envelope.width}{unit} {envelope.height}{unit}; margin: 0; }}\n"
        f".page {{ width: {envelope.width}{unit}; height: {envelope.height * 0.998}{unit}; }}\n"
        f".from {{ position: absolute; left: {edge}; top: {edge}; font-size: 9pt; }}\n"
        ".to { position: absolute; left: 45%; top: 45%; font-size: 13pt; }"
    )
    top = f'<div class="from">{_text(sender)}</div>\n' if sender.strip() else ""
    body = "".join(
        f'<section class="page">\n{top}<div class="to">{_text(words)}</div>\n</section>\n'
        for words in addresses
    )
    return style, body
