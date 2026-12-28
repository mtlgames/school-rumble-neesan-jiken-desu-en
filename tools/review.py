"""Reviews by the review agent (docs/decisions.md D8): prompt = brief + glossary + style + pairs.

    python -X utf8 tools/review.py b004 b005 ...   # work/review/<batch>.txt (pairs) and .tsv (findings), 4 at a time
    python -X utf8 tools/review.py --collect       # write the findings into script/, the doubtful ones to left.tsv
    python -X utf8 tools/review.py --story         # story pass: every chapter without a current verdict
    python -X utf8 tools/review.py --story-collect # Critical/Important story findings into script/, Minors into
                                                   # docs/polish.md; then refresh the chapters

A batch whose findings end in the END line is skipped, so a repeat run does only what is missing.
"""
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import batches
from skill import SCRIPTS

SPEC = "codex"
OUT = batches.ROOT / "work/review"
STORY = batches.ROOT / "work/qa/story"
POLISH = batches.ROOT / "docs/polish.md"
RULES = ("glossary.md", "docs/style-reference.md")


def findings(path):
    """[(id, severity, problem, English)], or None when the review is missing or incomplete."""
    lines = path.read_text(encoding="utf-8").replace("`", "").splitlines() if path.exists() else []
    if not any(line.startswith("END") for line in lines):
        return None
    rows = [row for line in lines if len(row := line.split("\t")) == 4 and ":" in row[0]]
    return [(r[0].lstrip("> ").split()[0], r[1], r[2], r[3].strip()) for r in rows]


def ask(out, *names):
    prompt = "\n\n".join(f"=== {n} ===\n" + (batches.ROOT / n).read_text(encoding="utf-8") for n in names)
    p = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/review_agent.py", SPEC, "--out", str(out)],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=batches.ROOT)
    rows = findings(out)
    if rows is None:
        return f"{out.stem}: FAILED (exit {p.returncode}) {(p.stdout + p.stderr)[-300:]}"
    return f"{out.stem}: " + ", ".join(f"{sum(r[1] == s for r in rows)} {s}" for s in ("Critical", "Important", "Minor"))


def review(batch):
    out = OUT / f"{batch}.tsv"
    if findings(out) is not None:
        return f"{batch}: already reviewed"
    return ask(out, "docs/reviewer-brief.md", *RULES, f"work/review/{batch}.txt")


def collect(paths, since, polish=False):
    """Apply every finding that passes the line checks and whose line is unchanged since the review; list the rest for
    a decision. since(path) names the pairs file reviewed, or is None: nothing was edited in between. polish: Minors
    are not applied but noted in docs/polish.md, so they don't reopen the chapter."""
    entries, terms = batches.index(), batches.glossary()
    new, left = {}, []
    notes = POLISH.read_text(encoding="utf-8")
    for path in sorted(paths):
        rows, done = findings(path), path.with_suffix(".applied")
        if rows is None or done.exists():
            continue
        old = batches.stale([(r[0], r[3]) for r in rows], since(path))[0] if since else []
        for i, severity, problem, en in rows:
            if polish and severity == "Minor":
                note = f'- [ ] {i} - {problem} Suggested: "{en}"\n'
                notes += note if note not in notes else ""
                continue
            bad = batches.problems(entries[i], en, terms) if i in entries else ["unknown id"]
            if (i, en) in old:
                bad.append("English changed since the review")
            if bad:
                left.append(f"{i}\t{severity}\t{problem}\t{en}\t{'; '.join(bad)}")
            else:
                new[i] = en
        done.write_text("")
    batches.merge(new, True)
    POLISH.write_text(notes, encoding="utf-8", newline="\n")
    if left:
        with (OUT / "left.tsv").open("a", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(left) + "\n")
    print(f"{len(new)} findings applied, {len(left)} left in work/review/left.tsv")


def gate(*args):
    return subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/qa_gate.py", *args], capture_output=True, text=True,
                          encoding="utf-8", cwd=batches.ROOT).stdout


def chapters():
    """Write the chapter files again and return the names of those without a current verdict."""
    subprocess.run([sys.executable, "-X", "utf8", batches.__file__, "chapters"], check=True, capture_output=True)
    gate("init", "work/qa/story/manifest.tsv", "work/qa/story/chapters", "--glob", "*.txt")
    lines = gate("todo", "work/qa/story/manifest.tsv", "work/qa/story/verdicts", "--size", "1").splitlines()
    return [line.split("\t")[0] for line in lines if "\t" in line]


def story(name):
    out = STORY / f"reports/{name}.tsv"
    out.unlink(missing_ok=True)  # a failed run must not leave the last reading's report
    out.with_suffix(".applied").unlink(missing_ok=True)
    chapter = STORY / f"chapters/{name}.txt"
    read = hashlib.sha1(chapter.read_bytes()).hexdigest()
    said = ask(out, "docs/story-reviewer-brief.md", *RULES, "docs/synopsis.md", f"work/qa/story/chapters/{name}.txt")
    if "FAILED" not in said:
        if hashlib.sha1(chapter.read_bytes()).hexdigest() != read:
            return f"{name}: FAILED: the chapter changed while it was read"
        ok = not any(r[1] in ("Critical", "Important") for r in findings(out))
        (STORY / f"verdicts/{name}.tsv").write_text(f"{name}\t{'ok' if ok else 'issue'}\t{said}; read sha1 {read}\n",
                                                    encoding="utf-8")
    return said


def run(work, names):
    with ThreadPoolExecutor(4) as pool:
        done = []
        for line in pool.map(work, names):
            print(line, flush=True)
            done.append(line)
    return any("FAILED" in d for d in done)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--collect"]:
        collect(OUT.glob("b[0-9][0-9][0-9].tsv"), lambda p: f"work/review/{p.stem}.txt")
    elif sys.argv[1:] == ["--story"]:
        for d in ("reports", "verdicts"):
            (STORY / d).mkdir(parents=True, exist_ok=True)
        sys.exit(run(story, chapters()))
    elif sys.argv[1:] == ["--story-collect"]:
        collect((STORY / "reports").glob("*.tsv"), None, polish=True)
        # any edited chapter is read again by --story: a verdict only ever comes from a reading of the current text
        print("without a current verdict:", *chapters())
    else:
        for b in sys.argv[1:]:
            if findings(OUT / f"{b}.tsv") is None:
                batches.pairs([b], OUT / f"{b}.txt")
        sys.exit(run(review, sys.argv[1:]))
