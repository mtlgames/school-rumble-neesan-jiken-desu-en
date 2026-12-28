"""The six chapter cards: "Chapter N" on the original brush stroke, and a slanted two-line comic title."""
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import gfx

S = gfx.SCALE
SIZE = 480, 272
FONT = "LilitaOne-Regular.ttf"
ANGLE = 9
WHITE = "ffffff", "ffffff"
SILVER = "9c9ca4", "ffffff"
# per card, per line: (size, colour at bottom left, colour at top right) for each word
STYLES = {
    "5066800": [[(31, *SILVER), (55, "ff7400", "ffeacb")], [(37, "e9b52c", "fff6e2"), (43, "22bfe8", "e4fff0")]],
    "5092000": [[(34, "9fd4ff", "eaf7ff"), (55, "cc0c28", "ffc6c6")],
                [(40, "9fd4ff", "eaf7ff"), (33, *WHITE), (57, "fff4ee", "ff5a40")]],
    "50c3800": [[(35, "2c8cff", "d4f4ff"), (52, "58ecdc", "ffffff")],
                [(27, "70d8f8", "ffffff"), (54, "ff1488", "ffc4ff"), (40, "ff48ac", "ffdcff")]],
    "50f0000": [[(34, *SILVER), (55, "fffdf6", "ffff52")],
                [(52, "fff6ee", "f08450"), (28, *WHITE), (48, "b00000", "ee7060")]],
    "511b800": [[(36, "efb850", "fff6e8"), (52, "ff9200", "fff9bc")],
                [(31, "a4a4a8", "ffffff"), (52, "d40000", "ff5a4a")]],
    "5152800": [[(50, "ff8206", "ffe48a"), (40, "4cb4ff", "dce4ff")],
                [(30, "fff0c4", "ffffff"), (58, "b80000", "ffd0d0"), (30, "fff0c4", "ffffff")]],
}
CENTRES = (258, 126), (244, 205)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def word(txt, size, low, high):
    """Mask and fill of one word at drawing scale, baseline at y = 70*S."""
    f = gfx.font(FONT, size)
    w = round(f.getlength(txt))
    mask = Image.new("L", (w, 90 * S))
    ImageDraw.Draw(mask).text((0, 70 * S), txt, 255, f, anchor="ls")
    y, x = np.mgrid[0:90 * S, 0:w].astype(float)
    cap = size * S * 0.72
    t = np.clip(((70 * S - y) / cap) * 0.7 + (x / max(w, 1)) * 0.45 - 0.08, 0, 1)[..., None]
    fill = rgb(low) * (1 - t) + rgb(high) * t
    # slanted streaks
    fill += ((((x + y * 1.4) / (3.2 * S)) % 1) < 0.3)[..., None] * 38 * (((x * 0.37 + y * 0.11) // (5 * S)) % 3 > 0)[..., None]
    return mask, Image.fromarray(np.clip(fill, 0, 255).astype(np.uint8))


def line(words, styles):
    """One title line at drawing scale, outlined and rotated."""
    parts = [word(t, *s) for t, s in zip(words, styles, strict=True)]
    gap = 6 * S
    pad = 10 * S
    w = sum(m.width for m, _ in parts) + gap * (len(parts) - 1) + 2 * pad
    mask = Image.new("L", (w, 90 * S + 2 * pad))
    fill = Image.new("RGB", mask.size)
    x = pad
    for m, c in parts:
        mask.paste(255, (x, pad), m)
        fill.paste(c, (x, pad), m)
        x += m.width + gap
    small = mask.resize((mask.width // S, mask.height // S), Image.Resampling.BOX)
    for _ in range(3):  # max filter in steps of one output pixel: fast, round enough
        small = ImageChops.lighter(small.filter(ImageFilter.MaxFilter(3)), small)
    edge = small.resize(mask.size, Image.Resampling.BICUBIC).point(lambda v: min(255, max(0, (v - 64) * 3)))
    out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    out.putalpha(edge)
    out.paste(fill, (0, 0), mask)
    out.putalpha(ImageChops.lighter(edge, mask))
    out = out.crop(out.getbbox())
    return out.rotate(ANGLE, Image.Resampling.BICUBIC, expand=True)


def shadow(canvas, im, at):
    a = Image.new("L", canvas.size)
    a.paste(im.getchannel("A"), (at[0] + 3 * S, at[1] + 4 * S))
    a = a.filter(ImageFilter.GaussianBlur(2.5 * S)).point(lambda v: v * 3 // 4)
    black = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    black.putalpha(a)
    canvas.alpha_composite(black)
    canvas.alpha_composite(im, at)


def stroke(old):
    """The brush stroke without its lettering: rebuilt longer for the English, the original bristles at its end."""
    px = np.asarray(old).astype(float)
    y, x = np.mgrid[0:272, 0:480]
    mid = 77 - (x - 40) * 0.185
    band = (abs(y - mid) < 9) & (x >= 24) & (x < 175)
    colour = (px[..., :3].max(-1) - px[..., :3].min(-1) > 40) & (px[..., 3] > 230) & band
    xs = x[colour]
    fit = [np.polyfit(xs, px[..., c][colour], 3) for c in range(3)]

    big = Image.new("L", (480 * S, 272 * S))
    d = ImageDraw.Draw(big)

    def top(x0, off):
        return x0 * S, (77 - (x0 - 40) * 0.185 + off) * S
    d.polygon([top(31, -5.5), top(172, -6.5), top(172, 6), top(33, 7)], fill=255)
    d.ellipse([24 * S, 74 * S, 39 * S, 87 * S], fill=255)
    a = np.asarray(big.resize((480, 272), Image.Resampling.BOX)).astype(float)
    a[x >= 170] = 0
    new = np.dstack([np.polyval(f, np.clip(x, xs.min(), xs.max())) for f in fit] + [a])
    # the bristles, 20 px further right; the narrow band leaves the title's letters behind
    ys, xb = np.nonzero((x >= 150) & (x < 180) & (abs(y - mid) < 10) & (px[..., 3] > 0))
    new[ys - 4, xb + 20] = px[ys, xb]
    im = Image.fromarray(np.clip(new, 0, 255).astype(np.uint8))
    shade = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    shade.putalpha(ImageChops.offset(im.getchannel("A"), 2, 3).filter(ImageFilter.GaussianBlur(2)).point(
        lambda v: v * 7 // 10))
    shade.alpha_composite(im)
    return shade


def label(txt):
    """Black lettering with a white offset copy, rising like the stroke."""
    f = gfx.font(FONT, 32)
    mask = Image.new("L", (round(f.getlength(txt)) + 8 * S, 48 * S))
    ImageDraw.Draw(mask).text((2 * S, 38 * S), txt, 255, f, anchor="ls")
    out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    for off, colour in ((3, (255, 255, 255, 255)), (0, (0, 0, 0, 255))):
        layer = Image.new("RGBA", mask.size, colour)
        a = Image.new("L", mask.size)
        a.paste(mask, (off * S // 2, off * S))
        layer.putalpha(a)
        out.alpha_composite(layer)
    out = out.crop(out.getbbox())
    return out.rotate(10, Image.Resampling.BICUBIC, expand=True)


def make(rows):
    for name, chapter, first, second, *_ in rows:
        card = Image.new("RGBA", (480 * S, 272 * S), (0, 0, 0, 0))
        card.alpha_composite(stroke(gfx.original(name)).resize(card.size, Image.Resampling.NEAREST))
        im = label(chapter)
        if im.width > 160 * S:
            raise ValueError(f"{name}: chapter label too wide")
        card.alpha_composite(im, (28 * S, 26 * S))
        for text, styles, (cx, cy) in zip((first, second), STYLES[name], CENTRES):
            im = line(text.split("|"), styles)
            k = min(1.12, 446 * S / im.width)
            if k < 0.7:
                raise ValueError(f"{name}: title too long: {text}")
            im = im.resize((round(im.width * k), round(im.height * k)), Image.Resampling.LANCZOS)
            at = max(8 * S, min(cx * S - im.width // 2, 470 * S - im.width)), cy * S - im.height // 2
            if at[1] < 0 or at[1] + im.height > 272 * S:
                raise ValueError(f"{name}: title off the card: {text}")
            shadow(card, im, at)
        yield name, card.resize(SIZE, Image.Resampling.BOX)
