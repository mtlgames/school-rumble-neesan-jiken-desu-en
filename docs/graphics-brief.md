# Graphics brief - School Rumble: Neesan Jiken Desu! (PSP)

You redraw Japanese text drawn as pictures in English for a fan patch. Work only on the groups named in your dispatch,
one at a time in the order given. Do all the drawing yourself; do not dispatch subagents.

## Read first
1. `tools/gfx.py`: `original(id)` gives the game's picture as RGBA, `disc(name)` a disc PNG, `text()` draws lettering,
   `paste()` places it in a box and raises when it doesn't fit. `make_shouts` is the pilot; `tools/gfx_comments.py` with
   `gfx/comments.tsv` is the example of a group with its own module: `make(rows)` yields `(id, RGBA image)`.
2. `glossary.md` and `docs/fonts.md`: names exactly as in the glossary; only fonts under `fonts/`.
3. `$SKILL/references/graphics.md` (`python tools/skill.py` prints $SKILL): §Edit and re-import, §Lettering.

## You may write only
- `gfx/<group>.tsv` (all English text lives here, with the Japanese in the last column) and `tools/gfx_<group>.py`.
  Create the module only when it runs: every build runs it.
- Don't edit `tools/gfx.py`, the build, `glossary.md`, `docs/` or another group's files. Don't run the build or an
  emulator, don't commit. Shared changes you need go in your report.

## Rules
- Same picture size as the original. The game cuts menu sheets into fixed rectangles: keep each English label inside
  the row and column of its Japanese label, same left edge (or same centre when the Japanese is centred), same height or
  less, and leave everything that is not Japanese pixel-identical. Black/white/grey copies of a label are its states.
- English at most as wide as the space up to the next label. Condense or use the narrow font before abbreviating.
- Match colour, outline, glow, slant and energy of the original. Over artwork, inpaint; don't clear to a flat colour.
- Plain, natural English: menus in title case, jokes kept as jokes.

## Check
- `python -X utf8 tools/gfx.py <group>`, then `python -X utf8 tools/gfx.py <group> --sheet <scratch>.png --zoom 3`
  and read the sheet: every letter readable at 1x, no Japanese left, nothing cut off.
- `python -X utf8 $SKILL/scripts/rectcover.py JP.png x,y,w,h.. --new EN.png` exits 0 for menu sheets and artwork.

## Report (your final message)
Per group: rows done, rows not done and why, new terms (`JP<TAB>EN`), fonts used, shared-code changes you need.
