"""The holes the phase 7 reviews reproduced: a lost redraw, a slot on the wrong line, a stray disc byte, a changed
category byte, a truncated picture length, an unexcused Japanese name."""
import io
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build
import extract
import gfx
import gppk
import inject
import iso9660
import srp
import tim2
import verify


def test_missing_cached_picture_is_redrawn(monkeypatch, tmp_path):
    (tmp_path / "inventory.txt").write_text("cards/a.png\ncards/b.png\n", encoding="utf-8")
    monkeypatch.setattr(gfx, "GFX", tmp_path)
    monkeypatch.setattr(gfx, "groups", lambda: ["cards"])
    monkeypatch.setattr(gfx, "maker", lambda group: lambda rows: [(n, Image.new("RGBA", (1, 1))) for n in "ab"])
    gfx.fresh()
    (tmp_path / "out/cards/b.png").unlink()
    gfx.fresh()
    assert gfx.cached("cards") == {"cards/a.png", "cards/b.png"}
    monkeypatch.setattr(gfx, "maker", lambda group: lambda rows: [("a", Image.new("RGBA", (1, 1)))])
    with pytest.raises(ValueError, match="cards/b.png"):
        gfx.make("cards")


@pytest.mark.skipif(not build.ROM.is_file(), reason="requires the Japanese disc")
def test_misdirected_slot_is_caught():
    with build.ROM.open("rb") as src:
        entry = next(e for e in srp.unpack(build.reader(src)(build.SCRIPT)) if e[0] == 0x0a101050)
    old = srp.pack([entry])
    good = inject.script(old, {})
    assert verify.script_errors(old, good, {}) == []
    (key, block), = srp.unpack(good)
    block.messages[1] = (block.messages[1][0], block.messages[0][1])
    assert verify.script_errors(old, srp.pack([(key, block)]), {}) == [
        "script: 0a101050:0001 does not select its line"]


@pytest.mark.skipif(not build.ROM.is_file(), reason="requires the Japanese disc")
def test_changed_category_byte_is_caught():
    with build.ROM.open("rb") as src:
        boot = build.reader(src)(extract.BOOT)
    rows = [r for g in extract.boot_rows(boot).values() for r in g]
    en = {r["id"]: "A" for r in rows if r["id"] in ("boot:04e99a", "boot:04e9bc")}
    good = inject.fields(boot, rows, en)
    assert len(en) == 2 and verify.field_errors("EBOOT", boot, good, rows, en) == []
    good[0x4E9FD] ^= 1
    assert verify.field_errors("EBOOT", boot, good, rows, en)


def test_truncated_picture_length_is_caught(monkeypatch, tmp_path):
    old, new = b"old!" * 100, b"new!" * 100
    peta = gppk.compress(old)
    built = gppk.compress(new)
    peta, built = peta.ljust(2048, b"\0"), built.ljust(2048, b"\0")
    monkeypatch.setattr(inject, "TABLE", 0)
    monkeypatch.setattr(inject, "MEMBERS", 1)
    monkeypatch.setattr(tim2, "encode", lambda raw, path: new)
    boot = struct.pack("<II", 0, len(gppk.compress(old)))
    for size, ok in ((len(gppk.compress(new)), True), (1, False), (4096, False)):
        errors, _ = verify.picture_errors(peta, boot, built, struct.pack("<II", 0, size), ["cards/0.png"], tmp_path)
        assert (errors == []) is ok


def test_japanese_name_needs_english_whatever_its_status():
    row = dict(id="0a101050:0000", box="speaker", jp="【天満】", status="keep")
    assert verify.required_rows([(row, "speaker")], {})[1]
    assert verify.required_rows([(row, "speaker")], {row["id"]: "Tenma"})[1] == []


@pytest.mark.parametrize("at", [0, 18 * 2048 + 2048 + 5])
def test_stray_disc_byte_is_caught(monkeypatch, at):
    original = bytes(18 * 2048) + b"abc" + bytes(2045) + b"z" * 2048
    record = 17 * 2048

    def listing(f):
        f.seek(record + 2)
        field = f.read(16)
        lba, size = (int.from_bytes(field[:4], "little"), int.from_bytes(field[8:12], "little")) if any(field) else (18, 3)
        return [("/test", lba, size, record)]

    monkeypatch.setattr(iso9660, "listing", listing)
    for data in (b"x", b"w" * 2049):  # in place, then appended
        out = io.BytesIO()
        iso9660.rebuild(io.BytesIO(original), out, {"/test": data})
        assert verify.image_errors(io.BytesIO(original), out, {"/test"}) == []
        image = bytearray(out.getvalue())
        image[at] ^= 1
        assert verify.image_errors(io.BytesIO(original), io.BytesIO(image), {"/test"})
