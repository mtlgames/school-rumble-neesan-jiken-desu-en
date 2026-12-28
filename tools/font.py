"""Small English adjustments to the game's own T2FP bitmaps."""
import struct

import gppk


def latin(font):
    if font[:4] != b"T2FP" or font[6:8] != b"\x02\0" or font[10:12] != b"\x10\x10":
        raise ValueError("expected a 16x16 4bpp T2FP")
    table, _, pixels = struct.unpack_from("<3I", font, 12)
    out = bytearray(font)

    def offset(code):
        if struct.unpack_from("<H", font, table + 2*code)[0] != code:
            raise ValueError("unexpected ASCII map")
        return pixels + 128*code

    # JIS Roman has a yen sign in ASCII's backslash position. Mirror the
    # slash within the 8-pixel advance, preserving its antialiasing.
    src, dest = offset(47), offset(92)
    for y in range(16):
        for x in range(4):
            b = font[src + y*8 + 3-x]
            out[dest + y*8 + x] = (b >> 4) | ((b & 15) << 4)
        out[dest + y*8 + 4:dest + y*8 + 8] = bytes(4)
    return bytes(out)


LATIN = 0x1000                          # the main font
VERTICAL = 0xf5000                      # the font of the chart comments, whose Latin letters lie on their side


def sideways(font, latin_font):
    """The vertical font with the plain ! and ? of the main font. Its own are the two halves of one upright "!?"."""
    out = bytearray(font)
    for code in b"!?":
        cells = []
        for data in (font, latin_font):
            table, _, pixels = struct.unpack_from("<3I", data, 12)
            if struct.unpack_from("<H", data, table + 2*code)[0] != code:
                raise ValueError("unexpected ASCII map")
            cells.append(pixels + 128*code)
        out[cells[0]:cells[0] + 128] = latin_font[cells[1]:cells[1] + 128]
    return bytes(out)


def edits(archive):
    return {pos: latin(gppk.decompress(archive, pos)[0]) for pos in (LATIN, VERTICAL)}
