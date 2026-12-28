# Story reviewer brief - School Rumble: Neesan Jiken Desu! (PSP)

You read one chapter of a JP->English fan translation straight through, in story order, the way a player meets it,
judging what per-batch review (single lines, +-2 context) can't see. Read-only: no edits, no git, no subagents.
Return the report as your final message.

## Inputs
- Chapter file: every line of the chapter in story order, `>> id | speaker | JP` / `EN`. Read ALL of it before judging,
  until its last line, `## END - N entries`. The story branches: blocks are listed by number, so neighbouring blocks can
  be alternatives after a choice, not a sequence. A contradiction between two alternatives is not an issue.
- `docs/synopsis.md` (plot, who is who, late reveals), `docs/style-reference.md` (voice per character), `glossary.md`.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what
  stays coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their style-reference row.
- Comedy and emotion are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
One line per issue, tab-separated, nothing else on the line, the suggested English complete and ready to use, with the
control codes ([..], {..}, \n) of the line kept:
`id<TAB>Critical|Important|Minor<TAB>problem<TAB>suggested English`
- Critical: continuity break, reveal given away, wrong speaker.
- Important: voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead.
- Minor: anything smaller.
Then a line `ASSESSMENT ok` (no Critical or Important) or `ASSESSMENT issue: one sentence why`, then a line `END`.
