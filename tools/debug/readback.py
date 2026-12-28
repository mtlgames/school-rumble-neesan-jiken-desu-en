"""Read the tour's shots back: every dialogue line, name plate and choice, glyph by glyph, against script/.

    python -X utf8 tools/debug/readback.py [TOUR] [KEY..]        (default work/qa/tour)

The expected text comes from script/ through tools/fit.py, never from the build, so a stale or misplaced string fails.
Glyphs come from the game's own font as the build ships it. It proves what is drawn inside the text boxes; the art,
the wording and the breaks are for the reviewers. Exit 1 on any difference.
"""
import json
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import extract  # noqa: E402
import fit  # noqa: E402
import font  # noqa: E402
from PIL import Image  # noqa: E402

TEXT = 16, 192                          # first cell of the dialogue (docs/boxes.tsv)
PLATE = 56, 160                         # centre of the name plate, top of its line
CHOICE = 96                             # left edge of the options
OPTIONS = {1: (128, 0), 2: (108, 40), 3: (92, 36), 4: (80, 32)}     # count: first y, step (EBOOT 0x46318, y + 4)
LINE = 16
INK, PAPER = 13, 2                      # font alpha that must be drawn white, and that must not
WHITE, NOT_WHITE = 226, 228             # ink of alpha 13 on the blue band of an option is 230
THOUGHT = "★"                           # ends the plate of a thought: the game shows a cloud and no plate


@lru_cache(None)
def face():
    with build.ROM.open("rb") as src:
        data = font.edits(build.reader(src)(build.PICTURES))[0x1000]
    table, _, pixels = struct.unpack_from("<3I", data, 12)
    codes = struct.unpack_from(f"<{(len(data) - pixels) // 128}H", data, table)     # the character of each glyph
    return data, {code: pixels + 128 * i for i, code in enumerate(codes)}


@lru_cache(None)
def glyph(char):
    """(width, rows of 4-bit alpha)."""
    data, places = face()
    raw = char.encode("cp932")
    at, width = places[int.from_bytes(raw, "big")], 8 * len(raw)
    return width, [[data[at + 8 * y + x // 2] >> 4 * (x & 1) & 15 for x in range(width)] for y in range(16)]


def wrong(px, text, x, y):
    """Cells of TEXT drawn at x, y that do not show their character."""
    bad = []
    for char in text:
        width, rows = glyph(char)
        off = 0
        for dy, row in enumerate(rows):
            for dx, a in enumerate(row):
                low = min(px[x + dx, y + dy])
                off += a >= INK and low < WHITE or a <= PAPER and low > NOT_WHITE
        if off:
            bad.append(char)
        x += width
    return bad


def blank(px, box):
    """No ink in the box."""
    x0, y0, x1, y1 = box
    return all(min(px[x, y]) <= NOT_WHITE for x in range(x0, x1) for y in range(y0, y1))


def dialogue(px, lines):
    out = []
    for i in range(4):
        text = lines[i] if i < len(lines) else ""
        x, y = TEXT[0], TEXT[1] + LINE * i
        if bad := wrong(px, text, x, y):
            out.append(f"line {i + 1} {text!r}: {''.join(bad)!r} not as drawn")
        end = x + 8 * fit.cells(text)
        if not blank(px, (end, y, 416, y + LINE)):
            out.append(f"line {i + 1}: ink after {text!r}")
    return out


def centred(px, text, centre, y):
    """None when TEXT stands centred at y, else what is wrong."""
    want = centre - 4 * fit.cells(text)
    for x in sorted(range(want - 12, want + 13), key=lambda x: abs(x - want)):
        if not wrong(px, text, x, y):
            return None if abs(x - want) <= 1 else f"{text!r} is {x - want:+} px off centre"
    return f"{text!r} not found"


@lru_cache(4)
def rows_of(key):
    """{slot: the lines the box should show}."""
    out = {}
    for row in json.loads((extract.SCRIPT_DIR / "srp" / f"{key:08x}.json").read_text(encoding="utf-8")):
        text = row["en"] or fit.source(row)
        lines = [fit.TOKEN.sub("", line).replace("{slash}", "/") for line in fit.shown(row, text)]
        out.update(dict.fromkeys(row["slots"], (row["box"], lines)))
    return out


def check(folder):
    key, out = int(folder.name, 16), []
    rows = rows_of(key)
    for entry in (folder / "shown.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        n, kind, slot = entry.split("\t")
        px = Image.open(folder / f"{n}-{slot}.png").convert("RGB").load()
        box, lines = rows[int(slot)]
        if kind == "dialogue":
            found = dialogue(px, lines)
            name = rows.get(int(slot) - 1)
            if name and name[0] == "speaker" and name[1][0].strip() and not name[1][0].endswith(THOUGHT):
                found += filter(None, [centred(px, name[1][0].strip(), *PLATE)])
        else:
            top, step = OPTIONS[len(lines)]
            found = [f"option {i + 1} {line!r}: {''.join(bad)!r} not as drawn" for i, line in enumerate(lines)
                     if (bad := wrong(px, line, CHOICE, top + step * i))]
            for i, line in enumerate(lines):    # three cells on: the band fades out into the picture at the right
                x, y = CHOICE + 8 * fit.cells(line), top + step * i
                if x + 24 <= 370 and not blank(px, (x, y, x + 24, y + LINE)):
                    found.append(f"option {i + 1}: ink after {line!r}")
        out += [f"{folder.name}/{n}-{slot}.png: {what}" for what in found]
    return out


def main(argv):
    tour = Path(argv[0]) if argv else ROOT / "work/qa/tour"
    folders = [tour / k for k in argv[1:]] or sorted(p.parent for p in tour.glob("*/shown.tsv"))
    with ProcessPoolExecutor(6) as pool:
        found = [line for lines in pool.map(check, folders, chunksize=8) for line in lines]
    print(*found, f"{len(folders)} blocks read, {len(found)} differences", sep="\n")
    sys.exit(bool(found) or not folders)


if __name__ == "__main__":
    main(sys.argv[1:])
