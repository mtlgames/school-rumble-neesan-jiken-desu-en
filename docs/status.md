# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started. No build yet.
- **Done:** phase 0 (setup); phase 1 recon (`docs/re/`): script format and cipher cracked (`tools/srp.py`),
  GPPK unpacker (`tools/gppk.py`), TIM2 renderer (`tools/tim2.py`), ELF disassembler (`tools/elfdis.py`),
  graphics-text survey (`docs/re/graphics.md`).
- **Next:** phase 2: reach any scene from a cold boot. Leads: script blocks have 32-bit keys (index of
  `sclrmbl.srp`, loader EBOOT 0x2878c), so a warp can write the wanted key at run time through `psp.py`'s
  WebSocket; the string viewer can follow from the same hook. Start on the title menu goes to the chapter 1 card.
- **Size of the job:** 16k unique script lines (~440k characters), ~370 EBOOT strings, and a large graphics set
  (106 shout sprites, 5 comment sheets with hundreds of cells).
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking: input was checked headless (`emu.py --selfcheck` plus
  the title menu reacting to Start); keyboard input in the windowed emulator is not tested (unattended run).
