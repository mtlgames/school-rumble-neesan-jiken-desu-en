"""Shoot every screen outside the dialogue: menus, option pages, prompts, track lists, comments, chapter cards.

    python -X utf8 tools/debug/menus.py [NAME..] [--iso ISO] --out work/qa/menus [--jobs 4]

Each NAME is one cold boot, so the names run side by side. Shots go to OUT/<name>/. A name already shot with the same
pictures, program and movie (iso.sha1 beside its shots) is skipped; "title" also counts as the smoke test of one ISO. "list" prints the names. Exit 1 if a name fails.
"""
import argparse
import hashlib
import shutil
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build  # noqa: E402  (these before warp: the skill has an iso9660 of its own)
import elfdis  # noqa: E402
import extract  # noqa: E402
import gfx  # noqa: E402
import inject  # noqa: E402
import movie as opening  # noqa: E402  (movie() is a route here)
import measure  # noqa: E402
import warp  # noqa: E402
from PIL import Image  # noqa: E402
from warp import BASE, TITLE  # noqa: E402

COMMENTS, COMMENT, COMMENT_SIZE = 0x4e884, 360, 102     # records in the EBOOT (docs/re/eboot.md)
BUBBLES = 0x43b04                                       # 30 completion messages of 128 bytes
DIALOGS = 0x8e154                                      # pointers to the messages of the system dialog
CARD = 700                                             # member of peta.ptd with chapter 1's title card
PARTS = 6                                              # boots that share the comments
SPRITE = 0x31938                                        # gives sprite $a0 the picture $a1 of the table at 0x4c404
FLAGS = 0x10ae724                                      # seen pictures, dramas, tracks and the script's own
SLIDES, SIGN = range(1016, 1061), 1051                  # members of peta.ptd shown beside the staff roll
CHART, CHARTS = 692, "5015800 5029000 5038000 5045800 5057800".split()      # comment sheets: first member (from 1)
MOVIE = (600, 780, 30), (3900, 3990, 30), (3990, 4020, 5), (4020, 4140, 30)     # logo; before the teacup; it; Hanai
CLEARED = ((0x10ae850, 0x7fffff), (0x10ae854, 0xb07), (0x8eaf4, 0x01010101))    # all tracks, dramas and clear marks
LABELS = 0x22b0                                         # the title screen picks the names of its extras, or "?????"
EXTRA = "6 down;30 -;" * 3 + "6 circle;300 -;"
PAUSE = "900 -;6 start;200 -;"
DOWN, RIGHT, OK = "6 down;30 -;", "6 rtrigger;150 -;", "6 circle;300 -;"


def title(shot, g):
    shot("title", TITLE)
    for i in range(1, 4):               # the red name of an entry comes with the cursor
        shot(f"entry{i}", "6 down;60 -")
    shot("load", DOWN * 2 + "6 circle;330 -")


def options(shot, g):
    shot("page0", TITLE + ";" + DOWN * 2 + "6 circle;260 -")
    for i in range(1, 4):               # TEXT, SOUND, VOICE, ETC
        shot(f"page{i}", "6 down;90 -")


def extras(shot, g):
    g.hook(BASE + LABELS, lambda: cleared(g))
    g.route(TITLE)
    shot("menu", EXTRA)                 # its four entries: gallery, music, scenario and drama
    for i in range(1, 5):
        shot(f"entry{i}", "6 down;60 -")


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
        shot("playing", "6 circle;90 -")
    return play


def chart(view):
    """Every comment of one viewpoint's sheet in the relationship chart: the game picks one by its cell ($s5)."""
    def play(shot, g):
        cells = [int(row) + 16 * int(column) for sheet, column, row, *_ in gfx.rows("comments")
                 if sheet == CHARTS[view]]
        cell = [0]
        g.hook(BASE + 0x1e468, lambda: g.set_reg("a0", CHART + view) if g.reg("a0") == CHART else None)
        g.hook(BASE + 0x1029c, lambda: g.set_reg("s5", cell[0]))
        warp.new_game(g, 0xa101050)
        g.route(PAUSE + "6 circle;400 -")
        for i, cell[0] in enumerate(cells):
            shot(f"{cell[0]:02x}", f"6 {('right', 'left')[i % 2]};54 -")
    return play


def backlog(shot, g):
    """The log of a scene that begins with thoughts: a thinker's name (with a star) is not in it either."""
    warp.new_game(g, 0xa102030)
    g.route("900 -;" + "6 circle;120 -;" * 6)
    shot("log", "6 square;180 -")


def movie(shot, g):
    """The three scenes of the opening movie that were redrawn, from a cold boot without a press."""
    now = 0
    for frames in MOVIE:
        for frame in range(*frames):
            shot(f"{frame:04d}", f"{frame - now} -")
            now = frame


def scenario(shot, g):
    g.route(TITLE)
    cleared(g)
    shot("page", EXTRA + DOWN * 2 + "6 circle;720 -")
    texts = g.ws.mem(BASE + BUBBLES, 30 * 128)
    for i in range(30):                 # each message in turn as the one at 0%, Harima's (6 to 11) on his portrait
        harima = 6 <= i < 12
        measure.write(g, BUBBLES + 128 * 6 * harima, texts[128 * i:128 * i + 128])
        if i not in (6, 12):            # the bubble only changes with the character: to the other one and back
            g.route(DOWN + "6 circle;90 -;6 circle;60 -")
        g.route(DOWN)
        shot(f"{i:03d}", "6 circle;150 -")
        g.route("6 circle;60 -")


def names(shot, g):
    """The scenario page of a finished game: all five names, each chosen in turn."""
    g.route(TITLE)
    measure.write(g, FLAGS, bytes([0xFF]) * 0x150)
    shot("0", EXTRA + DOWN * 2 + "6 circle;720 -")
    for i in range(1, 5):
        shot(str(i), "6 down;90 -")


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


def slide(shot, g):
    """The staff roll with its one slide that has a sign (another viewpoint's) in place of every slide."""
    credits(shot, g, 6, SLIDES)


def credits(shot, g, shots=54, swap=()):
    """The staff roll and the unlock notices after it, from the end of chapter 6."""
    table = struct.unpack_from(f"<{2 * inject.MEMBERS}I", elfdis.BOOT.read_bytes(), inject.TABLE)
    roll = {int(n[8:-4], 16) // 0x800 for n in gfx.inventory() if n.startswith("credits/6")}  # not the © line
    begun = []

    def load():
        member = g.reg("a0") - 1
        if table[2 * member] in roll:
            begun.append(1)
        elif member in swap:
            g.set_reg("a0", SIGN + 1)
    g.hook(BASE + 0x18464, load)
    warp.new_game(g, 0x6000000)
    g.route("120 -;mash 1")
    for _ in range(600):
        if begun:
            break
        g.route("6 down;6 -;6 circle;12 -")
    else:
        raise RuntimeError("the staff roll never came")
    for i in range(shots):
        shot(f"{i:03d}", "200 -")


def scene(name):
    """A row of scenes.tsv, for the screens only a cleared game has."""
    _, key, route, _ = next(row for row in warp.scenes() if row[0] == name)

    def play(shot, g):
        warp.new_game(g, key)
        shot(name, route)
    return play


def phone(member):
    """A portrait on the phone that the tour shows too early or on black, in place of the one of 0a203020."""
    def play(shot, g):
        def swap():
            if g.reg("a0") == 750:
                g.set_reg("a0", member + 1)
        for at in (0x18464, 0x1849c):   # as in card()
            g.hook(BASE + at, swap)
        warp.new_game(g, 0xa203020)
        shot("phone", "900 -;" + "6 circle;150 -;" * 7)
    return play


def pictures(shot, g):
    """The gallery with every picture unlocked; the scene "gallery" has the tiles of the locked ones."""
    _, key, route, _ = next(row for row in warp.scenes() if row[0] == "gallery")
    warp.new_game(g, key)
    steps = route.split(";")                # the last 8 open the gallery from the title
    g.route(";".join(steps[:-8]))
    measure.write(g, FLAGS, bytes([0xFF]) * 0x150)
    shot("1", ";".join(steps[-8:]) + ";600 -")      # the tiles load for a while
    for i in range(2, 6):
        shot(str(i), RIGHT)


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


def unlocks(part):
    """Three of the nine notices after the staff roll: state 21 of the main loop, bit n of $s3 is notice n."""
    def play(shot, g):
        g.hook(BASE + 0x96b8, lambda: g.set_reg("s3", 7 << 3 * part))
        for frames, keys in warp.NEW_GAME:
            g.advance(frames, keys)
        g.route("6 circle;160 -;6 circle;440 -")
        for _ in range(60):             # until the screen goes black between chapter 1's card and the character select
            g.advance(8)
            if max(hi for _, hi in Image.open(g.run.shot("wait.png")).convert("RGB").getextrema()) < 16:
                break
        measure.write(g, 0x8eaf8, 0)
        measure.write(g, 0x8e9c0, 21)
        shot("notices", "120 -")
    return play


def filled(shot, g):
    """Save in the first slot for real, then the save and load lists with it in them."""
    warp.new_game(g, 0xa101050)
    g.route(PAUSE + DOWN + "6 circle;400 -")
    shot("ask", "6 circle;330 -")
    shot("done", "6 circle;400 -")
    shot("back", "6 cross;300 -")
    shot("load", "6 cross;300 -;" + DOWN + "6 circle;400 -")
    shot("load2", "6 circle;200 -")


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


def card(member):
    """A chapter's title card: a new game shows chapter 1's, so its picture is swapped as the game looks it up."""
    def play(shot, g):
        def swap():
            if g.reg("a0") == CARD:
                g.set_reg("a0", member)
        for at in (0x18464, 0x1849c):   # place and size of member $a0 of peta.ptd, counted from 1
            g.hook(BASE + at, swap)
        for frames, keys in warp.NEW_GAME:
            g.advance(frames, keys)
        g.route("6 circle;160 -;6 circle;160 -")
        shot("card", "60 -")
        if member == CARD:
            shot("select", "440 -;6 right;60 -")
    return play


def select(others):
    """The character select of a cleared game. Chapter 1 never offers Eri and Mikoto: their names in place of two."""
    def play(shot, g):
        if others:
            g.hook(BASE + SPRITE, lambda: g.set_reg("a1", others.get(g.reg("a1"), g.reg("a1"))))
        g.route(TITLE)
        cleared(g)
        measure.write(g, FLAGS, bytes([0xFF]) * 0x150)
        shot("0", "6 circle;160 -;6 circle;880 -")
        for i in range(1, 4):
            shot(str(i), "6 right;60 -")
    return play


ROUTES = {"title": title, "options": options, "extras": extras, "music": strip(1, 23), "drama": strip(3, 3),
          "movie": movie, "select": select({}), "select2": select({81: 82, 84: 83}), "log": backlog,
          "pictures": pictures, "scenario": scenario, "names": names, "pause": pause, "pause_options": pause_options,
          "dialogs": dialogs, "filled": filled, "credits": credits, "slide": slide,
          **{f"unlocks{i}": unlocks(i) for i in range(3)}, **{f"chart{i}": chart(i) for i in range(5)},
          **{name: scene(name) for name in ("extra_cleared", "gallery", "ingame_load")},
          **{f"phone{m}": phone(m) for m in (748, 750, 752)},
          **{f"card{i}": card(CARD + i - 1) for i in range(1, 7)},
          "gate": card(107),            # in the story the name plate is always over this picture's sign
          **{f"comments{i}": comments(i) for i in range(PARTS)}}
MEASURED = "locked save confirm title_prompt pause_prompt clear".split() + [f"p{pos:x}" for pos in (
    0x4508c, 0x450b4, 0x450f4, 0x45118, 0x4512c, 0x45150, 0x45170)]
ALIAS = {"title_prompt": "title", "pause_prompt": "pause"}


@lru_cache(None)
def hashes(iso):
    """Of the whole disc, and of the files on it that these screens come from: all we change but the story's script,
    which tour.py plays (verify.py holds everything else to the original disc)."""
    with open(iso, "rb") as src:
        read = build.reader(src)
        files = build.PICTURES, build.EBOOT, extract.SFO, opening.MOVIE,"/PSP_GAME/ICON0.PNG", "/PSP_GAME/PIC1.PNG"
        return warp.sha1(iso), hashlib.sha1(b"".join(map(read, files))).hexdigest()


def current(name, iso, out):
    """Whether the shots in OUT/<name> are all there (the mark lists them) and of this ISO's files. The title is the
    smoke test: it must be of this very ISO."""
    mark = out / name / "iso.sha1"
    made, *shots = mark.read_text().split("\n") if mark.exists() else [""]
    return made == hashes(iso)[name != "title"] and shots != [] and all((out / name / s).exists() for s in shots)


def run(name, iso, out):
    """An error line or None."""
    final = out / name
    if current(name, iso, out):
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
    (work / "iso.sha1").write_text("\n".join([hashes(iso)[name != "title"], *sorted(p.name for p in work.glob("*.png"))]))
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
    hashes(a.iso)                       # once, before the threads
    with ThreadPoolExecutor(a.jobs) as pool:
        bad = [e for e in pool.map(lambda n: run(n, a.iso, Path(a.out)), a.names or known) if e]
    print(*bad, f"{len(bad)} failed", sep="\n")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
