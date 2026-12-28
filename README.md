# School Rumble: Neesan Jiken Desu! English translation

Unofficial English fan translation of **School Rumble: Neesan Jiken Desu!** (スクールランブル ～姉さん事件です！～, PSP,
Bandai, 2005): the source text and tools that build the patch.

**English title** — *School Rumble: Sis, We've Got a Case!*

The v1.0 patch is packaged locally. It has not been published. The patch requires your own Japanese PSP disc
dump. Please share only the patch and its README. Never distribute pre-patched ISOs.

![Title screen](docs/screenshots/01-title.png)
![Dialogue](docs/screenshots/02-dialogue.png)
![Relationships](docs/screenshots/03-relationships.png)
![Options](docs/screenshots/04-options.png)

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue, choices, thoughts and endings | English, with Japanese honorifics |
| Menus, save prompts, relationship charts and gallery comments | English |
| Title, signs, chapter cards, opening movie lettering and credits | English |
| Voices, songs and audio dramas | Original Japanese audio |

## Patching and playing

Use **School Rumble - Neesan Jiken Desu!.iso** (Japan, ULJS-00019).
[Look up the disc by CRC32 on Redump](http://redump.org/discs/quicksearch/6c689d42/).

| Original ISO | Value |
|---|---|
| Size | 1,734,868,992 bytes |
| CRC32 | `6C689D42` |
| MD5 | `5bf0ac3fee7dd5857888c72ec32c7b9a` |
| SHA-1 | `a2bac95fd90d59b380c89a83712496d187a89645` |

Extract the ZIP and apply the included patch to a clean dump with xdelta3 3.1.0.

```sh
xdelta3 -d -B 1734868992 -s "School Rumble - Neesan Jiken Desu!.iso" School_Rumble_Neesan_Jiken_Desu_EN_v1.0.xdelta School_Rumble_EN.iso
```

The v1.0 English ISO is 1,879,345,152 bytes with CRC32 `21FD5FDB`.
Check the output against the checksums in the ZIP's README. **Cold boot** it in PPSSPP.
Use Load for in-game saves. An older emulator state can restore stale text or graphics.
Circle confirms, Cross cancels and Start pauses. At a choice, press Down to highlight the first option.

## Testing and known issues

Headless PPSSPP (qa-4) ran a scripted tour of 17,848 text boxes, plus menus, extras, credits and the movie.
Playtesters sampled choices and responses across the story. See [the QA record](docs/status.md) for scope.
Real PSP hardware is untested. Some credits use likely readings for 65 staff names. A few short gallery
captions lose parts of the original jokes to fit. Portraits and choice bands can briefly overlap a thought
bubble as in the Japanese game.

English patch by Minh-Nhat Ton-That Localization. AI tools assisted translation, editing, graphics,
programming and QA. Thanks to the PPSSPP and xdelta projects. [Font credits and licences](docs/fonts.md).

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

Use Python 3.12 with NumPy, Pillow, pyeboot and pytest, ffmpeg with libx264 (for the opening movie)
and your own dump of the Japanese game. The checks also use the translate-retro-game skill located by
`tools/skill.py`. The identity check unpacks and repacks the archives and compares every byte of the rebuilt disc.

```sh
git clone https://github.com/mtlgames/school-rumble-neesan-jiken-desu-en
cd school-rumble-neesan-jiken-desu-en
# copy your dump to: rom/School Rumble - Neesan Jiken Desu!.iso
#   (1734868992 bytes, SHA-1 a2bac95fd90d59b380c89a83712496d187a89645; the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py --identity    # -> build/school-rumble-neesan-jiken-desu_identity.iso
python -X utf8 tools/check.py               # both builds, verification and regression tests
```

Packaging uses `python -X utf8 tools/release.py --version 1.0` after the local emulator tours,
reviews and playtests. See [the project instructions](AGENTS.md). The ZIP and ISO stay out of git.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` belongs to its rights holders and is
included only so the translation can be checked against it. School Rumble is (c) Jin Kobayashi / Kodansha and the game is
(c) Bandai 2005; this project is not affiliated with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
