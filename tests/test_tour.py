"""The QA tour's straightened script plays every line of every block, in order, and calls one next block at most."""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/debug")]
import tour  # noqa: E402  (first: it settles which iso9660 is imported)
import flow  # noqa: E402
import readback  # noqa: E402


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
        if op in (0x02, 0x03, 0x04, 0x12):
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


def test_the_font_has_every_character_and_a_wrong_one_is_seen():
    for key in (k for k, b in flow.archive().items() if k and tour.shows(b)):
        for _, lines in readback.rows_of(key).values():
            for char in set("".join(lines)):
                readback.glyph(char)
    width, rows = readback.glyph("♪")
    px = {(x, y): (255 if rows[y][x] >= readback.INK else 0,) * 3 for x in range(width) for y in range(16)}
    assert readback.wrong(px, "♪", 0, 0) == [] and readback.wrong(px, "★", 0, 0) == ["★"]


def test_shots_go_stale_with_text_font_or_a_picture_on_them():
    blocks = flow.archive()
    one, other = blocks[0xa101050], blocks[0xb101010]
    look = {-1: "font", 804: "a", 805: "b"}
    mark = tour.digest(one, [804, 3], look)
    assert mark == tour.digest(one, [3, 804, 804], look | {805: "changed"})
    assert mark not in (tour.digest(other, [804], look), tour.digest(one, [804], look | {-1: "new"}),
                        tour.digest(one, [804], look | {804: "new"}), tour.digest(one, [804, 805], look))


def test_a_picture_is_on_a_shot_only_where_its_own_pixels_are(tmp_path):
    akira, tenma = "logos/5228000.png", "logos/521b800.png"     # two phones that share their frame and label
    shot = Image.new("RGB", (480, 272))
    shot.save(tmp_path / "black.png")
    picture = Image.open(tour.gfx.GFX / "out" / akira).convert("RGBA")
    shot.paste(picture, (192, 44), picture)
    shot.save(tmp_path / "akira.png")
    assert tour.proof((akira, [tmp_path / "black.png", tmp_path / "akira.png"])) == (akira, tmp_path / "akira.png")
    assert not tour.on_shot(tenma, tmp_path / "akira.png")


def test_a_block_without_a_next_one_ends_its_list():
    blocks = {k: b for k, b in flow.archive().items() if k and tour.shows(b)}
    lists = tour.groups(sorted(blocks), blocks)
    assert sorted(k for keys in lists for k in keys) == sorted(blocks)
    for keys in lists:
        for key in keys[:-1]:
            assert any(op == 0x13 for op, _, _ in flow.instructions(blocks[key]).values()), hex(key)
