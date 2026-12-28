# Release playtests

## Version 1.0

The candidate ISO has SHA-1 `dec588000ed13343a7d34a424992e48a52c75a9b`.
Each directory in `work/playtest/rc1/` holds the session's start state, button log, frames and report.
Numbers follow the story review manifest. The playtest samples a branch in each chapter and the pause
menu. The automated tour and glyph checks cover the other lines. All 23 reports passed, with no
open issues. Session 23 opened Relationships and returned to the same pause menu selection.

Three apparent mismatches were resolved by reading the following line.

- [x] Session 04, step 0003. “A wedding in the rain” first mentions a couple on a date.
  In `0a404020:0003` Tenma sees the wedding dress and tuxedo. The Japanese has the same reveal.
- [x] Session 15, steps 0001–0002. Eri accepts some blame herself, then explicitly blames Whiskers
  too. The reply matches the second choice.
- [x] Session 22, steps 0002–0003. “I'll answer with a joke for once” first shows Sarah noticing
  Yakumo's mood. On the next page she decides to make Yakumo laugh.
