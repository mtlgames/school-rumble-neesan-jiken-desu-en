"""Build and check the phase 5 diagnostic disc, independently of translation progress."""
import argparse
from collections import Counter
import hashlib
import re
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import build
import check_rom
import extract
import font
import gppk
import iso9660
import srp

ISO = build.BUILD / "school-rumble-neesan-jiken-desu_marker.iso"
OUT = build.ROOT / "work/qa/marker"
EBOOT = "/PSP_GAME/SYSDIR/EBOOT.BIN"
CHOICE = re.compile(rb"\x21\x80([\x81-\x84])\xff(..)", re.S)
# Arguments a2 * 2 and a3 to the common prompt constructor at 1736c.
PROMPTS = {
    0x44f94: (28, 1), 0x44fb4: (22, 1),
    0x45028: (36, 3), 0x4508c: (38, 1), 0x450b4: (26, 1),
    0x450d0: (32, 1), 0x450f4: (32, 1), 0x45118: (16, 1),
    0x4512c: (32, 1), 0x45150: (30, 1), 0x45170: (26, 2),
}


def choices(block):
    return {int.from_bytes(m[2], "little"): m[1][0] - 128 for m in CHOICE.finditer(block.code)}


def fill(label, size):
    return (label + " The quick brown fox jumps over the lazy dog. " + "1234567890" * 10)[:size-1] + "X"


def message(row, group):
    key, slot = row["id"].split(":")
    tag = f"[{key[1:]}:{slot[-2:]}]"
    if group == "speaker":
        return "【" + key[1:] + slot[-2:] + "X】"
    if group == "scene_title":
        return fill(tag, 38)
    if group == "choice":
        return "\n".join(fill(tag + str(i), 36) for i in range(row["jp"].count("\n")+1)) + "{K}{L}"
    if row["id"] == "0a101050:0003":
        chars = "".join(map(chr, range(32, 127)))
        return tag + "  " + chars[:32] + "\n" + chars[32:64] + "\n" + chars[64:] + "{K}{L}"
    n = 4 if row["id"] == "0a101050:0001" else row["jp"].count("\n") + 1
    body = "\n".join(fill(tag + str(i), 50) for i in range(n))
    # Keep thought spans and their ordering, even on lines with several triggers.
    parts = re.split(r"(\{[^}]+\})", row["jp"])
    total = sum(map(len, parts[::2]))
    pos = 0
    for i in range(0, len(parts), 2):
        end = pos + len(parts[i])
        parts[i] = body[pos*len(body)//total:end*len(body)//total]
        pos = end
    return "".join(parts)


def encode_marker(s):
    if s.startswith("[a101050:03]"):
        return s[:-6].encode("cp932").replace(b"/", b"//") + b"/K/L"
    return extract.JP.encode(s)


def script(data, report):
    blocks = list(srp.unpack(data))
    longest = (0, 0)
    for key, b in blocks:
        options = choices(b)
        pool = bytearray()
        for r in extract.block_rows(key, b):
            group = r["box"]
            if extract.initial_status(r) == "data":
                raw = extract.JP.encode(r["jp"])
            else:
                for s in r["slots"]:
                    if s in options:
                        if options[s] != r["jp"].count("\n") + 1:
                            raise ValueError(r["id"])
                        group = "choice"
                if group == "debug":
                    group = "dialogue"
                value = message(r, group)
                report.append((r, group, value))
                raw = encode_marker(value)
            for s in r["slots"]:
                b.messages[s] = (b.messages[s][0], len(pool))
            pool.extend(raw + b"\0")
        b.text = bytes(pool)
        longest = max(longest, (b.text_at + len(pool), key))
    print("Largest marker block %d bytes at %08x" % longest)
    return srp.pack(blocks)


def field(row):
    pos = row["offset"]
    group = row["box"]
    n = min(row["max"], {"completion": 28, "unlock": 45, "comment": 32,
                         "music": 34, "drama": 34, "reading": 42, "save_os": 36}.get(group, 42))
    if n <= 4:
        return "[?]" if n == 3 else f"{pos:04x}"[-4:]
    tag = f"[{pos:x}]"
    if group == "completion":
        return "\n".join([fill(tag, n)] * 3)
    if group == "unlock":
        return fill(tag, n-1) + "\n"
    if pos in PROMPTS:
        width, lines = PROMPTS[pos]
        if pos == 0x44f94:
            return fill(tag, width-2) + "%02d"
        length = row["max"] - lines + 1
        return "\n".join(fill(tag, min(width, length - i*width)) for i in range(lines))
    if pos == 0x45cb0:
        return fill(tag, 18)
    if group == "save_os" and pos < 0x45c78 and n == 36 and row["max"] > 150:
        return "\n".join([fill(tag, n)] * 4)
    return fill(tag, n)


def put(data, row, value):
    raw = extract.encode(value, row["encoding"])
    start, size = row["offset"], row["max"] + 1
    if len(raw) >= size:
        raise ValueError(row["id"])
    data[start:start+size] = raw.ljust(size, b"\0")
    if "ptr" in row:
        struct.pack_into("<I", data, row["ptr"]+4, len(raw)+1)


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


def marker():
    check_rom.check()
    build.BUILD.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    with TemporaryDirectory(dir=build.BUILD) as tmp, build.ROM.open("rb") as src:
        stage = Path(tmp)
        files = {p: (lba, size) for p, lba, size, _ in iso9660.listing(src)}

        def read(path):
            lba, size = files[path]
            src.seek(lba * iso9660.SECTOR)
            return src.read(size)

        sr = script(read(build.SCRIPT), report)
        boot = bytearray(read(extract.BOOT))
        for rows in extract.boot_rows(bytes(boot)).values():
            for row in rows:
                if extract.initial_status(row) == "todo":
                    value = field(row)
                    put(boot, row, value)
                    report.append((row, row["box"], value))
        sfo = bytearray(read(extract.SFO))
        row = extract.title_row(sfo)
        put(sfo, row, field(row))
        report.append((row, "xmb", field(row)))
        pictures = read(build.PICTURES)
        fixed, _ = gppk.repack(pictures, font.edits(pictures))
        with (stage / ISO.name).open("w+b") as dst:
            iso9660.rebuild(src, dst, {build.SCRIPT: sr, EBOOT: signed(boot, stage),
                                       extract.SFO: sfo, build.PICTURES: fixed})
        (stage / ISO.name).replace(ISO)
    print(f"{len(report)} markers in {ISO.name}")
    return report


def visible(text):
    return re.sub(r"\{(?:[KLt]|T:[0-9A-F]+)\}", "", text).strip("【】").replace("%02d", "99")


def boxes(row, group):
    """A line may also appear in the history window. Metadata has no game box."""
    if group in ("scene_title", "debug_name", "xmb") or row["id"] == "boot:045c78":
        return ()
    if group in ("dialogue", "speaker"):
        return (group, "log_" + group)
    if group == "save_os" and row["offset"] == 0x45cb0:
        return ("save_label",)
    if group in ("pause", "save_prompt"):
        width, lines = PROMPTS[row["offset"]]
        return (f"prompt_{width}x{lines}",)
    return (group,)


def export(report, path):
    counts = Counter()
    proofs = build.ROOT / "docs/boxes.tsv"
    limits = {}
    for line in proofs.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, wrap, width, shot, note, lines = line.split("\t")
            limits[name] = (int(width), int(lines), wrap)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row, group, value in report:
            for i, box in enumerate(boxes(row, group)):
                width, lines, wrap = limits[box]
                jp, en = visible(row["jp"]), visible(value)
                if group == "unlock":
                    jp, en = jp.rstrip("\n"), en.rstrip("\n")
                if group == "choice" and jp.count("\n") != en.count("\n"):
                    raise ValueError(f"{row['id']} choice count")
                if len(en.split("\n")) > lines:
                    raise ValueError(f"{row['id']} exceeds {lines} lines")
                if wrap == "px" and any(len(s.encode("cp932"))*8 > width for s in en.split("\n")):
                    raise ValueError(f"{row['id']} exceeds {width}px")
                counts[box] += 1
                fields = (row["id"] + ("#2" if i else ""), box, jp, en)
                f.write("\t".join(s.replace("\n", "\\n") for s in fields) + "\n")
    if len(report) != 22716 or counts["choice"] != 279 or counts.keys() != limits.keys():
        raise ValueError(f"marker coverage changed: {counts}")
    print(f"{sum(counts.values())} box placements in {len(counts)} groups", flush=True)
    return proofs


def compare_text():
    """Compare fresh 1x text pixels against the reviewed frames, avoiding the animated cursor."""
    from skill import SCRIPTS
    sys.path.append(SCRIPTS)
    import sheet

    subprocess.run([sys.executable, "-X", "utf8", "tools/debug/measure.py", "text"],
                   cwd=build.ROOT, check=True)
    for name, x, y, w, h in (("ascii", 16, 192, 392, 48), ("dialogue", 16, 160, 400, 96),
                            ("logsquare", 32, 0, 400, 80)):
        def region(folder):
            width, height, bpp, rows = sheet.read_png(folder / (name + ".png"))
            if (width, height) != (480, 272):
                raise ValueError(f"{name}: unexpected frame size")
            return [line[x*bpp:(x+w)*bpp] for line in rows[y:y+h]]

        if region(OUT) != region(build.ROOT / "docs/boxes"):
            raise ValueError(f"{name}: marker frame changed, inspect {OUT}")
    print("Cold boot matched the ASCII, dialogue and backlog samples")


def check(report):
    text = OUT / "text.tsv"
    proofs = export(report, text)
    py = [sys.executable, "-X", "utf8", "tools/skill.py"]
    subprocess.run(py + ["boxes.py", text, proofs], cwd=build.ROOT, check=True)
    compare_text()
    with (OUT / "smoke.log").open("wb") as log:
        subprocess.run(py + ["emu.py", ISO, "--route", "tools/routes/boot.txt", "--smoke",
                             "--out", OUT / "smoke", "--timeout", "3600"],
                       stdout=log, stderr=subprocess.STDOUT, cwd=build.ROOT, check=True)
    with ISO.open("rb") as f:
        print("Smoke passed, marker SHA-1", hashlib.file_digest(f, "sha1").hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "check"])
    args = parser.parse_args()
    report = marker()
    if args.action == "check":
        check(report)
