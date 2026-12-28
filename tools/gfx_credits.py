"""Staff roll sheets and the copyright line: white lettering with a soft dark edge at the rows of the Japanese."""
from PIL import Image, ImageDraw, ImageFilter

import gfx

FONT = "MPLUSRounded1c-ExtraBold.ttf"
ROLL = "65fe000", "6625000", "6642800", "6664000", "6683800"  # one scroll: lines run across the sheet borders
SIZE = 11
DARK = 47
SQUEEZE = 0.78  # condense no further than this; a line with nothing after it starts further left instead


def width(text):
    return gfx.font(FONT, SIZE).getlength(text) / gfx.SCALE


def line(canvas, text, x, y, w):
    """One line, w pixels wide, its letters on the baseline 10 px under y."""
    s, pad = gfx.SCALE, 3
    natural = round(width(text) + 2 * pad)
    size = (natural * s, (16 + 2 * pad) * s)
    letters = Image.new("L", size)
    ImageDraw.Draw(letters).text((pad * s, (10 + pad) * s), text, 255, gfx.font(FONT, SIZE), anchor="ls")
    grown = letters.filter(ImageFilter.MaxFilter(2 * s - 1))
    shadow = Image.new("L", size)
    shadow.paste(grown, (s * 3 // 4, s * 3 // 4))
    edge = Image.blend(grown, Image.new("L", size), 0.45)
    out_size = (round(w) + 2 * pad, 16 + 2 * pad)

    def layer(mask, colour):
        im = Image.new("RGBA", out_size, (colour,) * 3 + (0,))
        im.putalpha(mask.resize(out_size, Image.Resampling.BOX).point(lambda v: round(v / 17) * 17))
        return im
    out = layer(edge, DARK)
    out.alpha_composite(layer(shadow, DARK))
    out.alpha_composite(layer(letters, 255))
    canvas.alpha_composite(out.crop((max(0, pad - x), max(0, pad - y), *out_size)), (max(0, x - pad), max(0, y - pad)))


def make(rows):
    lines = {}
    for where, y, x, english, *_ in rows:
        lines.setdefault(where, {}).setdefault(int(y), []).append((int(x), english))
    for where, at in lines.items():
        size = (192, 512 * len(ROLL)) if where == "roll" else gfx.original(where).size
        canvas = Image.new("RGBA", size)
        for y, items in at.items():
            items.sort()
            end = 0
            for i, (x, english) in enumerate(items):
                last = i == len(items) - 1
                limit = size[0] - (1 if where == "roll" else 6)  # the copyright line ends at 394 in the original
                if not last:  # a long heading pushes the name right, as far as the name has room to give
                    nx, after = items[i + 1]
                    room = int(size[0] - 1 - width(after) * SQUEEZE)
                    nx = max(nx, min(room, x + int(width(english) * SQUEEZE) + 4))
                    items[i + 1] = nx, after
                    limit = nx - 4
                if last:
                    x = max(end, min(x, int(limit - width(english) * SQUEEZE)))
                w = min(width(english), limit - x)
                if w < width(english) * 0.7:
                    raise ValueError(f"{where} y={y}: {english!r} needs {width(english):.0f}px, has {limit - x}")
                line(canvas, english, x, y, w)
                end = x + round(w) + 4
        if where == "roll":
            for n, name in enumerate(ROLL):
                yield name, canvas.crop((0, 512 * n, 192, 512 * (n + 1)))
        else:
            yield where, canvas
