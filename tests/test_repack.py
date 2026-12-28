"""Exercise changes which an unedited identity build can't cover."""
import io
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build
import font
import gppk
import iso9660
import srp


@pytest.mark.parametrize("length", [0, 1, 64, 65, 4160, 4161])
def test_literals(length):
    data = bytes(i % 251 for i in range(length))
    encoded = gppk.compress(data)
    assert gppk.decompress(encoded) == (data, len(encoded))
    if length:
        assert len(encoded) == 16 + length + (1 if length <= 64 else 2 if length <= 4160 else 3)


@pytest.mark.parametrize("width", [1, 2, 4, 64])
@pytest.mark.parametrize("count", [64, 65, 256, 257, 16448, 16449])
def test_patterns(width, count):
    data = bytes(range(width)) * count
    encoded = gppk.compress(data)
    assert gppk.decompress(encoded) == (data, len(encoded))
    assert len(encoded) < len(data)


def test_vertical_font_gets_plain_marks_and_keeps_its_other_runs():
    with build.ROM.open("rb") as src:
        peta = build.reader(src)(build.PICTURES)
    raw, end = gppk.decompress(peta, font.VERTICAL, layout=(layout := []))
    latin = gppk.decompress(peta, font.LATIN)[0]
    new = font.sideways(raw, latin)
    packed = gppk.compress(new, layout=gppk.relayout(layout, raw, new))
    assert gppk.decompress(packed) == (new, len(packed))
    pixels, = struct.unpack_from("<I", raw, 20)
    changed = {(i - pixels) // 128 for i, (a, b) in enumerate(zip(raw, new)) if a != b}
    assert changed == set(b"!?") and len(new) == len(raw)
    old = peta[font.VERTICAL:end]
    assert packed[16:1900] == old[16:1900] and packed[-85000:] == old[-85000:]


def test_packed_edit_preserves_neighbors():
    slot = gppk.compress(b"abc" * 100).ljust(2048, b"\0")
    other = b"TIM2".ljust(2048, b"\x55")
    data = slot + other + slot
    changed, members = gppk.repack(data, {0: b"xyz" * 200})
    assert members == 2
    assert gppk.decompress(changed)[0] == b"xyz" * 200
    assert changed[2048:] == data[2048:]
    with pytest.raises(ValueError, match="exceeds its slot"):
        gppk.repack(data, {0: bytes(range(256)) * 10})
    with pytest.raises(ValueError, match="no packed member"):
        gppk.repack(data, {2048: b"x"})


@pytest.mark.skipif(not build.ROM.is_file(), reason="requires the Japanese disc")
def test_larger_pool_moves_next_block():
    with build.ROM.open("rb") as src:
        _, lba, size, _ = next(row for row in iso9660.listing(src) if row[0] == build.SCRIPT)
        src.seek(lba * 2048)
        entries = list(srp.unpack(src.read(size)))[:2]
    first, second = (block for _, block in entries)
    offset = len(first.text)
    first.text += b"a" * 2047 + b"\0"
    first.messages.extend([(0xfffe, offset), (0xffff, offset)])
    (key, edited), (_, moved) = srp.unpack(srp.pack(entries))
    assert key == 0
    assert edited.text == first.text
    assert edited.messages == first.messages
    assert moved.pos > second.pos
    assert moved.raw == second.raw
    first.text = bytes(65536)
    with pytest.raises(ValueError, match="65535"):
        srp.pack(entries)


def test_iso_relocation_and_padding(monkeypatch):
    # One directory record in sector 17. Sector 19 is unrelated data.
    original = bytes(18 * 2048) + b"abc" + bytes(2045) + b"z" * 2048
    record = 17 * 2048
    monkeypatch.setattr(iso9660, "listing", lambda f: [("/test", 18, 3, record)])
    for data, lba in [(b"x", 18), (b"y" * 2048, 18), (b"w" * 2049, 20)]:
        out = io.BytesIO()
        iso9660.rebuild(io.BytesIO(original), out, {"/test": data})
        image = out.getvalue()
        assert image[record + 2:record + 18] == iso9660.both(lba) + iso9660.both(len(data))
        assert image[lba * 2048:][:len(data)] == data
        assert image[19 * 2048:20 * 2048] == b"z" * 2048
        assert len(image) == (20 if lba == 18 else 22) * 2048
        if len(data) == 1:
            assert image[18 * 2048 + 1:19 * 2048] == bytes(2047)


@pytest.mark.parametrize("bad", [b"axc", b"ab", b"abcd"])
def test_compare_detects_corruption_and_length(bad):
    with pytest.raises(ValueError, match="identity mismatch"):
        build.compare(io.BytesIO(b"abc"), io.BytesIO(bad))
