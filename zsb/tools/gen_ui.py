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
import flat as FL
import scene as SC
import art40 as ART40
CASES = CS.CASES
NC = len(CASES)
NPED = 8   # 4.0: eight pedals (STOMP 1-4, STOMP 5-8)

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
TYPE_OVERRIDE = {12: (255, 84, 92), 10: (196, 214, 232), 11: (255, 222, 150)}
def type_colours(cat):
    """2.2.3: one colour per effect type, so a type always looks the same: the light tone on top, the deep tone below.
    4.1: THRU / the empty pedal is a quiet grey."""
    if cat == 0: return (132, 138, 146), (112, 118, 126)
    # 4.0: rebalanced for the two new types -- the artist series is pink over purple (its own), studio tools coral,
    # the cab steel (it was magenta, too near the artists) and the custom pack cream
    if cat == 13: return (255, 128, 214), (150, 72, 255)
    if cat in TYPE_OVERRIDE: c = TYPE_OVERRIDE[cat]
    else: c = PADPAL[cat % 12]
    return _mix(c, (255, 255, 255), 0.25), _mix(c, (0, 0, 0), 0.12)
def title_colours(cat, name):
    return type_colours(cat)
def colour_lcd(im, cols):
    """3.2: the title picture in its type's colours (light over deep), alpha snapped to five steps so each strip stays
    a small palette image while the dots keep their soft LCD edges"""
    w_, h_ = im.size
    a = np.asarray(im.split()[3]).astype(np.int32)
    a = np.select([a < 24, a < 80, a < 140, a < 200], [0, 60, 115, 175], 255).astype(np.uint8)
    rgb = np.zeros((h_, w_, 3), np.uint8)
    rgb[: h_ // 2] = cols[0]; rgb[h_ // 2:] = cols[1]
    return Image.fromarray(np.dstack([rgb, a]), "RGBA")

def oled(mask, cols):
    """3.3: an OLED title: lit dots are solid blocks in the type's colours (light over deep), nothing else is drawn --
    two colours and clear, so each strip is a tiny palette PNG"""
    w_, h_ = mask.size
    rgb = np.zeros((h_, w_, 3), np.uint8)
    rgb[: h_ // 2] = cols[0]; rgb[h_ // 2:] = cols[1]
    return Image.fromarray(np.dstack([rgb, np.asarray(mask)]), "RGBA")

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
    """3.1: a flat display (near-black, a hairline edge) -- no bezel, glass or glare"""
    FL.screen(img, box, r=max(r, 8))

def knob_shadow(img, cx, cy, r, alpha=190):
    """3.1: flat design -- the knob's dark well is part of the knob picture; nothing baked under it"""
    return

def lcd_rule(img, x0, y, x1):
    FL.rule(img, x0, y, x1)

# ------------------------------------------------------------------ STOMP page geometry
TOP = (0, 0, 1280, 58)
PX = [12, 328, 644, 960]          # pedal left edges
PW, PY0, PY1 = 308, 64, 624
def P(i, dx, dy): return PX[i] + dx, PY0 + dy
LCD = (14, 30, 294, 270)          # 3.3: the screen, pedal-relative: the 80 x 64 dot OLED title picture and the knob row
LCD_RULE = 200                    # the line between the title picture and the knob read-out
ART_W, ART_H = 256, 134           # 3.4: the title picture fills the screen (128 x 67 dots, 2 px each, unlit dots not drawn)
ART_Y = 60                        # its top, pedal-relative (centred on the pedal)
ROW_N, ROW_V = 220, 248           # the knob names and values on the screen
COLS = [69, 154, 239]             # the three columns (screen params and knobs)
TITLE_Y = ART_Y
KNOB_Y, LED_Y, FSW_Y, NAME_Y, HINT_Y = 324, 400, 480, 0, 0   # 3.6: the LED sits above the footswitch; no STOMP n print
LED_X = 154
KR = 30

def draw_pedal(img, i):
    """3.1: on the board only the pedal's soft elevation shadow; the case itself is a filmstrip (any colour)"""
    FL.elevate(img, (PX[i], PY0, PX[i] + PW, PY1), 18, lift=6, blur=12, alpha=170)

PH = PY1 - PY0
def finish(w, h, c, seed):
    """3.1: a case finish is one flat colour"""
    return Image.new("RGB", (w, h), tuple(CASES[c][2]))

def case_wear(img, body, c, seed):
    return

def lcd_dots(img, cx, top, col=(19, 25, 31)):
    """3.2: the unlit dots of the 160 x 128 LCD behind the title picture (plugin coords: centre x, top)"""
    d = ImageDraw.Draw(img); pitch = 1.6 * S; x0, y0 = s(cx - ART_W / 2), s(top)
    for j in range(128):
        y = y0 + j * pitch
        for i in range(160):
            x = x0 + i * pitch
            d.rectangle((x + 0.3 * S, y + 0.3 * S, x + 1.3 * S - 1, y + 1.3 * S - 1), fill=col)

def case_body(c):
    """3.1: one pedal case in colour c: a flat rounded body and the flat screen. The knobs, LED and footswitch are their
    own pictures on top, so changing the colour changes only the paint"""
    name, fin, col, ink = CASES[c]
    cw, ch = s(PW), s(PH)
    img = Image.new("RGB", (cw, ch), (0, 0, 0))
    body = rr_mask(cw, ch, (0, 0, cw, ch), s(18))
    img.paste(Image.new("RGB", (cw, ch), tuple(col)), (0, 0), body)
    FL.screen(img, LCD, r=10)
    lcd_rule(img, LCD[0] + 8, LCD_RULE, LCD[2] - 8)
    out = img.convert("RGBA"); out.putalpha(body)
    return out.resize((PW, PH), Image.LANCZOS)

def case_print(i, c):
    """3.1: pedal i's print on colour c, clean type in the case's ink: transparent elsewhere"""
    name, fin, col, ink = CASES[c]
    cw, ch = s(PW), s(PH)
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    FL.text(img, (PW - 22, 18), "FX %d" % (i + 1), "Bold", 18, tuple(ink), "rm")   # 3.6.6: the only print on the face, top right
    return img.resize((PW, PH), Image.LANCZOS)

def family_board():
    """3.1: the board: one flat dark surface"""
    return Image.new("RGB", (s(W), s(H)), FL.BG)

def top_bar(img, title="Z-STOMP", sub="BOUTIQUE EDITION", lcd_box=(270, 11, 900, 47)):
    """3.1: a flat header: the family's four colour dots, the name, a flat display for the patch name"""
    FL.card(img, (10, 5, 1270, 55), r=10, fill=FL.SURF, lift=2)
    FL.family_dots(img, 30, 30, r=5, gap=14)
    FL.text(img, (88, 25), title, "Bold", 22, FL.TXT, "lm")
    if sub: FL.text(img, (89, 44), sub, "Medium", 8.5, FL.TXT2, "lm", spacing=1.6)
    if lcd_box: FL.screen(img, lcd_box, r=8)

HOLE = (LCD[0] + 10, LCD[1] + 10, LCD[2] - 10, LCD[3] - 10)   # 3.3: the screen's inside, the same on every case
def tab_stomp(body0=None):
    img = family_board()
    top_bar(img, sub="BOUTIQUE  ·  PEDALS", lcd_box=None)   # 3.6: no patch-name bar (MPC's own header shows the preset)
    FL.text(img, (600, 30), "DRAG A PEDAL'S FX NUMBER TO CHANGE ITS COLOUR", "Medium", 13.5, FL.TXT2, spacing=0.6)
    for i in range(4): draw_pedal(img, i)
    if body0 is not None:   # 3.3: the screen's inside lives on the board, so the case strips leave it out
        inner = body0.crop(HOLE).convert("RGB").resize((s(HOLE[2] - HOLE[0]), s(HOLE[3] - HOLE[1])), Image.LANCZOS)
        for i in range(4): img.paste(inner, (s(PX[i] + HOLE[0]), s(PY0 + HOLE[1])))
    return save(img, "bg_stomp.png", (W, H))

# ------------------------------------------------------------------ EDIT pages (one per pedal)
EG = (34, 30, 426, 404)              # 3.2: the PEDAL page's screen: the title picture, then name, type, description
E_ART = (230, 44)                    # the title picture's centre x and top
E_HINT, E_LOCK, E_FSW, E_LED = 428, (96, 508), 508, (346, 508)   # the hint; lock, footswitch, LED in one row
EK = [(560, 128), (740, 128), (920, 128), (560, 306), (740, 306), (920, 306), (560, 484), (740, 484), (920, 484)]
EKR = 40
EDIT_INK = SF.INK            # 2.2: dark print on the white plate
EDIT_BG = None
def tab_edit():
    """3.1: flat: the dark board, the screen and the knob card; each pedal's colour comes from its badge on the right"""
    global EDIT_BG
    img = family_board()
    EDIT_BG = img.copy()
    FL.card(img, (448, 16, 1012, 612), r=16, fill=FL.SURF, lift=3)   # the nine knobs
    FL.card(img, (16, 16, 444, 612), r=16, fill=FL.SURF, lift=3)    # screen, lock, footswitch
    lcd_window(img, (EG[0], EG[1], EG[2], EG[3]), r=10)
    lcd_rule(img, EG[0] + 10, E_ART[1] + ART_H + 6, EG[2] - 10)
    return save(img, "bg_edit.png", (W, H))

BADGE = (1032, 22, 1256, 606)
def badge_body(c):
    """3.1: the PEDAL page's plate in colour c: flat, with a soft shadow (the number is a separate print strip)"""
    x0, y0, x1, y1 = BADGE
    name, fin, col, ink = CASES[c]
    bw, bh = s(x1 - x0), s(y1 - y0)
    base = EDIT_BG.crop((s(x0), s(y0), s(x1), s(y1)))
    body = rr_mask(bw, bh, (s(4), s(4), bw - s(4), bh - s(10)), s(16))
    shadow(base, body, (0, s(5)), s(8), 150)
    base.paste(Image.new("RGB", (bw, bh), tuple(col)), (0, 0), body)
    return base.resize((x1 - x0, y1 - y0), Image.LANCZOS).convert("RGBA")

def badge_print(i, c):
    x0, y0, x1, y1 = BADGE
    name, fin, col, ink = CASES[c]
    bw, bh = s(x1 - x0), s(y1 - y0)
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((bw // 2, s(66)), "PEDAL", font=FL.font("Bold", 24), fill=tuple(ink), anchor="mm")
    d.text((bw // 2, s(290)), str(i + 1), font=FL.font("Bold", 230), fill=tuple(ink), anchor="mm")
    d.text((bw // 2, s(506)), name, font=FL.font("Medium", 19), fill=tuple(ink), anchor="mm")
    d.text((bw // 2, s(540)), "DRAG FOR COLOUR", font=FL.font("Medium", 13.5), fill=tuple(ink), anchor="mm")   # 4.0: the colour is picked here
    return img.resize((x1 - x0, y1 - y0), Image.LANCZOS)

# ------------------------------------------------------------------ SETTINGS page (2.3)
# 2.4: each panel's bezel is exactly its pedal's body on STOMP (same frame, same Q-Link outline)
SET_BEZEL = 9
SET_PANEL = [(PX[i] + SET_BEZEL, PY0 + SET_BEZEL, PX[i] + PW - SET_BEZEL, PY1 - SET_BEZEL) for i in range(4)]
SW_W, SW_H, SW_G, SW_Y = 62, 52, 6, 288
def tab_settings():
    """3.1: the case-colour page: the board and header of STOMP, a flat card where each pedal stands, with its pedal in
    miniature, the colour's name and the twenty swatches to tap"""
    img = family_board()
    top_bar(img, "SETTINGS", "PEDAL CASES  ·  TAP A SWATCH  ·  Q-LINKS 1-4 TURN THEM", lcd_box=None)
    for i, (x0, y0, x1, y1) in enumerate(SET_PANEL):
        FL.card(img, (PX[i], PY0, PX[i] + PW, PY1), r=18, fill=FL.SURF, lift=6)
        lcd_rule(img, x0 + 10, 270, x1 - 10)
        FL.text(img, (x0 + 16, y0 + 22), "PEDAL %d" % (i + 1), "Bold", 18, FL.TXT, "lm")
        FL.text(img, (x0 + 112, y0 + 84), "CASE", "Bold", 13.5, FL.TXT2, "lm", spacing=1.2)
    return save(img, "bg_settings.png", (W, H))

def swatch_pics(c):
    """3.1: a flat colour tile; on = a white ring"""
    return FL.swatch(SW_W, SW_H, CASES[c][2], c)

def ring_pics(w, h):
    z = 4; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((z, z, w * z - z, h * z - z), 9 * z, outline=(255, 255, 255, 255), width=3 * z)
    d.rounded_rectangle((4 * z, 4 * z, w * z - 4 * z, h * z - 4 * z), 7 * z, outline=(0, 0, 0, 200), width=z)
    on = im.resize((w, h), Image.LANCZOS); on.save(os.path.join(ART, "swatch_on.png"))
    Image.new("RGBA", (w, h), (0, 0, 0, 0)).save(os.path.join(ART, "swatch_off.png"))
    return "art/swatch_off.png", "art/swatch_on.png"

# ------------------------------------------------------------------ LIBRARY page
# 3.6.4: the LIBRARY page consolidated: on the left the patch's screen (drag it, or turn Q-Link 1, to change patch),
# the status line and the cab IR loader; on the right everything that makes or changes patches: randomize, morph,
# undo, save, the random style, morph amount and level, and the pedal locks
LIB = dict(info=(26, 58, 614, 330), left=(10, 5, 630, 612), right=(640, 5, 1270, 612))
LACT = [(728, "randomize", "RANDOMIZE"), (879, "morph", "MORPH"), (1030, "undo", "UNDO"), (1181, "save", "SAVE")]
LR = dict(act=64, status=354, style=184, knobs=316, locks=520, ir=482)
LKNOB = [(810, "morph_amt", "MORPH AMOUNT"), (1100, "master", "LEVEL")]
LLOCK = [684 + 76 * k for k in range(8)]   # 4.0: eight pedals
def tab_library():
    img = family_board()
    FL.card(img, LIB["left"], r=14, fill=FL.SURF, lift=2)
    FL.family_dots(img, 30, 31, r=5, gap=14)
    FL.text(img, (88, 31), "LIBRARY", "Bold", 22, FL.TXT, "lm")
    FL.text(img, (614, 31), "DRAG THE SCREEN OR TURN Q-LINK 1 TO CHANGE PATCH", "Bold", 12.5, FL.TXT2, "rm", spacing=0.4)
    lcd_window(img, LIB["info"], r=10)
    x0, y0, x1, y1 = LIB["info"]
    lcd_rule(img, x0 + 14, y0 + 96, x1 - 14)
    lcd_rule(img, x0 + 14, y0 + 236, x1 - 14)
    lcd_window(img, (26, LR["status"] - 17, 614, LR["status"] + 17), r=8)
    FL.rule(img, 28, LR["ir"] - 92, 612, col=FL.LINE)
    FL.text(img, (32, LR["ir"] - 68), "CAB IR", "Bold", 13.5, FL.TXT2, "lm", spacing=1.0)
    lcd_window(img, (148, LR["ir"] - 26, 614, LR["ir"] + 26), r=8)
    FL.text(img, (32, 572), "IRS: ZSTOMPDATA/IR  ·  RESCAN AFTER ADDING FILES", "Medium", 12.5, FL.TXT2, "lm", spacing=0.4)
    FL.card(img, LIB["right"], r=14, fill=FL.SURF, lift=2)
    rx0, ry0, rx1, ry1 = LIB["right"]
    def label(y, t): FL.text(img, (rx0 + 22, y), t, "Bold", 13.5, FL.TXT2, "lm", spacing=1.0)
    FL.rule(img, rx0 + 18, LR["act"] + 48, rx1 - 18, col=FL.LINE)
    label(LR["style"] - 46, "RANDOM STYLE")
    FL.rule(img, rx0 + 18, LR["style"] + 42, rx1 - 18, col=FL.LINE)
    for x, _, t in LKNOB: FL.text(img, (x, LR["knobs"] - 64), t, "Bold", 13.5, FL.TXT2, spacing=1.0)
    FL.rule(img, rx0 + 18, 410, rx1 - 18, col=FL.LINE)
    label(436, "LOCK PEDALS  (RANDOMIZE AND MORPH LEAVE THEM ALONE)")
    return save(img, "bg_library.png", (W, H))

# ------------------------------------------------------------------ EFFECTS page (4.0 rebuild)
# four rack units side by side (Z-Rack's blades), each with every knob: the screen (type, numbers, the title picture,
# the loaded IR), then three rows of three knobs under small screens that name them and show their values
EBX = [8 + k * 318 for k in range(4)]; EBW = 310
EBT, EBB = 62, 622
EHDR = 82                              # the unit's head row: FX n, LED, bypass
ESCR = (10, 102, 300, 284)             # the screen, unit-relative x (absolute y)
EART_Y = 124                           # the title picture's top
EIR_Y = 270                            # the IR read-out (CabIR, rigs, IR Verb)
EKX = [56, 155, 254]
EMINI = [314, 424, 534]                # the small screens' centres, a row each; the knob under each
EKNOB_DY = 52
EFACE = (40, 43, 49)
def tab_effects(half):
    img = family_board()
    top_bar(img, sub="BOUTIQUE  ·  EFFECTS %s" % ("1-4", "5-8")[half], lcd_box=(270, 11, 820, 47))
    for k, x0 in enumerate(EBX):
        FL.card(img, (x0, EBT, x0 + EBW, EBB), r=8, fill=EFACE, lift=3)
        d = ImageDraw.Draw(img)
        d.rectangle((s(x0 + 6), s(EBT), s(x0 + EBW - 6), s(EBT + 1)), fill=(64, 69, 77))
        FL.text(img, (x0 + 18, EHDR), "FX %d" % (half * 4 + k + 1), "Bold", 18, FL.TXT, "lm", spacing=1.0)
        sx0, sy0, sx1, sy1 = ESCR
        FL.screen(img, (x0 + sx0, sy0, x0 + sx1, sy1), r=8)
        for my in EMINI:
            for kx in EKX:
                FL.screen(img, (x0 + kx - 47, my - 24, x0 + kx + 47, my + 24), r=6)
    return save(img, "bg_effects%d.png" % (half + 1), (W, H))

# ------------------------------------------------------------------ UNIT page (4.0 beta 4: Z-Stomp's EFFECTS, Z-Rack's UNIT)
U_LEFT, U_MID, U_RIGHT = (16, 16, 444, 612), (448, 16, 1012, 612), (1028, 16, 1264, 612)
U_IRP = dict(label=456, name=516, note=574)
U_CX = (U_RIGHT[0] + U_RIGHT[2]) // 2
U_PLATE, U_LED, U_BYP, U_OUTL, U_OUT, U_QL, U_SAVE = 74, 150, 202, 252, 318, 410, 590
UNIT_RECTS = ["16 14 996 600", "18 %d 424 %d" % (U_IRP["label"] - 20, 604 - (U_IRP["label"] - 20)), "%d 14 %d 598" % (U_RIGHT[0] + 2, U_RIGHT[2] - U_RIGHT[0] - 4)]
def unit_bg(name, irnote, word, ql=("1     EFFECT", "2-10  KNOBS 1-9", "11    BYPASS", "12    OUTPUT")):
    img = family_board()
    for box in (U_LEFT, U_MID, U_RIGHT): FL.card(img, box, r=16, fill=FL.SURF, lift=3)
    lcd_window(img, EG, r=10)
    lcd_rule(img, EG[0] + 10, E_ART[1] + ART_H + 6, EG[2] - 10)
    FL.text(img, (40, U_IRP["label"]), "IR", "Bold", 13.5, FL.TXT2, "lm", spacing=1.0)
    FL.screen(img, (34, U_IRP["name"] - 26, 426, U_IRP["name"] + 26), r=8)
    FL.text(img, (U_CX, U_OUTL), "OUTPUT", "Bold", 13.5, FL.TXT2, spacing=1.0)
    # 4.2: no hints, Q-Link legend or data-folder note: the screen says it already (the MPC shows the Q-Link page itself)
    return save(img, name, (W, H))

def unit_plates(prefix, title, fmt, count, single=False):
    """the right column's head: the plugin's name and the unit's number, ONE static picture per unit (2026-11-28).
    It used to be a 2-frame strip on s<n>_on (lit while on); on the MPC the strip could show both frames at once --
    the name printed twice. Now unit_lines bakes the picture into that sub-page's background: stated once, nothing moves.
    single: one line "TITLE UNIT n" (Z-Rack 4.4.1's look); otherwise the name over the number."""
    out = []
    for n in range(1, count + 1):
        fw, fh = 220, 110
        im = Image.new("RGBA", (s(fw), s(fh)), (0, 0, 0, 0))
        sub = fmt % n
        if single or not sub:
            FL.text(im, (fw / 2, fh / 2), ("%s %s" % (title, sub)).strip(), "Bold", 24, FL.TXT)
        else:
            FL.text(im, (fw / 2, 35), title, "Bold", 30, FL.TXT)
            FL.text(im, (fw / 2, 77), sub, "Bold", 20, FL.ACC, spacing=2.0)
        nm = "%s%d.png" % (prefix, n)
        im.resize((fw, fh), Image.LANCZOS).save(os.path.join(ART, nm), optimize=True); out.append("art/" + nm)
    return out

def unit_lines(n, bank, plate, byp, sv, icons, titles, kn_big, ck):
    E = []
    E.append('meter cx=56 cy=%d w=36 h=36 key=s%d_cat strip=%s frames=14 %s' % (Y(56), n, icons[n - 1][3][0], bank))
    E.append('readout cx=391 cy=%d w=66 h=22 label="" key=s%d_num box=0 tsize=17 tcolor=ffffff tweight=700 talign=right %s' % (Y(50), n, bank))
    E.append('readout cx=391 cy=%d w=66 h=22 label="" key=s%d_tnum box=0 tsize=17 tcolor=%s tweight=700 talign=right %s' % (Y(74), n, LCD_DIM, bank))
    for g, (strip, nf) in enumerate(titles[n - 1]):
        E.append('meter cx=%d cy=%d w=%d h=%d key=s%d_tf strip=%s frames=%d when=s%d_tg:G%d %s' % (E_ART[0], Y(E_ART[1] + ART_H // 2), ART_W, ART_H, n, strip, nf, n, g + 1, bank))
    E.append('knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=%s frames=64 ns=0 vs=0 bw=256 %s' % (E_ART[0], Y(E_ART[1] + ART_H // 2), n, ck, bank))
    ty = E_ART[1] + ART_H + 22
    for cat in CATS_USED:
        hexc = "%02x%02x%02x" % type_colours(cat)[0]
        for j in range(4):
            E.append('readout cx=230 cy=%d w=376 h=32 label="" key=s%d_e%d box=0 tsize=28 tcolor=%s tweight=700 talign=left %s when=s%d_cat:%s' % (Y(ty + 34 + 31 * j), n, j + 1, hexc, bank, n, CAT_NAMES[cat]))
    E.append('readout cx=230 cy=%d w=376 h=24 label="" key=s%d_info box=0 tsize=20 tcolor=%s tweight=600 talign=left %s' % (Y(ty), n, LCD_ACC, bank))
    for k, (kx, ky) in enumerate(EK):
        E.append('knob cx=%d cy=%d r=%d label="" key=s%d_p%d strip=%s frames=64 ns=21 vs=26 bw=170 ink=%s ink_dim=%s %s' % (
            kx, Y(ky), EKR, n, k + 1, kn_big, FL.HEX(FL.TXT), FL.HEX(FL.TXT2), bank))
    E.append('button cx=370 cy=%d w=120 h=40 label="" key=rescan img=art/rescan_off.png img_on=art/rescan_on.png %s' % (Y(U_IRP["label"]), bank))
    E.append('readout cx=230 cy=%d w=384 h=30 label="" key=s%d_ir box=0 tsize=21 tcolor=%s tweight=700 talign=left %s' % (Y(U_IRP["name"]), n, LCD_INK, bank))
    E.append('art file=%s x=%d y=%d w=220 h=110 fit=stretch %s' % (plate, U_CX - 110, Y(U_PLATE) - 55, bank))   # baked: no strip
    E.append('meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=art/leds.png frames=2 %s' % (U_CX, Y(U_LED), n, bank))
    E.append('button cx=%d cy=%d w=150 h=48 label="" key=s%d_fsw img=%s img_on=%s %s' % (U_CX, Y(U_BYP), n, byp["off"], byp["on"], bank))
    E.append('knob cx=%d cy=%d r=40 label="" key=master strip=%s frames=64 ns=0 vs=24 bw=150 ink=%s ink_dim=%s %s' % (U_CX, Y(U_OUT), kn_big, FL.HEX(FL.TXT), FL.HEX(FL.TXT2), bank))
    if sv: E.append('button cx=%d cy=%d w=160 h=44 label="" key=save img=%s img_on=%s %s' % (U_CX, Y(U_SAVE), sv["off"], sv["on"], bank))
    return E

# ------------------------------------------------------------------ controls
def dark_knob_strip(r, name, pointer=(240, 240, 232)):
    """3.1: the plugin's one flat knob (flat.knob_strip)"""
    return FL.knob_strip(r, name)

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
    return FL.segment(w, h, name)

def lock_pics(w, h, k):
    return FL.lock(w, h, k)

def lib_rows(w, h):
    return FL.rows(w, h)

def tile():
    """3.1: the browser tile: four flat pedals and the name"""
    Wt, Ht = 540, 220
    img = Image.new("RGB", (Wt, Ht), FL.BG); d = ImageDraw.Draw(img)
    for k in range(4):
        x = 24 + k * 58
        d.rounded_rectangle((x, 30, x + 50, 190), 9, fill=FL.FAMILY[k])
        d.rounded_rectangle((x + 6, 40, x + 44, 72), 5, fill=FL.SCREEN)
        d.line((x + 11, 56, x + 39, 56), fill=FL.ACC, width=2)
        for kx in (x + 14, x + 25, x + 36): d.ellipse((kx - 4, 82, kx + 4, 90), fill=FL.WELL)
        d.ellipse((x + 14, 138, x + 36, 160), fill=(58, 63, 70))
    d.text((262, 92), "Z STOMP", font=ImageFont.truetype(GF + "Poppins-Bold.ttf", 48), fill=FL.TXT, anchor="lm")
    d.text((264, 136), "M P C   M U L T I   F X", font=ImageFont.truetype(GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
    img.resize((270, 110), Image.LANCZOS).save(os.path.join(ART, "tile.png"))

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

CAT_NAMES = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK",
             "STUDIO", "ARTIST"]   # 4.0
def cats_used():
    browse = json.load(open(os.path.join(ROOT, "vst", "build", "browse.json")))
    return sorted({0} | {int(x["cat"]) for x in browse})

def screen_art():
    """the screen's dot-matrix art as a few shared filmstrips: every effect title (two strips of 256 x 64 frames,
    since one strip may not pass 12288 px), the category icons (24 and 36 px) and the LED"""
    browse = json.load(open(os.path.join(ROOT, "vst", "build", "browse.json")))
    # 3.2: a 160 x 128 dot picture of the gear per effect (scene.py), in its type's colour (light over deep), 256 x 205 px;
    # TITLE_PER of them per filmstrip (a strip may not pass 12288 px)
    entries = [("EMPTY", "THRU", "", 0, None, 0)] + [(x["name"], x["fam"], x.get("flav", ""), len(x["params"]), x["cover"], int(x["cat"])) for x in browse]
    frames = []
    for nm, fam, flav, np_, cover, cat in entries:
        frames.append(oled(SC.render_oled(ART40.picture(nm, fam, flav, np_, cat)), title_colours(cat, nm)))   # 4.0: big pictures, no banners
    per = 12288 // ART_H
    groups = [(vstrip(frames[g:g + per], "titles_%d.png" % (g // per)), len(frames[g:g + per])) for g in range(0, len(frames), per)]
    titles = [groups] * NPED
    comm = sum(1 for e in entries if e[4])
    ic = {sc: (vstrip([colour_dots(pixel.to_png(pixel.icon(c), sc), (type_colours(c)[0], type_colours(c)[0])) for c in range(14)], "icons%d.png" % (12 * sc)), 14) for sc in (2, 3)}
    icons = [ic] * NPED
    leds = [Image.open(os.path.join(ROOT, "vst", p)).convert("RGBA") for p in FL.leds()]
    led = (vstrip(leds, "leds.png"), 2)
    print("titles: %d pictures in %d strips (%d from community covers)" % (len(frames), len(groups), comm))
    return titles, icons, led

# ------------------------------------------------------------------ layout
def Y(v): return v + YOFF
L = []
def w(line): L.append(line)

def build():
    global CATS_USED
    CATS_USED = cats_used()
    titles, icons, led = screen_art()
    # 2.3: the cases -- one shared body strip and one print strip per pedal, a frame per finish
    bodies = [case_body(c) for c in range(NC)]
    # 3.3: the body as four bands around the screen's inside (on the board instead): a third fewer pixels to decode
    body_bands = []
    fw_, fh_ = bodies[0].size
    for k, (x0, y0, x1, y1) in enumerate(((0, 0, fw_, HOLE[1]), (0, HOLE[1], HOLE[0], HOLE[3]), (HOLE[2], HOLE[1], fw_, HOLE[3]), (0, HOLE[3], fw_, fh_))):
        body_bands.append((x0, y0, x1 - x0, y1 - y0, vstrip([b.crop((x0, y0, x1, y1)) for b in bodies], "case_body_%d.png" % k, 2)))
    bg_s = tab_stomp(bodies[0]); tab_edit()   # 4.0 beta 4: PEDALS, and EFFECTS as Z-Rack's UNIT page
    bg_u = unit_bg("bg_effects.png", "ZSTOMPDATA: IR, REVERBIR, NAM", "FX 1-8")
    bg_ur = unit_bg("bg_unit_rack.png", "ZRACKDATA: IR, REVERBIR, NAM", "UNITS 1-4")
    plates_s = unit_plates("plate_zs", "Z-STOMP", "FX %d", NPED)
    plates_r = unit_plates("plate_zr", "Z-RACK", "UNIT %d", 4, single=True)
    bg_uq = unit_bg("bg_unit_quad.png", "ZQUADDATA: IR, REVERBIR, NAM", "SLOTS 1-4")   # Z-Quad 1.0 (tools/gen_quad.py)
    plates_q = unit_plates("plate_zq", "Z-QUAD", "SLOT %d", 4)
    bg_un = unit_bg("bg_unit_nano.png", "ZFXNANODATA: IR, REVERBIR, NAM", None, ql=("1     EFFECT", "2-10  KNOBS 1-9", "11    OUTPUT"))   # Z-FX-Nano 1.0 (tools/gen_nano.py)
    plates_n = unit_plates("plate_zn", "Z-FX NANO", "%.0s", 1)
    bg_u4 = unit_bg("bg_unit_n4.png", "ZFXNANO4DATA: IR, REVERBIR, NAM", "SLOTS 1-4", ql=("1     EFFECT", "2-10  KNOBS 1-9", "11    OUTPUT"))   # Z-FX-Nano-4 1.0 (tools/gen_nano4.py)
    plates_4 = unit_plates("plate_z4", "NANO 4", "SLOT %d", 4)
    ubyp = FL.button(150, 48, "BYPASS", "ubyp", 14)
    usave = FL.button(160, 44, "SAVE CHAIN", "usave", 13)
    prints = [banded([case_print(i, c) for c in range(NC)], "case_print%d.png" % (i + 1)) for i in range(NPED)]
    # 3.1: one flat knob design everywhere, in every size the pages use
    kn = FL.knob_strip(KR, "knob")
    kn_big = FL.knob_strip(EKR, "knob_big")
    kn_sm = FL.knob_strip(24, "knob_sm")
    kn_xs = FL.knob_strip(22, "knob_xs")
    kn_ir = kn_xs
    fsw, fsize = FL.footswitch(48)
    big_fsw, bfsize = fsw, fsize
    clear, tap_on = clear_pics()
    ck = clear_strip(16)
    # 3.1: the preset (patch) arrows, flat like the rest; the effect arrows are gone (the selector and title drag stay)
    parr = {"l": FL.button(54, 40, "<", "pl"), "r": FL.button(54, 40, ">", "pr")}
    savb = FL.button(120, 40, "SAVE", "save", 14)
    ebyp = FL.button(100, 34, "BYPASS", "fx_byp", 13)
    resc = FL.button(120, 40, "RESCAN", "rescan", 13)   # (Z-Rack's UNIT pages)
    byp = FL.switch(150, 40, ("BYPASS", "ON"), "pedal")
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

    # ---------------- PEDALS (4.0 rebuild): one tab, two Q-Link sub-pages -- pedals 1-4, then pedals 5-8
    w("[tab PEDALS]")
    w("art file=%s fit=stretch" % bg_s)
    w('button cx=978 cy=%d w=54 h=40 label="" key=patch_prev img=%s img_on=%s' % (Y(30), parr["l"]["off"], parr["l"]["on"]))
    w('button cx=1038 cy=%d w=54 h=40 label="" key=patch_next img=%s img_on=%s' % (Y(30), parr["r"]["off"], parr["r"]["on"]))
    # 4.3: no all-FX switch -- the MPC's own insert bypass does that (the parameter stays; the engine ignores it)
    for half in (0, 1):
        bank = 'banks="PEDALS %s"' % ("1-4", "5-8")[half]
        for i in range(4):
            n = half * 4 + i + 1
            X = lambda dx: PX[i] + dx
            gx0, gy0, gx1, gy1 = X(LCD[0]), PY0 + LCD[1], X(LCD[2]), PY0 + LCD[3]
            for (bx, by, bw_, bh_, st) in body_bands:
                w('meter cx=%d cy=%d w=%d h=%d key=s%d_case strip=%s frames=%d %s' % (PX[i] + bx + bw_ // 2, Y(PY0 + by + bh_ // 2), bw_, bh_, n, st, NC, bank))
            for (bx, by, bw_, bh_, st) in prints[n - 1]:
                w('meter cx=%d cy=%d w=%d h=%d key=s%d_case strip=%s frames=%d %s' % (PX[i] + bx + bw_ // 2, Y(PY0 + by + bh_ // 2), bw_, bh_, n, st, NC, bank))
            w('meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=%s frames=%d %s' % (gx0 + 18, Y(gy0 + 16), n, icons[n - 1][2][0], icons[n - 1][2][1], bank))
            w('readout cx=%d cy=%d w=62 h=24 label="" key=s%d_pg box=0 tsize=18 tcolor=%s tweight=700 talign=right %s' % (gx1 - 38, Y(gy0 + 15), n, LCD_DIM, bank))
            w('readout cx=%d cy=%d w=68 h=24 label="" key=s%d_tnum box=0 tsize=18 tcolor=%s tweight=700 talign=left %s' % (gx0 + 34 + 34, Y(gy0 + 15), n, LCD_DIM, bank))
            w('readout cx=%d cy=%d w=84 h=24 label="" key=s%d_num box=0 tsize=18 tcolor=%s tweight=700 talign=left %s' % (gx0 + 106 + 42, Y(gy0 + 15), n, "ffffff", bank))
            for g, (strip, nf) in enumerate(titles[n - 1]):
                w('meter cx=%d cy=%d w=%d h=%d key=s%d_tf strip=%s frames=%d when=s%d_tg:G%d %s' % (X(PW // 2), Y(PY0 + ART_Y + ART_H // 2), ART_W, ART_H, n, strip, nf, n, g + 1, bank))
            for j, cx in enumerate(COLS):
                w('readout cx=%d cy=%d w=86 h=24 label="" key=s%d_n%d box=0 tsize=19 tcolor=%s tweight=700 %s' % (X(cx), Y(PY0 + ROW_N), n, j + 1, LCD_DIM, bank))
                w('readout cx=%d cy=%d w=88 h=32 label="" key=s%d_v%d box=0 tsize=30 tcolor=%s tweight=700 %s' % (X(cx), Y(PY0 + ROW_V), n, j + 1, LCD_INK, bank))
            w('knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=%s frames=64 ns=0 vs=0 bw=256 %s' % (X(PW // 2), Y(PY0 + ART_Y + ART_H // 2), n, ck, bank))
            w('button cx=%d cy=%d w=272 h=60 label="" key=s%d_page img=%s img_on=%s %s' % (X(PW // 2), Y(PY0 + (ROW_N + ROW_V) // 2), n, clear, tap_on, bank))
            w('knob cx=%d cy=%d r=16 label="" key=s%d_case strip=%s frames=64 ns=0 vs=0 bw=96 %s' % (X(PW - 52), Y(PY0 + 15), n, ck, bank))   # drag the FX number: the colour
            for j, cx in enumerate(COLS):
                w('knob cx=%d cy=%d r=%d label="" key=s%d_k%d strip=%s frames=64 ns=0 vs=0 bw=84 %s' % (X(cx), Y(PY0 + KNOB_Y), KR, n, j + 1, kn, bank))
            w('meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=%s frames=2 %s' % (X(LED_X), Y(PY0 + LED_Y), n, led[0], bank))
            w('button cx=%d cy=%d w=%d h=%d label="" key=s%d_fsw img=%s img_on=%s %s' % (X(154), Y(PY0 + FSW_Y), fsize, fsize, n, fsw["off"], fsw["on"], bank))
    for half in (0, 1):
        w('qlinks "PEDALS %s" = ' % ("1-4", "5-8")[half] + ",".join("s%d_sel,s%d_k1,s%d_k2,s%d_k3" % (n, n, n, n) for n in range(half * 4 + 1, half * 4 + 5)))

    # ---------------- EFFECTS (4.0 beta 4): Z-Rack's UNIT page for each pedal -- one effect, its screen and description,
    # nine big knobs, bypass + LED, output, save; one sub-page per pedal (FX 1 .. FX 8)
    w("[tab EFFECTS]")
    w("art file=%s fit=stretch" % bg_u)
    fxl, fxr = FL.arrow(40, 64, True, "fxarr_l"), FL.arrow(40, 64, False, "fxarr_r")   # 4.3: as on Z-Rack's units
    for n in range(1, NPED + 1):   # 4.3: no SAVE CHAIN -- the MPC's own SAVE / LOAD keep the chain
        for line in unit_lines(n, 'banks="FX %d"' % n, plates_s[n - 1], ubyp, None, icons, titles, kn_big, ck): w(line)
        w('button cx=62 cy=200 w=40 h=64 label="" key=s%d_prev img=%s img_on=%s banks="FX %d"' % (n, fxl["off"], fxl["on"], n))
        w('button cx=398 cy=200 w=40 h=64 label="" key=s%d_next img=%s img_on=%s banks="FX %d"' % (n, fxr["off"], fxr["on"], n))
    for n in range(1, NPED + 1):
        w('qlinks "FX %d" = s%d_sel,%s,s%d_fsw,master' % (n, n, ",".join("s%d_p%d" % (n, j) for j in range(1, 10)), n))
    w("qlinks_track = " + ",".join("s%d_sel,s%d_k1,s%d_k2,s%d_k3" % (n, n, n, n) for n in range(1, 5)))

    # Z-Rack's UNIT pages: the same editor for units 1-4, its own plates and backdrop (gen_zfx.py takes these lines)
    R = ["art file=%s fit=stretch" % bg_ur]
    for n in range(1, 5):
        R += unit_lines(n, 'banks="UNIT %d"' % n, plates_r[n - 1], ubyp, usave, icons, titles, kn_big, ck)
    for n in range(1, 5):
        R.append('qlinks "UNIT %d" = s%d_sel,%s,s%d_fsw,master' % (n, n, ",".join("s%d_p%d" % (n, j) for j in range(1, 10)), n))
    os.makedirs(os.path.join(ROOT, "vst", "build"), exist_ok=True)
    open(os.path.join(ROOT, "vst", "build", "unit_rack.conf"), "w").write("\n".join(R) + "\n")
    Q = ["art file=%s fit=stretch" % bg_uq]   # Z-Quad: the same page, no SAVE
    for n in range(1, 5):
        Q += unit_lines(n, 'banks="SLOT %d"' % n, plates_q[n - 1], ubyp, None, icons, titles, kn_big, ck)
    for n in range(1, 5):
        Q.append('qlinks "SLOT %d" = s%d_sel,%s,s%d_fsw,master' % (n, n, ",".join("s%d_p%d" % (n, j) for j in range(1, 10)), n))
    open(os.path.join(ROOT, "vst", "build", "unit_quad.conf"), "w").write("\n".join(Q) + "\n")

    N = ["art file=%s fit=stretch" % bg_un]   # Z-FX-Nano: the one unit, no SAVE, no sub-pages
    N += unit_lines(1, "", plates_n[0], ubyp, None, icons, titles, kn_big, ck)
    N.append('qlinks "FX" = s1_sel,%s,master' % ",".join("s1_p%d" % j for j in range(1, 10)))
    open(os.path.join(ROOT, "vst", "build", "unit_nano.conf"), "w").write("\n".join(N) + "\n")

    N4 = ["art file=%s fit=stretch" % bg_u4]   # Z-FX-Nano-4: the editor for slots 1-4, no SAVE (gen_nano4.py drops the bypass)
    for n in range(1, 5):
        N4 += unit_lines(n, 'banks="SLOT %d"' % n, plates_4[n - 1], ubyp, None, icons, titles, kn_big, ck)
    for n in range(1, 5):
        N4.append('qlinks "SLOT %d" = s%d_sel,%s,master' % (n, n, ",".join("s%d_p%d" % (n, j) for j in range(1, 10))))
    open(os.path.join(ROOT, "vst", "build", "unit_n4.conf"), "w").write("\n".join(N4) + "\n")

    # Q-Link column outlines (plugin coords x y w h), written into the built skin by tools/skin_post.py:
    # PEDALS: each pedal's whole body; EFFECTS: the screen and knobs, the IR panel, the right column
    stomp = ["%d %d %d %d" % (PX[i] - 4, PY0 - 4, PW + 8, H - (PY0 - 4)) for i in range(4)]
    rects = {"PEDALS 1-4": stomp, "PEDALS 5-8": stomp}
    for n in range(1, NPED + 1): rects["FX %d" % n] = UNIT_RECTS
    json.dump(rects, open(os.path.join(ROOT, "vst", "build", "qlink_rects.json"), "w"), indent=1)
    L[:] = [x for x in L if x]
    open(os.path.join(ROOT, "vst", "layout.conf"), "w").write("\n".join(L) + "\n")
    print("layout.conf: %d lines" % len(L))

if __name__ == "__main__":
    build()
