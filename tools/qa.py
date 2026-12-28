"""Phase 8 check: every string and screen of the built disc was shot in the emulator, read back and reviewed.

    python -X utf8 tools/qa.py            # after tools/debug/tour.py, menus.py, sheets.py and the review
    python -X utf8 tools/qa.py init       # after a tour: contact sheets, manifest, reviewer chunks

1. every script block of the build was played as it is now, and every line of it was on screen (tour.py)
2. each of those boxes, name plates and choices shows the text of script/, glyph by glyph (readback.py)
3. the menu tour ran on this very disc (menus.py)
4. every string is on a shot, or docs/text_unshown.tsv says why not (the skill's textcover.py)
5. every contact sheet has an ok verdict (the skill's qa_gate.py)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/debug"))
import tour  # noqa: E402  (first: it settles which iso9660 is imported)
import extract  # noqa: E402
import menus  # noqa: E402
import warp  # noqa: E402

QA = ROOT / "work/qa"
ISO = ROOT / "build/school-rumble-neesan-jiken-desu_en.iso"
PY = [sys.executable, "-X", "utf8"]
SKILL = [*PY, str(ROOT / "tools/skill.py")]
MANIFEST, VERDICTS = QA / "manifest.tsv", QA / "verdicts"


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
    for row in rows["unlock"]:
        out[row["id"]] = "clear/clear"
    shots = {0x44f94: "pause_prompt/pause2", 0x44fb4: "title_prompt/title", 0x45028: "save/checking",
             0x450d0: "confirm/confirm", 0x450f4: "save/save", 0x4512c: "save/saved"}
    for row in rows["pause"] + rows["save_prompt"]:
        at = row["offset"]
        out[row["id"]] = shots.get(at, f"p{at:x}/p{at:x}")
    return out


def cover():
    """Write what textcover.py reads: a number for every English string, and the numbers that are on a shot."""
    ids, seen = {}, set()
    for path in sorted(extract.SCRIPT_DIR.rglob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["en"]:
                ids[row["id"]] = len(ids) + 1
                if path.parent.name == "srp":
                    shown = tour_slots(path.stem)
                    if shown.intersection(row["slots"]):
                        seen.add(row["id"])
    seen |= {i for i, shot in boot_shots().items() if (QA / "menus" / f"{shot}.png").exists()}
    folder = QA / "cover"
    folder.mkdir(exist_ok=True)
    (folder / "strings.tsv").write_text("".join(f"{i}\t{n:x}\n" for i, n in ids.items()), encoding="utf-8")
    (folder / "log.txt").write_text("".join(f"TEXT {ids[i]:x}\n" for i in sorted(seen) if i in ids), encoding="utf-8")
    return folder


def tour_slots(key):
    """Slots on the shots of a block: a dialogue slot, and the name plate stored right before it."""
    path = QA / "tour" / key / "shown.tsv"
    if not path.exists():
        return set()
    lines = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]
    return {int(s) for _, _, s in lines} | {int(s) - 1 for _, kind, s in lines if kind == "dialogue"}


def played():
    """Blocks of the build whose last tour ran on other text, or that miss a line."""
    bad = []
    for key, block in tour.read_script(ISO).items():
        if want := key and tour.shows(block):
            folder = QA / "tour" / f"{key:08x}"
            if not tour.current(QA / "tour", key, block):
                bad.append(f"{key:08x}: not played as it is now")
            elif len(want) != sum(1 for _ in (folder / "shown.tsv").open(encoding="utf-8")) - 1:
                bad.append(f"{key:08x}: lines missing")
    return bad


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
    steps = [[*PY, "tools/debug/sheets.py"],
             [*SKILL, "qa_gate.py", "init", str(MANIFEST), str(QA / "sheets"), "--glob", "*.png", "--build", str(ISO),
              "--text-src", "script/**", "--ignore", "docs/**", "work/**", "tests/**", "*.md", ".*/**", "tools/debug/**",
              "tools/qa.py"],
             [*SKILL, "qa_gate.py", "todo", str(MANIFEST), str(VERDICTS), "--out-dir", str(QA / "chunks")]]
    for cmd in steps:
        if code := subprocess.run(cmd, cwd=ROOT).returncode:
            sys.exit(code)


def main():
    if sys.argv[1:] == ["init"]:
        return init()
    sha = warp.sha1(ISO)
    stale = [n for n in [*menus.ROUTES, *menus.MEASURED] if not menus.current(n, sha, QA / "menus")]
    bad = report("every block played", played()) + report("menu tour on this disc", stale)
    bad += step("text read back", [*PY, "tools/debug/readback.py"])
    folder = cover()
    bad += step("every string shown", [*SKILL, "textcover.py", str(folder), str(folder / "strings.tsv"),
                                       "--waive", "docs/text_unshown.tsv"])
    bad += step("every sheet reviewed", [*SKILL, "qa_gate.py", "check", str(MANIFEST), str(VERDICTS),
                                         "--polish", "docs/polish.md"])
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
