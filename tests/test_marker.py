from pathlib import Path
import struct
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import extract
import marker


def test_single_and_multiple_choice_operands():
    block = SimpleNamespace(code=bytes.fromhex("218081ff0100 208082ff0400 218083ff0a00"))
    assert extract.choices(block) == {1: 1, 10: 3}
    row = {"id": "0a101040:0010", "jp": "A\nB\nC{K}{L}"}
    value = marker.message(row, "choice")
    assert list(map(len, marker.visible(value).splitlines())) == [36] * 3
    assert marker.encode_marker(value).endswith(b"/K/L")


def test_thought_order_and_wait():
    row = {"id": "0a101020:0007", "jp": "A{T:81808080}B{t}{T:82808080}C\nD{K}{L}{t}"}
    value = marker.message(row, "dialogue")
    assert marker.visible(value).count("\n") == 1
    assert marker.encode_marker(value).endswith(b"/K/L/t")
    assert [p[:1] for p in marker.encode_marker(value).split(b"/")[1:]] == [
        b"T", b"t", b"T", b"K", b"L", b"t"]


def test_literal_ascii():
    row = {"id": "0a101050:0003"}
    raw = marker.encode_marker(marker.message(row, "dialogue"))
    assert b".//0" in raw
    assert bytes(range(32, 127)) in raw.replace(b"//", b"/").replace(b"\n", b"")


def test_write_preserves_slot_boundary_and_sfo_length():
    data = bytearray(16) + bytearray(b"hello!\0!")
    row = dict(id="sfo:000010", encoding="utf-8", offset=16, max=6, ptr=0)
    marker.put(data, row, "ABC")
    assert struct.unpack_from("<I", data, 4)[0] == 4
    assert data[16:] == b"ABC\0\0\0\0!"
    with pytest.raises(ValueError):
        marker.put(data, row, "toolong")


def test_name_and_log_share_budget():
    row = {"id": "0a101050:0000", "jp": "【天満】"}
    value = marker.message(row, "speaker")
    assert marker.boxes(row, "speaker") == ("speaker", "log_speaker")
    assert len(marker.visible(value)) == 10
    assert extract.decode(marker.encode_marker(value), "cp932") == value
