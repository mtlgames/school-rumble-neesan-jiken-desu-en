"""sclrmbl.srp: the script archive (docs/re/script.md).

Index in the first 0x4000 bytes, then 0x800-aligned blocks. Block header: magic, u32 0, u32 header size (0x200),
u32 used size, u8 scripts (0x10), u8 encrypted (0x11), u16 messages (0x12), u32 code/table/text offsets
(0x14/0x18/0x1C), u16 text size (0x20). 0x80: (key, code offset) per script. 0x100: 256-byte text cipher table.
"""
import struct

MAGIC = b"\xbd\xb8\xd7\xdd"
INDEX = 0x4000
SECTOR = 0x800


class Block:
    def __init__(self, data, pos):
        self.pos, b = pos, memoryview(data)[pos:]
        (self.header, self.used, self.scripts, self.encrypted, self.count, self.code_at, self.table_at,
         self.text_at, self.text_size) = struct.unpack_from("<IIBBHIIIH", b, 8)
        self.raw = data[pos:pos + self.used]
        self.code = self.raw[self.code_at:self.table_at]
        # each table entry: u16 id, u16 offset into the text
        self.messages = [struct.unpack_from("<HH", self.raw, self.table_at + 4 * i) for i in range(self.count)]
        text = self.raw[self.text_at:self.text_at + self.text_size]
        if self.encrypted:
            table = self.raw[0x100:0x200]
            text = bytes(table[(-i & 0xFF) ^ c] for i, c in enumerate(text))
        self.text = text

    def pack(self):
        """Serialize the message table and pool. Multiple IDs can share one offset."""
        if len(self.text) > 0xffff:
            raise ValueError(f"block {self.pos:#x}: text exceeds 65535 bytes")
        out = bytearray(self.raw[:self.code_at])
        out.extend(self.code)
        table_at = len(out)
        for msg, offset in self.messages:
            if not 0 <= offset < len(self.text):
                raise ValueError(f"block {self.pos:#x}, message {msg}: invalid offset {offset}")
            out.extend(struct.pack("<HH", msg, offset))
        text_at = len(out)
        if self.encrypted:
            inverse = bytearray(256)
            for i, c in enumerate(out[0x100:0x200]):
                inverse[c] = i
            out.extend(inverse[c] ^ (-i & 255) for i, c in enumerate(self.text))
        else:
            out.extend(self.text)
        struct.pack_into("<IBBHIIIH", out, 0x0c, len(out), self.scripts, self.encrypted,
                         len(self.messages), self.code_at, table_at, text_at, len(self.text))
        return out


def blocks(data):
    return [Block(data, p) for p in range(0, len(data), SECTOR) if data[p:p + 4] == MAGIC]


def unpack(data):
    """Yield (key, block) in index order. The first key is zero, so test the sector count."""
    for key, entry in struct.iter_unpack("<II", data[:INDEX]):
        sectors = entry >> 24
        if not sectors:
            break
        pos = INDEX + (entry & 0xffffff) * SECTOR
        if data[pos:pos + 4] != MAGIC:
            raise ValueError(f"key {key:#x}: no script block at {pos:#x}")
        block = Block(data, pos)
        if block.used > sectors * SECTOR or len(block.raw) != block.used:
            raise ValueError(f"key {key:#x}: truncated block")
        yield key, block


def pack(entries):
    out = bytearray(INDEX)
    for i, (key, block) in enumerate(entries):
        raw = block.pack()
        sector = (len(out) - INDEX) // SECTOR
        count = (len(raw) + SECTOR - 1) // SECTOR
        if i >= INDEX // 8 or sector >= 1 << 24 or count >= 256:
            raise ValueError(f"key {key:#x} does not fit in the script index")
        struct.pack_into("<II", out, i * 8, key, sector | (count << 24))
        out.extend(raw)
        out.extend(bytes(-len(raw) % SECTOR))
    return bytes(out)
