"""Contact sheets for the visual review, from the shots of tour.py and menus.py.

    python -X utf8 tools/debug/sheets.py [--tour work/qa/tour] [--menus work/qa/menus] --out work/qa/sheets

Full frames at their own size, six to a sheet, each labelled with its block and shot. From the tour: three lines of
every block, every choice, the first line of every name plate, a shot that proves each redrawn picture by its pixels
(listed in work/qa/proof.tsv) and the frames between lines that show redrawn lettering. readback.py reads the text of all the other lines. From the menus: every shot. Sheets keep their names as
long as their frames do, so qa_gate.py can carry the verdicts of the ones that did not change.
"""
import argparse
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import tour  # before readback: it settles which iso9660 is imported
import readback

PROOF = readback.ROOT / "work/qa/proof.tsv"      # redrawn picture, the shot on a sheet that shows it
COLS, ROWS, LABEL = 2, 3, 14
EVERY = 3                               # lines of a block that are always on a sheet


def picks(folder, seen):
    """The shots of a block a reviewer should see. seen: name plates that already have one."""
    rows = readback.rows_of(int(folder.name, 16))
    entries = [line.split("\t") for line in (folder / "shown.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    want = {round(i * (len(entries) - 1) / (EVERY - 1)) for i in range(EVERY)}
    for i, (_, kind, slot) in enumerate(entries):
        name = rows.get(int(slot) - 1)
        plate = name[1][0] if kind == "dialogue" and name and name[0] == "speaker" else None
        if kind == "choice" or plate and plate not in seen:
            want.add(i)
        seen.add(plate)
    return [folder / f"{entries[i][0]}-{entries[i][2]}.png" for i in sorted(want)]


def changing(shots):
    """Shots that differ from the one before: a still picture needs one look."""
    out, last = [], None
    for path in shots:
        im = Image.open(path).convert("RGB")
        if last is None or max(hi for _, hi in ImageChops.difference(im, last).getextrema()) > 40:
            out.append(path)
        last = im
    return out


def sheet(path, shots, root):
    path.parent.mkdir(parents=True, exist_ok=True)
    out = Image.new("RGB", (COLS * 484, -(-len(shots) // COLS) * (272 + LABEL)), (40, 40, 40))
    draw = ImageDraw.Draw(out)
    for i, shot in enumerate(shots):
        x, y = i % COLS * 484, i // COLS * (272 + LABEL)
        draw.text((x + 4, y + 1), shot.relative_to(root).with_suffix("").as_posix(), fill=(255, 255, 0))
        out.paste(Image.open(shot).convert("RGB"), (x, y + LABEL))
    out.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tour", type=Path, default=readback.ROOT / "work/qa/tour")
    ap.add_argument("--menus", type=Path, default=readback.ROOT / "work/qa/menus")
    ap.add_argument("--out", type=Path, default=readback.ROOT / "work/qa/sheets")
    a = ap.parse_args()
    size, jobs, seen, chapters = COLS * ROWS, [], set(), {}
    proof = tour.proofs(a.tour)
    for folder in sorted(p.parent for p in a.tour.glob("*/shown.tsv")):
        lines, art = chapters.setdefault(folder.name[:4], ([], []))
        proofs = {shot for shot in proof.values() if shot.parent == folder}
        lines += sorted({*picks(folder, seen), *(p for p in proofs if p.name[0] != "p")})
        art += sorted({*changing(sorted(folder.glob("p*.png"))), *(p for p in proofs if p.name[0] == "p")})
    for name, groups in chapters.items():
        for kind, shots in zip(("lines", "art"), groups):
            jobs += [(a.out / kind / f"{name}-{i // size:03d}.png", shots[i:i + size], a.tour)
                     for i in range(0, len(shots), size)]
    for folder in sorted(p for p in a.menus.glob("[!.]*") if p.is_dir()):
        shots = changing(sorted(folder.glob("*.png")))
        jobs += [(a.out / "menus" / f"{folder.name}-{i // size:03d}.png", shots[i:i + size], a.menus)
                 for i in range(0, len(shots), size)]
    shutil.rmtree(a.out, ignore_errors=True)
    PROOF.write_text("".join(f"{n}\t{p.relative_to(a.tour).as_posix()}\n" for n, p in proof.items()), encoding="utf-8")
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda job: sheet(*job), jobs))
    print(f"{len(jobs)} sheets in {a.out}")
    sys.exit(not jobs)


if __name__ == "__main__":
    main()
