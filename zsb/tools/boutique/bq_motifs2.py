"""bq_motifs2.py -- the printed artwork of Z-Boutique 2.0's new pedals (original drawings, flat inks as a screen print
would lay them down; the lighting comes later in bq_real). Each motif(body, L, p) paints the body's base and/or
draws on the transparent layer L, both at Z x the enclosure size. p["emb"] = (x, y, r) is the open space between
the controls and the name, where a centrepiece fits; background patterns stay faint behind the controls."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from bq_art import Z, rgba, mix, lighten, darken, vgrad

def s(v): return int(round(v * Z))
def P(pts): return [(s(a), s(b)) for a, b in pts]
def circ(d, x, y, r, fill=None, outline=None, width=1):
    d.ellipse((s(x - r), s(y - r), s(x + r), s(y + r)), fill=fill, outline=outline, width=s(width) if outline else 0)
def blurred(L, fn, b):
    t = Image.new("RGBA", L.size, (0, 0, 0, 0)); fn(ImageDraw.Draw(t)); L.alpha_composite(t.filter(ImageFilter.GaussianBlur(s(b))))
def grad(body, top, bot):
    w, h = body.size; body.paste(vgrad(w, h, top, bot).convert("RGBA"), (0, 0))
def E(p): return p["emb"]
def inks(p): return rgba(p["ink"]), rgba(p["acc"]), rgba(darken(p["col"], 0.35)), rgba(lighten(p["col"], 0.25))
def R(p, k=0): return random.Random(sum(map(ord, p["key"])) + k)

def pines(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); ink, acc, dk, lt = inks(p); cx, cy, r = E(p)
    circ(d, cx + r * 0.9, cy - r * 0.6, r * 0.42, fill=rgba(p["acc"], 230))
    rnd = R(p)
    for layer, (base, sc, c) in enumerate(((cy + r * 0.9, 0.8, rgba(darken(p["col"], 0.2))), (cy + r * 1.2, 1.0, rgba(darken(p["col"], 0.45))))):
        x = -10
        while x < w + 20:
            hh = rnd.uniform(40, 80) * sc; ww = hh * 0.42
            for t in range(3):
                y0 = base - hh + t * hh * 0.28
                d.polygon(P([(x, y0), (x - ww * (0.5 + t * 0.25), y0 + hh * 0.42), (x + ww * (0.5 + t * 0.25), y0 + hh * 0.42)]), fill=c)
            x += rnd.uniform(18, 34) * sc
    d.rectangle((0, s(cy + r * 1.2), s(w), s(h)), fill=rgba(darken(p["col"], 0.45)))

def bolt(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); ink, acc, dk, lt = inks(p); cx, cy, r = E(p)
    for k in range(18):
        a = k * math.pi / 9
        d.line(P([(cx + math.cos(a) * r * 0.6, cy + math.sin(a) * r * 0.6), (cx + math.cos(a) * r * 2.4, cy + math.sin(a) * r * 2.4)]), fill=rgba(p["acc"], 50), width=s(3))
    pts = [(-0.2, -1.2), (0.45, -1.2), (0.1, -0.2), (0.55, -0.2), (-0.35, 1.3), (-0.05, 0.15), (-0.5, 0.15)]
    blurred(L, lambda dd: dd.polygon(P([(cx + a * r, cy + b * r * 0.9) for a, b in pts]), fill=rgba(p["acc"], 200)), 6)
    d.polygon(P([(cx + a * r, cy + b * r * 0.9) for a, b in pts]), fill=acc, outline=ink)

def rings(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(7, 0, -1):
        c = mix(p["col"], p["acc"], k / 7.0) if k % 2 else mix(p["col"], p["ink"], 0.15)
        circ(d, cx, cy, r * 0.17 * k, fill=rgba(c, 255))

def chevron(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(7):
        y = cy - r * 1.2 + k * r * 0.42
        c = rgba(p["acc"], 255) if k % 2 == 0 else rgba(darken(p["col"], 0.4), 255)
        d.polygon(P([(0, y), (w / 2, y + r * 0.5), (w, y), (w, y + r * 0.22), (w / 2, y + r * 0.72), (0, y + r * 0.22)]), fill=c)

def plaid(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L)
    for k in range(0, w + h, 46):
        d.rectangle((s(k), 0, s(k + 18), s(h)), fill=rgba(darken(p["col"], 0.4), 90))
        d.rectangle((0, s(k), s(w), s(k + 18)), fill=rgba(darken(p["col"], 0.4), 90))
        d.rectangle((s(k + 26), 0, s(k + 29), s(h)), fill=rgba(p["acc"], 120))
        d.rectangle((0, s(k + 26), s(w), s(k + 29)), fill=rgba(p["acc"], 120))
        d.rectangle((s(k + 36), 0, s(k + 37), s(h)), fill=rgba(p["ink"], 90))

def stripes(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L)
    x0 = 10   # along the left edge, clear of the controls and the name
    for k, (dx, ww, c) in enumerate(((0, 11, p["acc"]), (15, 4, p["ink"]), (23, 11, p["acc"]))):
        d.rectangle((s(x0 + dx), 0, s(x0 + dx + ww), s(h)), fill=rgba(c, 235))

def peaks(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    grad(body, lighten(p["col"], 0.12), darken(p["col"], 0.15))
    for k, (base, amp, c) in enumerate(((cy + r * 0.4, r * 1.6, mix(p["col"], (255, 255, 255), 0.35)), (cy + r * 0.9, r * 1.1, darken(p["col"], 0.25)), (cy + r * 1.3, r * 0.7, darken(p["col"], 0.5)))):
        pts = [(0, h)]; x = 0
        while x <= w:
            pts.append((x, base - rnd.uniform(0.3, 1.0) * amp)); x += rnd.uniform(24, 60)
        pts += [(w, base), (w, h)]
        d.polygon(P(pts), fill=rgba(c))
        if k == 0:
            for a, b in pts[1:-2]:
                d.polygon(P([(a, b), (a - 9, b + 14), (a + 9, b + 14)]), fill=rgba((250, 250, 255), 230))

def horseshoe(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); ink, acc, dk, lt = inks(p); cx, cy, r = E(p)
    d.arc((s(cx - r), s(cy - r), s(cx + r), s(cy + r)), 150, 390, fill=acc, width=s(r * 0.32))
    for k in range(7):
        a = math.radians(160 + k * 36.6)
        circ(d, cx + math.cos(a) * r * 0.84, cy + math.sin(a) * r * 0.84, r * 0.07, fill=rgba(darken(p["acc"], 0.5)))

def crescent(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    for _ in range(60):
        x, y = rnd.uniform(6, w - 6), rnd.uniform(6, h - 6); rr = rnd.choice([0.6, 0.9, 1.3])
        circ(d, x, y, rr, fill=rgba(p["ink"], rnd.randint(60, 160)))
    blurred(L, lambda dd: dd.ellipse((s(cx - r * 1.2), s(cy - r * 1.2), s(cx + r * 1.2), s(cy + r * 1.2)), fill=rgba(p["acc"], 70)), 12)
    circ(d, cx, cy, r, fill=rgba(p["acc"]))
    circ(d, cx + r * 0.42, cy - r * 0.22, r * 0.9, fill=rgba(p["col"]))

def split(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L)
    d.polygon(P([(w * 0.5 + 40, 0), (w, 0), (w, h), (w * 0.5 - 40, h)]), fill=rgba(darken(p["col"], 0.35)))
    d.line(P([(w * 0.5 + 40, 0), (w * 0.5 - 40, h)]), fill=rgba(p["acc"]), width=s(4))

def reels2(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    rr = min(r, w * 0.2)
    for sx in (-1, 1):
        x = cx + sx * rr * 1.15
        circ(d, x, cy, rr, fill=rgba(darken(p["col"], 0.45)))
        circ(d, x, cy, rr * 0.92, outline=rgba(p["ink"], 200), width=1.5)
        for k in range(3):
            a = k * 2 * math.pi / 3 + (0.3 if sx > 0 else 0)
            d.pieslice((s(x - rr * 0.7), s(cy - rr * 0.7), s(x + rr * 0.7), s(cy + rr * 0.7)), math.degrees(a), math.degrees(a) + 50, fill=rgba(p["col"]))
        circ(d, x, cy, rr * 0.2, fill=rgba(p["acc"]))
    d.line(P([(cx - rr * 1.15, cy + rr), (cx + rr * 1.15, cy + rr)]), fill=rgba(p["acc"]), width=s(2.5))

def citrus(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    circ(d, cx, cy, r, fill=rgba((255, 250, 235)))
    circ(d, cx, cy, r * 0.9, fill=rgba(lighten(p["col"], 0.15)))
    for k in range(10):
        a0 = k * 36
        d.pieslice((s(cx - r * 0.84), s(cy - r * 0.84), s(cx + r * 0.84), s(cy + r * 0.84)), a0 + 3, a0 + 33, fill=rgba(lighten(p["col"], 0.35)))
    circ(d, cx, cy, r * 0.12, fill=rgba((255, 250, 235)))

def spots(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); rnd = R(p)
    for _ in range(int(w * h / 1400)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h); rr = rnd.uniform(5, 11)
        pts = [(x + math.cos(a) * rr * rnd.uniform(0.7, 1.2), y + math.sin(a) * rr * rnd.uniform(0.7, 1.2)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
        d.polygon(P(pts), outline=rgba(darken(p["col"], 0.5), 170), width=s(2.2))
        circ(d, x, y, rr * 0.35, fill=rgba(p["acc"], 110))

def rays(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(24):
        if k % 2: continue
        a0, a1 = k * math.pi / 12, (k + 1) * math.pi / 12
        d.polygon(P([(cx, cy), (cx + math.cos(a0) * 900, cy + math.sin(a0) * 900), (cx + math.cos(a1) * 900, cy + math.sin(a1) * 900)]), fill=rgba(lighten(p["col"], 0.12)))
    circ(d, cx, cy, r * 0.7, fill=rgba(p["acc"]))
    circ(d, cx, cy, r * 0.7, outline=rgba(p["ink"]), width=2)

def waves(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(10):
        y0 = cy - r + k * r * 0.32
        c = mix(p["col"], p["acc"], 0.25 + 0.06 * k) if k % 2 else lighten(p["col"], 0.1)
        pts = [(x, y0 + 7 * math.sin(x / 26.0 + k * 0.7)) for x in range(0, w + 6, 6)]
        d.polygon(P(pts + [(w, h), (0, h)]), fill=rgba(c, 255))

def crown(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); ink, acc, dk, lt = inks(p); cx, cy, r = E(p)
    pts = [(-1, 0.6), (-1, -0.4), (-0.5, 0.1), (0, -0.7), (0.5, 0.1), (1, -0.4), (1, 0.6)]
    d.polygon(P([(cx + a * r, cy + b * r) for a, b in pts]), fill=acc, outline=ink)
    for a, b in ((-1, -0.4), (0, -0.7), (1, -0.4)): circ(d, cx + a * r, cy + b * r - 6, 6, fill=ink)
    d.rectangle((s(cx - r), s(cy + 0.45 * r), s(cx + r), s(cy + 0.6 * r)), fill=rgba(darken(p["acc"], 0.3)))

def coil(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    n = 16; x0, x1 = 30, w - 30
    for k in range(n):
        x = x0 + (x1 - x0) * k / (n - 1)
        d.ellipse((s(x - 12), s(cy - r * 0.6), s(x + 12), s(cy + r * 0.6)), outline=rgba(p["acc"], 230), width=s(3))
    d.rectangle((s(x0 - 14), s(cy - 6), s(x0), s(cy + 6)), fill=rgba(p["ink"])); d.rectangle((s(x1), s(cy - 6), s(x1 + 14), s(cy + 6)), fill=rgba(p["ink"]))

def scales(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L)
    rr = 16
    for j in range(int(h / rr) + 2):
        for i in range(int(w / (rr * 2)) + 2):
            x = i * rr * 2 + (rr if j % 2 else 0); y = j * rr
            c = mix(p["col"], p["acc"], 0.25 if (i + j) % 3 else 0.05)
            d.ellipse((s(x - rr), s(y - rr), s(x + rr), s(y + rr)), fill=rgba(c), outline=rgba(darken(p["col"], 0.4)), width=s(1.2))

def grin(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); ink, acc, dk, lt = inks(p); cx, cy, r = E(p)
    circ(d, cx, cy, r * 1.1, fill=acc)
    circ(d, cx - r * 0.38, cy - r * 0.3, r * 0.13, fill=ink); circ(d, cx + r * 0.38, cy - r * 0.3, r * 0.13, fill=ink)
    d.arc((s(cx - r * 0.65), s(cy - r * 0.55), s(cx + r * 0.65), s(cy + r * 0.7)), 20, 160, fill=ink, width=s(r * 0.12))

def ghost(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    blurred(L, lambda dd: dd.ellipse((s(cx - r * 1.3), s(cy - r * 1.3), s(cx + r * 1.3), s(cy + r * 1.3)), fill=rgba(p["acc"], 80)), 14)
    pts = [(cx - r * 0.7, cy + r)] + [(cx + math.cos(a) * r * 0.7, cy - r * 0.1 + math.sin(a) * r * 0.75) for a in np.linspace(math.pi, 2 * math.pi, 20)] + [(cx + r * 0.7, cy + r)]
    for k in range(4): pts.append((cx + r * 0.7 - (k + 0.5) * r * 0.35, cy + r * (0.8 if k % 2 == 0 else 1.0)))
    d.polygon(P(pts), fill=rgba(lighten(p["ink"], 0.2), 235))
    circ(d, cx - r * 0.25, cy - r * 0.2, r * 0.1, fill=rgba(darken(p["col"], 0.4))); circ(d, cx + r * 0.25, cy - r * 0.2, r * 0.1, fill=rgba(darken(p["col"], 0.4)))

def petals(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for ring_, (k, rr, c) in enumerate(((12, 1.15, mix(p["col"], p["acc"], 0.5)), (8, 0.8, rgba(p["acc"])[:3]))):
        for i in range(k):
            a = 2 * math.pi * i / k + ring_ * 0.3
            ex, ey = cx + math.cos(a) * r * rr * 0.55, cy + math.sin(a) * r * rr * 0.55
            pts = [(ex + math.cos(a) * r * rr * 0.5 * math.cos(t) - math.sin(a) * r * 0.2 * math.sin(t), ey + math.sin(a) * r * rr * 0.5 * math.cos(t) + math.cos(a) * r * 0.2 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 18)]
            d.polygon(P(pts), fill=rgba(c), outline=rgba(darken(p["col"], 0.3)))
    circ(d, cx, cy, r * 0.25, fill=rgba(p["ink"]))

def laurel(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for sx in (-1, 1):
        for k in range(8):
            a = math.radians(200 - k * 18) if sx < 0 else math.radians(-20 + k * 18)
            x, y = cx + math.cos(a) * r, cy - math.sin(a) * r * -1
            y = cy + math.sin(math.radians(90 + (k - 4) * 18)) * 0 + (k - 3.5) * r * -0.2
            x = cx + sx * r * (0.9 - abs(k - 3.5) * 0.06)
            d.ellipse((s(x - 6), s(y - 11), s(x + 6), s(y + 11)), fill=rgba(p["acc"]))
    circ(d, cx, cy, r * 0.35, outline=rgba(p["ink"]), width=2)

def dots(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L)
    for j in range(0, h + 20, 22):
        for i in range(0, w + 20, 22):
            x = i + (11 if (j // 22) % 2 else 0)
            circ(d, x, j, 4.2, fill=rgba(lighten(p["col"], 0.3), 160))

def enso(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(40):
        t = k / 40.0; wdt = 10 * (1 - t) + 2
        a0 = 100 + t * 320
        d.arc((s(cx - r), s(cy - r), s(cx + r), s(cy + r)), a0, a0 + 10, fill=rgba(p["acc"], 230), width=s(wdt))

def hex_(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); rr = 16
    for j in range(int(h / (rr * 1.5)) + 2):
        for i in range(int(w / (rr * 1.73)) + 2):
            x = i * rr * 1.732 + (rr * 0.866 if j % 2 else 0); y = j * rr * 1.5
            pts = [(x + rr * math.cos(math.pi / 6 + k * math.pi / 3), y + rr * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]
            d.polygon(P(pts), outline=rgba(darken(p["col"], 0.35), 180), fill=rgba(lighten(p["col"], 0.12), 90 if (i * 7 + j * 3) % 5 else 0))

def brush(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    for k in range(26):
        y = cy + rnd.uniform(-r * 0.6, r * 0.6)
        d.line(P([(18 + rnd.uniform(0, 20), y), (w - 18 - rnd.uniform(0, 30), y + rnd.uniform(-6, 6))]), fill=rgba(p["acc"], rnd.randint(150, 240)), width=s(rnd.uniform(2, 6)))

def bird(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    pts = [(cx - r * 1.2, cy - r * 0.2), (cx - r * 0.3, cy + r * 0.1), (cx, cy - r * 0.05), (cx + r * 0.3, cy + r * 0.1), (cx + r * 1.2, cy - r * 0.2), (cx + r * 0.25, cy + r * 0.35), (cx, cy + r * 0.6), (cx - r * 0.25, cy + r * 0.35)]
    d.polygon(P(pts), fill=rgba(p["acc"]))
    circ(d, cx, cy - r * 0.05, r * 0.12, fill=rgba(p["acc"]))

def orbit(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k, rr in enumerate((1.5, 1.15, 0.85)):
        d.ellipse((s(cx - r * rr * 1.4), s(cy - r * rr * 0.45), s(cx + r * rr * 1.4), s(cy + r * rr * 0.45)), outline=rgba(p["ink"], 150), width=s(1.4))
    circ(d, cx, cy, r * 0.45, fill=rgba(p["acc"]))
    circ(d, cx + r * 1.4 * 1.15, cy, r * 0.1, fill=rgba(p["ink"]))

def grille(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    x0, x1, y0, y1 = 22, w - 22, cy - r * 1.1, cy + r * 1.1
    d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(8), fill=rgba(darken(p["col"], 0.5)))
    for y in np.arange(y0 + 6, y1 - 3, 7):
        for x in np.arange(x0 + 6 + (3.5 if int((y - y0) / 7) % 2 else 0), x1 - 3, 7):
            circ(d, x, y, 2.0, fill=rgba(lighten(p["col"], 0.2)))

def target(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(4, 0, -1): circ(d, cx, cy, r * 0.28 * k, outline=rgba(p["acc"]), width=2.5)
    d.line(P([(cx - r * 1.4, cy), (cx + r * 1.4, cy)]), fill=rgba(p["acc"]), width=s(2)); d.line(P([(cx, cy - r * 1.4), (cx, cy + r * 1.4)]), fill=rgba(p["acc"]), width=s(2))
    circ(d, cx, cy, r * 0.1, fill=rgba(p["acc"]))

def feather(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    L0 = r * 1.6
    for k in range(30):
        t = k / 29.0; y = cy - L0 + t * 2 * L0 * 0.9; wv = math.sin(t * math.pi) * r * 0.75
        d.line(P([(cx, y), (cx - wv, y - 12)]), fill=rgba(p["ink"], 200), width=s(1.6)); d.line(P([(cx, y), (cx + wv, y - 12)]), fill=rgba(p["ink"], 200), width=s(1.6))
    d.line(P([(cx, cy - L0), (cx, cy + L0)]), fill=rgba(p["acc"]), width=s(2.5))

def strata2(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    y = cy - r * 1.3; k = 0
    while y < h:
        hh = rnd.uniform(10, 24); c = mix(p["col"], p["acc"], rnd.uniform(0.0, 0.6))
        top = [(x, y + 4 * math.sin(x / rnd.uniform(18, 40) + k)) for x in range(0, w + 1, 6)]
        bot = [(x, y + hh + 4 * math.sin(x / 33.0 + k + 1)) for x in range(w, -1, -6)]
        d.polygon(P(top + bot), fill=rgba(c)); y += hh * 0.85; k += 1

def gears(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for gx, gy, gr, n in ((cx - r * 0.5, cy, r * 0.8, 10), (cx + r * 0.85, cy - r * 0.45, r * 0.5, 7)):
        pts = []
        for k in range(n * 2):
            a = k * math.pi / n; rr = gr if k % 2 == 0 else gr * 0.78
            pts += [(gx + math.cos(a - 0.12) * rr, gy + math.sin(a - 0.12) * rr), (gx + math.cos(a + 0.12) * rr, gy + math.sin(a + 0.12) * rr)]
        d.polygon(P(pts), fill=rgba(p["acc"])); circ(d, gx, gy, gr * 0.3, fill=rgba(p["col"]))

def sun(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(16):
        a = k * math.pi / 8
        d.polygon(P([(cx + math.cos(a - 0.12) * r * 0.75, cy + math.sin(a - 0.12) * r * 0.75), (cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35), (cx + math.cos(a + 0.12) * r * 0.75, cy + math.sin(a + 0.12) * r * 0.75)]), fill=rgba(p["acc"]))
    circ(d, cx, cy, r * 0.72, fill=rgba(p["acc"]))
    circ(d, cx - r * 0.25, cy - r * 0.15, r * 0.08, fill=rgba(p["ink"])); circ(d, cx + r * 0.25, cy - r * 0.15, r * 0.08, fill=rgba(p["ink"]))
    d.arc((s(cx - r * 0.35), s(cy - r * 0.2), s(cx + r * 0.35), s(cy + r * 0.4)), 25, 155, fill=rgba(p["ink"]), width=s(3))

def hoof(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k, (dx, dy) in enumerate(((-0.6, 0.3), (0.6, -0.3))):
        x, y = cx + dx * r, cy + dy * r
        d.pieslice((s(x - r * 0.45), s(y - r * 0.55), s(x + r * 0.45), s(y + r * 0.55)), 200, 340, fill=rgba(p["acc"]))
        d.chord((s(x - r * 0.45), s(y - r * 0.55), s(x + r * 0.45), s(y + r * 0.55)), 20, 160, fill=rgba(p["acc"]))
        d.line(P([(x, y - r * 0.55), (x, y + r * 0.55)]), fill=rgba(p["col"]), width=s(3))

def monolith(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    blurred(L, lambda dd: dd.rectangle((s(cx - r * 0.5), s(cy - r * 1.6), s(cx + r * 0.5), s(cy + r * 1.3)), fill=rgba(p["acc"], 70)), 10)
    d.rectangle((s(cx - r * 0.4), s(cy - r * 1.5), s(cx + r * 0.4), s(cy + r * 1.3)), fill=rgba(darken(p["col"], 0.6)))
    d.line(P([(cx - r * 0.4, cy - r * 1.5), (cx - r * 0.4, cy + r * 1.3)]), fill=rgba(p["acc"], 160), width=s(1.5))
    d.line(P([(10, cy + r * 1.3), (w - 10, cy + r * 1.3)]), fill=rgba(p["acc"], 120), width=s(1))

def stars(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    grad(body, darken(p["col"], 0.3), lighten(p["col"], 0.05))
    for _ in range(120):
        x, y = rnd.uniform(4, w - 4), rnd.uniform(4, h - 4); rr = rnd.choice([0.5, 0.7, 1.0, 1.5])
        circ(d, x, y, rr, fill=rgba((255, 255, 255), rnd.randint(80, 230)))
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5; rr = r * (1.0 if k % 2 == 0 else 0.42)
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    blurred(L, lambda dd: dd.polygon(P(pts), fill=rgba(p["acc"], 200)), 8)
    d.polygon(P(pts), fill=rgba(p["acc"]))

def drip(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); rnd = R(p)
    c = rgba(p["acc"])
    d.rectangle((0, 0, s(w), s(28)), fill=c)
    x = 4
    while x < w:
        ww = rnd.uniform(10, 22); ln = rnd.uniform(4, 16)
        d.rounded_rectangle((s(x), s(10), s(x + ww * 0.6), s(28 + ln)), s(ww * 0.3), fill=c)
        circ(d, x + ww * 0.3, 28 + ln, ww * 0.38, fill=c)
        x += ww + rnd.uniform(2, 14)

def eye(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    d.polygon(P([(cx - r * 1.4, cy), (cx - r * 0.5, cy - r * 0.6), (cx + r * 0.5, cy - r * 0.6), (cx + r * 1.4, cy), (cx + r * 0.5, cy + r * 0.55), (cx - r * 0.5, cy + r * 0.55)]), fill=rgba(p["acc"]))
    circ(d, cx, cy, r * 0.48, fill=rgba(darken(p["col"], 0.5))); circ(d, cx, cy, r * 0.2, fill=rgba(p["acc"]))
    d.line(P([(cx - r * 0.2, cy + r * 0.55), (cx - r * 0.35, cy + r * 1.2), (cx - r * 0.1, cy + r * 1.4)]), fill=rgba(p["acc"]), width=s(5))
    for k in range(-3, 4): d.line(P([(cx + k * r * 0.4, cy - r * 0.95), (cx + k * r * 0.5, cy - r * 1.4)]), fill=rgba(p["acc"]), width=s(2))

def pentacle(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    circ(d, cx, cy, r, outline=rgba(p["acc"]), width=3); circ(d, cx, cy, r * 0.86, outline=rgba(p["acc"]), width=1.5)
    pts = [(cx + math.cos(math.pi / 2 + k * 4 * math.pi / 5) * r * 0.84, cy + math.sin(math.pi / 2 + k * 4 * math.pi / 5) * r * 0.84) for k in range(6)]
    d.line(P(pts), fill=rgba(p["acc"]), width=s(2.5))

def prism(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    d.line(P([(0, cy + r * 0.2), (cx - r * 0.3, cy)]), fill=rgba((255, 255, 255), 230), width=s(3))
    cols = [(255, 60, 60), (255, 160, 40), (255, 240, 60), (60, 220, 90), (60, 140, 255), (150, 80, 255)]
    for k, c in enumerate(cols):
        d.polygon(P([(cx + r * 0.25, cy - r * 0.05 + k * 2), (w, cy - r * 0.5 + k * r * 0.22), (w, cy - r * 0.5 + (k + 1) * r * 0.22), (cx + r * 0.25, cy - r * 0.05 + k * 2 + 2)]), fill=rgba(c, 220))
    d.polygon(P([(cx, cy - r), (cx - r * 0.95, cy + r * 0.7), (cx + r * 0.95, cy + r * 0.7)]), fill=rgba(lighten(p["col"], 0.35), 220), outline=rgba(p["ink"]))

def ripples2(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(1, 12):
        d.ellipse((s(cx - r * 0.3 * k), s(cy - r * 0.12 * k), s(cx + r * 0.3 * k), s(cy + r * 0.12 * k)), outline=rgba(lighten(p["col"], 0.3), max(30, 220 - k * 18)), width=s(1.6))
    circ(d, cx, cy - r * 0.6, r * 0.12, fill=rgba(p["acc"]))

def wood_grille(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    x0, x1, y0, y1 = 24, w - 24, cy - r * 1.0, cy + r * 1.0
    d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(10), fill=rgba((40, 26, 16)))
    for k, x in enumerate(np.arange(x0 + 8, x1 - 6, 16)):
        d.rounded_rectangle((s(x), s(y0 + 6), s(x + 8), s(y1 - 6)), s(3), fill=rgba(mix((150, 96, 52), (110, 70, 38), (k % 3) / 3.0)))

def flame2(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k, (sc, c) in enumerate(((1.3, (230, 80, 30)), (0.95, (255, 150, 40)), (0.6, (255, 230, 140)))):
        pts = [(cx + math.sin(t) * r * sc * 0.6 * (1 - t / math.pi * 0.9), cy + r * 0.8 - r * sc * 1.6 * t / math.pi + 6 * math.sin(t * 5)) for t in np.linspace(0, math.pi, 24)]
        pts += [(cx - (x - cx), y) for x, y in reversed(pts)]
        d.polygon(P(pts), fill=rgba(c))

def larva(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(9):
        x = cx - r * 1.6 + k * r * 0.4; y = cy + math.sin(k * 0.8) * r * 0.25
        circ(d, x, y, r * (0.28 if k else 0.33), fill=rgba(mix(p["acc"], p["col"], 0.15 * (k % 2))), outline=rgba(darken(p["col"], 0.4)), width=1.5)
    circ(d, cx - r * 1.65, cy - r * 0.08, r * 0.06, fill=rgba(p["ink"]))

def lanes2(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    pts = []
    for x in range(14, w - 14, 3):
        t = (x - 14) / (w - 28)
        pts.append((x, cy + r * 0.5 - r * 1.2 * math.exp(-((t - 0.55) / 0.12) ** 2) * (1.0 + 0.0 * t)))
    for k in range(4): d.line(P([(14, cy - r + k * r * 0.5), (w - 14, cy - r + k * r * 0.5)]), fill=rgba(p["ink"], 50), width=s(1))
    d.line(P(pts), fill=rgba(p["acc"]), width=s(3))

def spiral(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    pts = [(cx + math.cos(t) * r * t / 18.0, cy + math.sin(t) * r * t / 18.0) for t in np.linspace(0, 18, 220)]
    d.line(P(pts), fill=rgba(p["acc"]), width=s(4), joint="curve")

def grid(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for x in range(0, w, 16): d.line(P([(x, 0), (x, h)]), fill=rgba(p["acc"], 40), width=s(1))
    for y in range(0, h, 16): d.line(P([(0, y), (w, y)]), fill=rgba(p["acc"], 40), width=s(1))
    rnd = R(p)
    for _ in range(10):   # lit cells only in the open space below the controls
        x, y = rnd.randrange(0, w // 16) * 16, rnd.randrange(int(max(0, cy - r)) // 16, int(cy + r) // 16 + 1) * 16
        d.rectangle((s(x), s(y), s(x + 16), s(y + 16)), fill=rgba(p["acc"], rnd.randint(80, 200)))

def tape(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    bw, bh = min(w * 0.8, r * 3.6), r * 2.1
    d.rounded_rectangle((s(cx - bw / 2), s(cy - bh / 2), s(cx + bw / 2), s(cy + bh / 2)), s(8), fill=rgba(darken(p["col"], 0.55)))
    d.rectangle((s(cx - bw * 0.4), s(cy - bh * 0.38), s(cx + bw * 0.4), s(cy + bh * 0.05)), fill=rgba(p["acc"]))
    for sx in (-1, 1):
        circ(d, cx + sx * bw * 0.22, cy - bh * 0.16, bh * 0.14, fill=rgba(lighten(p["col"], 0.4)))
        circ(d, cx + sx * bw * 0.22, cy - bh * 0.16, bh * 0.06, fill=rgba(darken(p["col"], 0.55)))
    d.polygon(P([(cx - bw * 0.3, cy + bh / 2), (cx - bw * 0.22, cy + bh * 0.22), (cx + bw * 0.22, cy + bh * 0.22), (cx + bw * 0.3, cy + bh / 2)]), fill=rgba(darken(p["col"], 0.35)))

def clouds(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    grad(body, lighten(p["col"], 0.15), darken(p["col"], 0.12))
    for k in range(5):
        x, y, sc = rnd.uniform(0, w), cy - r + k * r * 0.5, rnd.uniform(0.6, 1.1)
        def cl(dd, x=x, y=y, sc=sc):
            for dx, dy, rr in ((-30, 6, 18), (-10, -6, 24), (16, 0, 20), (34, 8, 14)):
                dd.ellipse((s(x + dx * sc - rr * sc), s(y + dy * sc - rr * sc), s(x + dx * sc + rr * sc), s(y + dy * sc + rr * sc)), fill=rgba((255, 255, 255), 150))
        blurred(L, cl, 3)

def planet(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    for _ in range(50):
        circ(d, rnd.uniform(4, w - 4), rnd.uniform(4, h - 4), rnd.choice([0.5, 0.8, 1.2]), fill=rgba(p["ink"], rnd.randint(60, 180)))
    blurred(L, lambda dd: dd.ellipse((s(cx - r * 1.1), s(cy - r * 1.1), s(cx + r * 1.1), s(cy + r * 1.1)), fill=rgba(p["acc"], 90)), 10)
    circ(d, cx, cy, r * 0.8, fill=rgba(p["acc"]))
    d.pieslice((s(cx - r * 0.8), s(cy - r * 0.8), s(cx + r * 0.8), s(cy + r * 0.8)), 20, 200, fill=rgba(darken(p["acc"], 0.35)))
    d.ellipse((s(cx - r * 1.5), s(cy - r * 0.3), s(cx + r * 1.5), s(cy + r * 0.3)), outline=rgba(p["ink"], 220), width=s(3))

def wing(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for sx in (-1, 1):
        for k in range(6):
            ln = r * (1.6 - k * 0.18)
            a = math.radians(-20 - k * 14)
            d.ellipse((s(cx + sx * 8 - (ln if sx < 0 else 0)), s(cy - 7 + k * 6), s(cx + sx * 8 + (ln if sx > 0 else 0)), s(cy + 7 + k * 6)), fill=rgba(mix(p["acc"], p["col"], k * 0.12)))
    circ(d, cx, cy + 10, 7, fill=rgba(p["ink"]))

def moons2(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    n = 5; rr = min(r * 0.45, (w - 40) / (n * 2.6))
    for k in range(n):
        x = cx + (k - (n - 1) / 2) * rr * 2.6
        circ(d, x, cy, rr, fill=rgba(p["acc"]))
        off = (k - (n - 1) / 2) / ((n - 1) / 2) * rr * 1.6
        if k != n // 2: circ(d, x + off, cy, rr * 0.95, fill=rgba(p["col"]))

def pipes(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    n = 9; pw = (w - 60) / n
    for k in range(n):
        x = 30 + k * pw; ln = r * (2.2 - abs(k - n // 2) * 0.35)
        y1 = cy + r * 1.1
        d.rectangle((s(x + 3), s(y1 - ln), s(x + pw - 3), s(y1)), fill=rgba(mix(p["acc"], (255, 255, 255), 0.2)))
        d.rectangle((s(x + 3), s(y1 - ln), s(x + 6), s(y1)), fill=rgba((255, 255, 255), 120))
        d.polygon(P([(x + 3, y1 - ln * 0.3), (x + pw / 2, y1 - ln * 0.36), (x + pw - 3, y1 - ln * 0.3)]), fill=rgba(darken(p["col"], 0.5)))

def pixels(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    art = ["..XXXX..", ".XXXXXX.", "XX.XX.XX", "XXXXXXXX", "..X..X..", ".X.XX.X.", "X.X..X.X"]
    px = r * 0.28
    for j, row in enumerate(art):
        for i, ch in enumerate(row):
            if ch == "X":
                x, y = cx - 4 * px + i * px, cy - 3.5 * px + j * px
                d.rectangle((s(x), s(y), s(x + px - 1), s(y + px - 1)), fill=rgba(p["acc"]))

def record(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    circ(d, cx, cy, r * 1.2, fill=rgba((18, 18, 20)))
    for k in range(4, 12): circ(d, cx, cy, r * 0.1 * k, outline=rgba((60, 60, 64)), width=0.7)
    circ(d, cx, cy, r * 0.38, fill=rgba(p["acc"])); circ(d, cx, cy, r * 0.05, fill=rgba(p["col"]))

def particles(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p); rnd = R(p)
    for _ in range(140):
        a = rnd.uniform(0, 2 * math.pi); rr = rnd.uniform(0, r * 1.8) ** 1.0
        x, y = cx + math.cos(a) * rr * 1.3, cy + math.sin(a) * rr * 0.9
        sz = rnd.uniform(0.6, 3.0)
        circ(d, x, y, sz, fill=rgba(p["acc"] if rnd.random() < 0.4 else p["ink"], rnd.randint(90, 230)))

def keys(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    n = 10; kw = (w - 40) / n; y0, y1 = cy - r * 0.9, cy + r * 1.0
    for k in range(n): d.rectangle((s(20 + k * kw + 1), s(y0), s(20 + (k + 1) * kw - 1), s(y1)), fill=rgba((240, 238, 230)))
    for k in range(n - 1):
        if k % 7 in (2, 6): continue
        x = 20 + (k + 1) * kw
        d.rectangle((s(x - kw * 0.3), s(y0), s(x + kw * 0.3), s(y0 + (y1 - y0) * 0.6)), fill=rgba((20, 20, 22)))

def vu2(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    bw, bh = min(w - 50, r * 3.4), r * 1.9
    d.rounded_rectangle((s(cx - bw / 2), s(cy - bh / 2), s(cx + bw / 2), s(cy + bh / 2)), s(6), fill=rgba((236, 222, 176)), outline=rgba((40, 40, 40)), width=s(2))
    for k in range(11):
        a = math.radians(-50 + k * 10)
        x0, y0 = cx + math.sin(a) * bh * 0.75, cy + bh * 0.4 - math.cos(a) * bh * 0.75
        x1, y1 = cx + math.sin(a) * bh * 0.62, cy + bh * 0.4 - math.cos(a) * bh * 0.62
        d.line(P([(x0, y0), (x1, y1)]), fill=rgba((200, 40, 30) if k > 7 else (30, 30, 30)), width=s(1.6))
    d.line(P([(cx, cy + bh * 0.4), (cx + math.sin(-0.4) * bh * 0.7, cy + bh * 0.4 - math.cos(-0.4) * bh * 0.7)]), fill=rgba((20, 20, 20)), width=s(1.6))

def lace(body, L, p):
    w, h = p["size"]; d = ImageDraw.Draw(L); cx, cy, r = E(p)
    for k in range(24):
        a = k * math.pi / 12
        circ(d, cx + math.cos(a) * r, cy + math.sin(a) * r, r * 0.22, outline=rgba(p["ink"], 200), width=1.2)
    for k in range(12):
        a = k * math.pi / 6
        circ(d, cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55, r * 0.18, outline=rgba(p["acc"], 230), width=1.2)
    circ(d, cx, cy, r * 0.3, outline=rgba(p["ink"]), width=2)

MOTIF2 = {k: v for k, v in dict(
    pines=pines, bolt=bolt, rings=rings, chevron=chevron, plaid=plaid, stripes=stripes, peaks=peaks, halfhorse=horseshoe,
    crescent=crescent, split=split, reels=reels2, citrus=citrus, spots=spots, rays=rays, waves=waves, crown=crown, coil=coil,
    scales=scales, grin=grin, ghost=ghost, petals=petals, laurel=laurel, dots=dots, enso=enso, hex=hex_, brush=brush, bird=bird,
    orbit=orbit, grille=grille, target=target, feather=feather, strata=strata2, gears=gears, sun=sun, hoof=hoof,
    monolith=monolith, stars=stars, drip=drip, eye=eye, pentacle=pentacle, prism=prism, ripples2=ripples2,
    wood_grille=wood_grille, flame2=flame2, larva=larva, lanes2=lanes2, spiral=spiral, grid=grid, tape=tape, clouds=clouds,
    planet=planet, wing=wing, moons2=moons2, pipes=pipes, pixels=pixels, record=record, particles=particles, keys=keys,
    vu2=vu2, lace=lace).items()}
