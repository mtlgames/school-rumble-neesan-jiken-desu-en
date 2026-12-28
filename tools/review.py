"""Batch reviews by the review agent (docs/decisions.md D8): prompt = brief + glossary + style + pairs.

    python -X utf8 tools/review.py b004 b005 ...   # work/review/<batch>.txt (pairs) and .tsv (findings), 4 at a time
    python -X utf8 tools/review.py --collect       # write the findings into script/, the doubtful ones to left.tsv

A batch whose findings end in the END line is skipped, so a repeat run does only what is missing.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import batches
from skill import SCRIPTS

SPEC = "codex"
OUT = batches.ROOT / "work/review"


def findings(batch):
    """[(id, severity, problem, English)], or None when the review is missing or incomplete."""
    path = OUT / f"{batch}.tsv"
    lines = path.read_text(encoding="utf-8").replace("`", "").splitlines() if path.exists() else []
    if not any(line.startswith("END") for line in lines):
        return None
    return [row for line in lines if len(row := line.split("\t")) == 4 and ":" in row[0]]


def review(batch):
    if findings(batch) is not None:
        return f"{batch}: already reviewed"
    names = ("docs/reviewer-brief.md", "glossary.md", "docs/style-reference.md", f"work/review/{batch}.txt")
    prompt = "\n\n".join(f"=== {n} ===\n" + (batches.ROOT / n).read_text(encoding="utf-8") for n in names)
    p = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/review_agent.py", SPEC, "--out", str(OUT / f"{batch}.tsv")],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=batches.ROOT)
    rows = findings(batch)
    if rows is None:
        return f"{batch}: FAILED (exit {p.returncode}) {(p.stdout + p.stderr)[-300:]}"
    return f"{batch}: " + ", ".join(f"{sum(r[1] == s for r in rows)} {s}" for s in ("Critical", "Important", "Minor"))


def collect():
    """Apply every finding, Minors too, that passes the line checks and whose line is unchanged since the review; list
    the rest for a decision."""
    entries, terms = batches.index(), batches.glossary()
    new, left = {}, []
    for path in sorted(OUT.glob("b[0-9][0-9][0-9].tsv")):
        rows = [(r[0].lstrip("> ").split()[0], r[1], r[2], r[3].strip()) for r in findings(path.stem) or []]
        done = OUT / f"{path.stem}.applied"
        if done.exists():
            continue
        old, _ = batches.stale([(r[0], r[3]) for r in rows], f"work/review/{path.stem}.txt")
        for i, severity, problem, en in rows:
            bad = batches.problems(entries[i], en, terms) if i in entries else ["unknown id"]
            if (i, en) in old:
                bad.append("English changed since the review")
            if bad:
                left.append(f"{i}\t{severity}\t{problem}\t{en}\t{'; '.join(bad)}")
            else:
                new[i] = en
        done.write_text("")
    batches.merge(new, True)
    if left:
        with (OUT / "left.tsv").open("a", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(left) + "\n")
    print(f"{len(new)} findings applied, {len(left)} left in work/review/left.tsv")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--collect"]:
        collect()
    else:
        for b in sys.argv[1:]:
            if findings(b) is None:
                batches.pairs([b], OUT / f"{b}.txt")
        with ThreadPoolExecutor(4) as pool:
            done = list(pool.map(review, sys.argv[1:]))
        print("\n".join(done))
        sys.exit(any("FAILED" in d for d in done))
