"""Put the English from script/ and the redrawn pictures from gfx/out/ into the game's files (called by build.py)."""
import json
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import extract
import fit
import font
import gppk
import srp
import tim2

# BOOT.BIN: (u32 sector, u32 byte size) of every member of peta.ptd, in order
TABLE, MEMBERS = 0x578b4, 1105
# Plain PNG copies of the XMB art in peta.ptd: the game writes them into every save as its icon and background
SAVE_ART = {"disc/icon0.png": 0x84b0800, "disc/pic1.png": 0x84b4000}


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


def put(data, row, value):
    raw = extract.encode(value, row["encoding"])
    start, size = row["offset"], row["max"] + 1
    if len(raw) >= size:
        raise ValueError(row["id"])
    data[start:start + size] = raw.ljust(size, b"\0")
    if "ptr" in row:
        struct.pack_into("<I", data, row["ptr"] + 4, len(raw) + 1)


def fields(data, rows, en):
    out = bytearray(data)
    for row in rows:
        if row["id"] in en:
            put(out, row, fit.final(row, en[row["id"]]))
    return out


def pictures(peta, boot, folder, names):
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
    for path in [*files, None]:         # None: the vertical font
        pos = int(path.stem, 16) if path else font.VERTICAL
        if not path:
            raw, end = gppk.decompress(peta, pos, layout=(layout := []))
            new = font.sideways(raw, gppk.decompress(peta, font.LATIN)[0])
            packed = gppk.compress(new, layout=gppk.relayout(layout, raw, new))
            if gppk.decompress(packed) != (new, len(packed)):
                raise ValueError("the vertical font did not roundtrip")
        elif peta[pos:pos + 4] == b"TIM2" and pos in index:  # a few are stored unpacked: same size, same place
            end = pos + index[pos][0][1]
            packed = tim2.encode(peta[pos:end], path)
        else:
            raw, end = gppk.decompress(peta, pos)
            new = tim2.encode(raw, path)
            packed = gppk.compress(new)
            if gppk.decompress(packed) != (new, len(packed)):
                raise ValueError(f"{path}: did not roundtrip")
        if pos not in index or any(size != end - pos for _, size in index[pos]):
            raise ValueError(f"{path or 'font'}: no index entry of {end - pos} bytes at {pos:#x}")
        slot = end - pos + (-(end - pos) % gppk.SECTOR)
        to = pos
        if len(packed) > slot:
            to, moved = len(out), moved + 1
            slot = len(packed) + (-len(packed) % gppk.SECTOR)
        out[to:to + slot] = packed.ljust(slot, b"\0")
        for at, _ in index[pos]:
            struct.pack_into("<II", boot, at, to // gppk.SECTOR, len(packed))
    for name, pos in SAVE_ART.items():
        if name in names:
            png, (at, size) = (Path(folder) / name).read_bytes(), index[pos][0]
            slot = size + (-size % gppk.SECTOR)
            if len(png) > slot or len(index[pos]) != 1:
                raise ValueError(f"{name}: {len(png)} bytes do not fit the {slot} of the save picture at {pos:#x}")
            out[pos:pos + slot] = png.ljust(slot, b"\0")
            struct.pack_into("<I", boot, at + 4, len(png))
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
