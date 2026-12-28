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
A visual novel at 480x272. The dialogue box holds up to four lines; the name plate sits above its left end; choices
start at the left on a blue band. An `issue` is any of:
- Japanese still visible, in text or drawn in a picture (sign, card, shout, menu, button);
- text overflowing a box, clipped by a frame, under the Auto/Skip buttons, or running off screen;
- text off-centre where the original centres it: a name on its plate, a label, a bubble;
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
  in a row, so pictures can belong to the other side, and one line may contradict the line before it. A Japanese sign
  is an `issue` in any background, the wrong one too. A scene on black is fine: `tools/qa.py` proves each redrawn
  picture on some other shot by its pixels;
- "What," or "Wait--" as a whole line where the speaker is cut off;
- sheets `menus/comments*`: the scene is shrunk into a manga page, which crops its left edge and its dialogue box ("ue
  skies, white clouds" is right). Only the sideways caption at the right changes: judge that one;
- the PSP's own dialog (white text, sheets `menus/dialogs*`) is see-through, the menu under it stays visible;
- the original's own English: "Cg Gallery", the track titles ("COMEDY100%", "YAGAMI HIGH SCHOOL"), the few pixels a track
  or drama title sits left of centre, the tiny print on the disc pictures;
- signs cut by the edge of the picture or by a person ("Yagami Private H", "YAGAMI P");
- strokes that spell nothing, at any zoom: book covers, manga pages, the station's road signs, the cafe's chalkboard,
  the packet beside Harima, the small print under "Beach House", banners behind the volleyball net;
- tiles `pNNN-FFFF` are taken while a picture, a thought or a phone's caller arrives (FFFF counts frames), so there an
  empty dialogue box or name plate is only not typed yet, and the caller's portrait still grows: judge the lettering.
  In tiles `NNN-N` an empty box is a bug;
- "AUTO SAVE" slides in and out at the top edge (cut in half, or two of them passing each other);
- test shots that mix pictures on purpose: `menus/chart*` puts every comment in two bubbles of one chart, whoever they
  are about; `menus/select2` puts Mikoto's and Eri's names under Yakumo and Harima; `menus/slide` repeats one picture;
  `menus/scenario` shows each message at 0%;
- chart comments are two centred lines, a short second one ("you!") is right; the words that circle Hanai in
  `menus/movie` leave the picture at its edges and pass over each other, as the originals did;
- the tilted sign behind Harima and the giraffe is cursive Latin ("coffee"), the original's own;
- the tiny word over a manga comment is its reading gloss ("Diving" over "That"), checked at zoom;
- the label of a phone portrait is always "On Call", checked at zoom; the beach house has no lettering inside;
- as in the Japanese: Hanai says "It is curry." again and again, Harima gets Takano's name wrong ("this Takagi"), and
  "Shorinji" stands alone once; "Can't it just be two of us?" does not say which two, Tenma misunderstands it;
- a name broken by pauses may lose the hyphen of its honorific ("Ya-Yakumo... kun...");
- comments 000 and 115 are blank in the original too; the chibi figures float over the staff roll; the fan icon and the
  choice bands may cover part of a thought, which hangs where the original's did; the gallery's thumbnails and the
  curry shop's posters are too small to read every word (each picture is judged in its own scene);
- the blue bands of a choice shrink to small rectangles for a moment after it, over the next line's first shot;
- the two small portraits at the top left (whose view changes) pass over a thought for a moment. Its end must stand
  clear of the name plate and the dialogue box: anything cut there is an `issue`.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
