"""Redraw the Japanese pictures in English: gfx/<group>.tsv (texts) -> gfx/out/<group>/<peta offset>.png.

    python -X utf8 tools/gfx.py [GROUP ...]          # all groups when none is named
    python -X utf8 tools/gfx.py --sheet GROUP OUT    # original and English side by side, zoomed

A group is a function make_<group>(rows) here, or tools/gfx_<group>.py with make(rows). It yields (name, RGBA image);
rows are the TSV's lines split on tabs. Images are generated, never committed: the fonts, texts and code are.
"""
import argparse
import importlib
import shutil
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import build
import gppk
import tim2

GFX = build.ROOT / "gfx"
FONTS = build.ROOT / "fonts"
SCALE = 4  # draw larger, then average down: smooth edges without hinting
CREAM = (90, 130, 90)


@lru_cache(None)
def archive():
    with build.ROM.open("rb") as src:
        return build.reader(src)(build.PICTURES)


def original(name):
    """The game's own picture at a peta.ptd offset (hex), as RGBA."""
    pos = int(name, 16)
    if archive()[pos:pos + 4] == b"TIM2":  # stored unpacked
        return tim2.decode(archive()[pos:pos + 0x100000])
    return tim2.decode(gppk.decompress(archive(), pos)[0])


def disc(name):
    """A file of the disc's PSP_GAME folder (ICON0.PNG, PIC1.PNG), as RGBA."""
    import io
    with build.ROM.open("rb") as src:
        return Image.open(io.BytesIO(build.reader(src)("/PSP_GAME/" + name))).convert("RGBA")


@lru_cache(None)
def font(name, size, variation=None):
    f = ImageFont.truetype(str(FONTS / name), round(size * SCALE))
    if variation:
        f.set_variation_by_axes(list(variation))
    return f


def text(lines, name, size, fill=(0, 0, 0, 255), stroke=0, edge=(255, 255, 255, 255), leading=1.0, max_width=None,
         spacing=0, align="center", variation=None, levels=16):
    """Lines of text as a tightly cropped RGBA image at final size. Wider than max_width: condensed to fit.
    levels: how many alpha steps the edges keep (fewer compress better)."""
    f = font(name, size, variation)
    s = round(stroke * SCALE)
    ascent, descent = f.getmetrics()
    step = round((ascent + descent) * leading)

    def width(line):
        return round(f.getlength(line) + spacing * SCALE * max(0, len(line) - 1))
    w = max(map(width, lines)) + 2 * s + 8
    im = Image.new("RGBA", (w, step * (len(lines) - 1) + ascent + descent + 2 * s + 8), edge[:3] + (0,))
    # edge first for every line, so one line's outline never covers another's letters
    for color, grow in ((edge, s), (fill, 0)) if s else ((fill, 0),):
        layer = Image.new("L", im.size)
        d = ImageDraw.Draw(layer)
        for i, line in enumerate(lines):
            x = {"center": (w - width(line)) / 2, "left": s + 4, "right": w - width(line) - s - 4}[align]
            y = s + 4 + i * step
            for part in (line if spacing else [line]):
                d.text((x, y), part, 255, f, stroke_width=grow, stroke_fill=255)
                x += f.getlength(part) + spacing * SCALE
        im.alpha_composite(Image.composite(Image.new("RGBA", im.size, color), Image.new("RGBA", im.size), layer))
    im = im.crop(im.getchannel("A").getbbox())
    w, h = max(1, round(im.width / SCALE)), max(1, round(im.height / SCALE))
    if max_width and w > max_width:
        w = max_width
    im = im.resize((w, h), Image.Resampling.BOX)
    # alpha in few steps, and no colour noise in the transparent edge
    a = im.getchannel("A").point(lambda v: round(round(v / 255 * (levels - 1)) * 255 / (levels - 1)))
    im.putalpha(a)
    return im


def paste(canvas, im, box, align="center", valign="center"):
    """Place im inside box (x, y, w, h) of canvas; raises when it doesn't fit."""
    x, y, w, h = box
    if im.width > w or im.height > h:
        raise ValueError(f"{im.size} does not fit {box}")
    x += {"left": 0, "center": (w - im.width) // 2, "right": w - im.width}[align]
    y += {"top": 0, "center": (h - im.height) // 2, "bottom": h - im.height}[valign]
    canvas.alpha_composite(im, (x, y))


# thoughts that hang over the name plate (x 10 or 40)
LEFT = ("5506000 5508000 551e000 5520000 5522000 5532800 5545000 5546800 5548800 5550800 5553800 555e000 5560800 "
        "5562800 5564800 5567800").split()


def make_shouts(rows):
    """Thoughts that fly over a scene. Upright strips (32x160) get the English turned clockwise, so that strips shown
    side by side still read in order from right to left."""
    for name, english, *_ in rows:
        old = original(name)
        w, h = max(old.size), min(old.size)
        lines = english.split("|")
        size = 23 if len(lines) == 1 else 16
        # strips hang from y 40; the thought cloud starts at 174, the name plate at the left edge at 153
        room = w if old.width > old.height else 112 if name in LEFT else 133
        while True:
            style = dict(stroke=2 if len(lines) == 1 else 1.5, leading=0.78, levels=6)
            im = text(lines, "LilitaOne-Regular.ttf", size, **style)
            if im.width <= room or size <= 17:
                break
            size -= 1
        im = im if im.width <= room else text(lines, "LilitaOne-Regular.ttf", size, max_width=room, **style)
        out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        if name == "5565800":  # keep the pink hearts behind the lettering
            px = np.asarray(old).copy()
            px[(px[..., 0].astype(int) - px[..., 1]) < 60] = 0
            out.alpha_composite(Image.fromarray(px))
        paste(out, im, (0, 0, room, h))
        yield name, out if old.width > old.height else out.transpose(Image.Transpose.ROTATE_270)


def rows(group):
    path = GFX / f"{group}.tsv"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return [line.split("\t") for line in lines if line.strip() and not line.startswith("#")]


def maker(group):
    if f"make_{group}" in globals():
        return globals()[f"make_{group}"]
    return importlib.import_module(f"gfx_{group}").make


def groups():
    own = {n[5:] for n in globals() if n.startswith("make_")}
    return sorted(own | {p.stem[4:] for p in Path(__file__).parent.glob("gfx_*.py")})


def inventory():
    """{"group/name.png"} every build must hold, from the survey: a cache can't vouch for itself."""
    lines = (GFX / "inventory.txt").read_text(encoding="utf-8").splitlines()
    return {line for line in lines if line and not line.startswith("#")}


def cached(group):
    return {f"{group}/{p.name}" for p in (GFX / "out" / group).glob("*.png")}


def listed(group):
    return {name for name in inventory() if name.startswith(group + "/")}


def make(group):
    out = GFX / "out" / group
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    count = 0
    for name, im in maker(group)(rows(group)):
        im.save(out / f"{name}.png")
        count += 1
    if cached(group) != listed(group):
        raise ValueError(f"{group}: differs from gfx/inventory.txt: {sorted(cached(group) ^ listed(group))}")
    print(f"{group}: {count} pictures", flush=True)


def fresh():
    """Generate every group whose sources are newer than its pictures (the build calls this)."""
    shared = [Path(__file__), Path(tim2.__file__), *FONTS.glob("*")]
    for group in groups():
        sources = [p for p in (GFX / f"{group}.tsv", Path(__file__).with_name(f"gfx_{group}.py"), *shared) if p.exists()]
        made = [p.stat().st_mtime for p in (GFX / "out" / group).glob("*")]
        if not made or cached(group) != listed(group) or min(made) < max(p.stat().st_mtime for p in sources):
            make(group)


def sheet(group, path, zoom=2, width=1500):
    """Original above English for every picture of a group."""
    cells = []
    for p in sorted((GFX / "out" / group).glob("*.png")):
        new = Image.open(p).convert("RGBA")
        old = disc(p.name.upper()) if group == "disc" else original(p.stem)
        cell = Image.new("RGB", (old.width + new.width + 6, old.height + 12), CREAM)
        cell.paste(old, (0, 12), old)
        cell.paste(new, (old.width + 4, 12), new)
        ImageDraw.Draw(cell).text((0, 0), p.stem, fill="yellow")
        cells.append(cell.resize((cell.width * zoom, cell.height * zoom), Image.Resampling.NEAREST))
    x = y = tall = 0
    spots = []
    for c in cells:
        if x and x + c.width > width:
            x, y, tall = 0, y + tall + 4, 0
        spots.append((x, y))
        x, tall = x + c.width + 6, max(tall, c.height)
    out = Image.new("RGB", (max(width, max(c.width for c in cells)), y + tall))
    for c, at in zip(cells, spots):
        out.paste(c, at)
    out.save(path)


if __name__ == "__main__":
    sys.modules.setdefault("gfx", sys.modules["__main__"])  # gfx_<group>.py imports this module, not a second copy
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("group", nargs="*")
    parser.add_argument("--sheet", metavar="OUT", help="write the comparison sheet of one group")
    parser.add_argument("--zoom", type=int, default=2)
    args = parser.parse_args()
    if args.sheet:
        sheet(args.group[0], args.sheet, args.zoom)
    else:
        for g in args.group or groups():
            make(g)
