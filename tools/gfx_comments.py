"""Relationship chart comments: five sheets of 96x32 cells, two lines each, with small emoji kept from the original."""
import re

from PIL import Image, ImageDraw

import gfx

CELL = 96, 32
FONT = "Fredoka.ttf"
AXES = 520, 80  # weight, width
# sheet, box around one clean copy of each icon
ICONS = {
    "cry": ("5015800", (82, 15, 96, 30)), "joy": ("5015800", (77, 74, 91, 89)), "heart": ("5015800", (172, 42, 186, 56)),
    "burst": ("5015800", (374, 47, 384, 61)), "anger": ("5015800", (153, 80, 167, 94)),
    "drop": ("5015800", (81, 144, 92, 159)), "shock": ("5015800", (167, 336, 181, 350)),
    "blush": ("5045800", (276, 81, 290, 95)),
}


def icon(name):
    sheet, box = ICONS[name]
    im = gfx.original(sheet).crop(box)
    return im.crop(im.getchannel("A").getbbox())


def line(text):
    """One line as an image 14 px high: letters on a common baseline, icons centred."""
    parts = [p for p in re.split(r"(\{\w+\})", text) if p]
    ims = []
    for p in parts:
        if p.startswith("{"):
            ims.append(icon(p[1:-1]))
            continue
        # anchored on a fixed baseline, so every line sits at the same height
        f = gfx.font(FONT, 13.5, AXES)
        w = max(1, round(f.getlength(p) / gfx.SCALE))
        mask = Image.new("L", (w * gfx.SCALE, 16 * gfx.SCALE))
        ImageDraw.Draw(mask).text((0, 12 * gfx.SCALE), p, 255, f, anchor="ls")
        im = Image.new("RGBA", (w, 16), (0, 0, 0, 255))
        im.putalpha(mask.resize((w, 16), Image.Resampling.BOX).point(lambda v: round(v / 17) * 17))
        ims.append(im)
    w = sum(i.width for i in ims) + len(ims) - 1
    out = Image.new("RGBA", (w, 16))
    x = 0
    for p, i in zip(parts, ims):
        out.alpha_composite(i, (x, max(0, (16 - i.height) // 2)))
        x += i.width + 1
    return out


def make(rows):
    sheets = {}
    for name, col, row, english, *_ in rows:
        if name not in sheets:
            sheets[name] = Image.new("RGBA", gfx.original(name).size)
        ims = [line(t) for t in english.split("|")]
        cell = Image.new("RGBA", CELL)
        for n, im in enumerate(ims):
            if im.width > CELL[0]:
                if im.width > CELL[0] * 1.12:
                    raise ValueError(f"{name} {col},{row}: {im.width}px: {english}")
                im = im.resize((CELL[0], im.height), Image.Resampling.LANCZOS)
            y = 8 if len(ims) == 1 else n * 15 + 1
            cell.alpha_composite(im, ((CELL[0] - im.width) // 2, y))
        sheets[name].paste(cell, (int(col) * CELL[0], int(row) * CELL[1]))
    yield from sheets.items()
