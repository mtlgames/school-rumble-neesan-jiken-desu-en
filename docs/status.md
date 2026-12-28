# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translation and graphics redraws, not started.
- **Phase 5 done:** `python -X utf8 tools/marker.py check` passed with 22,716 markers and 44,420
  placements in 23 measured layouts. The signed marker ISO passed PPSSPP smoke in 6.3s and the
  fresh ASCII, dialogue and history crops matched. SHA-1 of this run's marker ISO
  `244f8fa8b4c4889eaf255d95d5b761d743363760`. See `docs/re/widths.md`, `docs/boxes.tsv` and
  `docs/boxes/`. The regular build still produces Japanese. Only the diagnostic build inserts text.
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
- **Next:** Set phase 6's full check. Prepare the glossary, batches, story and graphics manifests
  and agent briefs per the skill. Use `marker.choices` to split the 279 option lists from dialogue
  and root debug rows. Preserve the option count. Use `marker.boxes` and the limits in `docs/boxes.tsv`
  for lint. The comic comments and readings are live text in addition to the relationship art.
  Independent reviews use codex through the skill's review_agent.py.
- **Size of the job:** 16,211 distinct SRP strings including controls, 478 BOOT fields marked todo,
  the XMB title, and a large graphics set
  (106 shout sprites, 5 comment sheets with hundreds of cells).
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking: input was checked headless (`emu.py --selfcheck` plus
  the title menu reacting to Start); keyboard input in the windowed emulator is not tested (unattended run).
