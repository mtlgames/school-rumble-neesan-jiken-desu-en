# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build, not started.
- **Phase 4 done:** `python -X utf8 tools/extract.py check` verified all 23,061 source rows against
  the original ISO, including 910,279 bytes of SRP text, 822 BOOT.BIN fields and PARAM.SFO TITLE.
  `tools/check.py` runs this alongside identity and pytest (47 tests). See `docs/re/script.md` for
  IDs and shared slots and `docs/re/eboot.md` for reference addresses and field sizes.
- **Phase 3 done:** `python -X utf8 tools/build.py --identity` rebuilt all 1,110 script blocks and 1,010
  GPPK members from the verified dump. All 1,734,868,992 bytes matched. Headless PPSSPP reached the title
  menu (`work/qa/identity/final.png`). `tools/check.py` runs the identity build and pytest. Both build
  modes still produce the original Japanese game. Edited GPPK members must fit their existing sectors.
- **Phase 2 done:** `tools/debug/warp.py` (warp to any script block, `--string BLOCK:MSG` viewer, `regen` of
  `tools/debug/scenes.tsv`: 27 scenes incl. chapters 1-6, menus, credits, cleared-game gallery). PSP has no
  `scene_states.py`. No save editor: warps and mashing reach everything listed. Chapter title cards of chapters
  2-6 are not a row yet (the warp happens after chapter 1's card): needed for phase 8.
- **Done:** phase 0 (setup); phase 1 recon (`docs/re/`): script format and cipher cracked (`tools/srp.py`),
  GPPK unpacker (`tools/gppk.py`), TIM2 renderer (`tools/tim2.py`), ELF disassembler (`tools/elfdis.py`),
  graphics-text survey (`docs/re/graphics.md`).
- **Next:** Set phase 5's check. Confirm the fonts, buffer sizes and English widths, insert ID markers,
  cold boot and measure every box for the width gate. Check comment and reading fields against the
  comment sheets, debug-only rows and any remaining Japanese. JSON box names are provisional.
- **Size of the job:** 16,211 distinct SRP strings including controls, 478 BOOT fields marked todo,
  the XMB title, and a large graphics set
  (106 shout sprites, 5 comment sheets with hundreds of cells).
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking: input was checked headless (`emu.py --selfcheck` plus
  the title menu reacting to Start); keyboard input in the windowed emulator is not tested (unattended run).
