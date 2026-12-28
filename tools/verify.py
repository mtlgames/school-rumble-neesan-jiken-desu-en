"""Phase 7 check: lint, polish list ticked, a fresh build, and nothing changed outside what the build means to edit.

    python -X utf8 tools/verify.py
"""
import hashlib
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pyeboot

import build
import extract
import gppk
import inject
import iso9660
import movie
import srp
from skill import SCRIPTS

sys.path.append(SCRIPTS)
import romdiff  # noqa: E402

ROOT = build.ROOT
ISO = ROOT / "build/school-rumble-neesan-jiken-desu_en.iso"


def run(*args):
    subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT, check=True)


def outside(name, old, new, allowed):
    errors, _ = romdiff.check(bytes(old), bytes(new), allowed, [])
    return [f"{name}: {e}" for e in errors]


def digest(f, lba, size):
    f.seek(lba * iso9660.SECTOR)
    h = hashlib.sha1()
    while size:
        block = f.read(min(size, 4 << 20))
        h.update(block)
        size -= len(block)
    return h.digest()


def eboot_ranges(boot, sfo, en):
    def fields(rows):  # the text, and the length beside its pointer (inject.put)
        return ([range(r["offset"], r["offset"] + r["max"] + 1) for r in rows]
                + [range(r["ptr"] + 4, r["ptr"] + 8) for r in rows if "ptr" in r])

    spans = fields([r for group in extract.boot_rows(boot).values() for r in group if r["id"] in en])
    spans.append(range(inject.TABLE, inject.TABLE + inject.MEMBERS * 8))  # moved pictures
    return spans, fields([extract.title_row(sfo)])


def picture_ranges(peta, boot, new_length):
    sizes = {}
    for i in range(inject.MEMBERS):
        sector, size = struct.unpack_from("<II", boot, inject.TABLE + i * 8)
        sizes[sector * gppk.SECTOR] = size
    spans = [range(len(peta), new_length)]  # members that outgrew their sectors
    for path in build.GFX.glob("*/*.png"):
        if path.parent.name != "disc":
            pos = int(path.stem, 16)
            spans.append(range(pos, pos + sizes[pos] + (-sizes[pos] % gppk.SECTOR)))
    return spans


def script_errors(old, new):
    a, b = list(srp.unpack(old)), list(srp.unpack(new))
    if [k for k, _ in a] != [k for k, _ in b]:
        return ["script: block list changed"]
    return [f"script: block {k:#x} code or message ids changed" for (k, x), (_, y) in zip(a, b)
            if x.code != y.code or [m for m, _ in x.messages] != [m for m, _ in y.messages]]


def disc_errors(src, dst):
    old = {p: (lba, size) for p, lba, size, _ in iso9660.listing(src)}
    new = {p: (lba, size) for p, lba, size, _ in iso9660.listing(dst)}
    if old.keys() != new.keys():
        return ["disc: file list changed"]
    edited = {build.SCRIPT, build.PICTURES, build.EBOOT, extract.SFO, movie.MOVIE}
    edited |= {f"/PSP_GAME/{p.name.upper()}" for p in (build.GFX / "disc").glob("*.png")}
    errors = [f"disc: {p} changed" for p in sorted(old.keys() - edited) if digest(src, *old[p]) != digest(dst, *new[p])]
    before, after = build.reader(src), build.reader(dst)
    boot, sfo, peta = before(extract.BOOT), before(extract.SFO), before(build.PICTURES)
    en = inject.english()
    exe_spans, sfo_spans = eboot_ranges(boot, sfo, en)
    with TemporaryDirectory(dir=build.BUILD) as staging:
        signed, plain = Path(staging) / "EBOOT.BIN", Path(staging) / "plain.elf"
        signed.write_bytes(after(build.EBOOT))
        pyeboot.decrypt(str(signed), str(plain))
        exe = plain.read_bytes()
    if len(exe) != len(boot):
        errors.append("EBOOT: length changed")
    errors += outside("EBOOT", boot, exe, exe_spans)
    errors += outside("PARAM.SFO", sfo, after(extract.SFO), sfo_spans)
    pictures = after(build.PICTURES)
    errors += outside("peta.ptd", peta, pictures, picture_ranges(peta, boot, len(pictures)))
    errors += script_errors(before(build.SCRIPT), after(build.SCRIPT))
    return errors


def main():
    open_notes = [n for n in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines() if n.startswith("- [ ]")]
    if open_notes:
        sys.exit(f"docs/polish.md: {len(open_notes)} open")
    run("tools/batches.py", "lint")  # every rule, control codes included
    run("tools/build.py")
    with build.ROM.open("rb") as src, ISO.open("rb") as dst:
        errors = disc_errors(src, dst)
    if errors:
        sys.exit("\n".join(errors[:30]))
    print("verify: no writes outside the allowed ranges")


if __name__ == "__main__":
    main()
