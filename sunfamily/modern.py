"""modern.py -- five redesign drafts for the Solid-Sun Amplifier and the Bon-Fire Distortion Unit, in the manner of
current plugin UIs (all original artwork, no maker's marks). MODERN=<name> when running a gen_ui.py; amp_theme.apply()
hands over to apply() here, which repaints the shared look (sunfamily) and the art_lib buttons, and recolor_layout()
fixes the colours written into layout.conf.

  SLATE   flat charcoal, cards with hairline borders, ring knobs with an amber value arc
  STUDIO  brushed aluminium faceplate on black anodised ends, machined knobs, engraved black print, amber VFD screens
  NEON    deep indigo glass, glowing cyan-to-magenta value arcs, soft light blooms
  FORGE   hammered gunmetal, heavy knurled knobs over an ember glow, molten-orange accents
  ARCTIC  light, clean off-white chassis, dark inset screens, white knobs with a thin red-orange arc"""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import sunfamily as SF

s, to_img = SF.s, SF.to_img
GF = "/usr/share/fonts/truetype/google-fonts/"

T = {
    "SLATE": dict(outer=(12, 13, 16), frame=(36, 39, 46), edge=(58, 62, 72), panel=(27, 29, 34), panel2=(22, 24, 28),
                  ink=(226, 230, 236), dim=(132, 138, 150), acc=(255, 166, 52), acc2=(255, 120, 40), disp=(255, 176, 70),
                  rec=(19, 21, 25), rec_edge=(50, 54, 62), lcd=(11, 12, 15), lcd_edge=(56, 60, 70), knob="arc", seg_on_tx="1a1208"),
    "STUDIO": dict(outer=(16, 16, 18), frame=(22, 22, 24), edge=(70, 72, 76), panel=(200, 203, 208), panel2=(186, 189, 194),
                   ink=(22, 22, 26), dim=(84, 86, 92), acc=(226, 98, 24), acc2=(250, 150, 40), disp=(255, 168, 60),
                   rec=(30, 31, 34), rec_edge=(120, 122, 128), lcd=(14, 10, 6), lcd_edge=(20, 20, 22), knob="machined", seg_on_tx="1c1a17"),
    "NEON": dict(outer=(8, 6, 18), frame=(30, 22, 58), edge=(84, 64, 150), panel=(18, 14, 38), panel2=(24, 18, 50),
                 ink=(238, 234, 255), dim=(150, 140, 200), acc=(70, 226, 255), acc2=(255, 70, 190), disp=(110, 232, 255),
                 rec=(12, 10, 28), rec_edge=(90, 70, 170), lcd=(8, 6, 22), lcd_edge=(70, 200, 255), knob="neon", seg_on_tx="ffffff"),
    "FORGE": dict(outer=(10, 9, 8), frame=(46, 44, 42), edge=(90, 86, 80), panel=(38, 37, 36), panel2=(30, 29, 28),
                  ink=(236, 228, 214), dim=(150, 140, 126), acc=(255, 98, 22), acc2=(255, 196, 64), disp=(255, 140, 40),
                  rec=(16, 15, 14), rec_edge=(96, 90, 82), lcd=(12, 8, 6), lcd_edge=(80, 76, 70), knob="forge", seg_on_tx="1a0c04"),
    "ARCTIC": dict(outer=(196, 196, 192), frame=(220, 219, 214), edge=(170, 168, 162), panel=(238, 237, 233), panel2=(228, 227, 222),
                   ink=(30, 32, 38), dim=(120, 122, 130), acc=(232, 74, 40), acc2=(246, 140, 60), disp=(255, 150, 80),
                   rec=(36, 38, 44), rec_edge=(200, 198, 192), lcd=(28, 30, 36), lcd_edge=(190, 188, 182), knob="arctic", seg_on_tx="ffffff"),
    # ---- the second five
    "CARBON": dict(outer=(8, 8, 9), frame=(30, 30, 32), edge=(64, 64, 68), panel=(24, 24, 26), panel2=(18, 18, 20),
                   ink=(236, 236, 238), dim=(130, 130, 136), acc=(232, 36, 44), acc2=(255, 110, 70), disp=(255, 80, 70),
                   rec=(14, 14, 16), rec_edge=(60, 60, 66), lcd=(10, 10, 12), lcd_edge=(70, 70, 76), knob="arc", seg_on_tx="ffffff"),
    "WALNUT": dict(outer=(14, 11, 9), frame=(40, 30, 22), edge=(90, 70, 50), panel=(30, 29, 28), panel2=(84, 52, 32),
                   ink=(234, 222, 196), dim=(160, 146, 120), acc=(212, 168, 82), acc2=(236, 200, 120), disp=(240, 190, 100),
                   rec=(18, 17, 16), rec_edge=(120, 100, 64), lcd=(14, 11, 8), lcd_edge=(120, 100, 64), knob="brass", seg_on_tx="1a1208"),
    "PHOSPHOR": dict(outer=(4, 8, 6), frame=(16, 30, 22), edge=(40, 90, 60), panel=(8, 14, 11), panel2=(10, 20, 15),
                     ink=(170, 255, 196), dim=(70, 150, 100), acc=(60, 255, 130), acc2=(180, 255, 90), disp=(90, 255, 150),
                     rec=(4, 10, 7), rec_edge=(40, 110, 70), lcd=(3, 8, 5), lcd_edge=(60, 220, 120), knob="phosphor", seg_on_tx="03140a"),
    "OXBLOOD": dict(outer=(12, 6, 6), frame=(34, 18, 18), edge=(90, 50, 46), panel=(92, 22, 26), panel2=(70, 16, 20),
                    ink=(244, 230, 204), dim=(214, 180, 160), acc=(240, 196, 120), acc2=(255, 226, 160), disp=(255, 196, 110),
                    rec=(28, 10, 12), rec_edge=(160, 110, 90), lcd=(16, 6, 6), lcd_edge=(150, 104, 84), knob="cream", seg_on_tx="1c1a17"),
    "TITANIUM": dict(outer=(10, 12, 15), frame=(42, 47, 55), edge=(88, 96, 108), panel=(52, 57, 66), panel2=(40, 44, 52),
                     ink=(226, 236, 248), dim=(140, 152, 170), acc=(90, 190, 255), acc2=(170, 230, 255), disp=(130, 210, 255),
                     rec=(22, 25, 30), rec_edge=(96, 106, 120), lcd=(10, 14, 20), lcd_edge=(100, 160, 210), knob="led", seg_on_tx="06121e"),
}
NAME = os.environ.get("MODERN", "").upper()
VINTAGE_PARTS = ("STUDIO", "FORGE", "WALNUT", "OXBLOOD")   # keep the family's chrome switches, buttons and lamps
P = T.get(NAME)
FONT_UI = GF + "Poppins-SemiBold.ttf" if os.path.exists(GF + "Poppins-SemiBold.ttf") else GF + "Poppins-Bold.ttf"
def _f(path, px): return ImageFont.truetype(path, max(1, int(px * SF.S)))

def lerp(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

# ------------------------------------------------------------------ surfaces
def surface(w, h, seed=3):
    """the main panel, full canvas size"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    base = np.array(P["panel"], np.float32)
    if NAME == "STUDIO":
        img = SF.brushed(w, h, tuple(int(c * 1.06) for c in P["panel"]), tuple(int(c * 0.86) for c in P["panel"]), seed=seed, streak=10, sheen=0.6, grain=1.6)
        return img.convert("RGB")
    if NAME == "NEON":
        g1 = np.exp(-(((x / w - 0.18) / 0.35) ** 2 + ((y / h - 0.1) / 0.5) ** 2))
        g2 = np.exp(-(((x / w - 0.8) / 0.4) ** 2 + ((y / h - 0.95) / 0.5) ** 2))
        rgb = base[None, None, :] + g1[..., None] * np.array([40, 6, 46]) + g2[..., None] * np.array([0, 30, 50])
        return to_img(rgb + SF.noise(w, h, ((2, 1.0),), seed)[..., None] * 3)
    if NAME == "FORGE":
        n = SF.noise(w, h, ((3, 1.0), (9, 0.8), (30, 0.6)), seed)
        ham = SF.noise(w, h, ((14, 1.0), (22, 0.7)), seed + 5)
        lum = base[None, None, :] + (n * 10 + np.abs(ham) * 16 - 6)[..., None] + (12 * (1 - y / h))[..., None]
        return to_img(lum)
    if NAME == "CARBON":   # a twill weave
        u, v = (x + y) / 9.0, (x - y) / 9.0
        weave = np.where((np.floor(u) + np.floor(v)) % 2 == 0, np.sin(u * math.pi) ** 2, np.sin(v * math.pi) ** 2)
        lum = base[None, None, :] + (weave * 12 - 4)[..., None] + (8 * (1 - y / h))[..., None]
        return to_img(lum)
    if NAME == "PHOSPHOR":   # a faint scope graticule
        grid = ((np.mod(x, s(40)) < s(1)) | (np.mod(y, s(40)) < s(1))).astype(np.float32)
        scan = 0.5 + 0.5 * np.sin(y * math.pi / s(2))
        rgb = base[None, None, :] + grid[..., None] * np.array([4, 18, 9]) + (scan * 2)[..., None]
        return to_img(rgb)
    if NAME == "OXBLOOD":   # pebbled leatherette
        n = SF.noise(w, h, ((2, 1.0), (5, 0.7)), seed)
        lum = base[None, None, :] * (1 + 0.09 * n[..., None] + 0.06 * (1 - y / h)[..., None])
        return to_img(lum)
    if NAME == "TITANIUM":
        img = SF.brushed(w, h, tuple(int(c * 1.12) for c in P["panel"]), tuple(int(c * 0.9) for c in P["panel"]), seed=seed, streak=6, sheen=0.4, grain=1.2)
        return img.convert("RGB")
    shade = 1.0 + 0.04 * (1 - y / h)
    n = SF.noise(w, h, ((2, 1.0),), seed) * (2.5 if NAME == "ARCTIC" else 2.0)
    return to_img(base[None, None, :] * shade[..., None] + n[..., None])

def cabinet(W, H, box, plate, rails_on=True, round_=22, plate_round=7, seed=3, caps=False):
    Wz, Hz = s(W), s(H)
    img = Image.new("RGBA", (Wz, Hz), P["outer"] + (255,))
    b = tuple(s(v) for v in box)
    sh = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(sh).rounded_rectangle((b[0] + s(2), b[1] + s(6), b[2] + s(2), b[3] + s(6)), s(round_), fill=170)
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(8))))
    d = ImageDraw.Draw(img)
    if NAME == "STUDIO":   # black anodised end caps, the faceplate between them
        d.rounded_rectangle(b, s(round_ * 0.6), fill=P["frame"] + (255,), outline=P["edge"] + (255,), width=s(1))
    else:
        d.rounded_rectangle(b, s(round_ * 0.6), fill=P["frame"] + (255,), outline=P["edge"] + (255,), width=s(1))
    paint_plate(img, plate, plate_round, seed)
    return img

def paint_plate(img, plate, r=7, seed=11):
    p = tuple(s(v) for v in plate)
    fm = Image.new("L", img.size, 0); ImageDraw.Draw(fm).rounded_rectangle(p, s(r + 3), fill=255)
    img.paste(surface(img.size[0], img.size[1], seed), (0, 0), fm)
    d = ImageDraw.Draw(img)
    if NAME == "STUDIO":   # machined edge on the faceplate, four cap screws
        d.rounded_rectangle(p, s(r + 3), outline=(240, 242, 246, 255), width=s(1.5))
        for sx, sy in ((plate[0] + 12, plate[1] + 12), (plate[2] - 12, plate[1] + 12), (plate[0] + 12, plate[3] - 12), (plate[2] - 12, plate[3] - 12)):
            if plate[2] - plate[0] < 400: break
            d.ellipse((s(sx - 5), s(sy - 5), s(sx + 5), s(sy + 5)), fill=(150, 152, 158, 255), outline=(70, 72, 78, 255), width=s(1))
            d.line((s(sx - 3), s(sy - 3), s(sx + 3), s(sy + 3)), fill=(60, 62, 68, 255), width=s(1.2))
    else:
        d.rounded_rectangle(p, s(r + 3), outline=P["edge"] + (255,), width=s(1))
    if plate[2] > 1100:   # the badge column as its own card
        x0, y0, x1, y1 = 1058, plate[1] + 10, plate[2] - 10, plate[3] - 10
        card(img, (x0, y0, x1, y1), P["panel2"])

def card(img, box, fill, r=10):
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(img)
    if NAME == "NEON":
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(r), fill=(255, 255, 255, 14), outline=(160, 140, 255, 70), width=s(1))
        img.alpha_composite(lay); return
    if NAME == "FORGE":
        d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(r), fill=fill + (255,), outline=(70, 66, 60, 255), width=s(1))
        for yy in range(y0 + 10, y1 - 6, 14):   # diamond plate
            for xx in range(x0 + 10 + ((yy - y0) // 14 % 2) * 7, x1 - 6, 14):
                d.polygon([(s(xx), s(yy - 3)), (s(xx + 5), s(yy)), (s(xx), s(yy + 3)), (s(xx - 5), s(yy))], fill=(52, 50, 48, 255))
        return
    if NAME == "STUDIO":
        d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(r), outline=(150, 152, 158, 255), width=s(1)); return
    if NAME == "WALNUT":   # an oiled walnut cheek
        w_, h_ = s(x1 - x0), s(y1 - y0)
        yy, xx = np.mgrid[0:h_, 0:w_].astype(np.float32)
        n = SF.noise(w_, h_, ((3, 1.0), (12, 0.6)), 21)
        grain = np.sin(xx / s(3.2) + 6 * n + 2.5 * np.sin(yy / s(60))) * 0.5 + 0.5
        lum = np.array(P["panel2"], np.float32)[None, None, :] * (0.72 + 0.4 * grain[..., None]) + (n * 10)[..., None]
        m = Image.new("L", (w_, h_), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w_ - 1, h_ - 1), s(r), fill=255)
        img.paste(to_img(lum), (s(x0), s(y0)), m)
        ImageDraw.Draw(img).rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(r), outline=(40, 26, 16, 255), width=s(1)); return
    if NAME == "CARBON":
        d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(r), fill=fill + (255,), outline=P["acc"] + (255,), width=s(1.2)); return
    d.rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), s(r), fill=fill + (255,), outline=P["edge"] + (255,), width=s(1))

def stripes(img, x0, x1, y, gap=5, h=3, slant=0):
    """the family's four colour lines become one thin accent rule"""
    d = ImageDraw.Draw(img)
    yy = y + gap * 1.5
    if NAME == "STUDIO":
        d.line((s(x0), s(yy), s(x1), s(yy)), fill=(110, 112, 118, 255), width=s(1))
        d.line((s(x0), s(yy + 1), s(x1), s(yy + 1)), fill=(240, 242, 246, 255), width=s(1)); return
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    n = 60
    for k in range(n):   # fades out to the right
        t = k / n
        col = lerp(P["acc"], P["acc2"], t) if NAME in ("NEON", "FORGE") else P["acc"]
        xa, xb = x0 + (x1 - x0) * t, x0 + (x1 - x0) * (t + 1 / n) + 1
        ld.rectangle((s(xa), s(yy), s(xb), s(yy + 2)), fill=col + (int(255 * (1 - t) ** 1.3),))
    img.alpha_composite(lay)

def vstripes(img, x, y0, y1, gap=5, w=3):
    d = ImageDraw.Draw(img)
    n = 80
    for k in range(n):
        t = k / n
        col = lerp(P["acc2"], P["acc"], t)
        d.rectangle((s(x + gap), s(y0 + (y1 - y0) * t), s(x + gap + 4), s(y0 + (y1 - y0) * (t + 1 / n) + 1)), fill=col + (255,))

def emblem(img, cx, cy, r, variant="sun", plate=None):
    plate = P["panel2"] if NAME != "NEON" else (26, 20, 52)
    cx, cy, r = s(cx), s(cy), s(r)
    disc = Image.new("L", img.size, 0); ImageDraw.Draw(disc).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    band = (2 * r) / 7
    for k in range(7):
        ld.rectangle((cx - r, cy - r + k * band, cx + r, cy - r + (k + 1) * band), fill=lerp(P["acc2"], P["acc"], k / 6) + (255,))
    if variant == "sun":
        for k in range(3, 7):
            yy = cy - r + k * band - s(1.5)
            ld.rectangle((cx - r, yy, cx + r, yy + s(1.2 + 0.9 * (k - 3))), fill=plate + (255,))
    else:
        pts = []
        for i in range(61):
            t = i / 60.0
            x = cx - r * 0.55 + t * r * 1.1
            tip = 0.35 + 0.55 * abs(math.sin(t * math.pi * 1.5)) ** 1.6
            pts.append((x, cy + r * 0.95 - r * 1.55 * tip * math.sin(t * math.pi) ** 0.6))
        pts += [(cx + r * 0.55, cy + r * 1.1), (cx - r * 0.55, cy + r * 1.1)]
        ld.polygon(pts, fill=plate + (255,))
    if NAME in ("NEON", "PHOSPHOR"):
        glow = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(glow).ellipse((cx - r * 1.2, cy - r * 1.2, cx + r * 1.2, cy + r * 1.2), fill=P["acc2"] + (90,))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(s(14))))
    img.paste(lay, (0, 0), Image.composite(lay.split()[3], Image.new("L", img.size, 0), disc))

def silk(img, xy, text, px=16, fill=None, anchor="mm", f=None):
    if fill is None or fill in ((34, 30, 28), SF.INK): fill = P["ink"]
    elif fill == (190, 52, 30): fill = P["acc"]
    ImageDraw.Draw(img).text((s(xy[0]), s(xy[1])), text, font=f or SF.LAB(px), fill=tuple(fill) + (255,), anchor=anchor)

def lcd(img, box, r=6):
    x0, y0, x1, y1 = [s(v) for v in box]
    d = ImageDraw.Draw(img)
    if NAME == "STUDIO":   # a VFD window in a black bezel
        d.rounded_rectangle((x0 - s(6), y0 - s(6), x1 + s(6), y1 + s(6)), s(r + 4), fill=(18, 18, 20, 255), outline=(240, 242, 246, 255), width=s(1))
        d.rounded_rectangle((x0, y0, x1, y1), s(r), fill=P["lcd"] + (255,))
        hl = Image.new("L", img.size, 0); ImageDraw.Draw(hl).rectangle((x0, y0, x1, y0 + (y1 - y0) // 2), fill=10)
        img.paste((255, 255, 255), (0, 0), hl); return
    if NAME in ("NEON", "PHOSPHOR", "TITANIUM"):
        glow = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(glow).rounded_rectangle((x0, y0, x1, y1), s(r + 2), outline=P["acc"] + (160 if NAME != "TITANIUM" else 90,), width=s(3))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(s(6))))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((x0, y0, x1, y1), s(r + 2), fill=P["lcd"] + (255,), outline=P["acc"] + (200,), width=s(1.2)); return
    sh = Image.new("L", img.size, 0); ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + s(2), x1, y1 + s(4)), s(r + 2), fill=90 if NAME != "ARCTIC" else 60)
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(4))))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0, y0, x1, y1), s(r + 2), fill=P["lcd"] + (255,), outline=P["lcd_edge"] + (255,), width=s(1))

def recess(img, box, r=8):
    x0, y0, x1, y1 = [s(v) for v in box]
    d = ImageDraw.Draw(img)
    if NAME == "NEON":
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).rounded_rectangle((x0, y0, x1, y1), s(r), fill=(0, 0, 10, 120), outline=(140, 120, 255, 80), width=s(1))
        img.alpha_composite(lay); return
    d.rounded_rectangle((x0, y0, x1, y1), s(r), fill=P["rec"] + (255,), outline=P["rec_edge"] + (255,), width=s(1))

def knob_scale(img, cx, cy, r, numbers=True, n=11, labels=None):
    d = ImageDraw.Draw(img)
    f = SF.LAB(12 if r > 36 else 10)
    tick = P["dim"] if P["knob"] != "machined" else P["ink"]
    for k in range(n):
        a = math.radians(-135 + 270 * k / (n - 1) - 90)
        if P["knob"] == "led": pass
        elif P["knob"] in ("machined", "forge", "brass", "cream"):   # printed ticks outside the knob
            r0, r1 = s(r + 6), s(r + (12 if (k % 5 == 0 or n != 11) else 8))
            d.line((s(cx) + r0 * math.cos(a), s(cy) + r0 * math.sin(a), s(cx) + r1 * math.cos(a), s(cy) + r1 * math.sin(a)), fill=tick + (255,), width=s(1.6))
        elif k in (0, n - 1) or n != 11:   # ring knobs: the arc is the scale; just end dots (and step dots)
            rd = s(r + 11)
            d.ellipse((s(cx) + rd * math.cos(a) - s(1.6), s(cy) + rd * math.sin(a) - s(1.6), s(cx) + rd * math.cos(a) + s(1.6), s(cy) + rd * math.sin(a) + s(1.6)), fill=tick + (255,))
        if numbers and n == 11 and (r > 36 or k % 5 == 0):
            rt = s(r + 22)
            d.text((s(cx) + rt * math.cos(a), s(cy) + rt * math.sin(a)), str(k), font=f, fill=P["dim"] + (255,), anchor="mm")
    for frac, t in (labels or []):
        a = math.radians(-135 + 270 * frac - 90)
        rt = s(r + 24)
        d.text((s(cx) + rt * math.cos(a), s(cy) + rt * math.sin(a)), t, font=SF.LAB(12), fill=P["dim"] + (255,), anchor="mm")

def knob_shadow(img, cx, cy, r, alpha=120):
    sh = Image.new("L", img.size, 0)
    if NAME == "FORGE":   # an ember glow under the knob
        ImageDraw.Draw(sh).ellipse((s(cx - r - 6), s(cy - r - 2), s(cx + r + 6), s(cy + r + 10)), fill=110)
        img.paste((255, 80, 10), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(9))))
        return
    if NAME in ("NEON", "PHOSPHOR"): return
    ImageDraw.Draw(sh).ellipse((s(cx - r + 2), s(cy - r + 5), s(cx + r + 3), s(cy + r + 9)), fill=int(alpha * (0.6 if NAME == "ARCTIC" else 1)))
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(s(5))))

# ------------------------------------------------------------------ knobs
def _arc(d, c, rad, a0, a1, col, width):
    if a1 - a0 < 0.5: return
    d.arc((c - rad, c - rad, c + rad, c + rad), a0 - 90, a1 - 90, fill=col, width=int(width))

def knob_strip(r, frames=64, pad=8, sweep=270.0):
    size = 2 * (r + pad); z = 4; Z = size * z; c = Z / 2; R = r * z
    y, x = np.mgrid[0:Z, 0:Z].astype(np.float32) - c
    rr = np.sqrt(x * x + y * y); th = np.arctan2(y, x); LA = math.radians(-120)
    st = P["knob"]
    if st == "machined":   # black satin cap, a machined silver skirt, white index line
        rb = R * 0.98; rc = R * 0.74
        skirt = 150 + 70 * np.cos(2 * (th - LA)) + 20 * np.cos(th * 90) * 0.3
        cap = 30 + 18 * np.cos(th - LA) * np.clip(rr / rc, 0, 1) - 6 * (rr / rc)
        lum = np.where(rr < rc, cap, skirt)
        rgb = np.stack([lum, lum + 1, lum + 4], -1)
        alpha = np.clip((rb - rr) / 1.2 + 0.5, 0, 1) * 255
        body = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
        ImageDraw.Draw(body).ellipse((c - rc, c - rc, c + rc, c + rc), outline=(10, 10, 12, 255), width=z)
        ptr = lambda dd, a: dd.line((c + rc * 0.15 * math.cos(a), c + rc * 0.15 * math.sin(a), c + rc * 0.95 * math.cos(a), c + rc * 0.95 * math.sin(a)), fill=(250, 250, 250, 255), width=int(max(3, r * 0.09) * z))
        arc = None
    elif st == "forge":   # heavy knurled gunmetal with a molten pointer
        rb = R * 0.98; rc = R * 0.62
        knurl = 0.5 + 0.5 * np.cos(th * 56)
        side = 46 + 30 * np.cos(th - LA) + 16 * (knurl - 0.5)
        cap = 58 + 34 * np.cos(th - LA) * np.clip(rr / rc, 0, 1)
        lum = np.where(rr < rc, cap, side)
        rgb = np.stack([lum + 2, lum, lum - 2], -1)
        alpha = np.clip((rb - rr) / 1.2 + 0.5, 0, 1) * 255
        body = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
        ImageDraw.Draw(body).ellipse((c - rc, c - rc, c + rc, c + rc), outline=(20, 18, 16, 255), width=z)
        def ptr(dd, a):
            dd.line((c + rc * 0.2 * math.cos(a), c + rc * 0.2 * math.sin(a), c + rb * 0.92 * math.cos(a), c + rb * 0.92 * math.sin(a)), fill=(255, 150, 40, 255), width=int(max(3, r * 0.1) * z))
            dd.line((c + rc * 0.3 * math.cos(a), c + rc * 0.3 * math.sin(a), c + rb * 0.88 * math.cos(a), c + rb * 0.88 * math.sin(a)), fill=(255, 230, 160, 255), width=int(max(1, r * 0.035) * z))
        arc = None
    elif st in ("brass", "cream"):   # a black base with a brass cap / a cream bakelite skirt knob
        rb = R * 0.98; rc = R * 0.66
        if st == "brass":
            side = 26 + 14 * np.cos(th - LA) + 6 * np.cos(th * 40)
            capl = 0.75 + 0.35 * np.cos(2 * (th - LA)) * np.clip(rr / rc, 0, 1) - 0.15 * (rr / rc)
            cap_rgb = np.stack([212 * capl, 168 * capl, 82 * capl], -1)
            side_rgb = np.stack([side, side, side + 2], -1)
        else:
            side = 0.82 + 0.18 * np.cos(th - LA)
            capl = 0.92 + 0.1 * np.cos(th - LA) * np.clip(rr / rc, 0, 1)
            cap_rgb = np.stack([240 * capl, 228 * capl, 200 * capl], -1)
            side_rgb = np.stack([226 * side, 212 * side, 182 * side], -1)
        rgb = np.where((rr < rc)[..., None], cap_rgb, side_rgb)
        alpha = np.clip((rb - rr) / 1.2 + 0.5, 0, 1) * 255
        body = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
        ImageDraw.Draw(body).ellipse((c - rc, c - rc, c + rc, c + rc), outline=(30, 24, 14, 255) if st == "brass" else (150, 136, 110, 255), width=z)
        pc = (24, 18, 10, 255) if st == "brass" else (40, 14, 14, 255)
        ptr = lambda dd, a: dd.line((c + rc * 0.2 * math.cos(a), c + rc * 0.2 * math.sin(a), c + rb * 0.94 * math.cos(a), c + rb * 0.94 * math.sin(a)), fill=pc, width=int(max(3, r * 0.09) * z))
        arc = None
    elif st == "led":   # a smoked knob inside a ring of LED dots that light up to the value
        rb = R * 0.74
        lum = 40 - 14 * (y / rb + 1) / 2 + 8 * np.cos(th - LA) * (rr / rb)
        rgb = np.stack([lum, lum + 4, lum + 10], -1)
        alpha = np.clip((rb - rr) / 1.2 + 0.5, 0, 1) * 255
        body = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
        ImageDraw.Draw(body).ellipse((c - rb, c - rb, c + rb, c + rb), outline=(110, 120, 136, 255), width=z)
        ptr = lambda dd, a: dd.ellipse((c + rb * 0.72 * math.cos(a) - 2.5 * z, c + rb * 0.72 * math.sin(a) - 2.5 * z, c + rb * 0.72 * math.cos(a) + 2.5 * z, c + rb * 0.72 * math.sin(a) + 2.5 * z), fill=(240, 248, 255, 255))
        arc = "dots"
    else:   # ring knobs: a body inside a value arc
        rb = R * 0.80
        if st == "arctic":
            lum = 250 - 18 * (y / rb + 1) / 2 + 4 * np.cos(th - LA) * (rr / rb)
            rgb = np.stack([lum, lum, lum - 2], -1)
        elif st == "neon":
            lum = 22 + 16 * np.clip(-y / rb, 0, 1)
            rgb = np.stack([lum, lum * 0.8, lum * 1.9], -1)
        elif st == "phosphor":
            lum = 10 + 10 * np.clip(-y / rb, 0, 1)
            rgb = np.stack([lum * 0.6, lum * 1.6, lum], -1)
        else:
            lum = 54 - 16 * (y / rb + 1) / 2 + 6 * np.cos(th - LA) * (rr / rb)
            rgb = np.stack([lum, lum + 2, lum + 7], -1)
        alpha = np.clip((rb - rr) / 1.2 + 0.5, 0, 1) * 255
        body = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
        bd = ImageDraw.Draw(body)
        bd.ellipse((c - rb, c - rb, c + rb, c + rb), outline=((206, 204, 198, 255) if st == "arctic" else (16, 16, 20, 255) if st not in ("neon", "phosphor") else (110, 90, 200, 160) if st == "neon" else (60, 200, 110, 200)), width=z)
        ink = (34, 36, 42, 255) if st == "arctic" else (245, 245, 250, 255)
        ptr = lambda dd, a: dd.line((c + rb * 0.45 * math.cos(a), c + rb * 0.45 * math.sin(a), c + rb * 0.88 * math.cos(a), c + rb * 0.88 * math.sin(a)), fill=ink, width=int(max(3, r * 0.08) * z))
        arc = R * 0.97
    out = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    track = {"arctic": (214, 212, 206, 255), "neon": (50, 40, 100, 255), "phosphor": (16, 50, 30, 255)}.get(st, (52, 56, 64, 255))
    for f in range(frames):
        t = f / (frames - 1)
        a_deg = -sweep / 2 + sweep * t
        fr = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
        if arc == "dots":
            dd = ImageDraw.Draw(fr); nd = 21; rd = R * 0.92; dr = max(1.6, r * 0.045) * z
            lit = Image.new("RGBA", (Z, Z), (0, 0, 0, 0)); ld = ImageDraw.Draw(lit)
            for k in range(nd):
                a = math.radians(-sweep / 2 + sweep * k / (nd - 1) - 90)
                px, py = c + rd * math.cos(a), c + rd * math.sin(a)
                on = k / (nd - 1) <= t + 1e-6
                (ld if on else dd).ellipse((px - dr, py - dr, px + dr, py + dr), fill=(P["acc"] + (255,)) if on else (58, 64, 76, 255))
            fr.alpha_composite(lit.filter(ImageFilter.GaussianBlur(2.5 * z))); fr.alpha_composite(lit)
        elif arc is not None:
            ad = ImageDraw.Draw(fr)
            wa = max(3.0, r * 0.09) * z
            _arc(ad, c, arc, -sweep / 2, sweep / 2, track, wa)
            if st in ("neon", "phosphor"):
                gl = Image.new("RGBA", (Z, Z), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
                steps = max(1, int(24 * t))
                for k in range(steps):
                    a0 = -sweep / 2 + sweep * t * k / steps; a1 = -sweep / 2 + sweep * t * (k + 1) / steps + 0.6
                    _arc(gd, c, arc, a0, a1, lerp(P["acc"], P["acc2"], (k + 0.5) / 24) + (255,), wa * 1.1)
                fr.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3 * z)))
                fr.alpha_composite(gl)
            else:
                _arc(ad, c, arc, -sweep / 2, a_deg, P["acc"] + (255,), wa)
        fr.alpha_composite(body)
        ptr(ImageDraw.Draw(fr), math.radians(a_deg - 90))
        out.paste(fr.resize((size, size), Image.LANCZOS), (0, f * size))
    return out

# ------------------------------------------------------------------ switches, keys, lamps
def jewel_toggle(w, h, col, vertical=False):
    """a modern switch: a pill track with a sliding thumb, a small lamp in the switch's own colour"""
    if NAME in VINTAGE_PARTS: return _orig["jewel_toggle"](w, h, col, vertical)
    res = {}
    for st in ("off", "on"):
        z = 4; Wz, Hz = w * z, h * z
        img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        on = st == "on"
        tw, th_ = (min(Wz * 0.8, 52 * z), 26 * z) if not vertical else (26 * z, min(Hz * 0.55, 46 * z))
        cx, cy = Wz / 2, Hz / 2 if not vertical else Hz * 0.62
        x0, y0, x1, y1 = cx - tw / 2, cy - th_ / 2, cx + tw / 2, cy + th_ / 2
        off_track = (210, 208, 202) if NAME == "ARCTIC" else (48, 44, 70) if NAME == "NEON" else (20, 50, 32) if NAME == "PHOSPHOR" else (50, 54, 62)
        tcol = col if on else off_track
        if on:
            g = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(g).rounded_rectangle((x0, y0, x1, y1), th_ / 2 if not vertical else tw / 2, fill=150)
            img.paste(col + (255,), (0, 0), g.filter(ImageFilter.GaussianBlur(5 * z)))
            d = ImageDraw.Draw(img)
        d.rounded_rectangle((x0, y0, x1, y1), (th_ if not vertical else tw) / 2, fill=tcol + (255,))
        kr = (th_ if not vertical else tw) / 2 - 3 * z
        if not vertical: kx, ky = (x1 - kr - 3 * z, cy) if on else (x0 + kr + 3 * z, cy)
        else: kx, ky = (cx, y0 + kr + 3 * z) if on else (cx, y1 - kr - 3 * z)
        d.ellipse((kx - kr, ky - kr + z, kx + kr, ky + kr + z), fill=(0, 0, 0, 70))
        d.ellipse((kx - kr, ky - kr, kx + kr, ky + kr), fill=(250, 250, 252, 255))
        res[st] = img.resize((w, h), Image.LANCZOS)
    return res

def seg(w, h, text=None, txt_px=15):
    if NAME == "STUDIO": return _orig["seg"](w, h, text, txt_px)
    res = {}
    for st in ("off", "on"):
        z = 4; img = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        on = st == "on"
        box = (2 * z, 2 * z, w * z - 2 * z, h * z - 2 * z); rr = 7 * z
        if NAME == "NEON":
            if on:
                for k in range(w * z):
                    d.line((k, 0, k, h * z), fill=lerp(P["acc2"], (130, 70, 255), k / (w * z)) + (255,))
                m = Image.new("L", img.size, 0); ImageDraw.Draw(m).rounded_rectangle(box, rr, fill=255)
                img.putalpha(m)
            else:
                d.rounded_rectangle(box, rr, fill=(30, 24, 60, 255), outline=(90, 70, 170, 255), width=z)
        elif NAME == "FORGE" and on:
            for k in range(h * z):
                d.line((0, k, w * z, k), fill=lerp((255, 186, 60), (220, 70, 14), k / (h * z)) + (255,))
            m = Image.new("L", img.size, 0); ImageDraw.Draw(m).rounded_rectangle(box, rr, fill=255)
            img.putalpha(m)
        else:
            fill = P["acc"] if on else ((48, 50, 56) if NAME == "ARCTIC" else (36, 39, 46) if NAME == "SLATE" else (28, 27, 26))
            d.rounded_rectangle(box, rr, fill=fill + (255,), outline=((P["acc"] if on else (70, 74, 84)) + (255,)), width=z)
        if text:
            f = ImageFont.truetype(SF.TITILLIUM, int(txt_px * z))
            ImageDraw.Draw(img).text((w * z / 2, h * z / 2), text, font=f, fill=((255, 255, 255) if NAME in ("NEON", "ARCTIC", "CARBON") and on else (26, 18, 8) if on else (210, 210, 214)) + (255,), anchor="mm")
        res[st] = img.resize((w, h), Image.LANCZOS)
    return res

def led(n, col=(225, 40, 24)):
    if NAME in VINTAGE_PARTS: return _orig["led"](n, col)
    out = []
    for on in (False, True):
        z = 4; Z = n * z; c = Z / 2
        img = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
        if on:
            g = Image.new("L", (Z, Z), 0); ImageDraw.Draw(g).ellipse((c - Z * 0.4, c - Z * 0.4, c + Z * 0.4, c + Z * 0.4), fill=190)
            img.paste(col + (255,), (0, 0), g.filter(ImageFilter.GaussianBlur(Z * 0.08)))
        d = ImageDraw.Draw(img)
        dim = (200, 198, 192) if NAME == "ARCTIC" else (54, 56, 64)
        d.ellipse((c - Z * 0.17, c - Z * 0.17, c + Z * 0.17, c + Z * 0.17), fill=(tuple(min(255, int(v * 1.1) + 40) for v in col) if on else dim) + (255,))
        out.append(img.resize((n, n), Image.LANCZOS))
    return out

def make_metal_button(A):
    orig = A.metal_button
    def metal_button(w, h, glyph, name, glyph_px=15, lit=(134, 236, 255)):
        if NAME in VINTAGE_PARTS: return orig(w, h, glyph, name, glyph_px, lit)
        res = {}
        for state in ("off", "on"):
            z = 4; Wz, Hz = w * z, h * z
            img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
            on = state == "on"
            if NAME == "ARCTIC": fill, edge, gl = ((255, 255, 255) if not on else (236, 234, 228)), (196, 194, 188), (P["ink"] if not on else P["acc"])
            elif NAME == "NEON": fill, edge, gl = ((30, 24, 62) if not on else (46, 36, 96)), (110, 90, 200), (P["ink"] if not on else P["acc"])
            else: fill, edge, gl = ((44, 48, 56) if not on else (34, 37, 44)), (66, 70, 80), (P["ink"] if not on else P["acc"])
            d.rounded_rectangle((z, z, Wz - z, Hz - z), 8 * z, fill=fill + (255,), outline=edge + (255,), width=z)
            f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", glyph_px * z) if not glyph.isascii() else A.TB(glyph_px * z / A.S)
            d.text((Wz / 2, Hz / 2), glyph, font=f, fill=gl + (255,), anchor="mm")
            res[state] = A.save(img, "btn_%s_%s.png" % (name, state), (w, h))
        return res
    return metal_button

def make_footswitch(A):
    orig = A.footswitch
    def footswitch(r):
        if NAME in VINTAGE_PARTS: return orig(r)
        res = {}
        size = 2 * r + 12
        for state in ("off", "on"):
            z = 4; Z = size * z; c = Z / 2; R = r * z
            img = Image.new("RGBA", (Z, Z), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
            on = state == "on"
            if on:
                g = Image.new("L", (Z, Z), 0); ImageDraw.Draw(g).ellipse((c - R, c - R, c + R, c + R), fill=160)
                img.paste(P["acc"] + (255,), (0, 0), g.filter(ImageFilter.GaussianBlur(4 * z)))
                d = ImageDraw.Draw(img)
            ring = P["acc"] if on else ((190, 188, 182) if NAME == "ARCTIC" else (70, 74, 84))
            face = (250, 250, 248) if NAME == "ARCTIC" else (36, 30, 70) if NAME == "NEON" else (44, 48, 56)
            d.ellipse((c - R * 0.92, c - R * 0.92, c + R * 0.92, c + R * 0.92), fill=ring + (255,))
            d.ellipse((c - R * 0.8, c - R * 0.8, c + R * 0.8, c + R * 0.8), fill=face + (255,))
            d.ellipse((c - R * 0.18, c - R * 0.18, c + R * 0.18, c + R * 0.18), fill=(P["acc"] if on else ring) + (255,))
            res[state] = A.save(img, "fsw_%s.png" % state, (size, size))
        return res, size
    return footswitch

_orig = {}

INTER = "/usr/share/fonts/opentype/inter/"
FONTS = {"TITANIUM": dict(lab=INTER + "Inter-SemiBold.otf", bold=INTER + "InterDisplay-Bold.otf", logo=INTER + "InterDisplay-BlackItalic.otf")}

def apply():
    """repaint the family look; returns the knob value ink (hex)"""
    import art_lib as A
    fz = FONTS.get(NAME)
    if fz and all(os.path.exists(v) for v in fz.values()):   # Inter for everything printed on the panel
        SF.LAB = lambda px: _f(fz["lab"], px)
        SF.BOLD = lambda px: _f(fz["bold"], px)
        SF.LOGO = lambda px: _f(fz["logo"], px)
        SF.TITILLIUM = fz["lab"]
    for k in ("jewel_toggle", "seg", "led"): _orig[k] = getattr(SF, k)
    SF.INK = P["ink"]
    SF.STRIPES = [P["acc"]] * 4
    SF.AMBER, SF.AMBER_DIM, SF.AMBER_HI = P["disp"], tuple(int(c * 0.75) for c in P["disp"]), lerp(P["disp"], (255, 255, 255), 0.45)
    for k, f in (("cabinet", cabinet), ("paint_plate", paint_plate), ("stripes", stripes), ("vstripes", vstripes), ("emblem", emblem),
                 ("silk", silk), ("lcd", lcd), ("recess", recess), ("knob_scale", knob_scale), ("knob_shadow", knob_shadow),
                 ("knob_strip", knob_strip), ("jewel_toggle", jewel_toggle), ("seg", seg), ("led", led)):
        setattr(SF, k, f)
    A.metal_button = make_metal_button(A)
    A.footswitch = make_footswitch(A)
    val = "%02x%02x%02x" % P["ink"]
    SF.VAL_INK = val
    return val

def hexs(c): return "%02x%02x%02x" % tuple(c)

def recolor_layout(path):
    """the display text colours and the screen / key theme in layout.conf"""
    t = open(path).read()
    hi = lerp(P["disp"], (255, 255, 255), 0.45); dm = tuple(int(c * 0.75) for c in P["disp"])
    for old, new in (("ffd27a", hexs(hi)), ("ffa22e", hexs(P["disp"])), ("c0761c", hexs(dm))):
        t = t.replace(old, new)
    if "theme_seg_active_tx" not in t:
        t = t.replace("style=html\n", "style=html\ntheme_seg_active_tx=%s\n" % P["seg_on_tx"], 1)
    open(path, "w").write(t)

def roboto_skin(skin_dir):
    """MPC draws the live text (readouts, values, key labels) itself, in Titillium Web or Roboto: Roboto sits with Inter"""
    import json
    path = os.path.join(skin_dir, "Plugin Skins", "TUI.json")
    tui = json.load(open(path)); n = [0]
    def walk(o):
        if isinstance(o, dict):
            if o.get("name") == "Titillium Web" and "style" in o:
                o["name"] = "Roboto"; o["style"] = {"SemiBold": "Bold", "Light": "Regular"}.get(o["style"], o["style"]); n[0] += 1
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(tui)
    json.dump(tui, open(path, "w"), indent=1)
    print("roboto_skin: %d text styles" % n[0])
