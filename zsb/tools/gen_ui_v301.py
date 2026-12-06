#!/usr/bin/env python3
"""gen_ui.py -- Z Stomp MPC 2's skin: four worn enamel stompboxes with dot-matrix screens (STOMP), one big editor per
pedal (EDIT), and the patch library with randomize / morph / undo / save and the cab IR loader (LIBRARY). Draws every
picture (Pillow + numpy at 2x, then downsampled) and writes vst/layout.conf from the same coordinates.

Skin coordinates are plugin-area pixels (1280 x 628); layout.conf uses Force Shadow coordinates (+86 in y).
Everything here is drawn by this script: no photos, no maker's marks. Screen title art: see pixel.py."""
import hashlib, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art_lib as A
import pixel
sys.path.insert(0, os.path.join(os.path.dirname(ROOT_DIR := os.path.dirname(HERE)), 'sunfamily'))
import sunfamily as SF
import cases as CS
CASES = CS.CASES
NC = len(CASES)

ROOT, ART, W, H, S, YOFF = A.ROOT, A.ART, A.W, A.H, A.S, A.YOFF
s, save, lin_grad, rr_mask, shadow, to_img = A.s, A.save, A.lin_grad, A.rr_mask, A.shadow, A.to_img
os.makedirs(os.path.join(ART, "title"), exist_ok=True)

GF = "/usr/share/fonts/truetype/google-fonts/"
DJ = "/usr/share/fonts/truetype/dejavu/"
def F(path, px): return ImageFont.truetype(path, int(px * S))
HEAD = lambda px: F(GF + "Poppins-Bold.ttf", px)
HEADI = lambda px: F(GF + "Poppins-BoldItalic.ttf", px)
COND = lambda px: F(DJ + "DejaVuSansCondensed-Bold.ttf", px)
TB = A.TB

# pedal paint: orange, red, baby blue, green
PAINT = [(226, 112, 28), (190, 34, 30), (138, 196, 232), (64, 150, 78)]
PAINT_NAME = ["ORANGE", "RED", "BLUE", "GREEN"]
PRINT_INK = [(24, 16, 10), (250, 236, 220), (16, 30, 46), (240, 246, 232)]   # silkscreen per pedal
LCD_INK, LCD_DIM, LCD_ACC = "eefaff", "7fb3d6", "8ef0ff"
# 2.2.3: screen colours from the bright pad-light hues
PADPAL = [(255, 46, 56), (255, 128, 16), (255, 194, 20), (236, 240, 50), (150, 255, 50), (50, 230, 90),
          (20, 236, 176), (30, 220, 255), (60, 150, 255), (140, 100, 255), (220, 70, 255), (255, 80, 170)]
def _mix(c, d, k): return tuple(int(round(a + (b - a) * k)) for a, b in zip(c, d))
def type_colours(cat):
    """2.2.3: one colour per effect type, so a type always looks the same: the light tone on top, the deep tone below.
    2.3: THRU / the empty pedal is plain white."""
    if cat == 0: return (244, 248, 250), (220, 228, 234)
    c = PADPAL[cat % 12]
    return _mix(c, (255, 255, 255), 0.25), _mix(c, (0, 0, 0), 0.12)
def title_colours(cat, name):
    return type_colours(cat)
def colour_dots(im, cols):
    """recolour a white-ink dot image: top half in one colour, bottom half in the other. The glow is snapped to a few
    steps so every strip stays an exact <= 256-colour palette image (as small as the single-colour strips were)."""
    w_, h_ = im.size
    a = np.asarray(im.split()[3]).astype(np.int32)
    a = np.where(a >= 200, 255, np.where(a >= 50, 70, np.where(a >= 15, 30, 0))).astype(np.uint8)
    rgb = np.zeros((h_, w_, 3), np.uint8)
    rgb[: h_ // 2] = cols[0]; rgb[h_ // 2:] = cols[1]
    out = Image.fromarray(np.dstack([rgb, a]), "RGBA")
    return out

# ------------------------------------------------------------------ grit
def noise_field(w, h, scales=((4, 1.0), (16, 0.6), (64, 0.4)), seed=1):
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    for sc, amp in scales:
        sw, sh = max(2, w // sc), max(2, h // sc)
        n = Image.fromarray((rng.random((sh, sw)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += (np.asarray(n, np.float32) / 255 - 0.5) * amp
    return out

def enamel(w, h, color, seed, grain_amt=0.025):
    """hammered enamel paint: colour, soft light falloff, a mottled hammertone, fine grain"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    light = 1.08 - 0.22 * ((x / w) * 0.5 + (y / h) * 0.6)
    ham = noise_field(w, h, ((6, 0.9), (20, 0.5)), seed) * 0.10
    grain = np.random.default_rng(seed + 1).standard_normal((h, w)).astype(np.float32) * grain_amt
    k = (light + ham + grain)[..., None]
    return to_img(np.array(color, np.float32)[None, None, :] * k)

def wear(img, mask, seed, edge_px=26, chip=0.62, scratches=70, grime=0.22, bare=(178, 184, 190)):
    """chipped edges showing bare aluminium, scratches, grime -- inside mask only"""
    bw, bh = img.size
    m = np.asarray(mask, np.float32) / 255
    # distance-ish from the edge: blur the mask
    inner = np.asarray(mask.filter(ImageFilter.GaussianBlur(edge_px)), np.float32) / 255
    edge = np.clip((1 - inner) * 2.2, 0, 1) * m
    n = noise_field(bw, bh, ((3, 1.0), (10, 0.8), (40, 0.5)), seed)
    fine = noise_field(bw, bh, ((2, 1.0), (5, 0.5)), seed + 5)
    chips = (((n * 0.55 + edge * 1.25) > chip + 0.12) | (fine > 0.62 + chip * 0.08)) & (m > 0.5)   # mostly at edges, a few elsewhere
    chips_img = Image.fromarray((chips * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    metal = A.brushed_metal(bw, bh, bare, tuple(int(c * 0.62) for c in bare), seed=seed + 3, streak=6, sheen=0.5, grain=4)
    img.paste(metal, (0, 0), chips_img)
    # chip edges: a dark lip where paint breaks
    lip = ImageChops.subtract(chips_img.filter(ImageFilter.MaxFilter(3)), chips_img)
    img.paste(Image.new("RGB", img.size, (30, 20, 14)), (0, 0), lip.point(lambda v: v * 120 // 255))
    # scratches
    rng = np.random.default_rng(seed + 7)
    sc = Image.new("L", img.size, 0); d = ImageDraw.Draw(sc)
    ys, xs = np.nonzero(m[::8, ::8] > 0.5)
    for _ in range(scratches if len(xs) else 0):
        i = int(rng.integers(0, len(xs))); x0, y0 = xs[i] * 8, ys[i] * 8
        a = rng.normal(-0.3, 0.6); L = rng.integers(s(8), s(70))
        d.line((x0, y0, x0 + L * math.cos(a), y0 + L * math.sin(a)), fill=int(rng.integers(50, 140)), width=1)
    sc = ImageChops.multiply(sc, mask)
    img.paste(Image.new("RGB", img.size, (236, 232, 222)), (0, 0), sc)
    # grime: dark blotches, heavier toward the bottom and edges
    y = np.mgrid[0:bh, 0:bw][0].astype(np.float32) / bh
    gr = np.clip(noise_field(bw, bh, ((6, 1.0), (20, 0.6)), seed + 9) * 1.4 + y * 0.35 + edge * 0.9 - 0.42, 0, 1) * grime * m
    img.paste(Image.new("RGB", img.size, (18, 12, 8)), (0, 0), Image.fromarray((gr * 255).astype(np.uint8)))
    return img

def worn_text(img, xy, text, font, fill, seed, anchor="mm", stencil=False, wear_amt=0.35):
    """printed text with dropouts; stencil=True cuts thin horizontal bridges through the strokes"""
    lay = Image.new("L", img.size, 0)
    ImageDraw.Draw(lay).text(xy, text, font=font, fill=255, anchor=anchor)
    if stencil:
        bb = lay.getbbox()
        if bb:
            d = ImageDraw.Draw(lay)
            midy = (bb[1] + bb[3]) // 2
            d.rectangle((bb[0], midy - s(1.2), bb[2], midy + s(1.2)), fill=0)
    if wear_amt <= 0.0:   # 2.2.2: clean print (it used to drop half the pixels even at zero wear)
        img.paste(Image.new("RGB", img.size, fill), (0, 0), lay); return
    n = noise_field(img.size[0], img.size[1], ((2, 1.0), (7, 0.7)), seed)
    keep = (n > -wear_amt * 0.9).astype(np.float32)
    a = (np.asarray(lay, np.float32) * keep).astype(np.uint8)
    img.paste(Image.new("RGB", img.size, fill), (0, 0), Image.fromarray(a))

def grimy_mat():
    """the pedalboard: dark ribbed rubber, dust, scuffs, a strip of worn gaffer tape"""
    bw, bh = s(W), s(H)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    spot = np.exp(-(((xx - bw * 0.5) / (bw * 0.65)) ** 2 + ((yy - bh * 0.4) / (bh * 0.9)) ** 2))
    lum = 9 + 20 * spot + noise_field(bw, bh, ((2, 1.0), (12, 0.8), (60, 1.2)), 5) * 9
    lum += (np.sin(yy / s(3.0) * math.pi) > 0.55).astype(np.float32) * 2.2
    dust = np.random.default_rng(6).random((bh, bw)) > 0.9975
    lum += dust * 40
    img = to_img(np.stack([lum + 1, lum, lum - 1], -1))
    rng = np.random.default_rng(8)
    sc = Image.new("L", img.size, 0); d = ImageDraw.Draw(sc)
    for _ in range(90):
        x0, y0 = rng.integers(0, bw), rng.integers(0, bh); a = rng.normal(0, 0.4); L = rng.integers(s(20), s(160))
        d.line((x0, y0, x0 + L * math.cos(a), y0 + L * math.sin(a)), fill=int(rng.integers(10, 40)), width=s(1))
    img.paste(Image.new("RGB", img.size, (120, 118, 112)), (0, 0), sc.filter(ImageFilter.GaussianBlur(1)))
    return img

def gaffer(img, box, angle=0, seed=4, text=None):
    """a strip of worn black cloth tape (with a marker scrawl)"""
    x0, y0, x1, y1 = [s(v) for v in box]
    w, h = x1 - x0, y1 - y0
    tape = enamel(w, h, (40, 40, 42), seed)
    tex = noise_field(w, h, ((2, 1.0), (5, 0.6)), seed) * 18
    tape = to_img(np.asarray(tape, np.float32) + tex[..., None])
    m = Image.new("L", (w, h), 255); d = ImageDraw.Draw(m)
    rng = np.random.default_rng(seed)
    for side in (0, 1):   # torn ends
        x = 0 if side == 0 else w - 1
        pts = [(x, 0)] + [(x + (1 if side == 0 else -1) * rng.integers(0, s(6)), yy) for yy in range(0, h, s(3))] + [(x, h)]
        d.polygon(pts, fill=0)
    if text:
        dt = ImageDraw.Draw(tape)
        dt.text((w // 2, h // 2), text, font=HEADI(h / S * 0.55), fill=(222, 222, 214), anchor="mm")
    tape = tape.rotate(angle, expand=True, resample=Image.BICUBIC); m = m.rotate(angle, expand=True, resample=Image.BICUBIC)
    shadow(img, Image.new("L", img.size, 0), (0, 0), 1, 0)
    img.paste(tape, (x0 - (tape.size[0] - w) // 2, y0 - (tape.size[1] - h) // 2), m)

# ------------------------------------------------------------------ the dot-matrix screen
def lcd_window(img, box, r=6, bezel=8, seed=0, tint=None):
    """worn black bezel, then the glass: near-black, an unlit dot matrix on the 2 px LCD grid, backlight bloom, glare"""
    bw, bh = img.size
    x0, y0, x1, y1 = [s(v) for v in box]
    bz = s(bezel)
    outer = rr_mask(bw, bh, (x0 - bz, y0 - bz, x1 + bz, y1 + bz), s(r + 5))
    shadow(img, outer, (s(2), s(3)), s(4), 190)
    bez = A.brushed_metal(bw, bh, (34, 35, 38), (12, 12, 14), seed=seed + 50, streak=3, sheen=0.3, grain=3)
    img.paste(bez, (0, 0), outer)
    A.bevel(img, outer, s(1.5), light=(110, 112, 118), dark=(0, 0, 0), a_l=150, a_d=200)
    glass = rr_mask(bw, bh, (x0, y0, x1, y1), s(r))
    gw, gh = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    base = np.zeros((gh, gw, 3), np.float32) + np.array((3, 8, 12), np.float32)
    gl = np.exp(-(((xx - gw * 0.5) / (gw * 0.6)) ** 2 + ((yy - gh * 0.5) / (gh * 0.8)) ** 2))
    back = np.array((6, 20, 30), np.float32) if tint is None else np.array(tint, np.float32) * 0.12
    base += gl[..., None] * back
    pitch = 2 * S          # one LCD dot = 2 skin px = 4 working px
    on = ((np.floor(xx) % pitch) < pitch - 1) & ((np.floor(yy) % pitch) < pitch - 1)
    dotc = np.array((0.55, 1.0, 1.3), np.float32) if tint is None else np.array(tint, np.float32) / 255.0 * 1.4 + 0.15
    base += (on.astype(np.float32) * 7.0)[..., None] * dotc   # unlit dots
    g = (xx / gw) * 0.9 + (yy / gh) * 0.45
    base += (np.clip(1 - np.abs(g - 0.25) / 0.14, 0, 1) ** 2 * 13)[..., None]
    base += ((yy < s(1.2)).astype(np.float32) * 20)[..., None]
    lay = Image.new("RGB", (bw, bh)); lay.paste(to_img(base), (x0, y0))
    img.paste(lay, (0, 0), glass)
    A.inner_shadow(img, glass, (s(2), s(3)), s(3), (0, 0, 0), 230)
    # a few scuffs on the glass
    rng = np.random.default_rng(seed + 60)
    sc = Image.new("L", img.size, 0); d = ImageDraw.Draw(sc)
    for _ in range(6):
        px, py = rng.integers(x0, x1), rng.integers(y0, y1); a = rng.normal(0.3, 0.5); L = rng.integers(s(10), s(40))
        d.line((px, py, px + L * math.cos(a), py + L * math.sin(a)), fill=28, width=1)
    img.paste(Image.new("RGB", img.size, (200, 220, 230)), (0, 0), ImageChops.multiply(sc, glass))

def knob_shadow(img, cx, cy, r, alpha=190):
    """the knob's drop shadow, baked into the background so nothing clips it (the knob frame box is only 2r+8)"""
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).ellipse((s(cx - r + 3), s(cy - r + 6), s(cx + r + 3), s(cy + r + 8)), fill=alpha)
    img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0), m.filter(ImageFilter.GaussianBlur(s(5))))

def lcd_rule(img, x0, y, x1):
    d = ImageDraw.Draw(img)
    for x in range(s(x0), s(x1), s(4)):
        d.rectangle((x, s(y), x + s(2) - 1, s(y) + s(2) - 1), fill=(40, 90, 120))

# ------------------------------------------------------------------ STOMP page geometry
TOP = (0, 0, 1280, 58)
PX = [12, 328, 644, 960]          # pedal left edges
PW, PY0, PY1 = 308, 64, 624
def P(i, dx, dy): return PX[i] + dx, PY0 + dy
LCD = (26, 42, 282, 206)          # glass, pedal-relative
COLS = [69, 154, 239]             # the three columns (screen params and knobs)
TITLE_Y = 74                      # title strip top (pedal-relative); 256 x 64
ARROW_Y, KNOB_Y, LED_Y, FSW_Y, NAME_Y = 238, 302, 356, 436, 518
KR = 31

def draw_pedal(img, i):
    """2.3: on the board only the pedal's shadow and dark side; the case itself is a filmstrip (any finish)"""
    bw, bh = img.size
    x0, y0 = PX[i], PY0
    box = (s(x0), s(y0), s(x0 + PW), s(PY1))
    body = rr_mask(bw, bh, box, s(20))
    shadow(img, body, (s(8), s(14)), s(14), 230)
    side = rr_mask(bw, bh, (box[0], box[1] + s(7), box[2], box[3] + s(6)), s(20))
    img.paste(Image.new("RGB", img.size, (26, 24, 22)), (0, 0), side)

PH = PY1 - PY0
def finish(w, h, c, seed):
    """a case finish: hammered enamel in the colour, rust, or brushed steel"""
    name, fin, col, ink = CASES[c]
    if fin == "steel": return A.brushed_metal(w, h, (216, 220, 226), (120, 124, 130), seed=seed, streak=8, sheen=1.0, grain=3)
    if fin == "rust":
        base = np.asarray(enamel(w, h, col, seed, 0.008), np.float32)
        n = noise_field(w, h, ((3, 1.0), (9, 0.8), (30, 0.6)), seed + 9)
        k1 = np.clip(n * 1.6 + 0.2, 0, 1)[..., None]; k2 = np.clip(-n * 1.6, 0, 1)[..., None]
        out = base * (1 - k1 * 0.6) + np.array((176, 92, 40), np.float32) * k1 * 0.6
        out = out * (1 - k2 * 0.7) + np.array((60, 30, 16), np.float32) * k2 * 0.7
        return to_img(out)
    return enamel(w, h, col, seed, 0.008)   # 2.3: finer grain packs 20 finishes into a strip MPC loads quickly

def case_wear(img, body, c, seed):
    fin = CASES[c][1]
    if fin == "rust": wear(img, body, seed=seed, chip=0.5, scratches=40, grime=0.35)
    elif fin == "steel": wear(img, body, seed=seed, chip=0.95, scratches=90, grime=0.08)
    else: wear(img, body, seed=seed)

def case_body(c):
    """one pedal case in finish c: paint, wear, bevel, screws, the screen glass, knob scales, the footswitch plate.
    The same wear on every finish, so changing the colour only changes the paint."""
    name, fin, col, ink = CASES[c]
    cw, ch = s(PW), s(PH)
    img = Image.new("RGB", (cw, ch), (0, 0, 0))
    body = rr_mask(cw, ch, (0, 0, cw, ch), s(20))
    img.paste(finish(cw, ch, c, 100), (0, 0), body)
    case_wear(img, body, c, 200)
    A.bevel(img, body, s(2.5), light=tuple(min(255, int(v * 1.35) + 40) for v in col), dark=(10, 6, 4), a_l=200, a_d=230)
    for cx, cy in ((16, 16), (PW - 16, 16), (16, PH - 16), (PW - 16, PH - 16)):
        A.screw(img, s(cx), s(cy), 6, plate_dark=tuple(int(v * 0.3) for v in col))
    lcd_window(img, (LCD[0], LCD[1], LCD[2], LCD[3]), r=5, bezel=8, seed=7)
    lcd_rule(img, LCD[0] + 6, 141, LCD[2] - 6)
    for cx in COLS: knob_shadow(img, cx, KNOB_Y, KR)
    d = ImageDraw.Draw(img)
    for cx in COLS:
        for k in range(11):
            a = math.radians(-135 + 27 * k - 90)
            r0, r1 = s(KR + 5), s(KR + (11 if k in (0, 5, 10) else 8))
            d.line((s(cx) + r0 * math.cos(a), s(KNOB_Y) + r0 * math.sin(a), s(cx) + r1 * math.cos(a), s(KNOB_Y) + r1 * math.sin(a)), fill=ink, width=s(1.8))
    fx, fy, pr = s(154), s(FSW_Y), s(60)
    plate = Image.new("L", img.size, 0); ImageDraw.Draw(plate).ellipse((fx - pr, fy - pr, fx + pr, fy + pr), fill=255)
    img.paste(A.brushed_metal(cw, ch, (110, 112, 116), (40, 42, 46), seed=400, streak=6, sheen=0.6, grain=4), (0, 0), plate)
    A.inner_shadow(img, plate, (s(3), s(4)), s(4), (0, 0, 0), 200)
    out = img.convert("RGBA"); out.putalpha(body)
    return out.resize((PW, PH), Image.LANCZOS)

def case_print(i, c):
    """pedal i's silkscreen on finish c (dark ink on light paint, light on dark): transparent elsewhere"""
    name, fin, col, ink = CASES[c]
    cw, ch = s(PW), s(PH)
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    worn_text(img, (s(36), s(22)), "FX %d" % (i + 1), HEAD(15), ink, seed=300 + i, anchor="lm")
    worn_text(img, (s(PW - 36), s(22)), "Z STOMP", HEADI(14), ink, seed=310 + i, anchor="rm", wear_amt=0.0)
    worn_text(img, (s(154), s(ARROW_Y - 7)), "EFFECT", COND(14), ink, seed=320 + i, wear_amt=0.0)
    worn_text(img, (s(154), s(ARROW_Y + 10)), "TAP SCREEN: PAGE", COND(10.5), ink, seed=330 + i, wear_amt=0.0)
    worn_text(img, (s(154), s(NAME_Y)), "STOMP %d" % (i + 1), HEAD(30), ink, seed=340 + i, stencil=True)
    worn_text(img, (s(154), s(NAME_Y + 26)), "%s  ·  MULTI FX" % name, COND(11.5), ink, seed=350 + i, wear_amt=0.0)
    return img.resize((PW, PH), Image.LANCZOS)

def family_board():
    """2.2: the Solid-Sun family frame -- a black tolex board the pedals stand on"""
    img = SF.room(s(W), s(H)).convert("RGBA")
    m = Image.new("L", img.size, 0); ImageDraw.Draw(m).rounded_rectangle((s(2), s(2), s(W - 2), s(H - 2)), s(16), fill=255)
    img.paste(SF.tolex(s(W), s(H), 5), (0, 0), m)
    return img

def top_bar(img):
    """the white header plate: the family emblem and wordmark, the four stripes, a black-glass display"""
    plate = (10, 5, 1270, 55)
    SF.paint_plate(img, plate, r=6)
    SF.emblem(img, 64, 30, 20, "stomp")
    SF.wordmark(img, 94, 19, "Z STOMP", "mpc multi fx", px=27, sub_px=9.5)   # 2.2.2: set like the Solid-Sun badge
    SF.stripes(img, 40, 1240, 52, gap=1.1, h=0.9)
    SF.lcd(img, (270, 11, 900, 47), r=4)

def tab_stomp():
    img = family_board()
    top_bar(img)
    img = img.convert("RGB")
    for i in range(4): draw_pedal(img, i)
    return save(img, "bg_stomp.png", (W, H))

# ------------------------------------------------------------------ EDIT pages (one per pedal)
EG = (34, 30, 426, 308)              # 3.0: the PEDAL page's screen glass (taller: a three-line description)
E_ARR, E_LOCK, E_FSW, E_LED = 340, 392, 496, (333, 452)
EK = [(560, 128), (740, 128), (920, 128), (560, 306), (740, 306), (920, 306), (560, 484), (740, 484), (920, 484)]
EKR = 40
EDIT_INK = SF.INK            # 2.2: dark print on the white plate
EDIT_BG = None
def tab_edit():
    """the shared editor plate (gunmetal); each pedal's colour comes from its badge on the right"""
    global EDIT_BG
    img = SF.cabinet(W, H, (4, 2, 1276, 626), (18, 16, 1262, 612), rails_on=False, round_=18).convert("RGB")
    SF.stripes(img, 450, 1010, 30, gap=4.5, h=2.6)
    EDIT_BG = img.copy()
    bw, bh = img.size
    lcd_window(img, (EG[0], EG[1], EG[2], EG[3]), r=6, bezel=9, seed=20)   # 2.4: taller: title art, name, info
    lcd_rule(img, EG[0] + 10, 116, EG[2] - 10)
    for (kx, ky) in EK: knob_shadow(img, kx, ky, EKR)
    d = ImageDraw.Draw(img)
    for (kx, ky) in EK:
        for t in range(11):
            a = math.radians(-135 + 27 * t - 90)
            r0, r1 = s(EKR + 6), s(EKR + (14 if t in (0, 5, 10) else 10))
            d.line((s(kx) + r0 * math.cos(a), s(ky) + r0 * math.sin(a), s(kx) + r1 * math.cos(a), s(ky) + r1 * math.sin(a)), fill=EDIT_INK, width=s(2))
    worn_text(img, (s(230), s(E_ARR - 8)), "EFFECT", HEAD(17), EDIT_INK, seed=1520, wear_amt=0.0)
    worn_text(img, (s(230), s(E_ARR + 12)), "OR DRAG THE TITLE", HEAD(11.5), (90, 84, 78), seed=1521, wear_amt=0.0)
    worn_text(img, (s(230), s(590)), "Q-LINKS 1-9 TURN THE 9 KNOBS", HEAD(14), EDIT_INK, seed=1530, wear_amt=0.0)
    fx, fy = s(230), s(E_FSW)
    pr = s(62)
    plate = Image.new("L", img.size, 0); ImageDraw.Draw(plate).ellipse((fx - pr, fy - pr, fx + pr, fy + pr), fill=255)
    img.paste(A.brushed_metal(bw, bh, (110, 112, 116), (40, 42, 46), seed=1540, streak=6, sheen=0.6, grain=4), (0, 0), plate)
    A.inner_shadow(img, plate, (s(3), s(4)), s(4), (0, 0, 0), 200)
    return save(img, "bg_edit.png", (W, H))

BADGE = (1032, 22, 1256, 606)
def badge_body(c):
    """2.3: the EDIT page's painted plate in finish c (the per-pedal number is a separate print strip)"""
    x0, y0, x1, y1 = BADGE
    name, fin, col, ink = CASES[c]
    bw, bh = s(x1 - x0), s(y1 - y0)
    base = EDIT_BG.crop((s(x0), s(y0), s(x1), s(y1)))
    body = rr_mask(bw, bh, (s(4), s(4), bw - s(4), bh - s(4)), s(16))
    shadow(base, body, (s(5), s(8)), s(8), 200)
    base.paste(finish(bw, bh, c, 1600), (0, 0), body)
    case_wear(base, body, c, 1610)
    A.bevel(base, body, s(2.5), light=tuple(min(255, int(v * 1.35) + 40) for v in col), dark=(10, 6, 4), a_l=200, a_d=230)
    for cx, cy in ((s(22), s(22)), (bw - s(22), s(22)), (s(22), bh - s(22)), (bw - s(22), bh - s(22))):
        A.screw(base, cx, cy, 6, plate_dark=tuple(int(v * 0.3) for v in col))
    return base.resize((x1 - x0, y1 - y0), Image.LANCZOS).convert("RGBA")
def badge_print(i, c):
    x0, y0, x1, y1 = BADGE
    name, fin, col, ink = CASES[c]
    bw, bh = s(x1 - x0), s(y1 - y0)
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    worn_text(img, (bw // 2, s(70)), "STOMP", HEAD(30), ink, seed=1620 + i, stencil=True)
    worn_text(img, (bw // 2, s(290)), str(i + 1), HEAD(250), ink, seed=1630 + i, wear_amt=0.45)
    worn_text(img, (bw // 2, s(510)), name, HEAD(26 if len(name) < 8 else 22), ink, seed=1640 + i, stencil=True)
    return img.resize((x1 - x0, y1 - y0), Image.LANCZOS)

# ------------------------------------------------------------------ SETTINGS page (2.3)
# 2.4: each panel's bezel is exactly its pedal's body on STOMP (same frame, same Q-Link outline)
SET_BEZEL = 9
SET_PANEL = [(PX[i] + SET_BEZEL, PY0 + SET_BEZEL, PX[i] + PW - SET_BEZEL, PY1 - SET_BEZEL) for i in range(4)]
SW_W, SW_H, SW_G, SW_Y = 62, 52, 6, 288
def tab_settings():
    """the case-colour page: four screens like the pedals' own, each with its pedal in miniature, the finish's name
    and the twenty swatches to tap"""
    # 2.4: the STOMP page's frame -- the tolex board with the white header plate -- and each panel where its pedal stands
    lay = family_board()
    SF.paint_plate(lay, (10, 5, 1270, 55), r=6)
    SF.wordmark(lay, 30, 29, "SETTINGS", None, px=26)
    SF.silk(lay, (228, 30), "PEDAL CASES  ·  TAP A SWATCH  ·  Q-LINKS 1-4 TURN THEM", f=HEAD(13), anchor="lm")
    SF.stripes(lay, 40, 1240, 52, gap=1.1, h=0.9)
    img = lay.convert("RGB")
    for i in range(4): draw_pedal(img, i)   # the pedal's shadow and dark side under its panel
    bw, bh = img.size
    for i, (x0, y0, x1, y1) in enumerate(SET_PANEL):
        lcd_window(img, (x0, y0, x1, y1), r=13, bezel=SET_BEZEL, seed=60 + i)
        lcd_rule(img, x0 + 10, 270, x1 - 10)
        d = ImageDraw.Draw(img)
        d.text((s(x0 + 16), s(y0 + 22)), "PEDAL %d" % (i + 1), font=HEAD(19), fill=(0xee, 0xfa, 0xff), anchor="lm")
        d.text((s(x0 + 112), s(y0 + 84)), "CASE", font=HEAD(13), fill=(0x7f, 0xb3, 0xd6), anchor="lm")
    return save(img, "bg_settings.png", (W, H))
def swatch_pics(c):
    """2.3: one swatch as a toggle: off = the finish as a small enamel tile, on = the same with a bright ring"""
    res = {}
    z = 2 * S; w_, h_ = SW_W * z, SW_H * z
    tex = finish(w_, h_, c, 700 + c)
    for st in ("off", "on"):
        im = Image.new("RGBA", (w_, h_), (0, 0, 0, 0))
        m = Image.new("L", (w_, h_), 0); ImageDraw.Draw(m).rounded_rectangle((3 * z, 3 * z, w_ - 3 * z, h_ - 3 * z), 7 * z, fill=255)
        im.paste(tex, (0, 0), m)
        A.bevel(im, m, int(1.5 * z), light=(255, 255, 255), dark=(0, 0, 0), a_l=110, a_d=170)
        if st == "on":
            d = ImageDraw.Draw(im)
            d.rounded_rectangle((z, z, w_ - z, h_ - z), 9 * z, outline=(255, 255, 255, 255), width=3 * z)
            d.rounded_rectangle((4 * z, 4 * z, w_ - 4 * z, h_ - 4 * z), 7 * z, outline=(0, 0, 0, 200), width=z)
        im = im.resize((SW_W, SW_H), Image.LANCZOS)
        im.save(os.path.join(ART, "swatch%d_%s.png" % (c, st))); res[st] = "art/swatch%d_%s.png" % (c, st)
    return res
def ring_pics(w, h):
    z = 4; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((z, z, w * z - z, h * z - z), 9 * z, outline=(255, 255, 255, 255), width=3 * z)
    d.rounded_rectangle((4 * z, 4 * z, w * z - 4 * z, h * z - 4 * z), 7 * z, outline=(0, 0, 0, 200), width=z)
    on = im.resize((w, h), Image.LANCZOS); on.save(os.path.join(ART, "swatch_on.png"))
    Image.new("RGBA", (w, h), (0, 0, 0, 0)).save(os.path.join(ART, "swatch_off.png"))
    return "art/swatch_off.png", "art/swatch_on.png"

# ------------------------------------------------------------------ LIBRARY page
LIB = dict(list=(24, 70, 560, 58, 6), info=(616, 18, 1262, 262))
LIB_KNOBS = [(566, 39), (668, 496), (768, 496), (868, 496)]   # patch scroll, morph amount, level, tempo
def tab_library():
    img = SF.cabinet(W, H, (4, 2, 1276, 626), (14, 10, 1266, 618), rails_on=False, round_=16).convert("RGB")
    bw, bh = img.size
    # four paint swatches (the pedals) as a stripe
    for k in range(4):
        sw = rr_mask(bw, bh, (s(24 + k * 34), s(26), s(52 + k * 34), s(52)), s(4))
        img.paste(enamel(bw, bh, PAINT[k], seed=820 + k), (0, 0), sw)
    lay = img.convert("RGBA"); SF.wordmark(lay, 166, 38, "LIBRARY", None, px=26); img = lay.convert("RGB")
    # list well
    lx, ly, lw, th, gap = LIB["list"]
    well = rr_mask(bw, bh, (s(lx - 8), s(ly - 8), s(lx + lw + 8), s(ly + 8 * th + 7 * gap + 8)), s(10))
    img.paste(Image.new("RGB", img.size, (10, 10, 12)), (0, 0), well)
    A.inner_shadow(img, well, (s(3), s(4)), s(4), (0, 0, 0), 230)
    lcd_window(img, LIB["info"], r=6, bezel=9, seed=40)
    lcd_window(img, (690, 578, 1128, 612), r=4, bezel=5, seed=41)   # 2.3: the IR readout, beside its knob
    knob_shadow(img, 650, 594, 22, 170)
    for kx, ky in LIB_KNOBS: knob_shadow(img, kx, ky, 26, 170)
    x0, y0, x1, y1 = LIB["info"]
    lcd_rule(img, x0 + 10, y0 + 84, x1 - 10)
    lcd_rule(img, x0 + 10, y0 + 216, x1 - 10)
    d = ImageDraw.Draw(img)
    for y, x, t, px in ((402, 634, "RANDOM STYLE", 15), (469, 950, "LOCK PEDALS", 15), (563, 626, "CAB IR", 13)):
        worn_text(img, (s(x), s(y)), t, HEAD(px), SF.INK, seed=840 + y, anchor="lm", wear_amt=0.0)
    for x, t in ((668, "MORPH"), (768, "LEVEL"), (868, "TEMPO")):
        worn_text(img, (s(x), s(464)), t, HEAD(13.5), SF.INK, seed=860 + x, wear_amt=0.0)
    worn_text(img, (s(lx), s(597)), "TAP A ROW TO LOAD  ·  Q-LINK 1 SCROLLS", HEAD(13), SF.INK, seed=850, anchor="lm", wear_amt=0.0)
    lay = img.convert("RGBA"); SF.stripes(lay, 300, 386, 30, gap=4.5, h=2.6); img = lay.convert("RGB")   # stripes stop short of the keys
    return save(img, "bg_library.png", (W, H))

# ------------------------------------------------------------------ controls
def dark_knob_strip(r, name, pointer=(240, 240, 232)):
    """worn black knurled knob, lit from the top left, white pointer line; only the pointer turns"""
    pad = 7; size = 2 * (r + pad); z = 4; Z = size * z; c = Z / 2; R = r * z
    y, x = np.mgrid[0:Z, 0:Z].astype(np.float32) - c
    rr = np.sqrt(x * x + y * y); th = np.arctan2(y, x); LA = math.radians(-125)
    ridge = 0.5 + 0.5 * np.cos(th * 44)
    sk = 34 + 30 * np.cos(th - LA) + 22 * (ridge - 0.5) - 10 * (rr / R)
    rt = R * 0.72
    top = 30 + 26 * np.clip(1 - ((x + rt * 0.35) ** 2 + (y + rt * 0.4) ** 2) / (rt * rt * 1.4), 0, 1) + 6 * np.cos(2 * (th - LA))
    lum = np.where(rr < rt, top, sk)
    lum = np.where((rr >= rt) & (rr < rt + 1.8 * z), 40 + 40 * np.cos(th - LA), lum)
    wearn = noise_field(Z, Z, ((3, 1.0), (12, 0.6)), r) * 14
    lum = lum + wearn
    rgb = np.stack([lum, lum, lum + 2], -1)
    alpha = np.clip((R - rr) / 1.2 + 0.5, 0, 1) * 255
    knob = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
    body = Image.new("RGBA", (Z, Z), (0, 0, 0, 0))
    sh = Image.new("L", (Z, Z), 0); ImageDraw.Draw(sh).ellipse((c - R + 0.5 * z, c - R + 1.5 * z, c + R + 0.5 * z, c + R + 2.5 * z), fill=170)
    body.paste(Image.new("RGBA", (Z, Z), (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(1.2 * z)))   # stays inside the frame
    body.alpha_composite(knob)
    out = Image.new("RGBA", (size, size * 64), (0, 0, 0, 0))
    for f in range(64):
        fr = body.copy(); dd = ImageDraw.Draw(fr)
        a = math.radians(-135 + 270 * f / 63 - 90)
        x1, y1 = c + R * 0.95 * math.cos(a), c + R * 0.95 * math.sin(a)
        x0, y0 = c + rt * 0.35 * math.cos(a), c + rt * 0.35 * math.sin(a)
        dd.line((x0, y0, x1, y1), fill=pointer + (255,), width=int(3.4 * z))
        out.paste(fr.resize((size, size), Image.LANCZOS), (0, f * size))
    return save(out, "%s_strip.png" % name)

def clear_pics():
    z = Image.new("RGBA", (8, 8), (0, 0, 0, 0)); z.save(os.path.join(ART, "clear.png"))
    tap = Image.new("RGBA", (256, 164), (140, 240, 255, 18)); tap.save(os.path.join(ART, "lcd_tap_on.png"))
    return "art/clear.png", "art/lcd_tap_on.png"

def clear_strip(r):
    """an invisible knob: a drag area over artwork (title strips) that still is a real control for its Q-Link"""
    size = 2 * (r + 7)
    Image.new("RGBA", (size, size * 64), (0, 0, 0, 0)).save(os.path.join(ART, "clear_knob%d.png" % r))
    return "art/clear_knob%d.png" % r

def seg_pics(w, h, name):
    res = {}
    for state in ("off", "on"):
        z = 4; img = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, w * z - 1, h * z - 1), 7 * z, fill=(150, 154, 160, 255))
        d.rounded_rectangle((2 * z, 2 * z, w * z - 2 * z, h * z - 2 * z), 6 * z, fill=(6, 12, 16, 255) if state == "off" else (16, 60, 74, 255))
        if state == "on": d.rounded_rectangle((2 * z, 2 * z, w * z - 2 * z, h * z - 2 * z), 6 * z, outline=(142, 240, 255, 255), width=2 * z)
        res[state] = save(img, "seg_%s_%s.png" % (name, state), (w, h))
    return res

def lock_pics(w, h, k):
    """a pedal-coloured lock switch: off = paint swatch with an open shackle, on = lit with a closed one"""
    res = {}
    for state in ("off", "on"):
        z = 4; Wz, Hz = w * z, h * z
        img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        col = (232, 156, 46) if state == "on" else (70, 72, 76)   # 2.3: neutral, since the cases can be any colour
        d.rounded_rectangle((0, 0, Wz - 1, Hz - 1), 8 * z, fill=col + (255,), outline=(20, 20, 22, 255), width=z)
        ink = (24, 16, 10) if state == "on" else (220, 220, 216)
        cx, cy = Wz * 0.3, Hz * 0.56
        d.rectangle((cx - 6 * z, cy - 3 * z, cx + 6 * z, cy + 6 * z), fill=ink + (255,))
        if state == "on": d.arc((cx - 4 * z, cy - 10 * z, cx + 4 * z, cy - 1 * z), 180, 360, fill=ink + (255,), width=2 * z); d.line((cx - 4 * z, cy - 5 * z, cx - 4 * z, cy - 3 * z), fill=ink + (255,), width=2 * z); d.line((cx + 4 * z, cy - 5 * z, cx + 4 * z, cy - 3 * z), fill=ink + (255,), width=2 * z)
        else: d.arc((cx - 4 * z, cy - 13 * z, cx + 4 * z, cy - 4 * z), 180, 360, fill=ink + (255,), width=2 * z); d.line((cx + 4 * z, cy - 8 * z, cx + 4 * z, cy - 3 * z), fill=ink + (255,), width=2 * z)
        d.text((Wz * 0.68, Hz / 2), str(k + 1), font=ImageFont.truetype(GF + "Poppins-Bold.ttf", 20 * z), fill=ink + (255,), anchor="mm")
        res[state] = save(img, "lock%d_%s.png" % (k + 1, state), (w, h))
    return res

def lib_rows(w, h):
    res = {}
    for state in ("off", "on"):
        z = 3; Wz, Hz = w * z, h * z
        img = Image.new("RGBA", (Wz, Hz), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, Wz - 1, Hz - 1), 6 * z, fill=(4, 9, 13, 255) if state == "off" else (10, 40, 52, 255))
        for yy in range(2 * z, Hz - 2 * z, 2 * z): d.line((2 * z, yy, Wz - 2 * z, yy), fill=(0, 0, 0, 90))
        if state == "on":
            d.rounded_rectangle((0, 0, Wz - 1, Hz - 1), 6 * z, outline=(142, 240, 255, 255), width=2 * z)
            d.polygon([(6 * z, Hz // 2 - 8 * z), (6 * z, Hz // 2 + 8 * z), (16 * z, Hz // 2)], fill=(142, 240, 255, 255))
        else:
            d.rounded_rectangle((0, 0, Wz - 1, Hz - 1), 6 * z, outline=(46, 52, 58, 255), width=z)
        res[state] = save(img, "row_%s.png" % state, (w, h))
    return res

def tile():
    Wt, Ht = 540, 220
    img = grimy_mat().resize((Wt * 2, Ht * 2)).crop((0, 0, Wt, Ht))
    for k in range(4):
        x = 24 + k * 58
        m = Image.new("L", (Wt, Ht), 0); ImageDraw.Draw(m).rounded_rectangle((x, 30, x + 50, 190), 8, fill=255)
        img.paste(enamel(Wt, Ht, PAINT[k], seed=900 + k), (0, 0), m)
        d = ImageDraw.Draw(img)
        d.rectangle((x + 6, 40, x + 44, 70), fill=(4, 9, 13)); d.line((x + 10, 55, x + 40, 55), fill=(200, 240, 255), width=2)
        for kx in (x + 14, x + 25, x + 36): d.ellipse((kx - 4, 80, kx + 4, 88), fill=(30, 30, 32))
        d.ellipse((x + 15, 140, x + 35, 160), fill=(200, 204, 210), outline=(60, 60, 64))
    lay = img.convert("RGBA")   # 2.2.2: the name on a white family plate, set like the Solid-Sun badge
    SF.paint_plate(lay, (128, 14, 264, 96), r=5)
    SF.wordmark(lay, 136, 42, "Z STOMP", "mpc multi fx", px=25, sub_px=7.5)
    SF.stripes(lay, 136, 258, 82, gap=2.4, h=1.6)
    lay.convert("RGB").resize((270, 110), Image.LANCZOS).save(os.path.join(ART, "tile.png"))

def vstrip(frames, name, drop_bits=0):
    """stack equal-size RGBA frames top to bottom into one filmstrip PNG (a meter's strip). drop_bits: 2.3, trim the
    lowest colour bits of textured art (invisible on hammered paint) so 20 case finishes stay a quick load"""
    fw, fh = frames[0].size
    out = Image.new("RGBA", (fw, fh * len(frames)), (0, 0, 0, 0))
    for k, f in enumerate(frames): out.paste(f, (0, k * fh))
    if drop_bits:
        a = np.asarray(out).copy(); m = (0xFF << drop_bits) & 0xFF
        a[..., :3] = (a[..., :3] & m) + (1 << (drop_bits - 1)); out = Image.fromarray(a, "RGBA")
    out.save(os.path.join(ART, name), optimize=True)
    return "art/" + name

def banded(frames, name, gap=6):
    """2.5: a print overlay (mostly transparent) as a few small filmstrips instead of one full-size one: the rows that
    hold ink in any frame are grouped into bands, each cropped to its inked columns. Returns [(x, y, w, h, strip)]
    (x, y: the band's top left inside the frame) -- the same picture for a fraction of the pixels MPC has to load."""
    fw, fh = frames[0].size
    alpha = np.zeros((fh, fw), bool)
    for f in frames: alpha |= np.asarray(f.split()[3]) > 0
    rows = np.where(alpha.any(axis=1))[0]
    bands, out = [], []
    for r in rows:
        if bands and r - bands[-1][1] <= gap: bands[-1][1] = r
        else: bands.append([r, r])
    for k, (r0, r1) in enumerate(bands):
        cols = np.where(alpha[r0:r1 + 1].any(axis=0))[0]
        x0, x1 = int(cols[0]), int(cols[-1]) + 1; y1 = r1 + 1
        if (x1 - x0) % 2: x1 = min(fw, x1 + 1)
        if (y1 - r0) % 2: y1 = min(fh, y1 + 1)
        crops = [f.crop((x0, r0, x1, y1)) for f in frames]
        out.append((x0, int(r0), x1 - x0, y1 - r0, vstrip(crops, name.replace(".png", "_%d.png" % k))))
    return out

CAT_NAMES = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK"]
def cats_used():
    browse = json.load(open(os.path.join(ROOT, "vst", "build", "browse.json")))
    return sorted({0} | {int(x["cat"]) for x in browse})

def screen_art():
    """the screen's dot-matrix art as a few shared filmstrips: every effect title (two strips of 256 x 64 frames,
    since one strip may not pass 12288 px), the category icons (24 and 36 px) and the LED"""
    browse = json.load(open(os.path.join(ROOT, "vst", "build", "browse.json")))
    g = np.zeros((pixel.TH, pixel.TW), bool); pixel.blit(g, pixel.text_grid("- EMPTY -", 2, 3, True), 8, 4)
    grids = [g]
    comm = 0
    for x in browse:
        if x["cover"]: g = pixel.cover_title(x["cover"]); comm += 1
        else: g = pixel.title_art(x["name"], x["fam"])
        grids.append(g)
    # 2.2.3: every title in its effect type's colour (light over deep), matching that type's icon -- painted into the
    # one shared strip (no extra space)
    cats = [0] + [int(x["cat"]) for x in browse]
    names = ["- EMPTY -"] + [x["name"] for x in browse]
    frames = [colour_dots(pixel.to_png(g, 2), title_colours(c, nm)) for g, c, nm in zip(grids, cats, names)]
    na = (len(frames) + 1) // 2
    shared = (vstrip(frames[:na], "titles_a.png"), na, vstrip(frames[na:], "titles_b.png"), len(frames) - na)
    titles = [shared] * 4
    ic = {sc: (vstrip([colour_dots(pixel.to_png(pixel.icon(c), sc), (type_colours(c)[0], type_colours(c)[0])) for c in range(12)], "icons%d.png" % (12 * sc)), 12) for sc in (2, 3)}
    icons = [ic] * 4
    leds = [Image.open(os.path.join(ROOT, "vst", p)).convert("RGBA") for p in A.led_pics()]
    led = (vstrip(leds, "leds.png"), 2)
    print("titles: %d in 2 strips per pedal (%d from community covers)" % (len(grids), comm))
    return titles, icons, led

# ------------------------------------------------------------------ layout
def Y(v): return v + YOFF
L = []
def w(line): L.append(line)

def build():
    global CATS_USED
    CATS_USED = cats_used()
    titles, icons, led = screen_art()
    bg_s = tab_stomp(); bg_e = tab_edit(); bg_l = tab_library(); bg_set = tab_settings()
    # 2.3: the cases -- one shared body strip and one print strip per pedal, a frame per finish
    bodies = [case_body(c) for c in range(NC)]
    body_strip = vstrip(bodies, "case_body.png", 2)
    prints = [banded([case_print(i, c) for c in range(NC)], "case_print%d.png" % (i + 1)) for i in range(4)]
    mini = vstrip([b.resize((72, 131), Image.LANCZOS) for b in bodies], "case_mini.png")
    badge_strip = vstrip([badge_body(c) for c in range(NC)], "badge_body.png", 2)
    badge_prints = [banded([badge_print(i, c) for c in range(NC)], "badge_print%d.png" % (i + 1)) for i in range(4)]
    swp = [swatch_pics(c) for c in range(NC)]
    kn = dark_knob_strip(KR, "knob")
    def fam_knob(r, name):
        st = SF.knob_strip(r, 64, pad=7); st.save(os.path.join(ART, name + "_strip.png")); return "art/%s_strip.png" % name
    kn_big = fam_knob(EKR, "knob_big")
    kn_sm = fam_knob(26, "knob_sm")
    kn_xs = kn_sm
    kn_ir = fam_knob(22, "knob_ir")
    fsw, fsize = A.footswitch(48)
    big_fsw, bfsize = fsw, fsize
    clear, tap_on = clear_pics()
    ck = clear_strip(16)
    arr = {"l": A.metal_button(64, 40, "◀", "fxl", 17), "r": A.metal_button(64, 40, "▶", "fxr", 17)}
    parr = {"l": A.metal_button(54, 40, "◀", "pl", 17), "r": A.metal_button(54, 40, "▶", "pr", 17)}
    act = {k: A.metal_button(wd, 62, t, "act_" + k, 17) for k, t, wd in (("rnd", "RANDOMIZE", 160), ("morph", "MORPH", 140), ("undo", "UNDO", 110), ("save", "SAVE", 110))}
    resc = A.metal_button(120, 40, "RESCAN", "rescan", 13)
    byp = A.toggle_pics(150, 40, "pedal", ("BYPASS", "ON"))
    segs = seg_pics(104, 40, "style")
    locks = [lock_pics(70, 40, k) for k in range(4)]
    rows = lib_rows(560, 58)
    tile()

    w("# Generated by tools/gen_ui.py -- edit that, not this.")
    w("style=html")
    for k, v in (("bg", "0e0e10"), ("panel", "1a1a1c"), ("ink", "eefaff"), ("ink_dim", "b4b0a4"), ("accent", "8ef0ff"),
                 ("accent_hi", "c0f8ff"), ("lcd", "04090d"), ("box", "04090d"), ("line", "5a5e64"), ("knob_dot", "8ef0ff"),
                 ("tile_on", "0a2834")):
        w("theme_%s=%s" % (k, v))
    w("scale_names=1")
    w("knob_look=drawn")
    w("qlink_bounds=column")

    # ---------------- STOMP
    w("[tab STOMP]")
    w("art file=%s fit=stretch" % bg_s)
    w('readout cx=585 cy=%d w=600 h=34 label="" key=top_patch box=0 tsize=32 tcolor=%s tweight=700 talign=left' % (Y(29), "ffd27a"))
    w('button cx=938 cy=%d w=54 h=40 label="" key=patch_prev img=%s img_on=%s' % (Y(29), parr["l"]["off"], parr["l"]["on"]))
    w('button cx=998 cy=%d w=54 h=40 label="" key=patch_next img=%s img_on=%s' % (Y(29), parr["r"]["off"], parr["r"]["on"]))
    w('toggle cx=1170 cy=%d label="" key=pedal img=%s img_on=%s w=150 h=40 ns=0 bw=150' % (Y(29), byp["off"], byp["on"]))
    for i in range(4):
        n = i + 1
        X = lambda dx: PX[i] + dx
        gx0, gy0, gx1, gy1 = X(LCD[0]), PY0 + LCD[1], X(LCD[2]), PY0 + LCD[3]
        w('meter cx=%d cy=%d w=%d h=%d key=s%d_case strip=%s frames=%d' % (PX[i] + PW // 2, Y(PY0 + PH // 2), PW, PH, n, body_strip, NC))
        for (bx, by, bw_, bh_, st) in prints[i]:   # 2.5: the silkscreen as small bands
            w('meter cx=%d cy=%d w=%d h=%d key=s%d_case strip=%s frames=%d' % (PX[i] + bx + bw_ // 2, Y(PY0 + by + bh_ // 2), bw_, bh_, n, st, NC))
        w('meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=%s frames=%d' % (gx0 + 18, Y(gy0 + 18), n, icons[i][2][0], icons[i][2][1]))
        w('readout cx=%d cy=%d w=62 h=24 label="" key=s%d_pg box=0 tsize=18 tcolor=%s tweight=700 talign=right' % (gx1 - 36, Y(gy0 + 17), n, LCD_DIM))
        # 2.2.3: next to the type icon, the effect's number in its type; then its number of all, in white
        w('readout cx=%d cy=%d w=68 h=24 label="" key=s%d_tnum box=0 tsize=18 tcolor=%s tweight=700 talign=left' % (gx0 + 34 + 34, Y(gy0 + 17), n, LCD_DIM))
        w('readout cx=%d cy=%d w=84 h=24 label="" key=s%d_num box=0 tsize=18 tcolor=%s tweight=700 talign=left' % (gx0 + 106 + 42, Y(gy0 + 17), n, "ffffff"))
        w('meter cx=%d cy=%d w=256 h=64 key=s%d_ta strip=%s frames=%d when=s%d_half:A' % (gx0 + 128, Y(PY0 + TITLE_Y + 32), n, titles[i][0], titles[i][1], n))
        w('meter cx=%d cy=%d w=256 h=64 key=s%d_tb strip=%s frames=%d when=s%d_half:B' % (gx0 + 128, Y(PY0 + TITLE_Y + 32), n, titles[i][2], titles[i][3], n))
        for j, cx in enumerate(COLS):
            w('readout cx=%d cy=%d w=84 h=22 label="" key=s%d_n%d box=0 tsize=18 tcolor=%s tweight=700' % (X(cx), Y(PY0 + 157), n, j + 1, LCD_DIM))
            w('readout cx=%d cy=%d w=86 h=30 label="" key=s%d_v%d box=0 tsize=30 tcolor=%s tweight=700' % (X(cx), Y(PY0 + 186), n, j + 1, LCD_INK))
        w('knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=%s frames=64 ns=0 vs=0 bw=256' % ((gx0 + gx1) // 2, Y(PY0 + TITLE_Y + 32), n, ck))
        w('button cx=%d cy=%d w=256 h=64 label="" key=s%d_page img=%s img_on=%s' % ((gx0 + gx1) // 2, Y(PY0 + 172), n, clear, tap_on))
        w('button cx=%d cy=%d w=64 h=40 label="" key=s%d_fx_prev img=%s img_on=%s' % (X(52), Y(PY0 + ARROW_Y), n, arr["l"]["off"], arr["l"]["on"]))
        w('button cx=%d cy=%d w=64 h=40 label="" key=s%d_fx_next img=%s img_on=%s' % (X(256), Y(PY0 + ARROW_Y), n, arr["r"]["off"], arr["r"]["on"]))
        for j, cx in enumerate(COLS):
            w('knob cx=%d cy=%d r=%d label="" key=s%d_k%d strip=%s frames=64 ns=0 vs=0 bw=84' % (X(cx), Y(PY0 + KNOB_Y), KR, n, j + 1, kn))
        w('meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=%s frames=2' % (X(154), Y(PY0 + LED_Y), n, led[0]))
        w('button cx=%d cy=%d w=%d h=%d label="" key=s%d_fsw img=%s img_on=%s' % (X(154), Y(PY0 + FSW_Y), fsize, fsize, n, fsw["off"], fsw["on"]))
    w('qlinks "STOMP" = ' + ",".join("s%d_sel,s%d_k1,s%d_k2,s%d_k3" % (n, n, n, n) for n in range(1, 5)))

    # ---------------- EDIT (one sub-page per pedal)
    w("[tab EDIT]")
    w("art file=%s fit=stretch" % bg_e)
    for i in range(4):
        n = i + 1; bank = 'banks="PEDAL %d"' % n
        bwid, bhei = BADGE[2] - BADGE[0], BADGE[3] - BADGE[1]
        w('meter cx=%d cy=%d w=%d h=%d key=s%d_case strip=%s frames=%d %s' % (BADGE[0] + bwid // 2, Y(BADGE[1] + bhei // 2), bwid, bhei, n, badge_strip, NC, bank))
        for (bx, by, bw_, bh_, st) in badge_prints[i]:
            w('meter cx=%d cy=%d w=%d h=%d key=s%d_case strip=%s frames=%d %s' % (BADGE[0] + bx + bw_ // 2, Y(BADGE[1] + by + bh_ // 2), bw_, bh_, n, st, NC, bank))
        # 2.4: the screen -- the type icon and the effect's coloured title art (the STOMP screen's), its name under it,
        # then type / knobs, the description and the status line
        w('meter cx=60 cy=%d w=36 h=36 key=s%d_cat strip=%s frames=12 %s' % (Y(62), n, icons[i][3][0], bank))
        # 3.0: top right of the screen -- the effect's number out of all, and its number within its type (no page index here)
        w('readout cx=391 cy=%d w=66 h=22 label="" key=s%d_num box=0 tsize=17 tcolor=%s tweight=700 talign=right %s' % (Y(50), n, "ffffff", bank))
        w('readout cx=391 cy=%d w=66 h=22 label="" key=s%d_tnum box=0 tsize=17 tcolor=%s tweight=700 talign=right %s' % (Y(74), n, LCD_DIM, bank))
        w('meter cx=218 cy=%d w=256 h=64 key=s%d_ta strip=%s frames=%d when=s%d_half:A %s' % (Y(78), n, titles[i][0], titles[i][1], n, bank))
        w('meter cx=218 cy=%d w=256 h=64 key=s%d_tb strip=%s frames=%d when=s%d_half:B %s' % (Y(78), n, titles[i][2], titles[i][3], n, bank))
        w('knob cx=218 cy=%d r=16 label="" key=s%d_sel strip=%s frames=64 ns=0 vs=0 bw=330 %s' % (Y(78), n, ck, bank))
        # 3.0: the name and the description in the effect type's title colour (the title art's light tone): one copy per
        # type in use, each shown only for its type (when=s<n>_cat), as the title art switches strips
        for cat in CATS_USED:
            hexc = "%02x%02x%02x" % type_colours(cat)[0]
            when = "when=s%d_cat:%s" % (n, CAT_NAMES[cat])
            w('readout cx=230 cy=%d w=376 h=32 label="" key=s%d_name box=0 tsize=28 tcolor=%s tweight=700 talign=left %s %s' % (Y(136), n, hexc, bank, when))
            for j in range(3):   # what the effect is and does (3.0: 28 px, up to three lines, for legibility)
                w('readout cx=230 cy=%d w=376 h=32 label="" key=s%d_e%d box=0 tsize=28 tcolor=%s tweight=700 talign=left %s %s' % (Y(197 + 32 * j), n, j + 1, hexc, bank, when))
        w('readout cx=230 cy=%d w=376 h=24 label="" key=s%d_info box=0 tsize=20 tcolor=%s tweight=600 talign=left %s' % (Y(165), n, LCD_ACC, bank))
        w('readout cx=230 cy=%d w=376 h=20 label="" key=status box=0 tsize=17 tcolor=%s talign=left %s' % (Y(292), LCD_DIM, bank))
        w('button cx=80 cy=%d w=64 h=40 label="" key=s%d_fx_prev img=%s img_on=%s %s' % (Y(E_ARR), n, arr["l"]["off"], arr["l"]["on"], bank))
        w('button cx=380 cy=%d w=64 h=40 label="" key=s%d_fx_next img=%s img_on=%s %s' % (Y(E_ARR), n, arr["r"]["off"], arr["r"]["on"], bank))
        w('toggle cx=230 cy=%d label="" key=s%d_lock img=%s img_on=%s w=70 h=40 ns=0 bw=80 %s' % (Y(E_LOCK), n, locks[i]["off"], locks[i]["on"], bank))
        w('button cx=230 cy=%d w=%d h=%d label="" key=s%d_fsw img=%s img_on=%s %s' % (Y(E_FSW), bfsize, bfsize, n, big_fsw["off"], big_fsw["on"], bank))
        w('meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=%s frames=2 %s' % (E_LED[0], Y(E_LED[1]), n, led[0], bank))
        for k, (kx, ky) in enumerate(EK):
            w('knob cx=%d cy=%d r=%d label="" key=s%d_p%d strip=%s frames=64 ns=21 vs=26 bw=170 ink=%s ink_dim=%s %s' % (
                kx, Y(ky), EKR, n, k + 1, kn_big, SF.VAL_INK, SF.VAL_INK, bank))
    for n in range(1, 5):
        w('qlinks "PEDAL %d" = s%d_p1,s%d_p2,s%d_p3,s%d_p4,s%d_p5,s%d_p6,s%d_p7,s%d_p8,s%d_p9,s%d_sel,s%d_lock,-' % ((n,) * 12))

    # ---------------- LIBRARY
    w("[tab LIBRARY]")
    w("art file=%s fit=stretch" % bg_l)
    lx, ly, lw, th, gap = LIB["list"]
    w('button cx=430 cy=%d w=54 h=40 label="" key=patch_prev img=%s img_on=%s' % (Y(39), parr["l"]["off"], parr["l"]["on"]))
    w('button cx=490 cy=%d w=54 h=40 label="" key=patch_next img=%s img_on=%s' % (Y(39), parr["r"]["off"], parr["r"]["on"]))
    w('knob cx=566 cy=%d r=26 label="" key=patch strip=%s frames=64 ns=0 vs=0 bw=60' % (Y(39), kn_xs))
    w('list x=%d y=%d w=%d h=%d cols=1 rows=8 th=%d gap=%d key=lib img=%s img_on=%s tsize=30 tcolor=%s tweight=700 tx=30' % (
        lx, Y(ly), lw, 8 * th + 7 * gap, th, gap, rows["off"], rows["on"], LCD_INK))
    ix0, iy0, ix1, iy1 = LIB["info"]
    w('readout cx=%d cy=%d w=600 h=44 label="" key=info_name box=0 tsize=42 tcolor=%s tweight=700 talign=left' % ((ix0 + 14 + ix0 + 614) // 2, Y(iy0 + 30), LCD_INK))
    w('readout cx=%d cy=%d w=600 h=22 label="" key=info_src box=0 tsize=18 tcolor=%s tweight=600 talign=left' % ((ix0 + 14 + ix0 + 614) // 2, Y(iy0 + 66), LCD_DIM))
    for k in range(4):
        yk = iy0 + 106 + k * 28
        w('meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=%s frames=12' % (ix0 + 26, Y(yk), k + 1, icons[0][2][0]))
        w('readout cx=%d cy=%d w=580 h=26 label="" key=info_fx%d box=0 tsize=22 tcolor=%s tweight=700 talign=left' % ((ix0 + 48 + ix0 + 628) // 2, Y(yk), k + 1, LCD_INK))
    w('readout cx=%d cy=%d w=600 h=22 label="" key=info_meta box=0 tsize=19 tcolor=%s tweight=700 talign=left' % ((ix0 + 14 + ix0 + 614) // 2, Y(iy0 + 230), LCD_ACC))
    for key, img_, cx, wd in (("randomize", act["rnd"], 712, 160), ("morph", act["morph"], 870, 140), ("undo", act["undo"], 1005, 110), ("save", act["save"], 1130, 110)):
        w('button cx=%d cy=%d w=%d h=62 label="" key=%s img=%s img_on=%s' % (cx, Y(342), wd, key, img_["off"], img_["on"]))
    w('enum_h cx=%d cy=%d sw=104 sh=40 key=style img=%s img_on=%s' % (896, Y(436), segs["off"], segs["on"]))
    w('knob cx=668 cy=%d r=24 label="" key=morph_amt strip=%s frames=64 ns=0 vs=17 bw=96 ink=2a2420 ink_dim=2a2420' % (Y(496), kn_sm))
    w('knob cx=768 cy=%d r=24 label="" key=master strip=%s frames=64 ns=0 vs=17 bw=96 ink=2a2420 ink_dim=2a2420' % (Y(496), kn_sm))
    w('knob cx=868 cy=%d r=24 label="" key=tempo strip=%s frames=64 ns=0 vs=17 bw=96 ink=2a2420 ink_dim=2a2420' % (Y(496), kn_sm))
    for k in range(4):
        w('toggle cx=%d cy=%d label="" key=s%d_lock img=%s img_on=%s w=70 h=40 ns=0 bw=74' % (985 + k * 80, Y(504), k + 1, locks[k]["off"], locks[k]["on"]))
    # 2.3: the Solid-Sun way -- an IR knob with its number and name in the glass beside it
    w('knob cx=650 cy=%d r=22 label="" key=ir_file strip=%s frames=64 ns=0 vs=0 bw=52' % (Y(594), kn_ir))
    w('readout cx=%d cy=%d w=424 h=28 label="" key=ir_file box=0 tsize=21 tcolor=%s tweight=700 talign=left' % (911, Y(595), LCD_INK))
    w('button cx=1200 cy=%d w=120 h=40 label="" key=rescan img=%s img_on=%s' % (Y(595), resc["off"], resc["on"]))
    w('readout cx=%d cy=%d w=620 h=24 label="" key=status box=0 tsize=18 tcolor=%s tweight=600 talign=left' % (936, Y(296), "a03018"))
    w('qlinks "LIBRARY" = patch,style,morph_amt,ir_file,master,tempo,s1_lock,s2_lock,s3_lock,s4_lock,-,-')
    w("qlinks_track = " + ",".join("s%d_sel,s%d_k1,s%d_k2,s%d_k3" % (n, n, n, n) for n in range(1, 5)))

    # ---------------- SETTINGS (2.3)
    w("[tab SETTINGS]")
    w("art file=%s fit=stretch" % bg_set)
    for i, (x0, y0, x1, y1) in enumerate(SET_PANEL):
        n = i + 1
        w('meter cx=%d cy=%d w=72 h=131 key=s%d_case strip=%s frames=%d' % (x0 + 56, Y(y0 + 120), n, mini, NC))
        w('readout cx=%d cy=%d w=170 h=36 label="" key=s%d_case box=0 tsize=30 tcolor=%s tweight=700 talign=left' % (x0 + 112 + 85, Y(y0 + 118), n, LCD_INK))
        for c in range(NC):
            sx, sy = x0 + (x1 - x0 - 4 * SW_W - 3 * SW_G) // 2 + (c % 4) * (SW_W + SW_G), SW_Y + (c // 4) * (SW_H + SW_G)
            w('toggle cx=%d cy=%d label="" key=s%d_cs_%d img=%s img_on=%s w=%d h=%d ns=0 bw=%d' % (sx + SW_W // 2, Y(sy + SW_H // 2), n, c + 1, swp[c]["off"], swp[c]["on"], SW_W, SW_H, SW_W))
    w('qlinks "SETTINGS" = s1_case,s2_case,s3_case,s4_case')
    # Q-Link column outlines (plugin coords x y w h), written into the built skin by tools/skin_post.py:
    # STOMP: each pedal's whole body; EDIT: the panel around the screen and knobs (all columns); LIBRARY: the
    # plate's border for the browse column, the knob + lock row for the others -- none crosses a screen or title
    stomp = ["%d %d %d %d" % (PX[i] - 4, PY0 - 4, PW + 8, H - (PY0 - 4)) for i in range(4)]   # each pedal's own frame
    allp = "%d %d %d %d" % (PX[0], PY0, PX[3] + PW - PX[0], PY1 - PY0)   # 3.0: SETTINGS -- one frame around all four
    panel = "16 14 1006 600"
    rects = {"STOMP": stomp}
    for n in range(1, 5): rects["PEDAL %d" % n] = [panel, panel, panel]
    rects["LIBRARY"] = ["10 8 1260 614", "616 452 652 112", "616 452 652 112"]
    rects["SETTINGS"] = [allp]   # 3.0: the page has one Q-Link column: one frame around all four panels (= the pedals)
    json.dump(rects, open(os.path.join(ROOT, "vst", "build", "qlink_rects.json"), "w"), indent=1)
    L[:] = [x for x in L if x]
    open(os.path.join(ROOT, "vst", "layout.conf"), "w").write("\n".join(L) + "\n")
    print("layout.conf: %d lines" % len(L))

if __name__ == "__main__":
    build()
