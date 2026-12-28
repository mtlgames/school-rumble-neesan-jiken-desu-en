"""Dump text from the verified Japanese ISO, or check the committed sources against it.

    python -X utf8 tools/extract.py dump   # creates missing files only
    python -X utf8 tools/extract.py check
"""
import argparse
from collections import defaultdict
import json
import re
import struct

import build
import check_rom
from elfdis import Elf
import iso9660
import srp
from tbl import Table

SCRIPT_DIR = build.ROOT / "script"
BOOT = "/PSP_GAME/SYSDIR/BOOT.BIN"
SFO = "/PSP_GAME/PARAM.SFO"


def cp932_table():
    # Keep the two-byte command keys ahead of ordinary '/' in the longest-match codec.
    codes = ["2F4B={K}", "2F4C={L}", "2F54={T:4}", "2F74={t}", "2F43={C:1}",
             "2F56={V:2}", "2F57={W:4}", "2F2F={slash}"]
    table = Table(codes)
    for lead in [None, *range(0x81, 0xa0), *range(0xe0, 0xfd)]:
        for trail in range(256):
            key = bytes([trail]) if lead is None else bytes([lead, trail])
            try:
                char = key.decode("cp932")
            except UnicodeDecodeError:
                continue
            if char == "\n" or char.isprintable() or char == "\u3000":
                table.dec[key] = char
                table.enc[char] = char.encode("cp932")
    return table


JP = cp932_table()


def decode(raw, encoding):
    if encoding == "utf-8":
        return raw.decode(encoding)
    text, used = JP.decode(raw, length=len(raw))
    if used != len(raw) or "/" in text:
        raise ValueError(f"truncated or unknown command in {raw!r}")
    return text


def encode(text, encoding):
    return text.encode(encoding) if encoding == "utf-8" else JP.encode(text)


CHOICE = re.compile(rb"\x21\x80([\x81-\x84])\xff(..)", re.S)


def choices(block):
    """{message slot: option count} from the bytecode's option-list opcode."""
    return {int.from_bytes(m[2], "little"): m[1][0] - 128 for m in CHOICE.finditer(block.code)}


def block_rows(key, block):
    """One row per physical string. Keep all message slots, including (0,0) holes."""
    options = choices(block)
    slots = defaultdict(list)
    for index, (msg, offset) in enumerate(block.messages):
        if msg != index and (msg, offset) != (0, 0):
            raise ValueError(f"unexpected message id {msg} at {key:#x}:{index}")
        slots[offset].append(index)

    pool = bytearray()
    rows = []
    for offset, aliases in sorted(slots.items()):
        if offset != len(pool):
            raise ValueError(f"{key:#x}: gap or interior pointer at {offset:#x}")
        end = block.text.index(0, offset)
        text = decode(block.text[offset:end], "cp932")
        pool.extend(JP.encode(text) + b"\0")
        if text.startswith("【") and text.endswith("】"):
            box = "speaker"
        elif key == 0:
            box = "debug"
        elif any(s in options for s in aliases):
            box = "choice"
        elif "{K}" not in text:
            box = "scene_title"
        else:
            box = "dialogue"
        rows.append(dict(id=f"{key:08x}:{aliases[0]:04x}", slots=aliases, offset=offset,
                         jp=text, box=box))
    if pool != block.text or len(pool) != block.text_size:
        raise ValueError(f"{key:#x}: incomplete or changed text pool")
    block.text = bytes(pool)
    return rows


# BOOT.BIN file offsets, exclusive ends. The pointer tables, the save ID and
# compiler jump tables between these ranges must never become text slots.
# Strings in these banks are individually padded to multiples of four bytes.
BANKS = [
    ("music", 0x438bc, 0x43a70, 23),
    ("locked", 0x43acc, 0x43ad0, 1),
    ("drama", 0x44ab8, 0x44b10, 5),
    ("unlock", 0x44b7c, 0x44cd0, 9),
    ("pause", 0x44f94, 0x44fcc, 2),
    ("save_prompt", 0x45028, 0x451a4, 9),
    ("save_slot", 0x45754, 0x457b0, 2),
    ("save_os", 0x45958, 0x45cc4, 9),
    ("log_format", 0x4608c, 0x460a8, 2),
]


def boot_slots(data):
    for box, start, stop, count in BANKS:
        pos = start
        for _ in range(count):
            end = (data.index(0, pos, stop) + 4) & ~3
            yield box, pos, end, pos
            pos = end
        if pos != stop:
            raise ValueError(f"{box}: uncovered bytes at {pos:#x}")
    for pos in range(0x43b84, 0x44a84, 128):
        yield "completion", pos, pos + 128, 0x43b84
    for pos in range(0x4650c, 0x4653e, 5):
        yield "debug_name", pos, pos + 5, 0x4650c
    for pos in range(0x4e934, 0x578a4, 102):
        yield "comment", pos, pos + 34, 0x4e934
        yield "reading", pos + 34, pos + 99, 0x4e934
        # +99 is a category byte, +100 a two-byte link, not text.


def boot_rows(data):
    elf = Elf(data=data)
    refs = defaultdict(list)
    for site, target in elf.refs.items():
        refs[target].append(site)
    # lw at 1ba38 reuses the lui at 1ba30 for the first word of the save label.
    if 0x1ba38 not in elf.low_only or elf.word(0x1ba38) != 0x8c655c30:
        raise ValueError("unexpected save-label load")
    refs[elf.vaddr(0x45cb0)].append(0x1ba38)
    groups = defaultdict(list)
    covered = bytearray(len(data))
    for box, start, stop, base in sorted(boot_slots(data), key=lambda row: row[1]):
        addr = elf.vaddr(base)
        sites = sorted(refs[addr])
        if not sites or any(covered[start:stop]):
            raise ValueError(f"missing reference or overlapping slot at {start:#x}")
        va = elf.vaddr(start)
        if any(t in refs for t in range(va + (start == base), va + stop - start)):
            raise ValueError(f"interior reference at {start:#x}")
        raw = data[start:stop]
        encoding = "utf-8" if box == "save_os" else "cp932"
        text = decode(raw[:raw.index(0)], encoding)
        if not text or encode(text, encoding).ljust(len(raw), b"\0") != raw:
            raise ValueError(f"changed text or nonzero padding at {start:#x}")
        covered[start:stop] = b"\1" * len(raw)
        group = "comment" if box == "reading" else box
        groups[group].append(dict(id=f"boot:{start:06x}", offset=start, base=base, refs=sites,
                                  encoding=encoding, max=len(raw) - 1, jp=text, box=box))

    # Look across field boundaries too, including unaligned names with no private pointer.
    for section in [".rodata", ".data"]:
        start, size = elf.sec[section][4:6]
        for hit in JAPANESE.finditer(data, start, start + size):
            if not all(covered[hit.start():hit.end()]):
                raise ValueError(f"unaccounted Japanese in {section} at {hit.start():#x}")
    fields = sum(map(len, groups.values()))
    size = sum(covered)
    if (fields, size) != (822, 41830):
        raise ValueError(f"incomplete BOOT.BIN coverage: {fields} fields, {size} bytes")
    print(f"BOOT.BIN: {fields} fields, {size:,} bytes including padding")
    return groups


NAMES = "天満 播磨 愛理 美琴 八雲 花井 烏丸 今鳥 一条 サラ".split()
JAPANESE = re.compile(rb"(?:\x82[\x9f-\xf1]|\x83[\x40-\x7e\x80-\x96]|\x81[\x40-\x49\x63\x75\x76]){2,}"
                      rb"|(?:\xe3[\x81-\x83][\x80-\xbf]){2,}|"
                      + b"|".join(re.escape(name.encode(enc)) for name in NAMES for enc in ("cp932", "utf-8")))


def title_row(data):
    magic, _, keys, values, count = struct.unpack_from("<4s4I", data)
    if magic != b"\0PSF":
        raise ValueError("invalid PARAM.SFO")
    for index in range(count):
        entry = 20 + index * 16
        key, kind, size, capacity, offset = struct.unpack_from("<HHIII", data, entry)
        if data[keys + key:data.index(0, keys + key)] != b"TITLE":
            continue
        start = values + offset
        raw = data[start:start + capacity]
        title = raw[:size - 1].decode("utf-8")
        if (kind != 0x204 or len(raw) != capacity or not 0 < size <= capacity
                or title.encode("utf-8").ljust(capacity, b"\0") != raw):
            raise ValueError("unexpected SFO title field")
        return dict(id=f"sfo:{start:06x}", offset=start, ptr=entry, encoding="utf-8",
                    max=capacity - 1, jp=title, box="xmb")
    raise ValueError("missing SFO TITLE")


def sources():
    check_rom.check()
    with build.ROM.open("rb") as src:
        files = {name: (lba, size) for name, lba, size, _ in iso9660.listing(src)}

        def read(name):
            lba, size = files[name]
            src.seek(lba * iso9660.SECTOR)
            return src.read(size)

        script = read(build.SCRIPT)
        blocks = list(srp.unpack(script))
        result = {f"srp/{key:08x}.json": block_rows(key, b) for key, b in blocks}
        totals = (len(result), sum(b.count for _, b in blocks), sum(map(len, result.values())),
                  sum(b.text_size for _, b in blocks))
        if totals != (1110, 35983, 22238, 910279) or srp.pack(blocks) != script:
            raise ValueError(f"script coverage or roundtrip mismatch: {totals}")
        print("SRP: {:,} blocks, {:,} table entries, {:,} strings, {:,} bytes".format(*totals))
        for group, rows in boot_rows(read(BOOT)).items():
            result[f"boot/{group}.json"] = rows
        result["xmb.json"] = [title_row(read(SFO))]
    return result


def initial_status(row):
    if not re.sub(r"\{\w+(?::[0-9A-F]+)?\}", "", row["jp"]).strip():
        return "data"
    if row["box"] in ("save_slot", "log_format"):
        return "keep"
    if row["box"] in ("music", "drama") and row["jp"].isascii():
        return "keep"
    return "todo"


def dump(root, files, lang):
    count = 0
    for name, rows in files.items():
        path = root / name
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        out = [dict(row, **{lang: ""}, status=initial_status(row), notes="") for row in rows]
        with path.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1, ensure_ascii=False)
            f.write("\n")
        count += 1
    print(f"Created {count} files, preserved {len(files) - count}")


def check(root, files, lang):
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*.json")}
    if actual != files.keys():
        raise ValueError(f"unexpected or missing script files: {sorted(actual ^ files.keys())[:5]}")
    for name, expected in files.items():
        rows = json.loads((root / name).read_text(encoding="utf-8"))
        if not isinstance(rows, list) or len(rows) != len(expected):
            raise ValueError(f"{name}: wrong row count")
        for row, original in zip(rows, expected):
            for field, value in original.items():
                if row.get(field) != value:
                    raise ValueError(f"{name}: {original['id']} changed {field}")
            if not all(isinstance(row.get(key), str) for key in (lang, "status", "notes")):
                raise ValueError(f"{name}: missing translation fields at {original['id']}")
            if initial_status(original) == "data" and (row["status"] != "data" or row[lang]):
                raise ValueError(f"{name}: edited non-text at {original['id']}")
    print(f"Verified {sum(map(len, files.values())):,} original rows in {len(files):,} files including XMB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["dump", "check"])
    parser.add_argument("--lang", default="en")
    args = parser.parse_args()
    if not re.fullmatch("[a-z]{2,3}", args.lang) or args.lang in ("id", "jp", "box", "max", "ptr"):
        parser.error("--lang must be a two- or three-letter target language field")
    files = sources()
    if args.action == "dump":
        dump(SCRIPT_DIR, files, args.lang)
    check(SCRIPT_DIR, files, args.lang)
