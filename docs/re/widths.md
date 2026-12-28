# Phase 5 measurements

Use the original half-width font. [Box limits](../boxes.tsv) has the group, wrap mode, line
budget, measured shot, note and row count. All coordinates use the original 480×272 frame.
Width and **encoded** slot capacity both apply. Use the smaller budget. In particular, many
track and prompt slots hold fewer bytes than their boxes. Do not abbreviate names to fit a
slot before investigating relocation.

## Reproduction

From the repo root, with pyeboot 0.3.0 and the QA emulator installed:

```
python -X utf8 tools/marker.py check
python -X utf8 tools/debug/measure.py largest text choice comment music drama locked scenario
python -X utf8 tools/debug/measure.py save os confirm title pause p4508c p450b4 p45118 p45150 p45170
python -X utf8 tools/debug/measure.py clear
```

The first command builds `build/school-rumble-neesan-jiken-desu_marker.iso` from the verified
dump, checks the signed executable by roundtrip, exports `work/qa/marker/text.tsv`, runs
`boxes.py`, cold-boots the text route, compares the dialogue, printable ASCII and history regions
with the committed shots, then smoke-tests boot. The other commands repeat the measurement
routes into `work/qa/marker/`. Use `tools/skill.py sheet.py` to zoom. The tracked prompt and
menu shots are crops. Only the three text samples are compared automatically on each check.

All 22,716 initial todo fields are marked independently of later translation edits. A script
marker shows the last seven hex digits of the key and low two digits of the first slot
(largest slot 231). Names omit the colon and use a final X. Executable fields show their
file offset apart from the three-byte locked placeholder. Command-only rows, blank padding,
existing English and numeric tracks and unchanged format templates retain their original bytes.
The original BOOT.BIN stays intact. The live executable is the edited and re-signed EBOOT.BIN.

## Findings for translation

- **Dialogue.** [Four lines](../boxes/dialogue.png) at x16, y192, 16px line spacing.
  Prewrap at 50 ASCII cells. Reserve x416 onward for the arrow and Auto/Skip controls.
  In [history](../boxes/logsquare.png), x32 plus 400px ends before the x448 border.
  Preserve the name's 【】 in storage. The game strips them and centres the interior.
  The name's 10-cell budget includes any star, which takes two cells. The backlog uses
  the same name and text, with a separate voice icon. No portrait-specific reduction
  appeared on the [second page](../boxes/ascii.png).
- **Choices.** The bytecode `21 80 8n ff lo hi` specifies n options and a little-endian
  message slot. There are 279 lists including three root developer lists and six
  single-option lists. Use `marker.choices(block)` and check every alias in `row["slots"]`.
  One line per option, exactly n lines. Keep the final wait codes. [36 cells](../boxes/choice.png)
  stay on the solid blue band. A 38-cell probe extended into the fading edge.
- **Comments.** The relationship screen still drew Japanese after marking both fields.
  It needs the comment sheets in the graphics survey. Separately, 0x16548 stores the
  selected record pointer at 0x8f4e8. Calls at 0x16698 and 0x166b0 display that record
  and record+34 in the [rotated comic overlay](../boxes/reading.png). The probe selects
  record 5, fills the reading to 64 letters and starts overlay state 1 at 0x8f4e4.
  Allow 32 base cells and 64 half-size reading cells. Retain meaningful wordplay and
  realign readings to the English. Blank fields stay blank.
- **Extras.** For testing, set availability at 0x8eaf4 and per-track bits at 0x10ae850
  and 0x10ae854 in RAM. The music and mini-drama strips share a centre and advance.
  [Drama 03](../boxes/drama3.png) fits all 31 bytes of its slot. The
  [completion bubble](../boxes/scenario2.png) takes three lines of 28. Chapter 6's
  actual clear route shows [stacked notices](../boxes/clear.png). The constructor
  at 0x96f8 requests 22 full cells and one row per notice. Preserve the separating LF.
- **System and save.** The common prompt constructor at 0x1736c takes the width in
  16px cells in a2 and lines in a3. `marker.PROMPTS` records each caller's limits
  in ASCII. The p4… probes use the save confirmation path with the indicated field
  pointer and its constructor dimensions. They measure the text window only, without
  simulating media faults. The OS probe selects state 20 at 0x8f428 for the actual
  [utility dialog](../boxes/os.png). Use short words and manual breaks for its
  proportional font. Firmware, language and platform can affect wrapping. At 0x1b9f4
  the save title copy is 56 bytes, and 0x1ba38 copies just 19 bytes of the save label.
  Keep their UTF-8 content to 55 and 18 bytes respectively, including room for NUL
  in the copies. The XMB TITLE budget is 127 UTF-8 bytes. The build updates the used
  length including NUL.

## Limits and exclusions

The `px` rows enforce 8px per CP932 byte on visible English in `marker.export`. The original
source has 38 dialogue lines of 51–54 bytes, five completion lines of 30 and one comment
of 33. These exceed the conservative English inset. The extra two dialogue cells can reach
the wait icon on the last line. Keep the stricter margins even on earlier lines.
An ASCII slash needs `{slash}` (two stored slashes). The glyph probe uses literal bytes
for the punctuation range so the table codec cannot parse punctuation as controls.

The 121 apparent scene titles belong to opcode 0x24. The handler at 0x29188 reads the
two-byte operand but never looks up its string. It updates rewind state. The decorated
log format function at 0x26bdc has no inbound relocation. No scene heading appeared in
history. Keep the titles as translation context. The ten 5-byte debug names feed a
developer relationship matrix at 0x2cb74 via diagnostic printf, outside normal menus.
Keep these diagnostics in Japanese. The two title metadata fields (save and XMB) need
English but have no live in-game text box. Check those on the target system. All these
fields remain marked in the diagnostic ISO and are excluded from the live box count.

The file reader passes the sector count times 2048 through 0x287f4, 0x180f8 and 0x18228
to the allocator. The [largest marker block](../boxes/largest.png) reached dialogue
at 14,899 bytes (eight sectors), with 1,483,938 pool bytes across the disc. This proves
that size only. Keep the u16 pool limit and u8 sector limit, and retest any larger blocks.
The backlog formatter at 0x26b2c reserves 1024 bytes for name, LF and dialogue. Its ring
at 0x26cbc uses 64 bytes per line. Keep encoded log lines under 64 bytes including any
copied controls and terminator. No PSP hardware test or complete branch tour was done here.
