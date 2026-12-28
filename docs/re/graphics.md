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
| Thought shouts | 5503000..556a800 | 106 | vertical (32x160) and horizontal (160x32) brush lettering, black with white edge. Vertical strips hang from y 40 at x 10, 40, 138..288: the dialogue box starts at y 184, the thought cloud at 174, the name plate (left of x 113) at 153, so `make_shouts` ends the English above them |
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
| Save art | 84b0800, 84b4000 | 2 | plain PNG copies of the XMB art, written into every save; the build reuses the XMB redraws (`inject.SAVE_ART`; found in phase 8) |

## Signs in the art

Backgrounds and event pictures with readable signs (ruling D13): one row per sign in `gfx/signs.tsv`, drawn by
`tools/gfx_signs.py` in the sign's own perspective and colour. The sepia flashback copy of an event picture gets the
same sign, and four gallery thumbnails follow their picture.

| Ids | Signs |
|---|---|
| 4fa800; 22c3000 (sepia 30b9000) | school gate: "Yagami Private High School", cut to "YAGAMI P" |
| 361800, 37c000 | "ICE" and "RAMEN" flags at the beach house |
| 69d800 | shopping arcade: "YAMASHITA DRUG", "BEER", "CURRY", "FOOD THIS WAY" behind the flag, "NADONALD'S", menu board |
| 6bc000, 6da000, 6f8800 | street: "SUPER", "CURRY", "OHNO OFFICE", "COFFEE SHOP", "JFU BANK", "CLEANING", "FAST & CLEAN" |
| 717800, 736800 | "YAGAMI STA." by day and at night |
| b20800 (2a93800) | "MODEL KITS", "R/C CARS" |
| e34000 (2b5f800), ead800 (2b7e800), f1f000 (2b9c000) | cafe board "MERCADO" |
| 10c9000 (2c09800) | "JAPAN'S NO. 1" on the swim trunks |
| 15f3800 (2d61000), 1672800 (2d81800) | beach house: "ICE", "RAMEN", the dim menu inside |
| 1b13000 (2eb6000) | station: "YAGAMI RAILWAY SEA TRIPS", "ROUTE MAP", "TICKET" |
| 1c00000 (2ef4000) | "COFFEE SHOP" |
| 233a800 (30d8000), ending slide 6485000 | "CURRY FAIR", "560 yen", "UDON", "BEER" |

Nothing readable, so unchanged: book covers 9d2800, manga sheets 2512000, 17cb800, 1844800 and 522d000, the poster in
5f1000, the pink banner in 69d800, bus and awning marks in 717800, station names on the route map, price-list strokes.
In dd8000 (2b46800) only the tip of one letter shows above a head.

## Opening movie

`tools/movie.py` (words in `gfx/movie.tsv`) changes three scenes of `sr.pmf` and leaves every other byte: the kana
reading スクールランブル that flies in under the English "School Rumble" logo is gone (pictures 103 to 189), 寿 on Akira's
teacup is LUCK (1797 to 1805, left of the fingers; its whole run 1755 to 1805 is encoded again), and the words circling Hanai (1806 to 1864: 好きだ, 塚本, 八雲, お茶サイコー, 袴姿見たい) are English.
How it fits: the video is H.264 Main, I and P pictures only, one reference, POC type 2; the 54 PPSs differ in their
first quantizer. Each GOP is encoded with x264, each slice gets the header the movie's own SPS/PPS expect, and zero
bytes fill the picture up to its old size, so PSMF packets, time stamps and sound stay.
## Already English

VS cards, Save/Load Menu, Auto/Skip, YES/NO, Back/Next, CG Gallery and other extra headings, Now Loading,
CD labels, Good/Nice.

Text in the font, not pictures: see `script.md` and `eboot.md`.
