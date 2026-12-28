"""Cold-boot measurement routes for marker.py."""
import base64
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from warp import BASE, Game, TITLE, new_game
from marker import ISO, OUT, PROMPTS, fill


def write(g, addr, value):
    data = struct.pack("<I", value) if isinstance(value, int) else value
    g.ws.call("memory.write", address=BASE+addr, base64=base64.b64encode(data).decode())


def tour(name, iso=ISO, out=OUT):
    with TemporaryDirectory(dir=out) as tmp:
        g = Game(iso, tmp)

        def shot(label, steps):
            g.route(steps)
            g.run.shot(label+".png")
            (Path(tmp) / (label+".png")).replace(out / (label+".png"))
            print(label, flush=True)

        try:
            if name in ("music", "drama", "scenario", "locked"):
                g.route(TITLE)
                # Clear flags and the menu's cached availability bytes.
                write(g, 0x10ae850, 0 if name == "locked" else 0x7fffff)
                write(g, 0x10ae854, 0xb07)
                write(g, 0x8eaf4, 0x01010101)
                g.route("6 down;30 -;"*3 + "6 circle;300 -")
                g.route("6 down;30 -;"*{"music": 1, "locked": 1, "scenario": 2, "drama": 3}[name])
                g.route("6 circle")
                shot(name, "720 -")
                if name == "scenario":
                    shot("scenario2", "6 circle;240 -")
                if name == "music":
                    shot("track00", "6 ltrigger;150 -")
                    shot("track14", "6 ltrigger;150 -;"*9+"120 -")
                if name == "drama":
                    shot("drama3", "6 rtrigger;150 -;6 rtrigger;150 -")
            elif name == "largest":
                new_game(g, 0xb301010)
                shot(name, "900 -")
            elif name == "choice":
                new_game(g, 0xa101040)
                shot(name, "500 -;"+"6 circle;130 -;"*16+"180 -")
            elif name == "clear":
                new_game(g, 0x6000000)
                shot(name, "120 -;mash 420;12000 -")
            elif name == "text":
                new_game(g, 0xa101050)
                shot("dialogue", "900 -")
                shot("ascii", "6 circle;600 -")
                shot("logsquare", "6 square;180 -")
                shot("logback", "6 up;180 -")
            elif name == "comment":
                new_game(g, 0xa101010)
                g.route("900 -")
                write(g, 0x4e884+5*102+34, fill("[4eb54]", 64).encode()+b"\0")
                write(g, 0x8f4e8, BASE+0x4e884+5*102)
                write(g, 0x8f4e4, 1)
                shot("reading", "50 -")
            elif name == "os":
                new_game(g, 0xa101050)
                g.route("900 -;6 start;180 -;6 down;30 -;6 circle;400 -")
                write(g, 0x8f428, 20)
                shot(name, "90 -")
            elif name.startswith("p4"):
                # Use the normal prompt constructor with another caller's
                # dimensions and its actual string from this signed build.
                pos = int(name[1:], 16)
                width, lines = PROMPTS[pos]
                new_game(g, 0xa101050)
                g.route("900 -;6 start;180 -;6 down;30 -;6 circle;400 -")

                def resize():
                    g.set_reg("a2", width // 2)
                    g.set_reg("a3", lines)
                    if pos in (0x4508c, 0x450b4):
                        g.set_reg("a1", 136)

                g.hook(BASE+0x1736c, resize)
                g.hook(BASE+0x17600, lambda: g.set_reg("a0", BASE+pos-0x80))
                write(g, 0x8f428, 90)
                shot(name, "90 -")
            elif name == "confirm":
                new_game(g, 0xa101050)
                g.route("900 -;6 start;180 -;6 down;30 -;6 circle;400 -")
                write(g, 0x8f428, 90)
                shot(name, "90 -")
            elif name == "title":
                new_game(g, 0xa101050)
                g.route("900 -;6 start;180 -;6 up;30 -")
                shot(name, "6 circle;90 -")
            elif name == "save":
                new_game(g, 0xa101050)
                g.route("900 -;6 start;180 -;6 down;30 -;6 circle")
                shot("checking", "85 -")
                shot("slot", "330 -")
                shot("exit", "6 cross;90 -")
                shot("save", "6 circle;90 -")
                shot("saved", "6 circle;330 -")
            elif name == "pause":
                new_game(g, 0xa101050)
                g.route("900 -;6 start;180 -;"+"6 down;30 -;"*3)
                shot(name, "6 circle;50 -")
                shot(name+"2", "90 -")
            else:
                raise ValueError(name)
        finally:
            g.close()


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(tour, sys.argv[1:]))
