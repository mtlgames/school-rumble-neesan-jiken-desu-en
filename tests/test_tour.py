"""The QA tour's straightened script plays every line of every block, in order, and calls one next block at most."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/debug")]
import tour  # noqa: E402  (first: it settles which iso9660 is imported)
import flow  # noqa: E402


def played(code):
    """(lines, calls of a next block) of a block that is run from its first instruction."""
    at, lines, calls = 0, [], 0
    while at < len(code):
        op, args = code[at], []
        at += 1
        for kind in flow.OPS[op]:
            if kind == "u":
                args.append(int.from_bytes(code[at:at + 2], "little"))
                at += 2
            else:
                value, at = flow.expression(code, at)
                args.append(value)
        if op in (0x02, 0x03, 0x04):
            assert args[0] >= at
            at = args[0]
        calls += op == 0x13
        if op in (0x20, 0x21):
            lines.append(("choice" if op == 0x21 else "dialogue", args[-1]))
        if op in tour.FADES:
            assert args[-1] in ([0], [16])
    return lines, calls


def test_every_line_is_played():
    blocks = {k: b for k, b in flow.archive().items() if k and tour.shows(b)}
    assert len(blocks) == 1103
    for key, block in blocks.items():
        lines, calls = played(tour.linear(block))
        assert lines == tour.shows(block) and calls <= 1, hex(key)


def test_a_block_without_a_next_one_ends_its_list():
    blocks = {k: b for k, b in flow.archive().items() if k and tour.shows(b)}
    lists = tour.groups(sorted(blocks), blocks)
    assert sorted(k for keys in lists for k in keys) == sorted(blocks)
    for keys in lists:
        for key in keys[:-1]:
            assert any(op == 0x13 for op, _, _ in flow.instructions(blocks[key]).values()), hex(key)
