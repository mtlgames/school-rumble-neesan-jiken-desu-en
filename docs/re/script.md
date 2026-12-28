# Script: `USRDIR/sclrmbl.srp`

Parser: `tools/srp.py`. 1110 blocks, 35,983 messages (16,125 unique, about 440k Japanese characters).

## Index (file offset 0, 0x4000 bytes) — verified from the loader at EBOOT 0x2878c

Up to 0x800 entries of 8 bytes: u32 block key, u24 sector (from 0x4000), u8 sector count.
The counts add up to the file size. The first key is zero. A zero sector count ends the index.
`srp.unpack` yields (key, block) pairs in index order. `srp.pack` rebuilds the message tables and
encoded text, then recalculates block sizes and sector positions. **Verified** by the phase 3 identity
build across all 1110 blocks, including the zero padding after each block.

## Block

| Offset | Field |
|---|---|
| 0x00 | magic `BD B8 D7 DD`, u32 0 |
| 0x08 | u32 header size (0x200) |
| 0x0C | u32 used size |
| 0x10 | u8 script count, u8 encrypted (1 in every block), u16 message count |
| 0x14 | u32 code offset, u32 message table offset, u32 text offset |
| 0x20 | u16 text size |
| 0x80 | per script: u32 key, u32 code offset |
| 0x100 | 256-byte cipher table |

Message table: u16 id, u16 offset into the text. Several ids may share one string.

Text cipher (verified: decodes to clean Shift-JIS, table strings cover all 910,279 text bytes; code at
EBOOT 0x2a5c4): `plain[i] = table[((-i) & 0xFF) ^ cipher[i]]`.

Limits to respect: text offsets are u16 (64 KiB per block); sector count is u8 (255). Largest original block
is 11,055 bytes. **Guess**: the block load buffer may be smaller than the u8 limit allows; find it in phase 5.

Free space: none needed. Blocks are addressed through the index, so a rebuilt `.srp` can grow, and the ISO can
take a larger file (`iso9660.patch` moves it to the end).

The code section is bytecode; opcode `23 xx xx` appears to show message `xx xx` (**guess**, from the bytes).

## Runtime (verified with `tools/debug/warp.py`)

- Load base 0x08804000. `call(script key)` at EBOOT 0x28828 (`$a0`), `load(slot, block key)` at 0x2878c (`$a1`);
  one block per key. Keys: 0x0 root (also 0x1), 0x1000000..0x6000000 chapter flows, 0xa/b/c/d/e/f...... scenes.
- A loaded block's text is decrypted in place once (ends at 0x2a618, `$a3` = block), so RAM patches of the table
  or text show as is. Block 0x0 has a developer chapter menu behind a script variable (not reachable; unused).
- Clearing chapter 6 unlocks the gallery and another character's viewpoint.

## Message text

NUL-terminated Shift-JIS. `\n` breaks the line (up to 4 lines, longest original line 31 characters).
Speaker names are separate messages: `【播磨】`.

Control codes, `/` + letter (handler at EBOOT 0x27400, jump table at 0x46048). Argument bytes keep bit 7 set
and carry 7 bits each, so they are never NUL.

| Code | Total bytes | In the script |
|---|---|---|
| `//` | 2 (literal `/`) | no |
| `/K`, `/L` | 2 | 17,775 each, ends most lines (`/K/L`) |
| `/T` + 4 | 6 | 271 |
| `/t` | 2 | 271, closes `/T` |
| `/V` + 2 | 4 | 1 |
| `/W` + 4 | 6 | 1 |
| `/C` + 1 | 3 | no |
| `/A`, `/a`, `/c`, `/v`, `/w`, `/z` | 2 | no |
| `/N` + 2, `/Z` + 4 | — | no (lengths not checked) |

86 messages fail a plain cp932 decode because of `/T` argument bytes: the extractor must tokenize codes first.
