# Script: `USRDIR/sclrmbl.srp`

Parser: `tools/srp.py`. 1,110 blocks, 35,983 table entries, 22,238 stored strings
(16,211 distinct byte strings including command arguments).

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

## Bytecode (verified: all 1,110 blocks parse, every jump and next-block key lands)

`tools/flow.py` reads it and gives the order of play; `batches.py chapters` writes the review files from that.
One byte of opcode, then operands. Handler table at EBOOT 0x46184, expression evaluator 0x2b498, its tokens 0x46338.

- Expression: tokens in postfix order, closed by 0xFF. 0x80..0x84 = a constant of 1 to 5 groups of seven bits, low
  first; 0x88 variable, 0x89 flag; 0xCA >, 0xCB >=, 0xCC <, 0xCD <=, 0xCE =, 0xCF !=, 0xD3 logical and (read from the
  handlers). Variables 11 and 13 are the points in the beach match: Harima's side, the other side.
- 0x02 jump if false (u16 target, expression), 0x03/0x04 jump. Only forward if/else occurs.
- 0x23 show message (speaker, message), 0x20 dialogue, 0x21 choice (answer in variable 1, counted from 1),
  0x24 title (never shown), 0x18 set variable; variable 2 holds the next block, 0x13 calls a block.
- 17,574 dialogue calls and 279 choices. One stored line may be shown by several speakers and on several routes.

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
| `/K`, `/L` | 2 | 17,729 each, ends most lines (`/K/L`) |
| `/T` + 4 | 6 | 359 |
| `/t` | 2 | 359, closes `/T` |
| `/V` + 2 | 4 | 1 |
| `/W` + 4 | 6 | 1 |
| `/C` + 1 | 3 | no |
| `/A`, `/a`, `/c`, `/v`, `/w`, `/z` | 2 | no |
| `/N` + 2, `/Z` + 4 | — | no (lengths not checked) |

Counts above are per physical string, including those with non-CP932 command bytes.

## Extraction and verification

`python -X utf8 tools/extract.py dump` creates only missing files under `script/`. The separate
`check` command regenerates the originals from the SHA-1-verified disc in memory, checks the source
fields and file set against JSON, and compares the re-encoded pools and the repacked SRP byte for byte.
The check rejects gaps, interior pointers and unreferenced trailing text. All 910,279 bytes including
NULs are accounted for. Six chapter-flow blocks have empty tables and empty JSON arrays.

- Each `script/srp/<key>.json` row represents one pool offset. The ID uses hex block key and first
  table index, both in hex. For `warp.py --string` use a hex key and a **decimal** message number.
  For example, `0a101010:000a` becomes `0a101010:10`.
- `slots` lists decimal table positions in order. Reuse the original ID at each position. In 437
  positions after slot zero the original pair is (0,0), so regenerating IDs from positions is unsafe.
  Expand by slot to recover the order of alternating speaker and dialogue messages. Equal Japanese
  at separate offsets keeps separate IDs for context. The six-digit BOOT IDs are file offsets.
- The table codec in `tools/extract.py` reads command bytes before CP932, retaining raw arguments
  as hex in tokens such as `{T:81808080}`. LF is a real newline. No unknown-byte escapes were needed.
  `jp` includes spaces and codes. Edit `en`, `status` and `notes`. Leave `data` alone (command-only
  or blank fields). `keep` marks existing English, numeric track labels and format templates.
- The initial box groups are guesses from syntax. There are 4,388 bracketed names, 121 scene
  titles, 17,724 dialogue rows and five root debug rows including one command-only row.
  The SRP text length limit applies to the pool, so there is no per-row byte limit here.

The unmasked bytecode scan found no multi-character cast name hits and only two-character kana-like
runs (125 hits, e.g. repeated incrementing operand pairs). Of the 1,010 decompressed GPPK members,
1,005 are TIM2, three T2FP and one PNG. The remaining member at 0x10c000 has no kana/name scan hits.
Printed graphics remain in the separate graphics survey. The extraction test cannot detect glyphs
assembled at runtime or prove any row's visibility or box size.
