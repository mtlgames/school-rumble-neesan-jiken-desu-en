"""PSP UMD file listing and rebuild, adapted from translate-retro-game's iso9660.py.

Stream large files from the dump. Keep the exact bytes between files, including
the system area, directory records and any unused sectors.
"""
import struct

SECTOR = 2048


def listing(f):
    """Yield (absolute path, LBA, size, directory record offset)."""
    f.seek(16 * SECTOR)
    pvd = f.read(SECTOR)
    if pvd[1:6] != b"CD001":
        raise ValueError("expected a 2048-byte-sector ISO9660 image")
    yield from read_dir(f, pvd[156:190], "")


def read_dir(f, root, path):
    start = struct.unpack_from("<I", root, 2)[0] * SECTOR
    f.seek(start)
    data = f.read(struct.unpack_from("<I", root, 10)[0])
    i = 0
    while i < len(data):
        size = data[i]
        if not size:
            i += SECTOR - i % SECTOR
            continue
        rec = data[i:i + size]
        record = start + i
        i += size
        name = rec[33:33 + rec[32]]
        if name in (b"\x00", b"\x01"):
            continue
        child = path + "/" + name.decode("latin1").split(";")[0]
        if rec[25] & 2:
            yield from read_dir(f, rec, child)
        else:
            yield child, struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0], record


def both(value):
    return struct.pack("<I", value) + struct.pack(">I", value)


def transfer(src, dst, length):
    while length:
        block = src.read(min(length, 4 << 20))
        if not block:
            raise EOFError("short ISO read")
        dst.write(block)
        length -= len(block)


def rebuild(src, dst, replacements):
    """Write a new image to an empty file. Append files which outgrow their sectors."""
    files = sorted(listing(src), key=lambda row: row[1])
    unknown = replacements.keys() - {path for path, *_ in files}
    if unknown:
        raise ValueError(f"unknown ISO paths: {sorted(unknown)}")
    end = src.seek(0, 2)
    src.seek(0)
    records = []
    append = []
    for path, lba, size, record in files:
        start = lba * SECTOR
        if start < src.tell():
            raise ValueError(f"overlapping file {path}")
        transfer(src, dst, start - src.tell())
        new = replacements.get(path)
        capacity = size + (-size % SECTOR)
        if new is None:
            transfer(src, dst, size)
        elif len(new) <= capacity:
            dst.write(new)
            dst.write(bytes(max(0, size - len(new))))
            src.seek(start + max(size, len(new)))
            size = len(new)
        else:
            append.append((new, record))
            transfer(src, dst, size)
            continue
        records.append((record, lba, size))
    transfer(src, dst, end - src.tell())
    for data, record in append:
        records.append((record, dst.tell() // SECTOR, len(data)))
        dst.write(data)
        dst.write(bytes(-len(data) % SECTOR))
    sectors = dst.tell() // SECTOR
    for record, lba, size in records:
        dst.seek(record + 2)
        dst.write(both(lba) + both(size))
    dst.seek(16 * SECTOR + 80)
    dst.write(both(sectors))
    return len(files)
