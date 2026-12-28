# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started (phase 0 setup done 2026-12-28). No build yet.
- **Done:** phase 0: repo wired (hooks, `tools/check.py`, `rom.sha1`), PPSSPP and xdelta3 fetched, original boots headless to the title menu with `tools/routes/boot.txt`.
- **Next:** phase 1 recon. Disc (ULJS-00019, 2005) unpacks to `work/disc/`: `USRDIR/peta.ptd` (139 MB) and `sclrmbl.srp` (3.2 MB) are the unknown archives to open first; `v1.a3p`/`v2.a3p` look like voice (guess, from the name), `sr.pmf` is a movie. `SYSDIR/BOOT.BIN` is about the size of the encrypted EBOOT: check whether it is a plain ELF. Text drawn as graphics seen so far: title menu, logo, chapter card. Start on the title menu goes straight to the chapter 1 card.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking: input was checked headless (`emu.py --selfcheck` plus the title menu reacting to Start); keyboard input in the windowed emulator (`tools/ppsspp/`) is not tested, since the run is unattended.
