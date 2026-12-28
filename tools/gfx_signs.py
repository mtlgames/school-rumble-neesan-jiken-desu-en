"""Signs painted into the backgrounds and event pictures: gfx/signs.tsv, one row per sign.

clear   polygon "x,y x,y .." to paint over with its surroundings. After a ";" only some of its pixels go: "dark N" /
        "light N" (brightness below / above N) or "like r,g,b,tolerance"; each with the pixels beside them. "flat r,g,b":
        paint the polygon in that colour.
place   four corners of the lettering, clockwise from its own top left, so it can turn and lean with the sign; empty:
        nothing is drawn. After a ";" "on yellow": draw only over the cafe's yellow board (people stand in front).
English "|" breaks the line. A name with copies ("0e34000+2b5f800") has a sepia twin, which gets the same sign.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import gfx

FONTS = {"plain": "LiberationSansNarrow-Bold.ttf", "round": "LilitaOne-Regular.ttf", "soft": "MPLUSRounded1c-ExtraBold.ttf"}
# gallery thumbnails (64x40, picture in the top 36 rows) of pictures whose sign shows even that small
THUMBS = {"10c9000": "5f2d800", "15f3800": "5f6b800", "1672800": "5f6c800", "233a800": "5f41800"}
GREY = np.array([0.299, 0.587, 0.114])


def points(text):
    return [tuple(float(v) for v in p.split(",")) for p in text.split()]


def polygon(size, corners):
    im = Image.new("L", size)
    ImageDraw.Draw(im).polygon(corners, fill=255)
    return np.asarray(im) > 0


def near(px, spec):
    *colour, tolerance = (int(v) for v in spec.split(","))
    return np.abs(px[..., :3].astype(int) - colour).max(-1) <= tolerance


def picked(px, area, rule):
    kind, value = rule.split()
    grey = px[..., :3] @ GREY
    ink = near(px, value) if kind == "like" else grey < int(value) if kind == "dark" else grey > int(value)
    grown = Image.fromarray((ink & area).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))
    return (np.asarray(grown) > 0) & area


def spread(part, hole):
    """part with the hole filled from its rim: solved at half size first, then smoothed."""
    h, w = hole.shape
    if min(h, w) > 3 and hole.any():
        even = np.pad(part * ~hole[..., None], ((0, h % 2), (0, w % 2), (0, 0)))
        seen = np.pad(~hole, ((0, h % 2), (0, w % 2)))
        count = seen.reshape(-1, 2, even.shape[1] // 2, 2).sum((1, 3))
        half = even.reshape(-1, 2, even.shape[1] // 2, 2, 3).sum((1, 3)) / np.maximum(count, 1)[..., None]
        part = np.where(hole[..., None], spread(half, count == 0).repeat(2, 0).repeat(2, 1)[:h, :w], part)
    elif hole.any():
        part = np.where(hole[..., None], part[~hole].mean(0) if (~hole).any() else 0, part)
    for _ in range(40):
        p = np.pad(part, ((1, 1), (1, 1), (0, 0)), mode="edge")
        part[hole] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[hole]
    return part


def fill(px, mask):
    """Spread the colours around the masked pixels over them."""
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = max(0, ys.min() - 2), ys.max() + 3, max(0, xs.min() - 2), xs.max() + 3
    px[y0:y1, x0:x1, :3] = spread(px[y0:y1, x0:x1, :3].astype(float), mask[y0:y1, x0:x1]).round()


def warp(im, corners, size):
    """im stretched so that its corners land on the four given points of a transparent picture."""
    s = gfx.SCALE
    w, h = im.size
    rows, right = [], []
    for (x, y), (u, v) in zip([(a * s, b * s) for a, b in corners], [(0, 0), (w, 0), (w, h), (0, h)], strict=True):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        right += [u, v]
    big = im.transform((size[0] * s, size[1] * s), Image.Transform.PERSPECTIVE, np.linalg.solve(rows, right),
                       Image.Resampling.BICUBIC)
    # average with the colour weighted by alpha: no dark rim from the transparent pixels
    a = np.asarray(big).astype(float)
    a[..., :3] *= a[..., 3:] / 255
    a = a.reshape(size[1], s, size[0], s, 4).mean((1, 3))
    a[..., :3] = np.divide(a[..., :3] * 255, a[..., 3:], out=np.zeros_like(a[..., :3]), where=a[..., 3:] > 0)
    return Image.fromarray(a.round().clip(0, 255).astype(np.uint8))


def sign(px, twin, tint, clear, place, english, font, colour, edge):
    """One sign on px, and on its sepia twin with the same mask and the colours put through tint."""
    size = px.shape[1], px.shape[0]
    corners, _, rule = clear.partition(";")
    if corners.strip():
        area = polygon(size, points(corners))
        if rule.split()[:1] == ["flat"]:
            flat = np.array([int(v) for v in rule.split()[1].split(",")])
            px[area, :3] = flat
            if twin is not None:
                twin[area, :3] = tint(flat)
        else:
            mask = picked(px, area, rule) if rule.strip() else area
            if not mask.any():
                raise ValueError(f"{english}: '{rule}' picks no pixel of the Japanese")
            fill(px, mask)
            if twin is not None:
                fill(twin, mask)
    corners, _, paper = place.partition(";")
    if not corners.strip():
        return
    stroke = 3 if edge else 0
    im = gfx.text(english.split("|"), FONTS[font], 40, fill=(*map(int, colour.split(",")), 255), stroke=stroke,
                  edge=(*map(int, (edge or colour).split(",")), 255), leading=0.8, levels=256)
    layer = np.array(warp(im, points(corners), size))
    if paper.strip() == "on yellow":
        r, g, b = np.moveaxis(px[..., :3].astype(int), -1, 0)
        layer[~((g > r - 18) & (g - b > 25))] = 0  # not skin, hair, cloth or the frame
    for target in (px, twin):
        if target is None:
            continue
        if target is twin:
            layer[..., :3] = tint(layer)
        out = Image.fromarray(target)
        out.alpha_composite(Image.fromarray(layer))
        target[:] = np.asarray(out)


def toner(old, twin):
    """The function from a colour in old to the usual sepia of that brightness in its twin."""
    grey = (old[..., :3] @ GREY).round().astype(int)
    table = np.array([[np.median(twin[..., c][grey == g]) if (grey == g).any() else np.nan for c in range(3)]
                      for g in range(256)])
    known = ~np.isnan(table[:, 0])
    table = np.stack([np.interp(np.arange(256), np.nonzero(known)[0], table[known, c]) for c in range(3)], 1)
    return lambda colours: table[(colours[..., :3] @ GREY).round().astype(int)].round().astype(np.uint8)


def make(rows):
    pictures = {}
    for name, *row in rows:
        pictures.setdefault(name, []).append(row[:6])
    for names, signs in pictures.items():
        name, _, twin = names.partition("+")
        old = np.array(gfx.original(name))
        new = old.copy()
        sepia = np.array(gfx.original(twin)) if twin else None
        tint = toner(old, sepia) if twin else None
        for row in signs:
            sign(new, sepia, tint, *row)
        yield name, Image.fromarray(new)
        if twin:
            yield twin, Image.fromarray(sepia)
        if name in THUMBS:
            thumb = np.array(gfx.original(THUMBS[name]))
            small = [np.asarray(Image.fromarray(p).resize((64, 36), Image.Resampling.BOX)) for p in (old, new)]
            moved = np.abs(small[0].astype(int) - small[1]).max(-1) > 6
            thumb[:36][moved] = small[1][moved]
            yield THUMBS[name], Image.fromarray(thumb)
