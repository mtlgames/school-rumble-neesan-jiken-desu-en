"""Phase 7 check: polish list ticked, lint, a fresh build, and the built disc audited against the original: each
edited file equals the original plus only its English fields and redraws, every script slot selects its own line,
every original Japanese row has English, the English fits its boxes and no Japanese is left.

    python -X utf8 tools/verify.py
"""
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pyeboot

import batches
import build
import extract
import fit
import font
import gfx
import gppk
import inject
import iso9660
import marker
import movie
import srp
import tim2

ROOT = build.ROOT
ISO = ROOT / "build/school-rumble-neesan-jiken-desu_en.iso"
S = iso9660.SECTOR


def run(*args):
    subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT, check=True)


def diff_errors(name, want, got):
    if want == got:
        return []
    at = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), min(len(want), len(got)))
    return [f"{name}: unexpected byte at {at:#x} (size {len(got)}, expected {len(want)})"]


def field_errors(name, old, new, rows, en, index=()):
    """new is old with only these rows' padded English (and SFO length) written, plus the given 8-byte picture index
    entries, which picture_errors checks. Built from the original rows, never from what the injector wrote."""
    want = bytearray(old)
    for r in rows:
        if r["id"] in en:
            raw, size = extract.encode(fit.final(r, en[r["id"]]), r["encoding"]), r["max"] + 1
            want[r["offset"]:r["offset"] + size] = raw.ljust(size, b"\0")
            if "ptr" in r:
                struct.pack_into("<I", want, r["ptr"] + 4, len(raw) + 1)
    for at in index:
        want[at:at + 8] = new[at:at + 8]
    return diff_errors(name, want, new)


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
        rows = extract.block_rows(k, x)
        want = {s: extract.JP.encode(fit.final(r, en.get(r["id"], ""))) + b"\0" for r in rows for s in r["slots"]}
        if sorted(want) != list(range(len(y.messages))):
            errors.append(f"script: block {k:#x}: table not fully covered")
            continue
        if y.text != b"".join(want[r["slots"][0]] for r in rows):
            errors.append(f"script: block {k:#x}: text pool is not exactly its lines")
        for s, (_, at) in enumerate(y.messages):
            if (at and y.text[at - 1:at] != b"\0") or y.text[at:at + len(want[s])] != want[s]:
                errors.append(f"script: {k:08x}:{s:04x} does not select its line")
    return errors


def member(peta, pos, size):
    """The picture held in exactly the indexed extent, else None."""
    data = peta[pos:pos + size]
    if len(data) != size:
        return None
    if data[:4] == b"TIM2":
        return data
    try:
        raw, used = gppk.decompress(data)
    except (AssertionError, IndexError, ValueError, struct.error):
        return None
    return raw if used == size else None


def sectors(n):
    return n + (-n % gppk.SECTOR)


def picture_errors(peta, boot, new_peta, exe, names, folder):
    """Every inventory picture is in the archive the built index points at, every other entry is as it was, and the
    archive holds nothing else new. Returns (errors, offsets of the index entries allowed to change)."""
    redraw = {int(Path(n).stem, 16): folder / n for n in names if not n.startswith("disc/")}
    redraw |= {pos: folder / n for n, pos in inject.SAVE_ART.items() if n in names}
    if len(peta) > font.VERTICAL:
        redraw[font.VERTICAL] = Path("the vertical font")
        latin = gppk.decompress(peta, font.LATIN)[0]
    errors, changed, moves = [], [], {}
    for i in range(inject.MEMBERS):
        at = inject.TABLE + i * 8
        (s0, n0), (s1, n1) = struct.unpack_from("<II", boot, at), struct.unpack_from("<II", exe, at)
        pos, to = s0 * gppk.SECTOR, s1 * gppk.SECTOR
        if to + n1 > len(new_peta):
            errors.append(f"peta.ptd: entry {i} runs past the end of the archive")
        elif pos not in redraw:
            if (s0, n0) != (s1, n1):
                errors.append(f"peta.ptd: entry {i} changed")
        else:
            changed.append(at)
            if moves.setdefault(pos, (to, n0, n1)) != (to, n0, n1):
                errors.append(f"peta.ptd: entry {i} disagrees with its alias")
            if pos in inject.SAVE_ART.values():
                before, after, new = peta[pos:pos + n0], new_peta[to:to + n1], redraw[pos].read_bytes()
            else:
                before, after = member(peta, pos, n0), member(new_peta, to, n1)
                new = after and (font.sideways(before, latin) if pos == font.VERTICAL
                                 else tim2.encode(before, redraw[pos]))
            if not after or after == before or after != new:
                errors.append(f"peta.ptd: {redraw[pos].stem} (entry {i}) is not the redraw")
    errors += [f"peta.ptd: no index entry for {p:x}" for p in sorted(redraw.keys() - moves.keys())]
    want = bytearray(peta)
    for pos, (to, n0, n1) in sorted(moves.items(), key=lambda m: m[1]):
        slot = sectors(n0)
        if to != pos:
            slot = sectors(n1)
            if to != len(want):
                errors.append(f"peta.ptd: {pos:x} moved to {to:#x}, expected {len(want):#x}")
        elif n1 > slot:
            errors.append(f"peta.ptd: {pos:x} overruns its sectors")
        want[to:to + slot] = new_peta[to:to + n1].ljust(slot, b"\0")
    return errors + diff_errors("peta.ptd", want, new_peta), changed


def decrypt(data):
    with TemporaryDirectory(dir=build.BUILD) as staging:
        signed, plain = Path(staging) / "EBOOT.BIN", Path(staging) / "plain.elf"
        signed.write_bytes(data)
        pyeboot.decrypt(str(signed), str(plain))
        return plain.read_bytes()


def disc_errors(src, dst, en):
    names = gfx.inventory()
    xmb = {f"/PSP_GAME/{n.split('/')[1].upper()}": gfx.GFX / "out" / n for n in names if n.startswith("disc/")}
    edited = {build.SCRIPT, build.PICTURES, build.EBOOT, extract.SFO, movie.MOVIE} | xmb.keys()
    errors = image_errors(src, dst, edited)
    before, after = build.reader(src), build.reader(dst)
    boot, sfo, peta = before(extract.BOOT), before(extract.SFO), before(build.PICTURES)
    exe, pictures = decrypt(after(build.EBOOT)), after(build.PICTURES)
    picture, index = picture_errors(peta, boot, pictures, exe, names, build.GFX)
    errors += picture
    errors += field_errors("EBOOT", boot, exe, [r for g in extract.boot_rows(boot).values() for r in g], en, index)
    errors += field_errors("PARAM.SFO", sfo, after(extract.SFO), [extract.title_row(sfo)], en)
    errors += [f"disc: {p} is not the redraw" for p, f in xmb.items()
               if after(p) != f.read_bytes() or after(p) == before(p)]
    if after(movie.MOVIE) != movie.fresh() or after(movie.MOVIE) == before(movie.MOVIE):
        errors.append("disc: opening movie is not the English one")
    errors += script_errors(before(build.SCRIPT), after(build.SCRIPT), en)
    return errors, exe, after(build.SCRIPT)


def original_rows(src):
    """(row, box group) of every text row of the original disc, classified from the disc, not from script/."""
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
    rows.append((extract.title_row(read(extract.SFO)), "xmb"))
    return rows


def required_rows(rows, en):
    """Rows that must have English: originally Japanese, seen by players, not excepted in script/keep_jp.txt.
    Returns them with an error for each one that has none; a row's editable status has no say."""
    path = extract.SCRIPT_DIR / "keep_jp.txt"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    keep = {line.split()[0] for line in lines if line.strip()}
    need = [r for r, _ in rows
            if extract.initial_status(r) == "todo" and r["box"] not in batches.UNSEEN and r["id"] not in keep]
    return need, [f"{r['id']}: no English for {r['jp']!r}" for r in need if not en.get(r["id"])]


def box_check(rows, en):
    """boxes.py over the English exactly as built."""
    with TemporaryDirectory(dir=build.BUILD) as staging:
        text = Path(staging) / "text.tsv"
        proofs = marker.export([(r, g, fit.final(r, en.get(r["id"], ""))) for r, g in rows], text)
        run("tools/skill.py", "boxes.py", str(text), str(proofs))


def japanese_check(exe, script, need):
    """jp_left.py over the decoded script pools (block 0 is the developers' menu), the executable's text fields
    (both down to two-kanji names) and the whole executable."""
    strong = ["--sjis", "--kanji-runs", "--min", "2"]
    with TemporaryDirectory(dir=build.BUILD) as staging:
        pools, fields, plain = (Path(staging) / n for n in ("pools.bin", "fields.bin", "exe.elf"))
        pools.write_bytes(b"".join(b.text for k, b in srp.unpack(script) if k))
        fields.write_bytes(b"\0".join(exe[r["offset"]:r["offset"] + r["max"] + 1]
                                      for r in need if r["id"].startswith("boot:")))
        plain.write_bytes(exe)
        run("tools/skill.py", "jp_left.py", str(pools), *strong)
        run("tools/skill.py", "jp_left.py", str(fields), *strong)
        run("tools/skill.py", "jp_left.py", str(plain), "--sjis", "--known", "tools/jp_known.txt")


def main():
    open_notes = [n for n in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines() if n.startswith("- [ ]")]
    if open_notes:
        sys.exit(f"docs/polish.md: {len(open_notes)} open")
    run("tools/batches.py", "lint")  # every rule, control codes included
    build.build(False)
    en = inject.english()
    with build.ROM.open("rb") as src, ISO.open("rb") as dst:
        rows = original_rows(src)
        need, missing = required_rows(rows, en)
        errors, exe, script = disc_errors(src, dst, en)
        if errors or missing:
            sys.exit("\n".join((errors + missing)[:30]))
    box_check(rows, en)
    japanese_check(exe, script, need)
    print("verify: every change accounted for, boxes fit, no Japanese left")


if __name__ == "__main__":
    main()
