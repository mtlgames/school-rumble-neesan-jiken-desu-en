"""Build, gate and package one release (the skill's references/pipeline.md §Release). Never publishes.

    python -X utf8 tools/release.py --version 1.0 [--force]

Stops at the first failure: build, tests, smoke, jp_left, qa_gate on every work/qa/**/manifest.tsv, 4 page
screenshots committed in docs/screenshots/, textcover, boxes, docs/polish.md and docs/bugs.md all ticked,
playtest reports, README.md filled in, debug off, patch, re-apply to the clean original, patchaudit, zip (patch + README).
Adapted from the translate-retro-game skill's assets/release.py.
"""
import argparse
import filecmp
import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]

# ---- CONFIG: this game's files and commands (paths from the repo root) ----
GAME = "School_Rumble_Neesan_Jiken_Desu_EN"
ORIGINAL = "rom/School Rumble - Neesan Jiken Desu!.iso"
BUILT = "build/school-rumble-neesan-jiken-desu_en.iso"
ZIP_README = "docs/release/README.md"
XDELTA = "xdelta3"            # for discs, NDS and images over 16 MiB: path from the repo root, or on PATH;
                              # "xdelta3" also finds fetch_emu.py's tools/xdelta3/xdelta3-<version>.exe
MAX_CARRY_MB = 16             # what a patch may carry of its own (patchaudit.py); raise it only for content the
                              # translation made, with the owner's ruling in docs/decisions.md
# check.py builds both images, runs the tests and invokes verify.py (lint, boxes, jp_left).
# qa.py runs textcover, glyph readback and verify.disc_errors again on the image being
# packaged. Its byte comparison of the executable and scripts excludes any debug code.
STEPS = {
    "build + tests + boxes + jp_left": PY + ["tools/check.py"],
    "smoke": PY + ["{scripts}/emu.py", BUILT, "--out", "work/qa/release-smoke",
                   "--route", "tools/routes/boot.txt", "--smoke", "--timeout", "3600"],
    "disc audit + debug off + textcover": PY + ["tools/qa.py"],
}
# ---- end of CONFIG ----


def sums(path):
    """Size, CRC32 and SHA-1 without loading an entire disc into memory."""
    crc, sha = 0, hashlib.sha1()
    with open(ROOT / path, "rb") as f:
        while chunk := f.read(1 << 24):
            crc, _ = zlib.crc32(chunk, crc), sha.update(chunk)
    return (ROOT / path).stat().st_size, f"{crc:08X}", sha.hexdigest()


def run(name, scripts):
    cmd = [str(c).replace("{scripts}", scripts) for c in STEPS[name]]
    if name == "smoke":
        log = ROOT / "work/qa/release-smoke.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("wb") as f:
            r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
        print(log.read_text(encoding="utf-8", errors="replace")[-1500:])
    else:
        r = subprocess.run(cmd, cwd=ROOT)
    return r.returncode and f"exit {r.returncode}"


def tour(scripts):
    mans = sorted(glob.glob(str(ROOT / "work/qa/**/manifest.tsv"), recursive=True))  # manifest.tsv.retired is skipped
    if not mans:
        return "no work/qa/**/manifest.tsv: run the visual tour and story pass first"
    story = ROOT / "work/qa/story/manifest.tsv"
    if not story.is_file():
        return "missing story review"
    if not (ROOT / "work/qa/manifest.tsv.build").is_file():
        return "missing visual QA build record"
    for cmd in (PY + ["tools/batches.py", "chapters"],
                PY + [f"{scripts}/qa_gate.py", "init", str(story), "work/qa/story/chapters", "--glob", "*.txt"]):
        if subprocess.run(cmd, cwd=ROOT).returncode:
            return f"regenerating the story pass parts failed: {' '.join(map(str, cmd[3:5]))}"
    for m in mans:
        rec = Path(m + ".build")
        named = rec.exists() and (Path(m).parent / rec.read_text(encoding="utf-8").rstrip("\n").split("\t", 1)[-1]).resolve()
        if named and named != (ROOT / BUILT).resolve():
            return f"{os.path.relpath(rec, ROOT)} names {named.name}, not {BUILT}: re-run qa_gate.py init --build <BUILT>"
        if subprocess.run(PY + [f"{scripts}/qa_gate.py", "check", m, str(Path(m).parent / "verdicts")], cwd=ROOT).returncode:
            return f"qa_gate.py check fails on {os.path.relpath(m, ROOT)}"
    scope = subprocess.run(PY + [f"{scripts}/qa_gate.py", "scope", "work/qa/manifest.tsv"],
                           cwd=ROOT, stdout=subprocess.PIPE, text=True)
    if scope.returncode or scope.stdout.strip():
        return f"re-tour required: {scope.stdout[:500]}"


def reports(sha, keys):
    chapters = sorted((ROOT / "work/qa/story/chapters").glob("*.txt"))
    if len(chapters) != len(keys):
        return "playtest starts do not cover the current chapter list"
    # A new release candidate gets its own session directory. Keep the old evidence.
    roots = sorted((ROOT / "work/playtest").glob("*/01/start.txt"), key=lambda p: p.stat().st_mtime)
    base = next((p.parents[1] for p in reversed(roots) if p.read_text().startswith(sha + " ")), None)
    if base is None:
        return f"no playtests for {sha}"
    for n, (key, chapter) in enumerate(zip(keys, chapters), 1):
        if n != len(keys) and f"=== BLOCK {int(key, 16):08x} ===" not in chapter.read_text(encoding="utf-8"):
            return f"wrong playtest block for {chapter.stem}"
        session = base / f"{n:02}"
        for file in ("start.txt", "log.tsv", "0000.png", "0001.png", "report.md"):
            if not (session / file).is_file():
                return f"missing {session / file}"
        if (session / "start.txt").read_text().strip() != f"{sha} {key}":
            return f"{session} was not played on this build"
        report = (session / "report.md").read_text(encoding="utf-8")
        verdicts = re.findall(r"(?im)^verdict:[ \t]*(.*)$", report)
        turns = (session / "log.tsv").read_text().splitlines()
        if (verdicts != ["PASS"] or not report.rstrip().endswith("Verdict: PASS")
                or len(turns) < 2 or not any("circle" in line for line in turns[1:])):
            return f"unfinished playtest: {session}"
        if re.search(r"(?m)^\s*[-*]\s*\[ \]", report):
            return f"resolve and record issues from {session} in docs/bugs.md"
    print(f"{len(chapters)} playtest reports on {sha}")


def playtests(_):
    sys.path.insert(0, str(ROOT / "tools/debug"))
    from playstarts import KEYS
    return reports(sums(BUILT)[2], KEYS)


def pages(scripts):
    sys.path.insert(0, os.path.join(scripts, "hooks"))
    from guard_bash import page_shots
    return page_shots(ROOT)

def polish(_):
    for name in ("docs/polish.md", "docs/bugs.md"):  # play.py --export files the playtester's bugs in the second
        p = ROOT / name
        if not p.is_file():
            return f"missing {name}"
        left = re.findall(r"(?m)^\s*[-*]\s*\[ \].*$", p.read_text(encoding="utf-8"))
        if left:
            return f"{len(left)} unticked in {name}, first: {left[0].strip()}"


def readme(scripts):
    sys.path.insert(0, os.path.join(scripts, "hooks"))
    from guard_bash import PLACEHOLDER
    for name in {"README.md", ZIP_README}:
        if not (ROOT / name).exists():
            return f"no {name}"
        guide = (ROOT / name).read_text(encoding="utf-8")
        if not guide.strip():
            return f"{name} is empty"
        if name == ZIP_README:
            for token in ("{VERSION}", "{BASE}", "{PATCHED}"):
                if token not in guide:
                    return f"{name} needs {token}"
        left = sorted(set(PLACEHOLDER.findall(guide)))
        if left:
            return f"{name} still has template placeholders: {' '.join(f'<{x}>' for x in left[:8])}"


def xdelta():  # Windows resolves a relative exe against the caller's cwd, not ROOT
    local = [ROOT / XDELTA] + sorted((ROOT / "tools/xdelta3").glob("xdelta3*"))
    exe = next((str(p) for p in local if p.is_file()), None) or shutil.which(XDELTA)
    if not exe:
        sys.exit(f"release stopped at patch: no {XDELTA}: run fetch_emu.py xdelta3, or set XDELTA")
    return exe


def make_patch(orig, built, out):
    pins = (ROOT / "rom.sha1").read_text(encoding="utf-8").splitlines()
    want = {line.split()[0].lower() for line in pins if line.strip() and not line.startswith("#")}
    if sums(orig)[2] not in want:
        return f"{orig} is not a dump rom.sha1 pins"
    # Match across the whole disc with a coarse index, including relocated pictures.
    # Omit the header so the patch does not record the local file paths.
    cmd = [xdelta(), "-f", "-e", "-9", "-A=", "-B", str((ROOT / orig).stat().st_size),
           "-W", "67108864", "-I", "0", "-C", "16,8,4,128,16,64,128", "-s", orig, built, str(out)]
    return subprocess.run(cmd, cwd=ROOT).returncode and "patch tool failed"


def reapply(orig, built, patch):
    with tempfile.TemporaryDirectory(dir=patch.parent) as tmp:
        clean, out = Path(tmp, "clean" + Path(orig).suffix), Path(tmp, "out")
        shutil.copy(ROOT / orig, clean)
        cmd = [xdelta(), "-f", "-d", "-B", str(clean.stat().st_size), "-s", str(clean), str(patch), str(out)]
        if subprocess.run(cmd, cwd=ROOT).returncode:
            return "applying the patch failed"
        if not filecmp.cmp(out, ROOT / built, shallow=False):
            return "the patch applied to a clean original does not reproduce the build"


def audit(scripts, orig, built, patch):
    """patchaudit.py: no original data in the patch, verbatim or moved and re-encrypted; no plain PSP EBOOT."""
    cmd = PY + [f"{scripts}/patchaudit.py", str(ROOT / orig), str(patch), "--built", str(ROOT / built),
           "--max-carry", str(MAX_CARRY_MB), "--xdelta", xdelta()]
    return subprocess.run(cmd, cwd=ROOT).returncode and "the patch carries original data (patchaudit.py above)"


def make_zip(patch, zpath, version):
    def ids(path):
        return "{:,} bytes, CRC32 {}, SHA-1 {}".format(*sums(path))
    text = (ROOT / ZIP_README).read_text(encoding="utf-8")
    text = text.replace("{VERSION}", version).replace("{BASE}", ids(ORIGINAL)).replace("{PATCHED}", ids(BUILT))
    if left := sorted(set(re.findall(r"\{[A-Z][A-Z0-9_]*\}|@[A-Z][A-Z0-9_]*@", text))):
        sys.exit(f"release stopped at zip: {ZIP_README} has {' '.join(left)}; only {{VERSION}} {{BASE}} {{PATCHED}} are filled")
    with zipfile.ZipFile(zpath, "w") as z:
        z.write(patch, patch.name)
        z.writestr(Path(ZIP_README).name, text)
    with zipfile.ZipFile(zpath) as z:
        if z.testzip() or z.namelist() != [patch.name, Path(ZIP_README).name]:
            sys.exit("release archive failed verification")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", required=True, help="X.Y, used in the file names")
    ap.add_argument("--force", action="store_true", help="overwrite this version's existing release files")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9]+\.[0-9]+", a.version):
        ap.error("expected a numeric X.Y version")
    out_dir = ROOT / "release"
    stem = f"{GAME}_v{a.version}"
    if (out_dir / f"{stem}.zip").exists() and not a.force:
        sys.exit(f"{stem}.zip already exists: pick a new --version, or --force to overwrite")
    sys.path.insert(0, str(ROOT / "tools"))
    from skill import SCRIPTS
    scripts = SCRIPTS.replace("\\", "/")

    chain = [(n, lambda s, n=n: run(n, s)) for n in STEPS]
    chain += [("qa_gate", tour), ("page_shots", pages), ("playtests", playtests),
              ("polish", polish), ("readme", readme)]
    for name, step in chain:
        print(f"== {name}", flush=True)
        err = step(scripts)
        if err:
            sys.exit(f"release stopped at {name}: {err}")

    package(out_dir, stem, a.version, scripts)


def package(out_dir, stem, version, scripts):
    """The ZIP is the only deliverable. Replace it once after all checks, even on --force."""
    out_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        patch = Path(tmp) / f"{stem}.xdelta"
        archive = Path(tmp) / f"{stem}.zip"
        orig, built = ORIGINAL, BUILT
        for name, step in [("patch", lambda: make_patch(orig, built, patch)),
                           ("re-apply", lambda: reapply(orig, built, patch)),
                           ("audit", lambda: audit(scripts, orig, built, patch))]:
            print(f"== {name} {built}", flush=True)
            err = step()
            if err:
                sys.exit(f"release stopped at {name}: {err}")
        make_zip(patch, archive, version)
        archive.replace(out_dir / archive.name)
        print(f"release/{archive.name}: {patch.name} + {Path(ZIP_README).name}")


if __name__ == "__main__":
    main()
