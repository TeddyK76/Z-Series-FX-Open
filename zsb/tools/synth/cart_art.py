"""cart_art.py -- Z-Synth's screen art, in Z-Rack's dot-matrix style (tools/art40.py's 1-bit 128 x 67 canvas and 5x7
font; coloured later): a title screen per cart (a scene for its type, the name stamped big, a frame in its engine's
style) and a stylised title per engine (200 x 40 dots)."""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import art40 as A
import pixel
from PIL import Image

W, H = A.W, A.H
hv = A.hv

def rnd(name, k, n): return hv(name, k) % n

# ---------------------------------------------------------------- frames, one look per engine
def frame(c, eng, h):
    if eng == "VA":
        c.rrect(0, 0, W - 1, H - 1, 6)
        for x in (4, W - 5): c.dot(x, 4); c.dot(x, H - 5)
    elif eng == "CHIP":                       # an 8-bit window: notched corners, a double edge
        c.rect(2, 2, W - 3, H - 3); c.rect(0, 4, W - 1, H - 5)
        for x0, y0 in ((0, 0), (W - 4, 0), (0, H - 4), (W - 4, H - 4)): c.clear(x0, y0, x0 + 3, y0 + 3)
        for x0, y0 in ((2, 2), (W - 3, 2), (2, H - 3), (W - 3, H - 3)): c.dot(x0, y0)
    elif eng == "ACID":
        for x in range(0, W, 3): c.dot(x, 0); c.dot(x, H - 1)
        for y in range(0, H, 3): c.dot(0, y); c.dot(W - 1, y)
    elif eng == "FM":                         # operator boxes in the corners
        c.rect(0, 0, W - 1, H - 1)
        for x0, y0 in ((2, 2), (W - 9, 2), (2, H - 9), (W - 9, H - 9)): c.rect(x0, y0, x0 + 6, y0 + 6)
    elif eng == "ROM":                        # a chip: pins along the top and bottom
        c.rect(3, 3, W - 4, H - 4)
        for x in range(8, W - 8, 6): c.rect(x, 0, x + 2, 2, fill=True); c.rect(x, H - 3, x + 2, H - 1, fill=True)
    elif eng == "GRAIN":
        c.rect(0, 0, W - 1, H - 1)
        for i in range(60):                   # the edge breaking into grains
            x = hv("g", i + h) % W; y = (hv("gy", i + h) % 6) if i % 2 else H - 1 - (hv("gy", i + h) % 6)
            c.dot(x, y, on=hv("o", i) % 2)
    else:                                     # HYB: half solid, half dashed
        c.line(0, 0, W // 2, 0); c.line(0, H - 1, W // 2, H - 1); c.line(0, 0, 0, H - 1)
        for x in range(W // 2, W, 4): c.line(x, 0, x + 1, 0); c.line(x, H - 1, x + 1, H - 1)
        for y in range(0, H, 4): c.line(W - 1, y, W - 1, y + 1)

# ---------------------------------------------------------------- scenes, one per cart type (y 30..64 is free under the name)
def wave_line(c, y0, amp, kind, period, phase=0, x0=4, x1=W - 5, w=1):
    pts = []
    for x in range(x0, x1 + 1):
        t = ((x - x0) / period + phase) % 1.0
        if kind == "saw": v = 1 - 2 * t
        elif kind == "square": v = 1 if t < 0.5 else -1
        elif kind == "tri": v = 4 * t - 1 if t < 0.5 else 3 - 4 * t
        else: v = math.sin(2 * math.pi * t)
        pts.append((x, int(round(y0 - v * amp))))
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]): c.line(xa, ya, xb, yb, w=w)

def keyboard(c, y0, y1, h):
    n = 15; x0 = 6; ww = (W - 12) // n
    c.rect(x0, y0, x0 + n * ww, y1)
    for i in range(1, n): c.line(x0 + i * ww, y0, x0 + i * ww, y1)
    for i in range(n - 1):
        if i % 7 in (2, 6): continue
        bx = x0 + (i + 1) * ww - 2
        c.rect(bx, y0, bx + 3, y0 + (y1 - y0) * 3 // 5, fill=True)

def scene(c, typ, name, eng, h):
    r = lambda k, n: rnd(name, k, n)
    if typ == "BASS":
        for k in range(3):                    # a speaker cone and its rings
            cx = 64 + (k - 1) * 40; cy = 52
            c.circ(cx, cy, 11); c.circ(cx, cy, 6); c.circ(cx, cy, 2, fill=True)
        for x in range(8, W - 8, 4): c.dot(x, 38)
    elif typ == "LEAD":
        kind = ["saw", "square", "sine", "tri"][r(1, 4)]
        wave_line(c, 49, 9, kind, 18 + r(2, 14), w=2)
        A.emblem(c, "star", 112, 40, 5)
    elif typ in ("PAD", "TEXTURE"):
        for i in range(26):                   # stars
            c.dot(hv(name, 10 + i) % (W - 10) + 5, 30 + hv(name, 40 + i) % 14)
        pts = [(2, H - 3)]
        for x in range(2, W - 2, 8): pts.append((x, 50 + (hv(name, x) % 11) - (8 if x % 24 == 10 else 0)))
        pts += [(W - 3, 52), (W - 3, H - 3)]
        c.poly(pts, fill=True)
        if typ == "PAD": A.emblem(c, "moon", 104, 36, 5)
        else: A.dither(c, 4, 30, W - 5, 46, lambda x, y: 0.25 + 0.25 * math.sin(x * 0.2 + y * 0.5), seed=h % 4)
    elif typ == "KEYS":
        keyboard(c, 40, 62, h)
    elif typ == "PLUCK":
        for k in range(6):
            y = 38 + k * 4; c.line(6, y, W - 7, y + (2 if k % 2 else -1))
        c.poly([(84, 30), (92, 30), (100, 48), (94, 50)], fill=True)          # a pick
    elif typ == "STRINGS":
        for k in range(4): c.line(20 + k * 3, 64, 54 + k * 3, 30)
        c.line(10, 46, 118, 36, w=2)          # the bow
        for cx in (84, 100):                  # f-holes
            c.arc((cx - 3, 38, cx + 3, 48), 270, 90); c.arc((cx - 3, 48, cx + 3, 58), 90, 270)
    elif typ == "BRASS":
        c.poly([(10, 48), (70, 44), (108, 32), (108, 64), (70, 52)], fill=False)
        c.line(10, 44, 10, 52); c.circ(108, 48, 2)
        for x in (40, 52, 64): c.rect(x, 38, x + 3, 44, fill=True)
    elif typ == "ORGAN":
        for k in range(15):
            x = 8 + k * 8; ph = 14 + (abs(7 - k) * 2)
            c.rect(x, 64 - ph, x + 5, 64); c.rect(x + 1, 64 - ph + 2, x + 4, 64 - ph + 3, fill=True)
    elif typ == "BELL":
        for k, cx in enumerate((34, 64, 94)):
            s = 7 + (k == 1) * 3
            c.poly([(cx - s, 60), (cx - s + 2, 46), (cx, 40), (cx + s - 2, 46), (cx + s, 60)], fill=True)
            c.circ(cx, 62, 2, fill=True)
        for k in range(3): c.arc((14 - k * 3, 40 - k * 3, 30 + k * 3, 56 + k * 3), 200, 340)
    elif typ == "PERC":
        for k in range(10):
            x = 10 + k * 11; hh = 26 - k * 2
            c.rect(x, 64 - hh, x + 7, 64, fill=True); c.dot(x + 3, 64 - hh + 2, 0)
    elif typ == "DRUM":
        c.ell(30, 40, 98, 64); c.ell(40, 44, 88, 60)
        c.line(14, 36, 46, 52, w=2); c.line(114, 36, 82, 52, w=2)
    elif typ in ("CHOIR", "VOICE"):
        n = 5 if typ == "CHOIR" else 1
        for k in range(n):
            cx = 64 + (k - (n - 1) / 2) * 22 if n > 1 else 64
            c.circ(int(cx), 46, 8); c.ell(int(cx) - 3, 48, int(cx) + 3, 54, fill=True)
            c.dot(int(cx) - 3, 43, 1); c.dot(int(cx) + 3, 43, 1)
        if typ == "VOICE":
            for k in range(3): c.arc((78 + k * 4, 36 - k * 2, 92 + k * 6, 56 + k * 2), 300, 60)
    elif typ == "ARP":
        for k in range(8):
            x = 10 + k * 14; y = 60 - (k % 4) * 6 - (k // 4) * 4
            c.ell(x, y - 2, x + 5, y + 2, fill=True); c.line(x + 5, y, x + 5, y - 10)
    elif typ == "FX":
        cx, cy = 96, 48
        for k in range(12):
            a = k * math.pi / 6
            c.line(cx + int(4 * math.cos(a)), cy + int(4 * math.sin(a)), cx + int(15 * math.cos(a)), cy + int(15 * math.sin(a)))
        c.line(6, 60, 70, 40, w=2)
    elif typ == "DRUMS":
        pass
    elif typ == "ACID":
        pts = []
        for x in range(6, W - 6):              # a resonant filter response
            f = (x - 6) / (W - 12); fc = 0.35 + 0.25 * ((h % 7) / 7)
            v = 1 / math.sqrt((1 - (f / fc) ** 2) ** 2 + (f / fc / 3.2) ** 2) if f < 1 else 0
            pts.append((x, int(60 - min(v, 4.5) * 5)))
        for a, b in zip(pts, pts[1:]): c.line(a[0], a[1], b[0], b[1])
        for k in range(16): c.rect(6 + k * 7, 63, 9 + k * 7, 64, fill=(hv(name, k) % 3) != 0)
    else:
        A.emblem(c, "star", 64, 48, 8)

def cart_picture(name, typ, eng, idx):
    c = A.C(); h = hv(name)
    scene(c, typ, name, eng, h)
    frame(c, eng, h)
    if A.text_mask(name, True, True).shape[1] <= 118 or " " not in name:
        A.stamp(c, name, 64, 7, big=True, maxw=118)
    else:                                       # two big lines rather than one small one
        words = name.split(); best = None
        for k in range(1, len(words)):
            a, b = " ".join(words[:k]), " ".join(words[k:])
            wmax = max(A.text_mask(a, True, True).shape[1], A.text_mask(b, True, True).shape[1])
            if best is None or wmax < best[0]: best = (wmax, a, b)
        _, a, b = best
        c.clear(5, 3, W - 6, 36)
        A.stamp(c, a, 64, 4, big=True, maxw=118); A.stamp(c, b, 64, 20, big=True, maxw=118)
    tag = "%s %02d" % ({"HYB": "HY", "GRAIN": "GR", "CHIP": "CH"}.get(eng, eng[:2]), idx + 1)
    tw = A.text_mask(tag, False, True).shape[1]
    c.clear(W - 9 - tw, H - 12, W - 5, H - 4)
    A.stamp(c, tag, W - 7 - tw, H - 11, big=False, center=False, knock=0)
    return c.g()

# ---------------------------------------------------------------- engine titles (200 x 40 dots)
EW, EH = 200, 40
def engine_title(key, name):
    g = np.zeros((EH, EW), bool)
    def put(t, x, y):
        ys, xs = np.nonzero(t)
        ok = (y + ys >= 0) & (y + ys < EH) & (x + xs >= 0) & (x + xs < EW)
        g[y + ys[ok], x + xs[ok]] = True
    def big(text, sx, sy, bold=True, gap=2): return pixel.text_grid(text, sx, sy, bold=bold, gap=gap)
    if key == "VA":
        t1 = big("VIRTUAL", 2, 2); t2 = big("ANALOG", 2, 2)
        put(t1, (EW - t1.shape[1]) // 2, 1); put(t2, (EW - t2.shape[1]) // 2, 18)
        for x in range(4, EW - 4):           # a saw wave under it
            ph = (x % 24) / 24.0; y = 37 - int(ph * 4)
            g[y, x] = True
            if x % 24 == 0: g[33:38, x] = True
    elif key == "CHIP":
        t = big("CHIP", 3, 3, gap=3); put(t, 6, 2)
        t2 = big("TUNES", 2, 2); put(t2, 6 + t.shape[1] + 8, 16)
        sprite = ["..X.....X..", "...X...X...", "..XXXXXXX..", ".XX.XXX.XX.", "XXXXXXXXXXX", "X.XXXXXXX.X", "X.X.....X.X", "...XX.XX..."]
        for r, row in enumerate(sprite):
            for col, ch in enumerate(row):
                if ch == "X": g[4 + r * 2:6 + r * 2, 150 + col * 2:152 + col * 2] = True
    elif key == "ACID":
        t = big("ACID", 4, 4, gap=4); x0 = (EW - t.shape[1]) // 2; put(t, x0, 0)
        for k, x in enumerate(range(x0 + 2, x0 + t.shape[1], 7)):   # drips under the letters
            if g[27, x]:
                ln = 3 + hv("drip", k) % 9
                g[28:28 + ln, x:x + 2] = True
                g[28 + ln:30 + ln, x - 1:x + 3] = True
    elif key == "FM":
        t = big("FM", 4, 4, gap=4); put(t, 8, 2)
        # three operator boxes, linked
        for k in range(3):
            x = 70 + k * 42
            g[8:9, x:x + 26] = g[30:31, x:x + 26] = True; g[8:31, x:x + 1] = g[8:31, x + 25:x + 26] = True
            n = pixel.text_grid(str(k + 1), 2, 2, bold=True); put(n, x + 8, 13)
            if k < 2: g[19:20, x + 26:x + 42] = True; g[17:22, x + 38:x + 39] = True; g[18:21, x + 39:x + 40] = True
    elif key == "ROM":
        t = big("ROMPLER", 3, 3, gap=2)
        x0 = (EW - t.shape[1]) // 2; put(t, x0, 9)
        g[4:5, x0 - 6:x0 + t.shape[1] + 6] = True; g[34:35, x0 - 6:x0 + t.shape[1] + 6] = True
        g[4:35, x0 - 6:x0 - 5] = True; g[4:35, x0 + t.shape[1] + 5:x0 + t.shape[1] + 6] = True
        for x in range(x0 - 2, x0 + t.shape[1] + 4, 6): g[0:4, x:x + 3] = True; g[35:39, x:x + 3] = True
    elif key == "GRAIN":
        t = big("GRANULAR", 2, 3, gap=2); x0 = 8; put(t, x0, 9)
        rng = np.random.default_rng(3)
        x1 = x0 + t.shape[1]
        for k in range(260):                         # grains streaming off the end of the word
            x = int(x1 + 2 + rng.exponential(18)); y = int(np.clip(rng.normal(20, 7), 1, EH - 2))
            if x < EW: g[y, x] = True
                    
    else:
        t = big("HYBRID", 3, 3, gap=3); x0 = (EW - t.shape[1]) // 2; put(t, x0, 9)
        mid = x0 + t.shape[1] // 2
        sub = g[:, mid:].copy(); inner = sub.copy()
        inner[1:-1, 1:-1] = sub[1:-1, 1:-1] & sub[:-2, 1:-1] & sub[2:, 1:-1] & sub[1:-1, :-2] & sub[1:-1, 2:]
        g[:, mid:] = sub & ~inner                    # the right half drawn in outline
        g[2:38, mid] = True
    return g

def colour(g, light, deep=None, scale=3, grid=True):
    """1-bit dots -> RGBA at scale px per dot: lit dots in the light tone, unlit faintly in the deep tone"""
    h, w = g.shape
    out = np.zeros((h * scale, w * scale, 4), np.uint8)
    on = np.kron(g, np.ones((scale, scale), bool))
    dot = np.zeros((scale, scale), bool); dot[:scale - (1 if scale >= 3 else 0), :scale - (1 if scale >= 3 else 0)] = True
    mask = np.kron(np.ones((h, w), bool), dot)
    out[on & mask] = light + (255,)
    if deep is not None and grid:
        out[(~on) & mask] = deep + (255,)
    return Image.fromarray(out, "RGBA")
