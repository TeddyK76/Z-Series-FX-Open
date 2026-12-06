"""flat.py -- Z Stomp 3.1's flat, material-style drawing kit: solid surfaces, soft elevation shadows, one knob, one
button, one switch family. No textures, so every picture is a few flat colours (tiny PNGs) and the whole skin reads
as one design. Shared by tools/gen_ui.py."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import art_lib as A

S, ART = A.S, A.ART
s = A.s
GF = "/usr/share/fonts/truetype/google-fonts/"
def font(weight, px, z=S): return ImageFont.truetype(GF + "Poppins-%s.ttf" % weight, int(px * z))

# ---- palette (dark material)
BG = (20, 22, 25)
SURF = (31, 34, 39)
SURF2 = (43, 47, 53)
LINE = (60, 65, 72)
TXT = (232, 234, 237)
TXT2 = (150, 156, 163)
SCREEN = (9, 11, 14)
SCREEN_LINE = (40, 46, 54)
ACC = (142, 240, 255)          # the screens' cyan
ACC_DEEP = (18, 58, 68)
WARN = (255, 183, 77)          # lock / attention
WELL = (22, 24, 28)            # the dark round well every knob sits in
FAMILY = [(226, 112, 28), (190, 34, 30), (138, 196, 232), (64, 150, 78)]   # the four pedal colours, as accents
HEX = lambda c: "%02x%02x%02x" % tuple(c)

def rr(d, box, r, **kw): d.rounded_rectangle([int(v) for v in box], int(r), **kw)

def elevate(img, box, r, lift=4, blur=10, alpha=150):
    """a material elevation shadow under a rounded box (working-scale image, plugin coords)"""
    m = Image.new("L", img.size, 0)
    rr(ImageDraw.Draw(m), (s(box[0]), s(box[1] + lift), s(box[2]), s(box[3] + lift)), s(r), fill=alpha)
    img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0), m.filter(ImageFilter.GaussianBlur(s(blur))))

def card(img, box, r=14, fill=SURF, lift=3, outline=None):
    elevate(img, box, r, lift, 8, 120)
    d = ImageDraw.Draw(img)
    rr(d, [s(v) for v in box], s(r), fill=fill, outline=outline, width=s(1) if outline else 0)

def screen(img, box, r=10):
    """a flat display: near-black, a hairline edge"""
    d = ImageDraw.Draw(img)
    rr(d, [s(v) for v in box], s(r), fill=SCREEN, outline=SCREEN_LINE, width=s(1))

def rule(img, x0, y, x1, col=SCREEN_LINE):
    ImageDraw.Draw(img).line((s(x0), s(y), s(x1), s(y)), fill=col, width=s(1))

def family_dots(img, x, y, r=4, gap=12):
    d = ImageDraw.Draw(img)
    for k, c in enumerate(FAMILY):
        cx = x + k * gap
        d.ellipse((s(cx - r), s(y - r), s(cx + r), s(y + r)), fill=c)

def text(img, xy, t, weight="Bold", px=14, fill=TXT, anchor="mm", spacing=0):
    d = ImageDraw.Draw(img)
    f = font(weight, px)
    if not spacing:
        d.text((s(xy[0]), s(xy[1])), t, font=f, fill=fill, anchor=anchor); return
    # letter-spaced caps
    widths = [d.textlength(ch, font=f) for ch in t]
    total = sum(widths) + s(spacing) * (len(t) - 1)
    x = s(xy[0]) - (total / 2 if anchor[0] == "m" else total if anchor[0] == "r" else 0)
    for ch, wd in zip(t, widths):
        d.text((x, s(xy[1])), ch, font=f, fill=fill, anchor="l" + anchor[1]); x += wd + s(spacing)

def _sdk_look(): return os.environ.get("ZS_LOOK", "") == "sdk"

# ---- controls (each saved at its plugin size; drawn at z x for clean edges)
def knob_strip(r, name, frames=64, accent=(244, 246, 248)):
    """the one knob: a flat disc in a dark well, a hairline track and a value arc around it, a white pointer"""
    pad = 7; size = 2 * (r + pad); z = 4; Z = size * z; c = Z / 2
    out = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    well_r, arc_r, disc_r = (r + 6) * z, (r + 0.5) * z, (r - 5) * z
    for f in range(frames):
        im = Image.new("RGBA", (Z, Z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.ellipse((c - well_r, c - well_r, c + well_r, c + well_r), fill=WELL + (255,))
        box = (c - arc_r, c - arc_r, c + arc_r, c + arc_r)
        wd = max(2 * z, int(r * 0.11 * z))
        d.arc(box, 135, 405, fill=(255, 255, 255, 46), width=wd)
        v = f / (frames - 1)
        if v > 0.004: d.arc(box, 135, 135 + 270 * v, fill=accent + (255,), width=wd)
        d.ellipse((c - disc_r, c - disc_r, c + disc_r, c + disc_r), fill=SURF2 + (255,), outline=LINE + (255,), width=z)
        a = math.radians(135 + 270 * v)
        p0, p1 = disc_r * 0.28, disc_r * 0.82
        d.line((c + p0 * math.cos(a), c + p0 * math.sin(a), c + p1 * math.cos(a), c + p1 * math.sin(a)), fill=accent + (255,), width=max(2 * z, int(r * 0.1 * z)))
        out.paste(im.resize((size, size), Image.LANCZOS), (0, f * size))
    p = os.path.join(ART, "%s_strip.png" % name); out.save(p, optimize=True)
    return "art/%s_strip.png" % name

def _chevron(d, cx, cy, h, left, col, w):
    dx = h * 0.45
    pts = [(cx + dx * 0.5, cy - h / 2), (cx - dx * 0.5, cy), (cx + dx * 0.5, cy + h / 2)] if left else \
          [(cx - dx * 0.5, cy - h / 2), (cx + dx * 0.5, cy), (cx - dx * 0.5, cy + h / 2)]
    d.line(pts, fill=col, width=w, joint="curve")

def button(w, h, label, name, px=14):
    """a flat button: a rounded surface, a white label or chevron ("<" / ">"); pressed lifts to a lighter tone"""
    res = {}
    if _sdk_look():   # Z-Stomp Boutique 1.1: the MPC Plugin SDK's push button (tools/sdk_look.py)
        import sdk_look
        for st in ("off", "on"):
            p = "%s_%s.png" % (name, st); sdk_look.button(w, h, label, st == "on", px).save(os.path.join(ART, p)); res[st] = "art/" + p
        return res
    for st in ("off", "on"):
        z = 4; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        rr(d, (z, z, w * z - z, h * z - z), min(10, h // 2 - 2) * z, fill=(SURF2 if st == "off" else (70, 77, 86)) + (255,))
        col = (ACC if st == "on" else TXT) + (255,)
        if label in ("<", ">"): _chevron(d, w * z / 2, h * z / 2, h * z * 0.38, label == "<", col, int(2.6 * z))
        else: d.text((w * z / 2, h * z / 2), label, font=font("SemiBold" if os.path.exists(GF + "Poppins-SemiBold.ttf") else "Medium", px, z), fill=col, anchor="mm")
        p = "%s_%s.png" % (name, st); im.resize((w, h), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res

def arrow(w, h, left, name):
    """an arrow on the effect screen (2026-11, Z-Rack 4.4 / Z-FX-Nano 1.3): steps to the previous / next effect"""
    res = {}
    if _sdk_look():
        import sdk_look
        for st in ("off", "on"):
            p = "%s_%s.png" % (name, st); sdk_look.arrow(w, h, left, st == "on").save(os.path.join(ART, p)); res[st] = "art/" + p
        return res
    for st in ("off", "on"):
        z = 4; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        rr(d, (z, z, w * z - z, h * z - z), 8 * z, fill=((20, 24, 30) if st == "off" else ACC_DEEP) + (255,), outline=LINE + (255,), width=z)
        _chevron(d, w * z / 2, h * z / 2, min(w, h) * z * 0.5, left, (ACC if st == "on" else TXT) + (255,), int(3 * z))
        p = "%s_%s.png" % (name, st); im.resize((w, h), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res

def footswitch(r):
    """a flat footswitch: a dark ring, a round cap; pressed: a lighter cap"""
    res = {}; size = 2 * r + 12
    for st in ("off", "on"):
        z = 4; Z = size * z; c = Z / 2; im = Image.new("RGBA", (Z, Z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        R = (r + 4) * z; d.ellipse((c - R, c - R, c + R, c + R), fill=WELL + (255,))
        R2 = r * 0.78 * z; d.ellipse((c - R2, c - R2, c + R2, c + R2), fill=((58, 63, 70) if st == "off" else (92, 99, 108)) + (255,), outline=(84, 90, 98, 255), width=z)
        R3 = r * 0.3 * z; d.ellipse((c - R3, c - R3, c + R3, c + R3), outline=(110, 116, 124, 255), width=int(1.5 * z))
        p = "fsw_%s.png" % st; im.resize((size, size), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res, size

def leds(n=44):
    out = []
    for st in ("off", "on"):
        z = 4; Z = n * z; c = Z / 2; im = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
        if st == "on":
            yy, xx = np.mgrid[0:Z, 0:Z].astype(np.float32) - c
            a = np.clip(1.0 - np.sqrt(xx * xx + yy * yy) / (18 * z), 0, 1) ** 2 * 150
            im = Image.fromarray(np.dstack([np.full((Z, Z), 255, np.uint8), np.full((Z, Z), 82, np.uint8), np.full((Z, Z), 82, np.uint8), a.astype(np.uint8)]), "RGBA")
        d = ImageDraw.Draw(im); R = 7 * z
        d.ellipse((c - R, c - R, c + R, c + R), fill=((255, 82, 82) if st == "on" else (74, 26, 26)) + (255,))
        p = "led_%s.png" % st; im.resize((n, n), Image.LANCZOS).save(os.path.join(ART, p)); out.append("art/" + p)
    return out

def switch(w, h, labels, name):
    """a flat on/off switch: a pill; off: dim with the label left, on: cyan-deep with the knob right"""
    res = {}
    for st, lab in (("off", labels[0]), ("on", labels[1])):
        z = 4; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        rr(d, (z, z, w * z - z, h * z - z), (h // 2 - 1) * z, fill=(SURF2 if st == "off" else ACC_DEEP) + (255,))
        kr = (h // 2 - 6) * z; kx = (h // 2) * z if st == "off" else w * z - (h // 2) * z; ky = h * z / 2
        d.ellipse((kx - kr, ky - kr, kx + kr, ky + kr), fill=((120, 126, 134) if st == "off" else ACC) + (255,))
        tx = (w * z + h * z) / 2 if st == "off" else (w * z - h * z) / 2
        d.text((tx, ky), lab, font=font("Bold", 14.5, z), fill=(TXT2 if st == "off" else TXT) + (255,), anchor="mm")
        p = "%s_%s.png" % (name, st); im.resize((w, h), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res

def segment(w, h, name):
    res = {}
    for st in ("off", "on"):
        z = 4; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        rr(d, (z, z, w * z - z, h * z - z), 8 * z, fill=(SURF2 if st == "off" else ACC_DEEP) + (255,),
           outline=(ACC + (255,)) if st == "on" else None, width=int(1.5 * z) if st == "on" else 0)
        p = "seg_%s_%s.png" % (name, st); im.resize((w, h), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res

def lock(w, h, k):
    res = {}
    for st in ("off", "on"):
        z = 4; Wz, Hz = w * z, h * z; im = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        rr(d, (z, z, Wz - z, Hz - z), 9 * z, fill=(SURF2 if st == "off" else WARN) + (255,))
        ink = ((24, 18, 10) if st == "on" else TXT) + (255,)
        cx, cy = Wz * 0.32, Hz * 0.58
        rr(d, (cx - 6 * z, cy - 3 * z, cx + 6 * z, cy + 6 * z), 1.5 * z, fill=ink)
        if st == "on": d.arc((cx - 4 * z, cy - 10 * z, cx + 4 * z, cy - 1 * z), 180, 360, fill=ink, width=2 * z); d.line((cx - 4 * z, cy - 6 * z, cx - 4 * z, cy - 3 * z), fill=ink, width=2 * z); d.line((cx + 4 * z, cy - 6 * z, cx + 4 * z, cy - 3 * z), fill=ink, width=2 * z)
        else: d.arc((cx - 4 * z, cy - 13 * z, cx + 4 * z, cy - 4 * z), 180, 360, fill=ink, width=2 * z); d.line((cx + 4 * z, cy - 9 * z, cx + 4 * z, cy - 3 * z), fill=ink, width=2 * z)
        d.text((Wz * 0.68, Hz / 2), str(k + 1), font=font("Bold", 19, z), fill=ink, anchor="mm")
        p = "lock%d_%s.png" % (k + 1, st); im.resize((w, h), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res

def rows(w, h):
    res = {}
    for st in ("off", "on"):
        z = 3; Wz, Hz = w * z, h * z; im = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        rr(d, (0, 0, Wz - 1, Hz - 1), 8 * z, fill=((27, 30, 34) if st == "off" else (24, 48, 56)) + (255,))
        if st == "on": rr(d, (0, 0, 5 * z, Hz - 1), 2 * z, fill=ACC + (255,))
        p = "row_%s.png" % st; im.resize((w, h), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res

def swatch(w, h, col, k):
    res = {}
    for st in ("off", "on"):
        z = 4; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        rr(d, (4 * z, 4 * z, w * z - 4 * z, h * z - 4 * z), 8 * z, fill=tuple(col) + (255,), outline=(255, 255, 255, 40), width=z)
        if st == "on": rr(d, (z, z, w * z - z, h * z - z), 10 * z, outline=(255, 255, 255, 255), width=3 * z)
        p = "swatch%d_%s.png" % (k, st); im.resize((w, h), Image.LANCZOS).save(os.path.join(ART, p)); res[st] = "art/" + p
    return res
