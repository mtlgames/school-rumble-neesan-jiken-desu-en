# Disc files and archives

Unpacked to `work/disc/` with `iso9660.py x`.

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
elsewhere (not located yet; needed only if a member grows past its sector slack, check in phase 3/5).

GPPK: run-length only, no back references. Token format in `tools/gppk.py`, read from the decompressor at
EBOOT 0x186c8 (`tools/elfdis.py dis 0x186c8 200`). A compressor is still to be written (phase 3); any valid token
stream decodes, so it need not match the original bytes.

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

**Verified**: sizes add up (bytes per glyph 18 / 128 / 128). **Guess**: the map values are Shift-JIS codes, and
which font draws the dialogue box; phase 5 confirms both.
