# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 are the owner's standing answers from the harness prompt (one-shot run, 2026-12-28).

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-28 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). |
| D2 | 2026-12-28 | Source for names | official English, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. School Rumble's manga and anime had official English releases: check their spellings first. |
| D3 | 2026-12-28 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-28 | Abbreviations | engine work first (default), abbreviate | Skill default: full names and terms, engine work first. |
| D5 | 2026-12-28 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards). Keep the Japanese logo only if it has no official English version. |
| D6 | 2026-12-28 | Specs and plans | need approval, pre-approved | Pre-approved; every checkpoint too. Never `gh release create`, never change the repo's visibility: the run ends at a built and verified release zip. |
| D7 | 2026-12-28 | Existing saves or savestates | - | None provided; build the debug tool. |
| D8 | 2026-12-28 | Review agent (no subagents) | claude, codex, opencode, antigravity | codex, through the skill's `scripts/review_agent.py`. |
| D10 | 2026-12-28 | 「」 around every spoken line (agent default) | keep as quotes, drop | Drop: all 17,724 dialogue lines have them, the name plate already names the speaker, and they cost two cells a box. |
| D11 | 2026-12-28 | English subtitle for 姉さん事件です！ (agent default, no official English) | literal, playful | "Sis, We've Got a Case!" It keeps the TV catchphrase tone of the original. |
| D12 | 2026-12-28 | Nicknames (agent default) | romaji, English | ヒゲ Whiskers, お嬢 Princess, 妹さん Little Sis, メガネ Four-Eyes, アホ鳥 Birdbrain: they are jokes, so they must read as English. |
| D9 | 2026-12-28 | Japanese inside artwork and the opening movie (agent default) | redraw, keep | Withdrawn, see D13: it went against the owner's D5. |
| D13 | 2026-12-28 | Same question, settled by the owner's D5 "translate all of it" | | Every readable sign in backgrounds, event pictures and the opening movie is English; brush strokes that spell nothing stay. The kana reading beside the English "School Rumble" logo goes from the movie (D5: an official English logo exists). The 寿 on Akira's teacup in the movie reads LUCK. |
| D14 | 2026-12-28 | How much of the dialogue the visual reviewers see (agent default) | every box on sheets, a selection | All 17,848 boxes are shot and `tools/debug/readback.py` compares each with `script/` glyph by glyph (text, plate and choice positions). Reviewers get full frames of three lines per block, every choice, every name plate and all redrawn lettering. The wording was already read twice in phase 6. |
| D15 | 2026-12-29 | First release (unattended default under D6) | 1.0 or a prerelease | Use 1.0 for the first complete English patch. Keep the verified xdelta and player README together in one local ZIP so a failed rebuild cannot separate them. No publication. |
| D16 | 2026-12-29 | Short captions and credits (unattended default under D6) | retain reviewed wording or reopen the script | Keep the full names and the reviewed short captions in the 32-cell gallery fields. Disclose the lost nuances, the 65 uncertain credit readings and the original thought overlays in both guides. No new Japanese text exceptions. |
| D17 | 2026-12-29 | Publish v1.0 | | The owner asked to publish: public repo and GitHub release v1.0, then clean the disk. Replaces the no-publication part of D6 and D15 for v1.0; a later release needs a new go-ahead. |
