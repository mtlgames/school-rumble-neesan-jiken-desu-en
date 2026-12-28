# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build, not started. No build yet.
- **Phase 2 done:** `tools/debug/warp.py` (warp to any script block, `--string BLOCK:MSG` viewer, `regen` of
  `tools/debug/scenes.tsv`: 27 scenes incl. chapters 1-6, menus, credits, cleared-game gallery). PSP has no
  `scene_states.py`. No save editor: warps and mashing reach everything listed. Chapter title cards of chapters
  2-6 are not a row yet (the warp happens after chapter 1's card): needed for phase 8.
- **Done:** phase 0 (setup); phase 1 recon (`docs/re/`): script format and cipher cracked (`tools/srp.py`),
  GPPK unpacker (`tools/gppk.py`), TIM2 renderer (`tools/tim2.py`), ELF disassembler (`tools/elfdis.py`),
  graphics-text survey (`docs/re/graphics.md`).
- **Next:** phase 3: unpack and repack (GPPK compressor still to write, `docs/re/archives.md`), identity test
  byte-identical ISO; set phase 3's `check`.
- **Size of the job:** 16k unique script lines (~440k characters), ~370 EBOOT strings, and a large graphics set
  (106 shout sprites, 5 comment sheets with hundreds of cells).
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking: input was checked headless (`emu.py --selfcheck` plus
  the title menu reacting to Start); keyboard input in the windowed emulator is not tested (unattended run).
