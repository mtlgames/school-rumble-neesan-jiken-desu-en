"""The opening movie (USRDIR/sr.pmf) without its Japanese: the kana logo under "School Rumble" goes, Akira's teacup says
LUCK and the words that circle Hanai are English (gfx/movie.tsv). Needs ffmpeg with libx264.

    python -X utf8 tools/movie.py      # -> gfx/out/movie/sr.pmf, when a source is newer (the build does this too)

Only the pictures of SCENES are encoded again. Each keeps its place, type and byte count, and the movie's own headers
(AUD, SPS, PPS, SEI) stay: x264's slice gets the header those expect and zero bytes up to the old size. So the PSMF
packets, time stamps and sound are the original bytes.

gfx/movie.tsv: layer (front opaque, back faded and faster), angle in degrees at the scene's first picture (0 right,
90 up), radius and height in px, English ("|" breaks the line).
"""
import re
import struct
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import build
import gfx

MOVIE = "/PSP_GAME/USRDIR/sr.pmf"
OUT = gfx.GFX / "out/movie/sr.pmf"
SIZE = 480, 272
PICTURE = 58, 422  # the 4:3 picture between black bars
LOGO, CUP, HANAI = (70, 190), (1755, 1806), (1806, 1865)  # whole runs of pictures between two IDRs


def video(pmf):
    """The H.264 stream of a PSMF and where its bytes lie: [(offset in the stream, offset in the file, size)]."""
    pos, = struct.unpack_from(">I", pmf, 8)
    es, runs = bytearray(), []
    while pos < len(pmf):
        if pmf[pos:pos + 4] == b"\0\0\1\xba":
            pos += 14 + (pmf[pos + 13] & 7)
            continue
        if pmf[pos:pos + 3] != b"\0\0\1":
            raise ValueError(f"no packet at {pos:#x}")
        end = pos + 6 + struct.unpack_from(">H", pmf, pos + 4)[0]
        if pmf[pos + 3] == 0xE0:
            start = pos + 9 + pmf[pos + 8]
            runs.append((len(es), start, end - start))
            es += pmf[start:end]
        pos = end
    return bytes(es), runs


def nals(stream):
    """[(start code offset, end, type)]; a zero byte before the start code belongs to the unit before."""
    at = [m.start() for m in re.finditer(b"\0\0\1", stream)]
    return [(a, b, stream[a + 3] & 31) for a, b in zip(at, at[1:] + [len(stream)])]


def pictures(stream):
    """Per picture: (offset of its slice, end of the picture, slice type)."""
    units = nals(stream)
    ends = [a for a, _, t in units if t == 9][1:] + [len(stream)]
    slices = [(a, t) for a, _, t in units if t in (1, 5)]
    if len(slices) != len(ends):
        raise ValueError(f"{len(slices)} slices in {len(ends)} pictures")
    return [(a, end, t) for (a, t), end in zip(slices, ends)]


class Bits:
    def __init__(self, data=b""):
        self.text, self.pos = "".join(f"{b:08b}" for b in data), 0

    def u(self, n):
        self.pos += n
        return int(self.text[self.pos - n:self.pos] or "0", 2)

    def ue(self):
        zeros = self.text.index("1", self.pos) - self.pos
        self.pos += zeros
        return self.u(zeros + 1) - 1

    def se(self):
        v = self.ue()
        return (v + 1) // 2 if v % 2 else -(v // 2)

    def put(self, v, n):
        self.text += f"{v:0{n}b}"

    def put_ue(self, v):
        self.put(v + 1, 2 * (v + 1).bit_length() - 1)

    def put_se(self, v):
        self.put_ue(2 * v - 1 if v > 0 else -2 * v)


def headers(stream):
    """(bits of frame_num, first QP, deblocking fields present) of a stream's last SPS and PPS; checks the rest is
    plain. The movie's PPS changes from scene to scene."""
    units = {t: stream[a + 4:b].replace(b"\0\0\3", b"\0\0") for a, b, t in nals(stream) if t in (7, 8)}
    s, p = Bits(units[7]), Bits(units[8])
    profile = s.u(24) >> 16
    s.ue()
    frame_bits, order, refs = s.ue() + 4, s.ue(), s.ue()
    p.ue(), p.ue()
    cabac, _, groups, l0, l1, weighted, qp = p.u(1), p.u(1), p.ue(), p.ue(), p.ue(), p.u(3), p.se()
    _, chroma, deblocking, _, redundant = 26 + p.se(), p.se(), p.u(1), p.u(1), p.u(1)
    if (profile, order, refs, cabac, groups, l0, weighted, chroma, redundant) != (77, 2, 1, 1, 0, 0, 0, 0, 0):
        raise ValueError("the stream uses features this tool does not carry over")
    return frame_bits, 26 + qp, deblocking


def slice_header(bits, kind, kept, frame_bits, qp, deblocking):
    """Read a slice header: (type, frame number, IDR id, CABAC table, QP); bits stands at its end."""
    first, slice_type, pps = bits.ue(), bits.ue() % 5, bits.ue()
    frame = bits.u(frame_bits)
    idr = bits.ue() if kind == 5 else 0
    if first or pps or slice_type != (2 if kind == 5 else 0) or (slice_type == 0 and bits.u(2)):
        raise ValueError("unexpected slice")
    bits.u(2 if kind == 5 else 1 if kept else 0)  # how it is kept as a reference
    table = bits.ue() if slice_type == 0 else 0
    qp += bits.se()
    if deblocking and (bits.ue(), bits.se(), bits.se()) != (0, 0, 0):
        raise ValueError("unexpected deblocking")
    return frame, idr, table, qp


def fitted(old, new, old_set, new_set):
    """x264's slice new (after its start code) with the header that belongs in the place of the slice old."""
    kind = old[0] & 31
    if new[0] & 31 != kind:
        raise ValueError("picture types differ")
    # only the header is parsed: 64 bytes hold it
    raw = new[1:].rstrip(b"\0").replace(b"\0\0\3", b"\0\0")
    bits = Bits(raw[:64])
    _, _, table, qp = slice_header(bits, kind, new[0] >> 5, *new_set)
    was = Bits(old[1:65].replace(b"\0\0\3", b"\0\0"))
    kept = old[0] >> 5  # 0 for the last picture before an IDR: nothing refers to it
    frame, idr, _, _ = slice_header(was, kind, kept, *old_set)
    out = Bits()
    out.put_ue(0), out.put_ue(7 if kind == 5 else 5), out.put_ue(0), out.put(frame, old_set[0])
    if kind == 5:
        out.put_ue(idr), out.put(0, 2)
    else:
        out.put(0, 3 if kept else 2), out.put_ue(table)
    out.put_se(qp - old_set[1])
    if old_set[2]:
        out.put_ue(0), out.put_se(0), out.put_se(0)
    out.text += "1" * (-len(out.text) % 8)
    head = int(out.text, 2).to_bytes(len(out.text) // 8, "big")
    body = head + raw[-(-bits.pos // 8):]
    return old[:1] + re.sub(rb"\0\0(?=[\0-\3])", b"\0\0\3", body)


def decode(stream, first, last):
    """Pictures first..last-1 as RGB arrays."""
    cmd = ["ffmpeg", "-v", "error", "-f", "h264", "-i", "-", "-vf", f"select='between(n,{first},{last - 1})'",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, input=stream, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SIZE[1], SIZE[0], 3)


def encode(frames, qps):
    """x264: an IDR picture and P pictures with the given quantizers, one reference, as the console's movie has.
    The IDR's quantizer is the -crf; zones only reach the P pictures (and with -qp they would be capped)."""
    zones = "/".join(f"{i},{i},q={q}" for i, q in enumerate(qps))
    cmd = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "480x272", "-r", "30000/1001",
           "-i", "-", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-profile:v", "main", "-level", "2.1", "-preset",
           "slower", "-crf", str(qps[0]), "-x264-params",
           "ipratio=1:bframes=0:ref=1:weightp=0:slices=1:threads=1:scenecut=0:keyint=infinite:cabac=1:deblock=0,0:psy=0:"
           f"mbtree=0:aq-mode=0:chroma-qp-offset=0:aud=1:repeat-headers=1:zones={zones}", "-f", "h264", "-"]
    return subprocess.run(cmd, input=np.stack(frames).tobytes(), capture_output=True, check=True).stdout


def replace(stream, first, frames):
    """The stream with frames in the place of the pictures from first on; every picture keeps its size."""
    places = pictures(stream)[first:first + len(frames)]
    starts = [i for i, (*_, kind) in enumerate(places) if kind == 5] + [len(places)]
    if starts[0]:
        raise ValueError(f"picture {first} is no IDR")
    out = bytearray(stream)
    with ThreadPoolExecutor(4) as pool:
        for part in pool.map(lambda a, b: fit(stream, places[a:b], frames[a:b], first + a), starts, starts[1:]):
            for at, data in part:
                out[at:at + len(data)] = data
    return bytes(out)


def fit(stream, places, frames, first):
    """[(offset, bytes)] for one IDR run: encoded again with coarser quantizers until every picture fits its place."""
    old_set, qps = headers(stream[:places[0][0]]), [18] * len(frames)
    for _ in range(16):
        made = encode(frames, qps)
        new_set = headers(made)
        slices = [fitted(stream[a + 3:end], made[b + 3:stop], old_set, new_set)
                  for (a, end, _), (b, stop, _) in zip(places, pictures(made), strict=True)]
        over = [len(s) + 3 - (end - a) for s, (a, end, _) in zip(slices, places)]
        if max(over) <= 0:
            break
        # 6 steps halve the size
        qps = [min(51, q + max(1, round(6 * np.log2(1 + o / (end - a))))) if o > 0 else q
               for q, o, (a, end, _) in zip(qps, over, places)]
    else:
        raise ValueError(f"too big: {[(first + i, o) for i, o in enumerate(over) if o > 0]}")
    print(f"movie: pictures {first} to {first + len(frames) - 1} again, quantizer {min(qps)} to {max(qps)}", flush=True)
    return [(a + 3, s.ljust(end - a - 3, b"\0")) for s, (a, end, _) in zip(slices, places)]


def logo(old):
    """The English logo alone. Its clean picture (102) shrinks as the original does while the kana fly over it."""
    n0 = LOGO[0]
    clean = old[102 - n0].copy()
    clean[:, :PICTURE[0] + 3] = clean[:, PICTURE[1] - 3:] = clean[:3] = clean[-3:] = 253
    clean = Image.fromarray(clean)
    out = []
    for n, px in enumerate(old, n0):
        if 103 <= n <= 184:
            t = min(1.0, (n - (n % 5 == 4) - 102) / 52)  # every fifth picture repeats: it has hardly any bytes
            left, right = 75 + 13 * t, 401 - 12.5 * t  # the red letters' edges, measured at 102 and from 154 on
            top, bottom = 49 + 7 * t, 173 - 2 * t
            sx, sy = (401 - 75) / (right - left), (173 - 49) / (bottom - top)
            im = clean.transform(SIZE, Image.Transform.AFFINE, (sx, 0, 75 - left * sx, 0, sy, 49 - top * sy),
                                 Image.Resampling.BICUBIC, fillcolor=(253, 253, 253))
            px = np.array(im)
            px[:, :PICTURE[0]] = px[:, PICTURE[1]:] = 0
        elif 185 <= n:  # it bursts: the kana pieces and their shadows are at the bottom
            p = px.astype(float)
            fade = np.clip((np.arange(SIZE[1]) - 172) / 18, 0, 1)[:, None, None]
            fade = np.where((p[..., 0] - p[..., 1] > 12)[..., None], 0, fade)  # not on the red letters
            fade[160:][grown(p[..., 2] - p[..., 0] > 8, 5)[160:]] = 1
            p += (253 - p) * fade
            px = p.round().astype(np.uint8)
            px[:, :PICTURE[0]] = px[:, PICTURE[1]:] = 0
        out.append(px)
    return out


def grown(mask, size):
    return np.asarray(Image.fromarray(mask).convert("L").filter(ImageFilter.MaxFilter(size))) > 0


def shrunk(mask, size):
    return ~grown(~mask, size)


def body(px):
    """Hanai: the only cool colours of the picture (white, grey, navy), joined to one piece from his belt outwards."""
    p = px.astype(int)
    cool = (p[..., 2] >= p[..., 0] - 8) & (p[..., 1] >= p[..., 0] - 25)
    cool[:, :170], cool[:, 312:] = False, False
    head = np.zeros_like(cool)
    head[28:66, 218:262] = grown(shrunk(cool, 5), 7)[28:66, 218:262]
    return joined(shrunk(grown(cool, 9), 9)) | head


# his feet in the four stances of the scene
FEET = [("206,231 215,233 214,254 205,256 194,259 189,261 187,257 198,248 205,240",
         "261,232 271,231 274,243 282,250 292,257 290,261 283,261 265,256 263,246"),
        ("199,231 208,231 211,246 204,253 192,260 188,257 195,247 198,240",
         "265,237 275,235 278,246 290,257 288,262 282,261 268,256 266,246"),
        ("196,230 205,230 204,247 193,254 181,257 179,253 189,246 195,240",
         "270,239 281,237 284,247 296,258 293,263 286,262 271,257"),
        ("194,228 204,229 203,248 190,251 178,253 175,249 187,242 194,237",
         "279,239 289,237 291,247 303,259 301,264 293,265 280,258")]


def drawn(*shapes):
    im = Image.new("L", SIZE)
    for corners in shapes:
        ImageDraw.Draw(im).polygon(corners, fill=255)
    return np.asarray(im) > 0


def face_and_feet(px, mask):
    """Shapes for the skin the mask lacks: the face hangs from the hair, the feet are the stance that fits best."""
    ys, xs = np.nonzero(mask[:56, 215:265])
    top, left, right = ys.min(), xs.min() + 215, xs.max() + 215
    middle = (left + right) / 2
    face = [(left + 3, top + 12), (right - 3, top + 12), (right - 4, top + 30), (middle + 6, top + 40),
            (middle + 7, top + 50), (middle - 7, top + 50), (middle - 6, top + 40), (left + 4, top + 30)]
    skin = np.abs(px.astype(int) - (240, 200, 172)).max(-1) < 35
    shade = np.abs(px.astype(int) - (185, 140, 105)).max(-1) < 30
    stances = [drawn(*([tuple(map(int, p.split(","))) for p in foot.split()] for foot in pair)) for pair in FEET]
    return drawn(face) | (max(stances, key=lambda s: skin[s].mean()) & grown(shrunk(skin | shade, 3), 5))


def joined(mask):
    """The parts of a mask that hang together with Hanai's belt."""
    im = Image.fromarray(mask).convert("L").copy()
    for x, y in ((238, 150), (238, 160)):
        if im.getpixel((x, y)) == 255:
            ImageDraw.floodfill(im, (x, y), 128)
    return np.asarray(im) == 128


def hanai(old, rows):
    """Hanai's scene: the swirl turns at a steady rate, so the pictures around each one, turned back, show what is
    behind its words. Runs at 24 pictures a second: every fifth is a repeat."""
    turn, centre = 0.54, (247, 113)
    middle, start = (236, 135), HANAI[0]
    speed = {"front": 5.75, "back": 7.0}  # degrees a film picture
    film = [n - n // 5 for n in range(start, start + len(old))]
    first = {f: i for i, f in reversed(list(enumerate(film)))}
    words = [(layer, float(angle), float(radius),
              gfx.text(en.split("|"), "LilitaOne-Regular.ttf", 40, fill=(44, 36, 26, 255), leading=0.8, levels=256), float(tall))
             for layer, angle, radius, tall, en, *_ in rows]
    masks = {f: body(old[i]) for f, i in first.items()}
    masks = {f: m | face_and_feet(old[first[f]], m) for f, m in masks.items()}
    bare = {f: Image.fromarray(np.dstack([old[first[f]], (~grown(m, 9)).astype(np.uint8) * 255])) for f, m in masks.items()}
    sleeves = np.zeros(SIZE[::-1], bool)
    sleeves[82:152, 166:316] = True  # the hands are here

    def picture(f):
        px = old[first[f]].astype(float)
        near = [g for g in first if abs(g - f) <= 8]
        stack = np.stack([np.asarray(bare[g].rotate(turn * (g - f), Image.Resampling.BILINEAR, center=centre))
                          for g in near], 2)  # rows, columns, pictures, RGBA
        seen = stack[..., 3] >= 250
        seen[:, :PICTURE[0] + 2] = seen[:, PICTURE[1] - 2:] = False
        light = np.where(seen, stack[..., :3].sum(-1, dtype=np.int16), -1)
        count = seen.sum(-1)
        rank = len(near) - 1 - np.round(np.maximum(count - 1, 0) * 0.25).astype(int)  # upper quarter: no ink
        pick = np.take_along_axis(np.argsort(light, -1), rank[..., None], -1)
        plate = np.take_along_axis(stack[..., :3], pick[..., None], 2)[:, :, 0]
        plate = np.where(count[..., None] > 0, plate, px)
        # ink is the plate darkened; whatever differs from it otherwise, beside the body, is a hand
        ink = np.array([44, 36, 26])
        a = np.clip(((plate - px) * (plate - ink)).sum(-1) / ((plate - ink) ** 2).sum(-1), 0, 1)[..., None]
        rest = np.abs(plate * (1 - a) + ink * a - px).max(-1)
        limb = (rest > 22) & (px.max(-1) > 115) & sleeves
        limb = shrunk(grown(shrunk(limb, 3), 11), 5)  # no specks; the outlines around and in it come back
        limb = joined(masks[f] | limb) & ~masks[f]
        keep = grown(masks[f], 3) | limb | (np.abs(plate - px).max(-1) < 12)
        out = Image.fromarray(np.where(keep[..., None], px, plate).round().astype(np.uint8)).convert("RGBA")
        layer = Image.new("RGBA", SIZE)
        for kind, angle, radius, im, tall in words:
            at = np.radians(angle - speed[kind] * (f - film[0]))
            w, h = round(im.width * tall / im.height), round(tall)
            word = im.resize((w, h), Image.Resampling.LANCZOS)
            if kind == "back":
                word.putalpha(word.getchannel("A").point(lambda v: v * 45 // 100))
            x, y = middle[0] + radius * np.cos(at) - w / 2, middle[1] - radius * np.sin(at) - h / 2
            whole = Image.new("RGBA", SIZE)
            whole.paste(word, (round(x), round(y)))
            layer.alpha_composite(whole)
        free = ~(masks[f] | limb)
        free[:, :PICTURE[0]] = free[:, PICTURE[1]:] = False
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), Image.fromarray(free).convert("L")))
        out.alpha_composite(layer)
        return np.asarray(out.convert("RGB"))

    with ThreadPoolExecutor(4) as pool:
        made = dict(zip(first, pool.map(picture, first)))
    return [made[f] for f in film]


# where 寿 stands on Akira's cup: from that picture on, the green left of the fingers and the middle of the lettering
CUPS = {1797: ("58,145 70,145 71,150 69,154 66,158 65,162 66,168 66,174 58,174", (62, 160)),
        1800: ("110,148 124,148 125,153 121,156 120,160 120,166 121,172 123,177 110,177", (115, 163)),
        1802: ("172,151 187,151 189,156 186,159 185,163 185,172 187,178 184,180 172,180", (179, 166)),
        1805: ("228,155 243,155 246,158 243,162 242,166 242,172 243,178 244,182 241,184 228,184", (235, 170))}


def cup(old):
    """寿 (long life, good luck) on Akira's teacup as LUCK, one letter under the other: it is as narrow as the kanji."""
    word = Image.new("RGBA", (8, 31))
    for i, letter in enumerate("LUCK"):
        big = gfx.text([letter], "LiberationSansNarrow-Bold.ttf", 40, fill=(38, 46, 28, 255), levels=256)
        word.paste(big.resize((8, 7), Image.Resampling.BOX), (0, 8 * i))
    out = []
    for n, px in enumerate(old, CUP[0]):
        if n >= min(CUPS):
            corners, (x, y) = CUPS[max(k for k in CUPS if k <= n)]
            green = drawn([tuple(map(int, p.split(","))) for p in corners.split()])
            glaze = np.median(px[green & (px.max(-1) > 125)], 0)
            ink = grown(np.abs(px - glaze).max(-1) > 14, 3) & green
            im = Image.fromarray(np.where(ink[..., None], glaze, px).round().astype(np.uint8))
            im.paste(word, (x - word.width // 2, y - word.height // 2), word)
            px = np.array(im)
        out.append(px)
    return out


def make(pmf):
    stream, runs = video(pmf)
    new = replace(stream, LOGO[0], logo(decode(stream, *LOGO)))
    new = replace(new, CUP[0], cup(decode(stream, *CUP)))
    new = replace(new, HANAI[0], hanai(decode(stream, *HANAI), gfx.rows("movie")))
    out = bytearray(pmf)
    for at, place, size in runs:
        out[place:place + size] = new[at:at + size]
    return bytes(out)


def fresh():
    """The English movie, made again when a source is newer (the build calls this)."""
    sources = [Path(__file__), Path(gfx.__file__), gfx.GFX / "movie.tsv"]
    if not OUT.exists() or OUT.stat().st_mtime < max(p.stat().st_mtime for p in sources):
        with build.ROM.open("rb") as rom:
            data = make(build.reader(rom)(MOVIE))
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(data)
    return OUT.read_bytes()


if __name__ == "__main__":
    fresh()
