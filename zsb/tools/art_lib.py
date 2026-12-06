#!/usr/bin/env python3
"""art_lib.py -- drawing helpers for Z Stomp MPC's skin (gen_ui.py uses them): draws every picture (Pillow + numpy, at 2x, then downsampled) and writes
vst/layout.conf from the same coordinates. Skin coordinates here are plugin-area pixels (1280 x 628); the layout file
uses Force Shadow coordinates, which are the same plus 86 in y.

Everything is drawn here: no product photos, no maker's marks. The pedal is a generic brushed, anodised-aluminium
multi-effect stompbox with a backlit dot-matrix display; materials are rendered procedurally (brushed metal,
lathe-spun knob tops, chrome)."""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "vst", "art")
os.makedirs(ART, exist_ok=True)
W, H, S, YOFF = 1280, 628, 2, 86
MV = os.environ.get("MPC_VST", os.path.join(ROOT, "..", "mpc-vst-plugins"))
FONT_DIRS = [os.path.join(MV, "tools/html_art/fonts"), "/usr/share/fonts/truetype/google-fonts", "/usr/share/fonts/truetype/dejavu"]

def font(name, px):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p): return ImageFont.truetype(p, int(px * S))
    return ImageFont.truetype("DejaVuSans-Bold.ttf", int(px * S))
TB = lambda px: font("TitilliumWeb-Bold.ttf", px)
TS = lambda px: font("TitilliumWeb-SemiBold.ttf", px)
TR = lambda px: font("TitilliumWeb-Regular.ttf", px)
LOGO = lambda px: font("Poppins-BoldItalic.ttf", px) if os.path.exists("/usr/share/fonts/truetype/google-fonts/Poppins-BoldItalic.ttf") else TB(px)

LCD_BG = (8, 20, 40)
LCD_INK = "d6ecff"
LCD_DIM = "6f9cc8"
LCD_ACC = "7fe0ff"
BLUE_HI, BLUE_MID, BLUE_LO = (150, 203, 236), (98, 160, 205), (52, 104, 150)
random.seed(70)

def s(v): return int(round(v * S))
def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    p = os.path.join(ART, name); img.save(p); return "art/" + name

def lin_grad(w, h, c0, c1, vertical=True):
    g = Image.linear_gradient("L").resize((w, h)) if vertical else Image.linear_gradient("L").rotate(90, expand=True).resize((w, h))
    a = Image.new("RGB", (w, h), c0); b = Image.new("RGB", (w, h), c1)
    return Image.composite(b, a, g)

def diag_grad(w, h, c0, c1):
    gx = Image.linear_gradient("L").rotate(90, expand=True).resize((w, h)).transpose(Image.FLIP_LEFT_RIGHT)
    gy = Image.linear_gradient("L").resize((w, h))
    g = ImageChops.add(gx, gy, 2.0)
    return Image.composite(Image.new("RGB", (w, h), c1), Image.new("RGB", (w, h), c0), g)

def noise(w, h, amt=10, blur=0):
    n = Image.effect_noise((w, h), amt).convert("L")
    return n.filter(ImageFilter.GaussianBlur(blur)) if blur else n

def rr_mask(w, h, box, r):
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle(box, r, fill=255); return m

def shadow(base, mask, off=(6, 10), blur=14, alpha=170):
    sh = Image.new("L", base.size, 0)
    sh.paste(mask, off)
    sh = sh.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: v * alpha // 255)
    base.paste(Image.new("RGB", base.size, (0, 0, 0)), (0, 0), sh)

def engrave(d, xy, text, f, ink=(20, 40, 60), light=(190, 225, 245), anchor="mm"):
    x, y = xy
    d.text((x, y + S), text, font=f, fill=light, anchor=anchor)
    d.text((x, y), text, font=f, fill=ink, anchor=anchor)

def brushed(w, h, base, amt=14):
    n = Image.effect_noise((w, max(2, h // 40)), amt).convert("L").resize((w, h), Image.BILINEAR)
    n = n.filter(ImageFilter.GaussianBlur(0.6))
    tex = Image.merge("RGB", (n, n, n))
    return ImageChops.overlay(base, tex)

# ------------------------------------------------------------------ materials (numpy, at the 2x working scale)
import numpy as np

def to_img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def smooth1d(v, k):
    if k <= 1: return v
    ker = np.ones(k) / k
    return np.convolve(np.pad(v, (k, k), mode="reflect"), ker, mode="same")[k:-k]

def brushed_metal(w, h, hi, lo, seed=1, streak=10.0, sheen=1.0, grain=4.0):
    """anodised / bare aluminium, brushed left-right: a diagonal light falloff, broad soft sheen bands, fine
    streaks that run the whole width with slow variation, and a little grain"""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (x / w) * 0.62 + (y / h) * 0.38                       # light from the top left
    hi_, lo_ = np.array(hi, np.float32), np.array(lo, np.float32)
    base = hi_[None, None, :] * (1 - u[..., None]) + lo_[None, None, :] * u[..., None]
    # sheen bands across the diagonal (how brushed metal catches a softbox)
    d = (x / w) * 0.75 - (y / h) * 0.25
    band = 0.55 * np.exp(-((d - 0.18) / 0.10) ** 2) + 0.35 * np.exp(-((d - 0.52) / 0.06) ** 2) - 0.25 * np.exp(-((d - 0.78) / 0.12) ** 2)
    # streaks: per-row noise, slowly changing along x
    cols = max(4, w // 160)
    rows = rng.standard_normal((h, cols)).astype(np.float32)
    rows = np.stack([smooth1d(rows[:, c], 2) for c in range(cols)], 1)
    xs = np.linspace(0, cols - 1, w)
    i0 = np.floor(xs).astype(int); i1 = np.minimum(i0 + 1, cols - 1); f = (xs - i0)[None, :]
    st = rows[:, i0] * (1 - f) + rows[:, i1] * f
    fine = rng.standard_normal((h, w)).astype(np.float32)
    out = base + (band * 38.0 * sheen)[..., None] + (st * streak)[..., None] + (fine * grain)[..., None]
    return to_img(out)

def paste_mat(img, mat, mask):
    img.paste(mat, (0, 0), mask)

def bevel(img, mask, width, light=(230, 244, 255), dark=(10, 26, 44), a_l=210, a_d=230):
    """a machined chamfer: light on the top-left edges, dark on the bottom-right"""
    hl = ImageChops.subtract(mask, ImageChops.offset(mask, width, width)).filter(ImageFilter.GaussianBlur(max(1, width // 3)))
    dk = ImageChops.subtract(mask, ImageChops.offset(mask, -width, -width)).filter(ImageFilter.GaussianBlur(max(1, width // 3)))
    img.paste(Image.new("RGB", img.size, light), (0, 0), hl.point(lambda v: v * a_l // 255))
    img.paste(Image.new("RGB", img.size, dark), (0, 0), dk.point(lambda v: v * a_d // 255))

def inner_shadow(img, mask, off, blur, color=(0, 0, 0), alpha=210):
    sh = ImageChops.subtract(mask, ImageChops.offset(mask, off[0], off[1]).filter(ImageFilter.GaussianBlur(blur)))
    img.paste(Image.new("RGB", img.size, color), (0, 0), sh.point(lambda v: v * alpha // 255))

def screw(img, cx, cy, r, plate_dark=(18, 40, 62)):
    """a recessed stainless Phillips screw"""
    z = 4; R = r * z; P = int(R * 2.8); c = P / 2
    y, x = np.mgrid[0:P, 0:P].astype(np.float32) - c
    rr = np.sqrt(x * x + y * y) / R; th = np.arctan2(y, x)
    lum = 150 + 60 * np.cos(th + 2.3) * np.clip(rr, 0, 1) - 30 * rr
    lum += 10 * np.cos(2 * (th - 0.8))
    col = np.stack([lum, lum + 4, lum + 10], -1)
    head = to_img(col).convert("RGBA")
    a = Image.new("L", (P, P), 0); ImageDraw.Draw(a).ellipse((c - R, c - R, c + R, c + R), fill=255)
    pit = Image.new("L", (P, P), 0); ImageDraw.Draw(pit).ellipse((c - R * 1.22, c - R * 1.18, c + R * 1.22, c + R * 1.3), fill=255)
    pit = pit.filter(ImageFilter.GaussianBlur(z * 1.5))
    lay = Image.new("RGBA", (P, P), plate_dark + (0,)); lay.putalpha(pit.point(lambda v: v * 200 // 255))
    lay.alpha_composite(Image.merge("RGBA", head.split()[:3] + (a,)))
    d = ImageDraw.Draw(lay)
    d.ellipse((c - R, c - R, c + R, c + R), outline=(70, 76, 84, 255), width=z)
    for ang in (45, 135):
        t = math.radians(ang); dx, dy = math.cos(t) * R * 0.62, math.sin(t) * R * 0.62
        d.line((c - dx, c - dy, c + dx, c + dy), fill=(40, 44, 50, 255), width=int(z * 2.2))
        d.line((c - dx + z * 0.6, c - dy + z * 0.6, c + dx + z * 0.6, c + dy + z * 0.6), fill=(205, 212, 220, 160), width=z)
    lay = lay.resize((int(P / z * S / 2 * 2), int(P / z * S / 2 * 2)), Image.LANCZOS)
    img.paste(lay, (int(cx - lay.size[0] / 2), int(cy - lay.size[1] / 2)), lay)

# ------------------------------------------------------------------ the digital display
LCD_BG = (4, 9, 14)
LCD_INK = "eaf8ff"      # backlit white with a cold tint, like the pedal's screen
LCD_DIM = "6fa9cf"
LCD_ACC = "86ecff"

def lcd_window(img, box, r=6, bezel=10, grid=True, glow=True):
    """black bezel, chrome lip, then the glass: near-black with a faint dot matrix, a little backlight bloom and
    a diagonal glare. Returns nothing; text is drawn live by the MPC on top."""
    bw, bh = img.size
    x0, y0, x1, y1 = [s(v) for v in box]
    bz = s(bezel)
    outer = rr_mask(bw, bh, (x0 - bz, y0 - bz, x1 + bz, y1 + bz), s(r + 6))
    shadow(img, outer, (s(2), s(4)), s(5), 170)
    img.paste(lin_grad(bw, bh, (30, 32, 36), (8, 9, 11)), (0, 0), outer)
    bevel(img, outer, s(2), light=(120, 130, 142), dark=(0, 0, 0), a_l=170, a_d=200)
    lip = rr_mask(bw, bh, (x0 - s(3), y0 - s(3), x1 + s(3), y1 + s(3)), s(r + 2))
    img.paste(lin_grad(bw, bh, (190, 200, 210), (70, 76, 84)), (0, 0), lip)
    glass = rr_mask(bw, bh, (x0, y0, x1, y1), s(r))
    gw, gh = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    base = np.zeros((gh, gw, 3), np.float32) + np.array(LCD_BG, np.float32)
    if glow:   # backlight bloom: brighter in the middle, cold blue
        gl = np.exp(-(((xx - gw * 0.5) / (gw * 0.55)) ** 2 + ((yy - gh * 0.45) / (gh * 0.75)) ** 2))
        base += gl[..., None] * np.array((6, 18, 30), np.float32)
    if grid:   # the dot matrix: every pixel cell slightly lit, gutters dark
        cell = s(2.5)
        gx = (np.floor(xx) % cell) < (cell - S * 0.6)
        gy = (np.floor(yy) % cell) < (cell - S * 0.6)
        base += ((gx & gy).astype(np.float32) * 5.0)[..., None] * np.array((0.6, 1.0, 1.25), np.float32)
    # glare: a soft diagonal sheet across the top left
    g = (xx / gw) * 0.9 + (yy / gh) * 0.5
    base += (np.clip(1 - np.abs(g - 0.28) / 0.16, 0, 1) ** 2 * 16)[..., None]
    base += ((yy < s(1.2)).astype(np.float32) * 26)[..., None]          # top edge catch-light
    lay = Image.new("RGB", (bw, bh)); lay.paste(to_img(base), (x0, y0))
    img.paste(lay, (0, 0), glass)
    inner_shadow(img, glass, (s(2), s(3)), s(3), (0, 0, 0), 230)

# ------------------------------------------------------------------ backgrounds
def room_bg():
    """dark rubber pedalboard mat with a soft spotlight"""
    bw, bh = s(W), s(H)
    rng = np.random.default_rng(7)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    spot = np.exp(-(((xx - bw * 0.5) / (bw * 0.6)) ** 2 + ((yy - bh * 0.35) / (bh * 0.9)) ** 2))
    lum = 10 + 22 * spot + rng.standard_normal((bh, bw)).astype(np.float32) * 3.5
    rib = (np.sin(yy / s(3.0) * math.pi) > 0.6).astype(np.float32) * 2.5   # rubber ribs
    lum += rib
    return to_img(np.stack([lum, lum + 1, lum + 3], -1))

def steel_plate(img, box, r=18, title=None, seed=3):
    """a gunmetal side plate: brushed dark steel, chamfered, four screws"""
    bw, bh = img.size
    x0, y0, x1, y1 = [s(v) for v in box]
    m = rr_mask(bw, bh, (x0, y0, x1, y1), s(r))
    shadow(img, m, (s(6), s(10)), s(12), 190)
    paste_mat(img, brushed_metal(bw, bh, (70, 76, 84), (30, 33, 38), seed=seed, streak=7, sheen=0.7, grain=3), m)
    bevel(img, m, s(2), light=(160, 172, 186), dark=(4, 6, 8), a_l=190, a_d=230)
    for cx, cy in ((x0 + s(16), y0 + s(16)), (x1 - s(16), y0 + s(16)), (x0 + s(16), y1 - s(16)), (x1 - s(16), y1 - s(16))):
        screw(img, cx, cy, 5, plate_dark=(8, 9, 11))
    d = ImageDraw.Draw(img)
    if title:
        engrave(d, (x0 + s(34), y0 + s(22)), title, TB(15), ink=(206, 222, 236), light=(8, 9, 11), anchor="lm")
        tw = d.textlength(title, font=TB(15))
        d.line((x0 + s(34) + tw + s(12), y0 + s(22), x1 - s(34), y0 + s(22)), fill=(98, 108, 120), width=s(1))
    return d

def section_rule(d, x, y, x1, text):
    engrave(d, (s(x), s(y)), text, TB(12), ink=(176, 196, 214), light=(8, 9, 11), anchor="lm")
    tw = d.textlength(text, font=TB(12))
    d.line((s(x) + tw + s(10), s(y), s(x1), s(y)), fill=(90, 100, 112), width=s(1))

# ------------------------------------------------------------------ the pedal
PED = (430, 8, 850, 620)          # pedal body box
LCDBOX = (458, 76, 822, 262)      # display window
KNOBS = [(520, 316), (640, 316), (760, 316)]
KR = 33
BTNY = 398
BTNS = [(478, "cur_prev", "◀", "EFFECT"), (559, "type_prev", "◀", "TYPE"), (640, "page_next", "●", "PAGE"),
        (721, "type_next", "▶", "TYPE"), (802, "cur_next", "▶", "EFFECT")]
LED = (640, 450)
FSW = (640, 538)
BODY_HI, BODY_LO = (196, 224, 242), (64, 112, 156)      # anodised ice-blue aluminium
INK = (12, 30, 50)                                     # silkscreen on the body
INK_LIGHT = (205, 230, 248)

def draw_pedal(img):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = [s(v) for v in PED]
    bw, bh = img.size
    body = rr_mask(bw, bh, (x0, y0, x1, y1), s(26))
    shadow(img, body, (s(12), s(18)), s(18), 220)
    # die-cast wall seen at the bottom edge
    side = rr_mask(bw, bh, (x0 + s(1), y0 + s(8), x1 - s(1), y1 + s(7)), s(26))
    img.paste(lin_grad(bw, bh, (40, 80, 116), (16, 34, 52)), (0, 0), side)
    # face: brushed anodised aluminium
    paste_mat(img, brushed_metal(bw, bh, BODY_HI, BODY_LO, seed=11, streak=9, sheen=1.0, grain=3.5), body)
    # wide machined chamfer around the face
    rim = ImageChops.subtract(body, rr_mask(bw, bh, (x0 + s(9), y0 + s(9), x1 - s(9), y1 - s(9)), s(19)))
    chamfer = brushed_metal(bw, bh, (232, 244, 252), (96, 140, 178), seed=12, streak=4, sheen=1.4, grain=2)
    img.paste(chamfer, (0, 0), rim.point(lambda v: v * 150 // 255))
    bevel(img, body, s(3), light=(244, 250, 255), dark=(8, 24, 40), a_l=230, a_d=240)
    inner = rr_mask(bw, bh, (x0 + s(9), y0 + s(9), x1 - s(9), y1 - s(9)), s(19))
    bevel(img, inner, s(2), light=(30, 64, 96), dark=(236, 246, 255), a_l=150, a_d=150)   # face sits slightly lower
    for cx, cy in ((x0 + s(24), y0 + s(24)), (x1 - s(24), y0 + s(24)), (x0 + s(24), y1 - s(24)), (x1 - s(24), y1 - s(24))):
        screw(img, cx, cy, 7)
    d = ImageDraw.Draw(img)
    # logo: Z STOMP + an MPC badge
    lf = LOGO(30)
    t1 = "Z STOMP"
    tw = d.textlength(t1, font=lf)
    bx = s(640) - (tw + s(70)) / 2
    engrave(d, (bx, s(32)), t1, lf, ink=INK, light=INK_LIGHT, anchor="lm")
    bx0 = bx + tw + s(10); by0, by1 = s(20), s(44)
    d.rounded_rectangle((bx0, by0, bx0 + s(58), by1), s(5), fill=INK)
    d.text((bx0 + s(29), (by0 + by1) / 2), "MPC", font=TB(16), fill=INK_LIGHT, anchor="mm")
    engrave(d, (s(640), s(55)), "MULTI STOMP  ·  CHORUS  ·  DELAY  ·  REVERB  ·  NAM", TS(10), ink=(22, 50, 80), light=INK_LIGHT)
    # the display
    lcd_window(img, LCDBOX, r=5, bezel=8)
    dd = ImageDraw.Draw(img)
    lx0, ly0, lx1, ly1 = [s(v) for v in LCDBOX]
    rule = (24, 52, 76)
    dd.line((lx0 + s(10), ly0 + s(30), lx1 - s(10), ly0 + s(30)), fill=rule, width=s(1))
    dd.line((lx0 + s(10), ly0 + s(122), lx1 - s(10), ly0 + s(122)), fill=rule, width=s(1))
    for kx, _ in KNOBS:
        dd.line((s(kx - 52), ly1 - s(10), s(kx + 52), ly1 - s(10)), fill=rule, width=s(1))
    # knob scales: printed ticks + label
    for i, (kx, ky) in enumerate(KNOBS):
        for t in range(11):
            a = math.radians(-135 + 27 * t - 90)
            r0, r1 = s(KR + 5), s(KR + (11 if t in (0, 5, 10) else 8))
            dd.line((s(kx) + r0 * math.cos(a), s(ky) + r0 * math.sin(a), s(kx) + r1 * math.cos(a), s(ky) + r1 * math.sin(a)), fill=INK, width=s(1.6))
        engrave(dd, (s(kx), s(ky + KR + 22)), "PARAM %d" % (i + 1), TB(10.5), ink=INK, light=INK_LIGHT)
    for bx, key, glyph, lab in BTNS:
        engrave(dd, (s(bx), s(BTNY + 30)), lab, TB(9.5), ink=INK, light=INK_LIGHT)
    # LED: chrome bezel
    lr = s(13)
    led_m = Image.new("L", (bw, bh), 0); ImageDraw.Draw(led_m).ellipse((s(LED[0]) - lr, s(LED[1]) - lr, s(LED[0]) + lr, s(LED[1]) + lr), fill=255)
    img.paste(diag_grad(bw, bh, (236, 240, 246), (90, 96, 106)), (0, 0), led_m)
    # footswitch zone: a machined recess
    fx, fy = [s(v) for v in FSW]
    pr = s(76)
    plate = Image.new("L", (bw, bh), 0); ImageDraw.Draw(plate).ellipse((fx - pr, fy - pr, fx + pr, fy + pr), fill=255)
    img.paste(brushed_metal(bw, bh, (150, 190, 222), (46, 90, 132), seed=13, streak=6, sheen=0.8, grain=3), (0, 0), plate)
    inner_shadow(img, plate, (s(3), s(4)), s(4), (6, 20, 34), 200)
    engrave(dd, (s(640), s(FSW[1] - 68)), "ON/OFF  ·  LOOPER", TB(9.5), ink=INK, light=INK_LIGHT)

def draw_side_panels(img):
    d = steel_plate(img, (16, 8, 414, 620), title="PATCH", seed=21)
    steel_plate(img, (866, 8, 1264, 620), title="CHAIN", seed=22)
    d = ImageDraw.Draw(img)
    lcd_window(img, (40, 52, 390, 124), r=5, bezel=8)
    d = ImageDraw.Draw(img)
    for y, t in ((178, "LEVEL & TEMPO"), (372, "PEDAL"), (490, "STORE")):
        section_rule(d, 36, y, 394, t)
    engrave(d, (s(886), s(588)), "TAP A ROW TO EDIT THAT EFFECT", TB(10.5), ink=(176, 196, 214), light=(8, 9, 11), anchor="lm")

def tab_pedal():
    img = room_bg()
    draw_side_panels(img)
    draw_pedal(img)
    return save(img, "bg_pedal.png", (W, H))

# ------------------------------------------------------------------ the other tabs: one big anodised plate with machined wells
def tab_panel(name, rows):
    img = room_bg()
    bw, bh = img.size
    x0, y0, x1, y1 = s(10), s(8), s(1270), s(620)
    body = rr_mask(bw, bh, (x0, y0, x1, y1), s(22))
    shadow(img, body, (s(8), s(12)), s(14), 200)
    paste_mat(img, brushed_metal(bw, bh, BODY_HI, BODY_LO, seed=31, streak=9, sheen=0.9, grain=3.5), body)
    bevel(img, body, s(3), light=(244, 250, 255), dark=(8, 24, 40), a_l=220, a_d=230)
    for (ry0, ry1, title) in rows:
        wx0, wy0, wx1, wy1 = s(26), s(ry0), s(1254), s(ry1)
        m = rr_mask(bw, bh, (wx0, wy0, wx1, wy1), s(14))
        img.paste(brushed_metal(bw, bh, (128, 170, 206), (52, 98, 140), seed=ry0, streak=7, sheen=0.6, grain=3), (0, 0), m)
        inner_shadow(img, m, (s(3), s(4)), s(4), (8, 24, 40), 220)
        lip = ImageChops.subtract(ImageChops.offset(m, s(1), s(1)), m)
        img.paste(Image.new("RGB", (bw, bh), (226, 242, 252)), (0, 0), lip.point(lambda v: v * 190 // 255))
    for cx, cy in ((x0 + s(14), y0 + s(14)), (x1 - s(14), y0 + s(14)), (x0 + s(14), y1 - s(14)), (x1 - s(14), y1 - s(14))):
        screw(img, cx, cy, 5)
    return img, ImageDraw.Draw(img)

FXROWS = [(14, 210), (216, 412), (418, 614)]
def tab_fx(first):
    img, d = tab_panel("fx", [(a, b, "") for a, b in FXROWS])
    for i, (ry0, ry1) in enumerate(FXROWS):
        lcd_window(img, (40, ry0 + 16, 300, ry1 - 16), r=5, bezel=7)
        d = ImageDraw.Draw(img)
        d.text((s(54), s(ry0 + 34)), "FX %d" % (first + i), font=TB(15), fill=(134, 236, 255), anchor="lm")
        for k in range(9):   # printed tick arcs under the P1..P9 knobs
            kx, ky = 358 + k * 104, ry0 + 92
            for t in range(11):
                a = math.radians(-135 + 27 * t - 90)
                r0, r1 = s(25 + 5), s(25 + (10 if t in (0, 5, 10) else 7))
                d.line((s(kx) + r0 * math.cos(a), s(ky) + r0 * math.sin(a), s(kx) + r1 * math.cos(a), s(ky) + r1 * math.sin(a)), fill=INK, width=s(1.3))
    return save(img, "bg_fx%d.png" % first, (W, H))

def tab_files():
    img, d = tab_panel("files", [(14, 214, ""), (220, 420, ""), (426, 614, "")])
    for (y, t, sub) in ((40, "NAM CAPTURE", "NAM/*.nam  ·  WaveNet (nano, feather, lite, standard), A2 / A2 Lite, LSTM"),
                        (246, "CAB IMPULSE RESPONSE", "IR/*.wav  ·  16/24/32-bit PCM or 32-bit float, any rate, up to 93 ms used"),
                        (452, "PATCHES & TEMPO", "Patches/*.syx, *.json, *.txt  ·  Patch Editor dumps, banks and libraries")):
        engrave(d, (s(48), s(y)), t, TB(17), ink=INK, light=INK_LIGHT, anchor="lm")
        engrave(d, (s(48), s(y + 24)), sub, TS(11.5), ink=(22, 50, 80), light=INK_LIGHT, anchor="lm")
    for y0 in (80, 286):
        lcd_window(img, (48, y0, 840, y0 + 64), r=5, bezel=7)
    lcd_window(img, (48, 515, 840, 575), r=5, bezel=7)
    d = ImageDraw.Draw(img)
    engrave(d, (s(1054), s(470)), "folders: <plugin folder>/ZStompData, /sdcard/ZStomp,", TS(10.5), ink=(22, 50, 80), light=INK_LIGHT)
    engrave(d, (s(1054), s(488)), "or ZStomp on a card in /media", TS(10.5), ink=(22, 50, 80), light=INK_LIGHT)
    return save(img, "bg_files.png", (W, H))

# ------------------------------------------------------------------ controls
def knob_strip(r, frames=64, name="knob", cap=None):
    """machined aluminium knob: knurled skirt, lathe-spun top with its anisotropic sheen, an engraved pointer.
    Light stays put; only the pointer turns."""
    pad = 7
    size = 2 * (r + pad)
    z = 4
    Z = size * z
    c = Z / 2
    R = r * z
    y, x = np.mgrid[0:Z, 0:Z].astype(np.float32) - c
    rr = np.sqrt(x * x + y * y); th = np.arctan2(y, x)
    LA = math.radians(-125)
    rng = np.random.default_rng(r)
    # skirt: knurl ridges (fine) lit by angle
    nk = 60
    ridge = 0.5 + 0.5 * np.cos(th * nk)
    sk = 120 + 70 * np.cos(th - LA) + 38 * (ridge - 0.5) - 35 * (rr / R)
    # top: spun metal. concentric micro-rings + the bow-tie sheen of a lathe finish
    rings = np.interp(rr, np.arange(0, R + 2), rng.standard_normal(int(R + 2)).cumsum() * 0 + rng.standard_normal(int(R + 2))) * 6
    top = 168 + 52 * np.cos(2 * (th - LA)) * np.clip(rr / (R * 0.7), 0.15, 1) + rings + 18 * np.cos(th - LA)
    rt = R * 0.74
    lum = np.where(rr < rt, top, sk)
    # chamfer ring between top and skirt
    ch = (rr >= rt) & (rr < rt + 2.2 * z)
    lum = np.where(ch, 150 + 95 * np.cos(th - LA), lum)
    rgb = np.stack([lum, lum + 3, lum + 8], -1)
    alpha = np.clip((R - rr) / 1.2 + 0.5, 0, 1) * 255
    knob = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
    body = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
    sh = Image.new("L", (Z, Z), 0)
    ImageDraw.Draw(sh).ellipse((c - R + 3 * z, c - R + 5 * z, c + R + 3 * z, c + R + 6 * z), fill=200)
    body.paste(Image.new("RGBA", (Z, Z), (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(3.5 * z)))
    body.alpha_composite(knob)
    ImageDraw.Draw(body).ellipse((c - R, c - R, c + R, c + R), outline=(30, 32, 36, 255), width=z)
    out = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for f in range(frames):
        fr = body.copy()
        dd = ImageDraw.Draw(fr)
        a = math.radians(-135 + 270 * f / (frames - 1) - 90)
        x1, y1 = c + rt * 0.92 * math.cos(a), c + rt * 0.92 * math.sin(a)
        x0, y0 = c + rt * 0.30 * math.cos(a), c + rt * 0.30 * math.sin(a)
        dd.line((x0, y0, x1, y1), fill=(14, 16, 20, 255), width=int(3.2 * z))                 # engraved groove
        dd.line((x0 + 0.7 * z, y0 + 0.9 * z, x1 + 0.7 * z, y1 + 0.9 * z), fill=(236, 242, 248, 150), width=int(1.0 * z))
        out.paste(fr.resize((size, size), Image.LANCZOS), (0, f * size))
    return save(out, "%s_strip.png" % name)

def metal_button(w, h, glyph, name, glyph_px=15):
    """gunmetal push switch with a polished rim; pressed sits lower and the glyph lights"""
    res = {}
    for state in ("off", "on"):
        z = 4; Wz, Hz = w * z, h * z
        img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0))
        r = min(Hz // 3, 10 * z)
        sh = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(sh).rounded_rectangle((z, 3 * z, Wz - z, Hz - z), r, fill=200)
        img.paste(Image.new("RGBA", (Wz, Hz), (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(1.5 * z)))
        dy = 0 if state == "off" else z
        rim = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(rim).rounded_rectangle((z, z + dy, Wz - z, Hz - 2 * z + dy), r, fill=255)
        img.paste(Image.merge("RGBA", lin_grad(Wz, Hz, (214, 220, 228), (84, 90, 100)).split() + (Image.new("L", (Wz, Hz), 255),)), (0, 0), rim)
        cap = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(cap).rounded_rectangle((3 * z, 3 * z + dy, Wz - 3 * z, Hz - 4 * z + dy), max(1, r - 2 * z), fill=255)
        hi, lo = ((88, 94, 104), (34, 37, 42)) if state == "off" else ((52, 56, 62), (24, 26, 30))
        capimg = brushed_metal(Wz, Hz, hi, lo, seed=hash(name) & 0xffff, streak=6, sheen=0.5, grain=3)
        img.paste(Image.merge("RGBA", capimg.split() + (Image.new("L", (Wz, Hz), 255),)), (0, 0), cap)
        d = ImageDraw.Draw(img)
        f = TB(glyph_px * z / S) if glyph.isascii() else ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", glyph_px * z)
        cx, cy = Wz // 2, (Hz - z) // 2 + dy
        d.text((cx, cy + z), glyph, font=f, fill=(0, 0, 0, 160), anchor="mm")
        d.text((cx, cy), glyph, font=f, fill=(214, 228, 240, 255) if state == "off" else (134, 236, 255, 255), anchor="mm")
        res[state] = save(img, "btn_%s_%s.png" % (name, state), (w, h))
    return res

def footswitch(r):
    """chrome dome footswitch on a knurled nut and washer"""
    res = {}
    for state in ("off", "on"):
        z = 4
        size = 2 * r + 12
        Z = size * z
        c = Z / 2
        R = r * z
        y, x = np.mgrid[0:Z, 0:Z].astype(np.float32) - c
        rr = np.sqrt(x * x + y * y); th = np.arctan2(y, x)
        LA = math.radians(-125)
        img = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
        sh = Image.new("L", (Z, Z), 0)
        ImageDraw.Draw(sh).ellipse((c - R + 4 * z, c - R + 7 * z, c + R + 4 * z, c + R + 7 * z), fill=200)
        img.paste(Image.new("RGBA", (Z, Z), (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(4 * z)))
        # hex nut (brushed steel, faceted)
        pts = [(c + R * math.cos(math.radians(30 + 60 * k)), c + R * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
        hexm = Image.new("L", (Z, Z), 0); ImageDraw.Draw(hexm).polygon(pts, fill=255)
        face = np.floor(((th + math.pi) / (math.pi / 3)) + 0.5) * (math.pi / 3) - math.pi
        nl = 140 + 70 * np.cos(face - LA)
        img.paste(to_img(np.stack([nl, nl + 3, nl + 8], -1)).convert("RGBA"), (0, 0), hexm)
        ImageDraw.Draw(img).polygon(pts, outline=(40, 44, 50, 255))
        # washer
        rw = R * 0.80
        wm = Image.new("L", (Z, Z), 0); ImageDraw.Draw(wm).ellipse((c - rw, c - rw, c + rw, c + rw), fill=255)
        wl = 150 + 60 * np.cos(2 * (th - LA)) + 20 * np.cos(th - LA)
        img.paste(to_img(np.stack([wl, wl + 3, wl + 7], -1)).convert("RGBA"), (0, 0), wm)
        # chrome dome: an environment reflection (sky above a dark horizon), squeezed toward the rim
        rc = R * (0.62 if state == "off" else 0.58)
        nr = np.clip(rr / rc, 0, 1)
        ny = (y / rc) * (0.6 + 0.4 * np.sqrt(1 - nr ** 2 + 1e-6))
        horizon = 0.12
        dome = np.where(ny < horizon, 235 - 70 * (ny + 1) / (1 + horizon), 60 + 120 * np.clip((ny - horizon) / (1 - horizon), 0, 1) ** 1.6)
        dome += 25 * np.exp(-(((x / rc) + 0.32) ** 2 + ((y / rc) + 0.36) ** 2) / 0.02)
        if state == "on": dome *= 0.82
        dm = Image.new("L", (Z, Z), 0); ImageDraw.Draw(dm).ellipse((c - rc, c - rc, c + rc, c + rc), fill=255)
        img.paste(to_img(np.stack([dome, dome + 4, dome + 10], -1)).convert("RGBA"), (0, 0), dm)
        d = ImageDraw.Draw(img)
        d.ellipse((c - rc, c - rc, c + rc, c + rc), outline=(46, 50, 56, 255), width=z)
        d.ellipse((c - rw, c - rw, c + rw, c + rw), outline=(70, 74, 80, 255), width=z)
        res[state] = save(img, "fsw_%s.png" % state, (size, size))
    return res, 2 * r + 12

def led_pics():
    """2.3: 44 px with the glow faded to nothing well inside the edge (the old 30 px glow was cut off square)"""
    out = []
    for state, col in (("off", (64, 12, 12)), ("on", (255, 40, 30))):
        z = 4; n = 44; Z = n * z; c = Z / 2
        img = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
        if state == "on":
            yy, xx = np.mgrid[0:Z, 0:Z].astype(np.float32) - c
            rr = np.sqrt(xx * xx + yy * yy) / z
            a = np.clip(1.0 - rr / 20.0, 0, 1) ** 2 * 200                       # zero by r = 20 px, inside the 22 px edge
            glow = Image.fromarray(np.dstack([np.full((Z, Z), 255, np.uint8), np.full((Z, Z), 60, np.uint8),
                                              np.full((Z, Z), 40, np.uint8), a.astype(np.uint8)]), "RGBA")
            img.alpha_composite(glow)
        d = ImageDraw.Draw(img)
        d.ellipse((c - 8 * z, c - 8 * z, c + 8 * z, c + 8 * z), fill=col + (255,), outline=(30, 6, 6, 255), width=z)
        d.ellipse((c - 5 * z, c - 6 * z, c - 1 * z, c - 2 * z), fill=(255, 225, 215, 170 if state == "on" else 60))
        out.append(save(img, "led_%s.png" % state, (n, n)))
    return out

def toggle_pics(w, h, name, labels=("BYPASS", "ON")):
    """a slide switch: dark slot, a machined metal slider; the lit side reads like the display"""
    res = {}
    for state, lab in (("off", labels[0]), ("on", labels[1])):
        z = 4; Wz, Hz = w * z, h * z
        img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, Wz - 1, Hz - 1), 10 * z, fill=(6, 8, 11, 255), outline=(120, 128, 140, 255), width=z)
        on = state == "on"
        kx0 = Wz // 2 if on else 4 * z
        km = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(km).rounded_rectangle((kx0, 4 * z, kx0 + Wz // 2 - 4 * z, Hz - 4 * z), 8 * z, fill=255)
        kimg = brushed_metal(Wz, Hz, (226, 232, 238), (110, 118, 128), seed=5, streak=6, sheen=0.8, grain=2)
        img.paste(Image.merge("RGBA", kimg.split() + (Image.new("L", (Wz, Hz), 255),)), (0, 0), km)
        d = ImageDraw.Draw(img)
        for g in range(3):   # grip lines
            gx = kx0 + (Wz // 2 - 4 * z) // 2 + (g - 1) * 4 * z
            d.line((gx, 10 * z, gx, Hz - 10 * z), fill=(70, 76, 86, 255), width=z)
        f = ImageFont.truetype(os.path.join(MV, "tools/html_art/fonts/TitilliumWeb-Bold.ttf"), 13 * z)
        tx = Wz // 4 if on else 3 * Wz // 4
        d.text((tx, Hz // 2), lab, font=f, fill=(134, 236, 255, 255) if on else (170, 182, 196, 255), anchor="mm")
        res[state] = save(img, "tog_%s_%s.png" % (name, state), (w, h))
    return res

def row_cards(w, h):
    """chain rows: little LCD strips; the selected one gets a lit frame and a cursor"""
    res = {}
    for state in ("off", "on"):
        z = 3; Wz, Hz = w * z, h * z
        img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, Wz - 1, Hz - 1), 8 * z, fill=(150, 158, 170, 255))                     # chrome lip
        g = lin_grad(Wz, Hz, (8, 18, 28) if state == "on" else (5, 10, 15), (2, 5, 8))
        m = Image.new("L", (Wz, Hz), 0); ImageDraw.Draw(m).rounded_rectangle((2 * z, 2 * z, Wz - 2 * z, Hz - 2 * z), 7 * z, fill=255)
        img.paste(Image.merge("RGBA", g.split() + (Image.new("L", (Wz, Hz), 255),)), (0, 0), m)
        d = ImageDraw.Draw(img)
        for yy in range(3 * z, Hz - 3 * z, int(2.5 * z)):
            d.line((3 * z, yy, Wz - 3 * z, yy), fill=(0, 0, 0, 70), width=1)
        if state == "on":
            d.rounded_rectangle((2 * z, 2 * z, Wz - 2 * z, Hz - 2 * z), 7 * z, outline=(134, 236, 255, 255), width=2 * z)
            d.polygon([(8 * z, Hz // 2 - 7 * z), (8 * z, Hz // 2 + 7 * z), (18 * z, Hz // 2)], fill=(134, 236, 255, 255))
        res[state] = save(img, "row_%s.png" % state, (w, h))
    return res

CATS = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK"]
def cat_icons(px=64, prefix="cat"):
    """category glyphs in the display's ink"""
    out = []
    for i, cname in enumerate(CATS):
        z = 4; Z = px * z
        img = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ink = (234, 248, 255, 255); dim = (90, 150, 190, 255); lw = 3 * z
        m = 8 * z; x0, y0, x1, y1 = m, m, Z - m, Z - m; cx, cy = Z / 2, Z / 2
        d.rounded_rectangle((2 * z, 2 * z, Z - 2 * z, Z - 2 * z), 6 * z, outline=dim, width=2 * z)
        if cname == "THRU":
            d.line((x0, cy, x1, cy), fill=ink, width=lw)
        elif cname == "DYNAMICS":
            for k in range(5):
                hgt = (k + 1) / 5
                d.rectangle((x0 + k * (x1 - x0) / 5 + z, y1 - (y1 - y0) * min(hgt, 0.7), x0 + (k + 1) * (x1 - x0) / 5 - 2 * z, y1), fill=ink if k < 4 else dim)
            d.line((x0, y0 + (y1 - y0) * 0.3, x1, y0 + (y1 - y0) * 0.3), fill=dim, width=z)
        elif cname == "FILTER":
            pts = [(x0 + (x1 - x0) * t / 40, cy + (y1 - y0) * 0.35 - (y1 - y0) * 0.7 * math.exp(-((t - 22) / 6.0) ** 2)) for t in range(41)]
            d.line(pts, fill=ink, width=lw, joint="curve")
        elif cname == "DRIVE":
            pts = [(x0 + (x1 - x0) * t / 60, cy - (y1 - y0) * 0.38 * max(-0.6, min(0.6, 1.6 * math.sin(t / 60 * 4 * math.pi))) / 0.6) for t in range(61)]
            d.line(pts, fill=ink, width=lw)
        elif cname == "AMP":
            d.rounded_rectangle((x0, y0 + 6 * z, x1, y1), 4 * z, outline=ink, width=lw)
            for k in range(4): d.ellipse((x0 + 8 * z + k * 11 * z, y0 + 12 * z, x0 + 14 * z + k * 11 * z, y0 + 18 * z), fill=ink)
            d.line((x0 + 6 * z, y0 + 26 * z, x1 - 6 * z, y0 + 26 * z), fill=dim, width=z)
        elif cname == "MODULATION":
            for k, off in enumerate((0, 1.2)):
                pts = [(x0 + (x1 - x0) * t / 60, cy - (y1 - y0) * 0.3 * math.sin(t / 60 * 2 * math.pi * 1.5 + off)) for t in range(61)]
                d.line(pts, fill=ink if k == 0 else dim, width=lw if k == 0 else 2 * z)
        elif cname == "SFX":
            pts = []
            for k in range(10):
                a = math.radians(-90 + 36 * k); rr = (x1 - x0) * (0.45 if k % 2 == 0 else 0.2)
                pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            d.polygon(pts, outline=ink, width=lw)
        elif cname == "DELAY":
            for k in range(4):
                hh = (y1 - y0) * 0.8 * (0.62 ** k)
                xx = x0 + 4 * z + k * (x1 - x0) / 4.2
                d.rectangle((xx, cy - hh / 2, xx + 6 * z, cy + hh / 2), fill=ink if k == 0 else dim)
        elif cname == "REVERB":
            for k in range(14):
                hh = (y1 - y0) * 0.85 * math.exp(-k / 5.0)
                xx = x0 + 2 * z + k * (x1 - x0) / 14.5
                d.line((xx, cy - hh / 2, xx, cy + hh / 2), fill=ink, width=2 * z)
        elif cname == "NAM":
            ns = [(x0 + 6 * z, cy), (cx, y0 + 8 * z), (cx, cy), (cx, y1 - 8 * z), (x1 - 6 * z, cy)]
            for b in (1, 2, 3): d.line((ns[0], ns[b]), fill=dim, width=2 * z)
            for b in (1, 2, 3): d.line((ns[b], ns[4]), fill=dim, width=2 * z)
            for (px_, py_) in ns: d.ellipse((px_ - 5 * z, py_ - 5 * z, px_ + 5 * z, py_ + 5 * z), fill=ink)
        elif cname == "CAB":
            d.rounded_rectangle((x0, y0, x1, y1), 4 * z, outline=ink, width=lw)
            for (qx, qy) in ((0.3, 0.3), (0.7, 0.3), (0.3, 0.7), (0.7, 0.7)):
                ex, ey = x0 + (x1 - x0) * qx, y0 + (y1 - y0) * qy
                d.ellipse((ex - 9 * z, ey - 9 * z, ex + 9 * z, ey + 9 * z), outline=ink, width=2 * z)
                d.ellipse((ex - 3 * z, ey - 3 * z, ex + 3 * z, ey + 3 * z), fill=dim)
        elif cname == "PACK":
            d.rectangle((x0 + 4 * z, y0 + 12 * z, x1 - 4 * z, y1 - 4 * z), outline=ink, width=lw)
            d.line((cx, y0 + 12 * z, cx, y1 - 4 * z), fill=ink, width=lw)
            d.arc((cx - 14 * z, y0, cx, y0 + 14 * z), 180, 360, fill=ink, width=lw)
            d.arc((cx, y0, cx + 14 * z, y0 + 14 * z), 180, 360, fill=ink, width=lw)
        out.append(save(img, "%s_%02d.png" % (prefix, i), (px, px)))
    return out

def tile():
    """browser tile: a little pedal + the name"""
    Wt, Ht = 540, 220
    img = brushed_metal(Wt, Ht, (60, 66, 74), (18, 20, 24), seed=41, streak=6, sheen=0.6, grain=3)
    m = Image.new("L", (Wt, Ht), 0); ImageDraw.Draw(m).rounded_rectangle((30, 14, 150, 206), 14, fill=255)
    img.paste(brushed_metal(Wt, Ht, BODY_HI, BODY_LO, seed=42, streak=8, sheen=1.0, grain=3), (0, 0), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((30, 14, 150, 206), 14, outline=(10, 26, 44), width=2)
    d.rounded_rectangle((42, 30, 138, 88), 5, fill=(14, 16, 18))
    d.rounded_rectangle((47, 35, 133, 83), 3, fill=LCD_BG, outline=(150, 160, 172))
    d.text((90, 52), "Z STOMP", font=ImageFont.truetype(os.path.join(MV, "tools/html_art/fonts/TitilliumWeb-Bold.ttf"), 15), fill=(234, 248, 255), anchor="mm")
    d.line((54, 66, 126, 66), fill=(40, 80, 110))
    for kx in (60, 90, 120): d.ellipse((kx - 10, 100, kx + 10, 120), fill=(200, 206, 214), outline=(60, 66, 74))
    d.ellipse((68, 140, 112, 184), fill=(70, 74, 80)); d.ellipse((74, 146, 106, 178), fill=(222, 228, 236), outline=(80, 86, 94))
    f1 = ImageFont.truetype("/usr/share/fonts/truetype/google-fonts/Poppins-BoldItalic.ttf", 50) if os.path.exists("/usr/share/fonts/truetype/google-fonts/Poppins-BoldItalic.ttf") else TB(25)
    d.text((176, 86), "Z STOMP", font=f1, fill=(226, 240, 252), anchor="lm")
    d.rounded_rectangle((430, 64, 512, 108), 7, fill=(196, 224, 242))
    d.text((471, 86), "MPC", font=ImageFont.truetype(os.path.join(MV, "tools/html_art/fonts/TitilliumWeb-Bold.ttf"), 30), fill=(12, 30, 50), anchor="mm")
    d.text((178, 148), "6-slot multistomp • NAM • cab IRs", font=ImageFont.truetype(os.path.join(MV, "tools/html_art/fonts/TitilliumWeb-SemiBold.ttf"), 24), fill=(134, 236, 255), anchor="lm")
    img = img.resize((270, 110), Image.LANCZOS)
    img.save(os.path.join(ART, "tile.png"))

