# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| T2FP, peta.ptd offsets 0x1000 and 0xf5000 | Original ULJS-00019 disc | Proprietary | No standalone font distribution | Native half-width Latin | Marker: tools/font.py mirrors slash for ASCII backslash. English build: ! and ? of 0xf5000 (sideways chart comments) copied from 0x1000, its own are the halves of one upright "!?" |
| fonts/LilitaOne-Regular.ttf | Google Fonts, 1.002 | SIL OFL 1.1 (`fonts/OFL-lilitaone.txt`) | Yes, only drawn letters ship | Shouts, chapter cards, logos, ICON0, signs, opening movie | None |
| fonts/Fredoka.ttf | Google Fonts, 2.001 | SIL OFL 1.1 (`fonts/Fredoka-OFL.txt`) | Yes, only drawn letters ship | Relationship chart comments | None |
| fonts/MPLUSRounded1c-ExtraBold.ttf | Google Fonts, 1.060 | SIL OFL 1.1 (`fonts/OFL-mplus.txt`) | Yes, only drawn letters ship | Title and pause menus, credits, PIC1, signs | None |
| fonts/ArchivoNarrow.ttf | Google Fonts, 3.002 | SIL OFL 1.1 (`fonts/ArchivoNarrow-OFL.txt`) | Yes, only drawn letters ship | Option screen | None |
| fonts/LiberationSansNarrow-Bold.ttf | Liberation Fonts, 1.07.5 | Liberation licence, GPLv2 with font exception (`fonts/LICENSE-LiberationNarrow.txt`) | Yes, only drawn letters ship | Names, Play/Stop, title banner | None |

No external font needed for live text. The main font stays byte-identical in the English build. The vertical font
changes in two cells only, and `gppk.relayout` keeps the original compression tokens of everything else, so the
release patch carries no font data (tests/test_repack.py).
