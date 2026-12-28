# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| T2FP, peta.ptd offsets 0x1000 and 0xf5000 | Original ULJS-00019 disc | Proprietary | No standalone font distribution | Native half-width Latin | Marker only, tools/font.py mirrors slash for ASCII backslash |

No external font needed for live text. For the release, leave the disc fonts byte-identical if the
translation uses no backslash. If needed, preserve the original compression tokens outside that cell
before running the patch audit. Record the licences for new graphics lettering here in phase 6.
