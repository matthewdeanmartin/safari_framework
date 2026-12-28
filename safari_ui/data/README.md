# Font data

`unscii-8.hex` (8x8) and `unscii-16.hex` (8x16) are Unscii 2.x by Viznut, from
<http://viznut.fi/unscii/>. The author places both variants in the public domain.
Do **not** swap in `unscii-16-full`: it includes GNU Unifont glyphs and is GPL.

Format: `codepoint:hex rows`, one glyph per line. Leave these files as they are.

`safari-8.txt` and `safari-16.txt` hold our own glyphs, drawn with `.` and `#`. They win
over Unscii, so redraw or add glyphs there.
