"""The three holes the phase 7 review reproduced: a lost redraw, a slot on the wrong line, a stray disc byte."""
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build
import gfx
import inject
import iso9660
import srp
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
