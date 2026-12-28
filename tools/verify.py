"""Phase 7 check: polish list ticked, lint, a fresh build, and the built disc audited against the original: every
changed byte is a logged write, every script slot selects its own line, every redraw of gfx/inventory.txt is in,
the English fits its boxes and no Japanese is left in the script or the executable.

    python -X utf8 tools/verify.py
"""
import struct
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import pyeboot

import build
import extract
import fit
import gfx
import gppk
import inject
import iso9660
import marker
import movie
import srp
import tim2
from skill import SCRIPTS

sys.path.append(SCRIPTS)
import romdiff  # noqa: E402

ROOT = build.ROOT
ISO = ROOT / "build/school-rumble-neesan-jiken-desu_en.iso"
S = iso9660.SECTOR


def run(*args):
    subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT, check=True)


def log_errors(name, old, new, log):
    """Every changed byte has a logged write, no two writes overlap, each found and left what it says."""
    errors, _ = romdiff.check(bytes(old), bytes(new), [], log)
    return [f"{name}: {e}" for e in errors]


def image_errors(src, dst, edited):
    """The whole image equals the original except: the extents of edited files, files appended at the end, those
    files' directory fields and the volume size."""
    old = {p: (lba, size, rec) for p, lba, size, rec in iso9660.listing(src)}
    new = {p: (lba, size, rec) for p, lba, size, rec in iso9660.listing(dst)}
    if old.keys() != new.keys() or any(old[p][2] != new[p][2] for p in old):
        return ["disc: file list or directory records moved"]
    end, total = src.seek(0, 2), dst.seek(0, 2)
    if total % S or total < end:
        return [f"disc: bad image size {total}"]

    def read(f, at, n):
        f.seek(at)
        return f.read(n)

    errors, allowed, appended = [], [(16 * S + 80, 16 * S + 88)], []
    if read(dst, 16 * S + 80, 8) != iso9660.both(total // S):
        errors.append("disc: volume size field")
    for path in sorted(edited):
        (lba, size, rec), (to, n, _) = old[path], new[path]
        if read(dst, rec + 2, 16) != iso9660.both(to) + iso9660.both(n):
            errors.append(f"disc: {path}: directory record")
        allowed.append((rec + 2, rec + 18))
        if to == lba:
            if n > size + (-size % S):
                errors.append(f"disc: {path}: overruns its sectors")
            if any(read(dst, lba * S + n, max(0, size - n))):
                errors.append(f"disc: {path}: old bytes left after the new end")
            allowed.append((lba * S, lba * S + max(size, n)))
        else:
            appended.append((to * S, n, path))
    at = end
    for start, n, path in sorted(appended):
        if start != at:
            errors.append(f"disc: {path}: appended at {start:#x}, expected {at:#x}")
        at = start + n + (-n % S)
        if any(read(dst, start + n, at - start - n)):
            errors.append(f"disc: {path}: padding is not zero")
    if at != total:
        errors.append(f"disc: {total - at} unaccounted bytes at the end")
    at = 0
    for lo, hi in sorted(allowed) + [(end, end)]:
        while at < lo:
            n = min(lo - at, 4 << 20)
            a, b = read(src, at, n), read(dst, at, n)
            if a != b:
                i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                errors.append(f"disc: byte {at + i:#x} changed outside the edited files")
                return errors
            at += n
        at = max(at, hi)
    return errors


def script_errors(old, new, en):
    """Code, ids and headers unchanged, and every message slot points at the start of its own fitted line."""
    a, b = list(srp.unpack(old)), list(srp.unpack(new))
    if [k for k, _ in a] != [k for k, _ in b]:
        return ["script: block list changed"]
    errors = [] if srp.pack(b) == new else ["script: stray bytes between blocks or in the index"]
    for (k, x), (_, y) in zip(a, b):
        if (x.code != y.code or [m for m, _ in x.messages] != [m for m, _ in y.messages]
                or x.raw[:12] != y.raw[:12] or x.raw[0x22:x.code_at] != y.raw[0x22:y.code_at]):
            errors.append(f"script: block {k:#x} code, message ids or header changed")
            continue
        want = {s: extract.JP.encode(fit.final(r, en.get(r["id"], ""))) + b"\0"
                for r in extract.block_rows(k, x) for s in r["slots"]}
        if sorted(want) != list(range(len(y.messages))):
            errors.append(f"script: block {k:#x}: table not fully covered")
            continue
        for s, (_, at) in enumerate(y.messages):
            if (at and y.text[at - 1:at] != b"\0") or y.text[at:at + len(want[s])] != want[s]:
                errors.append(f"script: {k:08x}:{s:04x} does not select its line")
    return errors


def member(peta, pos, size):
    return peta[pos:pos + size] if peta[pos:pos + 4] == b"TIM2" else gppk.decompress(peta, pos)[0]


def picture_errors(peta, boot, new_peta, exe, names, folder):
    """Every inventory picture is in the archive the built index points at; every other entry is as it was."""
    redraw = {int(Path(n).stem, 16): folder / n for n in names if not n.startswith("disc/")}
    errors, seen = [], set()
    for i in range(inject.MEMBERS):
        at = inject.TABLE + i * 8
        (s0, n0), (s1, n1) = struct.unpack_from("<II", boot, at), struct.unpack_from("<II", exe, at)
        pos = s0 * gppk.SECTOR
        if pos not in redraw:
            if (s0, n0) != (s1, n1):
                errors.append(f"peta.ptd: entry {i} changed")
            continue
        seen.add(pos)
        before = member(peta, pos, n0)
        after = member(new_peta, s1 * gppk.SECTOR, n1)
        if after == before or after != tim2.encode(before, redraw[pos]):
            errors.append(f"peta.ptd: {redraw[pos].stem} is not the redraw")
    return errors + [f"peta.ptd: no index entry for {p:x}" for p in sorted(redraw.keys() - seen)]


def decrypt(data):
    with TemporaryDirectory(dir=build.BUILD) as staging:
        signed, plain = Path(staging) / "EBOOT.BIN", Path(staging) / "plain.elf"
        signed.write_bytes(data)
        pyeboot.decrypt(str(signed), str(plain))
        return plain.read_bytes()


def disc_errors(src, dst, log, en):
    names = gfx.inventory()
    xmb = {f"/PSP_GAME/{n.split('/')[1].upper()}": gfx.GFX / "out" / n for n in names if n.startswith("disc/")}
    edited = {build.SCRIPT, build.PICTURES, build.EBOOT, extract.SFO, movie.MOVIE} | xmb.keys()
    errors = image_errors(src, dst, edited)
    before, after = build.reader(src), build.reader(dst)
    boot, sfo, peta = before(extract.BOOT), before(extract.SFO), before(build.PICTURES)
    exe, pictures = decrypt(after(build.EBOOT)), after(build.PICTURES)
    if len(exe) != len(boot):
        errors.append("EBOOT: length changed")
    errors += log_errors("EBOOT", boot, exe, log["EBOOT"])
    errors += log_errors("PARAM.SFO", sfo, after(extract.SFO), log["SFO"])
    errors += log_errors("peta.ptd", peta, pictures, log["peta"])
    # every field with English was written
    for name, rows in (("EBOOT", [r for g in extract.boot_rows(boot).values() for r in g]),
                       ("SFO", [extract.title_row(sfo)])):
        missed = {r["id"] for r in rows if r["id"] in en} - {w[3] for w in log[name]}
        errors += [f"{name}: {i} never written" for i in sorted(missed)]
    errors += picture_errors(peta, boot, pictures, exe, names, build.GFX)
    errors += [f"disc: {p} is not the redraw" for p, f in xmb.items()
               if after(p) != f.read_bytes() or after(p) == before(p)]
    if after(movie.MOVIE) != movie.fresh() or after(movie.MOVIE) == before(movie.MOVIE):
        errors.append("disc: opening movie is not the English one")
    errors += script_errors(before(build.SCRIPT), after(build.SCRIPT), en)
    return errors, exe, after(build.SCRIPT)


def box_check(src, en):
    """boxes.py over the English exactly as built."""
    read = build.reader(src)
    rows = []
    for key, block in srp.unpack(read(build.SCRIPT)):
        options = extract.choices(block)
        for r in extract.block_rows(key, block):
            if extract.initial_status(r) != "data":
                group = "choice" if any(s in options for s in r["slots"]) else r["box"]
                rows.append((r, "dialogue" if group == "debug" else group))
    boot = read(extract.BOOT)
    rows += [(r, r["box"]) for g in extract.boot_rows(boot).values() for r in g
             if extract.initial_status(r) == "todo"]
    title = extract.title_row(read(extract.SFO))
    rows.append((title, "xmb"))
    with TemporaryDirectory(dir=build.BUILD) as staging:
        text = Path(staging) / "text.tsv"
        proofs = marker.export([(r, g, fit.final(r, en.get(r["id"], ""))) for r, g in rows], text)
        run("tools/skill.py", "boxes.py", str(text), str(proofs))


def japanese_check(exe, script):
    """jp_left.py over the decoded script pools (block 0 is the developers' menu) and the executable."""
    with TemporaryDirectory(dir=build.BUILD) as staging:
        pools, plain = Path(staging) / "pools.bin", Path(staging) / "exe.elf"
        pools.write_bytes(b"".join(b.text for k, b in srp.unpack(script) if k))
        plain.write_bytes(exe)
        run("tools/skill.py", "jp_left.py", str(pools), "--sjis")
        run("tools/skill.py", "jp_left.py", str(plain), "--sjis", "--known", "tools/jp_known.txt")


def main():
    open_notes = [n for n in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines() if n.startswith("- [ ]")]
    if open_notes:
        sys.exit(f"docs/polish.md: {len(open_notes)} open")
    run("tools/batches.py", "lint")  # every rule, control codes included
    log = defaultdict(list)
    build.build(False, log)
    en = inject.english()
    with build.ROM.open("rb") as src, ISO.open("rb") as dst:
        errors, exe, script = disc_errors(src, dst, log, en)
        if errors:
            sys.exit("\n".join(errors[:30]))
        box_check(src, en)
    japanese_check(exe, script)
    print("verify: every change accounted for, boxes fit, no Japanese left")


if __name__ == "__main__":
    main()
