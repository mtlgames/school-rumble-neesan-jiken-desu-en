"""Routes through the script: which messages a block shows, in order, and which choice or flag leads to them.

Bytecode (docs/re/script.md, "Bytecode"): opcode, then operands. An expression operand is a run of tokens closed by
FF; a message slot or jump target is a raw u16, targets counted from the start of the code section.
"""
import struct
from functools import lru_cache

import build
import srp

# opcode -> operands: e = expression, u = u16. Counts read from the handlers (jump table at EBOOT 0x46184).
OPS = {0x00: "", 0x02: "ue", 0x03: "u", 0x04: "u", 0x11: "e", 0x12: "u", 0x13: "e", 0x14: "e", 0x18: "ee", 0x19: "ee",
       0x1a: "e", 0x1b: "e", 0x1c: "e", 0x1d: "ee", 0x20: "eu", 0x21: "eu", 0x22: "", 0x23: "u", 0x24: "u", 0x28: "eeee",
       0x29: "eee", 0x2a: "eee", 0x2b: "ee", 0x2c: "eee", 0x2d: "e", 0x2e: "eeeeee", 0x2f: "eeeeee", 0x30: "eee",
       0x38: "ee", 0x39: "e", 0x3a: "", 0x3b: "ee", 0x3c: "eeee", 0x40: "ee", 0x41: "e", 0x42: "ee", 0x43: "e",
       0x48: "eee", 0x49: "eee", 0x4a: "ee", 0x4b: "e", 0x4c: "e", 0x50: "ee", 0x51: "e", 0x52: "e", 0x53: "e",
       0x54: "eeeee", 0x55: "eeee", 0x56: "eeee", 0x57: "eeee", 0x58: "eeeeee", 0x59: "eeeeee", 0x5a: "eeeeeee",
       0x5b: "eeeeeeeeeee", 0x5c: "ee", 0x5d: "ee", 0x60: ""}
REFS = {0x88: "var", 0x89: "flag"}
# operators the script's conditions use, read from their handlers (jump table at EBOOT 0x46338)
COMPARE = {0xCA: ">", 0xCB: ">=", 0xCC: "<", 0xCD: "<=", 0xCE: "="}
AND = 0xD3
# constants hold 7 bits a byte, low bits first, bit 7 always set; so FF can occur inside one
CONST = {0x80: 1, 0x81: 2, 0x82: 3, 0x83: 4, 0x84: 5}


def expression(code, at):
    """(tokens in postfix order, next position). Tokens: int constant, ("var", n), ("flag", n) or ("op", byte)."""
    out = []
    while (b := code[at]) != 0xFF:
        n = CONST.get(b, 2 if b in REFS else 0)
        value = sum((c & 0x7F) << 7 * i for i, c in enumerate(code[at + 1:at + 1 + n]))
        out.append(value if b in CONST else (REFS.get(b, "op"), value if b in REFS else b))
        at += 1 + n
    return out, at + 1


def instructions(block):
    """{position: (opcode, operands, next position)} for the whole code section."""
    code, at, out = block.code, 0, {}
    while at < len(code):
        op, start, args = code[at], at, []
        at += 1
        for kind in OPS[op]:
            if kind == "u":
                args.append(struct.unpack_from("<H", code, at)[0])
                at += 2
            else:
                value, at = expression(code, at)
                args.append(value)
        out[start] = op, args, at
    return out


@lru_cache(None)
def archive():
    with build.ROM.open("rb") as src:
        return dict(srp.unpack(build.reader(src)(build.SCRIPT)))


@lru_cache(None)
def walk(key):
    """[(kind, value, conditions)] in code order: show (table slot), pick (slot of a choice) and next (block key).
    conditions: the (test, wanted result) pairs of the branches around it; a test of the player's answer is
    ("pick", block key, slot, option from 1). The compiler only wrote forward if/else."""
    block = archive()[key]
    code = instructions(block)
    before = {after: at for at, (_, _, after) in code.items()}
    out, regions, picked = [], [(len(block.code), ())], None
    for at, (op, args, _) in code.items():
        while regions[-1][0] <= at:
            regions.pop()
        inside = regions[-1][1]
        if op == 0x02:
            end, test = args[0], tuple(args[1])
            if test[0] == ("var", 1):  # the answer; every such test is "== option"
                assert test[2] == ("op", 0xCE) and picked is not None
                test = "pick", key, picked, test[1]
            last = before[end]
            assert end > at, f"block {block.pos:#x}: loop at {at:#x}"
            if last > at and code[last][0] in (0x03, 0x04):
                regions.append((code[last][1][0], inside + ((test, False),)))
            regions.append((end, inside + ((test, True),)))
        elif op in (0x20, 0x23):
            out.append(("show", args[-1], inside))
        elif op == 0x21:
            out.append(("pick", args[-1], inside))
            picked = args[-1]
        elif op == 0x18 and args[0] == [("var", 2)] or op == 0x13 and isinstance(args[0][0], int):
            out.append(("next", args[-1][0], inside))
    return out


@lru_cache(None)
def routes():
    """({block: [(block before it, conditions)]}, {block: conditions that hold on every way there}). Chapter flows
    (0x?000000) start afresh."""
    into = {key: [] for key in archive()}
    for key in archive():
        for kind, target, when in walk(key):
            if kind == "next" and key & 0xFFFFFF:
                into[target].append((key, when))
    held = {key: None if ways else frozenset() for key, ways in into.items()}  # None: no way there seen yet
    changed = True
    while changed:
        changed = False
        for key, ways in into.items():
            sets = [held[k] | set(when) for k, when in ways if held[k] is not None]
            if sets and (new := frozenset.intersection(*sets)) != held[key]:
                held[key], changed = new, True
    return into, held


def order(keys):
    """The blocks so that each comes after every block that leads to it, else lowest key first. A loop stays together
    and starts where the story enters it."""
    into, _ = routes()
    return arrange({k: {p for p, _ in into[k]} & set(keys) for k in keys})


def arrange(before):
    """order() for {block: blocks before it}."""
    past = {}
    for k in before:
        past[k], todo = set(), [k]
        while todo:
            new = before[todo.pop()] - past[k]
            past[k] |= new
            todo += new
    out, left = [], sorted(before)
    while left:
        for k in left:
            loop = {j for j in left if j == k or j in past[k] and k in past[j]}
            if past[k] <= loop.union(out):
                break
        if len(loop) == 1:
            out.append(k)
        else:
            entry = min((j for j in loop if before[j] - loop), default=min(loop))
            out += [entry, *arrange({j: before[j] & loop - {entry} for j in loop - {entry}})]
        left = [j for j in left if j not in loop]
    return out
