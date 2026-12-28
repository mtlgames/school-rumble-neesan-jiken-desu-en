# Disc files and archives

Unpacked to `work/disc/` with the skill's `iso9660.py x`. The build reads the verified ISO directly.
`tools/iso9660.py` streams the 20 files in sector order, preserves gaps and rewrites the directory
locations, sizes and volume sector count in both byte orders. Files that outgrow their original sectors
move to the end. **Verified** by comparing every byte of the unedited rebuild with the original ISO
(`python -X utf8 tools/build.py --identity`). Relocation has a synthetic test only.

| File | What |
|---|---|
| `PSP_GAME/SYSDIR/EBOOT.BIN` | `~PSP` executable; decrypts to exactly `BOOT.BIN` (verified: pyeboot, byte compare) |
| `USRDIR/sclrmbl.srp` | script (`script.md`) |
| `USRDIR/peta.ptd` | pictures, fonts, sound effects |
| `USRDIR/v1.a3p`, `v2.a3p` | ATRAC3 voice (RIFF headers) |
| `USRDIR/sr.pmf` | opening movie, 90 s, song only |

## peta.ptd

Members start on 0x800 boundaries. 1010 are GPPK-packed (verified: all decompress to their declared size,
`tools/gppk.py`), others are stored raw (TIM2, PNG, RIFF). **Guess**: the game finds them by an offset table
elsewhere (not located yet, needed if a member grows past its sector slack).

GPPK uses run lengths with no back references. Token format in `tools/gppk.py`, read from the decompressor
at EBOOT 0x186c8 (`tools/elfdis.py dis 0x186c8 200`). **Verified** on all 1010 members by the identity build.
The header is 16 bytes with a final u32 of 0x300. The repacker records run lengths, pattern widths and
prefix choices while expanding each member, then regenerates the tokens, payload and zero sector padding.
Edits use a greedy compressor and a decode check. If a member exceeds its original rounded-up size the
build stops. Raw members keep their original offsets and bytes.

## Pictures

TIM2, version 0x80, one picture per file, PSP-swizzled, mostly 8bpp with a 32-bit CLUT or 32-bit RGBA
(verified: all 1066 render, `tools/tim2.py work/gfx/png`).

## Fonts (T2FP)

Header: `T2FP`, u16 header size 0x20, u16 pixel format (0 = 1bpp, 2 = 4bpp), u16 glyph count, u8 w, u8 h,
u32 map offset, u32 palette offset, u32 glyph data offset. Map: u16 per glyph (character codes).

| peta offset | glyphs | cell |
|---|---|---|
| 0x0 | 280 | 12x12 1bpp |
| 0x1000 | 8076 | 16x16 4bpp |
| 0xf5000 | 917 | 16x16 4bpp |

**Verified**: sizes add up (bytes per glyph 18 / 128 / 128). Both 16px maps use the ASCII codes as
indices. Mirroring slash into the yen cell in both fonts changed the dialogue backslash in PPSSPP
(`../boxes/ascii.png`). See `widths.md`. The individual font selection and non-ASCII maps remain unverified.
