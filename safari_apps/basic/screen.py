"""The Atari's screen: what the operating system writes, and how the chips show it.

Everything is in the Atari's memory, where programs look for it: the picture, the list that
says how to show it, the colors, the letters and the players. ``picture()`` reads all that and
makes an image, as the ANTIC and GTIA chips did 60 times a second.
"""

from __future__ import annotations

import colorsys
import math
from functools import cache

from safari_apps.basic.atascii import screen_code, unicode_of
from safari_apps.basic.numbers import BasicError
from safari_ui import Canvas, glyph

__all__ = ["HEIGHT", "WIDTH", "Screen", "atari_color"]

WIDTH, HEIGHT = 352, 240
EDGE = 16  # border to the left and right of 320 dots
FONT = 0xE000

# mode: (picture at, list at, chip's mode, bytes in a line, lines of dots in a row, rows,
#        dots or letters across, bits for each)
_MODES = {
    0: (40000, 39968, 2, 40, 8, 24, 40, 8),
    1: (40320, 40286, 6, 20, 8, 24, 20, 8),
    2: (40560, 40536, 7, 20, 16, 12, 20, 8),
    3: (40560, 40526, 8, 10, 8, 24, 40, 2),
    4: (40320, 40266, 9, 10, 4, 48, 80, 1),
    5: (39840, 39786, 10, 20, 4, 48, 80, 2),
    6: (38880, 38786, 11, 20, 2, 96, 160, 1),
    7: (36960, 36770, 13, 40, 2, 96, 160, 2),
    8: (33104, 32848, 15, 40, 1, 192, 320, 1),
    9: (33104, 32822, 15, 40, 1, 192, 80, 4),
    10: (33104, 32822, 15, 40, 1, 192, 80, 4),
    11: (33104, 32822, 15, 40, 1, 192, 80, 4),
    12: (39840, 39808, 4, 40, 8, 24, 40, 8),
    13: (40320, 40300, 5, 40, 16, 12, 40, 8),
    14: (36960, 36674, 12, 20, 1, 192, 160, 1),
    15: (33104, 32848, 14, 40, 1, 192, 160, 2),
}
_WINDOW = 40800
_START_COLORS = (40, 202, 148, 70, 0)
_LETTERS = {0, 1, 2, 12, 13}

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


class Screen:
    """Drawing into memory, and showing what is there."""

    def __init__(self, memory: bytearray) -> None:
        self.memory = memory
        self.color = 0
        self.mode = 0
        self.changed = True
        self.hardware = bytearray(32)
        self._escaped = False
        self.bells = 0
        self._stops = set(range(7, 40, 8))
        for code in range(128):
            shape = bytes(glyph(unicode_of(code), 8))
            at = FONT + 8 * screen_code(code)
            memory[at : at + 8] = shape
            # A second set, for GRAPHICS 1 and 2 with POKE 756,226.
        memory[0xCC00:0xD000] = memory[FONT : FONT + 1024]

    # -- setting up ------------------------------------------------------

    def graphics(self, wanted: int) -> None:
        mode = wanted & 15
        memory = self.memory
        at, listed, chip, line, _, rows, _, _ = _MODES[mode]
        split = bool(mode) and mode not in (9, 10, 11) and not wanted & 16
        self.mode = mode
        self.color = 0
        memory[87] = mode
        memory[88], memory[89] = at & 255, at >> 8
        memory[559], memory[623] = 34, {9: 64, 10: 128, 11: 192}.get(mode, 0)
        memory[756] = FONT >> 8
        memory[752], memory[755] = 0, 2
        memory[708:713] = bytes(_START_COLORS)
        memory[704:708] = bytes(4)
        memory[84], memory[85], memory[86] = 0, memory[82] if not mode else 0, 0
        memory[90:94] = bytes(4)
        memory[656], memory[657], memory[658] = 0, memory[82], 0
        memory[660], memory[661] = _WINDOW & 255, _WINDOW >> 8
        memory[703] = 4 if split else 24
        self.hardware[:] = bytes(32)
        if not wanted & 32:
            memory[at : at + line * rows] = bytes(line * rows)
            memory[_WINDOW : _WINDOW + 160] = bytes(160)
        shown = rows - (rows // 6 if split else 0)
        program = [112, 112, 112, chip | 64, at & 255, at >> 8]
        address = at
        for _ in range(shown - 1):
            address += line
            # The chip cannot count past a 4K boundary: there it is told the address again.
            if address & 0xFFF < line and mode in (8, 9, 10, 11, 15):
                program += [chip | 64, address & 255, address >> 8]
            else:
                program.append(chip)
        if split:
            program += [66, _WINDOW & 255, _WINDOW >> 8, 2, 2, 2]
        program += [65, listed & 255, listed >> 8]
        memory[listed : listed + len(program)] = bytes(program)
        memory[560], memory[561] = listed & 255, listed >> 8
        self.changed = True

    def lowest(self) -> int:
        """The first address the screen uses."""
        return _MODES[self.mode][1]

    def write_hardware(self, at: int, value: int) -> None:
        self.hardware[at - 53248] = value
        if at == 53278:  # forget what touched what
            self.memory[53248:53264] = bytes(16)

    # -- text ------------------------------------------------------------

    def text_rows(self) -> int:
        """24, or 4 in a window, or 0 if there is only a picture."""
        if not self.mode:
            return 24
        return 4 if self.memory[703] == 4 else 0

    def _cursor(self) -> tuple[int, int]:
        """Where in memory the row and column of the text cursor are kept."""
        return (656, 657) if self.mode else (84, 85)

    def column(self) -> int:
        return self.memory[self._cursor()[1]]

    def _text_base(self) -> int:
        memory = self.memory
        return _WINDOW if self.mode else memory[88] + 256 * memory[89]

    def write_text(self, words: str) -> None:
        """What E: does with letters and control codes."""
        if not self.text_rows():
            return  # it would have gone to a screen without letters
        for letter in words:
            self._write_letter(ord(letter))

    def _write_letter(self, code: int) -> None:
        memory = self.memory
        rows = self.text_rows()
        row_at, column_at = self._cursor()
        if code == 0x9B:
            self._escaped = False
            memory[column_at] = memory[82]
            self._down(rows)
            return
        if not self._escaped and code in _CONTROLS:
            _CONTROLS[code](self, row_at, column_at, rows)
            return
        self._escaped = False
        row, column = min(memory[row_at], rows - 1), min(memory[column_at], 39)
        memory[self._text_base() + 40 * row + column] = screen_code(code)
        if column >= memory[83]:
            memory[column_at] = memory[82]
            self._down(rows)
        else:
            memory[column_at] = column + 1

    def _down(self, rows: int) -> None:
        """To the next row. At the bottom, everything moves up."""
        row_at = self._cursor()[0]
        if self.memory[row_at] < rows - 1:
            self.memory[row_at] += 1
            return
        base = self._text_base()
        self.memory[base : base + 40 * (rows - 1)] = self.memory[
            base + 40 : base + 40 * rows
        ]
        self.memory[base + 40 * (rows - 1) : base + 40 * rows] = bytes(40)

    def _escape(self, row_at: int, column_at: int, rows: int) -> None:
        self._escaped = True

    def _up(self, row_at: int, column_at: int, rows: int) -> None:
        self.memory[row_at] = (self.memory[row_at] - 1) % rows

    def _down_key(self, row_at: int, column_at: int, rows: int) -> None:
        self.memory[row_at] = (self.memory[row_at] + 1) % rows

    def _left(self, row_at: int, column_at: int, rows: int) -> None:
        memory = self.memory
        at_edge = memory[column_at] <= memory[82]
        memory[column_at] = memory[83] if at_edge else memory[column_at] - 1

    def _right(self, row_at: int, column_at: int, rows: int) -> None:
        memory = self.memory
        at_edge = memory[column_at] >= memory[83]
        memory[column_at] = memory[82] if at_edge else memory[column_at] + 1

    def _clear(self, row_at: int, column_at: int, rows: int) -> None:
        base = self._text_base()
        self.memory[base : base + 40 * rows] = bytes(40 * rows)
        self.memory[row_at], self.memory[column_at] = 0, self.memory[82]

    def _backspace(self, row_at: int, column_at: int, rows: int) -> None:
        memory = self.memory
        if memory[column_at] > memory[82]:
            memory[column_at] -= 1
            memory[self._text_base() + 40 * memory[row_at] + memory[column_at]] = 0

    def _tab(self, row_at: int, column_at: int, rows: int) -> None:
        after = [stop for stop in sorted(self._stops) if stop > self.memory[column_at]]
        if after:
            self.memory[column_at] = after[0]
        else:
            self.memory[column_at] = self.memory[82]
            self._down(rows)

    def _bell(self, row_at: int, column_at: int, rows: int) -> None:
        self.bells += 1

    def _delete_line(self, row_at: int, column_at: int, rows: int) -> None:
        base, row = self._text_base(), self.memory[row_at]
        rest = self.memory[base + 40 * (row + 1) : base + 40 * rows]
        self.memory[base + 40 * row : base + 40 * rows] = rest + bytes(40)
        self.memory[column_at] = self.memory[82]

    def _insert_line(self, row_at: int, column_at: int, rows: int) -> None:
        base, row = self._text_base(), self.memory[row_at]
        rest = self.memory[base + 40 * row : base + 40 * (rows - 1)]
        self.memory[base + 40 * row : base + 40 * rows] = bytes(40) + rest
        self.memory[column_at] = self.memory[82]

    def _delete_letter(self, row_at: int, column_at: int, rows: int) -> None:
        line = self._text_base() + 40 * self.memory[row_at]
        at = line + self.memory[column_at]
        self.memory[at : line + 40] = self.memory[at + 1 : line + 40] + bytes(1)

    def _insert_letter(self, row_at: int, column_at: int, rows: int) -> None:
        line = self._text_base() + 40 * self.memory[row_at]
        at = line + self.memory[column_at]
        self.memory[at : line + 40] = bytes(1) + self.memory[at : line + 39]

    # -- drawing ---------------------------------------------------------

    def position(self, x: int, y: int) -> None:
        self.memory[84] = min(y, 255)
        self.memory[85], self.memory[86] = x & 255, x >> 8

    def _here(self) -> tuple[int, int]:
        return self.memory[85] + 256 * self.memory[86], self.memory[84]

    def _find(self, x: int, y: int) -> tuple[int, int, int]:
        """The byte, the shift and the mask of a dot or letter."""
        _, _, _, line, _, rows, across, bits = _MODES[self.mode]
        split = self.mode and self.memory[703] == 4
        if x >= across or y >= rows - (rows // 6 if split else 0):
            raise BasicError(141)
        base = self.memory[88] + 256 * self.memory[89]
        per_byte = 8 // bits
        shift = 8 - bits - x % per_byte * bits
        return base + y * line + x // per_byte, shift, (1 << bits) - 1

    def _set(self, x: int, y: int, color: int) -> None:
        at, shift, mask = self._find(x, y)
        value = screen_code(color) if self.mode in _LETTERS else color & mask
        self.memory[at] = self.memory[at] & ~(mask << shift) & 255 | value << shift

    def _get(self, x: int, y: int) -> int:
        at, shift, mask = self._find(x, y)
        value = self.memory[at] >> shift & mask
        if self.mode in _LETTERS:
            low = value & 127
            low = low + 32 if low < 64 else low - 64 if low < 96 else low
            return low | value & 128
        return value

    def plot(self, x: int, y: int) -> None:
        self._set(x, y, self.color)
        self.position(x, y)
        self._remember(x, y)

    def _remember(self, x: int, y: int) -> None:
        """Where DRAWTO starts from."""
        self.memory[90] = min(y, 255)
        self.memory[91], self.memory[92] = x & 255, x >> 8

    def locate(self) -> int:
        """The dot at the cursor, which then moves on by one."""
        x, y = self._here()
        found = self._get(x, y)
        self._remember(x, y)
        across, rows = _MODES[self.mode][6], _MODES[self.mode][5]
        if x + 1 < across:
            self.position(x + 1, y)
        else:
            self.position(0 if self.mode else self.memory[82], (y + 1) % rows)
        return found

    def write_picture(self, words: str) -> None:
        """PRINT #6: letters in modes 1 and 2, dots elsewhere."""
        for letter in words:
            code = ord(letter)
            x, y = self._here()
            if code == 0x9B:
                self.position(0, y + 1)
            elif code == 125:
                _, _, _, line, _, rows, _, _ = _MODES[self.mode]
                base = self.memory[88] + 256 * self.memory[89]
                split = self.mode and self.memory[703] == 4
                size = line * (rows - (rows // 6 if split else 0))
                self.memory[base : base + size] = bytes(size)
                self.position(0, 0)
            else:
                if x >= _MODES[self.mode][6]:
                    x, y = 0, y + 1
                self._set(x, y, code)
                self._remember(x, y)
                self.position(x + 1, y)

    def _line(self, x1: int, y1: int) -> list[tuple[int, int]]:
        """The dots from the last one to here, without the first."""
        x, y = self.memory[91] + 256 * self.memory[92], self.memory[90]
        across, down = abs(x1 - x), abs(y1 - y)
        right, below = (1 if x1 > x else -1), (1 if y1 > y else -1)
        longer = max(across, down)
        a = b = longer // 2
        dots = []
        for _ in range(longer):
            a, b = a + across, b + down
            if a >= longer:
                a, x = a - longer, x + right
            if b >= longer:
                b, y = b - longer, y + below
            dots.append((x, y))
        return dots

    def draw_to(self, x: int, y: int) -> int:
        """Returns how many dots it took."""
        self._find(x, y)
        dots = self._line(x, y)
        for dot in dots:
            self._set(*dot, self.color)
        self.position(x, y)
        self._remember(x, y)
        return len(dots)

    def fill(self) -> None:
        """XIO 18: a line, and from each of its dots to the right until something is met."""
        x, y = self._here()
        self._find(x, y)
        inside, across = self.memory[765], _MODES[self.mode][6]
        for dot_x, dot_y in self._line(x, y):
            self._set(dot_x, dot_y, self.color)
            at = dot_x + 1
            while at < across and not self._get(at, dot_y):
                self._set(at, dot_y, inside)
                at += 1
        self.position(x, y)
        self._remember(x, y)

    # -- showing ---------------------------------------------------------

    def _colors(self) -> list[tuple[int, int, int]]:
        memory = self.memory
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

    def picture(self, cursor: bool = False) -> Canvas:
        """What is on the television now."""
        memory = self.memory
        rows: list[bytes] = []
        wide = {1: 32, 2: 40, 3: 48}.get(memory[559] & 3, 0)
        at = memory[560] + 256 * memory[561]
        address = steps = 0
        cursor_at = -1
        if cursor and self.text_rows() and not memory[752]:
            row_at, column_at = self._cursor()
            cursor_at = self._text_base() + 40 * memory[row_at] + memory[column_at]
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
                used, made = self._row(kind, address, wide, cursor_at)
                address = address & 0xF000 | address + used & 0xFFF
                rows += made
        rows = rows[:HEIGHT] + [blank] * (HEIGHT - len(rows))
        if self.hardware[29] & 3:
            rows = self._players(rows)
        return Canvas(WIDTH, HEIGHT, b"".join(rows), self._colors())

    def _row(
        self, kind: int, at: int, wide: int, cursor: int
    ) -> tuple[int, list[bytes]]:
        """One row of the picture: how many bytes it took, and its lines of dots."""
        per_line = {8: 4, 9: 4, 6: 2, 7: 2, 10: 2, 11: 2, 12: 2}.get(kind, 1)
        size = wide // per_line
        data = bytes(self.memory[(at + n) & 0xFFFF] for n in range(size))
        if kind < 8:
            if at <= cursor < at + size:
                here = cursor - at
                data = data[:here] + bytes([data[here] ^ 128]) + data[here + 1 :]
            return size, [self._framed(line) for line in self._letters(kind, data)]
        special = self.memory[623] >> 6
        if kind == 15 and special:
            table = _spread(4, 4, tuple(range(_SHADE, _SHADE + 16)))
        elif kind == 15:
            table = _spread(1, 1, (_HIGH, _HIGH + 1))
        elif kind in (9, 11, 12):
            table = _spread(1, 4 if kind == 9 else 2, (_BACK, _FIELD))
        else:
            wide_dots = {8: 8, 10: 4, 13: 2, 14: 2}[kind]
            table = _spread(2, wide_dots, (_BACK, _FIELD, _FIELD + 1, _FIELD + 2))
        line = self._framed(b"".join([table[byte] for byte in data]))
        return size, [line] * {8: 8, 9: 4, 10: 4, 11: 2, 13: 2}.get(kind, 1)

    @staticmethod
    def _framed(line: bytes) -> bytes:
        """The border on both sides, or cut to fit for a wide picture."""
        extra = WIDTH - len(line)
        if extra >= 0:
            return bytes(extra // 2) + line + bytes(extra - extra // 2)
        return line[-extra // 2 : -extra // 2 + WIDTH]

    def _letters(self, kind: int, data: bytes) -> list[bytes]:
        memory = self.memory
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
                        (other if c & 128 else plain)[
                            memory[font + 8 * (c & 127) + down]
                        ]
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

    def _players(self, rows: list[bytes]) -> list[bytes]:  # noqa: C901 - one loop inside another
        """Put the players and missiles over the picture, and note what they touch."""
        memory, hardware = self.memory, self.hardware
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
                        for other in (
                            n for n in range(8) if taken.get(dot, 0) >> n & 1
                        ):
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


_CONTROLS = {
    27: Screen._escape,
    28: Screen._up,
    29: Screen._down_key,
    30: Screen._left,
    31: Screen._right,
    125: Screen._clear,
    126: Screen._backspace,
    127: Screen._tab,
    156: Screen._delete_line,
    157: Screen._insert_line,
    253: Screen._bell,
    254: Screen._delete_letter,
    255: Screen._insert_letter,
}
