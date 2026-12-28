"""Play every script block of a build line by line and shoot each finished box: the dialogue and choice tour.

    python -X utf8 tools/debug/tour.py [KEY..] [--iso ISO] --out work/qa/tour [--jobs 4]

Each run plays about thirty blocks from OUT/start.ppst, made by one cold boot of the same ISO. In RAM, both sides of every branch follow each other (jumps go to the next
instruction), and each call of a next block gets the next block on the list, so nothing depends on flags or choices.
Per block: OUT/<key>/<nnn>-<slot>.png (the full frame) and shown.tsv ("nnn, kind, slot"), written when the block is
complete, with the hash of the block, font and redrawn pictures it ran on in its first line. A block whose hash is
unchanged is skipped.
pictures.tsv: each member of peta.ptd (from 0) the block loaded, with the number of the next shot.
Exit 1 if a block misses a line.
"""
import argparse
import hashlib
import shutil
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build  # noqa: E402  (before warp: the skill has an iso9660 of its own)
import elfdis  # noqa: E402
import flow  # noqa: E402
import font  # noqa: E402
import gfx  # noqa: E402
import inject  # noqa: E402
import readback  # noqa: E402
import srp  # noqa: E402
import verify  # noqa: E402
import warp  # noqa: E402
from PIL import Image  # noqa: E402

BASE = warp.BASE
STATE, STATE_LEN = 0x1094180, 0x220     # window pointers, op states and the message slot, all in one read
WINDOWS, DIALOGUE, CHOICE, SLOT = 0x10941c8, 0x1094298, 0x10942ac, 0x1094380
STACK, DEPTH = 0x10ae610, 0x10ae6a0     # 36 bytes per script; the read position is at +0x20
TEXT_WINDOW = 0x4e61c                   # number of the dialogue window
TYPING = 0x25978                        # sets the typing rate, $a1 (12 = normal): a voiced line follows its voice
PICTURE = 0x18464                      # where in peta.ptd is member $a0 (from 1): asked before each load
THOUGHTS = 0x109479c                    # the thought each of the five places on the screen shows, -1 for none
THOUGHT_ROWS = 0x47b90                  # file offset: three members of peta.ptd (from 1) per thought
TYPED, HELD =0x10000, 0x10             # window flags: whole text drawn, wait icon held back (0x2aa30..0x2aa60)
FADES = {0x28: 4, 0x29: 3, 0x2a: 3, 0x2b: 2, 0x2c: 3}      # opcode: operands, the last one the time in ms
JUMPS = 0x02, 0x03, 0x04, 0x12          # the target is the first operand; 0x12 stands in two blocks only
EDGE = 480                              # around a shot, for pictures that hang out of the screen
GROUP = 30
STALL = 900                             # frames without a new line before circle is pressed anyway


def linear(block):
    """The block's code with every branch falling through, only its last call of a next block left, and the fades of
    portraits and backgrounds cut to one frame (they are most of a tour's time)."""
    code = bytearray(block.code)
    ops = flow.instructions(block)
    calls = [at for at, (op, _, _) in ops.items() if op == 0x13]
    for at, (op, args, after) in ops.items():
        if op in JUMPS:
            struct.pack_into("<H", code, at + 1, after)
        elif op == 0x13 and at != calls[-1]:
            struct.pack_into("<BH", code, at, 0x03, after)
        elif op in FADES:               # the time is the last operand: token 81, two groups of seven bits, FF
            assert len(args) == FADES[op] and len(args[-1]) == 1
            if args[-1][0]:
                assert code[after - 4] == 0x81 and code[after - 1] == 0xFF, f"{block.pos:#x}: {at:#x}"
                code[after - 3:after - 1] = b"\x90\x80"     # 16 ms: a fade of 0 ms waits for a button
    return bytes(code)


def drawn(but=("disc", "signs")):
    """{member of peta.ptd: its name in gfx/inventory.txt}: redrawn lettering, worth a shot between two lines too."""
    table = struct.unpack_from(f"<{2 * inject.MEMBERS}I", elfdis.BOOT.read_bytes(), inject.TABLE)
    want = {int(n.split("/")[1][:-4], 16): n for n in gfx.inventory() if n.split("/")[0] not in but}
    return {i: want[sector * 0x800] for i, sector in enumerate(table[::2]) if sector * 0x800 in want}


@lru_cache(None)
def looks(iso):
    """{member: hash of its redraw}, with the main font as member -1."""
    with open(iso, "rb") as src:
        letters = build.reader(src)(build.PICTURES)[font.LATIN:font.VERTICAL]
    pictures = {i: (gfx.GFX / "out" / name).read_bytes() for i, name in drawn(but=("disc",)).items()}
    return {i: hashlib.sha1(data).hexdigest() for i, data in (pictures | {-1: letters}).items()}


def loaded(folder):
    """[(number of the shot that follows, member)] for each picture the block loaded."""
    lines = (folder / "pictures.tsv").read_text(encoding="utf-8").splitlines()
    return [tuple(map(int, line.split("\t"))) for line in lines]


@lru_cache(None)
def background(member):
    """Whether the picture fills the screen."""
    table = struct.unpack_from(f"<{2 * inject.MEMBERS}I", elfdis.BOOT.read_bytes(), inject.TABLE)
    try:
        return gfx.original(f"{table[2 * member] * 0x800:x}").size == (480, 272)
    except AssertionError:              # not a picture
        return False


@lru_cache(1)
def marks(name):
    """160 pixels of a redraw, as (y, x, colours, share of them a shot must have). Of a background those the redraw
    changed, some of which may be under a box or a portrait; else any solid ones, and two phones share over 70%."""
    new = np.asarray(Image.open(gfx.GFX / "out" / name).convert("RGBA")).astype(int)
    solid = new[..., 3] > 240
    full = new.shape[:2] == (272, 480)
    if full:
        old = np.asarray(gfx.original(name.split("/")[1][:-4])).astype(int)
        solid &= np.abs(new - old).max(2) > 60
    ys, xs = np.nonzero(solid)
    some = np.random.default_rng(1).permutation(len(ys))[:160]
    return ys[some], xs[some], new[ys[some], xs[some], :3], .7 if full else .9


def on_shot(name, shot):
    """Whether a redraw is on a shot, wherever it stands."""
    ys, xs, colours, need = marks(name)
    px = np.full((272 + 2 * EDGE, 480 + 2 * EDGE, 3), -999, np.int16)
    px[EDGE:-EDGE, EDGE:-EDGE] = np.asarray(Image.open(shot).convert("RGB"))
    score = np.zeros((272, 480), np.int16)      # by the place of the picture's corner: a few pixels first
    for y, x, colour in zip(ys[:24], xs[:24], colours[:24]):
        score += np.abs(px[EDGE + y:EDGE + y + 272, EDGE + x:EDGE + x + 480] - colour).max(2) < 40
    for at in np.argsort(score, axis=None)[-5:]:
        y, x = divmod(int(at), 480)
        if (np.abs(px[EDGE + y + ys, EDGE + x + xs] - colours).max(1) < 40).mean() > need:
            return True
    return False


def proof(job):
    """(name, the first of the shots that shows the redraw or None), for a process pool."""
    name, shots = job
    return name, next((shot for shot in shots if on_shot(name, shot)), None)


def proofs(out):
    """{name of a redrawn picture: a shot of the tour that shows it}."""
    names, jobs = drawn(but=("disc",)), {}
    for folder in sorted(p.parent for p in out.glob("[!.]*/pictures.tsv")):
        shots = sorted((int(p.name.lstrip("p")[:3]), p) for p in folder.glob("*.png"))
        for line, member in loaded(folder):
            if member in names:         # it may come up a few lines after it was loaded
                jobs.setdefault(names[member], {}).update((p, 0) for n, p in shots if line <= n <= line + 4)
    with ProcessPoolExecutor(6) as pool:
        return {name: shot for name, shot in pool.map(proof, sorted(jobs.items())) if shot}


def shows(block):
    """[(kind, slot)] in the order the linear block plays them."""
    return [("choice" if op == 0x21 else "dialogue", args[-1])
            for op, args, _ in flow.instructions(block).values() if op in (0x20, 0x21)]


def digest(block, members, look):
    """What the shots of a block depend on: its text, the font and the redrawn pictures it loads."""
    parts = block.code, block.messages, bytes(block.text), look[-1], sorted(look[m] for m in set(members) if m in look)
    return hashlib.sha1(repr(parts).encode()).hexdigest()


def read_script(iso):
    with open(iso, "rb") as src:
        return dict(srp.unpack(build.reader(src)(build.SCRIPT)))


class Tour(warp.Game):
    def __init__(self, iso, out, keys, blocks):
        super().__init__(iso, out / f".{keys[0]:08x}", out / "start.ppst")
        self.out, self.queue, self.blocks = out, list(keys), blocks
        self.key, self.started, self.over = None, False, False
        self.shot_list, self.pictures, self.lettering, self.looks = [], [], set(drawn()), looks(iso)
        self.hook(warp.CALL, self.on_call)
        self.hook(warp.DECRYPTED, self.on_decrypted)
        self.hook(BASE + TYPING, lambda: self.set_reg("a1", 2000))
        self.hook(BASE + PICTURE, lambda: self.pictures.append((len(self.shot_list), self.reg("a0") - 1)))

    def on_call(self):
        if not self.started:
            if self.reg("a0") != warp.FLOW:
                return
            self.started = True
        self.ended = self.shot_list, self.pictures
        if self.queue:
            self.key = self.queue.pop(0)
            behind = [member for _, member in self.pictures if background(member)][-1:]
            self.shot_list, self.pictures = [], [(0, member) for member in behind + self.thoughts()]
            self.set_reg("a0", self.key)
        else:
            self.over = True

    def thoughts(self):
        """Members of the thoughts still in the air when a block begins: they stay over its first lines."""
        ids = struct.unpack("<5h", self.ws.mem(BASE + THOUGHTS, 10))
        rows = [struct.unpack_from("<3h", elfdis.BOOT.read_bytes(), THOUGHT_ROWS + 6 * (i - 79 if i >= 100 else i))
                for i in ids if i >= 0]
        return [member - 1 for row in rows for member in row if member > 0]

    def on_decrypted(self):
        at = self.reg("a3")
        key, = struct.unpack("<I", self.ws.mem(at + 0x80, 4))
        if key in self.blocks and key & 0xFFFFFF:
            code_at, = struct.unpack("<I", self.ws.mem(at + 0x14, 4))
            self.write(at + code_at, linear(self.blocks[key]))

    def write(self, at, data):
        self.ws.call("memory.write", address=at, base64=warp.psp.base64.b64encode(data).decode())

    def word(self, at):
        return struct.unpack("<i", self.ws.mem(BASE + at, 4))[0]

    def look(self):
        """(kind, slot, read position, ready) of the box on screen, or None."""
        raw = self.ws.mem(BASE + STATE, STATE_LEN)
        get = lambda at: struct.unpack_from("<I", raw, at - STATE)[0]
        kind = "dialogue" if get(DIALOGUE) else "choice" if get(CHOICE) else None
        if not kind:
            return None
        depth = self.word(DEPTH)
        pos = self.word(STACK + 36 * max(depth, 0) + 0x20)
        flags = 0
        if window := get(WINDOWS + 4 * self.window):
            flags, = struct.unpack("<I", self.ws.mem(window, 4))
        return kind, get(SLOT), pos, flags & (TYPED | HELD) == TYPED

    def legible(self, key, slot, shot):
        with Image.open(Path(self.run.out) / shot) as im:
            return not readback.dialogue(im.convert("RGB").load(), readback.rows_of(key)[slot][1])

    def go_on(self, box):
        if box and box[0] == "choice":  # no option is selected at first
            self.advance(4, {"down"})
            self.advance(8)
        self.advance(4, {"circle"})
        self.advance(4)

    def start(self):
        self.advance(6, {"circle"})     # the press the state was saved for
        for _ in range(4):
            self.advance(60)
            if self.started:
                break
        else:
            raise RuntimeError("the start state never reached the flow script")
        self.window = self.word(TEXT_WINDOW)

    def play(self):
        """Yields (key, missing lines) after each block."""
        self.start()
        key, last, quiet = self.key, None, 0
        while True:
            if self.key != key or self.over:
                yield key, self.finish(key)
                if self.over:
                    return
                key, last, quiet = self.key, None, 0
            box = self.look()
            if box and box[:3] != last and (box[3] or box[0] == "choice"):
                self.advance(40 if box[0] == "choice" else 8)   # the options, or the last letters, fade in
                n =len(self.shot_list)
                shot = f"{key:08x}-{n:03d}-{box[1]}.png"
                self.run.shot(shot)
                for _ in range(6):      # in a box that has just opened the letters come up to 12 frames late
                    if box[0] == "choice" or self.legible(key, box[1], shot):
                        break
                    self.advance(8)
                    self.run.shot(shot)
                self.shot_list.append((n, box[0], box[1]))
                last, quiet = box[:3], 0
                self.go_on(box)
                if not self.queue and len(self.shot_list) == len(shows(self.blocks[key])):
                    self.ended, self.over = (self.shot_list, self.pictures), True
                continue
            quiet += 4
            if quiet % 20 == 0 and not box and self.lettering.intersection(m for _, m in self.pictures):
                self.run.shot(f"{key:08x}-p{len(self.shot_list):03d}-{quiet:04d}.png")
            if quiet % 120 == 0 and box and box[:3] == last or quiet % STALL == 0:
                self.go_on(box)
            if quiet > 5 * STALL:
                raise RuntimeError(f"{key:08x} stopped after line {len(self.shot_list)}: {box}")
            self.advance(4)

    def finish(self, key):
        want = shows(self.blocks[key])
        shots, pictures = self.ended
        got = [(kind, slot) for _, kind, slot in shots]
        folder = self.out / f"{key:08x}"
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        for png in Path(self.run.out).glob(f"{key:08x}-*.png"):
            shutil.move(png, folder / png.name[9:])
        (folder / "pictures.tsv").write_text("".join(f"{n:03d}\t{member}\n" for n, member in pictures))
        rows = "".join(f"{n:03d}\t{kind}\t{slot}\n" for n, kind, slot in shots)
        missing = [w for w in want if w not in got]
        mark = "incomplete" if missing else digest(self.blocks[key], [m for _, m in pictures], self.looks)
        (folder / "shown.tsv").write_text(f"# {mark}\n{rows}", encoding="utf-8")
        return missing


def start_state(iso, out):
    """OUT/start.ppst: a cold boot of ISO, saved just before the press that starts chapter 1's flow script."""
    state, mark = out / "start.ppst", out / "start.sha1"
    sha = warp.sha1(iso)
    if state.exists() and mark.exists() and mark.read_text() == sha:
        return
    g, begun = warp.Game(iso, out / ".start"), []
    try:
        g.hook(warp.CALL, lambda: begun.append(g.reg("a0")) if g.reg("a0") == warp.FLOW else None)
        for frames, keys in warp.NEW_GAME:
            g.advance(frames, keys)
        for _ in range(40):
            g.run.save_state(str(state))
            g.advance(6, {"circle"})
            g.advance(120)
            if begun:
                mark.write_text(sha)
                return
        raise RuntimeError("the new game never reached the flow script")
    finally:
        g.close()


def current(out, key, block, look):
    folder = out / f"{key:08x}"
    try:
        with open(folder / "shown.tsv", encoding="utf-8") as f:
            return f.readline().strip("# \n") == digest(block, [m for _, m in loaded(folder)], look)
    except OSError:
        return False


def groups(keys, blocks):
    """Lists of about GROUP blocks; one that calls no next block can only be last in its list."""
    ends = [k for k in keys if not any(op == 0x13 for op, _, _ in flow.instructions(blocks[k]).values())]
    rest = [k for k in keys if k not in ends]
    count = max(len(ends), -(-len(rest) // GROUP), 1)
    out = [rest[i * len(rest) // count:(i + 1) * len(rest) // count] + ends[i:i + 1] for i in range(count)]
    return [g for g in out if g]


def run(keys, iso, out, blocks):
    """Problems of one list of blocks. A block that stops the game is reported and the rest goes on without it."""
    bad, keys = [], list(keys)
    while keys:
        g = None
        try:
            g = Tour(iso, out, keys, blocks)
            t = time.time()             # the wait for an emulator slot is not the tour's time
            for key, missing in g.play():
                print(f"{key:08x} {len(g.ended[0])} lines, frame {g.frame}, {time.time() - t:.0f} s", flush=True)
                keys.remove(key)
                if missing:
                    bad.append(f"{key:08x} not shown: {missing}")
        except (RuntimeError, OSError, EOFError) as e:
            bad.append(f"{keys.pop(0):08x}: {e}")
            print(bad[-1], flush=True)
        finally:
            if g:
                g.close()
                shutil.rmtree(g.run.out, ignore_errors=True)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("keys", nargs="*", type=lambda s: int(s, 16))
    ap.add_argument("--iso", default=str(warp.ROOT / "build/school-rumble-neesan-jiken-desu_en.iso"))
    ap.add_argument("--out", default=str(warp.ROOT / "work/qa/tour"))
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    gfx.fresh()                         # the marks hold the hashes of gfx/out, so the disc must have those pictures
    with build.ROM.open("rb") as src, open(a.iso, "rb") as dst:
        if bad := verify.disc_errors(src, dst, inject.english())[0]:
            sys.exit(f"{a.iso} is not built from script/ and gfx/ as they are now: {bad[0]}")
    blocks = read_script(a.iso)
    keys = [k for k in a.keys or sorted(blocks)
            if k and shows(blocks[k]) and not current(out, k, blocks[k], looks(a.iso))]
    todo = groups(keys, blocks) if keys else []
    print(f"{a.iso}: {len(keys)} blocks to play in {len(todo)} runs", flush=True)
    if todo:
        start_state(a.iso, out)
    with ThreadPoolExecutor(a.jobs) as pool:
        bad = [line for lines in pool.map(lambda g: run(g, a.iso, out, blocks), todo) for line in lines]
    print(*bad, f"{len(bad)} problems", sep="\n")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
