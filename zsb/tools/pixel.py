#!/usr/bin/env python3
"""pixel.py -- the pedals' dot-matrix screen art: a 5x7 LCD font, a 128x32 title strip per effect and 12x12 category
icons, all as 1-bit LCD pixel grids, rendered to PNG as lit dots.

Titles: effects from the ZoomMultistompZDL community pack use the title area (top 32 rows) of their own on-device
cover (MIT licensed, (c) the ZoomMultistompZDL contributors). Every other effect gets an original title drawn here
in the same style -- name in a chunky dot font plus a motif for its category, varied per effect. The pedal maker's
own stock screen art is not used."""
import base64, hashlib, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# ---------------------------------------------------------------- 5x7 font (rows, bit 4 = leftmost column)
_F = {
 " ": "00 00 00 00 00 00 00", "!": "04 04 04 04 04 00 04", '"': "0A 0A 0A 00 00 00 00", "#": "0A 0A 1F 0A 1F 0A 0A",
 "$": "04 0F 14 0E 05 1E 04", "%": "18 19 02 04 08 13 03", "&": "0C 12 14 08 15 12 0D", "'": "0C 04 08 00 00 00 00",
 "(": "02 04 08 08 08 04 02", ")": "08 04 02 02 02 04 08", "*": "00 04 15 0E 15 04 00", "+": "00 04 04 1F 04 04 00",
 ",": "00 00 00 00 0C 04 08", "-": "00 00 00 1F 00 00 00", ".": "00 00 00 00 00 0C 0C", "/": "00 01 02 04 08 10 00",
 "0": "0E 11 13 15 19 11 0E", "1": "04 0C 04 04 04 04 0E", "2": "0E 11 01 02 04 08 1F", "3": "1F 02 04 02 01 11 0E",
 "4": "02 06 0A 12 1F 02 02", "5": "1F 10 1E 01 01 11 0E", "6": "06 08 10 1E 11 11 0E", "7": "1F 01 02 04 08 08 08",
 "8": "0E 11 11 0E 11 11 0E", "9": "0E 11 11 0F 01 02 0C", ":": "00 0C 0C 00 0C 0C 00", ";": "00 0C 0C 00 0C 04 08",
 "<": "02 04 08 10 08 04 02", "=": "00 00 1F 00 1F 00 00", ">": "08 04 02 01 02 04 08", "?": "0E 11 01 02 04 00 04",
 "@": "0E 11 01 0D 15 15 0E", "A": "0E 11 11 11 1F 11 11", "B": "1E 11 11 1E 11 11 1E", "C": "0E 11 10 10 10 11 0E",
 "D": "1C 12 11 11 11 12 1C", "E": "1F 10 10 1E 10 10 1F", "F": "1F 10 10 1E 10 10 10", "G": "0E 11 10 17 11 11 0F",
 "H": "11 11 11 1F 11 11 11", "I": "0E 04 04 04 04 04 0E", "J": "07 02 02 02 02 12 0C", "K": "11 12 14 18 14 12 11",
 "L": "10 10 10 10 10 10 1F", "M": "11 1B 15 15 11 11 11", "N": "11 11 19 15 13 11 11", "O": "0E 11 11 11 11 11 0E",
 "P": "1E 11 11 1E 10 10 10", "Q": "0E 11 11 11 15 12 0D", "R": "1E 11 11 1E 14 12 11", "S": "0F 10 10 0E 01 01 1E",
 "T": "1F 04 04 04 04 04 04", "U": "11 11 11 11 11 11 0E", "V": "11 11 11 11 11 0A 04", "W": "11 11 11 15 15 15 0A",
 "X": "11 11 0A 04 0A 11 11", "Y": "11 11 11 0A 04 04 04", "Z": "1F 01 02 04 08 10 1F", "[": "0E 08 08 08 08 08 0E",
 "\\": "00 10 08 04 02 01 00", "]": "0E 02 02 02 02 02 0E", "^": "04 0A 11 00 00 00 00", "_": "00 00 00 00 00 00 1F",
 "`": "08 04 02 00 00 00 00", "a": "00 00 0E 01 0F 11 0F", "b": "10 10 16 19 11 11 1E", "c": "00 00 0E 10 10 11 0E",
 "d": "01 01 0D 13 11 11 0F", "e": "00 00 0E 11 1F 10 0E", "f": "06 09 08 1C 08 08 08", "g": "00 0F 11 11 0F 01 0E",
 "h": "10 10 16 19 11 11 11", "i": "04 00 0C 04 04 04 0E", "j": "02 00 06 02 02 12 0C", "k": "10 10 12 14 18 14 12",
 "l": "0C 04 04 04 04 04 0E", "m": "00 00 1A 15 15 11 11", "n": "00 00 16 19 11 11 11", "o": "00 00 0E 11 11 11 0E",
 "p": "00 00 1E 11 1E 10 10", "q": "00 00 0D 13 0F 01 01", "r": "00 00 16 19 10 10 10", "s": "00 00 0E 10 0E 01 1E",
 "t": "08 08 1C 08 08 09 06", "u": "00 00 11 11 11 13 0D", "v": "00 00 11 11 11 0A 04", "w": "00 00 11 11 15 15 0A",
 "x": "00 00 11 0A 04 0A 11", "y": "00 00 11 11 0F 01 0E", "z": "00 00 1F 02 04 08 1F", "{": "02 04 04 08 04 04 02",
 "|": "04 04 04 04 04 04 04", "}": "08 04 04 02 04 04 08", "~": "00 00 08 15 02 00 00",
}
FONT = {c: [int(x, 16) for x in v.split()] for c, v in _F.items()}

def glyph(c):
    return FONT.get(c, FONT["?"])

def text_grid(text, sx=1, sy=1, bold=False, gap=1):
    """text -> boolean grid (h = 7*sy) in the 5x7 font, each font dot sx x sy LCD pixels"""
    cw = 5 * sx + (1 if bold else 0)
    w = max(1, len(text) * (cw + gap) - gap)
    g = np.zeros((7 * sy, w), bool)
    for i, c in enumerate(text):
        x0 = i * (cw + gap)
        for r, bits in enumerate(glyph(c)):
            for col in range(5):
                if bits >> (4 - col) & 1:
                    g[r * sy:(r + 1) * sy, x0 + col * sx:x0 + (col + 1) * sx] = True
                    if bold: g[r * sy:(r + 1) * sy, x0 + col * sx + 1:x0 + (col + 1) * sx + 1] = True
    return g

def blit(dst, src, x, y, mode="or"):
    h, w = src.shape
    H, W = dst.shape
    xs, ys = max(0, -x), max(0, -y)
    xe, ye = min(w, W - x), min(h, H - y)
    if xe <= xs or ye <= ys: return
    d = dst[y + ys:y + ye, x + xs:x + xe]
    s = src[ys:ye, xs:xe]
    if mode == "or": d |= s
    elif mode == "xor": d ^= s
    elif mode == "clear": d &= ~s

# ---------------------------------------------------------------- render
INK = (236, 250, 255)
def to_png(grid, scale=2, ink=INK, glow=True):
    """lit LCD pixels as square dots (scale x scale), with a faint bloom, on transparency"""
    h, w = grid.shape
    W, H = w * scale, h * scale
    a = np.kron(grid.astype(np.uint8), np.ones((scale, scale), np.uint8)) * 255
    if scale >= 3:   # a hairline gap between dots, like a real matrix
        a[scale - 1::scale, :] = (a[scale - 1::scale, :] * 0.55).astype(np.uint8)
        a[:, scale - 1::scale] = (a[:, scale - 1::scale] * 0.55).astype(np.uint8)
    alpha = Image.fromarray(a)
    if glow:
        bloom = alpha.filter(ImageFilter.GaussianBlur(scale * 1.2)).point(lambda v: v * 70 // 255)
        alpha = Image.fromarray(np.maximum(np.array(alpha), np.array(bloom)))
    img = Image.new("RGBA", (W, H), ink + (0,))
    img.putalpha(alpha)
    return img

# ---------------------------------------------------------------- title strips (128 x 32)
TW, TH = 128, 32

def cover_title(b64):
    bits = np.unpackbits(np.frombuffer(base64.b64decode(b64), np.uint8)).reshape(64, 128).astype(bool)
    return bits[:TH].copy()

def _h(name, k=0):
    return int(hashlib.md5((name + str(k)).encode()).hexdigest()[:8], 16)

def _name_grid(name):
    """the biggest chunky rendering of the name that fits 124 px: 2x3 bold, 2x2 bold, 2x2, 1x2 bold, 1x1"""
    for sx, sy, bold, gap in ((2, 3, True, 1), (2, 3, False, 1), (2, 2, True, 1), (2, 2, False, 1), (1, 3, True, 1), (1, 2, True, 1), (1, 2, False, 1), (1, 1, False, 1)):
        g = text_grid(name, sx, sy, bold, gap)
        if g.shape[1] <= 124: return g
    return text_grid(name[:20], 1, 1, False, 1)

def _line(g, x0, y0, x1, y1):
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(n + 1):
        x = int(round(x0 + (x1 - x0) * i / n)); y = int(round(y0 + (y1 - y0) * i / n))
        if 0 <= y < g.shape[0] and 0 <= x < g.shape[1]: g[y, x] = True

def _frame(g, x0, y0, x1, y1, dotted=False, corners=False):
    for x in range(x0, x1 + 1):
        if not dotted or x % 2 == 0: g[y0, x] = g[y1, x] = True
    for y in range(y0, y1 + 1):
        if not dotted or y % 2 == 0: g[y, x0] = g[y, x1] = True
    if corners:
        for (cx, cy) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            g[max(0, cy - 1):cy + 2, max(0, cx - 1):cx + 2] = True

def title_art(name, fam):
    """an original title strip for an effect, styled per category, varied per name"""
    g = np.zeros((TH, TW), bool)
    v = _h(name) % 3
    t = _name_grid(name)
    th, tw = t.shape
    cx = (TW - tw) // 2
    ty = max(1, (TH - th) // 2 - (2 if th >= 21 else 0))
    if fam in ("DELAY",):                         # echoes: the name repeated down-right, thinning out
        t = next(g2 for g2 in (text_grid(name, 2, 2, True), text_grid(name, 2, 2, False), text_grid(name, 1, 2, True))
                 if g2.shape[1] <= 108)
        th, tw = t.shape
        x0 = max(1, (TW - tw - 12) // 2)
        for k, keep in ((2, 0.30), (1, 0.6)):
            mask = np.random.default_rng(_h(name, k)).random(t.shape) < keep
            blit(g, t & mask, x0 + k * 6, 2 + k * 6)
        halo = t.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1): halo |= np.roll(np.roll(t, dy, 0), dx, 1)
        blit(g, halo, x0, 2, "clear"); blit(g, t, x0, 2)
        if v != 1:
            for x in range(2, TW - 2, 3): g[TH - 2, x] = True
    elif fam == "REVERB":                         # particles drifting off the name
        rng = np.random.default_rng(_h(name))
        for _ in range(140):
            x = int(rng.integers(0, TW)); y = int(rng.integers(0, TH))
            d = abs(y - TH / 2) / (TH / 2) + abs(x - TW / 2) / (TW / 2)
            if rng.random() < 0.15 + 0.4 * d: g[y, x] = True
        pad = np.zeros((th + 4, tw + 6), bool); pad[:] = True
        blit(g, pad, cx - 3, ty - 2, "clear")
        blit(g, t, cx, ty)
        if v == 1: _frame(g, cx - 4, ty - 3, cx + tw + 3, ty + th + 1, dotted=True)
    elif fam in ("CHORUS", "PHASER", "TREM", "PITCH", "RING"):   # waves
        ph = (_h(name) % 100) / 100 * 6.28
        per = 18 + (_h(name, 1) % 14)
        for x in range(TW):
            y1 = int(TH - 5 + 2.5 * math.sin(x / per * 6.28 + ph))
            g[max(0, min(TH - 1, y1)), x] = True
            if v == 2: g[max(0, min(TH - 1, int(3 + 2 * math.sin(x / per * 6.28 + ph + 3.1)))), x] = True
        blit(g, t, cx, ty - (1 if v == 2 else 2))
    elif fam in ("DRIVE",):                       # flames / spikes, sometimes inverse video
        if v == 0:
            g[:] = True                                   # inverse video with a flame-cut bottom edge
            for x in range(TW):
                h = 1 + (_h(name, x // 3) % 5)
                g[TH - h:, x] = False
            blit(g, t, cx, ty - 1, "clear")
        else:
            for x in range(0, TW, 2):
                h = 2 + (_h(name, x) % 6)
                g[TH - h:TH, x] = True
            blit(g, t, cx, ty - 1)
            if v == 2: _frame(g, 0, 0, TW - 1, TH - 1)
    elif fam in ("AMP",):                         # a nameplate with control knobs
        _frame(g, 1, 0, TW - 2, TH - 1, corners=(v != 1))
        t2 = _name_grid(name) if tw <= 100 else text_grid(name, 1, 2, True)
        th2, tw2 = t2.shape
        blit(g, t2, (TW - tw2) // 2, max(2, (TH - 6 - th2) // 2))
        for i in range(6):
            x = 12 + i * 21
            for a in range(8):
                _line(g, x, TH - 4, int(x + 2 * math.cos(a)), int(TH - 4 + 1.6 * math.sin(a)))
            g[TH - 5:TH - 3, x - 3:x + 4] |= np.array([[0, 1, 1, 1, 1, 1, 0]] * 2, bool)
    elif fam == "CAB":                            # speaker grille
        for y in range(1, TH - 1, 3):
            for x in range(1 + (y // 3) % 2, TW - 1, 3): g[y, x] = True
        pad = np.ones((th + 4, tw + 8), bool); blit(g, pad, cx - 4, ty - 2, "clear")
        blit(g, t, cx, ty)
    elif fam in ("FILTER", "EQ"):                 # a resonant sweep / EQ curve
        pk = 20 + _h(name) % 88
        for x in range(TW):
            y = TH - 3 - (9 * math.exp(-((x - pk) / (7 + v * 4)) ** 2) if fam == "FILTER" else 3 * math.sin(x / 13 + v))
            g[int(max(0, min(TH - 1, round(y)))), x] = True
        blit(g, t, cx, max(0, ty - 3))
    elif fam in ("COMP", "GATE"):                 # meter ladder at the side
        blit(g, t, max(2, cx - 10), ty)
        for i in range(7):
            y = TH - 3 - i * 4
            if y < 1: break
            g[y:y + 2, TW - 12:TW - 4] = i < 5 - v
            g[y, TW - 13] = g[y, TW - 3] = True
    elif fam in ("SYNTH", "LOFI", "GLITCH", "LOOPER"):   # glitch slices, stairs, sparkles
        blit(g, t, cx, ty)
        rng = np.random.default_rng(_h(name))
        if fam == "GLITCH" or v == 0:
            for _ in range(3):
                y0 = int(rng.integers(ty, ty + th - 2)); hh = int(rng.integers(1, 3)); sh = int(rng.integers(-4, 5))
                band = g[y0:y0 + hh].copy(); g[y0:y0 + hh] = np.roll(band, sh, axis=1)
        if fam == "LOFI" or v == 1:
            for x in range(0, TW, 1):
                g[TH - 2 - ((x // 8) % 4), x] = True
        else:
            for _ in range(12):
                x, y = int(rng.integers(2, TW - 2)), int(rng.integers(1, TH - 1))
                if not g[y, x]: g[y, x] = True; g[y, max(0, x - 1)] = g[y, min(TW - 1, x + 1)] = rng.random() < 0.5
    else:
        blit(g, t, cx, ty)
    return g

# ---------------------------------------------------------------- category icons (12 x 12)
def icon(cat):
    """CATS order: THRU DYNAMICS FILTER DRIVE AMP MODULATION SFX DELAY REVERB NAM CAB PACK"""
    im = Image.new("1", (12, 12), 0)
    d = ImageDraw.Draw(im)
    if cat == 0:   # THRU: a straight line
        d.line((1, 6, 10, 6), fill=1)
    elif cat == 1:   # DYNAMICS: meter bars
        for i, hgt in enumerate((3, 5, 7, 9, 6)):
            d.rectangle((1 + i * 2, 11 - hgt, 1 + i * 2, 10), fill=1)
        d.line((0, 11, 11, 11), fill=1)
    elif cat == 2:   # FILTER: resonant peak
        pts = [(x, int(round(8 - 6 * math.exp(-((x - 7) / 1.6) ** 2) + (x > 7) * (x - 7) * 0.9))) for x in range(12)]
        d.line(pts, fill=1)
    elif cat == 3:   # DRIVE: lightning bolt
        d.polygon([(7, 0), (2, 6), (5, 6), (3, 11), (9, 4), (6, 4), (8, 0)], fill=1)
    elif cat == 4:   # AMP: amp head
        d.rectangle((0, 2, 11, 9), outline=1)
        d.line((1, 4, 10, 4), fill=1)
        for x in (2, 5, 8): d.point((x, 7), fill=1); d.point((x + 1, 7), fill=1)
        d.point((1, 10), fill=1); d.point((10, 10), fill=1)
    elif cat == 5:   # MODULATION: sine
        d.line([(x, int(round(6 - 4 * math.sin(x / 11 * 2 * math.pi)))) for x in range(12)], fill=1)
    elif cat == 6:   # SFX: star
        pts = []
        for k in range(10):
            a = -math.pi / 2 + k * math.pi / 5; r = 5.5 if k % 2 == 0 else 2.3
            pts.append((5.5 + r * math.cos(a), 6 + r * math.sin(a)))
        d.polygon(pts, fill=1)
    elif cat == 7:   # DELAY: repeats getting smaller
        for i, hgt in enumerate((10, 7, 4, 2)):
            x = 1 + i * 3
            d.rectangle((x, 6 - hgt // 2, x, 6 + (hgt - 1) // 2), fill=1)
    elif cat == 8:   # REVERB: a source and three clean wave arcs spreading from it (2.2.3)
        d.rectangle((1, 5, 2, 6), fill=1)
        for r in (3, 6, 9):
            d.arc((2 - r, 6 - r, 2 + r, 6 + r), -60, 60, fill=1)
    elif cat == 10:   # CAB: speaker cone
        d.rectangle((0, 0, 11, 11), outline=1)
        d.ellipse((2, 2, 9, 9), outline=1)
        d.point((5, 5), fill=1); d.point((6, 6), fill=1); d.point((5, 6), fill=1); d.point((6, 5), fill=1)
    elif cat == 9:   # NAM: a tiny neural net -- three input nodes joined to one output node (2.2.3)
        for y0 in (1, 5, 9):
            d.rectangle((0, y0, 1, y0 + 1), fill=1)
            d.line((2, y0 + (1 if y0 < 5 else 0 if y0 == 5 else 0), 8, 5 + (1 if y0 > 5 else 0)), fill=1)
        d.rectangle((9, 4, 11, 7), fill=1)
    elif cat == 12:   # STUDIO (4.0): three console faders
        for k, y in enumerate((3, 7, 5)):
            x = 2 + k * 4
            d.line((x, 0, x, 11), fill=1)
            d.rectangle((x - 1, y - 1, x + 1, y + 1), fill=1)
    elif cat == 13:   # ARTIST (4.0): an electric guitar, headstock up
        d.line((8, 0, 8, 6), fill=1); d.line((9, 0, 10, 0), fill=1); d.point((9, 2), fill=1); d.point((9, 4), fill=1)
        d.ellipse((3, 6, 10, 11), fill=1)
        d.rectangle((6, 5, 9, 7), fill=1)
        d.point((6, 9), fill=0); d.point((7, 9), fill=0)
    else:   # PACK: three stacked layers (2.2.3)
        for k, y in enumerate((1, 5, 9)):
            d.rectangle((k, y, 8 + k, y + 2), outline=1)
    return np.array(im, bool)
