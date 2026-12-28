# Translation skill notes

- `references/platform-psp.md` — A MIPS LO16 relocation can reuse a previous high register. Assuming a zero high half made BSS loads look like pointers into fixed text fields.
- `references/pipeline.md` — A CP932 decode before parsing command arguments loses valid messages. Here 86 strings contain non-CP932 argument bytes. The table codec preserves them by matching slash commands first.
- `references/emulator-qa.md` — A visual novel's script can be toured without playing it: in RAM, make every branch fall through and answer each "next block" call from a list. One savestate made by one cold boot serves every run of the same ISO.
- `references/emulator-qa.md` — Voiced lines type at the pace of the voice clip (2-5 s a line). Hook the call that sets the time per letter; the message speed option alone changes nothing.
- `references/emulator-qa.md` — Emulators run at idle priority, so on a machine at 100% CPU a run crawls (5 to 25 frames a second here) and looks like a hang. Check the machine's idle share before debugging the script.
