"""Menu label sheets: each TSV row clears the region holding one Japanese label and letters the English in its place:
same left edge (or centre) and row, condensed to maxw."""
from PIL import Image, ImageDraw

import gfx

ROUND = "MPLUSRounded1c-ExtraBold.ttf"
NARROW = "LiberationSansNarrow-Bold.ttf"
PLAIN = "ArchivoNarrow.ttf"
WHITE, BLACK = (255, 255, 255, 255), (0, 0, 0, 255)
NAVY = (14, 39, 97, 255)


def shadowed(fill, shadow):
    return [(shadow, 0, 1, 1), (shadow, 0, 2, 2), (fill, 0, 0, 0)]


# style: font, size, variation, alignment, layers from back to front as (colour, grow, dx, dy)
STYLES = {
    "title": (ROUND, 14, None, "left",
              [((254, 80, 90, 255), 2.4, 0, 0), ((254, 207, 209, 255), 1.3, 0, 0), ((253, 0, 12, 255), 0.2, 0, 0)]),
    "pause": (ROUND, 12.5, None, "left", shadowed(WHITE, NAVY)),
    "name": (NARROW, 16, None, "center", [(BLACK, 0, 0, 0)]),
    "name_grey": (NARROW, 17, None, "center", shadowed((186, 186, 186, 255), BLACK)),
    "name_white": (NARROW, 17, None, "center", shadowed(WHITE, BLACK)),
    "black": (PLAIN, 14, (600,), "left", [(BLACK, 0, 0, 0)]),
    "grey": (PLAIN, 14, (600,), "left", [((118, 118, 118, 255), 0, 0, 0)]),
    "value": (PLAIN, 14.5, (700,), "left", [((255, 254, 254, 150), 1.2, 0, 0), ((81, 81, 81, 255), 0, 0, 0)]),
    "play": (NARROW, 14, None, "left", [(BLACK, 0, 0, 0)]),
}


def letter(english, style):
    """The label at final size. Its height comes from the font, not the word, so baselines line up."""
    name, size, variation, _, layers = STYLES[style]
    f = gfx.font(name, size, variation)
    s = gfx.SCALE
    pad = 6 * s
    canvas = (round(f.getlength(english + "Hg")) + 2 * pad, round(size * 2 * s) + 2 * pad)

    def draw(text):
        out = Image.new("RGBA", canvas)
        for color, grow, dx, dy in layers:
            mask = Image.new("L", canvas)
            ImageDraw.Draw(mask).text((pad + dx * s, pad + dy * s), text, 255, f,
                                      stroke_width=round(grow * s), stroke_fill=255)
            solid = Image.new("RGBA", canvas, color)
            solid.putalpha(mask.point(lambda v: v * color[3] // 255))
            out.alpha_composite(solid)
        return out

    im = draw(english)
    left, _, right, _ = im.getchannel("A").getbbox()
    _, top, _, bottom = draw("Hg").getchannel("A").getbbox()
    im = im.crop((left, top, right, bottom))
    return im.resize((round(im.width / s), round(im.height / s)), Image.Resampling.BOX)


def make(rows):
    sheets = {}
    for name, region, maxw, style, english, *_ in rows:
        if name not in sheets:
            sheets[name] = gfx.original(name)
        x, y, w, h = map(int, region.split(","))
        old = gfx.original(name).crop((x, y, x + w, y + h))
        left, top, right, bottom = old.getchannel("A").point(lambda v: 255 if v > 32 else 0).getbbox()
        im = letter(english, style)
        maxw = int(maxw)
        if im.width > maxw:
            if im.width * 0.6 > maxw:
                raise ValueError(f"{name} {english}: {im.width}px is too wide for {maxw}px")
            im = im.resize((maxw, im.height), Image.Resampling.LANCZOS)
        at_x = left if STYLES[style][3] == "left" else (left + right - im.width) // 2
        at_x = max(0, min(at_x, w - im.width))
        at_y = max(0, min(top + (bottom - top - im.height) // 2, h - im.height))
        cell = Image.new("RGBA", (w, h))
        gfx.paste(cell, im, (at_x, at_y, im.width, im.height))
        sheets[name].paste(cell, (x, y))
    yield from sheets.items()
