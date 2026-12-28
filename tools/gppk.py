"""GPPK: the game's run-length container. Header 'GPPK', u32 header size (0x10), u32 output size, u32 0x300, then tokens.

    c >> 6 == 0: literal run of n+1 bytes          (n = c & 0x3f)
    c >> 6 == 1: (c & 0x3f)+1 byte pattern, repeated (next byte)+1 times, then the pattern
    c >> 6 == 2: no-op
    c >> 6 == 3: prefix: ext = (c & 0x3f) + 0x40, applies to the next token's count: ext + (count << 6)
"""
import re
import struct

SECTOR = 0x800
MAX_LITERAL = 64 + 64 * 64
MAX_REPEAT = 64 + 256 * 64


def decompress(data, pos=0, *, layout=None):
    """Return (output, end position). Optionally log run lengths for exact recompression.

    Each run gives (bytes stored, repeat count or zero for a literal, extended count flag).
    A repeat of 65..256 can be written with or without a prefix.
    """
    assert data[pos:pos + 4] == b"GPPK", "not a GPPK block"
    hdr, size = struct.unpack_from("<II", data, pos + 4)
    p, out = pos + hdr, bytearray()
    while len(out) < size:
        c = data[p]
        p += 1
        ext = 0
        if c >> 6 == 3:
            ext = (c & 0x3F) + 0x40
            c = data[p]
            p += 1
        kind, n = c >> 6, c & 0x3F
        if kind == 0:
            count = (ext + (n << 6) if ext else n) + 1
            if layout is not None:
                layout.append((count, 0, bool(ext)))
            out += data[p:p + count]
            p += count
        elif kind == 1:
            b = data[p]
            p += 1
            times = (ext + (b << 6) if ext else b) + 1
            if layout is not None:
                layout.append((n + 1, times, bool(ext)))
            out += data[p:p + n + 1] * times
            p += n + 1
        elif kind == 2:
            if layout is not None:
                raise ValueError(f"unexpected no-op at {p - 1:#x}")
        else:
            raise ValueError(f"bad token {c:#x} at {p - 1:#x}")
    assert len(out) == size, (len(out), size)
    return bytes(out), p


# Choose short patterns first. A one-byte run needs at least three copies to save space.
RUN = re.compile(rb"(.)\1\1+|(.{2,64}?)\2+", re.DOTALL)


def runs(data):
    """Greedy layout for changed members, splitting counts at the format limits."""
    pos = 0
    for match in RUN.finditer(data):
        while pos < match.start():
            n = min(MAX_LITERAL, match.start() - pos)
            yield n, 0, n > 64
            pos += n
        width = len(match[1] or match[2])
        while pos < match.end():
            count = min(MAX_REPEAT, (match.end() - pos) // width)
            yield width, count, count > 256
            pos += count * width
    while pos < len(data):
        n = min(MAX_LITERAL, len(data) - pos)
        yield n, 0, n > 64
        pos += n


def relayout(layout, old, new):
    """The original's layout for an edit of the same size: only the runs that hold a changed byte are split anew."""
    pos = 0
    for width, times, extended in layout:
        end = pos + width * (times or 1)
        if old[pos:end] == new[pos:end]:
            yield width, times, extended
        else:
            yield from runs(new[pos:end])
        pos = end


def compress(data, *, layout=None):
    """Encode fresh tokens and payload bytes from the unpacked member."""
    out = bytearray(struct.pack("<4sIII", b"GPPK", 16, len(data), 0x300))
    pos = 0
    for width, times, extended in runs(data) if layout is None else layout:
        count = (times or width) - 1
        if extended:
            out.append(0xc0 | (count & 63))
            count = (count >> 6) - 1
        if times:
            out.append(0x40 | (width - 1))
        out.append(count)
        out.extend(data[pos:pos + width])
        pos += width * (times or 1)
    if pos != len(data):
        raise ValueError(f"run layout covers {pos} bytes, expected {len(data)}")
    return bytes(out)


def repack(data, replacements=None):
    """Rebuild peta.ptd, keeping raw members in place. Edits are keyed by original byte offset."""
    edits = dict(replacements or {})
    out = bytearray()
    members = 0
    for pos in range(0, len(data), SECTOR):
        if data[pos:pos + 4] != b"GPPK":
            continue
        if pos < len(out):
            raise ValueError(f"overlapping member at {pos:#x}")
        out.extend(data[len(out):pos])
        layout = [] if pos not in edits else None
        raw, end = decompress(data, pos, layout=layout)
        raw = edits.pop(pos, raw)
        packed = compress(raw, layout=layout)
        limit = end + (-end % SECTOR)
        if pos + len(packed) > limit:
            raise ValueError(f"member {pos:#x} exceeds its slot by {pos + len(packed) - limit} bytes")
        if layout is None and decompress(packed) != (raw, len(packed)):
            raise ValueError(f"member {pos:#x} did not roundtrip")
        out.extend(packed)
        out.extend(bytes(limit - len(out)))
        members += 1
    if edits:
        raise ValueError(f"no packed member at {min(edits):#x}")
    out.extend(data[len(out):])
    return bytes(out), members
