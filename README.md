# School Rumble: Neesan Jiken Desu! English translation

Unofficial English fan translation of **School Rumble: Neesan Jiken Desu!** (スクールランブル ～姉さん事件です！～, PSP,
Bandai, 2005): the source text and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

Work in progress: no patch yet. See `docs/status.md`.

| Part | Status |
|---|---|
| Dialogue / story | Translated, not yet tested in full |
| Menus, system messages | Translated, not yet tested in full |
| Title screen, logos, graphics with text, opening movie | Redrawn, not yet tested in full |
| Credits | Redrawn, not yet tested in full |

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Verify the build

Use Python 3.12+, ffmpeg with libx264 (for the opening movie) and your own dump of the Japanese game. The identity check unpacks and repacks the archives and compares every byte of the rebuilt disc.

```sh
git clone https://github.com/mtlgames/school-rumble-neesan-jiken-desu-en
cd school-rumble-neesan-jiken-desu-en
# copy your dump to: rom/School Rumble - Neesan Jiken Desu!.iso
#   (1734868992 bytes, SHA-1 a2bac95fd90d59b380c89a83712496d187a89645; the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py --identity    # -> build/school-rumble-neesan-jiken-desu_identity.iso
python -X utf8 tools/check.py               # identity check and regression tests (requires pytest)
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` belongs to its rights holders and is
included only so the translation can be checked against it. School Rumble is (c) Jin Kobayashi / Kodansha and the game is
(c) Bandai 2005; this project is not affiliated with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
