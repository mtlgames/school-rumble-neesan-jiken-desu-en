"""Negative cases for the extraction gate. The real disc is checked by extract.py check."""
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import extract


def test_controls_precede_cp932():
    # /T's first two bytes can themselves form a valid double-byte character.
    raw = b"/T\x81\x80\xff\x80" + "　…\n".encode("cp932") + b"/K/L/t"
    text = extract.decode(raw, "cp932")
    assert text == "{T:8180FF80}　…\n{K}{L}{t}"
    assert extract.encode(text, "cp932") == raw
    assert extract.decode(b"/C\x80%02d//%02d", "cp932") == "{C:80}%02d{slash}%02d"
    assert extract.decode(b"A\x01B", "cp932") == "A[01]B"
    assert extract.encode("A[01]B", "cp932") == b"A\x01B"


@pytest.mark.parametrize("raw", [b"/T\x80", b"/V", b"/?text"])
def test_bad_commands(raw):
    with pytest.raises(ValueError, match="command"):
        extract.decode(raw, "cp932")


def block(messages, text=b"A\0B/K/L\0"):
    return SimpleNamespace(messages=messages, text=text, text_size=len(text), code=b"")


def test_shared_slots_and_zero_holes():
    b = block([(0, 0), (1, 2), (0, 0), (3, 2)])
    first, second = extract.block_rows(0xa101010, b)
    assert first["slots"] == [0, 2]
    assert second["slots"] == [1, 3]
    assert second["id"] == "0a101010:0001"
    assert second["jp"] == "B{K}{L}"
    assert b.text == b"A\0B/K/L\0"


@pytest.mark.parametrize("messages", [
    [(0, 0)],                     # unreferenced last string
    [(0, 0), (1, 1)],             # inside first string
    [(0, 0), (1, 3)],             # gap
    [(0, 0), (0, 2)],             # unexpected ID
])
def test_missing_or_invalid_pointer(messages):
    with pytest.raises(ValueError):
        extract.block_rows(1, block(messages))


def test_sfo_reads_title_entry_and_bounds():
    header = struct.pack("<4s4I", b"\0PSF", 0x101, 36, 44, 1)
    entry = struct.pack("<HHIII", 0, 0x204, 4, 8, 0)
    data = header + entry + b"TITLE\0\0\0" + "花".encode() + bytes(5)
    row = extract.title_row(data)
    assert (row["offset"], row["ptr"], row["jp"], row["max"]) == (44, 20, "花", 7)
    with pytest.raises(ValueError):
        extract.title_row(data[:-1])


def test_dump_preserves_translation_and_check_detects_edits(tmp_path):
    files = {"srp/test.json": extract.block_rows(1, block([(0, 0), (1, 2)]))}
    with pytest.raises(ValueError, match="missing"):
        extract.check(tmp_path, files, "en")
    extract.dump(tmp_path, files, "en")
    path = tmp_path / "srp/test.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    rows[1].update(en="Translated{K}{L}", notes="reviewed")
    path.write_text(json.dumps(rows), encoding="utf-8")
    extract.dump(tmp_path, files, "en")
    assert json.loads(path.read_text(encoding="utf-8")) == rows
    extract.check(tmp_path, files, "en")
    for field, bad in [("jp", "changed"), ("slots", [3]), ("offset", 9)]:
        changed = [rows[0], dict(rows[1], **{field: bad})]
        path.write_text(json.dumps(changed), encoding="utf-8")
        with pytest.raises(ValueError, match=f"changed {field}"):
            extract.check(tmp_path, files, "en")
    path.write_text(json.dumps(rows[:1]), encoding="utf-8")
    with pytest.raises(ValueError, match="row count"):
        extract.check(tmp_path, files, "en")
