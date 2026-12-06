#!/usr/bin/env python3
"""art40.py -- 4.0's screen pictures: one full-screen 128 x 67 dot picture per effect (2 px dots, 256 x 134 px), no
banners. Each effect is drawn big -- a close-up of its gear or a scene for what it does -- and its name is part of the
picture: engraved on the pedal, on the amp's logo plate, on the rack's panel, on a tape label, on a sampler's LCD,
cut out of the sky over a hall, trailing echoes behind a delay, riding a wave... Big letters (the 5x7 dot font at
2x) are knocked out of the art with a dark rim so they always read. Drawn here, 1-bit, varied per name; coloured by
gen_ui (the effect type's two tones, light over deep -- the artist series pink over purple)."""
import hashlib, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixel

W, H = 128, 67

def hv(name, k=0): return int(hashlib.md5((name + "#" + str(k)).encode()).hexdigest()[:8], 16)

class C:
    """a 1-bit canvas with the drawing kit"""
    def __init__(self):
        self.im = Image.new("1", (W, H), 0); self.d = ImageDraw.Draw(self.im)
    def rect(self, x0, y0, x1, y1, fill=False, w=1, on=1):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
        self.d.rectangle((x0, y0, x1, y1), outline=on, fill=on if fill else None, width=w)
    def rrect(self, x0, y0, x1, y1, r, fill=False, w=1, on=1): self.d.rounded_rectangle((x0, y0, x1, y1), r, outline=on, fill=on if fill else None, width=w)
    def clear(self, x0, y0, x1, y1): self.d.rectangle((x0, y0, x1, y1), fill=0)
    def line(self, x0, y0, x1, y1, w=1, on=1): self.d.line((x0, y0, x1, y1), fill=on, width=w)
    def circ(self, cx, cy, r, fill=False, w=1, on=1): self.d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=on, fill=on if fill else None, width=w)
    def ell(self, x0, y0, x1, y1, fill=False, w=1, on=1): self.d.ellipse((x0, y0, x1, y1), outline=on, fill=on if fill else None, width=w)
    def poly(self, pts, fill=False, on=1): self.d.polygon(pts, outline=on, fill=on if fill else None)
    def arc(self, box, a0, a1, w=1): self.d.arc(box, a0, a1, fill=1, width=w)
    def dot(self, x, y, on=1):
        if 0 <= x < W and 0 <= y < H: self.d.point((x, y), fill=on)
    def g(self): return np.asarray(self.im, bool).copy()
    def put(self, g):
        self.im = Image.fromarray((g * 255).astype(np.uint8)).convert("1"); self.d = ImageDraw.Draw(self.im)

def dilate(m, r=1):
    o = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx or dy: o |= np.roll(np.roll(m, dy, 0), dx, 1)
    return o

def text_mask(text, big=True, bold=True):
    return pixel.text_grid(text, 2 if big else 1, 2 if big else 1, bold=bold, gap=2 if big else 1)

def stamp(c, text, x, y, big=True, bold=True, knock=1, center=True, invert=False, maxw=None, dark=False, plate=False):
    """the name in the art: a knocked-out rim (knock dots) so it reads over anything; dark=True cuts the letters out
    of a lit plate instead. Shrinks to fit maxw (bold, plain, tight, then the small font)."""
    t = text_mask(text, big, bold)
    if maxw and t.shape[1] > maxw and big:
        t = text_mask(text, big, False)
        if t.shape[1] > maxw: t = pixel.text_grid(text, 2, 2, bold=False, gap=1)
        if t.shape[1] > maxw: t = text_mask(text, False, True)
    th, tw = t.shape
    x0 = x - tw // 2 if center else x
    g = c.g()
    m = np.zeros((H, W), bool)
    ys, xs = np.nonzero(t)
    ok = (y + ys >= 0) & (y + ys < H) & (x0 + xs >= 0) & (x0 + xs < W)
    m[y + ys[ok], x0 + xs[ok]] = True
    if dark: g &= ~m; c.put(g); return x0, tw, th
    if plate:   # a lit logo plate around the name, the letters cut out of it
        ys_, xs_ = np.nonzero(m)
        if len(ys_):
            px0, px1, py0, py1 = max(0, xs_.min() - 3), min(W - 1, xs_.max() + 3), max(0, ys_.min() - 2), min(H - 1, ys_.max() + 2)
            g[max(0, py0 - 1):py1 + 2, max(0, px0 - 1):px1 + 2] = False
            g[py0:py1 + 1, px0:px1 + 1] = True
            g &= ~m
        c.put(g); return x0, tw, th
    if invert:   # light plate, dark letters
        box = dilate(m, knock + 1)
        g |= box; g &= ~m
    else:
        if knock: g &= ~dilate(m, knock)
        g |= m
    c.put(g)
    return x0, tw, th

def knob(c, cx, cy, r, ang, chicken=False):
    if chicken:   # a pointer knob
        c.circ(cx, cy, r, fill=True)
        a = math.radians(ang); c.line(cx, cy, cx + round((r + 2) * math.cos(a)), cy + round((r + 2) * math.sin(a)), on=1)
        c.dot(cx, cy, 0)
        return
    c.circ(cx, cy, r)
    a = math.radians(ang)
    c.line(cx, cy, cx + round(r * math.cos(a)), cy + round(r * math.sin(a)))

def dither(c, x0, y0, x1, y1, level, seed=0):
    """an ordered-dither fill, 0..1"""
    B = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0
    g = c.g()
    for y in range(max(0, y0), min(H, y1 + 1)):
        for x in range(max(0, x0), min(W, x1 + 1)):
            lv = level(x, y) if callable(level) else level
            if lv > B[(y + seed) % 4, x % 4]: g[y, x] = True
    c.put(g)

# ================================================================ emblems (small motifs, ~ 16 x 16)
def emblem(c, kind, cx, cy, s=7):
    if kind == "bolt": c.poly([(cx + 2, cy - s), (cx - 3, cy + 1), (cx, cy + 1), (cx - 2, cy + s), (cx + 4, cy - 2), (cx + 1, cy - 2), (cx + 3, cy - s)], fill=True)
    elif kind == "flame":
        c.poly([(cx, cy - s), (cx + 2, cy - 2), (cx + 4, cy - 4), (cx + s - 1, cy + 2), (cx + 3, cy + s), (cx - 3, cy + s), (cx - s + 1, cy + 1), (cx - 3, cy - 3), (cx - 1, cy)], fill=True)
        c.poly([(cx, cy + 1), (cx + 2, cy + 4), (cx, cy + s - 1), (cx - 2, cy + 4)], fill=True, on=0)
    elif kind == "skull":
        c.ell(cx - s + 1, cy - s, cx + s - 1, cy + 2, fill=True); c.rect(cx - 3, cy + 1, cx + 3, cy + s - 1, fill=True)
        c.ell(cx - 4, cy - 3, cx - 1, cy, fill=True, on=0); c.ell(cx + 1, cy - 3, cx + 4, cy, fill=True, on=0)
        c.dot(cx, cy + 2, 0); c.line(cx - 2, cy + s - 2, cx + 2, cy + s - 2, on=0); c.dot(cx - 1, cy + s - 1, 0); c.dot(cx + 1, cy + s - 1, 0)
    elif kind == "sun":
        c.circ(cx, cy, s // 2 + 1, fill=True)
        for k in range(8):
            a = k * math.pi / 4; c.line(cx + round((s // 2 + 3) * math.cos(a)), cy + round((s // 2 + 3) * math.sin(a)), cx + round((s + 2) * math.cos(a)), cy + round((s + 2) * math.sin(a)))
    elif kind == "blacksun":
        c.circ(cx, cy, s // 2 + 2, fill=True); c.circ(cx, cy, s // 2, fill=True, on=0)
        for k in range(12):
            a = k * math.pi / 6; c.line(cx + round((s // 2 + 3) * math.cos(a)), cy + round((s // 2 + 3) * math.sin(a)), cx + round((s + 3) * math.cos(a)), cy + round((s + 3) * math.sin(a)))
    elif kind == "star":
        pts = []
        for k in range(10):
            a = -math.pi / 2 + k * math.pi / 5; r = s if k % 2 == 0 else s * 0.42
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        c.poly(pts, fill=True)
    elif kind == "wave":
        for x in range(-s, s + 1): c.dot(cx + x, cy + round(math.sin(x / s * math.pi * 1.5) * s * 0.6)); c.dot(cx + x, cy + 1 + round(math.sin(x / s * math.pi * 1.5) * s * 0.6))
    elif kind == "eye":
        c.ell(cx - s, cy - s // 2, cx + s, cy + s // 2); c.circ(cx, cy, s // 3 + 1, fill=True); c.dot(cx, cy, 0)
    elif kind == "diamond": c.poly([(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)], fill=True); c.poly([(cx, cy - s + 3), (cx + s - 3, cy), (cx, cy + s - 3), (cx - s + 3, cy)], on=0)
    elif kind == "moon": c.circ(cx, cy, s, fill=True); c.circ(cx + s // 2, cy - s // 3, s - 1, fill=True, on=0)
    elif kind == "drop": c.poly([(cx, cy - s), (cx + s // 2 + 1, cy + 1), (cx, cy + s // 2 + 2), (cx - s // 2 - 1, cy + 1)], fill=True); c.circ(cx, cy + 1, s // 2, fill=True)
    elif kind == "crown": c.poly([(cx - s, cy + s // 2), (cx - s, cy - s // 2), (cx - s // 2, cy), (cx, cy - s), (cx + s // 2, cy), (cx + s, cy - s // 2), (cx + s, cy + s // 2)], fill=True)
    elif kind == "spiral":
        for k in range(120):
            a = k * 0.21; r = k / 120 * s
            c.dot(cx + round(r * math.cos(a)), cy + round(r * math.sin(a)))
    elif kind == "pig":
        c.ell(cx - s, cy - s + 2, cx + s, cy + s - 1, fill=True); c.ell(cx - 3, cy - 1, cx + 3, cy + 3, fill=True, on=0)
        c.dot(cx - 1, cy + 1); c.dot(cx + 1, cy + 1); c.dot(cx - 4, cy - 3, 0); c.dot(cx + 4, cy - 3, 0)
        c.poly([(cx - s, cy - s + 3), (cx - s + 2, cy - s - 1), (cx - s + 4, cy - s + 3)], fill=True); c.poly([(cx + s, cy - s + 3), (cx + s - 2, cy - s - 1), (cx + s - 4, cy - s + 3)], fill=True)
    elif kind == "mountain": c.poly([(cx - s - 2, cy + s // 2), (cx - 2, cy - s), (cx + 1, cy - s + 3), (cx + 3, cy - s + 1), (cx + s + 2, cy + s // 2)], fill=True); c.poly([(cx - 2, cy - s + 1), (cx - 4, cy - s + 4), (cx, cy - s + 4)], fill=True, on=0)
    elif kind == "cloud": c.circ(cx - 3, cy + 1, s // 2, fill=True); c.circ(cx + 2, cy - 1, s // 2 + 1, fill=True); c.circ(cx + 6, cy + 2, s // 2 - 1, fill=True); c.rect(cx - 6, cy + 1, cx + 8, cy + s // 2 + 1, fill=True)
    elif kind == "cross": c.rect(cx - 1, cy - s, cx + 1, cy + s, fill=True); c.rect(cx - s // 2 - 1, cy - s // 2, cx + s // 2 + 1, cy - s // 2 + 2, fill=True)
    elif kind == "heart": c.circ(cx - 3, cy - 2, 3, fill=True); c.circ(cx + 3, cy - 2, 3, fill=True); c.poly([(cx - 6, cy - 1), (cx + 6, cy - 1), (cx, cy + s - 1)], fill=True)
    elif kind == "gear":
        c.circ(cx, cy, s - 2, fill=True)
        for k in range(8): a = k * math.pi / 4; c.rect(cx + round((s - 1) * math.cos(a)) - 1, cy + round((s - 1) * math.sin(a)) - 1, cx + round((s - 1) * math.cos(a)) + 1, cy + round((s - 1) * math.sin(a)) + 1, fill=True)
        c.circ(cx, cy, 2, fill=True, on=0)
    else: c.circ(cx, cy, s - 2, fill=True)

def screws(c, pts):
    for x, y in pts: c.dot(x, y); c.dot(x + 1, y); c.dot(x, y + 1); c.dot(x + 1, y + 1)

# ================================================================ the templates
def t_pedal(c, name, k, emb, h):
    """a big stompbox, seen from above and cropped: knobs across the top, the name engraved large on its face,
    an emblem, LED and the footswitch at the bottom edge"""
    shape = h % 4
    x0, x1 = (6, 121) if shape != 3 else (10, 117)
    c.rrect(x0, 1, x1, 70, 5, w=2)
    if shape == 1: c.rrect(x0 + 3, 4, x1 - 3, 70, 3)                     # an inset panel
    if shape == 2: c.line(x0 + 2, 44, x1 - 2, 44)                        # a stripe
    screws(c, [(x0 + 4, 4), (x1 - 5, 4)])
    nk = max(2, min(k, 6))
    for i in range(nk):
        kx = x0 + 10 + round((x1 - x0 - 20) * (i + 0.5) / nk)
        knob(c, kx, 12, 5 if nk <= 4 else 4, -140 + hv(name, i) % 280, chicken=(h >> 3) % 3 == 0)
    stamp(c, name, (x0 + x1) // 2, 25, maxw=x1 - x0 - 8)
    emblem(c, emb, x0 + 16, 52, 7); emblem(c, emb, x1 - 16, 52, 7)
    c.circ((x0 + x1) // 2, 48, 2, fill=True)
    c.circ((x0 + x1) // 2, 64, 9, w=2); c.circ((x0 + x1) // 2, 64, 5)
    for jy in (20, 30): c.rect(0, jy, 3, jy + 5, fill=True); c.rect(W - 4, jy, W - 1, jy + 5, fill=True)

def t_amp(c, name, k, emb, h, grille):
    """the front of an amp head, close: the name on its logo plate, the knob row, a jewel light, the grille below"""
    c.rrect(1, 1, 126, 66, 3, w=2)
    # grille (bottom part)
    gy = 38
    c.line(3, gy, 124, gy)
    if grille == "tweed":
        for x in range(-70, 130, 4): c.line(x, 65, x + 27, gy + 1)
    elif grille == "diamond":
        for x in range(3, 128, 8):
            for y in range(gy + 2, 66, 8): c.poly([(x + 4, y), (x + 8, y + 4), (x + 4, y + 8), (x, y + 4)])
    elif grille == "basket":
        for y in range(gy + 2, 66, 4):
            for x in range(3 + (y // 4 % 2) * 4, 125, 8): c.line(x, y, x + 3, y)
    elif grille == "vents":
        for y in range(gy + 4, 64, 4): c.line(10, y, 117, y)
    else:   # black threads
        for x in range(4, 124, 3): c.line(x, gy + 2, x, 64)
    # logo plate with the name
    _, tw, _ = stamp(c, name, 64, gy + 9, maxw=114, plate=True)
    # the control panel: chicken heads or round knobs, a jewel, the inputs
    c.rect(3, 3, 124, gy - 2, w=1)
    nk = max(3, min(k, 7))
    for i in range(nk):
        kx = 22 + round(84 * (i + 0.5) / nk)
        knob(c, kx, 16, 4, -130 + hv(name, i) % 260, chicken=grille in ("tweed", "black") and (h & 1))
        c.dot(kx - 5, 23); c.dot(kx + 5, 23)
    c.circ(10, 16, 3, fill=True); c.circ(10, 16, 5)                      # the jewel light
    c.circ(118, 12, 2, fill=True); c.circ(118, 22, 2, fill=True)         # inputs
    c.line(6, 29, 121, 29)
    for i in range(0, 116, 6): c.dot(6 + i, 32)                          # the brand rule

def t_stack(c, name, k, emb, h):
    """a head on a 4x12: speakers big, the name on the head's plate"""
    c.rrect(2, 1, 125, 19, 2, w=2)
    stamp(c, name, 64, 4, maxw=118)
    c.rrect(2, 21, 125, 66, 2, w=2)
    for (sx, sy) in ((34, 33), (94, 33), (34, 58), (94, 58)):
        c.circ(sx, sy, 11); c.circ(sx, sy, 4, fill=True); c.circ(sx, sy, 8)
    c.line(64, 23, 64, 64)

def t_combo(c, name, k, emb, h, grille):
    c.rrect(1, 1, 126, 66, 3, w=2)
    c.rect(4, 4, 123, 17, fill=grille == "black")
    nk = max(3, min(k, 8))
    for i in range(nk):
        kx = 10 + round(108 * (i + 0.5) / nk)
        if grille == "black": c.clear(kx - 4, 6, kx + 4, 15)
        knob(c, kx, 10, 3, -120 + hv(name, i) % 240)
    for x in range(5, 123, 3): c.line(x, 20, x, 64)
    for cx in (36, 92): c.clear(cx - 17, 25, cx + 17, 62); c.circ(cx, 43, 16); c.circ(cx, 43, 6); c.circ(cx, 43, 2, fill=True)
    stamp(c, name, 64, 46, maxw=114, plate=True)

def t_rack(c, name, k, emb, h, meters=1):
    """a 2U rack unit: ears and screws, VU meters, knobs, the name on its panel"""
    c.rect(0, 1, 127, 65, w=1)
    c.rect(6, 3, 121, 63, w=2)
    screws(c, [(2, 7), (2, 57), (124, 7), (124, 57)])
    stamp(c, name, 64, 6, maxw=110)
    for m in range(meters):   # VU meters, lower right
        w_ = 22
        x0 = 96 - m * 25
        c.rect(x0, 26, x0 + w_, 46)
        cx = x0 + w_ // 2
        c.arc((cx - 16, 31, cx + 16, 63), 220, 320)
        a = math.radians(-90 - 30 + (hv(name, 9 + m) % 60)); c.line(cx, 45, cx + round(15 * math.cos(a)), 45 + round(15 * math.sin(a)))
    nk = max(2, min(k, 6 - meters))
    for i in range(nk):
        kx = 14 + round((84 - 25 * (meters - 1) - 6) * (i + 0.5) / nk)
        knob(c, kx, 36, 5, -130 + hv(name, i) % 260)
    for i in range(8): c.rect(12 + i * 6, 52, 15 + i * 6, 55, fill=i < 2 + hv(name, 3) % 6)

def t_console(c, name, k, emb, h):
    """a console section: channel strips of knobs and fader slots, the name on a strip of masking tape"""
    for x in range(0, 128, 16):
        c.line(x, 0, x, 66)
        for y in (6, 15, 24): knob(c, x + 8, y, 3, -120 + hv(name, x + y) % 240)
        c.line(x + 8, 32, x + 8, 64)
        fy = 40 + hv(name, x) % 20; c.rect(x + 4, fy, x + 12, fy + 3, fill=True)
    c.clear(4, 25, 123, 39); c.rect(4, 25, 123, 39)
    for x in range(6, 122, 7): c.dot(x, 26); c.dot(x + 3, 38)                # the tape's torn edges
    stamp(c, name, 64, 26, knock=0, maxw=116)

def t_meter(c, name, k, emb, h):
    """a big VU meter (dynamics): scale, needle, the name across its face"""
    c.rrect(2, 1, 125, 66, 4, w=2)
    c.arc((14, 10, 114, 110), 200, 340, w=1)
    for i in range(11):
        a = math.radians(200 + i * 14); r0, r1 = 50, 55 if i % 2 else 58
        c.line(64 + round(r0 * math.cos(a)), 60 + round(r0 * math.sin(a)), 64 + round(r1 * math.cos(a)), 60 + round(r1 * math.sin(a)))
    c.arc((20, 16, 108, 104), 300, 340, w=2)                          # the red zone
    a = math.radians(-90 - 30 + hv(name, 4) % 50)
    c.line(64, 62, 64 + round(50 * math.cos(a)), 62 + round(50 * math.sin(a)), w=1)
    c.circ(64, 64, 5, fill=True)
    stamp(c, name, 64, 34, maxw=110)
    c.rect(6, 4, 22, 9); c.rect(105, 4, 121, 9)

def t_eq(c, name, k, emb, h):
    """graphic EQ: a row of sliders drawing a curve, the name on top"""
    n = 10
    for i in range(n):
        x = 8 + i * 12
        c.line(x, 24, x, 64)
        y = 30 + round(14 + 12 * math.sin(i / n * math.pi * 2 + hv(name) % 6))
        c.rect(x - 3, y - 2, x + 3, y + 2, fill=True)
    stamp(c, name, 64, 3, maxw=124)

def t_reel(c, name, k, emb, h):
    """a reel-to-reel deck: two big reels, the tape path, the name on the deck plate"""
    for cx in (28, 99):
        c.circ(cx, 24, 22, w=2); c.circ(cx, 24, 5, fill=True); c.circ(cx, 24, 2, on=0, fill=True)
        for kk in range(3):
            a = kk * 2 * math.pi / 3 + (hv(name, cx) % 60) / 60.0
            c.ell(cx + round(12 * math.cos(a)) - 5, 24 + round(12 * math.sin(a)) - 5, cx + round(12 * math.cos(a)) + 5, 24 + round(12 * math.sin(a)) + 5, fill=True, on=1)
            c.ell(cx + round(12 * math.cos(a)) - 3, 24 + round(12 * math.sin(a)) - 3, cx + round(12 * math.cos(a)) + 3, 24 + round(12 * math.sin(a)) + 3, fill=True, on=0)
    c.line(6, 40, 50, 50); c.line(121, 40, 78, 50); c.rect(50, 46, 78, 52, fill=True)
    c.rect(0, 51, 127, 66, fill=True)
    stamp(c, name, 64, 52, dark=True, maxw=124)                                 # dark letters on the lit plate

def t_cassette(c, name, k, emb, h, vhs=False):
    if vhs:
        c.rrect(2, 4, 125, 64, 3, w=2); c.rect(26, 34, 101, 56)
        for cx in (44, 84): c.circ(cx, 45, 8); c.circ(cx, 45, 3, fill=True)
        c.rect(8, 8, 119, 30, fill=True)
        stamp(c, name, 64, 12, dark=True, maxw=108)
        return
    c.rrect(4, 2, 123, 64, 4, w=2)
    c.rect(12, 6, 115, 44, fill=True)
    c.clear(30, 26, 97, 40); c.rrect(30, 26, 97, 40, 6)
    for cx in (45, 82): c.circ(cx, 33, 5); c.circ(cx, 33, 2, fill=True)
    stamp(c, name, 64, 9, dark=True, maxw=100)
    c.poly([(30, 64), (36, 52), (91, 52), (97, 64)])
    for x in (44, 56, 70, 83): c.circ(x, 58, 2)

def t_sampler(c, name, k, emb, h):
    """a drum sampler: the name on its LCD, a 4x4 pad grid"""
    c.rrect(1, 1, 126, 66, 3, w=2)
    c.rect(4, 4, 75, 26, fill=True)
    stamp(c, name, 40, 8, dark=True, maxw=68)
    for r in range(4):
        for col in range(4):
            x, y = 80 + col * 11, 5 + r * 15
            c.rrect(x, y, x + 9, y + 12, 1, fill=(hv(name, r * 4 + col) % 5 == 0))
    for i in range(6): knob(c, 10 + i * 12, 36, 4, -120 + hv(name, i) % 240)
    for i in range(6): c.rect(6 + i * 12, 50, 14 + i * 12, 54)
    c.line(5, 60, 74, 60)

def t_space(c, name, k, emb, h, kind):
    """a reverb's space: arches, columns, a cave, mountains under the moon, a plate or a spring tank, the name in
    big letters cut from the sky"""
    if kind == "hall":
        for x in range(0, 128, 18): c.rect(x + 2, 26, x + 7, 66, fill=True); c.rect(x, 24, x + 9, 26, fill=True)
        for x in range(0, 128, 18): c.arc((x + 6, 14, x + 21, 40), 180, 360, w=2)
        c.line(0, 12, 127, 12)
        dither(c, 0, 0, 127, 11, lambda x, y: 0.25)
    elif kind == "cathedral":
        c.poly([(64, 0), (100, 30), (100, 66), (28, 66), (28, 30)])
        c.arc((44, 30, 84, 80), 180, 360, w=2); c.line(44, 55, 44, 66); c.line(84, 55, 84, 66)
        c.circ(64, 22, 6); c.line(58, 22, 70, 22); c.line(64, 16, 64, 28)
        for x in (8, 112): c.rect(x, 20, x + 8, 66); c.poly([(x, 20), (x + 4, 8), (x + 8, 20)])
    elif kind == "cave":
        for x in range(0, 128, 7):
            l = 6 + hv(name, x) % 18; c.poly([(x, 0), (x + 6, 0), (x + 3, l)], fill=True)
            l2 = 4 + hv(name, x + 100) % 12; c.poly([(x, 66), (x + 6, 66), (x + 3, 66 - l2)], fill=True)
    elif kind == "plate":
        c.rect(10, 6, 117, 60, w=2)
        for (x, y) in ((10, 6), (117, 6), (10, 60), (117, 60)): c.line(x, y, 0 if x < 64 else 127, 0 if y < 30 else 66)
        dither(c, 13, 9, 114, 57, lambda x, y: 0.12 + 0.2 * abs(math.sin(x / 9.0 + y / 13.0)))
    elif kind == "spring":
        c.rect(2, 40, 125, 64, w=2)
        for row in (47, 56):
            for x in range(10, 118, 3): c.arc((x, row - 3, x + 4, row + 3), 0, 360)
        c.rect(4, 44, 9, 60, fill=True); c.rect(118, 44, 123, 60, fill=True)
    elif kind == "shimmer":
        for i in range(40):
            x, y = hv(name, i) % 128, hv(name, i + 50) % 60
            c.dot(x, y)
            if i % 4 == 0: c.line(x - 2, y, x + 2, y); c.line(x, y - 2, x, y + 2)
        emblem(c, "moon", 112, 12, 7)
    elif kind == "mountains":
        emblem(c, "moon", 108, 10, 6)
        pts = [(0, 66)]
        for x in range(0, 129, 8): pts.append((x, 40 + round(14 * math.sin(x / 17.0 + hv(name) % 5) * math.cos(x / 41.0))))
        pts.append((128, 66)); c.poly(pts, fill=True)
        for i in range(25): c.dot(hv(name, i) % 128, hv(name, i + 9) % 30)
    else:   # room: a box in perspective
        c.rect(30, 14, 97, 52); c.line(0, 0, 30, 14); c.line(127, 0, 97, 14); c.line(0, 66, 30, 52); c.line(127, 66, 97, 52)
        for x in range(36, 96, 10): c.line(x, 52, x - (64 - x) // 2, 66)
    y = 26 if kind in ("plate",) else 4 if kind in ("spring", "mountains", "cave") else 30 if kind == "hall" else 24
    stamp(c, name, 64, y, knock=2, maxw=124)

def t_echo(c, name, k, emb, h):
    """a delay: the name and its repeats, each one dimmer (dithered) and further along"""
    t = text_mask(name, True, True)
    th, tw = t.shape
    if tw > 100: t = pixel.text_grid(name, 2, 2, bold=False, gap=1); th, tw = t.shape
    if tw > 100: t = text_mask(name, False, True); th, tw = t.shape
    g = np.zeros((H, W), bool)
    B = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0
    step = th + 2
    for r, lv in ((3, 0.12), (2, 0.3), (1, 0.55), (0, 1.0)):
        x0, y0 = (W - tw) // 2 - 12 + r * 8, 3 + r * step
        for yy, xx in zip(*np.nonzero(t)):
            y, x = y0 + yy, x0 + xx
            if 0 <= y < H and 0 <= x < W and lv > B[y % 4, x % 4]: g[y, x] = True
    c.put(g)
    for x in range(0, 128, 2): c.dot(x, 64)

def t_wave(c, name, k, emb, h, kind):
    """modulation: waves (chorus), a swirl (phaser), square pulses (tremolo), a rotor (rotary), the name riding it"""
    if kind == "trem":
        for x in range(0, 128, 16): c.rect(x, 44, x + 7, 62, fill=True); c.rect(x + 8, 56, x + 15, 62, fill=True)
    elif kind == "phase":
        for r in range(4, 60, 6): c.arc((64 - r, 33 - r // 2, 64 + r, 33 + r // 2), (r * 23) % 360, (r * 23 + 230) % 360)
    elif kind == "rotary":
        c.rrect(30, 2, 97, 64, 4, w=2); c.circ(64, 20, 13); c.line(51, 20, 77, 20); c.circ(64, 50, 10)
    else:
        for p in range(3):
            for x in range(128):
                y = 50 + round(10 * math.sin(x / (9.0 + p * 3) + p * 1.9 + hv(name, p) % 7))
                c.dot(x, y)
                if p == 0: c.dot(x, y + 1)
    stamp(c, name, 64, 10 if kind != "rotary" else 27, knock=2, maxw=124)

def t_filter(c, name, k, emb, h, synth=False):
    """a filter: a scope with the resonant curve, the name on the screen"""
    c.rrect(1, 1, 126, 66, 3, w=2)
    for x in range(8, 122, 8):
        for y in range(8, 62, 4): c.dot(x, y)
    pk = 50 + hv(name) % 46
    kind = 4 if has(name, "comb", "flower") else 3 if has(name, "step", "seq", "rndm", "random") else hv(name, 5) % 3
    if has(name, "wah", "cry", "pdl", "pedalvx"): kind = 5
    pts = []
    for x in range(6, 122):
        bump = 22 * math.exp(-((x - pk) / 6.0) ** 2)
        if kind == 0: y = 46 - bump + (0 if x < pk else (x - pk) * 0.6)                  # low-pass with a peak
        elif kind == 1: y = 58 - bump * 1.4 - 8 * math.exp(-((x - pk) / 20.0) ** 2)       # band-pass
        elif kind == 2: y = 46 - bump + (0 if x > pk else (pk - x) * 0.6)                 # high-pass
        elif kind == 3: y = 22 + 30 * ((hv(name, x // 14) % 5) / 4.0)                      # stepped
        elif kind == 4: y = 40 - 14 * abs(math.cos((x - 6) / 9.0))                           # comb teeth
        else: y = 50 - bump * 1.3 - 10 * math.exp(-((x - pk) / 16.0) ** 2)                  # a wah's moving peak
        pts.append((x, int(round(max(24, min(62, y))))))
    c.d.line(pts, fill=1, width=2)
    if kind == 5:
        for d in (-14, 14): c.d.line([(x, int(round(max(24, min(62, y_ + 0 * d))))) for (x, y_) in []], fill=1)
    if synth:
        for i in range(4): c.circ(12 + i * 9, 60, 2)
    stamp(c, name, 64, 8, knock=2, maxw=118)

def t_keys(c, name, k, emb, h):
    """synth / pitch: a keyboard, notes rising, the name above"""
    c.rect(0, 40, 127, 66, w=1)
    for x in range(0, 128, 8): c.line(x, 40, x, 66)
    for x in range(0, 128, 8):
        if (x // 8) % 7 not in (2, 6): c.rect(x + 5, 40, x + 10, 54, fill=True)
    for i in range(5): c.circ(16 + i * 24, 35 - (hv(name, i) % 6), 2, fill=True); c.line(18 + i * 24, 35 - (hv(name, i) % 6), 18 + i * 24, 27 - (hv(name, i) % 6))
    stamp(c, name, 64, 5, knock=2, maxw=124)

def t_glitch(c, name, k, emb, h):
    """sfx: the name broken into shifted slices, blocks and noise around it"""
    for i in range(30):
        x, y = hv(name, i) % 124, hv(name, i + 30) % 64
        c.rect(x, y, x + 1 + hv(name, i + 60) % 6, y + 1 + hv(name, i + 90) % 2, fill=True)
    t = text_mask(name, True, True)
    if t.shape[1] > 120: t = pixel.text_grid(name, 2, 2, bold=False, gap=1)
    th, tw = t.shape
    x0, y0 = (W - tw) // 2, 24
    g = c.g(); g[y0 - 3:y0 + th + 3, :] = False
    for yy, xx in zip(*np.nonzero(t)):
        sh = 2 if 6 <= yy < 9 else 0
        y, x = y0 + yy, x0 + xx + sh
        if 0 <= x < W: g[y, x] = True
    c.put(g)

def t_cab(c, name, k, emb, h):
    """a speaker cone, close, the mic in front"""
    c.rrect(1, 1, 126, 66, 3, w=2)
    for r in (30, 26, 18, 10): c.circ(64, 34, r)
    c.circ(64, 34, 6, fill=True)
    c.rect(96, 26, 126, 32, fill=True); c.circ(94, 29, 4, fill=True)
    stamp(c, name, 64, 4, knock=2, maxw=120)

def t_units(c, name, k, emb, h, kind):
    """Tetrachrome (four colour blocks) and Terrarium (a cloud of grains in orbit)"""
    if kind == "chroma":
        for i in range(4):
            x = 4 + i * 31
            c.rrect(x, 30, x + 27, 64, 3, w=1)
            dither(c, x + 2, 32, x + 25, 62, 0.15 + 0.2 * i)
            knob(c, x + 13, 46, 6, -120 + hv(name, i) % 240)
    else:
        c.ell(8, 22, 119, 62)
        for i in range(70):
            a = hv(name, i) % 628 / 100.0; r = 0.6 + (hv(name, i + 7) % 40) / 100.0
            c.dot(64 + round(55 * r * math.cos(a)), 42 + round(20 * r * math.sin(a)))
        c.circ(64, 42, 6, fill=True)
    stamp(c, name, 64, 6, knock=2, maxw=124)

ART_MOTIF = {   # the artist series: each one's emblem (no likenesses, just the mood)
    "King Buzz": "cloud", "Lysol": "drop", "Pike Fire": "flame", "Dopesmoke": "cloud", "HolyMount": "mountain", "HullGrind": "pig",
    "SevenMick": "skull", "Root Four": "skull", "Page Drop": "bolt", "Betty": "star", "Max Roots": "gear", "NapalmEra": "skull",
    "Kin Maine": "mountain", "Purple Hz": "star", "VoodooOct": "eye", "Flesh God": "gear", "JesuHeart": "heart", "Cause Rot": "skull",
    "Frost Ugh": "cross", "Monothst": "cross", "Symbolic": "eye", "ScrmGore": "skull", "Heartwrk": "heart", "Dystopian": "skull",
    "Sunbather": "sun", "DreamHvn": "sun", "Noir Sunn": "sun", "Drone O))": "blacksun", "BlackOne": "blacksun", "AJ Silver": "eye", "Lateral": "spiral",
    "Undertow": "spiral", "Bleach Mk": "drop", "Nevermnd": "drop", "In Utero": "heart", "MTV Clean": "moon", "Glide Wal": "wave",
    "OnlyShllw": "wave", "Adrenaln": "bolt", "WhitePny": "star", "DiamondEy": "diamond", "Koi Ohms": "wave", "Finck NIN": "gear",
    "Hey Man": "bolt", "Cowboys": "star", "FarBeyond": "skull",
}
def t_artist(c, name, k, emb, h):
    """the artist series: a guitar's headstock against a wall of amps, the artist's emblem big, the name across"""
    style = h % 2
    mot = ART_MOTIF.get(name, emb)
    # the amp wall
    for x in range(0, 128, 32):
        c.rect(x + 1, 40, x + 30, 66, w=1)
        for (sx, sy) in ((x + 9, 48), (x + 22, 48), (x + 9, 60), (x + 22, 60)): c.circ(sx, sy, 4)
    # the headstock and neck across, the emblem big on the other side
    if style == 0:
        c.line(0, 46, 50, 4, w=3); c.poly([(46, 8), (58, -4), (66, 2), (54, 12)], fill=True)
        emblem(c, mot, 108, 12, 10)
    else:
        c.line(127, 46, 77, 4, w=3); c.poly([(81, 8), (69, -4), (61, 2), (73, 12)], fill=True)
        emblem(c, mot, 19, 12, 10)
    stamp(c, name, 64, 23, knock=2, maxw=124)

def t_empty(c):
    for x in range(10, 118, 3): c.dot(x, 6); c.dot(x, 60)
    for y in range(6, 61, 3): c.dot(10, y); c.dot(117, y)
    stamp(c, "EMPTY", 64, 26, knock=0)

# ================================================================ which picture for which effect
def has(name, *words): return any(w.lower() in name.lower() for w in words)

def picture(name, fam, flav, nk, cat, art=None):
    c = C()
    h = hv(name)
    if fam == "THRU": t_empty(c); return c.g()
    embs = ["bolt", "flame", "skull", "star", "diamond", "eye", "sun", "wave", "crown", "moon"]
    emb = embs[h % len(embs)]
    if has(name, "sun"): emb = "blacksun" if has(name, "black") else "sun"
    if has(name, "fire", "flame", "blaze", "scorch", "pyre"): emb = "flame"
    if has(name, "skull", "corpse", "necro", "kvlt", "frost", "behead"): emb = "skull"
    if art: kind = art
    else: kind = None
    if fam == "RIG": t_artist(c, name, nk, emb, h)
    elif fam in ("DRIVE", "SCREAM", "GATE") or (fam == "CHROMA" and flav == "CR_CHAR"): t_pedal(c, name, nk, emb, h)
    elif fam == "AMP":
        if has(name, "bass", "svt", "b-", "ag", "acoustic", "heaven", "mark b", "superb", "smr", "alien", "flip", "krueger", "hrt", "b-man", "monotone") or flav == "AM_BASS":
            t_stack(c, name, nk, emb, h)
        elif flav in ("AM_FENDER",) or has(name, "tweed", "twin", "deluxe", "combo", "chime", "vx", "blues", "small"):
            t_combo(c, name, nk, emb, h, "tweed" if has(name, "tweed") else "diamond" if flav == "AM_VOX" or has(name, "chime", "vx") else "black")
        else:
            t_amp(c, name, nk, emb, h, ["black", "basket", "vents", "diamond", "tweed"][h % 5] if flav != "AM_HIGAIN" else ["black", "vents", "basket"][h % 3])
    elif fam == "CAB": t_cab(c, name, nk, emb, h)
    elif fam in ("STRIP",):
        if has(name, "desk", "console", "glue"): t_console(c, name, nk, emb, h)
        else: t_rack(c, name, nk, emb, h, meters=1 + (h % 2))
    elif fam in ("DYN", "COMP"): t_meter(c, name, nk, emb, h) if h % 2 else t_rack(c, name, nk, emb, h, meters=2)
    elif fam == "EQ": t_eq(c, name, nk, emb, h)
    elif fam == "TAPE":
        if has(name, "porta", "cass"): t_cassette(c, name, nk, emb, h)
        elif has(name, "vhs"): t_cassette(c, name, nk, emb, h, vhs=True)
        else: t_reel(c, name, nk, emb, h)
    elif fam in ("RETRO", "LOFI"):
        if has(name, "sp ", "sixty", "s9", "mirage", "sampler", "bit", "crush"): t_sampler(c, name, nk, emb, h)
        elif has(name, "cass", "dicta", "tape", "warble", "porta"): t_cassette(c, name, nk, emb, h)
        elif has(name, "vinyl", "gramo", "dust"): t_wave(c, name, nk, emb, h, "phase")
        else: t_rack(c, name, nk, emb, h, meters=1)
    elif fam in ("REVERB", "IRVERB"):
        kinds = {"V_HALL": "hall", "V_BIG": "cathedral", "V_PLATE": "plate", "V_SPRING": "spring", "V_SHIMMER": "shimmer", "V_ROOM": "room",
                 "V_EARLY": "room", "V_MOD": "shimmer", "V_FREEZE": "mountains", "V_REVERSE": "mountains", "V_GATE": "room", "V_LOFI": "cave"}
        kd = kinds.get(flav, ["hall", "cathedral", "mountains", "cave", "shimmer"][h % 5])
        if has(name, "cave", "hole"): kd = "cave"
        if has(name, "church", "cathedral", "black"): kd = "cathedral"
        if has(name, "spring"): kd = "spring"
        if has(name, "plate", "plt"): kd = "plate"
        if fam == "IRVERB": kd = "cathedral"
        if flav == "V_ALGO": kd = "hall"
        t_space(c, name, nk, emb, h, kd)
    elif fam == "DELAY":
        if flav == "D_TAPE" or has(name, "tape", "echo", "capstan", "spool", "oxide"): t_reel(c, name, nk, emb, h)
        else: t_echo(c, name, nk, emb, h)
    elif fam in ("CHORUS",): t_wave(c, name, nk, emb, h, "rotary" if flav == "C_ROTARY" else "chorus")
    elif fam == "PHASER": t_wave(c, name, nk, emb, h, "phase")
    elif fam == "TREM": t_wave(c, name, nk, emb, h, "trem")
    elif fam in ("FILTER", "FILTER2"): t_filter(c, name, nk, emb, h, synth=fam == "FILTER2")
    elif fam in ("PITCH", "SYNTH"): t_keys(c, name, nk, emb, h)
    elif fam == "NAM": t_amp(c, name, nk, "eye", h, "vents")   # 4.0 beta 5: a neural amp head
    elif fam in ("RING", "GLITCH", "LOOPER"): t_glitch(c, name, nk, emb, h)
    elif fam == "CHROMA": t_units(c, name, nk, emb, h, "chroma")
    elif fam == "COSMOS": t_units(c, name, nk, emb, h, "cosmos")
    else: t_glitch(c, name, nk, emb, h)
    return c.g()

if __name__ == "__main__":   # a contact sheet of a few, for looking at
    import json
    ROOT = os.path.dirname(HERE)
    b = json.load(open(os.path.join(ROOT, "vst", "build", "browse.json")))
    pick = [x for x in b if x["name"] in sys.argv[1:]] if len(sys.argv) > 1 else b[::max(1, len(b) // 40)][:40]
    cols = 5; rows = (len(pick) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 268, rows * 146), (20, 22, 26))
    for i, x in enumerate(pick):
        g = picture(x["name"], x["fam"], x.get("flav", ""), len(x["params"]), x["cat"])
        im = Image.fromarray((np.kron(g, np.ones((2, 2))) * 255).astype(np.uint8)).convert("RGB")
        sheet.paste(im, ((i % cols) * 268 + 6, (i // cols) * 146 + 6))
    out = os.path.join(os.environ.get("OUT", "/tmp"), "art40_sheet.png")
    sheet.save(out); print(out)
