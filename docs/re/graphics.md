# Japanese drawn as pictures

Survey of 2026-12-28: every TIM2 in `peta.ptd` (1066), the disc PNGs and the opening movie, viewed on contact
sheets. Render again with `python -X utf8 tools/tim2.py work/gfx/png`. Ids are `peta.ptd` offsets (hex); a range
means every picture between them.

## To redraw

Every row below is redrawn in English (phase 6): text in `gfx/<group>.tsv`, generators in `tools/gfx.py` and
`tools/gfx_<group>.py` (groups shouts, comments, cards, logos, menus, credits, disc), pictures in `gfx/out/` (built).
`tools/gfx.py GROUP --sheet OUT` shows original and English side by side.

| Group | Ids | Count | Content |
|---|---|---|---|
| Thought shouts | 5503000..556a800 | 106 | vertical (32x160) and horizontal (160x32) brush lettering, black with white edge |
| Comment sheets | 5015800, 5029000, 5038000, 5045800, 5057800 | 5 | grids of short two-line comments, several hundred cells, with icons |
| Chapter cards | 5066800, 5092000, 50c3800, 50f0000, 511b800, 5152800 | 6 | 第1章..第6章 and titles, 480x272 |
| Title logo | 4e24000 | 1 | kana name and 姉さん事件です！ (keep the English "School Rumble") |
| Title banner | 4e35000 | 1 | 烏丸君連続殺人事件！？ |
| Title menu | 4e37000 | 1 | はじめから etc. (4e35800 is the English variant already) |
| Pause menu | 4e48800 | 1 | 相関図, セーブ, ロード, ... |
| Names | 4e56800, 4fd3800 | 2 | character name lists (4fc1800 already romanized) |
| Extra banner | 4e58000 | 1 | サラだけの Special Story |
| Option screen | 4e89000, 4e8d800, 4e92000 | 3 | setting labels and character names |
| Play/stop | 4eae800 | 1 | 再生 停止 |
| Secret tile | 4fd9000 | 1 | ひみつ |
| Phone portraits | 5219000..522a800 | 8 | 通話中 |
| Item icon | 51ce800 | 1 | うみのいえ ticket |
| Credits | 65fe000, 6625000, 6642800, 6664000, 6683800, 66a1000 | 6 | staff roll pages and 制作/製作 headings |
| Copyright line | 4e04000 | 1 | © holders |
| XMB art | `ICON0.PNG`, `PIC1.PNG`, `PARAM.SFO` title | 3 | subtitle, blurb, title (text in `script/xmb.json`) |

## Kept as art (ruling D9 in `docs/decisions.md`)

Signs and posters painted into backgrounds and CGs (school gate 4fa800, café sign, curry posters), 日本一 on
swim trunks, manga panels (522d000), the opening movie (its logo card includes the English "School Rumble").

## Already English

VS cards, Save/Load Menu, Auto/Skip, YES/NO, Back/Next, CG Gallery and other extra headings, Now Loading,
CD labels, Good/Nice.

Text in the font, not pictures: see `script.md` and `eboot.md`.
