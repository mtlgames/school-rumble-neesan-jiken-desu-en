"""Warp to a block and shoot a frame before every key press: contact sheet of what a scene shows.

    python -X utf8 tools/debug/film.py 0e109010 --out work/qa/film --steps 40 [--every 60] [--keys circle] [--iso ISO]
"""
import argparse
from pathlib import Path

import warp


def film(key, out, steps, every, keys, iso=warp.ISO, start=600):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    g = warp.Game(iso, out / f".{key:08x}")
    try:
        warp.new_game(g, key)
        g.advance(start)
        for n in range(steps):
            g.run.shot(f"f{n:03d}.png")
            for k in keys:
                g.advance(6, {k})
                g.advance(6)
            g.advance(every)
    finally:
        g.close()
    return sorted((out / f".{key:08x}").glob("f*.png"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("key", type=lambda s: int(s, 16))
    ap.add_argument("--out", default="work/qa/film")
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--every", type=int, default=60)
    ap.add_argument("--keys", default="circle", help="pressed one after another at each step")
    ap.add_argument("--iso", default=str(warp.ISO))
    a = ap.parse_args()
    from PIL import Image
    frames = film(a.key, a.out, a.steps, a.every, a.keys.split(","), a.iso)
    ims = [Image.open(f).convert("RGB") for f in frames]
    cols = 4
    out = Image.new("RGB", (cols * 484, -(-len(ims) // cols) * 276))
    for i, im in enumerate(ims):
        out.paste(im, (i % cols * 484, i // cols * 276))
    path = Path(a.out) / f"{a.key:08x}.png"
    out.save(path)
    print(path)
