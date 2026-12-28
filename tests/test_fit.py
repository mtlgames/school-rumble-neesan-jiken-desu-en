from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import extract
import fit


def row(jp, box="dialogue", **more):
    return {"id": "x:0", "jp": jp, "box": box, **more}


def test_dialogue_drops_quotes_and_keeps_waits():
    r = row("「あ\nい」{K}{L}")
    assert fit.source(r) == "あい"
    assert fit.final(r, "Ah, I see.") == "Ah, I see.{K}{L}"
    assert fit.final(r, "") == r["jp"]


def test_thought_span_ends_after_the_wait():
    r = row("「あ{T:81808080}い」{K}{L}{t}")
    assert fit.source(r) == "あ{T:81808080}い{t}"
    assert fit.final(r, "A {T:81808080}b{t}") == "A {T:81808080}b{K}{L}{t}"
    with pytest.raises(ValueError):
        fit.final(r, "A {T:81808080}b{t}.")


def test_wrap_limits():
    r = row("「あ」{K}{L}")
    text = "word " * 39 + "end"
    lines = fit.shown(r, text)
    assert len(lines) == 4 and all(len(x) <= 50 for x in lines) and not fit.problems(r, text)
    assert fit.problems(r, "word " * 45)
    # one orphaned word moves to a fuller last line
    assert len(fit.shown(r, "aaaa " * 10 + "bb")[-1]) >= 12
    spans = "{T:81808080}" + "x" * 24 + "{t} {T:82808080}" + "y" * 24 + "{t}"
    assert all(fit.stored(x) + 4 <= fit.LOG_BYTES for x in fit.shown(r, spans))


def test_choice_count_and_slash():
    r = row("Ａ\nＢ{K}{L}", "choice")
    assert fit.problems(r, "One") and not fit.problems(r, "One\\nTwo")
    raw = extract.JP.encode(fit.final(r, "1/2\\nTwo"))
    assert raw == b"1//2\nTwo/K/L"


def test_fixed_slots():
    r = row("、\n", "unlock", max=10, encoding="cp932")
    assert fit.final(r, "Nine char") == "Nine char\n" and not fit.problems(r, "Nine char")
    assert fit.problems(r, "Ten chars!")
