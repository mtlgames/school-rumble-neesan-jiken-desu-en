# Visual-QA reviewer brief - School Rumble: Neesan Jiken Desu! (PSP)

You review contact sheets from the English build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original game's sheets (same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, zoom in with
  `python -X utf8 tools/skill.py sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png`.
  Still unreadable: `issue`, "unreadable at sheet scale". Never guess at the text.
- When something looks wrong and the original's sheet is there, compare: the same thing in the original is the game's
  own behaviour, `ok` with a note.

## Judge
A visual novel at 480x272. The dialogue box holds up to four lines; the name plate sits above its left end; choices are
centred on a blue band. An `issue` is any of:
- Japanese still visible, in text or drawn in a picture (sign, card, shout, menu, button);
- text overflowing a box, clipped by a frame, under the Auto/Skip buttons, or running off screen;
- text off-centre where the original centres it: a name on its plate, an option on its band, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a stray pixel or strike across letters;
- broken line breaks: a word split mid-line, a last line of one short word where the line above had room to share;
- a sentence that stops halfway with no dash or dots, a missing space, a doubled word, a spelling mistake;
- an empty box where text belongs, a name plate left over from the previous speaker;
- a redrawn picture that looks pasted on: wrong perspective, a visible patch, blurred or jagged letters, Japanese
  strokes left beside the English;
- a name that differs from `glossary.md`.

A defect that repeats across sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor" or "nit" is
never a reason for `ok`.

Standing non-bugs, `ok`:
- the dialogue font is the game's own fixed-width font, letters are never kerned;
- no quote marks around speech (the project's ruling), honorifics kept (-san, -kun, -sama), given name first;
- a character's portrait mid-fade, a wrong or missing portrait or background: the tour plays both sides of every branch
  in a row, so pictures can belong to the other side, and one line may contradict the line before it;
- "What," or "Wait--" as a whole line where the speaker is cut off;
- signs cut by the edge of the picture or by a person ("Yagami Private H", "YAGAMI P");
- brush strokes on book covers and manga pages that spell nothing.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
