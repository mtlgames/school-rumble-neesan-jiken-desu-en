"""GPPK: the game's run-length container. Header 'GPPK', u32 header size (0x10), u32 output size, u32 ?; then tokens.

    c >> 6 == 0: literal run of n+1 bytes          (n = c & 0x3f)
    c >> 6 == 1: (c & 0x3f)+1 byte pattern, repeated (next byte)+1 times, then the pattern
    c >> 6 == 2: no-op
    c >> 6 == 3: prefix: ext = (c & 0x3f) + 0x40, applies to the next token's count: ext + (count << 6)
"""
import struct


def decompress(data, pos=0):
    """Return (output, end position) of the GPPK block at data[pos:]."""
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
            out += data[p:p + count]
            p += count
        elif kind == 1:
            b = data[p]
            p += 1
            times = (ext + (b << 6) if ext else b) + 1
            out += data[p:p + n + 1] * times
            p += n + 1
        elif kind != 2:
            raise ValueError(f"bad token {c:#x} at {p - 1:#x}")
    assert len(out) == size, (len(out), size)
    return bytes(out), p
