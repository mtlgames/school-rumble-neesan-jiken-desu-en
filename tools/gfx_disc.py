"""The PSP menu art: the icon's Japanese title and the blurb on the background picture."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import gfx

FONT = "LilitaOne-Regular.ttf"
RED = (238, 55, 85)
YELLOW = (255, 240, 30)
BLURB = 247, 180, 232, 88  # x, y, w, h of the Japanese lettering


def icon(text):
    im = gfx.disc("ICON0.PNG")
    px = np.asarray(im).copy()
    ruby = px[7:17, 80:132]  # the blue katakana; the red logo around it stays
    ruby[ruby[..., 2].astype(int) > ruby[..., 0].astype(int) - 8] = 255
    px[50:77, 14:130] = 255  # the Japanese subtitle
    s = gfx.SCALE
    big = Image.new("RGB", (im.width * s, im.height * s), "white")
    letters = []  # (char, font, colour, x)
    x = 0.0
    for n, part in enumerate(text.split("|")):
        size, colour = (13, (255, 255, 255)) if n == 1 else (17, YELLOW)
        f = gfx.font(FONT, size)
        for c in part:
            letters.append((c, f, colour, x))
            x += f.getlength(c) + 0.4 * s
        x += 3 * s
    room = 126 * s
    strip = Image.new("RGBA", (round(x) + 10 * s, 28 * s))
    d = ImageDraw.Draw(strip)
    for grow, only_edge in ((4 * s, True), (round(0.4 * s), False)):
        for i, (c, f, colour, at) in enumerate(letters):
            if c == " ":
                continue
            xy = 5 * s + at, (19 + (0.5 if i % 2 else -0.5)) * s  # bounce, like the original's bubbles
            fill = RED if only_edge else colour
            d.text(xy, c, fill, f, anchor="ls", stroke_width=grow, stroke_fill=RED if only_edge else (180, 20, 55))
    strip = strip.crop(strip.getbbox())
    if strip.width > room:
        strip = strip.resize((room, strip.height), Image.Resampling.LANCZOS)
    big.paste(strip, ((big.width - strip.width) // 2, 50 * s), strip)
    small = np.asarray(big.resize(im.size, Image.Resampling.LANCZOS))
    px[50:78, 8:136, :3] = (small[50:78, 8:136] >> 4) * 17  # fewer colours: the icon's size is its budget
    return Image.fromarray(px)


def blurb(lines):
    px = np.asarray(gfx.disc("PIC1.PNG")).astype(float)
    x, y, w, h = BLURB
    area = px[y:y + h, x:x + w, :3]  # a view: filling it edits px
    dark = Image.fromarray(((area.mean(axis=2) < 150) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    mask = np.asarray(dark) > 0
    for row, gone in zip(area, mask):  # along the row, so the background's horizontal stripes survive
        at = np.arange(w)
        for c in range(3):
            row[gone, c] = np.interp(at[gone], at[~gone], row[~gone, c])
    out = Image.fromarray(px.round().astype(np.uint8))
    step = h // len(lines)
    text = Image.new("RGBA", out.size)
    for n, line in enumerate(lines):
        im = gfx.text([line], "MPLUSRounded1c-ExtraBold.ttf", 11.5, fill=(20, 12, 14, 255), edge=(20, 12, 14, 255),
                      max_width=out.width - x - 10)
        f = gfx.font("MPLUSRounded1c-ExtraBold.ttf", 11.5)
        # text() crops to the ink: place by the font's own ascent so the baselines stay evenly spaced
        top = y + n * step + round((f.getbbox(line, anchor="ls")[1] + 12 * gfx.SCALE) / gfx.SCALE)
        text.alpha_composite(im, (x + 4, top))
    a = text.getchannel("A")
    glow = a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.5)).point(lambda v: min(230, v * 2))
    halo = Image.new("RGBA", out.size, (255, 255, 255, 0))
    halo.putalpha(glow)
    out.alpha_composite(halo)
    out.alpha_composite(text)
    return out


def make(rows):
    texts = {}
    for name, _, english, *_ in rows:
        texts.setdefault(name, []).append(english)
    # RGB like the disc's own files: the build inserts the saved PNG as it is, and their sizes are the budget
    yield "icon0", icon(texts["icon0"][0]).convert("RGB")
    yield "pic1", blurb(texts["pic1"]).convert("RGB")
