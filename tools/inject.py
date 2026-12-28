"""Put the English from script/ and the redrawn pictures from gfx/out/ into the game's files (called by build.py)."""
import json
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import extract
import fit
import gppk
import srp
import tim2

# BOOT.BIN: (u32 sector, u32 byte size) of every member of peta.ptd, in order
TABLE, MEMBERS = 0x578b4, 1105


def english(lang="en"):
    """{row id: translator-form English} of everything translated so far."""
    with ThreadPoolExecutor(16) as pool:
        texts = pool.map(lambda p: p.read_text(encoding="utf-8"), sorted(extract.SCRIPT_DIR.rglob("*.json")))
        return {r["id"]: r[lang] for t in texts for r in json.loads(t) if r[lang]}


def script(data, en):
    blocks = list(srp.unpack(data))
    for key, b in blocks:
        pool = bytearray()
        for r in extract.block_rows(key, b):
            at = len(pool)
            if at > 0xffff:
                raise ValueError(f"{key:#x}: text pool over 64 KiB")
            for s in r["slots"]:
                b.messages[s] = (b.messages[s][0], at)
            pool.extend(extract.JP.encode(fit.final(r, en.get(r["id"], ""))) + b"\0")
        b.text = bytes(pool)
    return srp.pack(blocks)


def write(data, at, new, by, log):
    """Every edit goes through here, so verify.py can check the writes (romdiff's format)."""
    if log is not None:  # past the original's end, romdiff reads 0xFF
        log.append((at, bytes(data[at:at + len(new)]).ljust(len(new), b"\xff"), bytes(new), by))
    data[at:at + len(new)] = new


def put(data, row, value, log=None):
    raw = extract.encode(value, row["encoding"])
    start, size = row["offset"], row["max"] + 1
    if len(raw) >= size:
        raise ValueError(row["id"])
    write(data, start, raw.ljust(size, b"\0"), row["id"], log)
    if "ptr" in row:
        write(data, row["ptr"] + 4, struct.pack("<I", len(raw) + 1), row["id"] + " length", log)


def fields(data, rows, en, log=None):
    out = bytearray(data)
    for row in rows:
        if row["id"] in en:
            put(out, row, fit.final(row, en[row["id"]]), log)
    return out


def pictures(peta, boot, folder, names, log=None, boot_log=None):
    """Replace every folder/<group>/<peta offset>.png of names (the inventory). A member too big for its sectors moves to the end of the archive;
    boot (a bytearray) gets the new positions and sizes. The group "disc" holds XMB art, not archive members."""
    index = {}
    for i in range(MEMBERS):
        sector, size = struct.unpack_from("<II", boot, TABLE + i*8)
        index.setdefault(sector * gppk.SECTOR, []).append((TABLE + i*8, size))
    out = bytearray(peta)
    files = sorted(Path(folder) / n for n in names if not n.startswith("disc/"))  # a missing file raises below
    if len({p.stem for p in files}) != len(files):
        raise ValueError("two groups redraw the same picture")
    moved = 0
    for path in files:
        pos = int(path.stem, 16)
        if peta[pos:pos + 4] == b"TIM2" and pos in index:  # a few are stored unpacked: same size, same place
            end = pos + index[pos][0][1]
            packed = tim2.encode(peta[pos:end], path)
        else:
            raw, end = gppk.decompress(peta, pos)
            new = tim2.encode(raw, path)
            packed = gppk.compress(new)
            if gppk.decompress(packed) != (new, len(packed)):
                raise ValueError(f"{path}: did not roundtrip")
        if pos not in index or any(size != end - pos for _, size in index[pos]):
            raise ValueError(f"{path}: no index entry of {end - pos} bytes at {pos:#x}")
        slot = end - pos + (-(end - pos) % gppk.SECTOR)
        to = pos
        if len(packed) > slot:
            to, moved = len(out), moved + 1
            slot = len(packed) + (-len(packed) % gppk.SECTOR)
        write(out, to, packed.ljust(slot, b"\0"), path.stem, log)
        for at, _ in index[pos]:
            write(boot, at, struct.pack("<II", to // gppk.SECTOR, len(packed)), f"index of {path.stem}", boot_log)
    print(f"{len(files)} pictures replaced, {moved} of them moved to the end of peta.ptd", flush=True)
    return bytes(out)


def signed(boot, stage):
    import pyeboot
    original = stage / "edited.elf"
    output = stage / "EBOOT.BIN"
    verified = stage / "verified.elf"
    original.write_bytes(boot)
    pyeboot.sign(str(original), str(output), "1")
    pyeboot.decrypt(str(output), str(verified))
    if verified.read_bytes() != boot:
        raise ValueError("EBOOT roundtrip failed")
    return output.read_bytes()
