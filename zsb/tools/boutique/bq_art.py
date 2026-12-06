"""bq_art.py -- Z-Boutique's drawing kit: knob, selector and toggle filmstrips, footswitches and LEDs, and the twenty
pedal faces (enclosure, illustration, lettering). Every face is an original design drawn here with Pillow and numpy;
no photo or maker's artwork is used. Faces are drawn at Z x and saved at plugin size."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

Z = 3
ART = None   # set by gen_boutique.py
FD = {"inter": "/usr/share/fonts/opentype/inter/", "gf": "/usr/share/fonts/truetype/google-fonts/",
      "tg": "/usr/share/texmf/fonts/opentype/public/tex-gyre/"}
FONTS = {
    "label": (FD["inter"] + "Inter-Bold.otf", None),
    "label_sb": (FD["inter"] + "Inter-SemiBold.otf", None),
    "lora_i": (FD["gf"] + "Lora-Italic-Variable.ttf", b"Bold"),
    "lora_b": (FD["gf"] + "Lora-Variable.ttf", b"Bold"),
    "poppins_b": (FD["gf"] + "Poppins-Bold.ttf", None),
    "poppins_bi": (FD["gf"] + "Poppins-BoldItalic.ttf", None),
    "inter_x": (FD["inter"] + "InterDisplay-Black.otf", None),
    "mono": (FD["tg"] + "texgyrecursor-bold.otf", None),
    "script": (FD["tg"] + "texgyrechorus-mediumitalic.otf", None),
}
_fc = {}
def font(key, px, z=Z):
    k = (key, int(px * z))
    if k not in _fc:
        path, var = FONTS[key]
        f = ImageFont.truetype(path, int(px * z))
        if var:
            try: f.set_variation_by_name(var)
            except Exception: pass
        _fc[k] = f
    return _fc[k]

def text(d, xy, t, fk, px, fill, anchor="mm", spacing=0, z=Z, stroke=0, stroke_fill=None):
    f = font(fk, px, z)
    x, y = xy[0] * z, xy[1] * z
    if not spacing:
        d.text((x, y), t, font=f, fill=fill, anchor=anchor, stroke_width=int(stroke * z), stroke_fill=stroke_fill); return
    widths = [d.textlength(ch, font=f) for ch in t]
    total = sum(widths) + spacing * z * (len(t) - 1)
    x0 = x - (total / 2 if anchor[0] == "m" else total if anchor[0] == "r" else 0)
    for ch, wd in zip(t, widths):
        d.text((x0, y), ch, font=f, fill=fill, anchor="l" + anchor[1], stroke_width=int(stroke * z), stroke_fill=stroke_fill); x0 += wd + spacing * z

def rgba(c, a=255): return tuple(int(v) for v in c[:3]) + (int(a),)
def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def lighten(c, t): return mix(c, (255, 255, 255), t)
def darken(c, t): return mix(c, (0, 0, 0), t)

def vgrad(w, h, c0, c1):
    t = np.linspace(0, 1, h)[:, None, None]
    a = np.array(c0, np.float32)[None, None, :] * (1 - t) + np.array(c1, np.float32)[None, None, :] * t
    return Image.fromarray(np.repeat(a, w, axis=1).astype(np.uint8), "RGB")

def noise_layer(w, h, amt, blur=0, seed=1):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, amt, (h, w)).astype(np.float32)
    im = Image.fromarray(np.clip(n + 128, 0, 255).astype(np.uint8), "L")
    return im.filter(ImageFilter.GaussianBlur(blur)) if blur else im

def apply_noise(img, amt, blur=0, seed=1):
    """add grain to an RGB(A) image in place-ish (returns new)"""
    w, h = img.size
    n = np.asarray(noise_layer(w, h, amt, blur, seed), np.float32) - 128
    a = np.asarray(img).astype(np.float32)
    a[..., :3] += n[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), img.mode)

def glow(layer, box_fn, color, blur, alpha=255):
    """draw a shape with box_fn(draw, fill) on a temp layer, blur it, composite onto layer"""
    tmp = Image.new("RGBA", layer.size, (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    box_fn(d, rgba(color, alpha))
    tmp = tmp.filter(ImageFilter.GaussianBlur(blur))
    layer.alpha_composite(tmp)

# ------------------------------------------------------------------ knobs and selectors (filmstrips, 64 frames)
def _pointer_angle(v, n=None, span=270):
    if n and n > 1:
        k = round(v * (n - 1)); v = k / (n - 1)
    return math.radians(-span / 2 + span * v)

KNOB_STYLES = {
    #        body,             top,              pointer,          kind
    "skirt": ((22, 22, 24), (196, 198, 204), (250, 250, 250), "skirt"),
    "black": ((26, 26, 28), (44, 44, 48), (246, 246, 246), "dome"),
    "black_red": ((24, 24, 26), (42, 42, 46), (236, 70, 52), "dome"),
    "white": ((236, 234, 226), (250, 249, 244), (30, 30, 30), "fluted"),
    "cream": ((226, 214, 186), (240, 232, 210), (70, 44, 30), "dome"),
    "red_dome": ((176, 30, 30), (214, 58, 52), (255, 246, 236), "dome"),
    "chicken": ((20, 20, 22), (40, 40, 44), (246, 246, 246), "chicken"),
    "mini": ((30, 30, 34), (58, 58, 64), (250, 250, 250), "dome"),
}
def knob_strip(style, r, n=None, span=270, frames=64):
    """a knob seen from above with a soft shadow; n: a selector with n stops"""
    body, top, ptr, kind = KNOB_STYLES[style]
    pad = 10; size = 2 * (r + pad); z = 4; S = size * z; c = S / 2
    out = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    R = r * z
    sd.ellipse((c - R + 2 * z, c - R + 5 * z, c + R + 2 * z, c + R + 5 * z), fill=(0, 0, 0, 150))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4 * z)))
    d = ImageDraw.Draw(base)
    # body with a vertical light gradient
    bl = vgrad(S, S, lighten(body, 0.18), darken(body, 0.25)).convert("RGBA")
    m = Image.new("L", (S, S), 0); md = ImageDraw.Draw(m)
    if kind == "chicken":
        R0 = R * 0.62
        md.ellipse((c - R0, c - R0, c + R0, c + R0), fill=255)
    else:
        md.ellipse((c - R, c - R, c + R, c + R), fill=255)
    base.paste(bl, (0, 0), m)
    if kind == "fluted":   # scalloped edge
        for k in range(24):
            a = 2 * math.pi * k / 24
            x, y = c + math.cos(a) * R * 0.97, c + math.sin(a) * R * 0.97
            d.ellipse((x - R * 0.09, y - R * 0.09, x + R * 0.09, y + R * 0.09), fill=rgba(darken(body, 0.12)))
    if kind == "skirt":   # knurled skirt, then a brushed top cap
        for k in range(48):
            a = 2 * math.pi * k / 48
            d.line((c + math.cos(a) * R * 0.72, c + math.sin(a) * R * 0.72, c + math.cos(a) * R * 0.98, c + math.sin(a) * R * 0.98), fill=(52, 52, 56, 255), width=max(1, z))
        Rt = R * 0.62
        cap = vgrad(S, S, lighten(top, 0.25), darken(top, 0.3)).convert("RGBA")
        cm = Image.new("L", (S, S), 0); ImageDraw.Draw(cm).ellipse((c - Rt, c - Rt, c + Rt, c + Rt), fill=255)
        base.paste(cap, (0, 0), cm)
        for k in range(1, 6):
            rr = Rt * k / 6
            d.ellipse((c - rr, c - rr, c + rr, c + rr), outline=(255, 255, 255, 12), width=z)
    elif kind != "chicken":
        Rt = R * (0.78 if kind == "dome" else 0.72)
        hl = Image.new("RGBA", (S, S), (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
        hd.ellipse((c - Rt, c - Rt, c + Rt, c + Rt), fill=rgba(top, 255))
        base.alpha_composite(hl)
        # a specular highlight up-left
        sp = Image.new("RGBA", (S, S), (0, 0, 0, 0)); spd = ImageDraw.Draw(sp)
        spd.ellipse((c - Rt * 0.75, c - Rt * 0.85, c + Rt * 0.1, c - Rt * 0.1), fill=(255, 255, 255, 60))
        base.alpha_composite(sp.filter(ImageFilter.GaussianBlur(R * 0.18)))
    d.ellipse((c - R, c - R, c + R, c + R), outline=rgba(darken(body, 0.5), 200), width=max(1, z))
    for f in range(frames):
        im = base.copy(); dd = ImageDraw.Draw(im)
        a = _pointer_angle(f / (frames - 1), n, span)
        ux, uy = math.sin(a), -math.cos(a)
        if kind == "chicken":
            pts = [(c + ux * R * 1.0, c + uy * R * 1.0), (c - uy * R * 0.3, c + ux * R * 0.3), (c - ux * R * 0.55, c - uy * R * 0.55), (c + uy * R * 0.3, c - ux * R * 0.3)]
            dd.polygon(pts, fill=rgba(lighten(body, 0.08)), outline=rgba(darken(body, 0.4)))
            dd.line((c + ux * R * 0.15, c + uy * R * 0.15, c + ux * R * 0.92, c + uy * R * 0.92), fill=rgba(ptr), width=int(2.4 * z))
        else:
            r0 = 0.05 if kind in ("dome", "fluted") else 0.15
            dd.line((c + ux * R * r0, c + uy * R * r0, c + ux * R * 0.9, c + uy * R * 0.9), fill=rgba(ptr), width=max(2 * z, int(r * 0.12 * z)))
        out.paste(im.resize((size, size), Image.LANCZOS), (0, f * size))
    name = "k_%s_%d%s.png" % (style, r, "_n%d_%d" % (n, span) if n else "")
    out.save(os.path.join(ART, name), optimize=True)
    return "art/" + name, size

def toggle_strip(n, frames=64):
    """a bat toggle seen from above: a hex nut and the bat, up / centre / down"""
    w, h = 34, 62; z = 4; W, H = w * z, h * z; cx, cy = W / 2, H / 2
    ow, oh = 30, 54   # drawn at 34 x 62, saved smaller
    out = Image.new("RGBA", (ow, oh * frames), (0, 0, 0, 0))
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((cx - 11 * z, cy - 9 * z, cx + 13 * z, cy + 15 * z), fill=(0, 0, 0, 140))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * z)))
    d = ImageDraw.Draw(base)
    hexp = [(cx + 12 * z * math.cos(math.pi / 6 + k * math.pi / 3), cy + 12 * z * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]
    d.polygon(hexp, fill=(170, 172, 178, 255), outline=(90, 92, 98, 255))
    d.ellipse((cx - 7 * z, cy - 7 * z, cx + 7 * z, cy + 7 * z), fill=(120, 122, 128, 255), outline=(220, 222, 228, 255), width=z)
    pos = [-1, 1] if n == 2 else [-1, 0, 1]
    for f in range(frames):
        im = base.copy(); dd = ImageDraw.Draw(im)
        k = round(f / (frames - 1) * (n - 1)); p = pos[k]
        L = 22 * z * (0.25 if p == 0 else 1.0)
        ex, ey = cx, cy + p * L
        if p == 0:
            dd.ellipse((cx - 6 * z, cy - 6 * z, cx + 6 * z, cy + 6 * z), fill=(238, 240, 244, 255), outline=(120, 122, 128, 255), width=z)
        else:
            dd.line((cx, cy, ex, ey), fill=(200, 202, 208, 255), width=6 * z)
            dd.line((cx - z, cy, ex - z, ey), fill=(250, 250, 252, 255), width=2 * z)
            dd.ellipse((ex - 6 * z, ey - 6 * z, ex + 6 * z, ey + 6 * z), fill=(236, 238, 242, 255), outline=(120, 122, 128, 255), width=z)
        out.paste(im.resize((ow, oh), Image.LANCZOS), (0, f * oh))
    name = "tog%d.png" % n
    out.save(os.path.join(ART, name), optimize=True)
    return "art/" + name, (ow, oh)

def footswitch():
    """a chrome stomp switch: nut, then a domed cap; pressed: the cap sits lower and darker"""
    size = 60; z = 4; S = size * z; c = S / 2; res = {}
    for st in ("off", "on"):
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        sh = Image.new("RGBA", (S, S), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((c - 24 * z, c - 20 * z, c + 26 * z, c + 28 * z), fill=(0, 0, 0, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4 * z)))
        d = ImageDraw.Draw(im)
        hexp = [(c + 25 * z * math.cos(k * math.pi / 3), c + 25 * z * math.sin(k * math.pi / 3)) for k in range(6)]
        d.polygon(hexp, fill=(150, 152, 158, 255), outline=(80, 82, 88, 255))
        g = vgrad(S, S, (236, 238, 242) if st == "off" else (196, 198, 204), (120, 122, 130) if st == "off" else (96, 98, 104)).convert("RGBA")
        m = Image.new("L", (S, S), 0); ImageDraw.Draw(m).ellipse((c - 19 * z, c - 19 * z, c + 19 * z, c + 19 * z), fill=255)
        im.paste(g, (0, 0), m)
        d.ellipse((c - 19 * z, c - 19 * z, c + 19 * z, c + 19 * z), outline=(70, 72, 78, 255), width=z)
        for rr in (13, 7):
            d.ellipse((c - rr * z, c - rr * z, c + rr * z, c + rr * z), outline=(255, 255, 255, 70 if st == "off" else 40), width=z)
        p = "fsw_%s.png" % st
        im.resize((size, size), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res, size

def led_strip(color, name):
    n = 26; z = 4; S = n * z; c = S / 2
    out = Image.new("RGBA", (n, n * 2), (0, 0, 0, 0))
    for k in (0, 1):
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        if k:
            g = Image.new("RGBA", (S, S), (0, 0, 0, 0)); ImageDraw.Draw(g).ellipse((c - 11 * z, c - 11 * z, c + 11 * z, c + 11 * z), fill=rgba(color, 170))
            im.alpha_composite(g.filter(ImageFilter.GaussianBlur(4 * z)))
        d = ImageDraw.Draw(im)
        d.ellipse((c - 6 * z, c - 6 * z, c + 6 * z, c + 6 * z), fill=(30, 30, 32, 255))
        col = lighten(color, 0.25) if k else darken(color, 0.65)
        d.ellipse((c - 4.5 * z, c - 4.5 * z, c + 4.5 * z, c + 4.5 * z), fill=rgba(col))
        if k: d.ellipse((c - 2.5 * z, c - 3.2 * z, c + 0.5 * z, c - 0.6 * z), fill=(255, 255, 255, 200))
        out.paste(im.resize((n, n), Image.LANCZOS), (0, k * n))
    p = "led_%s.png" % name; out.save(os.path.join(ART, p)); return "art/" + p, n

def clear_strip(r, name):
    size = 2 * r; out = Image.new("RGBA", (size, size * 64), (0, 0, 0, 0)); p = "%s.png" % name
    out.save(os.path.join(ART, p)); return "art/" + p

# ------------------------------------------------------------------ the faces
SEL_SPAN = {2: 60, 3: 90, 4: 135, 6: 225, 8: 270, 10: 270}
def sel_span(n): return SEL_SPAN.get(n, 270)

def body_mask(w, h, r=18):
    m = Image.new("L", (w * Z, h * Z), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * Z - 1, h * Z - 1), r * Z, fill=255); return m

def face(p, motif_fn):
    """the whole pedal: shadow, side jacks, painted body with its illustration and lettering. Returns an RGBA image at
    plugin size, with a margin M around the body, and M."""
    w, h = p["size"]; M = 22
    W, H = (w + 2 * M) * Z, (h + 2 * M) * Z
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((M * Z + 4 * Z, M * Z + 12 * Z, (M + w) * Z + 4 * Z, (M + h) * Z + 12 * Z), 20 * Z, fill=(0, 0, 0, 190))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10 * Z)))
    d = ImageDraw.Draw(img)
    for side in (0, 1):   # jacks on the sides
        x = M * Z - 9 * Z if side == 0 else (M + w) * Z
        for jy in (0.24, 0.42) if w < 500 else (0.3,):
            y = (M + h * jy) * Z
            d.rounded_rectangle((x, y - 11 * Z, x + 9 * Z, y + 11 * Z), 2 * Z, fill=(44, 44, 48, 255))
            d.rectangle((x + (2 * Z if side == 0 else 0), y - 7 * Z, x + (7 * Z if side == 0 else 7 * Z), y + 7 * Z), fill=(150, 152, 158, 255))
    # the body
    col = p["col"]
    body = vgrad(w * Z, h * Z, lighten(col, 0.10), darken(col, 0.12)).convert("RGBA")
    layer = Image.new("RGBA", (w * Z, h * Z), (0, 0, 0, 0))
    motif_fn(body, layer, p)
    body.alpha_composite(layer)
    body = apply_noise(body, 3.2, 0.6, seed=hash(p["key"]) & 0xffff)
    deco(body, p)
    m = body_mask(w, h)
    # a rim: lighter top-left, darker bottom-right
    rim = Image.new("RGBA", (w * Z, h * Z), (0, 0, 0, 0)); rd = ImageDraw.Draw(rim)
    rd.rounded_rectangle((Z, Z, w * Z - 2 * Z, h * Z - 2 * Z), 17 * Z, outline=(255, 255, 255, 70), width=2 * Z)
    rim2 = Image.new("RGBA", (w * Z, h * Z), (0, 0, 0, 0)); ImageDraw.Draw(rim2).rounded_rectangle((0, 0, w * Z - 1, h * Z - 1), 18 * Z, outline=(0, 0, 0, 150), width=2 * Z)
    body.alpha_composite(rim.filter(ImageFilter.GaussianBlur(1.2 * Z))); body.alpha_composite(rim2)
    img.paste(body, (M * Z, M * Z), m)
    return img.resize((w + 2 * M, h + 2 * M), Image.LANCZOS), M

WAVES = ("SINE", "TRI", "SQR", "RAMP", "RMP DN", "RMP UP", "RND")
def wave_glyph(d, x, y, kind, col):
    """a tiny waveform instead of a word (8 x 6 px)"""
    pts = {"SINE": [(t / 8.0 * 8 - 4, -3 * math.sin(t / 8.0 * 2 * math.pi)) for t in range(9)],
           "TRI": [(-4, 0), (-2, -3), (2, 3), (4, 0)], "SQR": [(-4, 3), (-4, -3), (0, -3), (0, 3), (4, 3), (4, -3)],
           "RAMP": [(-4, 3), (4, -3), (4, 3)], "RMP UP": [(-4, 3), (4, -3), (4, 3)], "RMP DN": [(-4, 3), (-4, -3), (4, 3)],
           "RND": [(-4, 1), (-2, 1), (-2, -3), (0, -3), (0, 2), (2, 2), (2, -1), (4, -1)]}[kind]
    d.line([((x + a) * Z, (y + b) * Z) for a, b in pts], fill=col, width=int(1.3 * Z), joint="curve")

def deco(body, p):
    """lettering: control labels, selector stops, toggle positions, section titles, the name, the type, our mark"""
    d = ImageDraw.Draw(body)
    ink = rgba(p["ink"]); dim = rgba(p["ink"], 170)
    w, h = p["size"]
    for c in p["ctl"]:
        x, y = c["x"], c["y"]
        if c["t"] == "knob":
            text(d, (x, y + c["r"] + 13), c["label"], "label", 11.2 if c["r"] < 26 else 12.0, ink, spacing=0.6)
        elif c["t"] == "rot":
            n = len(c["opts"]); span = sel_span(n); rr = c["r"] + 11
            for k, o in enumerate(c["opts"]):
                a = math.radians(-span / 2 + span * k / (n - 1))
                if n > 6 and 0 < k < n - 1: o = ""   # a long selector: dots, and its two ends named
                tx, ty = x + math.sin(a) * rr, y - math.cos(a) * rr
                d.ellipse(((x + math.sin(a) * (c["r"] + 3)) * Z - 1.3 * Z, (y - math.cos(a) * (c["r"] + 3)) * Z - 1.3 * Z,
                           (x + math.sin(a) * (c["r"] + 3)) * Z + 1.3 * Z, (y - math.cos(a) * (c["r"] + 3)) * Z + 1.3 * Z), fill=ink)
                sz = 8.6 if len(o) > 2 else 9.8
                ax = "l" if math.sin(a) > 0.35 else "r" if math.sin(a) < -0.35 else "m"
                ay = "s" if -math.cos(a) < -0.5 else "t" if -math.cos(a) > 0.5 else "m"
                if o in WAVES: wave_glyph(d, tx + math.sin(a) * 6, ty - math.cos(a) * 4, o, dim)
                elif o: text(d, (tx + math.sin(a) * 4, ty - math.cos(a) * 3), o, "label_sb", sz, dim, ax + ay)
            text(d, (x, y + c["r"] + 14 + (4 if n > 4 else 0)), c["label"], "label", 11.2, ink, spacing=0.6)
        else:   # toggle: name above, positions beside
            n = len(c["opts"])
            if not c.get("nolabel"): text(d, (x, y + 41) if p.get("tog_below") else (x, y - 41), c["label"], "label", 10.6, ink, spacing=0.5)
            ys = [y - 22, y + 22] if n == 2 else [y - 22, y, y + 22]
            for o, ty in zip(c["opts"], ys):
                text(d, (x + 18, ty), o, "label_sb", 8.6, dim, "lm")
    for f in p["fs"]:
        text(d, (f["x"], f["y"] + 37), f["label"], "label", 11.0, ink, spacing=0.7)
    for t, x, y in p.get("sections", []):
        text(d, (x, y), t, "label", 10, rgba(p["acc"]), spacing=1.4)
    nx, ny, nsz = p["name_at"]
    nink = rgba(p.get("name_ink", p["ink"]))
    text(d, (nx, ny), p["name"], p["font"], nsz, nink, "mm", stroke=0.0)
    tx, ty = p.get("type_at", (nx, ny + nsz * 0.75))
    text(d, (tx, ty), p["type"], "label_sb", 9.4, rgba(p.get("name_ink", p["ink"]), 190), "mm", spacing=1.3)
    mx, my = p.get("mark_at", (w / 2, h - 12))
    text(d, (mx, my), "Z-BOUTIQUE", "label_sb", 6.8, rgba(p.get("name_ink", p["ink"]), 120), "mm", spacing=2.2)
