# Translation skill notes

- `references/platform-psp.md` — A MIPS LO16 relocation can reuse a previous high register. Assuming a zero high half made BSS loads look like pointers into fixed text fields.
- `references/pipeline.md` — A CP932 decode before parsing command arguments loses valid messages. Here 86 strings contain non-CP932 argument bytes. The table codec preserves them by matching slash commands first.
