"""Disassemble the game's plain ELF (work/disc .../BOOT.BIN) by vaddr, resolving lui pairs through relocations.

    python -X utf8 tools/elfdis.py refs 0x432A8         # code/data that points at a vaddr
    python -X utf8 tools/elfdis.py find "sclrmbl.srp"   # vaddr of a byte string, then its refs
    python -X utf8 tools/elfdis.py dis 0x1000 [COUNT]
"""
import struct
import sys
from pathlib import Path

BOOT = Path(__file__).resolve().parents[1] / "work/disc/PSP_GAME/SYSDIR/BOOT.BIN"


class Elf:
    def __init__(self, path=BOOT, *, data=None):
        d = self.d = path.read_bytes() if data is None else data
        phoff, shoff = struct.unpack_from("<II", d, 28)
        phent, phnum, shent, shnum, stx = struct.unpack_from("<HHHHH", d, 42)
        self.seg = [struct.unpack_from("<8I", d, phoff + i * phent) for i in range(phnum)]
        self.sec = [struct.unpack_from("<10I", d, shoff + i * shent) for i in range(shnum)]
        names = self.sec[stx][4]
        self.sec = {d[names + s[0]:d.index(b"\0", names + s[0])].decode(): s for s in self.sec}
        self.low_only = set()
        self.refs = self._relocs()

    def off(self, va):
        for s in self.sec.values():
            if s[1] == 1 and s[3] <= va < s[3] + s[5]:
                return s[4] + va - s[3]
        raise ValueError(hex(va))

    def vaddr(self, off):
        for s in self.sec.values():
            if s[1] == 1 and s[3] and s[4] <= off < s[4] + s[5]:
                return s[3] + off - s[4]
        raise ValueError(hex(off))

    def word(self, va):
        return struct.unpack_from("<I", self.d, self.off(va))[0]

    def _relocs(self):
        """{site vaddr: target vaddr} for every relocated word, jal and lui pair."""
        refs = {}
        for name, s in self.sec.items():
            if s[1] != 0x700000A0:
                continue
            hi = []
            for i in range(s[4], s[4] + s[5], 8):
                off, info = struct.unpack_from("<II", self.d, i)
                kind, obase, abase = info & 0xFF, (info >> 8) & 0xFF, (info >> 16) & 0xFF
                site = self.seg[obase][2] + off
                base = self.seg[abase][2]
                if site >= self.sec[".bss"][3]:
                    continue
                w = self.word(site)
                if kind == 2:  # R_MIPS_32
                    refs[site] = (w + base) & 0xFFFFFFFF
                elif kind == 4:  # R_MIPS_26
                    refs[site] = base + ((w & 0x3FFFFFF) << 2)
                elif kind == 5:  # HI16, completed by the next LO16
                    hi.append((site, w))
                elif kind == 6:
                    lo = (w & 0xFFFF) - ((w & 0x8000) << 1)
                    for hsite, hw in hi:
                        refs[hsite] = refs[site] = (base + ((hw & 0xFFFF) << 16) + lo) & 0xFFFFFFFF
                    if not hi:
                        # Reused high register. Assuming zero turns BSS accesses into
                        # spurious string references in the middle of .data.
                        self.low_only.add(site)
                    hi = []
        return refs

    def cstr(self, va):
        try:
            o = self.off(va)
        except ValueError:
            return None
        s = self.d[o:self.d.find(b"\0", o)]
        if len(s) < 2:
            return None
        try:
            t = s[:60].decode("cp932")
        except UnicodeDecodeError:
            return None
        return t if all(c.isprintable() or c == "\n" for c in t) else None

    def dis(self, va, count=60):
        from capstone import CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32, Cs

        md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
        for a in range(va, va + 4 * count, 4):
            o = self.off(a)
            ins = next(md.disasm(self.d[o:o + 4], a), None)
            text = f"{ins.mnemonic} {ins.op_str}" if ins else f".word 0x{self.word(a):08x}"
            if a in self.refs:
                t = self.refs[a]
                s = self.cstr(t)
                text += f"    ; {t:#x}" + (f" {s!r}" if s else "")
            elif a in self.low_only:
                text += "    ; LO16 (shared high register)"
            print(f"{a:06x}: {text}")


def main(argv):
    e = Elf()
    cmd, arg = argv[0], argv[1]
    if cmd == "dis":
        e.dis(int(arg, 16), int(argv[2]) if len(argv) > 2 else 60)
        return
    if cmd == "find":
        va = e.vaddr(e.d.index(arg.encode("cp932")))
        print("string at", hex(va))
    else:
        va = int(arg, 16)
    for site, t in sorted(e.refs.items()):
        if t == va:
            print("ref", hex(site))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
