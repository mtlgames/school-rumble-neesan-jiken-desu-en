"""Translation batches (docs/translator-brief.md): split untranslated text, check translator output, merge it back.

    python -X utf8 tools/batches.py split [--size 3500]   work/tl/bNNN.txt (translator view), bNNN.tsv (ids) and
                                                          build/terms_bNNN.txt for untranslated JP
    python -X utf8 tools/batches.py check [bNNN ...] [--overflow-out FILE]   a batch's output; with no batch, all
                                                          shipped English; FILE: only the lines over their box, for
                                                          a fit agent to shorten and `fix` to apply
    python -X utf8 tools/batches.py merge bNNN ... [--overwrite]   check, then write the English into script/
    python -X utf8 tools/batches.py auto                  fill name plates, punctuation-only lines and repeated lines
    python -X utf8 tools/batches.py fix FILE [--dry] [--since PAIRS]   review fixes, id<TAB>English rows from any
                                                          batches: check, then overwrite (--dry: check only); --since:
                                                          skip and list rows whose English changed after that pairs file
                                                          (default: the work/review/ one FILE is named after, as
                                                          fix_b012.tsv for b012.txt; `--since none` turns it off)
    python -X utf8 tools/batches.py lint                  whole script: check, and every JP line has English or a
                                                          script/keep_jp.txt line "id reason" (the one-command check)
    python -X utf8 tools/batches.py pairs bNNN ... --out FILE [--lang2 FIELD]   reviewer pairs file, +-2 context lines;
                                                          --lang2 also lists each entry's FIELD (the existing translation)
    python -X utf8 tools/batches.py chapters [--synopsis docs/synopsis.md] [--out work/qa/story/chapters]
                                                          one story-pass file per chapter, in story order
    python -X utf8 tools/batches.py fit "text" [--box GROUP | --id ID]   the lines the box shows, against its limit;
                                                          --id: that entry's limit and every check, as check runs them
    python -X utf8 tools/batches.py terms                 names and term families in 2+ batches missing from glossary.md

Copied from the skill's assets/batches.py; the ADAPTER section is this game's text format (layout rules: tools/fit.py).
Translator output: work/tl/bNNN.out.tsv, number<TAB>English (or the full id), every number once, same order.
"""
import hashlib
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fit as box_fit
import flow

ROOT = Path(__file__).resolve().parents[1]
TL = ROOT / "work/tl"
SCRIPT = ROOT / "script"
GLOSSARY = ROOT / "glossary.md"
MAX_ENTRIES = 170
STUB = 6  # a multi-line entry's last line shorter than this is an orphaned word
JAPANESE = re.compile(r"[぀-ヿ一-鿿]")
BLANK = " 　"

# ---- ADAPTER: this game's text format ----
TOKEN = box_fit.TOKEN  # control codes; must survive translation
FREE = set()
VARIABLE = r"%02d"
PRINTF = re.compile(r"%[-+ 0#]*\d*(?:\.\d+)?[cdiouxXeEfgGs]")  # sprintf'd text: EN keeps JP's conversions in order
HONORIFICS = {"さん": "-san", "君": "-kun", "くん": "-kun", "ちゃん": "-chan", "先輩": "-senpai", "先生": "-sensei",
              "様": "-sama"}
NEWLINE = "\\n"  # a kept line break inside en
PADS = set()
LISTS = set()  # option counts are checked in fit.problems
UNSEEN = ("debug", "debug_name")  # developer-only text (docs/re/widths.md)
SPEAKERS = {
    "天満": "Tenma", "播磨": "Harima", "美琴": "Mikoto", "愛理": "Eri", "八雲": "Yakumo", "晶": "Akira",
    "花井": "Hanai", "今鳥": "Imadori", "サラ": "Sarah", "一条": "Ichijo", "絃子": "Itoko", "烏丸": "Karasuma",
    "姉ヶ崎": "Anegasaki", "？？？": "???", "審判": "Referee", "全員": "Everyone", "主人公": "Hero",
    "ヒロイン": "Heroine", "編集者": "Editor", "ドジビロン": "Dojibiron", "職人の声": "Craftsman", "店員": "Clerk",
    "男子生徒": "Schoolboy", "女子生徒": "Schoolgirl", "少女": "Girl", "母親": "Mother", "女性": "Woman",
    "男性": "Man", "メッセージ": "Message", "男の声": "Male Voice", "校内放送": "School PA", "": "",
}
# the two scores of the beach volleyball match, the only variables compared with each other
POINTS = {("var", 11): "Harima's side's points", ("var", 13): "other side's points"}
MARKS = str.maketrans({"…": "...", "！": "!", "？": "?", "、": ",", "。": ".", "～": "", "―": "-", "─": "-", "　": " "})

_LOADED = None
_SLOTS = {}


def docs():
    """(path, doc, entries) per script file. Entries gain _speaker (the name plate in front) and _same (the first
    entry with the same speaker and Japanese); keys starting with _ are never written back."""
    global _LOADED
    if _LOADED is None:
        _LOADED, first = [], {}
        paths = sorted(SCRIPT.rglob("*.json"))
        with ThreadPoolExecutor(16) as pool:  # opening 1,100 files one by one takes 13 s on Windows
            texts = list(pool.map(lambda p: p.read_text(encoding="utf-8"), paths))
        for path, text in zip(paths, texts):
            doc = json.loads(text)
            by_slot = {s: e for e in doc for s in e.get("slots", ())}
            who = ""
            for s in sorted(by_slot):
                e = by_slot[s]
                if e["box"] == "speaker":
                    who = name(e)
                else:
                    e.setdefault("_speaker", who)
            for e in doc:
                if e["box"] in ("dialogue", "choice"):
                    e["_same"] = first.setdefault((e["box"], e["_speaker"], box_fit.source(e)), e["id"])
            _LOADED.append((path, doc, doc))
    return _LOADED


def name(entry):
    jp = box_fit.source(entry)
    return SPEAKERS[jp.rstrip("★").strip("　")] + "★" * jp.endswith("★")


def write_doc(path, doc):
    clean = [{k: v for k, v in e.items() if not k.startswith("_")} for e in doc]
    path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def translatable(entry):
    return entry["status"] in ("todo", "done") and entry["box"] not in UNSEEN


def needs_english(entry):
    return translatable(entry) and not entry["en"]


def automatic(entry):
    """English that needs no translator, or None: name plates and lines of punctuation only."""
    if entry["box"] == "speaker":
        return name(entry)
    text = box_fit.source(entry)
    if entry["box"] != "dialogue" or not re.fullmatch(r"[…！？、。～―─　]+", TOKEN.sub("", text)):
        return None
    text = re.sub("…{3,}", "……\u3000……", text)  # a long silence, not a wall of dots
    return re.sub("(…+)", "...", text).translate(MARKS) or None


def auto():
    """Name plates, punctuation-only lines, then repeats of a line that has English by now."""
    new, english = {}, {e["id"]: e["en"] for _, _, es in docs() for e in es}
    for _, _, entries in docs():
        for e in entries:
            if needs_english(e) and (en := automatic(e) or english.get(e.get("_same"))):
                new[e["id"]] = english[e["id"]] = en
    merge(new, False)


def group_of(entry):
    """Whole script blocks stay in one batch."""
    if "slots" in entry:
        return entry["id"].split(":")[0]
    return "comment" if entry["box"] == "reading" else entry["box"]


def entry_key(entry):
    return entry["id"]


def limit_label(entry):
    size = box_fit.limit(entry)
    if not size or entry["box"] == "dialogue":
        return ""
    return f"{size[0]}x{size[1]}" + (f", {entry['max']} bytes" if entry.get("max") else "")


def lines(en):
    """The English with its kept breaks, one string per line."""
    return TOKEN.sub("", en.replace(NEWLINE, "\n")).split("\n")


def width_problems(entry, en):
    return box_fit.problems(entry, en)


def story(synopsis):
    """[(chapter, [entries in story order])]: each `## heading` of the synopsis with a `scripts: GLOB ..` line (globs
    under script/, in story order)."""
    loaded = {path: entries for path, _, entries in docs()}
    out, heading = [], None
    for line in synopsis.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()  # "Who is who" has no scripts line: no empty chapter to review
        elif heading and line.lower().startswith("scripts:"):
            out.append((heading, []))
            for g in line.split(":", 1)[1].split():
                for path in sorted(SCRIPT.glob(g)):
                    out[-1][1].extend(e for e in loaded[path] if e["box"] != "speaker")
    return out


def when(conditions):
    """Route conditions (tools/flow.py) in words, a choice with its options' English."""
    asked, compared, out = {}, {}, []
    for test, wanted in conditions:
        if test[0] == "pick":
            asked.setdefault(test[1:3], []).append((test[3], wanted))
        elif len(test) == 3:  # what is left of < = > after every test of the same two values: neither > nor < is a tie
            left = {s for s in "<=>" if (s in flow.COMPARE[test[2][1]]) == wanted}
            compared[test[:2]] = compared.get(test[:2], left) & left
        else:
            stack = []
            for t in test:
                if isinstance(t, tuple) and t[0] == "op":
                    b, a = stack.pop(), stack.pop()
                    stack.append(f"{a} {'and' if t[1] == flow.AND else flow.COMPARE[t[1]]} {b}")
                else:
                    stack.append(value(t))
            out.append(f"hidden check: {'' if wanted else 'not '}({stack[0]})")
    for (a, b), left in compared.items():
        sign = "".join(s for s in "<>=" if s in left).replace("<>", "!=")
        out.append(f"hidden check: {value(a)} {sign} {value(b)}")
    for (key, slot), tests in sorted(asked.items()):
        entry = slots(key)[slot]
        options = lines(entry["en"])
        left = [n for n, _ in enumerate(options, 1) if all((n == k) == wanted for k, wanted in tests)]
        out.append(f"choice {entry['id']} = " + " or ".join(f'{n} "{options[n - 1].strip()}"' for n in left))
    return "; ".join(out)


def value(token):
    """A constant, variable or flag of a condition in words."""
    return POINTS.get(token, " ".join(map(str, token))) if isinstance(token, tuple) else str(token)


def slots(key):
    if not _SLOTS:
        _SLOTS.update((path.stem, {s: e for e in entries for s in e["slots"]})
                      for path, _, entries in docs() if path.parent.name == "srp")
    return _SLOTS[f"{key:08x}"]


def told(key):
    """One script block as the player meets it, for the story pass: every showing of a line in slot order with the
    speaker of that moment, and which choice leads where. [(text, is it a script row)]"""
    into, held = flow.routes()
    out = [(f"\n=== BLOCK {key:08x} ===", False)]
    if held[key]:
        out.append((f"ONLY ON THIS ROUTE: {when(sorted(held[key], key=repr))}", False))
    ways = [f"{k:08x}" + (f" [{when(w)}]" if w else "") for k, w in into[key]]
    if len(ways) > 1:
        out.append(("ROUTES REJOIN HERE, after any one of: " + " / ".join(ways), False))
    elif ways:
        out.append((f"after {ways[0]}", False))
    who, inside, seen, by_slot = "", (), {}, slots(key)
    for kind, slot, conditions in flow.walk(key):
        if kind == "next":
            continue
        if conditions != inside:
            out.append((f"--- only if {when(conditions)} ---" if conditions else "--- routes rejoin ---", False))
            inside = conditions
        e = by_slot[slot]
        if e["box"] == "speaker":
            who = name(e)
        elif translatable(e):
            label = who if e["box"] == "dialogue" else e["box"].upper()
            out.append((f">> {e['id']} | {label} | {box_fit.source(e)}\n   {e['en']}", True))
            if seen.setdefault(e["id"], label) != label:
                out.append((f"   (one stored line, one English: said by {seen[e['id']]} above, by {label} here)", False))
    rest = {e["id"]: e for e in by_slot.values() if e["box"] != "speaker" and translatable(e) and e["id"] not in seen}
    return out + [(f">> {i} | {e['box'].upper()}, never shown | {box_fit.source(e)}\n   {e['en']}", True)
                  for i, e in rest.items()]


def encodable(char):
    """ASCII the font draws as itself (0x5C is a yen sign, ~ an overline), or a symbol the original uses."""
    return " " <= char < "~" and char != "\\" or char in box_fit.SYMBOLS


def view(batch):
    """What the translator reads: `number speaker> JP`, blocks marked, repeated lines unnumbered for context."""
    numbers = {e["id"]: n for n, e in enumerate(batch, 1)}
    out = []
    for block in dict.fromkeys(map(group_of, batch)):
        out.append(f"# {block}")
        for _, _, entries in docs():
            if not any(group_of(e) == block for e in entries[:1] + entries[-1:]):
                continue
            for e in entries:
                if group_of(e) != block or e["box"] == "speaker" or not translatable(e):
                    continue
                kind_ = e.get("_speaker", "") if e["box"] == "dialogue" else e["box"].upper()
                size = f" [{label}]" if (label := limit_label(e)) and e["box"] != "choice" else ""
                out.append(f"{numbers.get(e['id'], '-')} {kind_}{size}> {box_fit.source(e)}")
    return "\n".join(out) + "\n"
# ---- end of ADAPTER ----


def kind(char):
    if "぀" <= char <= "ゟ":
        return "hiragana"
    if "゠" <= char <= "ヿ":
        return "katakana"
    if "一" <= char <= "鿿" or char == "々":
        return "kanji"
    return "other"


def has_term(jp, term):
    """term occurs as a whole kana or kanji run: ミン isn't in タイミング, くも isn't in ぼくも."""
    jp = jp.replace(" / ", "")
    if term not in jp:  # past 512 terms re's cache overflows and every call compiles: lint took minutes
        return False
    for m in re.finditer(re.escape(term), jp):
        a, b = m.start(), m.end()
        if (a == 0 or kind(jp[a - 1]) != kind(term[0])) and (b == len(jp) or kind(jp[b]) != kind(term[-1])):
            return True
    return False


def glossary():
    """[(JP forms, EN forms, avoid forms)] from glossary.md's | JP | EN | max | notes | Avoid | tables. The
    "## Phrasing (from play)" table (| Avoid | Prefer | why | from |, humanqa.py rule) gives ([], [prefer], avoid):
    no JP form, so its Avoid applies to every line."""
    rows = []
    if not GLOSSARY.exists():
        return rows
    phrasing = False
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            phrasing = line.strip() == "## Phrasing (from play)"
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if phrasing:
            if line.startswith("|") and cells[0] not in ("Avoid", "") and not set(cells[0]) <= set("-: "):
                rows.append(([], [cells[1]] if len(cells) > 1 and cells[1] else [],
                             [x.strip() for x in cells[0].split("/") if x.strip()]))
            continue
        if line.startswith("|") and len(cells) >= 2 and cells[0] not in ("JP", "") and not set(cells[0]) <= set("-: "):
            # commas too: "Bran, Plann" read as one form never matched, so the Avoid check passed silently
            avoid = [x.strip() for x in re.split(r"[/,]", cells[4]) if x.strip()] if len(cells) > 4 else []
            rows.append(([x.strip() for x in cells[0].split("/")], [x.strip() for x in cells[1].split("/")], avoid))
    return rows


def problems(entry, en, terms):
    """Every rule, on one line of English."""
    jp = box_fit.source(entry)
    if not en.strip():
        return ["empty English"] if TOKEN.sub("", jp).strip(BLANK) else []  # blank padding stays blank
    out = []
    plain = TOKEN.sub("", en.replace(NEWLINE, " "))
    if JAPANESE.search(plain):
        out.append("Japanese left in the English")
    if bad := sorted({c for c in plain if not encodable(c) and c != "\n" and not JAPANESE.match(c)}):
        out.append(f"unencodable characters {bad}")
    if re.search(r"\\u[0-9a-fA-F]{4}", en) or "\t" in en:
        out.append("escape sequence or tab in the English")
    # beet: descs padded with spaces to a measured wrap of 36 split words in a box that wraps at 38
    if re.search(r" {3,}", plain.strip(BLANK)) and not re.search(f"[{BLANK}]{{2,}}", jp):
        out.append("run of spaces inside the English (padding to force a wrap? use the line-break code)")
    want, have = TOKEN.findall(jp), TOKEN.findall(en)
    if want != have:
        return out + [f"control codes differ (same codes, same order): JP {want} EN {have}"]
    if jp.endswith("{t}") and not en.endswith("{t}"):
        return out + ["{t} must stay at the very end"]
    # only where the JP has conversions: elsewhere an English "100%" is plain text (guardian, printed by shot)
    if (fmt := [c[-1] for c in PRINTF.findall(jp)]) and fmt != [c[-1] for c in PRINTF.findall(en)]:
        out.append(f"printf conversions differ: JP {fmt} EN {[c[-1] for c in PRINTF.findall(en)]}")
    if re.search(VARIABLE + r"(st|nd|rd|th)\b", en):
        out.append('ordinal suffix after a variable (write "No. [var]")')
    jp_plain = TOKEN.sub("", jp)
    en_terms = " ".join(TOKEN.sub(lambda m: " " if free(m[0]) else m[0], en).replace(NEWLINE, " ").split()).lower()
    for jps, ens, avoid in terms:
        hit = any(has_term(jp_plain, j) for j in jps)
        if hit and not any(" ".join(e.split()).lower() in en_terms for e in ens):
            out.append(f"glossary: {jps[0]} -> {ens[0]}")
        # only where the JP names the term: "Gang" the English word is no misspelt Gangr (gloria-union-en)
        if not jps:  # a Phrasing rule from play: any case, phrases that start or end in punctuation too
            out += [f"phrasing Avoid: {a}" + (f" (prefer {ens[0]})" if ens else "") for a in avoid
                    if re.search(rf"(?<!\w){re.escape(a)}(?!\w)", en, re.I)]
            continue
        out += [f"glossary Avoid: {a}" for a in avoid if (hit or not any(jps)) and re.search(rf"\b{re.escape(a)}\b", en)]
    # only right after a glossary name: お疲れさん, みなさん, 許さん are no honorifics (52 false hits on guardian);
    # a glossary row for name + honorific (a title: 海賊王様 | Pirate King) rules that pair itself
    names = [j for jps, _, _ in terms for j in jps]
    for jp_form, en_form in HONORIFICS.items():
        if any(n + jp_form in jp_plain and n + jp_form not in names for n in names) and en_form.lower() not in en.lower():
            out.append(f"honorific {jp_form} needs {en_form}")
    if entry.get("box") in LISTS and len(lines(en)) != len(lines(jp)):  # a reflow joined records: blank rows in game
        out.append(f"list has {len(lines(en))} lines, JP {len(lines(jp))}")
        return out + width_problems(entry, en)
    return out + width_problems(entry, en) + (stub(en, jp) if entry["box"] not in box_fit.QUOTED else [])


def free(token):
    return token == NEWLINE or token in FREE or token in PADS or any(f.endswith(":") and token.startswith(f) for f in FREE)


def stub(en, jp=""):
    """An orphaned last word of a wrapped paragraph ("vũ / trụ."). Not one: a line holding a variable (it draws a
    name or number), punctuation only ("...."), a line after a finished sentence, one not starting lowercase (a cry
    "Huh?", a name, a line under a speaker label), or a fixed layout whose JP last line is as short ("Attack / up")."""
    shown = [line.strip() for line in lines(re.sub(VARIABLE, "\0", en)) if line.strip()]
    if len(shown) < 2 or len(shown[-1]) >= STUB:
        return []
    jp_shown = [line.strip(BLANK) for line in lines(jp) if line.strip(BLANK)]
    if len(jp_shown) > 1 and len(jp_shown[-1]) <= STUB:
        return []
    last, prev = shown[-1], shown[-2]
    if "\0" in last or not re.search(r"\w", last) or prev[-1] in ".!?…‼:" or not last[0].islower():
        return []
    return [f"stub last line {last!r}"]


def index():
    result = {}
    for _, _, entries in docs():
        for e in entries:
            key = entry_key(e)
            if key in result:
                raise ValueError(f"duplicate batch key {key!r}: repeated within one file: supply a unique addr or adapt entry_key")
            result[key] = e
    return result


def read_tsv(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def existing():
    return sorted(TL.glob("b[0-9][0-9][0-9].tsv"))


def split(size):
    """Numbers on from the last batch and leaves out ids already batched, so a repeat run can't duplicate work."""
    index()  # reject ambiguous ids before writing any batches
    TL.mkdir(parents=True, exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    taken = {r[0] for p in existing() for r in read_tsv(p)}
    n = max((int(p.stem[1:]) for p in existing()), default=0)
    groups = {}
    pending = {e["id"] for _, _, es in docs() for e in es if needs_english(e)}
    for _, _, entries in docs():
        for e in entries:
            # automatic lines and repeats of a line still waiting are filled by `auto`
            if (needs_english(e) and entry_key(e) not in taken and automatic(e) is None
                    and (e.get("_same", e["id"]) == e["id"] or e["_same"] not in pending)):
                groups.setdefault(group_of(e), []).append(e)
    batches, cur, chars = [], [], 0
    for group in groups.values():
        c = sum(len(TOKEN.sub("", box_fit.source(e))) for e in group)
        if cur and (chars + c > size or len(cur) + len(group) > MAX_ENTRIES):
            batches.append(cur)
            cur, chars = [], 0
        cur += group
        chars += c
    if cur:
        batches.append(cur)
    terms = glossary()
    for batch in batches:
        n += 1
        name = f"b{n:03d}"
        path = TL / f"{name}.tsv"
        if path.exists():
            sys.exit(f"{path} already exists")
        rows = [f"{entry_key(e)}\t{e.get('_speaker', '')}\t{e['box']}\t{limit_label(e)}\t{box_fit.source(e)}" for e in batch]
        path.with_suffix(".txt").write_text(view(batch), encoding="utf-8", newline="\n")
        path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        jps = " ".join(TOKEN.sub("", box_fit.source(e)) for e in batch)
        used = [(j, ens[0]) for jpl, ens, _ in terms for j in jpl if has_term(jps, j)]
        # the user's phrasing rulings (glossary Phrasing table): every batch, checked by check
        never = [f"never write\t{a}" + (f"  (write: {ens[0]})" if ens else "") for jpl, ens, av in terms if not jpl
                 for a in av]
        (ROOT / f"build/terms_{name}.txt").write_text("".join(f"{j}\t{e}\n" for j, e in used)
                                                      + "".join(f"{x}\n" for x in never)
                                                      or "(no glossary terms in this batch)\n", encoding="utf-8", newline="\n")
    print(f"{len(batches)} new batches in {TL}, {len(taken)} ids already batched")


def read_out(batch):
    """[(id, English)] from bNNN.out.tsv, else bNNN.out.json ({"id": "English"}); [] when neither exists."""
    tsv, js = TL / f"{batch}.out.tsv", TL / f"{batch}.out.json"
    if tsv.exists():
        ids = [r[0] for r in read_tsv(TL / f"{batch}.tsv")]
        return [(ids[int(r[0]) - 1] if r[0].isdigit() and 0 < int(r[0]) <= len(ids) else r[0], "\t".join(r[1:]).rstrip())
                for r in read_tsv(tsv)]
    if not js.exists():
        return []
    rows = list(json.loads(js.read_text(encoding="utf-8")).items())
    if bad := [k for k, v in rows if not isinstance(v, str)]:
        sys.exit(f"{js}: values must be strings: {bad[:8]}")
    return rows


def check_batch(batch, entries, terms):
    want = [r[0] for r in read_tsv(TL / f"{batch}.tsv")]
    rows = read_out(batch)
    bad = []
    if [r[0] for r in rows] != want:
        got = [r[0] for r in rows]
        dup = sorted(i for i, c in Counter(got).items() if c > 1)
        bad.append(f"ids differ: missing {sorted(set(want) - set(got))[:8]} extra {sorted(set(got) - set(want))[:8]} "
                   f"duplicate {dup[:8]} (order must match too)")
    number = {eid: n for n, eid in enumerate(want, 1)}
    for eid, en in rows:
        if eid in entries:
            bad += [f"{number.get(eid, '?')} ({eid}): {p}: {en!r}" for p in problems(entries[eid], en, terms)]
    return bad, dict(rows)


def merge(new, overwrite):
    """Refuses to replace different English unless told to, before anything is written."""
    if not overwrite:
        for _, _, entries in docs():
            for e in entries:
                if entry_key(e) in new and e.get("en") and e["en"] != new[entry_key(e)]:
                    sys.exit(f"{e['id']} would lose {e['en']!r}: pass --overwrite if that is meant")
    # a repeat follows its first occurrence unless someone gave it its own English
    old = {e["id"]: e["en"] for _, _, es in docs() for e in es}
    for _, _, entries in docs():
        for e in entries:
            first = e.get("_same", e["id"])
            if first != e["id"] and first in new and e["id"] not in new and old[first] and e["en"] == old[first]:
                new = {**new, e["id"]: new[first]}
    changed = 0
    for path, doc, entries in docs():
        touched = False
        for e in entries:
            if entry_key(e) in new and e.get("en") != new[entry_key(e)]:
                e["en"] = new[entry_key(e)]
                e["status"] = "done"
                touched = True
                changed += 1
        if touched:
            write_doc(path, doc)
    print(f"merged: {changed} entries changed")


def check_all(entries, terms, strict):
    """All shipped English; strict (lint) also fails JP with no English unless script/keep_jp.txt lists it."""
    bad = [f"{i}: {p}: {e['en']!r}" for i, e in entries.items() if e.get("en") for p in problems(e, e["en"], terms)]
    if strict:
        path = SCRIPT / "keep_jp.txt"
        rows = [line.split(None, 1) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        keep = {r[0] for r in rows if r and not r[0].startswith("#")}
        bad += [f"keep_jp.txt: {r[0]}: no reason" for r in rows if len(r) == 1 and not r[0].startswith("#")]
        bad += [f"{i}: no English (if meant, add `{i} <reason>` to script/keep_jp.txt)" for i, e in entries.items()
                if needs_english(e) and i not in keep and e["id"] not in keep]
    print(f"{len(entries)} entries, {len(bad)} problems")
    print("\n".join(bad[:200]))
    return 1 if bad else 0


def overflow(path, rows, entries):
    """id, limit, problem, JP, English for each line over its box: the fit agent's whole input, nothing that fits."""
    out = [f"{i}\t{limit_label(entries[i])}\t{'; '.join(w)}\t{box_fit.source(entries[i])}\t{en}" for i, en in rows
           if i in entries and en and (w := width_problems(entries[i], en))]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(r + "\n" for r in out), encoding="utf-8", newline="\n")
    print(f"{len(out)} lines over their box to {path}")


def digest(en):
    return hashlib.sha1(en.encode("utf-8")).hexdigest()[:10]


def stale(rows, since):
    """Rows whose English changed after the pairs file `since` was written (script first, else the batch output it
    showed), and the fresh rest; a row the pairs file didn't cover counts as fresh."""
    seen = dict(r[:2] for r in read_tsv(ROOT / f"{since}.hashes"))
    now = {k: v for p in existing() for k, v in read_out(p.stem)}
    now.update((k, e["en"]) for k, e in index().items() if e.get("en"))
    old = [r for r in rows if r[0] in seen and now.get(r[0], "") != r[1] and digest(now.get(r[0], "")) != seen[r[0]]]
    return old, [r for r in rows if r not in old]


def reviewed(name):
    """The pairs file a fix file's name points to (fix_b012.tsv -> work/review/b012.txt), or None: story, polish and
    term fixes come from no pairs file and are never held back."""
    stems = [p.name[:-len(".txt.hashes")] for p in (ROOT / "work/review").glob("*.txt.hashes")]
    hits = [s for s in stems if re.search(rf"(?<![A-Za-z0-9]){re.escape(s)}(?![A-Za-z0-9-])", Path(name).stem)]
    return f"work/review/{max(hits, key=len)}.txt" if hits else None


def pairs(names, out, lang2=None):
    """Reviewer pairs file: `>> id | JP` / EN for each batch entry, neighbours within 2 lines as context.
    EN is the batch output until the script holds something newer: after a merge and fixes the output is old text."""
    want, new = set(), {}
    for b in names:
        want |= {r[0] for r in read_tsv(TL / f"{b}.tsv")}
        made = max((f.stat().st_mtime for f in TL.glob(f"{b}.out.*")), default=0)
        new.update((k, (v, made)) for k, v in read_out(b))
    text, english = [], {}
    for path, _, entries in docs():
        entries = [e for e in entries if e["box"] != "speaker"]
        keys, edited = [entry_key(e) for e in entries], path.stat().st_mtime
        for k, e in zip(keys, entries):
            v, made = new.get(k, ("", 0))
            english[k] = v if v and (made >= edited or not e.get("en")) else e.get("en") or ""
        show = sorted({j for n, k in enumerate(keys) if k in want for j in range(max(0, n - 2), min(len(keys), n + 3))})
        if show:
            text.append(f"## {path.relative_to(SCRIPT).as_posix()}")
        for j, n in enumerate(show):
            if j and n != show[j - 1] + 1:
                text.append("   ...")
            e, k = entries[n], keys[n]
            who = e.get("_speaker", "") if e["box"] == "dialogue" else e["box"].upper()
            text.append(f"{'>>' if k in want else '  '} {k} {who} | {box_fit.source(e)}")
            text.append(f"   {english[k]}")
            if lang2:
                text.append(f"   [{lang2}] {e.get(lang2, '')}")
    text.append(f"## END - {len(want)} entries")  # reviewers stop after one Read pass; this tells them they did
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    # the English each reviewed line had, so `fix --since` won't put a fix over a line edited after the review
    shown = {k: english.get(k, "") for k in want}
    (out.parent / f"{out.name}.hashes").write_text("".join(f"{k}\t{digest(v)}\n" for k, v in sorted(shown.items())),
                                                   encoding="utf-8", newline="\n")
    print(f"{len(want)} entries to {out}")
    return 0


def chapters(synopsis, out):
    """One file per chapter for the story pass, `>> id | speaker | JP` / EN in story order (story() maps them)."""
    out.mkdir(parents=True, exist_ok=True)
    placed, written = set(), set()
    for n, (name, entries) in enumerate(story(synopsis), 1):
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "chapter"
        path = out / f"{n:02d}_{slug}.txt"
        # script blocks (ids "0a108050:0003") in play order with their routes; everything else as it is stored
        blocks = {int(e["id"][:8], 16) for e in entries if e["id"][8:9] == ":"}
        rows = [row for key in flow.order(blocks) for row in told(key)]
        rows += [(f">> {entry_key(e)} | {e['box'].upper()} | {box_fit.source(e)}\n   {e['en']}", True)
                 for e in entries if translatable(e) and e["id"][8:9] != ":"]
        path.write_text("".join(text + "\n" for text, _ in rows) + f"## END - {sum(r[1] for r in rows)} entries\n",
                        encoding="utf-8", newline="\n")
        placed |= {entry_key(e) for e in entries}
        written.add(path.name)
    lost = [k for k, e in index().items() if translatable(e) and e["box"] != "speaker" and k not in placed]
    stray = sorted(p.name for p in out.glob("*.txt") if p.name not in written)
    print(f"{len(written)} chapters in {out}")
    if stray:
        print(f"warning: old chapter files not written this run: {stray[:8]}")
    if lost:
        print(f"{len(lost)} entries in no chapter (add `scripts:` globs to {synopsis}): {lost[:8]}")
    return 1 if lost or not written else 0


def fit(text, box=None, key=None):
    """Dry run for translators: width per line against the limit of an entry in that box; with key, that entry's
    own limit and every check problems() runs (codes, glossary, stub against its JP), as check would see it."""
    entry = index().get(key) if key else next((e for e in index().values() if e.get("box") == box), None) if box else {}
    if entry is None:
        sys.exit(f"no entry {key!r}" if key else f"no entry has box {box!r}")
    entry = entry or next(e for e in index().values() if e["box"] == "dialogue")
    for line in box_fit.shown(entry, text):
        print(f"{box_fit.cells(line):5}  {line}")
    bad = problems(entry, text, glossary()) if key else width_problems(entry, text)
    print(f"limit {box_fit.limit(entry)}: " + ("; ".join(bad) or "OK"))
    return 1 if bad else 0


def terms():
    """Katakana runs, 『』/「」 names and 弱/中/強, 小/中/大 families in 2+ batches that glossary.md lacks."""
    known = {j for jps, _, _ in glossary() for j in jps}
    seen, tiers = {}, {}
    for p in existing():
        jp = "\n".join(r[-1] for r in read_tsv(p))
        found = {t.strip("・") for t in re.findall(r"[ァ-ヺ][ァ-ヺー・]{2,}", jp)}
        found |= {a or b for a, b in re.findall(r"『([^』\n]{1,12})』|「([^」。、！？…\n]{1,12})」", jp)}
        for t in found - known:
            seen.setdefault(t, set()).add(p.stem)
        for stem, tier in re.findall(r"([ァ-ヺー]{2,}|[一-鿿]{2,})([弱中強小大])", jp):
            tiers.setdefault(stem, {}).setdefault(tier, set()).add(p.stem)
    for stem, by in tiers.items():
        for family in ("弱中強", "小中大"):
            got = [t for t in family if t in by]
            if len(got) > 1 and not any(stem in j for j in known):
                seen[f"{stem}{'/'.join(got)}"] = set().union(*(by[t] for t in got))
    rows = sorted(((len(b), t, sorted(b)) for t, b in seen.items() if len(b) > 1), key=lambda r: (-r[0], r[1]))
    for n, t, b in rows:
        print(f"{t}\t{n} batches\t{' '.join(b[:6])}")
    print(f"{len(rows)} terms in 2+ batches missing from {GLOSSARY.name}")
    return 0


def opt(args, flag, default=None):
    """The value after flag; both leave args."""
    if flag not in args:
        return default
    i = args.index(flag)
    value = args[i + 1]
    del args[i:i + 2]
    return value


def main(argv):
    if "-h" in argv or "--help" in argv:  # also `batches.py split --help`: never run a subcommand by accident
        print(__doc__)
        return 0
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], list(argv[1:])
    if cmd == "split":
        return split(int(args[args.index("--size") + 1]) if "--size" in args else 3500)
    if cmd == "terms":
        return terms()
    if cmd == "auto":
        return auto()
    if cmd == "fit":
        box, key = opt(args, "--box"), opt(args, "--id")
        return fit(" ".join(args), box, key)
    if cmd == "chapters":
        return chapters(ROOT / opt(args, "--synopsis", "docs/synopsis.md"), ROOT / opt(args, "--out", "work/qa/story/chapters"))
    if cmd == "pairs":
        out, lang2 = opt(args, "--out"), opt(args, "--lang2")
        if not out or not args:
            sys.exit(__doc__)
        return pairs(args, ROOT / out, lang2)
    if cmd == "fix":  # a reviewer's corrections across batches: merge takes only whole batches
        dry, since = "--dry" in args, opt(args, "--since")
        names = [a for a in args if a != "--dry"]
        if len(names) != 1:
            sys.exit(__doc__)
        rows = [(r[0], "\t".join(r[1:])) for r in read_tsv(ROOT / names[0])]
        since = since or reviewed(names[0])
        if since and since != "none":
            old, rows = stale(rows, since)
            if old:
                print(f"{len(old)} rows skipped, English changed since {since} was reviewed (review them again; "
                      "--since none writes them anyway):")
                print("\n".join(f"  {i}" for i, _ in old))
        entries, terms_ = index(), glossary()
        bad = [f"{i}: {p}: {en!r}" for i, en in rows
               for p in (problems(entries[i], en, terms_) if i in entries else ["unknown id"])]
        print(f"{names[0]}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        if not bad and not dry:
            merge(dict(rows), True)
        return 1 if bad else 0
    overwrite = "--overwrite" in args
    over = opt(args, "--overflow-out")
    names = [a for a in args if a != "--overwrite"]
    entries, terms_ = index(), glossary()
    if over:
        overflow(ROOT / over, [r for b in names for r in read_out(b)] if names else
                 [(i, e.get("en", "")) for i, e in entries.items()], entries)
    if cmd == "lint" or cmd == "check" and not names:
        return check_all(entries, terms_, cmd == "lint")
    if cmd not in ("check", "merge") or not names:
        sys.exit(__doc__)
    failed = 0
    for batch in names:
        bad, rows = check_batch(batch, entries, terms_)
        failed += bool(bad)
        print(f"{batch}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        if cmd == "merge" and not bad:
            merge(rows, overwrite)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
