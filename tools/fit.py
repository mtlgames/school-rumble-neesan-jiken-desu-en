"""Turn a script row's English into the exact text the game stores, within the measured boxes (docs/boxes.tsv).

`en` in script/ is the translator's form: one flowing paragraph without the quotes, name brackets, line wraps or the
trailing {K}{L} wait codes. A literal \\n is a break that must stay (options, prompts, a deliberate pause).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN = re.compile(r"\{[^{}\n]*\}")
TAIL = re.compile(r"\{K\}\{L\}(\{t\})?$")
QUOTED = ("dialogue", "debug")
SYMBOLS = "★☆♪"  # in the game's font, two cells each
LOG_BYTES = 63  # the backlog ring holds 64 bytes per line, codes and NUL included (docs/re/widths.md)
# Visible ASCII cells and lines of the common prompt constructor at 0x1736c, by field offset.
PROMPTS = {
    0x44f94: (28, 1), 0x44fb4: (22, 1),
    0x45028: (36, 3), 0x4508c: (38, 1), 0x450b4: (26, 1),
    0x450d0: (32, 1), 0x450f4: (32, 1), 0x45118: (16, 1),
    0x4512c: (32, 1), 0x45150: (30, 1), 0x45170: (26, 2),
}
FIXED = {"speaker": (10, 1), "dialogue": (50, 4), "debug": (50, 4), "choice": (36, 4), "comment": (32, 1),
         "reading": (64, 1), "completion": (28, 3), "music": (31, 1), "drama": (31, 1), "locked": (3, 1),
         "unlock": (44, 1), "save_os": (36, 4)}


def limit(row):
    """(cells per line, lines) of the row's box, or None where nothing is drawn in the game."""
    if row["box"] in ("pause", "save_prompt"):
        return PROMPTS[row["offset"]]
    if row.get("offset") == 0x45cb0 and row["box"] == "save_os":
        return 18, 1
    if row.get("offset") == 0x45c78:  # save title, shown by the system: only its slot limits it
        return None
    return FIXED.get(row["box"])


def cells(text):
    text = TOKEN.sub("", text).replace("%02d", "99")
    return len(text.encode("cp932", "replace"))


def stored(text):
    """Bytes a line takes, with its codes: {T:xxxxxxxx} is 6, every other one 2."""
    return cells(text) + text.count("/") + sum(6 if t.startswith("{T") else 2 for t in TOKEN.findall(text))


def source(row):
    """The Japanese as translators see it: no quotes, brackets, wraps or trailing wait codes."""
    jp = row["jp"]
    if row["box"] == "speaker":
        return jp.strip("【】").strip("\u3000")
    jp = TAIL.sub(lambda m: m[1] or "", jp)
    if row["box"] in QUOTED:
        jp = jp.replace("\n", "")
        body = TOKEN.sub("", jp)
        if body.startswith("「") and body.endswith("」"):
            first, last = jp.index("「"), jp.rindex("」")
            jp = jp[:first] + jp[first + 1:last] + jp[last + 1:]
    return jp.strip("\n").replace("\n", "\\n")


def greedy(words, width):
    lines = [""]
    for word in words:
        joined = f"{lines[-1]} {word}" if lines[-1] else word
        if cells(joined) <= width and stored(joined) + 4 <= LOG_BYTES:
            lines[-1] = joined
        else:
            lines.append(word)
    return lines


def wrap(text, width):
    """Fewest lines, then a last line that isn't one orphaned word where a narrower wrap avoids it."""
    out = []
    for part in text.split("\\n"):
        words = part.split()
        best = greedy(words, width)
        for w in range(width - 1, width - 15, -1):
            if len(best) == 1 or cells(best[-1]) >= 12:
                break
            again = greedy(words, w)
            if len(again) > len(best):
                break
            best = again
        out += best
    return out


def shown(row, en):
    """The lines the box shows."""
    size = limit(row)
    return wrap(en, size[0]) if size and row["box"] in QUOTED else en.split("\\n")


def problems(row, en):
    size = limit(row)
    out = []
    lines = shown(row, en)
    if size:
        width, count = size
        if row["box"] == "choice":
            count = source(row).count("\\n") + 1
            if len(lines) != count:
                out.append(f"needs exactly {count} options, one per line")
        elif len(lines) > count:
            out.append(f"over the box: {len(lines)} lines of {width}, limit {count}")
        out += [f"over the {width} limit: {cells(x)} cells in {x!r}" for x in lines if cells(x) > width]
    if row.get("max"):
        text = final(row, en).replace("{slash}", "/")
        n = len(text.encode("utf-8")) if row["encoding"] == "utf-8" else stored(text)
        if n > row["max"]:
            out.append(f"over the {row['max']}-byte slot: {n}")
    return out


def final(row, en):
    """What the build encodes. Untranslated rows keep the original."""
    if not en:
        return row["jp"]
    if row["box"] == "reading" and en == "-":
        return "\u3000"  # how the game stores "no reading"
    if row["box"] == "speaker":
        return "【" + en + "】"
    text = "\n".join(shown(row, en)).replace("/", "{slash}")
    if tail := TAIL.search(row["jp"]):
        if tail[1]:
            if not text.endswith(tail[1]):
                raise ValueError(f"{row['id']}: must end with {tail[1]}")
            text = text[:-len(tail[1])]
        text += tail[0]
    return text + "\n" if row["jp"].endswith("\n") else text
