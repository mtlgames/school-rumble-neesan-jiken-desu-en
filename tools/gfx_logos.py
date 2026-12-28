"""Title logo, case banner, Sarah's badge, two small tiles and the "On Call" phone portraits."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import gfx

S = gfx.SCALE
FONT = "LilitaOne-Regular.ttf"


def down(im):
    return im.resize((im.width // S, im.height // S), Image.Resampling.BOX)


def inpaint(px, mask, steps=200):
    """Fill the masked pixels from their surroundings by repeated averaging."""
    out = px.astype(float)
    out[mask] = out[~mask & (out[..., 3] > 0)].mean(0)
    for _ in range(steps):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        out[mask] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[mask]
    return Image.fromarray(out.round().astype(np.uint8))


def title(name, words):
    px = np.array(gfx.original(name))
    y, x = np.mgrid[0:120, 0:200]
    blue = (px[..., 2].astype(int) - px[..., 0] > 30) & (px[..., 3] > 0)
    kana = np.asarray(Image.fromarray((blue & (y < 24)).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    # the kana's blue and its soft edge; the red and white of "Rumble" stay
    px[kana & ~((px[..., 0] > 180) & (px[..., 3] > 0))] = 0
    exclaim = np.where(((x >= 150) & (y >= 76))[..., None], px, 0)
    px[76:] = 0
    out = Image.fromarray(px)

    sizes = (23, 15, 23)
    fonts = [gfx.font(FONT, s) for s in sizes]
    gap = 3 * S
    widths = [f.getlength(w) for f, w in zip(fonts, words, strict=True)]
    total = round(sum(widths) + 2 * gap + 16 * S)
    bubbles, letters = Image.new("RGBA", (total, 46 * S)), Image.new("RGBA", (total, 46 * S))
    b, d = ImageDraw.Draw(bubbles), ImageDraw.Draw(letters)
    at = 8 * S
    for n, (w, f, size, width) in enumerate(zip(words, fonts, sizes, widths)):
        big = size > 20
        for i, ch in enumerate(w):
            if ch == " ":
                continue
            cx = at + f.getlength(w[:i]) + f.getlength(ch) / 2
            # the bubbles bob up and down like the original's
            cy = (23 + (2 if (i + n) % 2 else -2)) * S
            r = size * S * (0.52 if big else 0.55)
            b.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(232, 48, 82, 255))
        for i, ch in enumerate(w):
            cx = at + f.getlength(w[:i]) + f.getlength(ch) / 2
            cy = (23 + (1 if (i + n) % 2 else -1)) * S
            d.text((cx, cy), ch, (255, 236, 40, 255) if big else (255, 255, 255, 255), f, anchor="mm",
                   stroke_width=S // 2 if big else 0)
        at += width + gap
    bubbles.alpha_composite(letters)
    sub = down(bubbles.crop(bubbles.getbbox()))
    if sub.width > 164:
        sub = sub.resize((164, sub.height), Image.Resampling.LANCZOS)
    gfx.paste(out, sub, (0, 76, 166, 44))
    out.alpha_composite(Image.fromarray(exclaim), dest=(12, 0), source=(0, 0, 188, 120))
    return out


def banner(name, english):
    px = np.array(gfx.original(name))
    px[:, :198] = 0
    out = Image.fromarray(px)
    im = gfx.text([english], "ArchivoNarrow.ttf", 17, fill=(255, 20, 36, 255), stroke=0.5, edge=(255, 20, 36, 255),
                  max_width=194, variation=(700,))
    gfx.paste(out, im, (3, 0, 194, 24))
    return out


def sarah(name, words):
    old = gfx.original(name)
    px = np.array(old)
    rgb = px[..., :3].astype(int)
    y, x = np.mgrid[0:80, 0:120]
    ink = (rgb.max(-1) - rgb.min(-1) > 45) & (y >= 18) & (y < 37) & (x > 20) & (x < 100)
    mask = np.asarray(Image.fromarray(ink.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))) > 0
    mask &= y < 38
    out = inpaint(px, mask)
    red = (210, 20, 40, 255)
    first = gfx.text([words[0]], FONT, 17, fill=(255, 226, 232, 255), stroke=1.5, edge=red)
    second = gfx.text([words[1]], FONT, 15, fill=red, stroke=1, edge=(255, 255, 255, 255))
    both = Image.new("RGBA", (first.width + 3 + second.width, max(first.height, second.height)))
    both.alpha_composite(first, (0, both.height - first.height))
    both.alpha_composite(second, (first.width + 3, both.height - second.height))
    gfx.paste(out, both, (14, 17, 92, 22), valign="bottom")
    return out


def secret(name, english):
    px = np.array(gfx.original(name))
    y, x = np.mgrid[0:40, 0:64]
    px[(y >= 18) & (y < 37) & (x >= 3) & (x < 41)] = px[8, 8]
    out = Image.fromarray(px)
    shade = gfx.text([english], FONT, 12, fill=(80, 80, 80, 255), stroke=1.5, edge=(80, 80, 80, 255), max_width=36)
    out.alpha_composite(shade, (5, 22))
    out.alpha_composite(gfx.text([english], FONT, 12, fill=(255, 255, 255, 255), stroke=1.5, edge=(240, 150, 160, 255),
                                 max_width=36), (4, 20))
    return out


def ticket(name, english):
    px = np.array(gfx.original(name))
    rgb = px[..., :3].astype(int)
    y, x = np.mgrid[0:64, 0:64]
    grey = rgb.max(-1) - rgb.min(-1) < 30
    front = (y >= 30) & (y < 42) & (x >= 4) & (x < 47) & grey & ((rgb.sum(-1) < 560) | (rgb.sum(-1) > 690))
    front = np.asarray(Image.fromarray(front.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    front &= (y < 42) & (x >= 4)
    back = (y >= 43) & (y < 50) & (x >= 7) & (x < 45)
    out = inpaint(px, front | back)

    def lettering(fill, edge):
        return gfx.text([english], FONT, 10, fill=fill, stroke=1, edge=edge, max_width=45)
    dim = lettering((170, 170, 170, 255), (60, 60, 60, 255)).rotate(-5, Image.Resampling.BICUBIC, expand=True)
    # the ticket behind shows only the bottom half of its name
    dim = dim.crop((0, dim.height // 2 - 1, dim.width, dim.height))
    out.alpha_composite(dim, (7, 43))
    gfx.paste(out, lettering((255, 255, 255, 255), (0, 0, 0, 255)), (3, 29, 47, 13))
    return out


def on_call(name, english):
    px = np.array(gfx.original(name))
    # the banner runs sideways, so each row under the lettering is a blend of its two clean ends
    left, right = px[:, 37:39].mean(1), px[:, 85:87].mean(1)
    t = np.linspace(0, 1, 46)[None, :, None]
    px[75:89, 39:85] = (left[:, None] * (1 - t) + right[:, None] * t)[75:89].round()
    out = Image.fromarray(px)
    im = gfx.text([english], FONT, 13, fill=(10, 10, 24, 255), stroke=1.2)
    im = im.transform((im.width + 3, im.height), Image.Transform.AFFINE, (1, 0.22, -3, 0, 1, 0), Image.Resampling.BICUBIC)
    gfx.paste(out, im, (38, 74, 48, 16))
    return out


def make(rows):
    for name, english, *_ in rows:
        if name == "4e24000":
            yield name, title(name, english.split("|"))
        elif name == "4e58000":
            yield name, sarah(name, english.split("|"))
        else:
            draw = {"4e35000": banner, "4fd9000": secret, "51ce800": ticket}.get(name, on_call)
            yield name, draw(name, english)
