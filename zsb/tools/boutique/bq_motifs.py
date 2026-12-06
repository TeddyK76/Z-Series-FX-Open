"""bq_motifs.py -- the twenty illustrations, one per pedal (original drawings). Each takes the body (its painted base,
at Z x) and a transparent layer to draw on, both the enclosure's size."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from bq_art import Z, rgba, mix, lighten, darken, vgrad, glow, apply_noise, text

def s(v): return int(round(v * Z))
def blurred(layer, fn, blur):
    t = Image.new("RGBA", layer.size, (0, 0, 0, 0)); fn(ImageDraw.Draw(t)); layer.alpha_composite(t.filter(ImageFilter.GaussianBlur(s(blur))))
def paint_grad(body, top, bottom, y0=0, y1=None):
    w, h = body.size
    g = vgrad(w, h, top, bottom).convert("RGBA")
    body.paste(g, (0, 0))
def stars(d, w, h, y0, y1, n, col, seed):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, r = rnd.uniform(8, w - 8), rnd.uniform(y0, y1), rnd.choice([0.6, 0.8, 1.0, 1.4])
        d.ellipse((s(x - r), s(y - r), s(x + r), s(y + r)), fill=rgba(col, rnd.randint(110, 230)))

def aurora(body, L, p):
    w, h = p["size"]
    paint_grad(body, (12, 18, 50), (30, 44, 92))
    d = ImageDraw.Draw(L)
    stars(d, w, h, 10, 300, 70, (230, 240, 255), 3)
    for k, (col, y0, amp, ph) in enumerate([((90, 255, 180), 150, 34, 0.0), ((70, 220, 240), 190, 28, 1.4), ((170, 120, 255), 120, 22, 2.6)]):
        def band(dd, col=col, y0=y0, amp=amp, ph=ph):
            for x in range(0, w + 1, 2):
                yy = y0 + amp * math.sin(x / w * 2.6 * math.pi + ph) + 10 * math.sin(x / 23.0 + ph)
                hgt = 60 + 30 * math.sin(x / 41.0 + ph * 2)
                dd.line((s(x), s(yy - hgt), s(x), s(yy)), fill=rgba(col, 26), width=s(2))
                dd.line((s(x), s(yy - 8), s(x), s(yy)), fill=rgba(col, 90), width=s(2))
        blurred(L, band, 5)
    ridges = [((18, 26, 58), 330, 50, 7), ((10, 14, 36), 372, 38, 11)]
    for col, base, amp, seed in ridges:
        rnd = random.Random(seed); pts = [(0, h)]
        x = 0
        while x <= w:
            pts.append((x, base - rnd.uniform(0.2, 1.0) * amp)); x += rnd.uniform(18, 46)
        pts += [(w, base - 10), (w, h)]
        d.polygon([(s(a), s(b)) for a, b in pts], fill=rgba(col, 255))

def moth(body, L, p):
    w, h = p["size"]
    paint_grad(body, (78, 44, 94), (48, 26, 60))
    d = ImageDraw.Draw(L)
    cx, cy = 165, 372
    blurred(L, lambda dd: dd.ellipse((s(cx - 92), s(cy - 92), s(cx + 92), s(cy + 92)), fill=(255, 210, 160, 70)), 14)
    d.ellipse((s(cx - 64), s(cy - 64), s(cx + 64), s(cy + 64)), fill=(250, 222, 186, 255))
    for ox, oy, r in ((-22, -18, 11), (18, 14, 8), (-8, 26, 6), (28, -24, 5)):
        d.ellipse((s(cx + ox - r), s(cy + oy - r), s(cx + ox + r), s(cy + oy + r)), fill=(232, 198, 160, 255))
    # the moth: four wings, a body, antennae
    ink = (52, 24, 54, 255); spot = rgba(p["acc"])
    for sx in (-1, 1):
        up = [(cx, cy - 10)] + [(cx + sx * (12 + 80 * math.sin(t * math.pi / 2) ** 0.9), cy - 10 - 52 * math.sin(t * math.pi) + 14 * t) for t in np.linspace(0.05, 1.0, 16)] + [(cx + sx * 70, cy + 6)]
        d.polygon([(s(a), s(b)) for a, b in up], fill=ink)
        lo = [(cx, cy + 2)] + [(cx + sx * (10 + 56 * math.sin(t * math.pi / 2)), cy + 4 + 46 * math.sin(t * math.pi * 0.9)) for t in np.linspace(0.05, 1.0, 12)] + [(cx + sx * 8, cy + 40)]
        d.polygon([(s(a), s(b)) for a, b in lo], fill=ink)
        ex, ey = cx + sx * 46, cy - 18
        d.ellipse((s(ex - 11), s(ey - 11), s(ex + 11), s(ey + 11)), fill=spot)
        d.ellipse((s(ex - 5), s(ey - 5), s(ex + 5), s(ey + 5)), fill=ink)
        d.line((s(cx + sx * 3), s(cy - 30), s(cx + sx * 20), s(cy - 58)), fill=ink, width=s(2))
        d.ellipse((s(cx + sx * 20 - 3), s(cy - 61), s(cx + sx * 20 + 3), s(cy - 55)), fill=ink)
    d.ellipse((s(cx - 7), s(cy - 34), s(cx + 7), s(cy + 34)), fill=(70, 34, 70, 255))
    rnd = random.Random(5)
    for k in range(26):   # dust trail
        a = k / 26.0; x = 40 + a * 120 + 10 * math.sin(a * 9); y = 300 - a * 20 + 14 * math.sin(a * 6)
        r = rnd.uniform(0.8, 1.8); d.ellipse((s(x - r), s(y - r), s(x + r), s(y + r)), fill=rgba(p["acc"], 160))

def disc(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    cx, cy, R = 165, 330, 98
    for k in range(40):   # iridescent rings
        r = R - k * 1.8
        hue = (k * 37) % 360
        col = tuple(int(150 + 60 * math.sin(math.radians(hue + o))) for o in (0, 120, 240))
        d.ellipse((s(cx - r), s(cy - r), s(cx + r), s(cy + r)), outline=rgba(col, 110), width=s(1.6))
    d.ellipse((s(cx - R), s(cy - R), s(cx + R), s(cy + R)), outline=(200, 205, 210, 255), width=s(2))
    d.ellipse((s(cx - 26), s(cy - 26), s(cx + 26), s(cy + 26)), fill=(40, 42, 46, 255), outline=(150, 154, 160, 255), width=s(2))
    d.ellipse((s(cx - 9), s(cy - 9), s(cx + 9), s(cy + 9)), fill=rgba(p["col"]))
    # the skip: a cut through the disc and displaced slices
    acc = rgba(p["acc"])
    for k, (y, dx, hh) in enumerate([(262, 18, 7), (300, -26, 4), (338, 34, 10), (372, -14, 5), (402, 22, 3)]):
        band = L.crop((0, s(y), s(w), s(y + hh)))
        L.paste((0, 0, 0, 0), (0, s(y), s(w), s(y + hh)))
        L.alpha_composite(band, (int(s(dx)) if dx > 0 else 0, s(y)), (0 if dx > 0 else int(s(-dx)), 0))
        d.line((s(cx - R - 20 + dx), s(y + hh), s(cx - R + 30 + dx), s(y + hh)), fill=acc, width=s(2))
    d.line([(s(a), s(b)) for a, b in [(96, 250), (128, 292), (150, 284), (182, 336), (204, 330), (238, 398)]], fill=acc, width=s(2.4))

def voltaic(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L); acc = p["acc"]
    for k, x in enumerate([55, 147, 239, 331, 423, 515, 607]):
        d.rounded_rectangle((s(x - 42), s(30), s(x + 42), s(282)), s(10), outline=rgba(lighten(p["col"], 0.25), 255), width=s(1.5),
                            fill=rgba(darken(p["col"], 0.18) if k in (0, 5, 6) else darken(p["col"], 0.08), 255))
    # waveforms either side of the name
    y = 318
    sq = []
    for i in range(9): x0 = 30 + i * 14; sq += [(x0, y - 9), (x0 + 7, y - 9), (x0 + 7, y + 9), (x0 + 14, y + 9)]
    d.line([(s(a), s(b)) for a, b in sq], fill=rgba(acc, 220), width=s(2))
    sw = []
    for i in range(7): x0 = 506 + i * 18; sw += [(x0, y + 9), (x0 + 18, y - 9), (x0 + 18, y + 9)]
    d.line([(s(a), s(b)) for a, b in sw], fill=rgba(acc, 220), width=s(2))
    bolt = [(452, 300), (440, 318), (450, 318), (438, 338), (462, 312), (452, 312), (462, 300)]
    d.polygon([(s(a), s(b)) for a, b in bolt], fill=rgba(acc))

def storm(body, L, p):
    w, h = p["size"]
    paint_grad(body, (36, 18, 64), (60, 30, 86))
    d = ImageDraw.Draw(L)
    rnd = random.Random(11)
    for _ in range(90):   # rain
        x, y = rnd.uniform(0, w), rnd.uniform(0, h); d.line((s(x), s(y), s(x - 6), s(y + 16)), fill=(220, 200, 255, 40), width=s(1))
    for k in range(6):   # sea
        y0 = 360 + k * 26
        pts = [(x, y0 + 7 * math.sin(x / 22.0 + k * 1.7)) for x in range(0, w + 1, 4)]
        d.line([(s(a), s(b)) for a, b in pts], fill=rgba(lighten(p["col"], 0.25 + 0.05 * k), 150), width=s(2))
    bolt = [(372, 196), (322, 262), (346, 266), (296, 350), (364, 256), (340, 252), (390, 198)]
    blurred(L, lambda dd: dd.polygon([(s(a), s(b)) for a, b in bolt], fill=rgba(p["acc"], 255)), 9)
    d.polygon([(s(a), s(b)) for a, b in bolt], fill=(255, 236, 250, 255))

def jelly(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L); acc = p["acc"]
    for k in range(5):
        y0 = 330 + k * 22
        d.line([(s(x), s(y0 + 6 * math.sin(x / 18.0 + k))) for x in range(0, w + 1, 4)], fill=rgba(lighten(p["col"], 0.3), 160), width=s(2))
    cx, cy = 165, 268
    for k in range(7):   # tentacles
        x0 = cx - 36 + k * 12
        pts = [(x0 + 7 * math.sin(t / 9.0 + k), cy + 6 + t) for t in range(0, 92, 3)]
        d.line([(s(a), s(b)) for a, b in pts], fill=rgba(acc, 230), width=s(2.4))
    d.chord((s(cx - 48), s(cy - 46), s(cx + 48), s(cy + 26)), 180, 360, fill=rgba(acc, 255))
    d.chord((s(cx - 34), s(cy - 34), s(cx + 34), s(cy + 14)), 180, 360, fill=rgba(lighten(acc, 0.3), 255))
    for k in range(5): d.ellipse((s(cx - 40 + k * 20 - 3), s(cy - 13), s(cx - 40 + k * 20 + 3), s(cy - 7)), fill=(255, 255, 255, 200))
    rnd = random.Random(4)
    for _ in range(14):
        x, y, r = rnd.uniform(30, 300), rnd.uniform(220, 360), rnd.uniform(2, 6)
        d.ellipse((s(x - r), s(y - r), s(x + r), s(y + r)), outline=(255, 255, 255, 170), width=s(1.2))

def bokeh(body, L, p):
    w, h = p["size"]
    paint_grad(body, (246, 186, 122), (214, 120, 140))
    blurred(L, lambda dd: dd.ellipse((s(165 - 110), s(330 - 110), s(165 + 110), s(330 + 110)), fill=(255, 246, 220, 200)), 22)
    blurred(L, lambda dd: dd.ellipse((s(165 - 52), s(330 - 52), s(165 + 52), s(330 + 52)), fill=(255, 252, 240, 255)), 6)
    rnd = random.Random(9)
    def dots(dd):
        for _ in range(26):
            x, y, r = rnd.uniform(10, 320), rnd.uniform(220, 510), rnd.uniform(6, 26)
            dd.ellipse((s(x - r), s(y - r), s(x + r), s(y + r)), fill=(255, 240, 250, rnd.randint(40, 110)))
    blurred(L, dots, 2.5)
    blurred(L, lambda dd: dd.polygon([(s(0), s(250)), (s(110), s(220)), (s(0), s(420))], fill=(255, 160, 90, 90)), 18)

def flame(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    d.rounded_rectangle((s(40), s(150), s(190), s(355)), s(70), fill=rgba(darken(p["col"], 0.55)))
    d.rounded_rectangle((s(52), s(166), s(178), s(355)), s(60), fill=rgba(darken(p["col"], 0.75)))
    for k in range(4):   # bricks
        y = 296 + k * 15; d.line((s(52), s(y), s(178), s(y)), fill=rgba(darken(p["col"], 0.45)), width=s(1.5))
    cx, base = 115, 330
    def tear(dd, hgt, wid, col):
        pts = [(cx + wid * math.sin(t) * (1 - t / math.pi) ** 0.6 * (1 if t < math.pi else -1), base - hgt * (1 - math.cos(t / 2)) / 1.0) for t in np.linspace(0, math.pi, 30)]
        pts = [(cx + wid * math.sin(a) * (1 - a / math.pi * 0.85), base - hgt * a / math.pi) for a in np.linspace(0, math.pi, 30)]
        pts += [(cx - (x - cx), y) for x, y in reversed(pts)]
        dd.polygon([(s(a), s(b)) for a, b in pts], fill=col)
    blurred(L, lambda dd: tear(dd, 150, 52, (255, 150, 40, 200)), 10)
    tear(d, 140, 46, (232, 70, 30, 255)); tear(d, 104, 32, (255, 150, 40, 255)); tear(d, 64, 18, (255, 236, 150, 255))

def strata(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    rnd = random.Random(21)
    y = 288; k = 0
    while y < h:
        hh = rnd.uniform(14, 34); col = mix(p["col"], (130, 132, 136), rnd.uniform(0.0, 0.5))
        top = [(x, y + 5 * math.sin(x / rnd.uniform(20, 50) + k)) for x in range(0, w + 1, 6)]
        bot = [(x, y + hh + 5 * math.sin(x / 33.0 + k + 1)) for x in range(w, -1, -6)]
        d.polygon([(s(a), s(b)) for a, b in top + bot], fill=rgba(col)); y += hh * 0.8; k += 1
    acc = rgba(p["acc"])
    for _ in range(3):
        x = rnd.uniform(40, 290); pts = [(x, 290)]
        for _ in range(7): x += rnd.uniform(-16, 16); pts.append((x, pts[-1][1] + rnd.uniform(14, 26)))
        blurred(L, lambda dd, pts=pts: dd.line([(s(a), s(b)) for a, b in pts], fill=rgba(p["acc"], 200), width=s(4)), 3)
        d.line([(s(a), s(b)) for a, b in pts], fill=acc, width=s(1.6))
    d.rectangle((s(0), s(420), s(w), s(h)), fill=rgba(darken(p["col"], 0.3), 150))

def lanterns(body, L, p):
    w, h = p["size"]
    paint_grad(body, (22, 22, 64), (46, 40, 96))
    d = ImageDraw.Draw(L)
    stars(d, w, h, 10, 360, 50, (255, 240, 210), 8)
    for cx, cy, sc in ((90, 300, 1.0), (205, 270, 0.75), (262, 330, 0.6), (140, 236, 0.5)):
        ww, hh = 34 * sc, 48 * sc
        blurred(L, lambda dd, cx=cx, cy=cy, ww=ww, hh=hh: dd.ellipse((s(cx - ww * 1.4), s(cy - hh), s(cx + ww * 1.4), s(cy + hh)), fill=(255, 170, 70, 120)), 12 * sc)
        d.rounded_rectangle((s(cx - ww / 2), s(cy - hh / 2), s(cx + ww / 2), s(cy + hh / 2)), s(12 * sc), fill=(255, 196, 110, 255))
        for k in (-1, 0, 1): d.line((s(cx + k * ww / 4), s(cy - hh / 2 + 3), s(cx + k * ww / 4), s(cy + hh / 2 - 3)), fill=(220, 120, 50, 200), width=s(1))
        d.rectangle((s(cx - ww / 4), s(cy - hh / 2 - 4 * sc), s(cx + ww / 4), s(cy - hh / 2)), fill=(110, 50, 30, 255))
        d.rectangle((s(cx - ww / 4), s(cy + hh / 2), s(cx + ww / 4), s(cy + hh / 2 + 4 * sc)), fill=(110, 50, 30, 255))
    for k in range(3):
        y0 = 400 + k * 14
        d.line([(s(x), s(y0 + 3 * math.sin(x / 15.0 + k))) for x in range(0, w + 1, 4)], fill=(255, 200, 120, 60), width=s(1.5))

def tweed(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    for k in range(-h, w, 5):   # diagonal weave
        d.line((s(k), s(0), s(k + h), s(h)), fill=(150, 120, 80, 38), width=s(1.6))
        d.line((s(k + h), s(0), s(k), s(h)), fill=(255, 250, 230, 30), width=s(1))
    gx0, gy0, gx1, gy1 = 22, 160, 208, 360
    d.rounded_rectangle((s(gx0 - 5), s(gy0 - 5), s(gx1 + 5), s(gy1 + 5)), s(10), fill=(196, 160, 70, 255))
    d.rounded_rectangle((s(gx0), s(gy0), s(gx1), s(gy1)), s(7), fill=(70, 46, 30, 255))
    for k in range(-200, 220, 6):
        d.line((s(gx0 + k), s(gy0), s(gx0 + k + 200), s(gy0 + 200)), fill=(150, 120, 70, 70), width=s(1.2))
    L2 = L.crop((s(gx0), s(gy0), s(gx1), s(gy1)))
    m = Image.new("L", L2.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, L2.size[0] - 1, L2.size[1] - 1), s(7), fill=255)
    clean = Image.new("RGBA", L2.size, (70, 46, 30, 255)); cd = ImageDraw.Draw(clean)
    for k in range(-L2.size[1], L2.size[0], s(6)):
        cd.line((k, 0, k + L2.size[1], L2.size[1]), fill=(150, 120, 70, 90), width=s(1.2)); cd.line((k + L2.size[1], 0, k, L2.size[1]), fill=(40, 26, 16, 90), width=s(1.2))
    L.paste(clean, (s(gx0), s(gy0)), m)
    d.ellipse((s(176 - 7), s(46 - 7), s(176 + 7), s(46 + 7)), fill=(200, 40, 34, 255), outline=(150, 120, 60, 255), width=s(2))   # a jewel light

def neon(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    for x0, x1, t in ((18, 196, "DRIVE"), (236, 424, "DELAY"), (464, 622, "REVERB")):
        d.rounded_rectangle((s(x0), s(22), s(x1), s(214)), s(12), outline=rgba(lighten(p["col"], 0.3)), width=s(1.6), fill=rgba(darken(p["col"], 0.15)))
    arrow = [(150, 230), (476, 230), (476, 216), (520, 246), (476, 276), (476, 262), (150, 262)]
    pts = [(s(a), s(b)) for a, b in arrow]
    blurred(L, lambda dd: dd.line(pts + [pts[0]], fill=rgba(p["acc"], 255), width=s(8), joint="curve"), 7)
    d.line(pts + [pts[0]], fill=(255, 200, 190, 255), width=s(2.4), joint="curve")
    for k in range(13):
        x = 166 + k * 24; d.ellipse((s(x - 2.5), s(246 - 2.5), s(x + 2.5), s(246 + 2.5)), fill=(255, 236, 170, 255))

def reels(body, L, p):
    w, h = p["size"]
    base = body.copy()
    rng = np.random.default_rng(7)
    a = np.asarray(base).astype(np.float32)
    streak = rng.normal(0, 7, (1, a.shape[1])).astype(np.float32)
    streak = np.convolve(streak[0], np.ones(9) / 9, "same")[None, :]
    a[..., :3] += np.repeat(streak, a.shape[0], 0)[..., None]
    a[..., :3] += rng.normal(0, 3, a.shape[:2])[..., None]
    body.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))
    d = ImageDraw.Draw(L)
    for cx in (238, 322):
        cy, R = 192, 40
        d.ellipse((s(cx - R), s(cy - R), s(cx + R), s(cy + R)), fill=(36, 34, 30, 255), outline=(190, 186, 170, 255), width=s(2))
        d.ellipse((s(cx - R + 7), s(cy - R + 7), s(cx + R - 7), s(cy + R - 7)), fill=(70, 56, 44, 255))
        for k in range(3):
            a0 = k * 120 + 20
            d.pieslice((s(cx - 26), s(cy - 26), s(cx + 26), s(cy + 26)), a0, a0 + 60, fill=rgba(p["col"]))
        d.ellipse((s(cx - 9), s(cy - 9), s(cx + 9), s(cy + 9)), fill=(210, 206, 190, 255))
    d.line((s(238), s(232), s(280), s(244), s(322), s(232)), fill=(60, 46, 34, 255), width=s(3))

def sunrise(body, L, p):
    w, h = p["size"]
    paint_grad(body, (110, 170, 222), (180, 210, 236))
    d = ImageDraw.Draw(L)
    cx, cy = 165, 372
    for k in range(18):
        a0 = 180 + k * 10
        if k % 2 == 0: d.pieslice((s(cx - 200), s(cy - 200), s(cx + 200), s(cy + 200)), a0, a0 + 10, fill=(255, 236, 170, 90))
    blurred(L, lambda dd: dd.ellipse((s(cx - 70), s(cy - 70), s(cx + 70), s(cy + 70)), fill=(255, 220, 140, 200)), 10)
    d.ellipse((s(cx - 54), s(cy - 54), s(cx + 54), s(cy + 54)), fill=rgba(p["acc"]))
    d.rectangle((s(0), s(cy), s(w), s(h)), fill=(70, 120, 170, 255))
    for k, col in enumerate([(60, 104, 150), (44, 82, 124), (30, 60, 96)]):
        pts = [(x, cy + 8 + k * 24 + 10 * math.sin(x / (40.0 + k * 12) + k)) for x in range(0, w + 1, 6)] + [(w, h), (0, h)]
        d.polygon([(s(a), s(b)) for a, b in pts], fill=rgba(col))

def mask(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L); ink = (46, 34, 20, 255); acc = rgba(p["acc"])
    cx, cy = 300, 190
    d.rounded_rectangle((s(cx - 92), s(cy - 66), s(cx + 92), s(cy + 66)), s(40), fill=(244, 226, 170, 255), outline=ink, width=s(3))
    d.line((s(cx), s(cy - 66), s(cx), s(cy + 66)), fill=ink, width=s(3))
    for sx in (-1, 1):
        ex = cx + sx * 46
        d.ellipse((s(ex - 16), s(cy - 30), s(ex + 16), s(cy + 2)), fill=(255, 255, 255, 255), outline=ink, width=s(3))
        d.ellipse((s(ex - 6 + sx * 4), s(cy - 20), s(ex + 6 + sx * 4), s(cy - 8)), fill=ink)
        mouth = [(cx + sx * 8, cy + 30)] + [(cx + sx * (8 + 12 * k), cy + 30 + (8 if k % 2 else -4) * (1 if sx > 0 else -1)) for k in range(1, 6)]
        d.line([(s(a), s(b)) for a, b in mouth], fill=acc if sx > 0 else ink, width=s(3))
    for sx in (-1, 1):
        for k in range(3):
            x = cx + sx * (112 + k * 14); d.line((s(x), s(cy - 30 + k * 8), s(x + sx * 10), s(cy - 40 + k * 8)), fill=ink, width=s(2.4))

def moons(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    d.rectangle((s(w / 2), s(0), s(w), s(h)), fill=rgba(darken(p["col"], 0.18)))
    d.line((s(w / 2), s(18), s(w / 2), s(h - 18)), fill=rgba(p["ink"], 120), width=s(1.5))
    for cx, cy in ((235, 296), (425, 296)):
        blurred(L, lambda dd, cx=cx, cy=cy: dd.ellipse((s(cx - 30), s(cy - 30), s(cx + 30), s(cy + 30)), fill=(250, 236, 214, 120)), 8)
        d.ellipse((s(cx - 20), s(cy - 20), s(cx + 20), s(cy + 20)), fill=(250, 238, 222, 255))
        for k in range(4):
            y = 330 + k * 9; ww = 20 - k * 4
            d.line((s(cx - ww), s(y), s(cx + ww), s(y)), fill=(250, 238, 222, 170 - k * 35), width=s(2))
    for k in range(6):
        y0 = 360 + k * 9
        d.line([(s(x), s(y0 + 2.5 * math.sin(x / 11.0 + k))) for x in range(16, w - 16, 4)], fill=rgba(p["acc"], 90), width=s(1.3))

def pulsar(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    stars(d, w, h, 10, 510, 90, (200, 220, 255), 13)
    cx, cy = 165, 312
    for k in range(5):
        r = 22 + k * 18; d.ellipse((s(cx - r), s(cy - r * 0.42), s(cx + r), s(cy + r * 0.42)), outline=rgba(p["acc"], 150 - k * 24), width=s(1.5))
    beam = [(cx, cy), (cx - 26, cy - 150), (cx + 26, cy - 150)]
    beam2 = [(cx, cy), (cx - 26, cy + 150), (cx + 26, cy + 150)]
    blurred(L, lambda dd: (dd.polygon([(s(a), s(b)) for a, b in beam], fill=rgba(p["acc"], 120)), dd.polygon([(s(a), s(b)) for a, b in beam2], fill=rgba(p["acc"], 120))), 8)
    blurred(L, lambda dd: dd.ellipse((s(cx - 26), s(cy - 26), s(cx + 26), s(cy + 26)), fill=(150, 210, 255, 220)), 9)
    d.ellipse((s(cx - 9), s(cy - 9), s(cx + 9), s(cy + 9)), fill=(255, 255, 255, 255))

def ripples(body, L, p):
    w, h = p["size"]
    a = np.asarray(body).astype(np.float32)
    x = np.linspace(0, 1, a.shape[1])[None, :]
    sheen = (np.sin(x * 9.0) * 10 + np.sin(x * 23.0) * 4)
    a[..., :3] += sheen[..., None]
    body.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))
    d = ImageDraw.Draw(L); gold = rgba(p["acc"])
    d.rounded_rectangle((s(10), s(10), s(w - 10), s(h - 10)), s(12), outline=gold, width=s(1.6))
    d.rounded_rectangle((s(15), s(15), s(w - 15), s(h - 15)), s(9), outline=rgba(p["acc"], 140), width=s(1))
    cx, cy = 165, 336
    for k in range(9):
        r = 10 + k * 11
        d.ellipse((s(cx - r), s(cy - r * 0.55), s(cx + r), s(cy + r * 0.55)), outline=rgba(p["acc"], 230 - k * 22), width=s(1.6))
    d.ellipse((s(cx - 4), s(cy - 4), s(cx + 4), s(cy + 4)), fill=gold)

def vu(body, L, p):
    w, h = p["size"]
    n = np.asarray(Image.new("L", (body.size[0] // 6, body.size[1] // 6)).point(lambda v: 0)).astype(np.float32)
    rng = np.random.default_rng(31)
    blot = Image.fromarray(np.clip(rng.normal(128, 40, (body.size[1] // 9, body.size[0] // 9)), 0, 255).astype(np.uint8)).resize(body.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(s(2)))
    a = np.asarray(body).astype(np.float32); b = (np.asarray(blot).astype(np.float32) - 128) * 0.18
    a[..., :3] += b[..., None]
    body.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))
    d = ImageDraw.Draw(L)
    x0, y0, x1, y1 = 62, 268, 268, 404
    d.rounded_rectangle((s(x0 - 6), s(y0 - 6), s(x1 + 6), s(y1 + 6)), s(10), fill=(40, 44, 50, 255))
    d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(6), fill=(244, 230, 196, 255))
    cx, cy, R = 165, 404, 112
    for k in range(11):
        a = math.radians(-50 + k * 10)
        r0, r1 = R - 14, R - (4 if k % 2 == 0 else 8)
        col = (190, 40, 30, 255) if k >= 8 else (40, 30, 20, 255)
        d.line((s(cx + r0 * math.sin(a)), s(cy - r0 * math.cos(a)), s(cx + r1 * math.sin(a)), s(cy - r1 * math.cos(a))), fill=col, width=s(1.6))
    d.arc((s(cx - R + 6), s(cy - R + 6), s(cx + R - 6), s(cy + R - 6)), 270 - 50, 270 + 30, fill=(40, 30, 20, 255), width=s(1.5))
    d.arc((s(cx - R + 6), s(cy - R + 6), s(cx + R - 6), s(cy + R - 6)), 270 + 30, 270 + 50, fill=(190, 40, 30, 255), width=s(3))
    a = math.radians(-18)
    d.line((s(cx), s(cy - 8), s(cx + (R - 10) * math.sin(a)), s(cy - (R - 10) * math.cos(a))), fill=(30, 26, 22, 255), width=s(1.6))
    text(d, (165, 384), "VU", "label", 11, (40, 30, 20, 255))
    for k in range(6):
        y = 420 + k * 0; d.rounded_rectangle((s(70 + k * 33), s(424), s(90 + k * 33), s(428)), s(2), fill=(30, 34, 40, 200))

def lanes(body, L, p):
    w, h = p["size"]
    d = ImageDraw.Draw(L)
    cols = [(255, 208, 64), (255, 92, 170), (80, 210, 255), (120, 240, 120)]
    secs = [(216, 384), (390, 456), (470, 544), (556, 692)]
    for (x0, x1), col in zip(secs, cols):
        d.rounded_rectangle((s(x0), s(30), s(x1), s(272)), s(10), outline=rgba(col, 200), width=s(1.6), fill=rgba(darken(col, 0.86)))
    d.rounded_rectangle((s(16), s(30), s(208), s(272)), s(10), outline=(90, 94, 104, 255), width=s(1.6), fill=(22, 24, 30, 255))
    shapes = ["sine", "tri", "sqr", "ramp"]
    for k, (col, shp) in enumerate(zip(cols, shapes)):
        y0 = 300 + k * 24; pts = []
        for x in range(230, 684, 3):
            t = (x - 230) / 454.0 * (2 + k)
            v = {"sine": math.sin(t * 2 * math.pi), "tri": 1 - 4 * abs(t % 1 - 0.5), "sqr": 1 if t % 1 < 0.5 else -1, "ramp": 2 * (t % 1) - 1}[shp]
            pts.append((x, y0 - 8 * v))
        d.line([(s(a), s(b)) for a, b in pts], fill=rgba(col, 230), width=s(2))

MOTIF = {"aurora": aurora, "moth": moth, "disc": disc, "voltaic": voltaic, "storm": storm, "jelly": jelly, "bokeh": bokeh,
         "flame": flame, "strata": strata, "lanterns": lanterns, "tweed": tweed, "neon": neon, "reels": reels, "sunrise": sunrise,
         "mask": mask, "moons": moons, "pulsar": pulsar, "ripples": ripples, "vu": vu, "lanes": lanes}
