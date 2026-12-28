# Executable

`SYSDIR/BOOT.BIN` is the plain, relocatable ELF, byte-identical to the decrypted `EBOOT.BIN` (verified).
The current identity build leaves both files untouched.

Disassembler with relocations resolved: `tools/elfdis.py dis|refs|find`.

## Strings

Verified with `tools/extract.py check`. Each range below uses hexadecimal **file offsets** with an
exclusive end. All 822 fields (41,830 bytes including terminators and padding) roundtrip exactly.
The extractor also scans unmasked .rodata and .data for multi-character cast names and kana runs.
It excludes code pointers (e.g. 43890), jump tables, filenames, the save ID and ASCII diagnostics.

| Range | Count | Contents |
|---|---:|---|
| 438bc..43a70 | 23 | Music list, including track 00 |
| 43acc..43ad0 | 1 | Locked entry question mark |
| 43b84..44a84 | 30 | Completion messages, stride 128 |
| 44ab8..44b10 | 5 | Mini drama list, including two numeric labels |
| 44b7c..44cd0 | 9 | Unlock notifications |
| 44f94..44fcc | 2 | Quick-save format and title prompt |
| 45028..451a4 | 9 | In-game save prompts |
| 45754..457b0 | 2 | Empty and occupied save slot formats |
| 45958..45cc4 | 9 | UTF-8 system dialogs (7), title and save label |
| 4608c..460a8 | 2 | Log formats |
| 4650c..4653e | 10 | Debug names, stride 5, including spaces around 晶 |
| 4e934..578a4 | 720 | Two text fields per 102-byte comment record, three non-text bytes per record |

All except the system strings are CP932. Preserve printf specifiers, including `%02d` in the
quick-save message. The slot formats also contain `/C` and escaped slashes. The CP932 glyph 〒
appears where the system text uses ™. Check the font before assigning it a new meaning.

In `script/boot/*.json`, `offset` and `base` are file offsets. `refs` lists ELF **virtual addresses**
of relocation sites pointing to the individual string or indexed array base. Subtract 0x80 from
.rodata file offsets and 0xb0 from .data offsets to get vaddrs. Standalone LO16 relocations
can reuse a register, so `Elf` records them separately. The label load at 0x1ba38 reuses the high
half from 0x1ba30. `max` is slot capacity in bytes excluding NUL. Shorter writes need zero padding.
These are storage limits only. Check fixed-length copies and visible widths before inserting English.

The 0x66 stride and +0x64 link read are visible at 0x16360..0x16378. Each record contains a
34-byte comment and 65-byte reading, followed by one category byte and the two-byte link.
45 readings have text, sometimes positioned by long runs of spaces. The other 315 readings
and two main comments contain only a fullwidth space. The code references the array base.
Which fields appear on screen alongside the pre-rendered comment sheets still needs marker proof.

The XMB title is a separate UTF-8 copy in `PSP_GAME/PARAM.SFO`, extracted to `script/xmb.json`.
The TITLE entry at 0xa4 points to 0x158 with 128 bytes reserved. Update its used length including
NUL when inserting. Leave the system updater's SFO alone.

## Text-related code

- GPPK decompressor 0x186c8; script loader 0x2878c; text cipher 0x2a5c4; message control codes 0x27400.
