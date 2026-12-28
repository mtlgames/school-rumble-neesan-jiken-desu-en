"""Phase 8 check: every string and screen of the built disc was shot in the emulator, read back and reviewed.

    python -X utf8 tools/qa.py            # after tools/debug/tour.py, menus.py, sheets.py and the review
    python -X utf8 tools/qa.py init       # after a tour: contact sheets, manifest, reviewer chunks

1. the disc holds the texts and pictures as they are in script/ and gfx/ now (verify.py)
2. every script block was played with its text, font and pictures as they are now, every line in order (tour.py)
3. each of those boxes, name plates and choices shows the text of script/, glyph by glyph (readback.py)
4. every screen outside the story was shot from a cold boot with the program, pictures and movie of this disc, and the
   title menu from this very disc, which is the smoke test (menus.py)
5. every redrawn picture is on a shot of a block, or on the shot docs/pictures_shown.tsv names, or is marked unused
6. every string is on a shot, or docs/text_unshown.tsv says why not (the skill's textcover.py)
7. the contact sheets are newer than every shot, and each has an ok verdict (the skill's qa_gate.py)
"""
import json
import os
import re
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/debug"))
import tour  # noqa: E402  (first: it settles which iso9660 is imported)
import build  # noqa: E402
import extract  # noqa: E402
import gfx  # noqa: E402
import inject  # noqa: E402
import menus  # noqa: E402
import verify  # noqa: E402

QA = ROOT / "work/qa"
ISO = ROOT / "build/school-rumble-neesan-jiken-desu_en.iso"
PY = [sys.executable, "-X", "utf8"]
SKILL = [*PY, str(ROOT / "tools/skill.py")]
MANIFEST, VERDICTS = QA / "manifest.tsv", QA / "verdicts"
STARTED = QA / "init.started"           # a shot taken while the sheets are made may miss them


def boot_shots():
    """{id of an executable string: the menu shot that shows it}."""
    rows = {box: json.loads((extract.SCRIPT_DIR / f"boot/{box}.json").read_text(encoding="utf-8")) for box in
            "comment completion drama locked music pause save_os save_prompt save_slot unlock".split()}
    out = {}
    for i, row in enumerate(rows["comment"]):       # comment and reading of one record, one after the other
        out[row["id"]] = f"comments{i // 2 % menus.PARTS}/{i // 2:03d}"
    for i, row in enumerate(rows["music"]):
        out[row["id"]] = f"music/{i:03d}"
    for i, row in enumerate(rows["drama"]):
        out[row["id"]] = f"drama/{i:03d}"
    for i, row in enumerate(rows["completion"]):
        out[row["id"]] = f"scenario/{i:03d}"
    for i, row in enumerate(rows["save_os"][:7]):
        out[row["id"]] = f"dialogs/{i:03d}"
    out[rows["save_os"][8]["id"]] = "save/saved"    # the label beside the save's icon
    out[rows["locked"][0]["id"]] = "locked/locked"
    for i, row in enumerate(rows["unlock"]):
        out[row["id"]] = f"unlocks{i // 3}/notices"
    shots = {0x44f94: "pause_prompt/pause2", 0x44fb4: "title_prompt/title", 0x45028: "save/checking",
             0x450d0: "confirm/confirm"}
    for row in rows["pause"] + rows["save_prompt"]:
        at = row["offset"]
        out[row["id"]] = shots.get(at, f"p{at:x}/p{at:x}")
    return out


def cover():
    """Write what textcover.py reads: a number for every English string, and the numbers that are on a shot."""
    ids, seen = {}, set()
    for path in sorted(extract.SCRIPT_DIR.rglob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if not row["en"] or row["box"] == "speaker" and row["en"].strip().endswith("★"):
                continue        # a thinker's name (with a star) is neither on a plate nor in the log (menu shot log/log)
            ids[row["id"]] = len(ids) + 1
            if path.parent.name == "srp" and tour_slots(path.stem).intersection(row["slots"]):
                seen.add(row["id"])
    seen |= {i for i, shot in boot_shots().items() if (QA / "menus" / f"{shot}.png").exists()}
    folder = QA / "cover"
    folder.mkdir(exist_ok=True)
    (folder / "strings.tsv").write_text("".join(f"{i}\t{n:x}\n" for i, n in ids.items()), encoding="utf-8")
    (folder / "log.txt").write_text("".join(f"TEXT {ids[i]:x}\n" for i in sorted(seen) if i in ids), encoding="utf-8")
    return folder


def shown(key):
    """[(kind, slot)] of the shots of a block, in order."""
    path = QA / "tour" / key / "shown.tsv"
    lines = path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else []
    return [(kind, int(slot)) for _, kind, slot in (line.split("\t") for line in lines)]


@lru_cache(1)
def tour_slots(key):
    """Slots on the shots of a block: a dialogue slot, and the name plate stored right before it."""
    return {s for _, s in shown(key)} | {s - 1 for kind, s in shown(key) if kind == "dialogue"}


def played():
    """Blocks of the build whose last tour ran on other text, or that miss a line."""
    bad = []
    for key, block in tour.read_script(ISO).items():
        if want := key and tour.shows(block):
            if not tour.current(QA / "tour", key, block, tour.looks(ISO)):
                bad.append(f"{key:08x}: not played as it is now")
            elif want != shown(f"{key:08x}"):
                bad.append(f"{key:08x}: lines missing")
    return bad


def unseen():
    """Redrawn pictures on no shot. docs/pictures_shown.tsv: name, then a menu shot or "unused: why"."""
    rows = (ROOT / "docs/pictures_shown.tsv").read_text(encoding="utf-8").splitlines()
    place = dict(line.split("\t") for line in rows if not line.startswith("#"))
    left = gfx.inventory() - {name for name, where in place.items()
                              if where.startswith("unused: ") or (QA / "menus" / f"{where}.png").exists()}
    proof = QA / "proof.tsv"            # by sheets.py, from the pixels of the redraw; checked again here
    for line in proof.read_text(encoding="utf-8").splitlines() if proof.exists() else ():
        name, shot = line.split("\t")
        if name in left and (QA / "tour" / shot).exists() and tour.on_shot(name, QA / "tour" / shot):
            left.remove(name)
    return sorted(left)


def disc():
    """Differences between the built disc and the texts and pictures of this folder."""
    gfx.fresh()                         # a source changed after the build must show as a difference
    with build.ROM.open("rb") as src, ISO.open("rb") as dst:
        return verify.disc_errors(src, dst, inject.english())[0]


def late():
    """Shots taken after the contact sheets were made."""
    made = STARTED.stat().st_mtime if STARTED.exists() and MANIFEST.exists() else 0
    marks = [*(QA / "tour").glob("*/shown.tsv"), *(QA / "menus").glob("[!.]*/iso.sha1")]
    return [f"{p.parent.name}: shot after `qa.py init`" for p in marks if p.stat().st_mtime > made]


def step(name, cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(f"{'PASS' if p.returncode == 0 else 'FAIL'} {name}")
    if p.returncode:
        print(re.sub(r"(?s)^.*?(.{0,3000})$", r"\1", (p.stdout + p.stderr).strip()))
    return p.returncode


def report(name, bad):
    print(f"{'FAIL' if bad else 'PASS'} {name}", *bad[:40], sep="\n")
    return bool(bad)


def init():
    begun = time.time()
    steps = [[*PY, "tools/debug/sheets.py"],
             [*SKILL, "qa_gate.py", "init", str(MANIFEST), str(QA / "sheets"), "--glob", "*.png", "--build", str(ISO),
              "--text-src", "script/**", "--ignore", "docs/**", "work/**", "tests/**", "*.md", ".*/**", "tools/debug/**",
              "tools/qa.py"],
             [*SKILL, "qa_gate.py", "todo", str(MANIFEST), str(VERDICTS), "--out-dir", str(QA / "chunks")]]
    for cmd in steps:
        if code := subprocess.run(cmd, cwd=ROOT).returncode:
            sys.exit(code)
    STARTED.write_text("")              # only now: an interrupted init has made no sheets
    os.utime(STARTED, (begun, begun))
    print("review: python -X utf8 tools/skill.py vqa.py codex work/qa/chunks/chunk_*.txt --verdicts work/qa/verdicts "
          "--brief docs/visual-qa-brief.md --glossary glossary.md")


def main():
    if sys.argv[1:] == ["init"]:
        return init()
    stale = [n for n in [*menus.ROUTES, *menus.MEASURED] if not menus.current(n, ISO, QA / "menus")]
    bad = report("disc as in script/ and gfx/", disc()) + report("every block played", played())
    bad += report("menu tour on this disc", stale) + report("every redrawn picture shown", unseen())
    bad += report("sheets newer than the shots", late())
    bad += step("text read back", [*PY, "tools/debug/readback.py"])
    folder = cover()
    bad += step("every string shown", [*SKILL, "textcover.py", str(folder), str(folder / "strings.tsv"),
                                       "--waive", "docs/text_unshown.tsv"])
    bad += step("every sheet reviewed", [*SKILL, "qa_gate.py", "check", str(MANIFEST), str(VERDICTS),
                                         "--polish", "docs/polish.md"])
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
