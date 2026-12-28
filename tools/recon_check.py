"""Phase 1 check: the claims in docs/re/ hold on the unpacked disc (work/disc/).

    python -X utf8 tools/recon_check.py
"""
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))
import gppk  # noqa: E402
import srp  # noqa: E402
import tim2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRP = ROOT / "work/disc/PSP_GAME/USRDIR/sclrmbl.srp"


def main():
    for doc in ("archives", "script", "eboot", "graphics"):
        assert (ROOT / f"docs/re/{doc}.md").stat().st_size > 500, doc

    blocks = srp.blocks(SRP.read_bytes())
    assert len(blocks) == 1110 and sum(b.count for b in blocks) == 35983
    bad = 0
    for b in blocks:
        covered = {}
        for _, at in b.messages:
            end = b.text.index(b"\0", at)
            covered[at] = end + 1 - at
            text = re.sub(rb"/T[\x80-\xff]{4}|/[VW][\x80-\xff]+", b"", b.text[at:end])
            try:
                text.decode("cp932")
            except UnicodeDecodeError:
                bad += 1
        assert sum(covered.values()) == b.text_size, hex(b.pos)
    assert bad == 0, f"{bad} messages do not decode"

    ptd = tim2.PTD.read_bytes()
    packed = [p for p in range(0, len(ptd), 0x800) if ptd[p:p + 4] == b"GPPK"]
    for p in packed:
        gppk.decompress(ptd, p)
    pictures = 0
    for _, data in tim2.pictures():
        tim2.decode(data)
        pictures += 1
    assert (len(packed), pictures) == (1010, 1066), (len(packed), pictures)
    print(f"ok: {len(blocks)} script blocks, {len(packed)} GPPK members, {pictures} pictures")


if __name__ == "__main__":
    main()
