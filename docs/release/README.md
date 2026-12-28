# School Rumble: Sis, We've Got a Case! • English patch v{VERSION}

An unofficial fan translation of *School Rumble: Neesan Jiken Desu!* for PSP.
This archive contains an xdelta patch and this guide. Please share the patch only.
You need your own dump of the Japanese game.

## Check your disc

Use the uncompressed ISO of **School Rumble - Neesan Jiken Desu!.iso**
(Japan, Bandai, 2005, ULJS-00019). A CSO, modified ISO or another edition will
give a different checksum. [Look up the disc by CRC32 on Redump](http://redump.org/discs/quicksearch/6c689d42/).

| Image | Size and checksums |
|---|---|
| Original | {BASE} |
| Original MD5 | 5bf0ac3fee7dd5857888c72ec32c7b9a |
| English | {PATCHED} |

## Apply the patch

1. Extract the ZIP. Leave the original ISO untouched and allow 2 GB for a new file.
2. In an xdelta3 patcher, choose the Japanese ISO as the source, the included
   `.xdelta` as the patch and a new `.iso` as the output. With xdelta3 3.1.0
   on the command line, run this in the folder containing both files.

   ```sh
   xdelta3 -d -B 1734868992 -s "School Rumble - Neesan Jiken Desu!.iso" School_Rumble_Neesan_Jiken_Desu_EN_v{VERSION}.xdelta School_Rumble_EN.iso
   ```

3. Compare the output CRC32 with the English row above. If patching fails, check
   the original ISO's size and SHA-1 before trying again.
4. **Cold boot the English ISO** in PPSSPP. A save state can restore the previous
   version's text and graphics. Use the game's Load menu for in-game saves.
   Circle confirms, Cross cancels and Start pauses. At a choice, press Down to
   highlight the first answer before pressing Circle.

## Translation status

| Part | Language |
|---|---|
| Dialogue, choices, thoughts and endings | English, with Japanese honorifics |
| Menus, save prompts, relationship charts and gallery comments | English |
| Title, signs, chapter cards, opening movie lettering and credits | English |
| Voices, songs and audio dramas | Original Japanese audio |

## Testing and known issues

Tested on headless PPSSPP (qa-4). Real PSP hardware is untested. Some credits
use likely readings for 65 staff names. A few short gallery captions lose parts
of the original jokes to fit. As in the Japanese game, portraits and choice bands
can briefly overlap a thought bubble.

For [bug reports](https://github.com/mtlgames/school-rumble-neesan-jiken-desu-en/issues),
include the patch version, emulator, chapter, viewpoint and a screenshot or save state.
Please leave game images out of reports.

## Credits

School Rumble © Jin Kobayashi / Kodansha. Game © Bandai 2005.
English patch by Minh-Nhat Ton-That Localization. AI tools assisted translation,
editing, graphics, programming and QA. Thanks to the PPSSPP and xdelta projects.
This fan project is unaffiliated with the rights holders. Do not distribute
pre-patched game images.
