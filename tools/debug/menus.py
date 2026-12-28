"""Shoot every screen outside the dialogue: menus, option pages, prompts, track lists, comments, chapter cards.

    python -X utf8 tools/debug/menus.py [NAME..] [--iso ISO] --out work/qa/menus [--jobs 4]

Each NAME is one cold boot, so the names run side by side. Shots go to OUT/<name>/. A name already shot on
this very ISO (iso.sha1 beside its shots) is skipped. "list" prints the names. Exit 1 if a name fails.
"""
import argparse
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import measure
import warp
from warp import BASE, TITLE

COMMENTS, COMMENT, COMMENT_SIZE = 0x4e884, 360, 102     # records in the EBOOT (docs/re/eboot.md)
BUBBLES = 0x43b04                                       # 30 completion messages of 128 bytes
DIALOGS = 0x8e154                                      # pointers to the messages of the system dialog
CARD = 700                                             # member of peta.ptd with chapter 1's title card
PARTS = 6                                              # boots that share the comments
CLEARED = ((0x10ae850, 0x7fffff), (0x10ae854, 0xb07), (0x8eaf4, 0x01010101))    # all tracks, dramas and clear marks
EXTRA = "6 down;30 -;" * 3 + "6 circle;300 -;"
PAUSE = "900 -;6 start;200 -;"
DOWN, RIGHT, OK = "6 down;30 -;", "6 rtrigger;150 -;", "6 circle;300 -;"


def title(shot, g):
    shot("title", TITLE)
    shot("load", DOWN + "6 circle;330 -")


def options(shot, g):
    shot("page0", TITLE + ";" + DOWN * 2 + "6 circle;260 -")
    for i in range(1, 4):               # TEXT, SOUND, VOICE, ETC
        shot(f"page{i}", "6 down;90 -")


def extras(shot, g):
    g.route(TITLE)
    cleared(g)
    shot("menu", EXTRA)
    for i in range(4):
        shot(f"open{i}", "6 circle;400 -")
        shot(f"back{i}", "6 cross;300 -;" + DOWN)


def cleared(g):
    for at, value in CLEARED:
        measure.write(g, at, value)


def strip(row, count):
    """A list shown one entry at a time; R steps to the next."""
    def play(shot, g):
        g.route(TITLE)
        cleared(g)
        shot("000", EXTRA + DOWN * row + "6 circle;720 -")
        for i in range(1, count):
            shot(f"{i:03d}", RIGHT)
    return play


def scenario(shot, g):
    g.route(TITLE)
    cleared(g)
    shot("page", EXTRA + DOWN * 2 + "6 circle;720 -")
    texts = g.ws.mem(BASE + BUBBLES, 30 * 128)
    for i in range(30):                 # each message in turn as the first one, Tenma's at 0%
        measure.write(g, BUBBLES, texts[128 * i:128 * i + 128])
        shot(f"{i:03d}", "6 circle;150 -")
        g.route("6 circle;60 -")


def pause(shot, g):
    warp.new_game(g, 0xa101050)
    shot("menu", PAUSE)
    shot("chart", "6 circle;400 -")
    for i, key in enumerate(("right", "right", "down", "down", "left", "up", "circle")):
        shot(f"chart{i}-{key}", f"6 {key};120 -")


def pause_options(shot, g):
    warp.new_game(g, 0xa101050)
    shot("page0", PAUSE + DOWN * 5 + "6 circle;400 -")
    for i in range(1, 4):
        shot(f"page{i}", "6 down;90 -")


def credits(shot, g):
    """The staff roll and the unlock notices after it, from the end of chapter 6."""
    warp.new_game(g, 0x6000000)
    g.route("120 -;mash 420")
    for i in range(60):
        shot(f"{i:03d}", "200 -")


def scene(name):
    """A row of scenes.tsv, for the screens only a cleared game has."""
    _, key, route, _ = next(row for row in warp.scenes() if row[0] == name)

    def play(shot, g):
        warp.new_game(g, key)
        shot(name, route)
        if name == "gallery":
            for i in range(1, 5):
                shot(f"{name}{i}", RIGHT)
    return play


def dialogs(shot, g):
    """The seven messages the PSP's own dialog shows: state 20 of the save menu shows the third of the table."""
    warp.new_game(g, 0xa101050)
    g.route(PAUSE + DOWN + "6 circle;400 -")
    texts = [int.from_bytes(g.ws.mem(BASE + DIALOGS + 4 * i, 4), "little") for i in range(7)]
    for i, text in enumerate(texts):
        measure.write(g, DIALOGS + 8, text)
        measure.write(g, 0x8f428, 20)
        shot(f"{i:03d}", "90 -")
        g.route("6 cross;150 -")


def comments(part):
    def play(shot, g):
        warp.new_game(g, 0xa101010)
        g.route("900 -")
        for i in range(part, COMMENT, PARTS):
            measure.write(g, 0x8f4e8, BASE + COMMENTS + COMMENT_SIZE * i)
            measure.write(g, 0x8f4e4, 1)
            shot(f"{i:03d}", "50 -")
            g.route("60 -")
    return play


def card(chapter):
    """A chapter's title card: a new game shows chapter 1's, so its picture is swapped as the game looks it up."""
    def play(shot, g):
        def swap():
            if g.reg("a0") == CARD:
                g.set_reg("a0", CARD + chapter - 1)
        for at in (0x18464, 0x1849c):   # place and size of member $a0 of peta.ptd, counted from 1
            g.hook(BASE + at, swap)
        for frames, keys in warp.NEW_GAME:
            g.advance(frames, keys)
        g.route("6 circle;160 -;6 circle;160 -")
        shot("card", "60 -")
        if chapter == 1:
            shot("select", "440 -")
            shot("select2", "6 right;60 -")
    return play


ROUTES = {"title": title, "options": options, "extras": extras, "music": strip(1, 23), "drama": strip(3, 3),
          "scenario": scenario, "pause": pause, "pause_options": pause_options, "dialogs": dialogs,
          "credits": credits, **{name: scene(name) for name in ("extra_cleared", "gallery", "ingame_load")},
          **{f"card{i}": card(i) for i in range(1, 7)},
          **{f"comments{i}": comments(i) for i in range(PARTS)}}
MEASURED = "locked save confirm title_prompt pause_prompt clear".split() + [f"p{pos:x}" for pos in (
    0x4508c, 0x450b4, 0x45118, 0x45150, 0x45170)]
ALIAS = {"title_prompt": "title", "pause_prompt": "pause"}


def current(name, sha, out):
    mark = out / name / "iso.sha1"
    return mark.exists() and mark.read_text() == sha


def run(name, iso, sha, out):
    """An error line or None."""
    final = out / name
    if current(name, sha, out):
        return None
    work = out / f".{name}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    g = None
    try:
        if name in MEASURED:
            measure.tour(ALIAS.get(name, name), iso, work)
        else:
            g = warp.Game(iso, work / "run")

            def shot(label, steps):
                g.route(steps)
                g.run.shot(label + ".png")
                shutil.move(work / "run" / f"{label}.png", work / f"{label}.png")

            ROUTES[name](shot, g)
    except (RuntimeError, OSError, EOFError) as e:
        return f"{name}: {e}"
    finally:
        if g:
            g.close()
            shutil.rmtree(work / "run", ignore_errors=True)
    shutil.rmtree(final, ignore_errors=True)
    (work / "iso.sha1").write_text(sha)
    work.rename(final)
    print(f"{name}: {len(list(final.glob('*.png')))} shots, {time.strftime('%H:%M:%S')}", flush=True)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--iso", default=str(warp.ROOT / "build/school-rumble-neesan-jiken-desu_en.iso"))
    ap.add_argument("--out", default=str(warp.ROOT / "work/qa/menus"))
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    known = [*ROUTES, *MEASURED]
    if a.names == ["list"]:
        sys.exit(print(*known))
    out, sha = Path(a.out), warp.sha1(a.iso)
    with ThreadPoolExecutor(a.jobs) as pool:
        bad = [e for e in pool.map(lambda n: run(n, a.iso, sha, out), a.names or known) if e]
    print(*bad, f"{len(bad)} failed", sep="\n")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
