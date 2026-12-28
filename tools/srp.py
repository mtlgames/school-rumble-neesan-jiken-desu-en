"""sclrmbl.srp: the script archive (docs/re/script.md).

Index in the first 0x4000 bytes, then 0x800-aligned blocks. Block header: magic, u32 0, u32 header size (0x200),
u32 used size, u8 scripts (0x10), u8 encrypted (0x11), u16 messages (0x12), u32 code/table/text offsets
(0x14/0x18/0x1C), u16 text size (0x20). 0x80: (key, code offset) per script. 0x100: 256-byte text cipher table.
"""
import struct

MAGIC = b"\xbd\xb8\xd7\xdd"


class Block:
    def __init__(self, data, pos):
        self.pos, b = pos, data[pos:]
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


def blocks(data):
    return [Block(data, p) for p in range(0, len(data), 0x800) if data[p:p + 4] == MAGIC]
