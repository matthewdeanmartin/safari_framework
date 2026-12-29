"""The television: the screen in memory made into a picture.

It does what the ANTIC and GTIA chips did 60 times a second: walk through the list that says
how to show each line, look up colors and letters, and put the players on top. This is the
only part of the machine that knows Safari's own ``Canvas``.
"""

from __future__ import annotations

import colorsys
import math
from functools import cache

from safari_apps.basic.screen import Screen
from safari_ui import Canvas

__all__ = ["HEIGHT", "WIDTH", "atari_color", "picture"]

WIDTH, HEIGHT = 352, 240
EDGE = 16  # border to the left and right of 320 dots

# What a dot can be, as a number in the image: background, four playfield colors, the two
# lights of high resolution, players, and 16 shades and hues for modes 9 to 11.
_BACK, _FIELD, _HIGH, _PLAYER, _SHADE = 0, 1, 5, 8, 16


@cache
def atari_color(code: int) -> tuple[int, int, int]:
    """An Atari color, hue times 16 plus light, as it looked on American television."""
    hue, light = code >> 4, (code & 14) / 14
    luma = 0.02 + 0.90 * light
    angle = math.radians(-37 + (hue - 1) * 25.7)
    strength = 0.21 if hue else 0.0
    i, q = strength * math.cos(angle), strength * math.sin(angle)
    red, green, blue = colorsys.yiq_to_rgb(luma, i, q)
    return round(red * 255), round(green * 255), round(blue * 255)


@cache
def _spread(bits: int, wide: int, colors: tuple[int, ...]) -> tuple[bytes, ...]:
    """For each of 256 bytes, the dots it makes. ``wide``: dots for each pixel."""
    mask = (1 << bits) - 1
    return tuple(
        b"".join(
            bytes([colors[byte >> shift & mask]]) * wide
            for shift in range(8 - bits, -1, -bits)
        )
        for byte in range(256)
    )


def _colors(screen: Screen) -> list[tuple[int, int, int]]:
    memory = screen.memory
    back, fields = memory[712], memory[708:712]
    codes = [back, *fields]
    # High resolution has one hue and two lights.
    codes += [fields[2], fields[2] & 240 | fields[1] & 15, back]
    codes += [*memory[704:708], *fields[3:4], 0, 0, 0]
    kind = memory[623] >> 6
    if kind == 2:
        nine = [*memory[704:708], *fields, back]
        codes += [nine[n] if n < 9 else back for n in range(16)]
    else:
        codes += [
            n * 16 | back & 15 if kind == 3 else back & 240 | n for n in range(16)
        ]
    return [atari_color(code) for code in codes]


def picture(screen: Screen, cursor: bool = False) -> Canvas:
    """What is on the television now."""
    memory = screen.memory
    rows: list[bytes] = []
    wide = {1: 32, 2: 40, 3: 48}.get(memory[559] & 3, 0)
    at = memory[560] + 256 * memory[561]
    address = steps = 0
    cursor_at = -1
    if cursor and screen.text_rows() and not memory[752]:
        row_at, column_at = screen.cursor()
        cursor_at = screen.text_base() + 40 * memory[row_at] + memory[column_at]
    blank = bytes(WIDTH)
    while len(rows) < HEIGHT and steps < 400 and memory[559] & 32:
        steps += 1
        what = memory[at]
        at = at & 0xFC00 | at + 1 & 0x3FF
        kind = what & 15
        if kind == 0:
            rows += [blank] * ((what >> 4 & 7) + 1)
        elif kind == 1:
            at = memory[at] + 256 * memory[at + 1 & 0xFFFF]
            if what & 64:
                break
            rows.append(blank)
        else:
            if what & 64:
                address = memory[at] + 256 * memory[at + 1 & 0xFFFF]
                at += 2
            used, made = _row(screen, kind, address, wide, cursor_at)
            address = address & 0xF000 | address + used & 0xFFF
            rows += made
    rows = rows[:HEIGHT] + [blank] * (HEIGHT - len(rows))
    if screen.hardware[29] & 3:
        rows = _players(screen, rows)
    return Canvas(WIDTH, HEIGHT, b"".join(rows), _colors(screen))


def _row(
    screen: Screen, kind: int, at: int, wide: int, cursor: int
) -> tuple[int, list[bytes]]:
    """One row of the picture: how many bytes it took, and its lines of dots."""
    per_line = {8: 4, 9: 4, 6: 2, 7: 2, 10: 2, 11: 2, 12: 2}.get(kind, 1)
    size = wide // per_line
    data = bytes(screen.memory[(at + n) & 0xFFFF] for n in range(size))
    if kind < 8:
        if at <= cursor < at + size:
            here = cursor - at
            data = data[:here] + bytes([data[here] ^ 128]) + data[here + 1 :]
        return size, [_framed(line) for line in _letters(screen, kind, data)]
    special = screen.memory[623] >> 6
    if kind == 15 and special:
        table = _spread(4, 4, tuple(range(_SHADE, _SHADE + 16)))
    elif kind == 15:
        table = _spread(1, 1, (_HIGH, _HIGH + 1))
    elif kind in (9, 11, 12):
        table = _spread(1, 4 if kind == 9 else 2, (_BACK, _FIELD))
    else:
        wide_dots = {8: 8, 10: 4, 13: 2, 14: 2}[kind]
        table = _spread(2, wide_dots, (_BACK, _FIELD, _FIELD + 1, _FIELD + 2))
    line = _framed(b"".join([table[byte] for byte in data]))
    return size, [line] * {8: 8, 9: 4, 10: 4, 11: 2, 13: 2}.get(kind, 1)


def _framed(line: bytes) -> bytes:
    """The border on both sides, or cut to fit for a wide picture."""
    extra = WIDTH - len(line)
    if extra >= 0:
        return bytes(extra // 2) + line + bytes(extra - extra // 2)
    return line[-extra // 2 : -extra // 2 + WIDTH]


def _letters(screen: Screen, kind: int, data: bytes) -> list[bytes]:
    memory = screen.memory
    font = (memory[756] & (0xFE if kind in (6, 7) else 0xFC)) << 8
    lines = []
    for down in range(8):
        if kind in (2, 3):
            normal = _spread(1, 1, (_HIGH, _HIGH + 1))
            inverse = _spread(1, 1, (_HIGH + 1, _HIGH))
            blink = memory[755]
            line = b"".join(
                [
                    (inverse if c & 128 and blink & 2 else normal)[
                        memory[font + 8 * (c & 127) + down]
                    ]
                    for c in data
                ]
            )
        elif kind in (4, 5):
            plain = _spread(2, 2, (_BACK, _FIELD, _FIELD + 1, _FIELD + 2))
            other = _spread(2, 2, (_BACK, _FIELD, _FIELD + 1, _FIELD + 3))
            line = b"".join(
                [
                    (other if c & 128 else plain)[memory[font + 8 * (c & 127) + down]]
                    for c in data
                ]
            )
        else:
            line = b"".join(
                [
                    _spread(1, 2, (_BACK, _FIELD + (c >> 6)))[
                        memory[font + 8 * (c & 63) + down]
                    ]
                    for c in data
                ]
            )
        lines += [line] * (2 if kind in (5, 7) else 1)
    return lines


def _players(screen: Screen, rows: list[bytes]) -> list[bytes]:  # noqa: C901 - one loop inside another
    """Put the players and missiles over the picture, and note what they touch."""
    memory, hardware = screen.memory, screen.hardware
    single = memory[559] & 16
    base = (memory[54279] & (0xF8 if single else 0xFC)) << 8
    size = 256 if single else 128
    shapes = []  # (which, x, dots for each bit, where its bytes are, bits)
    if memory[559] & 8:
        for n in range(4):
            scale = {0: 1, 1: 2, 3: 4}.get(hardware[8 + n] & 3, 1)
            at = base + size * (4 + n)
            shapes.append((n, hardware[n], scale, at, 7, 8, _PLAYER + n))
    if memory[559] & 4:
        fifth = memory[623] & 16
        for n in range(4):
            scale = {0: 1, 1: 2, 3: 4}.get(hardware[12] >> 2 * n & 3, 1)
            color = _PLAYER + 4 if fifth else _PLAYER + n
            at = base + size * 3
            shapes.append((n + 4, hardware[4 + n], scale, at, 2 * n + 1, 2, color))
    touched = [0] * 16
    behind = memory[623] & 4
    made = []
    for y, row in enumerate(rows):
        line: bytearray | None = None
        taken: dict[int, int] = {}
        for which, x, scale, at, top, bits, color in shapes:
            byte = memory[(at + (y + 8 if single else (y + 8) // 2)) & 0xFFFF]
            if bits == 2:
                byte &= 3 << (top - 1)
            if not byte or not x:
                continue
            line = line if line is not None else bytearray(row)
            left = (x - 48) * 2 + EDGE
            for bit in range(bits):
                if not byte >> (top - bit) & 1:
                    continue
                first = left + bit * 2 * scale
                for dot in range(max(first, 0), min(first + 2 * scale, WIDTH)):
                    field = row[dot]
                    if _FIELD <= field <= _FIELD + 3 or field == _HIGH + 1:
                        hit = 2 if field == _HIGH + 1 else field - _FIELD
                        touched[which] |= 1 << hit
                    for other in (n for n in range(8) if taken.get(dot, 0) >> n & 1):
                        if other < 4:
                            touched[8 + which] |= 1 << other
                        if which < 4:
                            touched[8 + other] |= 1 << which
                    # The first of two players is in front of the second.
                    if dot not in taken and not (
                        behind and field not in (_BACK, _HIGH)
                    ):
                        line[dot] = color
                    taken[dot] = taken.get(dot, 0) | 1 << which
        made.append(bytes(line) if line is not None else row)
    for n in range(4):
        memory[53248 + n] |= touched[4 + n]  # missile and playfield
        memory[53252 + n] |= touched[n]  # player and playfield
        memory[53256 + n] |= touched[12 + n]  # missile and player
        memory[53260 + n] |= touched[8 + n] & ~(1 << n)  # player and player
    return made
