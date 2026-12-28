"""check.py: the repo's one-command check (the pre-commit hook runs it). Runs its steps side by side, prints each
step's result, exits 1 if any step fails.

    python -X utf8 tools/check.py"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]


def steps():
    # This verifies rom.sha1 before exercising both archive writers and comparing the entire disc.
    yield "identity", PY + ["tools/build.py", "--identity"]
    yield "extract", PY + ["tools/extract.py", "check"]
    yield "verify", PY + ["tools/verify.py"]  # lint, polish, English build, disc audit, boxes, Japanese left
    for test in sorted((ROOT / "tests").glob("test_*.py")):
        yield test.name, PY + ["-m", "pytest", "-q", "-p", "no:cacheprovider", str(test)]


def run(step):
    name, cmd = step
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, p.returncode, (p.stdout + p.stderr).strip()


if __name__ == "__main__":
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        for name, code, out in pool.map(run, steps()):
            print(f"{'PASS' if code == 0 else 'FAIL'} {name}")
            if code:
                bad += 1
                print(out)
    sys.exit(1 if bad else 0)
