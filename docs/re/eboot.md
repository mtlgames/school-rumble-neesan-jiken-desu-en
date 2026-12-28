# Executable

`SYSDIR/BOOT.BIN` is the plain, relocatable ELF, byte-identical to the decrypted `EBOOT.BIN` (verified). The
build patches it and signs it into `EBOOT.BIN` (platform-psp.md).

Disassembler with relocations resolved: `tools/elfdis.py dis|refs|find`.

## Strings

- UTF-8, `.rodata` vaddr 0x458d8..0x45c30 (file 0x45958..0x45cb0): the 9 save-data dialog strings and the save title.
- Shift-JIS, `.rodata` file 0x43890..0x451a4: in-game lines and system messages (e.g. quick save).
- Shift-JIS, `.data` file 0x4e99a..0x575xx: short character comments (`天満次第｡`, half-width punctuation).

About 370 Shift-JIS strings. The exact list, each with its references (`elfdis.Elf.refs`), is phase 4's job:
a naive scan also hits binary data.

## Text-related code

- GPPK decompressor 0x186c8; script loader 0x2878c; text cipher 0x2a5c4; message control codes 0x27400.
