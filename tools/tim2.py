"""Decode the game's TIM2 pictures and render every image on the disc for the graphics survey.

    python -X utf8 tools/tim2.py OUTDIR      # OUTDIR/<peta offset>.png, plus sheetNN.png contact sheets
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.append(str(Path(__file__).parent))
import gppk  # noqa: E402

PTD = Path(__file__).resolve().parents[1] / "work/disc/PSP_GAME/USRDIR/peta.ptd"


def unswizzle(img, stride, h):
    """PSP swizzle: the image is stored as 16-byte x 8-row tiles. stride = bytes per row (a multiple of 16)."""
    out = bytearray(stride * h)
    src = 0
    for ty in range(0, h, 8):
        for tx in range(0, stride, 16):
            for y in range(ty, ty + 8):
                if y < h:
                    out[y * stride + tx:y * stride + tx + 16] = img[src:src + 16]
                src += 16
    return bytes(out)


def decode(d):
    """RGBA image of the first picture in a TIM2 file (pixels are PSP-swizzled)."""
    assert d[:4] == b"TIM2"
    at = 16 if d[5] == 0 else 128
    _, clut_size, img_size, hdr, colors, _, _, clut_type, img_type, w, h = struct.unpack_from("<IIIHHBBBBHH", d, at)
    img = d[at + hdr:at + hdr + img_size]
    clut = d[at + hdr + img_size:at + hdr + img_size + clut_size]
    bpp = {2: 24, 3: 32, 4: 4, 5: 8}[img_type]
    # rows are padded to the 16-byte tile width; the stored size gives the padded stride
    stride = max((w * bpp + 7) // 8 + 15 & ~15, len(img) // h & ~15)
    img = unswizzle(img, stride, len(img) // stride)
    if img_type in (2, 3):
        mode = "RGBA" if img_type == 3 else "RGB"
        return Image.frombuffer(mode, (w, h), img, "raw", mode, stride, 1).convert("RGBA")
    if img_type == 4:  # 4bpp, low nibble first
        img = bytes(v for b in img for v in (b & 15, b >> 4))
        stride *= 2
    assert clut_type & 0x3F == 3, clut_type
    pal = [clut[i * 4:i * 4 + 4] for i in range(colors)]
    out = bytearray()
    for y in range(h):
        for v in img[y * stride:y * stride + w]:
            out += pal[v]
    return Image.frombytes("RGBA", (w, h), bytes(out))


def swizzle(img, stride, h):
    """Inverse of unswizzle; rows past h are zero."""
    img = img.ljust(stride * (h + -h % 8), b"\0")
    out = bytearray()
    for ty in range(0, h, 8):
        for tx in range(0, stride, 16):
            for y in range(ty, ty + 8):
                out += img[y * stride + tx:y * stride + tx + 16]
    return bytes(out)


def encode(d, png):
    """The TIM2 file d with its picture replaced by png (same size). Indexed pictures keep their palette: each
    pixel takes the nearest entry, compared with colour weighted by alpha."""
    at = 16 if d[5] == 0 else 128
    _, clut_size, img_size, hdr, colors, _, _, _, img_type, w, h = struct.unpack_from("<IIIHHBBBBHH", d, at)
    im = Image.open(png).convert("RGBA")
    if im.size != (w, h):
        raise ValueError(f"{png}: {im.size}, expected {(w, h)}")
    start = at + hdr
    bpp = {3: 32, 4: 4, 5: 8}[img_type]
    stride = max((w * bpp + 7) // 8 + 15 & ~15, img_size // h & ~15)
    rows = img_size // stride
    linear = bytearray(unswizzle(d[start:start + img_size], stride, rows))
    if img_type == 3:
        data, line = im.tobytes(), w * 4
    else:
        clut = np.frombuffer(d, np.uint8, colors * 4, start + img_size).reshape(-1, 4).astype(np.int32)

        def weigh(c):
            return np.concatenate([c[..., :3] * c[..., 3:] // 255, c[..., 3:] * 2], axis=-1)
        px, back = np.unique(np.asarray(im).reshape(-1, 4), axis=0, return_inverse=True)
        near = ((weigh(px.astype(np.int32))[:, None] - weigh(clut)[None]) ** 2).sum(-1).argmin(1)
        idx = near[back.reshape(-1)].astype(np.uint8).reshape(h, w)
        line = w
        if img_type == 4:
            idx = np.pad(idx, ((0, 0), (0, w % 2)))
            idx = idx[:, ::2] | idx[:, 1::2] << 4
            line = idx.shape[1]
        data = idx.astype(np.uint8).tobytes()
    for y in range(h):
        linear[y * stride:y * stride + line] = data[y * line:(y + 1) * line]
    return d[:start] + swizzle(bytes(linear), stride, rows)[:img_size] + d[start + img_size:]


def pictures():
    """(offset, data) for every TIM2 in peta.ptd: GPPK-packed or stored raw on a sector boundary."""
    d = PTD.read_bytes()
    for p in range(0, len(d), 0x800):
        if d[p:p + 4] == b"GPPK":
            o = gppk.decompress(d, p)[0]
            if o[:4] == b"TIM2":
                yield p, o
        elif d[p:p + 4] == b"TIM2":
            yield p, d[p:]


def sheets(files, out, cell=(240, 160), cols=5, rows=8):
    for n in range(0, len(files), cols * rows):
        sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (90, 60, 90))
        draw = ImageDraw.Draw(sheet)
        for i, f in enumerate(files[n:n + cols * rows]):
            im = Image.open(f).convert("RGBA")
            label = f"{f.stem} {im.width}x{im.height}"
            im.thumbnail((cell[0] - 4, cell[1] - 14))
            x, y = i % cols * cell[0], i // cols * cell[1]
            sheet.paste(im, (x + 2, y + 12), im)
            draw.text((x + 2, y), label, fill=(255, 255, 0))
        sheet.save(out / f"sheet{n // (cols * rows):02}.png")


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    files, failed = [], []
    for p, data in pictures():
        try:
            decode(data).save(out / f"{p:07x}.png")
            files.append(out / f"{p:07x}.png")
        except Exception as e:  # listed, not hidden: the survey must cover every picture
            failed.append((hex(p), repr(e)))
    sheets(files, out)
    print(len(files), "decoded;", len(failed), "failed", failed[:10])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
