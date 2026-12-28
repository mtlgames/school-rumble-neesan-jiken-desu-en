"""The script's bytecode reader and the opening movie's slice rewriting."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import build
import flow
import movie

needs_disc = pytest.mark.skipif(not build.ROM.is_file(), reason="requires the Japanese disc")


@needs_disc
def test_every_block_reads_as_bytecode():
    kinds = [kind for key in flow.archive() for kind, *_ in flow.walk(key)]
    assert kinds.count("show") > 17000 and kinds.count("pick") > 200 and "next" in kinds


@needs_disc
def test_choice_leads_to_its_own_block():
    into, _ = flow.routes()
    assert any(k == 0x0A108040 for k, _ in into[0x0A108050])


def test_slice_header_rewritten():
    """x264's P slice (frame number 4 bits, deblocking fields) in the movie's form (6 bits, none), same data after it."""
    new = movie.Bits()
    new.put_ue(0), new.put_ue(5), new.put_ue(0), new.put(3, 4), new.put(0, 3), new.put_ue(1), new.put_se(4)
    new.put_ue(0), new.put_se(0), new.put_se(0)
    new.text += "1" * (-len(new.text) % 8)
    data = b"\x55\0\0\3\1\xAA"  # with an emulation byte
    x264 = bytes([0x61]) + int(new.text, 2).to_bytes(len(new.text) // 8, "big") + data
    old = movie.Bits()
    old.put_ue(0), old.put_ue(5), old.put_ue(0), old.put(9, 6), old.put(0, 3), old.put_ue(0), old.put_se(-2)
    old.text += "1" * (-len(old.text) % 8)
    was = bytes([0x21]) + int(old.text, 2).to_bytes(len(old.text) // 8, "big") + b"\x12\x34"
    made = movie.fitted(was, x264, (6, 26, 0), (4, 20, 1))
    bits = movie.Bits(made[1:])
    assert made[0] == 0x21 and movie.slice_header(bits, 1, 1, 6, 26, 0) == (9, 0, 1, 24)
    assert made.endswith(data)


def test_wrong_picture_type_is_refused():
    with pytest.raises(ValueError):
        movie.fitted(b"\x25\x88", b"\x61\x9A", (6, 26, 0), (4, 20, 1))
