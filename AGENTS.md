# School Rumble: Neesan Jiken Desu! (スクールランブル ～姉さん事件です！～, PSP, ULJS-00019) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work. `"$(python tools/skill.py)"` works in bash and PowerShell; never paste a `plugins/cache/<hash>` path.

## Commands (run from repo root)
- Clone setup: `git config core.hooksPath tools/hooks`
- Build:    `python -X utf8 tools/build.py`  -> `build/school-rumble-neesan-jiken-desu_en.iso` (checks the dump against `rom.sha1` first). Add `--identity` for a separate unedited `_identity.iso` with byte comparison.
- Check:    `python -X utf8 tools/check.py`  (identity build, verify and pytest, also run by the pre-commit hook)
- Verify:   `python -X utf8 tools/verify.py`  (polish, lint, build, built disc audit, boxes, Japanese left)
- Smoke:    `python -X utf8 tools/skill.py emu.py build/school-rumble-neesan-jiken-desu_en.iso --out work/qa/smoke --route tools/routes/boot.txt --smoke --timeout 3600` (ends on the title menu)
- Release:  `python -X utf8 tools/release.py --version X.Y` (verified ZIP only, `--force` to replace). Before a new build's playtests use `python -X utf8 tools/debug/playstarts.py work/playtest/rcN` with a fresh directory, then `docs/playtester-brief.md`. Never publish without the user.
- Warp:     `python -X utf8 tools/debug/warp.py --scene 0xa101050 --out work/qa/w` or `--string BLOCK:MSG` (string viewer); `warp.py regen` = every row of `tools/debug/scenes.tsv` into `work/states/`
- Text:     `python -X utf8 tools/batches.py lint` (whole script) / `fix FILE` (`id<TAB>English` lines); reviews: `tools/review.py` (`--story` reads changed chapters again)
- Pictures: `python -X utf8 tools/gfx.py GROUP [--sheet OUT.png]` (`gfx/<group>.tsv` -> `gfx/out/`; the build runs it when a source is newer, and `tools/movie.py` for the opening movie, which needs ffmpeg with libx264)
- QA:       `python -X utf8 tools/qa.py` (phase 8 gate, no emulator). After a text or picture change: `tools/debug/tour.py` (plays changed blocks), `tools/debug/menus.py` (title only after a text change, else every menu), `tools/qa.py init`, then the review it prints
- Clean:    `python -X utf8 tools/skill.py clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original: `rom/School Rumble - Neesan Jiken Desu!.iso` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Unpacked disc: `work/disc/` (`python -X utf8 tools/skill.py iso9660.py x ISO work/disc`).
- Emulator: headless PPSSPP QA fork `qa-4`, one install per machine in `%LOCALAPPDATA%/translate-retro-game/ppsspp-headless/` (`fetch_emu.py ppsspp-headless`); windowed PPSSPP v2.0.2 in `tools/ppsspp/` (URL in its `SOURCE.txt`). `tools/xdelta3/` v3.1.0. No Lua on PSP: debug tools are Python over `psp.py`'s WebSocket.
- Text: `script/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`. Savestates: `work/states/`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: use the plugin's agent types (translator, reviewer, visual-qa, playtester, graphics) as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Emulator slots are shared with other projects on this machine: never raise `EMU_SLOTS`, stop only your own PIDs. Pass `--timeout 3600` to `emu.py`, so a long wait for a slot doesn't exit 124 like a hang. Redirect its output to a file, never through a pipe (the guard blocks it).

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
