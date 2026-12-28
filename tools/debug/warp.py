"""Debug tool: cold boot, then warp to any script block, or show any script string in the game's own box.

    python -X utf8 tools/debug/warp.py --scene 0xa101050 --out work/qa/w          # run a scene block, shoot it
    python -X utf8 tools/debug/warp.py --string 0xf101040:3 --out work/qa/w       # show message 3 of that block
    python -X utf8 tools/debug/warp.py regen [NAME..]                             # every row of scenes.tsv

A scene is a block key of sclrmbl.srp (docs/re/script.md). The warp breaks on the script-call function
(EBOOT 0x28828) when the new game calls chapter 1's flow script and rewrites the key in $a0.
regen saves work/states/<name>.ppst and <name>.png per row and exits 1 if any row misses its key.
"""
import argparse
import hashlib
import os
import shutil
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

sys.path.append(os.path.join(SKILL, "scripts"))
import psp  # noqa: E402

ISO = ROOT / "rom/School Rumble - Neesan Jiken Desu!.iso"
SCENES = Path(__file__).with_name("scenes.tsv")
BASE = 0x08804000                       # load address of the relocatable EBOOT
CALL = BASE + 0x28828                   # call(script key)
LOAD = BASE + 0x2878C                   # load(slot, block key)
DECRYPTED = BASE + 0x2A618              # end of the in-place text decryption, $a3 = block
FLOW = 0x1000000                        # chapter 1 flow script: the call the warp replaces
TITLE = "900 -;6 start;300 -"           # cold boot to the title menu
NEW_GAME = [(900, set()), (6, {"start"}), (400, set())]


def sha1(iso):
    with open(iso, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


class Game:
    def __init__(self, iso, out, state=None):
        self.run = psp.Run(psp.find_emu(None), str(iso), str(out), state and str(state))
        self.ws = self.run.ws
        self.ws.s.settimeout(120)
        self.frame = 0
        self.handlers = {}
        self.loaded = []                # block keys, in load order
        self.hook(LOAD, lambda: self.loaded.append(self.reg("a1")))

    def hook(self, addr, fn):
        self.handlers[addr] = fn
        self.ws.call("cpu.breakpoint.add", address=addr, enabled=True)

    def reg(self, name):
        return self.ws.call("cpu.getReg", name=name)["uintValue"]

    def set_reg(self, name, value):
        self.ws.call("cpu.setReg", name=name, value=value)

    def advance(self, frames, keys=()):
        """Hold KEYS for FRAMES frames, serving breakpoints."""
        self.run.press(set(keys))
        while frames > 600:             # one wait per chunk: a long idle would outlast the socket timeout
            self.advance(600, keys)
            frames -= 600
        self.frame += frames
        target = self.run.base + round(self.frame * psp.FRAME_US)
        while True:
            st = self.ws.call("cpu.status")
            if st["us"] >= target - 100:
                return
            if st["stepping"]:
                self.ws.call("cpu.runUntilTime", us=target)
            self.run.wait_stop(target)
            st = self.ws.call("cpu.status")
            if st["pc"] in self.handlers:
                self.handlers[st["pc"]]()

    def route(self, text):
        """psp.py route syntax, plus a step "mash N": turn Skip on, then N x (down, circle), which answers choices."""
        for step in text.split(";"):
            if step.startswith("mash "):
                self.advance(6, {"rtrigger"})
                for _ in range(int(step[5:])):
                    self.advance(6, {"down"})
                    self.advance(6)
                    self.advance(6, {"circle"})
                    self.advance(12)
            else:
                for frames, keys in psp.parse_route(step):
                    self.advance(frames, keys)

    def close(self):
        self.run.close()


def new_game(g, key):
    """From a cold boot: start a new game and replace chapter 1's flow script with KEY."""
    done = []

    def on_call():
        if not done and g.reg("a0") == FLOW:
            g.set_reg("a0", key)
            done.append(True)

    g.hook(CALL, on_call)
    for frames, keys in NEW_GAME:
        g.advance(frames, keys)
    for _ in range(40):                 # menu, chapter card, character select: press circle until the call
        if done:
            return
        g.advance(6, {"circle"})
        g.advance(120)
    raise RuntimeError("the new game never reached the flow script")


def show_string(g, key, msg):
    """Point every message of block KEY of the same kind (name or line) at message MSG, once it is decrypted."""
    def on_decrypted():
        block = g.reg("a3")
        head = g.ws.mem(block, 0x20)
        count = struct.unpack_from("<H", head, 0x12)[0]
        table_at, text_at = struct.unpack_from("<II", head, 0x18)
        table = bytearray(g.ws.mem(block + table_at, 4 * count))
        ids = dict(struct.iter_unpack("<HH", table))
        if msg not in ids:
            return
        name = "【".encode("cp932")
        is_name = g.ws.mem(block + text_at + ids[msg], 2) == name
        for i in range(count):
            off = struct.unpack_from("<H", table, 4 * i + 2)[0]
            if (g.ws.mem(block + text_at + off, 2) == name) == is_name:
                struct.pack_into("<H", table, 4 * i + 2, ids[msg])
        g.ws.call("memory.write", address=block + table_at,
                  base64=psp.base64.b64encode(bytes(table)).decode())
        g.shown = True

    g.shown = False
    g.hook(DECRYPTED, on_decrypted)


def play(name, out, key=None, route="", string=None, iso=ISO):
    """One cold boot: optional warp to KEY, then ROUTE. Saves <name>.png/.ppst in OUT; returns an error or None."""
    out = Path(out)
    work = out / f".{name}"
    shutil.rmtree(work, ignore_errors=True)
    g = None
    try:
        g = Game(iso, work)
        if string:
            key = string[0]
            show_string(g, *string)
        if key is None:
            g.route(TITLE)
        else:
            new_game(g, key)
        g.route(route)
        g.run.shot("final.png")
        shutil.copy(work / "final.png", out / f"{name}.png")
        if key is not None and key not in g.loaded and key >> 24:
            return f"block {key:#x} never loaded"
        if string and not g.shown:
            return f"message {string[1]} not found in block {key:#x}"
        if psp.blank(str(out / f"{name}.png")):
            return "flat final frame"
        g.run.save_state(str(out / f"{name}.ppst"))
    except (RuntimeError, OSError, EOFError) as e:
        return str(e)
    finally:
        if g:
            g.close()
    shutil.rmtree(work, ignore_errors=True)


def scenes():
    for line in SCENES.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, key, route = line.split("\t")
            key, _, msg = key.partition(":")
            key = None if key == "-" else int(key, 16)
            yield name, key, route, (key, int(msg)) if msg else None


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["regen"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--scene", type=lambda s: int(s, 16))
    ap.add_argument("--string", help="BLOCKKEY:MESSAGEID")
    ap.add_argument("--route", default="900 -", help="input after the warp (psp.py route syntax)")
    ap.add_argument("--out", default=str(ROOT / "work/states"))
    ap.add_argument("--iso", default=str(ISO))
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args(argv)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    if a.cmd == "regen":
        rows = [r for r in scenes() if not a.names or r[0] in a.names]
        with ThreadPoolExecutor(a.jobs) as pool:
            errors = list(pool.map(lambda r: play(r[0], a.out, *r[1:], iso=a.iso), rows))
        for row, err in zip(rows, errors):
            print(f"{'FAIL' if err else 'PASS'} {row[0]}{': ' + err if err else ''}")
        print(f"{errors.count(None)}/{len(rows)} scenes reached")
        sys.exit(1 if any(errors) or not rows else 0)
    string = None
    if a.string:
        k, m = a.string.split(":")
        string = (int(k, 16), int(m))
    err = play("warp", a.out, a.scene, a.route, string, a.iso)
    print(err or f"ok: {Path(a.out) / 'warp.png'}")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
