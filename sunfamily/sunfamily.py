#!/usr/bin/env python3
"""sunfamily.py -- the shared look of the user's MPC plugin family, taken from the Solid-Sun Amplifier: black levant
tolex, brushed-aluminium rails, a warm white enamel faceplate, the four retro stripes (red,
orange, mustard, teal), a striped emblem disc with an italic wordmark, black knurled knobs with chrome caps, jewel
lamps and bat switches, and black-glass displays in chrome bezels.
Every function draws at scale S (pixels per plugin pixel) and returns or paints PIL images; nothing here saves files.
All artwork is original."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

GF = "/usr/share/fonts/truetype/google-fonts/"
DJ = "/usr/share/fonts/truetype/dejavu/"
TITILLIUM = "/root/mpc-vst-plugins/tools/html_art/fonts/TitilliumWeb-Bold.ttf"
S = 2
INK = (34, 30, 28)
VAL_INK = "2a2420"
PLATE_COL = (238, 233, 222)
STRIPES = [(214, 58, 34), (238, 128, 32), (244, 186, 48), (70, 150, 150)]     # red, orange, mustard, teal
AMBER, AMBER_DIM, AMBER_HI = (255, 162, 46), (192, 118, 28), (255, 210, 122)

def s(v): return int(round(v * S))
def font(path, px): return ImageFont.truetype(path, max(1, int(px * S)))
LOGO = lambda px: font(GF + "Poppins-BoldItalic.ttf", px)
BOLD = lambda px: font(GF + "Poppins-Bold.ttf", px)
LAB = lambda px: font(TITILLIUM, px)

def to_img(a): return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def noise(w, h, scales=((4, 1.0), (16, 0.6), (64, 0.4)), seed=1):
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    for sc, amp in scales:
        sw, sh = max(2, w // sc), max(2, h // sc)
        n = Image.fromarray((rng.random((sh, sw)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += (np.asarray(n, np.float32) / 255 - 0.5) * amp
    return out

def smooth1d(v, k):
    k = max(1, int(k)); ker = np.ones(k) / k
    return np.convolve(v, ker, mode="same")

def brushed(w, h, hi, lo, seed=1, streak=8.0, sheen=0.8, grain=2.0):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (x / w) * 0.62 + (y / h) * 0.38
    base = np.array(hi, np.float32)[None, None, :] * (1 - u[..., None]) + np.array(lo, np.float32)[None, None, :] * u[..., None]
    d = (x / w) * 0.75 - (y / h) * 0.25
    band = 0.55 * np.exp(-((d - 0.18) / 0.10) ** 2) + 0.35 * np.exp(-((d - 0.52) / 0.06) ** 2) - 0.25 * np.exp(-((d - 0.78) / 0.12) ** 2)
    cols = max(4, w // 160)
    rows = rng.standard_normal((h, cols)).astype(np.float32)
    rows = np.stack([smooth1d(rows[:, c], 2) for c in range(cols)], 1)
    xs = np.linspace(0, cols - 1, w); i0 = np.floor(xs).astype(int); i1 = np.minimum(i0 + 1, cols - 1); f = (xs - i0)[None, :]
    st = rows[:, i0] * (1 - f) + rows[:, i1] * f
    fine = rng.standard_normal((h, w)).astype(np.float32)
    return to_img(base + (band * 38.0 * sheen)[..., None] + (st * streak)[..., None] + (fine * grain)[..., None])

# ------------------------------------------------------------------ materials
def tolex(w, h, seed=3):
    peb = noise(w, h, ((2, 1.0), (5, 0.8)), seed)
    lev = noise(w, h, ((10, 0.8), (40, 0.5)), seed + 1)
    y = np.mgrid[0:h, 0:w][0].astype(np.float32)
    lum = 20 + 15 * peb + 6 * lev + 10 * (1 - y / h)
    return to_img(np.stack([lum, lum, lum * 1.02], -1))

def white_plate(w, h, seed=11):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    light = 1.0 - 0.07 * (x / w) - 0.06 * (y / h)
    vig = 1 - 0.10 * (np.abs(x / w - 0.5) * 2) ** 4 - 0.10 * (np.abs(y / h - 0.5) * 2) ** 4
    grain = noise(w, h, ((2, 1.0), (30, 0.6), (140, 0.5)), seed) * 0.035
    return to_img(np.array(PLATE_COL, np.float32)[None, None, :] * (light * vig + grain)[..., None])

def chrome(w, h, vertical=True, seed=0):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (y / max(1, h - 1)) if vertical else (x / max(1, w - 1))
    lum = np.where(t < 0.45, 235 - 70 * t / 0.45, 70 + 150 * np.maximum((t - 0.45) / 0.55, 0) ** 1.4)
    lum += noise(w, h, ((3, 1.0),), seed) * 6
    return to_img(np.stack([lum, lum + 2, lum + 6], -1))

def room(w, h):
    n = noise(w, h, ((6, 1.0), (30, 0.7), (120, 0.6)), 77)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    glow = np.exp(-(((x / w - 0.5) / 0.55) ** 2 + ((y / h - 0.3) / 0.7) ** 2))
    lum = 10 + 9 * n + 14 * glow
    return to_img(np.stack([lum * 0.95, lum * 0.97, lum * 1.05], -1))

# ------------------------------------------------------------------ cabinet
def cabinet(W, H, box, plate, rails_on=True, round_=22, plate_round=7, seed=3, caps=False):
    """the whole cabinet at scale S: room, black tolex box (box), aluminium rails above/below the plate, a silver frame
    and the white plate (plate); chrome corner caps only with caps=True (the family dropped them). Returns an RGBA image W*S x H*S."""
    Wz, Hz = s(W), s(H)
    img = room(Wz, Hz).convert("RGBA")
    b = tuple(s(v) for v in box)
    sh = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(sh).rounded_rectangle((b[0] + s(6), b[1] + s(12), b[2] + s(6), b[3] + s(10)), s(round_), fill=230)
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(10))))
    m = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(m).rounded_rectangle(b, s(round_), fill=255)
    img.paste(tolex(Wz, Hz, seed), (0, 0), m)
    if rails_on:
        for ya, yb in ((box[1] + 4, plate[1] - 10), (plate[3] + 10, box[3] - 4)):
            if yb - ya < 4: continue
            r = brushed(s(box[2] - box[0]), s(yb - ya), (214, 218, 224), (120, 126, 134), seed=ya, streak=8, sheen=0.8, grain=2)
            img.paste(r, (b[0], s(ya)))
            d = ImageDraw.Draw(img)
            d.line((b[0], s(ya), b[2], s(ya)), fill=(250, 250, 252), width=s(1))
            d.line((b[0], s(yb), b[2], s(yb)), fill=(40, 42, 46), width=s(1))
    paint_plate(img, plate, plate_round)
    if caps: corner_caps(img, box)
    return img

def paint_plate(img, plate, r=7, seed=11):
    p = tuple(s(v) for v in plate)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((p[0] - s(5), p[1] - s(5), p[2] + s(5), p[3] + s(5)), s(r + 3), fill=(170, 174, 180), outline=(60, 62, 66), width=s(1))
    fm = Image.new("L", img.size, 0); ImageDraw.Draw(fm).rounded_rectangle(p, s(r), fill=255)
    img.paste(white_plate(img.size[0], img.size[1], seed), (0, 0), fm)
    inner = Image.new("L", img.size, 0); ImageDraw.Draw(inner).rounded_rectangle(p, s(r), outline=255, width=s(5))
    img.paste((90, 84, 76), (0, 0), inner.filter(ImageFilter.GaussianBlur(s(4))))

def corner_caps(img, box, size=58):
    x0, y0, x1, y1 = [s(v) for v in box]
    c = s(size)
    for cx, cy, fx, fy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        bx0 = cx if fx > 0 else cx - c; by0 = cy if fy > 0 else cy - c
        m = Image.new("L", (c, c), 0); md = ImageDraw.Draw(m)
        md.rounded_rectangle((0, 0, c * 2, c * 2), s(22), fill=255)
        md.ellipse((c * 0.62, c * 0.62, c * 1.9, c * 1.9), fill=0)
        if fx < 0: m = m.transpose(Image.FLIP_LEFT_RIGHT)
        if fy < 0: m = m.transpose(Image.FLIP_TOP_BOTTOM)
        sh = Image.new("L", img.size, 0); sh.paste(m, (bx0 + s(3), by0 + s(5)))
        img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(4))))
        img.paste(chrome(c, c, True, seed=bx0 + by0), (bx0, by0), m)
        img.paste((60, 62, 66), (bx0, by0), m.filter(ImageFilter.FIND_EDGES))
        d = ImageDraw.Draw(img)
        for rx, ry in ((0.28, 0.55), (0.55, 0.28)):
            px = bx0 + (rx if fx > 0 else 1 - rx) * c; py = by0 + (ry if fy > 0 else 1 - ry) * c
            r = s(4.5)
            d.ellipse((px - r, py - r, px + r, py + r), fill=(180, 184, 190), outline=(50, 52, 56), width=s(1))
            d.ellipse((px - r * 0.5, py - r * 0.7, px, py - r * 0.1), fill=(250, 250, 252))

def stripes(img, x0, x1, y, gap=5, h=3, slant=0):
    d = ImageDraw.Draw(img)
    for k, col in enumerate(STRIPES):
        yy = y + k * gap
        d.polygon([(s(x0 + slant), s(yy)), (s(x1 + slant), s(yy)), (s(x1), s(yy + h)), (s(x0), s(yy + h))], fill=col + (255,))

def vstripes(img, x, y0, y1, gap=5, w=3):
    d = ImageDraw.Draw(img)
    for k, col in enumerate(STRIPES):
        d.rectangle((s(x + k * gap), s(y0), s(x + k * gap + w), s(y1)), fill=col + (255,))

# ------------------------------------------------------------------ badging
def emblem(img, cx, cy, r, variant="sun", plate=PLATE_COL):
    """the family's striped disc: 'sun' = the sunset (Solid-Sun), 'flame' = a flame cut out of the disc (Bon-Fire),
    'blade' = a diagonal cleaver cut (Beheader), 'stomp' = four stripes through a footswitch ring (Z Stomp)"""
    cx, cy, r = s(cx), s(cy), s(r)
    disc = Image.new("L", img.size, 0); ImageDraw.Draw(disc).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    band = (2 * r) / 7
    cols = [(244, 186, 48), (244, 186, 48), (238, 128, 32), (238, 128, 32), (214, 58, 34), (214, 58, 34), (120, 30, 24)]
    for k, col in enumerate(cols):
        ld.rectangle((cx - r, cy - r + k * band, cx + r, cy - r + (k + 1) * band), fill=col + (255,))
    if variant == "sun":
        for k in range(3, 7):
            yy = cy - r + k * band - s(1.5)
            ld.rectangle((cx - r, yy, cx + r, yy + s(1.2 + 0.9 * (k - 3))), fill=plate + (255,))
    elif variant == "flame":   # a three-tongued flame in plate colour rising from the bottom
        pts = []
        for i in range(61):
            t = i / 60.0
            x = cx - r * 0.55 + t * r * 1.1
            tip = 0.35 + 0.55 * abs(math.sin(t * math.pi * 1.5)) ** 1.6
            y = cy + r * 0.95 - r * 1.55 * tip * math.sin(t * math.pi) ** 0.6
            pts.append((x, y))
        pts += [(cx + r * 0.55, cy + r * 1.1), (cx - r * 0.55, cy + r * 1.1)]
        ld.polygon(pts, fill=plate + (255,))
        inner = [(cx + (x - cx) * 0.5, cy + r * 0.95 - (cy + r * 0.95 - y) * 0.55) for x, y in pts[:-2]] + [(cx + r * 0.3, cy + r * 1.1), (cx - r * 0.3, cy + r * 1.1)]
        ld.polygon(inner, fill=(214, 58, 34, 255))
    elif variant == "blade":
        ld.polygon([(cx - r * 1.1, cy + r * 0.2), (cx + r * 1.1, cy - r * 0.45), (cx + r * 1.1, cy - r * 0.25), (cx - r * 1.1, cy + r * 0.42)], fill=plate + (255,))
        for k in range(4, 7):
            yy = cy - r + k * band - s(1.5)
            ld.rectangle((cx - r, yy, cx + r, yy + s(1.0 + 0.8 * (k - 4))), fill=plate + (255,))
    elif variant == "stomp":
        ld.ellipse((cx - r * 0.52, cy - r * 0.52, cx + r * 0.52, cy + r * 0.52), fill=plate + (255,))
        ld.ellipse((cx - r * 0.36, cy - r * 0.36, cx + r * 0.36, cy + r * 0.36), fill=INK + (255,))
        ld.ellipse((cx - r * 0.2, cy - r * 0.26, cx + r * 0.06, cy - r * 0.04), fill=(200, 200, 200, 255))
    img.paste(lay, (0, 0), Image.composite(lay.split()[3], Image.new("L", img.size, 0), disc))
    ImageDraw.Draw(img).ellipse((cx - r, cy - r, cx + r, cy + r), outline=INK + (255,), width=s(2.5))

def wordmark(img, x, y, name, sub, px=42, sub_px=16, ink=INK):
    """italic wordmark with a soft shadow and a spaced subtitle under it; returns the wordmark's right edge (plugin px)"""
    d = ImageDraw.Draw(img)
    f = LOGO(px)
    d.text((s(x) + s(2), s(y) + s(2)), name, font=f, fill=(0, 0, 0, 60), anchor="lm")
    d.text((s(x), s(y)), name, font=f, fill=ink + (255,), anchor="lm")
    bb = d.textbbox((s(x), s(y)), name, font=f, anchor="lm")
    if sub:
        d.text((s(x) + s(4), s(y) + s(px * 0.66 + 10)), " ".join(sub.upper()).replace("   ", "  ·  "), font=LAB(sub_px), fill=ink + (255,), anchor="lm")
    return bb[2] / S

def silk(img, xy, text, px=16, fill=INK, anchor="mm", f=None):
    ImageDraw.Draw(img).text((s(xy[0]), s(xy[1])), text, font=f or LAB(px), fill=fill + (255,), anchor=anchor)

def lcd(img, box, r=6):
    """black glass in a chrome bezel; readouts glow on top"""
    x0, y0, x1, y1 = [s(v) for v in box]
    sh = Image.new("L", img.size, 0); ImageDraw.Draw(sh).rounded_rectangle((x0 - s(8), y0 - s(4), x1 + s(10), y1 + s(12)), s(10), fill=150)
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(5))))
    bz = Image.new("L", (x1 - x0 + s(16), y1 - y0 + s(16)), 0)
    ImageDraw.Draw(bz).rounded_rectangle((0, 0, bz.size[0] - 1, bz.size[1] - 1), s(r + 4), fill=255)
    img.paste(chrome(bz.size[0], bz.size[1], True, seed=x0), (x0 - s(8), y0 - s(8)), bz)
    w, h = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base = 1 - 0.5 * ((yy / h) * 0.7 + np.abs(xx / w - 0.5) * 0.6)
    glass = np.stack([22 * base + 4, 14 * base + 3, 8 * base + 2], -1)
    gm = Image.new("L", (w, h), 0); ImageDraw.Draw(gm).rounded_rectangle((0, 0, w - 1, h - 1), s(r), fill=255)
    img.paste(to_img(glass), (x0, y0), gm)
    hl = Image.new("L", img.size, 0); ImageDraw.Draw(hl).polygon([(x0, y0), (x0 + w * 0.42, y0), (x0 + w * 0.22, y1), (x0, y1)], fill=14)
    img.paste((255, 255, 255), (0, 0), hl)

def recess(img, box, r=8):
    """a dark recess with a silver lip (selector rows, lists)"""
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(tuple(s(v) for v in box), s(r), fill=(24, 24, 26, 255), outline=(150, 154, 160, 255), width=s(2))

def knob_scale(img, cx, cy, r, numbers=True, n=11, labels=None):
    d = ImageDraw.Draw(img)
    f = LAB(12 if r > 36 else 10)
    for k in range(n):
        a = math.radians(-135 + 270 * k / (n - 1) - 90)
        r0, r1 = s(r + 5), s(r + (11 if (k % 5 == 0 or n != 11) else 7))
        d.line((s(cx) + r0 * math.cos(a), s(cy) + r0 * math.sin(a), s(cx) + r1 * math.cos(a), s(cy) + r1 * math.sin(a)), fill=INK + (255,), width=s(1.8))
        if numbers and n == 11 and (r > 36 or k % 5 == 0):
            rt = s(r + 20)
            d.text((s(cx) + rt * math.cos(a), s(cy) + rt * math.sin(a)), str(k), font=f, fill=INK + (230,), anchor="mm")
    for frac, t in (labels or []):
        a = math.radians(-135 + 270 * frac - 90)
        rt = s(r + 24)
        d.text((s(cx) + rt * math.cos(a), s(cy) + rt * math.sin(a)), t, font=LAB(12), fill=INK + (240,), anchor="mm")

def knob_shadow(img, cx, cy, r, alpha=120):
    sh = Image.new("L", img.size, 0)
    ImageDraw.Draw(sh).ellipse((s(cx - r + 3), s(cy - r + 7), s(cx + r + 6), s(cy + r + 12)), fill=alpha)
    img.paste((40, 34, 28), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(6))))

# ------------------------------------------------------------------ controls
def knob_strip(r, frames=64, pad=8, sweep=270.0):
    """black knurled knob with a polished chrome cap and a white pointer (the Solid-Sun knob); returns the strip image,
    one square frame of 2*(r+pad) per value"""
    size = 2 * (r + pad); z = 4; Z = size * z; c = Z / 2; R = r * z
    y, x = np.mgrid[0:Z, 0:Z].astype(np.float32) - c
    rr = np.sqrt(x * x + y * y); th = np.arctan2(y, x); LA = math.radians(-125)
    knurl = 0.5 + 0.5 * np.cos(th * 48)
    body = 22 + 20 * np.cos(th - LA) * (rr / R) + 12 * (knurl - 0.5)
    rc = R * 0.60
    ny = y / rc
    cap = np.where(ny < 0.05, 240 - 60 * (ny + 1) / 1.05, 80 + 140 * np.clip((ny - 0.05) / 0.95, 0, 1) ** 1.5)
    cap += 18 * np.cos(2 * (th - LA)) * np.clip(rr / rc, 0, 1)
    lum = np.where(rr < rc, cap, body)
    rgb = np.stack([lum, lum + 2, lum + 6], -1)
    alpha = np.clip((R - rr) / 1.2 + 0.5, 0, 1) * 255
    knob = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
    kd = ImageDraw.Draw(knob)
    kd.ellipse((c - rc, c - rc, c + rc, c + rc), outline=(30, 30, 34, 255), width=z)
    kd.ellipse((c - R + z, c - R + z, c + R - z, c + R - z), outline=(70, 72, 76, 255), width=z)
    out = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for f in range(frames):
        fr = knob.copy(); dd = ImageDraw.Draw(fr)
        a = math.radians(-sweep / 2 + sweep * f / (frames - 1) - 90)
        x1, y1 = c + R * 0.96 * math.cos(a), c + R * 0.96 * math.sin(a)
        x0, y0 = c + rc * 1.04 * math.cos(a), c + rc * 1.04 * math.sin(a)
        dd.line((x0, y0, x1, y1), fill=(248, 246, 240, 255), width=int(max(3.0, r * 0.1) * z))
        dd.line((c + rc * 0.25 * math.cos(a), c + rc * 0.25 * math.sin(a), c + rc * 0.9 * math.cos(a), c + rc * 0.9 * math.sin(a)), fill=(30, 30, 34, 200), width=int(2.0 * z))
        out.paste(fr.resize((size, size), Image.LANCZOS), (0, f * size))
    return out

def jewel_toggle(w, h, col, vertical=False):
    """a jewel lamp in a chrome bezel plus a chrome bat switch; on = lit, bat up. vertical: lamp above the bat."""
    res = {}
    for st in ("off", "on"):
        z = 4; Wz, Hz = w * z, h * z
        img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        on = st == "on"
        if vertical: jx, jy, sx, sy = Wz / 2, Hz * 0.2, Wz / 2, Hz * 0.66
        else: jx, jy, sx, sy = Wz * 0.28, Hz / 2, Wz * 0.72, Hz / 2
        jr = min(Wz, Hz) * (0.15 if vertical else 0.23)
        jr = min(jr, 14 * z)
        if on:
            gl = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(gl).ellipse((jx - jr * 1.9, jy - jr * 1.9, jx + jr * 1.9, jy + jr * 1.9), fill=150)
            img.paste(Image.new("RGBA", (Wz, Hz), col + (255,)), (0, 0), gl.filter(ImageFilter.GaussianBlur(6 * z)))
            d = ImageDraw.Draw(img)
        d.ellipse((jx - jr - 3 * z, jy - jr - 3 * z, jx + jr + 3 * z, jy + jr + 3 * z), fill=(196, 198, 204, 255), outline=(50, 52, 56, 255), width=z)
        jc = tuple(int(v * (1.0 if on else 0.3)) for v in col)
        d.ellipse((jx - jr, jy - jr, jx + jr, jy + jr), fill=jc + (255,))
        for k in range(6):
            a = math.radians(60 * k)
            d.line((jx, jy, jx + jr * math.cos(a), jy + jr * math.sin(a)), fill=tuple(min(255, int(v * 1.3) + 20) for v in jc) + (120,), width=z)
        d.ellipse((jx - jr * 0.5, jy - jr * 0.7, jx - jr * 0.05, jy - jr * 0.25), fill=(255, 255, 255, 170 if on else 70))
        nr = 11 * z
        d.ellipse((sx - nr, sy - nr, sx + nr, sy + nr), fill=(196, 198, 204, 255), outline=(50, 52, 56, 255), width=z)
        d.ellipse((sx - 6 * z, sy - 6 * z, sx + 6 * z, sy + 6 * z), fill=(70, 72, 76, 255))
        L_ = 20 * z
        ty = sy - L_ if on else sy + L_
        d.line((sx, sy, sx, ty), fill=(222, 224, 228, 255), width=7 * z)
        d.line((sx - 2 * z, sy, sx - 2 * z, ty), fill=(255, 255, 255, 200), width=2 * z)
        d.ellipse((sx - 5 * z, ty - 5 * z, sx + 5 * z, ty + 5 * z), fill=(240, 242, 246, 255), outline=(90, 92, 96, 255), width=z)
        res[st] = img.resize((w, h), Image.LANCZOS)
    return res

def seg(w, h, text=None, txt_px=15):
    """a selector segment: a dark slot with a silver lip; on = lit orange. Text optional (baked)."""
    res = {}
    for st in ("off", "on"):
        z = 4; img = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        d.rounded_rectangle((z, z, w * z - z, h * z - z), 6 * z, fill=(150, 154, 160, 255))
        if st == "on":
            g = Image.new("L", img.size, 0); ImageDraw.Draw(g).rounded_rectangle((3 * z, 3 * z, w * z - 3 * z, h * z - 3 * z), 5 * z, fill=220)
            img.paste((255, 140, 40, 255), (0, 0), g.filter(ImageFilter.GaussianBlur(2 * z)))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle((4 * z, 4 * z, w * z - 4 * z, h * z - 4 * z), 4 * z, fill=(150, 62, 14, 255), outline=(255, 170, 50, 255), width=2 * z)
        else:
            d.rounded_rectangle((3 * z, 3 * z, w * z - 3 * z, h * z - 3 * z), 5 * z, fill=(28, 28, 30, 255))
        if text:
            f = ImageFont.truetype(TITILLIUM, int(txt_px * z))
            d.text((w * z / 2, h * z / 2), text, font=f, fill=((255, 236, 210) if st == "on" else (200, 198, 190)) + (255,), anchor="mm")
        res[st] = img.resize((w, h), Image.LANCZOS)
    return res

def led(n, col=(225, 40, 24)):
    """a jewel LED: [off, on] square images n px"""
    out = []
    for on in (False, True):
        z = 4; Z = n * z; c = Z / 2
        img = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
        if on:
            g = Image.new("L", (Z, Z), 0); ImageDraw.Draw(g).ellipse((c - Z * 0.42, c - Z * 0.42, c + Z * 0.42, c + Z * 0.42), fill=200)
            img.paste(col + (255,), (0, 0), g.filter(ImageFilter.GaussianBlur(Z * 0.08)))
        d = ImageDraw.Draw(img)
        d.ellipse((c - Z * 0.26, c - Z * 0.26, c + Z * 0.26, c + Z * 0.26), fill=(196, 198, 204, 255), outline=(50, 52, 56, 255), width=z)
        d.ellipse((c - Z * 0.18, c - Z * 0.18, c + Z * 0.18, c + Z * 0.18), fill=(tuple(min(255, int(v * 1.1) + 30) for v in col) if on else tuple(int(v * 0.3) for v in col)) + (255,))
        d.ellipse((c - Z * 0.1, c - Z * 0.14, c - Z * 0.02, c - Z * 0.06), fill=(255, 255, 255, 180 if on else 60))
        out.append(img.resize((n, n), Image.LANCZOS))
    return out
