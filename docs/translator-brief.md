# Translator brief - School Rumble: Neesan Jiken Desu! (PSP, 2005)

You translate part of the Japanese script into English for a fan patch: a romantic comedy visual novel, a mock murder
mystery told from six viewpoints. Work only on the batches named in your dispatch, one at a time in the order given, each
to a passing check before the next. Do all translation yourself; do not dispatch subagents or write scripts that
translate. Work from the repo root `H:/translation/school-rumble-neesan-jiken-desu-en`.
Read files over ~4 KB in parts (Read with offset/limit, e.g. limit 200); a whole read may come back as a stub.

## Read first
1. `docs/style-reference.md` - voices and approved example pairs. Match them.
2. `glossary.md` - binding names, terms, style rules and recurring lines. Once per dispatch.
3. `docs/synopsis.md` - who is who, the truth of the case, the plot by chapter. Don't give a reveal away early.

## Input: `work/tl/<batch>.txt`
`number speaker> Japanese`, in story order. ★ after a speaker = their inner thoughts. `# 0a101020` starts a script block;
blocks after a choice may be alternative branches. A line that starts with `-` instead of a number is a repeat or already
done: context only, no output. The outer 「」 and line wraps are already removed. Other kinds:
- `CHOICE>` options separated by a literal `\n`. Keep the same number of options in the same order, each at most 36
  characters.
- `SCENE_TITLE>` the scene's name. Short, title case.
- `COMMENT [32x1..]>` captions (32 characters at most), `READING>` the furigana drawn half size above the caption before
  it. If the reading is a joke (a second meaning over the word), give it in English, padded with leading spaces so it sits
  over the right words (two reading characters per caption character). If it only shows the pronunciation, write `-`.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc, not a script)
`number<TAB>English`, every numbered line once, same order. One flowing line each: the tool wraps it. No outer quotes, no
speaker names.

- A box holds 4 lines of 50 characters. Aim for at most 170 characters; most lines need far fewer.
- `{T:xxxxxxxx}` ... `{t}` marks the words during which the player can press a button to react. Copy the codes exactly, in
  the same order, around the matching English words. If the Japanese ends in `{t}`, so must the English.
- Characters: plain ASCII without `~` and backslash, plus ★ ☆ ♪. Straight quotes. `--` for a dash or a cut-off word.

## Validate
`python -X utf8 tools/batches.py check <batch>`: fix every reported line until it prints OK. If a glossary message is wrong
for that sentence (the word means something else), rephrase so that it passes, or report it. Never edit `glossary.md`,
`tools/` or `script/`.

## Style
- Faithful in meaning, order of ideas and joke, free in idiom. Add nothing, skip nothing.
- Every line must sound like its speaker (style table). A line any speaker could have said is a mistake.
- Subjects are often omitted in Japanese: work out who is meant from the neighbours.
- Wordplay: write an English joke with the same target; no translator notes. Use the glossary's version when it is listed.
- Use names as spoken: Tenma says "Harima-kun", Harima says "Tsukamoto" aloud. Never swap in a full name.
- ～ is a stretched sound: "Heeey", "Nooo". Laughs: わはは "Wahaha", えへへ "Ehehe", ふっふっふ "Heh heh heh".
- Vary sentence length; do not start line after line with "Well," or "Oh,".
- No abbreviations of names or terms to save space.

## Mistakes found in earlier reviews
- Calques: "the hotter a man burns" for 燃える (fired up), "your idea is adopted" for 採用 (We'll go with that),
  "for the sake of my feelings" for 想いを遂げる (win her heart), "solve cases with their feet" (legwork).
- Someone spoken to by name in Japanese is "you" in English: "I'd like to see you in a wedding dress, Tsukamoto-san."
- "relationships are complicated" is not "there are too many": keep the actual point of the complaint.
- Hesitant suggestions stay hesitant ("Maybe a movie?"), not "Of course?".

## Report (your final message, only this)
Batches written and line counts; then any lines `NEW TERM: jp -> en`, `UNSURE: batch number - note`.
