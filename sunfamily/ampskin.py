"""ampskin.py -- procedural amp-cabinet skin parts at 2x (HD). Mock-ups for Solid-Sun and Bon-Fire.
Everything is drawn here: tolex, grille cloth, metal, knobs, toggles, lamps, displays. No other maker's marks."""
import math, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

S = 2                                   # render scale: 1280x628 layout -> 2560x1256
W, H = 1280 * S, 628 * S
GF = "/usr/share/fonts/truetype/google-fonts/"
TW = "/root/mpc-vst-plugins/tools/html_art/fonts/"
FONTS = {"pop-b": GF + "Poppins-Bold.ttf", "pop-bi": GF + "Poppins-BoldItalic.ttf", "pop-m": GF + "Poppins-Medium.ttf",
         "pop-r": GF + "Poppins-Regular.ttf", "lora": GF + "Lora-Variable.ttf", "lora-i": GF + "Lora-Italic-Variable.ttf",
         "tw-b": TW + "TitilliumWeb-Bold.ttf", "tw-sb": TW + "TitilliumWeb-SemiBold.ttf", "tw": TW + "TitilliumWeb-Regular.ttf",
         "inter-b": "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"}
_fc = {}
def font(name, size, var=None):
    k = (name, size, var)
    if k not in _fc:
        f = ImageFont.truetype(FONTS[name], int(size * S))
        if var:
            try: f.set_variation_by_axes([var])
            except Exception: pass
        _fc[k] = f
    return _fc[k]

def c(h, a=255):
    h = h.lstrip("#"); return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
def P(v): return int(round(v * S))
def box(x0, y0, x1, y1): return (P(x0), P(y0), P(x1), P(y1))

rng = np.random.default_rng(7)
def noise(h, w, scale, seed=None):
    r = np.random.default_rng(seed) if seed is not None else rng
    sh, sw = max(2, int(h / scale) + 2), max(2, int(w / scale) + 2)
    n = r.standard_normal((sh, sw)).astype(np.float32)
    im = Image.fromarray(((n - n.min()) / (np.ptp(n) + 1e-9) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    a = np.asarray(im, np.float32) / 255.0
    return (a - a.mean()) / (a.std() + 1e-6)

def to_img(rgb, alpha=None):
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    im = Image.fromarray(rgb, "RGB").convert("RGBA")
    if alpha is not None: im.putalpha(Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8)))
    return im

def shade_from_height(hm, strength=1.0, light=(-0.6, -0.8)):
    gy, gx = np.gradient(hm)
    return (gx * light[0] + gy * light[1]) * strength

# ------------------------------------------------------------------ surfaces
def tolex(w, h, base, seed=1, grain=1.0, sheen=0.10):
    """pebbled vinyl: cells of raised grain lit from the top left"""
    b = np.array(c(base)[:3], np.float32)
    hm = noise(h, w, 2.2 * S, seed) * 0.55 + noise(h, w, 5 * S, seed + 1) * 0.45
    hm = np.tanh(hm * 1.6)
    sh = shade_from_height(hm, 0.9 * grain)
    fine = noise(h, w, 0.7 * S, seed + 2) * 0.05
    big = noise(h, w, 90 * S, seed + 3) * 0.05
    lum = 1.0 + sh * 0.55 + fine + big + hm * 0.05
    rgb = b[None, None, :] * lum[..., None]
    spec = np.clip(sh, 0, None) ** 2 * 255 * sheen
    rgb += spec[..., None]
    return to_img(rgb)

def tweed(w, h, seed=3):
    """lacquered diagonal twill: tan and brown threads, yellowed"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    p = 5.0 * S
    d1 = np.sin((x + y) / p * math.pi)                       # the diagonal
    weft = np.sin(y / (p * 0.5) * math.pi)
    th = noise(h, w, 1.2 * S, seed) * 0.35
    dark = (np.sin((x - y) / (p * 3.1) * math.pi) > 0.55).astype(np.float32) * 0.35   # brown thread rows
    lum = 0.82 + 0.13 * d1 * np.sign(weft) + th * 0.25 - dark * 0.5
    base = np.array([196, 160, 102], np.float32)
    rgb = base[None, None] * lum[..., None]
    rgb[..., 2] *= 0.86
    rgb *= (1 + noise(h, w, 60 * S, seed + 4)[..., None] * 0.05)
    return to_img(rgb)

def grille(w, h, c1, c2=None, stripe=None, seed=5, fleck=0.0, cones=(), period=3.2):
    """woven grille cloth; optional stripes; speakers seen through it (cones: (cx, cy, r) in px of this image)"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    p = period * S
    wx = np.sin(x / p * math.pi); wy = np.sin(y / p * math.pi)
    over = np.sign(np.sin(x / p * math.pi * 0.5 + 0.3) * np.sin(y / p * math.pi * 0.5 + 0.3))
    weave = np.where(over > 0, np.abs(wx), np.abs(wy))
    th = noise(h, w, 0.8 * S, seed) * 0.12
    col = np.array(c(c1)[:3], np.float32)[None, None].repeat(h, 0).repeat(w, 1)
    if stripe is not None and c2:
        sp, sw_ = stripe
        m = ((x % (sp * S)) < (sw_ * S)).astype(np.float32)[..., None]
        col = col * (1 - m) + np.array(c(c2)[:3], np.float32) * m
    lum = 0.62 + 0.42 * weave + th
    rgb = col * lum[..., None]
    if fleck:
        f = (np.random.default_rng(seed + 9).random((h, w)) < fleck).astype(np.float32)
        f = np.asarray(Image.fromarray((f * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255
        rgb += f[..., None] * np.array([220, 190, 120], np.float32) * 1.6
    if cones:
        dk = np.ones((h, w), np.float32)
        for (cx, cy, r) in cones:
            d = np.hypot(x - cx, y - cy) / r
            dk *= np.where(d < 1, 0.42 + 0.30 * np.clip(d, 0, 1) ** 3 + 0.10 * np.cos(d * 9), 1.0)
            dk *= np.where(np.abs(d - 1.0) < 0.05, 0.75, 1.0)         # the cone's surround edge
            dk *= np.where(d < 0.18, 0.75 + d, 1.0)                     # the dust cap
        dk = np.asarray(Image.fromarray(np.clip(dk * 200, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4 * S)), np.float32) / 200
        rgb *= dk[..., None]
    return to_img(rgb)

def brushed(w, h, base, seed=11, streak=1.0, grad=(1.10, 0.86), spec=0.0):
    b = np.array(c(base)[:3], np.float32)
    r = np.random.default_rng(seed)
    st = r.standard_normal((h, max(4, w // (60 * S)))).astype(np.float32)
    st = np.asarray(Image.fromarray(((st - st.min()) / np.ptp(st) * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR), np.float32) / 255 - 0.5
    fine = r.standard_normal((h, w)).astype(np.float32)
    fine = np.asarray(Image.fromarray(((fine - fine.min()) / np.ptp(fine) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(0)).resize((w, h)), np.float32) / 255 - 0.5
    fine = np.asarray(Image.fromarray(((fine + 0.5) * 255).astype(np.uint8)).resize((max(1, w // 8), h)).resize((w, h), Image.BILINEAR), np.float32) / 255 - 0.5
    y = np.linspace(grad[0], grad[1], h, dtype=np.float32)[:, None]
    lum = y * (1 + (st * 0.10 + fine * 0.14) * streak)
    rgb = b[None, None] * lum[..., None]
    if spec:
        yy = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
        rgb += (np.exp(-((yy + 0.35) / 0.18) ** 2) * 255 * spec)[..., None]
    return to_img(rgb)

def crinkle(w, h, base, seed=13):
    b = np.array(c(base)[:3], np.float32)
    hm = noise(h, w, 1.4 * S, seed) + noise(h, w, 3 * S, seed + 1) * 0.6
    sh = shade_from_height(hm, 1.0)
    lum = 1 + sh * 0.35 + noise(h, w, 80 * S, seed + 2) * 0.04
    return to_img(b[None, None] * lum[..., None])

def perforated(w, h, base, hole=3.2, pitch=8.0, seed=17):
    """perforated steel: staggered round holes with a dark cabinet behind"""
    b = np.array(c(base)[:3], np.float32)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    p = pitch * S
    row = np.floor(y / (p * 0.866))
    xo = x + (row % 2) * p / 2
    cx = (np.floor(xo / p) + 0.5) * p; cy = (row + 0.5) * p * 0.866
    d = np.hypot(xo - cx, y - cy) / (hole * S)
    metal = brushed(w, h, base, seed, streak=0.6, grad=(1.05, 0.82))
    m = np.asarray(metal, np.float32)[..., :3]
    rim = np.clip(1 - np.abs(d - 1) * 6, 0, 1)
    inside = d < 1
    shade = np.where(inside, 0.10 + 0.25 * np.clip((y - cy) / (hole * S) + 0.3, 0, 1), 1.0)
    rgb = m * shade[..., None] + rim[..., None] * np.where((y - cy)[..., None] > 0, 40, -30)
    return to_img(rgb)

# ------------------------------------------------------------------ compositing helpers
def paste_shape(dst, src, mask_fn, xy, size):
    """paste texture src through a shape mask drawn by mask_fn(draw, w, h)"""
    w, h = size
    m = Image.new("L", (w, h), 0); mask_fn(ImageDraw.Draw(m), w, h)
    dst.paste(src.crop((0, 0, w, h)), xy, m)

def rrect_mask(r):
    return lambda d, w, h: d.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)

def shadow(dst, rect, radius, blur, off=(0, 6), alpha=150, spread=0):
    x0, y0, x1, y1 = rect
    pad = blur * 3 + abs(off[0]) + abs(off[1]) + spread
    w, h = x1 - x0 + pad * 2, y1 - y0 + pad * 2
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((pad - spread + off[0], pad - spread + off[1], pad + x1 - x0 + spread + off[0], pad + y1 - y0 + spread + off[1]), radius=radius, fill=alpha)
    m = m.filter(ImageFilter.GaussianBlur(blur))
    blk = Image.new("RGBA", (w, h), (0, 0, 0, 255)); blk.putalpha(m)
    dst.alpha_composite(blk, (x0 - pad, y0 - pad))

def inner_shadow(dst, rect, radius, blur, alpha=170, off=(0, 4)):
    x0, y0, x1, y1 = rect; w, h = x1 - x0, y1 - y0
    m = Image.new("L", (w + 2 * blur * 3, h + 2 * blur * 3), 255)
    p = blur * 3
    ImageDraw.Draw(m).rounded_rectangle((p + off[0], p + off[1], p + w + off[0], p + h + off[1]), radius=radius, fill=0)
    m = m.filter(ImageFilter.GaussianBlur(blur)).crop((p, p, p + w, p + h))
    clip = Image.new("L", (w, h), 0); ImageDraw.Draw(clip).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    m = ImageChops.multiply(m, clip).point(lambda v: v * alpha // 255)
    blk = Image.new("RGBA", (w, h), (0, 0, 0, 255)); blk.putalpha(m)
    dst.alpha_composite(blk, (x0, y0))

def edge_light(dst, rect, radius, top=(255, 255, 255, 70), bottom=(0, 0, 0, 110), width=None):
    """a bevel: a light line on the top edge, dark on the bottom"""
    x0, y0, x1, y1 = rect; w, h = x1 - x0, y1 - y0
    width = width or max(1, S)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, outline=top, width=width)
    g = Image.linear_gradient("L").resize((w, h))
    top_l = lay.copy(); top_l.putalpha(ImageChops.multiply(lay.getchannel("A"), ImageChops.invert(g)))
    lay2 = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(lay2).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, outline=bottom, width=width)
    lay2.putalpha(ImageChops.multiply(lay2.getchannel("A"), g))
    dst.alpha_composite(top_l, (x0, y0)); dst.alpha_composite(lay2, (x0, y0))

def piping(dst, rect, radius, col, width=3.2):
    """welt piping: a round cord, shaded"""
    x0, y0, x1, y1 = rect
    wpx = P(width)
    for i in range(wpx):
        t = i / max(1, wpx - 1)
        lum = 0.55 + 0.75 * math.sin(t * math.pi) ** 0.8
        cc = tuple(int(min(255, v * lum)) for v in c(col)[:3]) + (255,)
        ImageDraw.Draw(dst).rounded_rectangle((x0 + i, y0 + i, x1 - i, y1 - i), radius=max(1, radius - i), outline=cc, width=1)

def text(dst, xy, s, f, fill, anchor="mm", tracking=0, glow=None, engrave=False):
    d = ImageDraw.Draw(dst)
    if tracking:
        # letter-spaced text, centred on xy
        widths = [d.textlength(ch, font=f) for ch in s]
        tot = sum(widths) + tracking * S * (len(s) - 1)
        x = xy[0] - tot / 2 if anchor[0] == "m" else (xy[0] if anchor[0] == "l" else xy[0] - tot)
        for ch, wd in zip(s, widths):
            text(dst, (x + wd / 2, xy[1]), ch, f, fill, "m" + anchor[1], 0, glow, engrave); x += wd + tracking * S
        return
    if glow:
        lay = Image.new("RGBA", dst.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).text(xy, s, font=f, fill=glow, anchor=anchor)
        dst.alpha_composite(lay.filter(ImageFilter.GaussianBlur(5 * S)))
        dst.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.5 * S)))
    if engrave:   # screened ink: a faint light line under it reads as print on metal
        d.text((xy[0], xy[1] + S), s, font=f, fill=(255, 255, 255, 40), anchor=anchor)
    d.text(xy, s, font=f, fill=fill, anchor=anchor)

def screw(dst, cx, cy, r=5.5, tone=(170, 170, 175)):
    R = P(r); n = R * 2 + 4
    im = Image.new("RGBA", (n * 4, n * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i in range(R * 4, 0, -1):
        t = i / (R * 4)
        lum = 0.6 + 0.55 * (1 - t) ** 0.5
        d.ellipse((n * 2 - i - 2, n * 2 - i - 6, n * 2 + i - 2, n * 2 + i - 6), fill=tuple(int(min(255, v * lum)) for v in tone) + (255,))
    w_ = max(2, R // 3) * 4
    d.line((n * 2 - R * 3, n * 2, n * 2 + R * 3, n * 2), fill=(40, 40, 44, 255), width=w_)
    d.line((n * 2, n * 2 - R * 3, n * 2, n * 2 + R * 3), fill=(40, 40, 44, 255), width=w_)
    im = im.resize((n, n), Image.LANCZOS)
    shadow(dst, (P(cx) - R, P(cy) - R, P(cx) + R, P(cy) + R), R, P(1.5), (0, P(1.2)), 140)
    dst.alpha_composite(im, (P(cx) - n // 2, P(cy) - n // 2))

def corner(dst, x, y, flipx, flipy, tone=(196, 198, 204), size=46):
    """a stamped metal corner cap: a domed rounded square wrapping the cabinet's corner, with a rivet"""
    sz = P(size); k = 4; R = sz * k
    im = Image.new("RGBA", (R, R), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:R, 0:R].astype(np.float32) / R
    # the shape: the outer corner rounded big, the inner corner cut with a concave quarter circle
    outer = np.hypot(np.clip(0.42 - xx, 0, None), np.clip(0.42 - yy, 0, None)) < 0.42
    inner = np.hypot(1.0 - xx, 1.0 - yy) > 0.62
    m = (outer & inner).astype(np.float32)
    dome = np.clip(1 - np.hypot(xx - 0.30, yy - 0.30) / 0.75, 0, 1)
    lum = 0.50 + 0.65 * dome ** 0.8 + 0.35 * np.exp(-((xx + yy - 0.55) / 0.10) ** 2)
    edge = np.clip(np.hypot(1.0 - xx, 1.0 - yy) - 0.62, 0, 0.05) / 0.05
    lum *= 0.75 + 0.25 * edge
    rgb = np.array(tone, np.float32)[None, None] * lum[..., None]
    d_r = np.hypot(xx - 0.32, yy - 0.32)
    rgb = np.where((d_r < 0.07)[..., None], np.array([80, 80, 86], np.float32) + 160 * np.clip(0.07 - np.hypot(xx - 0.30, yy - 0.30), 0, 1)[..., None] * 14, rgb)
    a = (m * 255).astype(np.uint8)
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA"); im.putalpha(Image.fromarray(a).filter(ImageFilter.GaussianBlur(1.5)))
    im = im.resize((sz, sz), Image.LANCZOS)
    if flipx: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if flipy: im = im.transpose(Image.FLIP_TOP_BOTTOM)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(im.getchannel("A").point(lambda v: v * 160 // 255))
    dst.alpha_composite(sh.filter(ImageFilter.GaussianBlur(P(3))), (P(x) + P(2), P(y) + P(4)))
    dst.alpha_composite(im, (P(x), P(y)))

def drop(dst, im, x, y, blur, off, alpha=160):
    """paste im at (x, y) with a soft drop shadow, on a padded canvas so the blur isn't clipped"""
    pad = int(blur * 3 + max(abs(off[0]), abs(off[1])) + 2)
    sh = Image.new("RGBA", (im.size[0] + 2 * pad, im.size[1] + 2 * pad), (0, 0, 0, 0))
    a = Image.new("L", sh.size, 0); a.paste(im.getchannel("A").point(lambda v: v * alpha // 255), (pad, pad))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(blur)))
    dst.alpha_composite(sh, (x - pad + off[0], y - pad + off[1]))
    dst.alpha_composite(im, (x, y))

# ------------------------------------------------------------------ controls
def _ss(r):  # supersampled canvas for a round control of radius r (1x px)
    k = 4; n = P(r * 2 + 16); return k, n, Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0))

def knob(dst, cx, cy, r, value, style, accent="#e8e2d0", shadow=True):
    """value 0..1 -> -135..+135 deg. Styles: chicken, cream, skirt, black, fire"""
    k, n, im = _ss(r); d = ImageDraw.Draw(im); C = n * k / 2; R = P(r) * k
    ang = math.radians(-135 + 270 * value - 90)
    def disc(rr, cols, oy=0):
        for i in range(int(rr), 0, -3):
            t = i / rr
            col = cols(t)
            d.ellipse((C - i, C - i + oy, C + i, C + i + oy), fill=col)
    if style == "chicken":
        disc(R * 0.92, lambda t: tuple(int(v * (0.35 + 0.65 * (1 - t) ** 0.4)) for v in (52, 48, 46)) + (255,))
        for i in range(48):     # knurled skirt edge
            a = i / 48 * 2 * math.pi
            d.line((C + math.cos(a) * R * 0.84, C + math.sin(a) * R * 0.84, C + math.cos(a) * R * 0.92, C + math.sin(a) * R * 0.92), fill=(20, 18, 18, 255), width=6)
        # the pointer head: a long tapered body
        L, Wd = R * 1.0, R * 0.36
        pts = []
        for t in np.linspace(0, 2 * math.pi, 64):
            x = math.cos(t); y = math.sin(t)
            rr = L if abs(math.cos(t)) > 0 else 0
            px = x * (L if x > 0 else L * 0.62); py = y * Wd * (1.0 - 0.35 * max(0, x))
            pts.append((C + px * math.cos(ang) - py * math.sin(ang), C + px * math.sin(ang) + py * math.cos(ang)))
        d.polygon(pts, fill=(24, 22, 22, 255))
        inner = [(C + (p[0] - C) * 0.86, C + (p[1] - C) * 0.86 - 6) for p in pts]
        d.polygon(inner, fill=(46, 43, 42, 255))
        d.line((C + math.cos(ang) * R * 0.18, C + math.sin(ang) * R * 0.18, C + math.cos(ang) * R * 0.95, C + math.sin(ang) * R * 0.95), fill=c(accent), width=int(R * 0.07))
    elif style == "cream":
        disc(R * 0.95, lambda t: tuple(int(min(255, v * (0.55 + 0.6 * (1 - t) ** 0.35))) for v in (236, 224, 196)) + (255,))
        for i in range(36):     # the grip flutes
            a = i / 36 * 2 * math.pi
            d.line((C + math.cos(a) * R * 0.78, C + math.sin(a) * R * 0.78, C + math.cos(a) * R * 0.95, C + math.sin(a) * R * 0.95), fill=(170, 156, 128, 255), width=5)
        disc(R * 0.62, lambda t: tuple(int(min(255, v * (0.6 + 0.65 * (1 - t) ** 0.5))) for v in (196, 160, 82)) + (255,))   # the gold cap
        d.line((C + math.cos(ang) * R * 0.10, C + math.sin(ang) * R * 0.10, C + math.cos(ang) * R * 0.58, C + math.sin(ang) * R * 0.58), fill=(30, 26, 20, 255), width=int(R * 0.08))
    elif style in ("skirt", "fire"):
        # a skirt with a printed index, then a black cap
        disc(R * 0.98, lambda t: tuple(int(min(255, v * (0.45 + 0.75 * (1 - t) ** 0.3))) for v in ((190, 192, 198) if style == "skirt" else (40, 38, 38))) + (255,))
        d.line((C + math.cos(ang) * R * 0.70, C + math.sin(ang) * R * 0.70, C + math.cos(ang) * R * 0.97, C + math.sin(ang) * R * 0.97), fill=c(accent) if style == "fire" else (20, 20, 22, 255), width=int(R * 0.08))
        disc(R * 0.70, lambda t: tuple(int(v * (0.30 + 0.85 * (1 - t) ** 0.6)) for v in (44, 44, 48)) + (255,))
        for i in range(30):
            a = i / 30 * 2 * math.pi
            d.line((C + math.cos(a) * R * 0.62, C + math.sin(a) * R * 0.62, C + math.cos(a) * R * 0.70, C + math.sin(a) * R * 0.70), fill=(18, 18, 20, 255), width=5)
        disc(R * 0.50, lambda t: tuple(int(v * (0.5 + 0.7 * (1 - t) ** 0.7)) for v in (58, 58, 62)) + (255,), -R * 0.03)
        d.line((C + math.cos(ang) * R * 0.18, C + math.sin(ang) * R * 0.18, C + math.cos(ang) * R * 0.60, C + math.sin(ang) * R * 0.60), fill=c(accent), width=int(R * 0.07))
    # the light from the top left
    hl = Image.new("L", im.size, 0); ImageDraw.Draw(hl).ellipse((C - R * 0.75, C - R * 0.85, C + R * 0.1, C - R * 0.1), fill=70)
    hl = hl.filter(ImageFilter.GaussianBlur(R * 0.18))
    hl = ImageChops.multiply(hl, im.getchannel("A"))
    wl = Image.new("RGBA", im.size, (255, 255, 255, 255)); wl.putalpha(hl); im.alpha_composite(wl)
    im = im.resize((n, n), Image.LANCZOS)
    if not shadow:
        dst.alpha_composite(im, (P(cx) - n // 2, P(cy) - n // 2)); return
    drop(dst, im, P(cx) - n // 2, P(cy) - n // 2, P(r * 0.14 + 2), (P(r * 0.10), P(r * 0.16)), 170)

def scale(dst, cx, cy, r, col, numbers=True, f=None, ticks=11, rr=1.30):
    """the printed 0..10 scale round a knob"""
    d = ImageDraw.Draw(dst); f = f or font("tw-b", max(9, r * 0.26))
    for i in range(ticks):
        a = math.radians(-135 + 270 * i / (ticks - 1) - 90)
        x0, y0 = P(cx + math.cos(a) * r * 1.06), P(cy + math.sin(a) * r * 1.06)
        x1, y1 = P(cx + math.cos(a) * r * 1.15), P(cy + math.sin(a) * r * 1.15)
        d.line((x0, y0, x1, y1), fill=col, width=max(1, int(S * 1.3)))
        if numbers:
            d.text((P(cx + math.cos(a) * r * rr), P(cy + math.sin(a) * r * rr)), str(i), font=f, fill=col, anchor="mm")

def bat_toggle(dst, cx, cy, on, plate=None, sc=1.2):
    """a chrome bat-handle toggle on a hex nut; up = on"""
    k = 4; n = P(64 * sc); im = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im); C = n * k / 2
    R = P(15 * sc) * k
    hexp = [(C + math.cos(math.radians(30 + 60 * i)) * R, C + math.sin(math.radians(30 + 60 * i)) * R) for i in range(6)]
    d.polygon(hexp, fill=(150, 152, 158, 255))
    for i, (p0, p1) in enumerate(zip(hexp, hexp[1:] + hexp[:1])):
        lum = 0.6 + 0.5 * math.cos(math.radians(60 * i + 30 + 120))
        d.polygon([(C, C), p0, p1], fill=tuple(int(min(255, v * lum)) for v in (200, 202, 208)) + (255,))
    for i in range(int(R * 0.62), 0, -3):
        t = i / (R * 0.62); lum = 0.45 + 0.7 * (1 - t) ** 0.5
        d.ellipse((C - i, C - i, C + i, C + i), fill=tuple(int(min(255, v * lum)) for v in (190, 192, 198)) + (255,))
    # the bat: a tapered cylinder towards up (on) or down (off), drawn in perspective
    L = P(30 * sc) * k * (1 if not on else -1)
    tip = C + L
    for i in range(18, 0, -1):
        t = i / 18
        wd = (P(4.2 * sc) + P(2.6 * sc) * t) * k
        lum = 0.55 + 0.55 * (1 - t) ** 0.6
        col = tuple(int(min(255, v * lum)) for v in (215, 217, 224)) + (255,)
        yy = C + L * (1 - t)
        d.ellipse((C - wd, yy - wd, C + wd, yy + wd), fill=col)
    d.ellipse((C - P(6.5 * sc) * k, tip - P(6.5 * sc) * k, C + P(6.5 * sc) * k, tip + P(6.5 * sc) * k), fill=(232, 234, 240, 255))
    d.ellipse((C - P(4 * sc) * k, tip - P(5 * sc) * k, C + P(2.5 * sc) * k, tip - P(1 * sc) * k), fill=(255, 255, 255, 255))
    im = im.resize((n, n), Image.LANCZOS)
    drop(dst, im, P(cx) - n // 2, P(cy) - n // 2, P(3), (P(4), P(6)), 150)

def jewel(dst, cx, cy, r, col, lit=True, glow=2.2):
    k = 4; n = P(r * 2 + 30); im = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im); C = n * k / 2
    R = P(r) * k
    for i in range(int(R * 1.28), int(R * 0.98), -2):        # chrome bezel
        t = (i - R) / (R * 0.3); lum = 0.6 + 0.6 * math.sin(t * math.pi)
        d.ellipse((C - i, C - i, C + i, C + i), fill=tuple(int(min(255, v * lum)) for v in (200, 202, 208)) + (255,))
    base = np.array(c(col)[:3], np.float32) * (1.0 if lit else 0.35)
    facets = 10
    for i in range(facets):        # the cut facets
        a0, a1 = 2 * math.pi * i / facets, 2 * math.pi * (i + 1) / facets
        lum = 0.65 + 0.45 * math.cos(a0 * 2 + 0.6)
        pts = [(C, C), (C + math.cos(a0) * R, C + math.sin(a0) * R), (C + math.cos(a1) * R, C + math.sin(a1) * R)]
        d.polygon(pts, fill=tuple(int(min(255, v * lum)) for v in base) + (255,))
    oct_ = [(C + math.cos(2 * math.pi * i / 8) * R * 0.5, C + math.sin(2 * math.pi * i / 8) * R * 0.5) for i in range(8)]
    d.polygon(oct_, fill=tuple(int(min(255, v * 1.25)) for v in base) + (255,))
    d.ellipse((C - R * 0.55, C - R * 0.62, C - R * 0.12, C - R * 0.22), fill=(255, 255, 255, 170))
    im = im.resize((n, n), Image.LANCZOS)
    if lit:
        g = Image.new("RGBA", (n * 3, n * 3), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((n * 1.5 - P(r) * glow, n * 1.5 - P(r) * glow, n * 1.5 + P(r) * glow, n * 1.5 + P(r) * glow), fill=c(col, 120))
        g = g.filter(ImageFilter.GaussianBlur(P(r) * 0.9 * glow / 2.2))
        gx, gy = P(cx) - n * 3 // 2, P(cy) - n * 3 // 2
        bx0, by0 = max(0, -gx), max(0, -gy)
        g = g.crop((bx0, by0, min(g.size[0], dst.size[0] - gx), min(g.size[1], dst.size[1] - gy)))
        dst.alpha_composite(g, (gx + bx0, gy + by0))
    dst.alpha_composite(im, (P(cx) - n // 2, P(cy) - n // 2))

def display(dst, rect, glass="#08090b", bezel=(150, 152, 158), radius=10, tint=None):
    """a smoked-glass window in a metal bezel"""
    x0, y0, x1, y1 = [P(v) for v in rect]; rr = P(radius)
    shadow(dst, (x0, y0, x1, y1), rr, P(4), (0, P(3)), 160)
    b = P(4)
    lay = Image.new("RGBA", (x1 - x0 + 2 * b, y1 - y0 + 2 * b), (0, 0, 0, 0))
    g = Image.linear_gradient("L").resize(lay.size)
    met = Image.merge("RGBA", [g.point(lambda v, k=k: int(bezel[k] * (1.25 - v / 255 * 0.6))) for k in range(3)] + [Image.new("L", lay.size, 255)])
    m = Image.new("L", lay.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, lay.size[0] - 1, lay.size[1] - 1), radius=rr + b, fill=255)
    lay.paste(met, (0, 0), m)
    dst.alpha_composite(lay, (x0 - b, y0 - b))
    gl = Image.new("RGBA", (x1 - x0, y1 - y0), c(glass))
    if tint:
        t = Image.new("RGBA", gl.size, (0, 0, 0, 0))
        ImageDraw.Draw(t).ellipse((-gl.size[0] * 0.2, -gl.size[1] * 0.8, gl.size[0] * 1.2, gl.size[1] * 1.6), fill=c(tint, 40))
        gl.alpha_composite(t.filter(ImageFilter.GaussianBlur(P(30))))
    m2 = Image.new("L", gl.size, 0); ImageDraw.Draw(m2).rounded_rectangle((0, 0, gl.size[0] - 1, gl.size[1] - 1), radius=rr, fill=255)
    dst.paste(gl, (x0, y0), m2)
    inner_shadow(dst, (x0, y0, x1, y1), rr, P(5), 200, (0, P(3)))
    ref = Image.new("RGBA", gl.size, (0, 0, 0, 0))     # a glass reflection band
    ImageDraw.Draw(ref).polygon([(0, 0), (gl.size[0] * 0.55, 0), (gl.size[0] * 0.35, gl.size[1]), (0, gl.size[1])], fill=(255, 255, 255, 12))
    ref.putalpha(ImageChops.multiply(ref.getchannel("A"), m2))
    dst.alpha_composite(ref, (x0, y0))

def push_button(dst, rect, label, lit, base="#e9dfc6", lamp="#ffb648", f=None, ink=(40, 32, 22, 255)):
    """a chunky square push-button; the one that's in sits lower with its lamp lit"""
    x0, y0, x1, y1 = [P(v) for v in rect]; rr = P(5)
    dy = P(2) if lit else 0
    shadow(dst, (x0, y0 + dy, x1, y1 + dy), rr, P(2 if lit else 4), (0, P(2 if lit else 5)), 170)
    w, h = x1 - x0, y1 - y0
    g = Image.linear_gradient("L").resize((w, h))
    bc = c(base)
    lum = (0.92, 1.12) if not lit else (0.82, 1.0)
    cap = Image.merge("RGBA", [g.point(lambda v, k=k: int(min(255, bc[k] * (lum[1] - (lum[1] - lum[0]) * v / 255)))) for k in range(3)] + [Image.new("L", (w, h), 255)])
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=rr, fill=255)
    dst.paste(cap, (x0, y0 + dy), m)
    edge_light(dst, (x0, y0 + dy, x1, y1 + dy), rr, (255, 255, 255, 120), (0, 0, 0, 120), P(1.5))
    if lit:      # the lamp strip along its top edge
        lay = Image.new("RGBA", dst.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).rounded_rectangle((x0 + P(8), y0 + dy + P(4), x1 - P(8), y0 + dy + P(8)), radius=P(2), fill=c(lamp))
        dst.alpha_composite(lay.filter(ImageFilter.GaussianBlur(P(4)))); dst.alpha_composite(lay)
    else:
        ImageDraw.Draw(dst).rounded_rectangle((x0 + P(8), y0 + P(4), x1 - P(8), y0 + P(8)), radius=P(2), fill=(70, 60, 50, 255))
    f = f or font("tw-b", 13)
    if label in ("<", ">"):
        arrow(dst, (x0 + x1) / 2 / S, (y0 + y1) / 2 / S + (dy + P(4)) / S, 7, label == "<", ink)
    else:
        ImageDraw.Draw(dst).text(((x0 + x1) // 2, (y0 + y1) // 2 + dy + P(4)), label, font=f, fill=ink, anchor="mm")

def arrow(dst, cx, cy, r, left, col, glow=None):
    pts = [(cx - r * 0.75, cy), (cx + r * 0.6, cy - r * 0.85), (cx + r * 0.6, cy + r * 0.85)] if left else \
          [(cx + r * 0.75, cy), (cx - r * 0.6, cy - r * 0.85), (cx - r * 0.6, cy + r * 0.85)]
    pts = [(P(x), P(y)) for x, y in pts]
    if glow:
        lay = Image.new("RGBA", dst.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).polygon(pts, fill=glow)
        dst.alpha_composite(lay.filter(ImageFilter.GaussianBlur(P(4))))
    ImageDraw.Draw(dst).polygon(pts, fill=col)

def slot(dst, cx, cy, h, col="#060606"):
    """a fader's slot, printed on the panel"""
    y0, y1 = cy - h / 2 + 10, cy + h / 2 - 10
    ImageDraw.Draw(dst).rounded_rectangle(box(cx - 3, y0, cx + 3, y1), radius=P(3), fill=c(col))
    inner_shadow(dst, box(cx - 3, y0, cx + 3, y1), P(3), P(1.5), 220)

def fader(dst, cx, cy, h, value, cap="#202022", line="#ff6a2a", slot="#060606"):
    y0, y1 = cy - h / 2 + 10, cy + h / 2 - 10
    if slot:
        globals()["slot"](dst, cx, cy, h, slot)
    yy = y1 - (y1 - y0) * value
    x0, x1, ya, yb = cx - 15, cx + 15, yy - 9, yy + 9
    shadow(dst, box(x0, ya, x1, yb), P(3), P(3), (0, P(4)), 180)
    w, h_ = P(x1 - x0), P(yb - ya)
    g = Image.linear_gradient("L").resize((w, h_)); bc = c(cap)
    capim = Image.merge("RGBA", [g.point(lambda v, k=k: int(min(255, bc[k] * (1.5 - v / 255)))) for k in range(3)] + [Image.new("L", (w, h_), 255)])
    dst.paste(capim, (P(x0), P(ya)))
    for i in (-5, 0, 5):
        ImageDraw.Draw(dst).line(box(x0 + 3, yy + i * 0.6, x1 - 3, yy + i * 0.6), fill=(0, 0, 0, 120), width=1)
    ImageDraw.Draw(dst).line(box(x0 + 2, yy, x1 - 2, yy), fill=c(line), width=P(2))
    edge_light(dst, (P(x0), P(ya), P(x1), P(yb)), P(3), (255, 255, 255, 90), (0, 0, 0, 140))

def badge(dst, rect, txt, f, metal=(212, 214, 220), ink=(26, 26, 30, 255), radius=8, script=False):
    x0, y0, x1, y1 = [P(v) for v in rect]
    shadow(dst, (x0, y0, x1, y1), P(radius), P(4), (0, P(4)), 170)
    w, h = x1 - x0, y1 - y0
    g = Image.linear_gradient("L").resize((w, h))
    met = Image.merge("RGBA", [g.point(lambda v, k=k: int(min(255, metal[k] * (1.22 - 0.55 * (v / 255)) + 30 * math.exp(-((v / 255 - 0.3) / 0.08) ** 2)))) for k in range(3)] + [Image.new("L", (w, h), 255)])
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=P(radius), fill=255)
    dst.paste(met, (x0, y0), m)
    edge_light(dst, (x0, y0, x1, y1), P(radius), (255, 255, 255, 150), (0, 0, 0, 150), P(1.5))
    d = ImageDraw.Draw(dst)
    d.text(((x0 + x1) // 2, (y0 + y1) // 2 + P(1.5)), txt, font=f, fill=(255, 255, 255, 120), anchor="mm")
    d.text(((x0 + x1) // 2, (y0 + y1) // 2), txt, font=f, fill=ink, anchor="mm")

def handle(dst, cx, y, w=220, col=(28, 26, 24)):
    """a leather strap handle across the top"""
    x0, x1 = cx - w / 2, cx + w / 2
    shadow(dst, box(x0, y, x1, y + 14), P(7), P(5), (0, P(6)), 180)
    g = Image.linear_gradient("L").resize((P(w), P(14)))
    st = Image.merge("RGBA", [g.point(lambda v, k=k: int(col[k] * (1.6 - v / 255 * 1.0))) for k in range(3)] + [Image.new("L", g.size, 255)])
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, g.size[0] - 1, g.size[1] - 1), radius=P(7), fill=255)
    dst.paste(st, (P(x0), P(y)), m)
    for xx in (x0 - 4, x1 - 22):
        badge(dst, (xx, y - 3, xx + 26, y + 17), "", font("tw-b", 8), (190, 192, 198), radius=4)

def stomp(dst, cx, cy, r=34):
    """a traditional chrome footswitch seen from above: a big hex nut, a threaded collar, a domed chrome cap"""
    k = 4; n = P(r * 2 + 30); im = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im); C = n * k / 2
    R = P(r) * k
    # the hex nut, each face lit by its angle to the light
    hexp = [(C + math.cos(math.radians(60 * i)) * R, C + math.sin(math.radians(60 * i)) * R) for i in range(6)]
    for i in range(6):
        p0, p1 = hexp[i], hexp[(i + 1) % 6]
        mid = math.radians(60 * i + 30)
        lum = 0.62 + 0.42 * math.cos(mid - math.radians(225))
        d.polygon([(C, C), p0, p1], fill=tuple(int(min(255, v * lum)) for v in (196, 198, 206)) + (255,))
    d.polygon(hexp, outline=(60, 60, 66, 255), width=6)
    # the threaded collar: fine rings
    for i in range(int(R * 0.80), int(R * 0.62), -3):
        t = (i - R * 0.62) / (R * 0.18)
        lum = 0.45 + 0.5 * abs(math.sin(t * math.pi * 4)) 
        d.ellipse((C - i, C - i, C + i, C + i), fill=tuple(int(v * lum) for v in (190, 192, 200)) + (255,))
    # the domed cap: a soft chrome dome with a ring and a hot highlight
    for i in range(int(R * 0.60), 0, -2):
        t = i / (R * 0.60)
        lum = 0.38 + 0.85 * (1 - t) ** 0.55 + 0.25 * math.exp(-((t - 0.82) / 0.07) ** 2)
        d.ellipse((C - i, C - i + 4, C + i, C + i + 4), fill=tuple(int(min(255, v * lum)) for v in (205, 208, 216)) + (255,))
    d.ellipse((C - R * 0.60, C - R * 0.60 + 4, C + R * 0.60, C + R * 0.60 + 4), outline=(70, 70, 78, 255), width=7)
    hl = Image.new("L", im.size, 0)
    ImageDraw.Draw(hl).ellipse((C - R * 0.40, C - R * 0.46, C - R * 0.02, C - R * 0.14), fill=230)
    hl = hl.filter(ImageFilter.GaussianBlur(R * 0.06))
    wl = Image.new("RGBA", im.size, (255, 255, 255, 255)); wl.putalpha(hl); im.alpha_composite(wl)
    im = im.resize((n, n), Image.LANCZOS)
    drop(dst, im, P(cx) - n // 2, P(cy) - n // 2, P(5), (P(4), P(7)), 190)
