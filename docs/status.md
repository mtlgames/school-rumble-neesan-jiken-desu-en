# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release, not started.
- **Phase 8 done:** `tools/qa.py` is the gate (its docstring lists what it proves; it needs `work/qa/`, which git ignores).
  `tools/debug/tour.py` played all 1,103 script blocks, both sides of every branch, and shot each of the 17,848 boxes;
  `readback.py` read them back glyph by glyph with 0 differences. `tools/debug/menus.py` shot every other screen from a
  cold boot: menus, prompts, PSP dialogs, unlock notices, 360 manga comments, 245 chart comments, gallery, staff roll,
  movie. Codex judged the contact sheets (`docs/visual-qa-brief.md`). Each redrawn picture is found on a shot by its own
  pixels (`tour.on_shot`) or listed in `docs/pictures_shown.tsv`. Two notes of the phase's reviews are accepted: ink after
  a choice of 32 or more cells is not read back (the band fades out there, and the disc audit compares every string), nor
  is a stray name plate over a thought (we changed no code there).
  Fixed on the way: the Japanese logo in the PSP's save dialog, half `!`/`?` in the sideways comments, thoughts that ran
  under the dialogue box, "Craftsman" for "Curry Chef". Smoke passes on the title menu.
- **Phase 7 done:** `docs/polish.md` fully ticked (fixed or waived), codex re-read the edited chapters until all 23 were
  ok; the last re-read's Minors are not collected (the phase 7 review's Minor, left open). `tools/verify.py` (also run
  by `tools/check.py`, so by the pre-commit hook, ~100 s) = polish ticked, lint, fresh build, then the built disc
  against the original (each edited file equals the original plus only its English fields and redraws, every script slot
  selects its own line, every picture of `gfx/inventory.txt` is in), every originally Japanese row has English (or an
  id in `script/keep_jp.txt`), `boxes.py` on the final English and `jp_left.py` (exceptions: script block 0,
  `tools/jp_known.txt`). The second phase 7 review's three Important findings are fixed, with a test each. A new redraw needs its line in `gfx/inventory.txt`.
- **Phase 6 done:** all 23,061 rows are handled and `batches.py lint` finds 0 problems. Codex reviewed all 114
  batches, then read every one of the 23 chapters in story order (`tools/review.py`, `--story`). The phase review found
  that reading unsafe, so the chapter files now follow the script's bytecode (`tools/flow.py`: slot order, active speaker,
  routes and where they rejoin, each block after every block that leads to it, hidden checks written out as
  comparisons) and all 23 were read again until each had an ok verdict on its current text. A verdict
  only comes from a reading.
  Every picture listed in `docs/re/graphics.md` is redrawn (181 archive pictures, 2 XMB pictures), with the signs in
  backgrounds and event pictures (`gfx/signs.tsv`) and the three opening-movie scenes with Japanese (`tools/movie.py`).
- **What exists:** `tools/build.py` makes the English ISO: text through `tools/fit.py` and `tools/inject.py`, pictures
  through `tools/gfx.py`, the movie through `tools/movie.py` (ffmpeg with libx264). 15 pictures outgrew their sectors and
  sit at the end of `peta.ptd`. Seen in PPSSPP: opening movie, title,
  options, extras, pause menu, relationship chart, credits, dialogue, thoughts, choices, chapter openings, Sarah's story
  (13 scenes in `work/qa/en/`).
- **Editing text:** one `id<TAB>English` file, `batches.py fix FILE --dry`, then `fix FILE --since none`. A changed
  chapter loses its story verdict: `review.py --story` reads only the changed ones again.
- **Next (phase 9):** `tools/release.py` from the skill's `assets/release.py` (xdelta patch, `patchaudit.py`), README with
  the base hashes, four screenshots in `docs/screenshots/`, agent playtesters on every chapter. A text change after
  this: `tour.py` replays its blocks, `menus.py` boots the title once (minutes). A change of a picture, the program or
  the movie: `menus.py` runs whole (about 40 min, mostly waiting for emulator slots). Then `qa.py init` and the review of
  the sheets whose pixels changed. A thought `qa.py` calls unseen may lie under a picture of the block played before:
  delete its folder in `work/qa/tour/` and play that block alone.
- **Earlier phases:** 5 measured 23 text boxes (`docs/re/widths.md`, `docs/boxes.tsv`); 4 extracted the script
  (`docs/re/script.md`, `docs/re/eboot.md`); 3 rebuilds the disc byte for byte (`build.py --identity`); 2 made the warp
  tool; 1 is the recon in `docs/re/`.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - 65 staff names in the credits have readings nobody could source (note `?` in `gfx/credits.tsv`); the most common
    reading is used. Corrections welcome.
  - Agent defaults to confirm: D10 to D12 in `docs/decisions.md` (no quote marks around speech, the subtitle "Sis, We've
    Got a Case!", English nicknames).
  - The changed movie plays in PPSSPP; nobody has tried it on a real PSP.
  - Keyboard input in the windowed emulator is not tested (unattended run).
