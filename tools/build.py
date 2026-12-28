"""Build the PSP image with the English from script/ and the pictures in gfx/out/.

    python -X utf8 tools/build.py --identity   # no edits, compare the entire disc
    python -X utf8 tools/build.py              # normal build
"""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import check_rom
import gppk
import iso9660
import srp

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom/School Rumble - Neesan Jiken Desu!.iso"
BUILD = ROOT / "build"
SCRIPT = "/PSP_GAME/USRDIR/sclrmbl.srp"
PICTURES = "/PSP_GAME/USRDIR/peta.ptd"
EBOOT = "/PSP_GAME/SYSDIR/EBOOT.BIN"
GFX = ROOT / "gfx/out"


def reader(src):
    files = {path: (lba, size) for path, lba, size, _ in iso9660.listing(src)}

    def read(path):
        lba, size = files[path]
        src.seek(lba * iso9660.SECTOR)
        return src.read(size)
    return read


def translated(src, stage, log):
    """log: {"EBOOT", "SFO", "peta"} -> the writes made, for verify.py; None to skip."""
    log = log if log is not None else {"EBOOT": None, "SFO": None, "peta": None}
    import extract  # these import this module's constants
    import gfx
    import inject
    import movie
    gfx.fresh()
    read, en = reader(src), inject.english()
    boot = read(extract.BOOT)
    rows = [r for group in extract.boot_rows(boot).values() for r in group]
    boot = inject.fields(boot, rows, en, log["EBOOT"])
    sfo = read(extract.SFO)
    names = gfx.inventory()
    pictures = inject.pictures(read(PICTURES), boot, GFX, names, log["peta"], log["EBOOT"])
    out = {SCRIPT: inject.script(read(SCRIPT), en), PICTURES: pictures, movie.MOVIE: movie.fresh(),
           extract.SFO: inject.fields(sfo, [extract.title_row(sfo)], en, log["SFO"]),
           EBOOT: inject.signed(boot, stage)}
    for name in sorted(n for n in names if n.startswith("disc/")):  # XMB art
        out[f"/PSP_GAME/{name.split('/')[1].upper()}"] = (GFX / name).read_bytes()
    print(f"{len(en):,} English rows", flush=True)
    return out


def archives(src):
    read = reader(src)
    entries = list(srp.unpack(read(SCRIPT)))
    script = srp.pack(entries)
    pictures, count = gppk.repack(read(PICTURES))
    if (len(entries), count) != (1110, 1010):
        raise ValueError(f"unexpected archive counts: {len(entries)} script blocks, {count} GPPK members")
    print(f"Repacked {len(entries)} script blocks and {count} GPPK members", flush=True)
    return {SCRIPT: script, PICTURES: pictures}


def compare(src, dst):
    src.seek(0)
    dst.seek(0)
    digest = hashlib.sha1()
    offset = 0
    while True:
        a, b = src.read(4 << 20), dst.read(4 << 20)
        if a != b:
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            raise ValueError(f"identity mismatch at disc offset {offset + i:#x}")
        if not a:
            break
        digest.update(b)
        offset += len(a)
    print(f"Byte-identical, {offset:,} bytes, SHA-1 {digest.hexdigest()}")


def build(identity, log=None):
    start = monotonic()
    check_rom.check()
    BUILD.mkdir(exist_ok=True)
    suffix = "identity" if identity else "en"
    output = BUILD / f"school-rumble-neesan-jiken-desu_{suffix}.iso"
    with TemporaryDirectory(dir=BUILD) as staging:
        temp = Path(staging) / output.name
        with ROM.open("rb") as src, temp.open("w+b") as dst:
            count = iso9660.rebuild(src, dst, archives(src) if identity else translated(src, Path(staging), log))
            print(f"Rebuilt {count} ISO files", flush=True)
            if identity:
                compare(src, dst)
        temp.replace(output)
    print(f"{output.relative_to(ROOT)} in {monotonic() - start:.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", action="store_true", help="rebuild without edits and compare every byte")
    build(parser.parse_args().identity)
