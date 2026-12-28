"""Play every script block of a build line by line and shoot each finished box: the dialogue and choice tour.

    python -X utf8 tools/debug/tour.py [KEY..] [--iso ISO] --out work/qa/tour [--jobs 4]

Each run plays about thirty blocks from OUT/start.ppst, made by one cold boot of the same ISO. In RAM, both sides of every branch follow each other (jumps go to the next
instruction), and each call of a next block gets the next block on the list, so nothing depends on flags or choices.
Per block: OUT/<key>/<nnn>-<slot>.png (the full frame) and shown.tsv ("nnn, kind, slot"), written when the block is
complete, with the hash of the block it ran on in its first line. A block whose hash is unchanged is skipped.
pictures.tsv: each member of peta.ptd (from 0) the block loaded, with the number of the next shot.
Exit 1 if a block misses a line.
"""
import argparse
import hashlib
import shutil
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build  # noqa: E402  (before warp: the skill has an iso9660 of its own)
import elfdis  # noqa: E402
import flow  # noqa: E402
import gfx  # noqa: E402
import inject  # noqa: E402
import srp  # noqa: E402
import warp  # noqa: E402

BASE = warp.BASE
STATE, STATE_LEN = 0x1094180, 0x220     # window pointers, op states and the message slot, all in one read
WINDOWS, DIALOGUE, CHOICE, SLOT = 0x10941c8, 0x1094298, 0x10942ac, 0x1094380
STACK, DEPTH = 0x10ae610, 0x10ae6a0     # 36 bytes per script; the read position is at +0x20
TEXT_WINDOW = 0x4e61c                   # number of the dialogue window
TYPING = 0x25978                        # sets the typing rate, $a1 (12 = normal): a voiced line follows its voice
PICTURE = 0x18464                      # where in peta.ptd is member $a0 (from 1): asked before each load
TYPED, HELD = 0x10000, 0x10             # window flags: whole text drawn, wait icon held back (0x2aa30..0x2aa60)
FADES = {0x28: 4, 0x29: 3, 0x2a: 3, 0x2b: 2, 0x2c: 3}      # opcode: operands, the last one the time in ms
GROUP = 30
STALL = 900                             # frames without a new line before circle is pressed anyway


def linear(block):
    """The block's code with every branch falling through, only its last call of a next block left, and the fades of
    portraits and backgrounds cut to one frame (they are most of a tour's time)."""
    code = bytearray(block.code)
    ops = flow.instructions(block)
    calls = [at for at, (op, _, _) in ops.items() if op == 0x13]
    for at, (op, args, after) in ops.items():
        if op in (0x02, 0x03, 0x04):
            struct.pack_into("<H", code, at + 1, after)
        elif op == 0x13 and at != calls[-1]:
            struct.pack_into("<BH", code, at, 0x03, after)
        elif op in FADES:               # the time is the last operand: token 81, two groups of seven bits, FF
            assert len(args) == FADES[op] and len(args[-1]) == 1
            if args[-1][0]:
                assert code[after - 4] == 0x81 and code[after - 1] == 0xFF, f"{block.pos:#x}: {at:#x}"
                code[after - 3:after - 1] = b"\x90\x80"     # 16 ms: a fade of 0 ms waits for a button
    return bytes(code)


def drawn():
    """Members of peta.ptd that are redrawn lettering (gfx/inventory.txt): worth a shot between two lines too."""
    table = struct.unpack_from(f"<{2 * inject.MEMBERS}I", elfdis.BOOT.read_bytes(), inject.TABLE)
    names = (name.split("/") for name in gfx.inventory())
    want = {int(n[:-4], 16) for g, n in names if g not in ("disc", "signs")}
    return {i for i, sector in enumerate(table[::2]) if sector * 0x800 in want}


def shows(block):
    """[(kind, slot)] in the order the linear block plays them."""
    return [("choice" if op == 0x21 else "dialogue", args[-1])
            for op, args, _ in flow.instructions(block).values() if op in (0x20, 0x21)]


def digest(block):
    return hashlib.sha1(repr((block.code, block.messages, bytes(block.text))).encode()).hexdigest()


def read_script(iso):
    with open(iso, "rb") as src:
        return dict(srp.unpack(build.reader(src)(build.SCRIPT)))


class Tour(warp.Game):
    def __init__(self, iso, out, keys, blocks):
        super().__init__(iso, out / f".{keys[0]:08x}", out / "start.ppst")
        self.out, self.queue, self.blocks = out, list(keys), blocks
        self.key, self.started, self.over = None, False, False
        self.shot_list, self.pictures, self.lettering = [], [], drawn()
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
            self.shot_list, self.pictures = [], []
            self.set_reg("a0", self.key)
        else:
            self.over = True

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
                self.run.shot(f"{key:08x}-{n:03d}-{box[1]}.png")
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
        (folder / "shown.tsv").write_text(f"# {digest(self.blocks[key])}\n{rows}", encoding="utf-8")
        return [w for w in want if w not in got]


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


def current(out, key, block):
    try:
        with open(out / f"{key:08x}/shown.tsv", encoding="utf-8") as f:
            return f.readline().strip("# \n") == digest(block)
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
    blocks = read_script(a.iso)
    keys = [k for k in a.keys or sorted(blocks) if k and shows(blocks[k]) and not current(out, k, blocks[k])]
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
