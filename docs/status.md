# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check, not started.
- **Phase 6 done:** all 23,061 rows are handled and `batches.py lint` finds 0 problems. Codex reviewed all 114
  batches, then read every one of the 23 chapters in story order (`tools/review.py`, `--story`). The phase review found
  that reading unsafe, so the chapter files now follow the script's bytecode (`tools/flow.py`: slot order, active speaker,
  routes and where they rejoin) and all 23 were read again until each had an ok verdict on its current text. A verdict
  only comes from a reading; open Minors are in `docs/polish.md`.
  Every picture listed in `docs/re/graphics.md` is redrawn (181 archive pictures, 2 XMB pictures), with the signs in
  backgrounds and event pictures (`gfx/signs.tsv`) and the two opening-movie scenes with Japanese (`tools/movie.py`).
- **What exists:** `tools/build.py` makes the English ISO: text through `tools/fit.py` and `tools/inject.py`, pictures
  through `tools/gfx.py`, the movie through `tools/movie.py` (ffmpeg with libx264). 15 pictures outgrew their sectors and
  sit at the end of `peta.ptd`. Seen in PPSSPP: opening movie, title,
  options, extras, pause menu, relationship chart, credits, dialogue, thoughts, choices, chapter openings, Sarah's story
  (13 scenes in `work/qa/en/`).
- **Editing text:** one `id<TAB>English` file, `batches.py fix FILE --dry`, then `fix FILE --since none`. A changed
  chapter loses its story verdict: `review.py --story` reads only the changed ones again.
- **Next (phase 7):** set its check in `docs/status.json` (lint, control codes, `romdiff.py` against allowed ranges),
  work through `docs/polish.md`. Phase 8 must look at the pictures not yet seen in the game: signs, names on the voice and viewpoint screens,
  option pages SOUND/VOICE/ETC, chapter cards 1-6, phone portraits, shouts, "Secret" tile, ticket icon, Sarah's banner. `warp.py regen NAME --iso build/..._en.iso --out work/qa/en` shoots a row of
  `tools/debug/scenes.tsv`; `tools/debug/film.py BLOCK` shoots a scene line by line. Chapter title cards of chapters 2-6
  are not a row yet (the warp happens after chapter 1's card).
- **Earlier phases:** 5 measured 23 text boxes (`docs/re/widths.md`, `docs/boxes.tsv`); 4 extracted the script
  (`docs/re/script.md`, `docs/re/eboot.md`); 3 rebuilds the disc byte for byte (`build.py --identity`); 2 made the warp
  tool; 1 is the recon in `docs/re/`.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - 66 staff names in the credits have readings nobody could source (note `?` in `gfx/credits.tsv`); the most common
    reading is used. Corrections welcome.
  - Agent defaults to confirm: D10 to D12 in `docs/decisions.md` (no quote marks around speech, the subtitle "Sis, We've
    Got a Case!", English nicknames).
  - The good-luck character 寿 on a teacup in the opening movie is left as is (D13). OK to keep?
  - The changed movie plays in PPSSPP; nobody has tried it on a real PSP.
  - Keyboard input in the windowed emulator is not tested (unattended run).
