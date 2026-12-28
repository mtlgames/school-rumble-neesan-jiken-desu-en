"""Start play.py sessions at real choices on the English disc, in story manifest order.

Run once per candidate, before dispatching playtesters. Use a new directory on a new build.
"""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import tour
import warp

ISO = Path("build/school-rumble-neesan-jiken-desu_en.iso")
KEYS = """a101010 a203010 a302010 a404010 a504010 a601010
          b103010 b204010 b304050 b404010 b509010 b601010
          c206010 c505050 c601010 d304010 d402010 d601010
          e101010 e509010 e601010 f101010 a101050""".split()


class Start(warp.Game):
    word = tour.Tour.word
    look = tour.Tour.look

    def prepare(self, n, key):
        warp.new_game(self, key)
        if n == 23:
            self.route("900 -;6 start;200 -")
            return
        self.window = self.word(tour.TEXT_WINDOW)
        # Advance to the prompt with ordinary button presses. Do not linearize
        # jumps, set flags or override the game's response to the choice.
        for _ in range(360):
            self.advance(40)
            box = self.look()
            if box and box[0] == "choice":
                self.advance(60)
                return
            if box:
                self.advance(6, {"circle"})
        raise RuntimeError(f"no choice at {key:08x}")


def seed(root, n, sha):
    path = root / f"{n:02}"
    path.mkdir(parents=True, exist_ok=True)
    if (path / "log.tsv").exists():
        raise ValueError(f"session exists: {path}")
    g = Start(ISO.resolve(), path / "boot")
    try:
        g.prepare(n, int(KEYS[n - 1], 16))
        g.run.save_state(str((path / "start.ppst").resolve()))
    finally:
        g.close()
    subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "play.py", str(path),
                    "--rom", str(ISO), "--state", str(path / "start.ppst"), "--wait", "20"], check=True)
    (path / "start.txt").write_text(f"{sha} {KEYS[n - 1]}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("numbers", nargs="*", type=int)
    args = parser.parse_args()
    if len(set(args.numbers)) != len(args.numbers) or any(not 1 <= n <= len(KEYS) for n in args.numbers):
        parser.error(f"use unique session numbers from 1 to {len(KEYS)}")
    sha = warp.sha1(ISO)
    with ThreadPoolExecutor(3) as pool:
        jobs = {n: pool.submit(seed, args.root, n, sha) for n in args.numbers or range(1, len(KEYS) + 1)}
        for n, job in jobs.items():
            if job.exception():
                print(n, job.exception(), flush=True)
    sys.exit(any(job.exception() for job in jobs.values()))
