#!/usr/bin/env python3
"""scene.py -- Z Stomp 3.2's screen titles: one 160 x 128 dot-matrix picture per effect, drawn here.

The top 100 rows show the gear the effect is (or the gear it is modelled on): a stompbox in that pedal's shape, an
amp combo or a head on its cabinet with the right grille, a bass stack, a cab with its mic, a tape echo, a spring
tank, a plate, a hall, a turntable, a cassette, a radio, a sampler, a rack compressor with its VU meter, a graphic EQ,
a wah or whammy treadle, a rotary speaker, a keyboard... picked from the effect's family, flavour, name and
description, and varied per name. The bottom rows hold the name in the 5x7 dot font. Effects from the
ZoomMultistompZDL community pack show their own on-device cover (MIT) above the name.
All drawing is 1-bit (PIL mode "1"), so every dot is either lit or not, as on a real LCD."""
import hashlib, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixel
from fx_desc import DESC

TW, TH, ART_H = 160, 128, 100

def _h(name, k=0): return int(hashlib.md5((name + "|" + str(k)).encode()).hexdigest()[:8], 16)

# ---------------------------------------------------------------- drawing kit (all coordinates in dots)
class Pic:
    def __init__(self):
        self.im = Image.new("1", (TW, TH), 0)
        self.d = ImageDraw.Draw(self.im)
    def rect(self, x0, y0, x1, y1, fill=False, w=1):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
        self.d.rectangle((x0, y0, x1, y1), outline=1, fill=1 if fill else None, width=w)
    def rrect(self, x0, y0, x1, y1, r, fill=False, w=1): self.d.rounded_rectangle((x0, y0, x1, y1), r, outline=1, fill=1 if fill else None, width=w)
    def clear(self, x0, y0, x1, y1): self.d.rectangle((x0, y0, x1, y1), fill=0)
    def line(self, *pts, w=1): self.d.line(pts, fill=1, width=w)
    def circ(self, cx, cy, r, fill=False, w=1): self.d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=1, fill=1 if fill else None, width=w)
    def ell(self, x0, y0, x1, y1, fill=False, w=1): self.d.ellipse((x0, y0, x1, y1), outline=1, fill=1 if fill else None, width=w)
    def dot(self, x, y): self.d.point((x, y), fill=1)
    def poly(self, pts, fill=False): self.d.polygon(pts, outline=1, fill=1 if fill else None)
    def arc(self, box, a0, a1, w=1): self.d.arc(box, a0, a1, fill=1, width=w)
    def text(self, s, x, y, sx=1, sy=1, bold=False, center=True):
        g = pixel.text_grid(s, sx, sy, bold)
        h, w = g.shape
        x0 = x - w // 2 if center else x
        for yy, xx in zip(*np.nonzero(g)):
            if 0 <= x0 + xx < TW and 0 <= y + yy < TH: self.dot(x0 + xx, y + yy)
        return w
    def grid(self): return np.asarray(self.im, dtype=bool).copy()
    def pattern(self, x0, y0, x1, y1, fn):
        """draw fn(Pic) on a scratch picture and keep only what falls inside the box (grille patterns)"""
        t = Pic(); fn(t)
        m = Image.new("1", (TW, TH), 0); ImageDraw.Draw(m).rectangle((x0, y0, x1, y1), fill=1)
        a = np.asarray(t.im, bool) & np.asarray(m, bool)
        cur = np.asarray(self.im, bool) | a
        self.im = Image.fromarray((cur * 255).astype(np.uint8)).convert("1"); self.d = ImageDraw.Draw(self.im)

def knob(p, cx, cy, r=3, ang=None):
    p.circ(cx, cy, r)
    a = math.radians(ang if ang is not None else -60)
    p.line(cx, cy, cx + round(r * math.cos(a)), cy + round(r * math.sin(a)))

def footswitch(p, cx, cy, r=5):
    p.circ(cx, cy, r); p.circ(cx, cy, r - 2, fill=True)

# ---------------------------------------------------------------- emblems (small motifs printed on boxes)
def emblem(p, kind, cx, cy, w=26, h=12):
    x0, x1, y0, y1 = cx - w // 2, cx + w // 2, cy - h // 2, cy + h // 2
    if kind == "sine":
        pts = [(x0 + i, round(cy - (h / 2 - 1) * math.sin(i / w * 4 * math.pi))) for i in range(w + 1)]; p.line(*pts)
    elif kind == "sine2":
        for ph, a in ((0, 1.0), (1.2, 0.6)):
            pts = [(x0 + i, round(cy - (h / 2 - 1) * a * math.sin(i / w * 4 * math.pi + ph))) for i in range(w + 1)]; p.line(*pts)
    elif kind == "square":
        q = w // 4; pts = []
        for k in range(4): pts += [(x0 + k * q, y0 if k % 2 == 0 else y1), (x0 + (k + 1) * q, y0 if k % 2 == 0 else y1)]
        p.line(*pts)
    elif kind == "swirl":
        pts = [(round(cx + (1 + t * 0.55) * math.cos(t)), round(cy + (1 + t * 0.4) * math.sin(t))) for t in np.linspace(0, 4 * math.pi, 60)]; p.line(*pts)
    elif kind == "zig":
        q = w // 6; p.line(*[(x0 + k * q, y1 if k % 2 == 0 else y0) for k in range(7)])
    elif kind == "bolt":
        p.poly([(cx + 2, y0), (cx - 4, cy + 1), (cx, cy + 1), (cx - 2, y1), (cx + 5, cy - 2), (cx + 1, cy - 2)], fill=True)
    elif kind == "fuzz":
        for k in range(9):
            a = k / 9 * 2 * math.pi; p.line(cx, cy, cx + round(7 * math.cos(a)), cy + round(5 * math.sin(a)))
    elif kind == "env":
        p.line((x0, y1), (x0 + w // 5, y0), (x0 + w // 2, cy), (x1 - w // 5, cy), (x1, y1))
    elif kind == "vee":
        p.line((x0, cy - 2), (cx - 3, cy - 2), (cx, y1), (cx + 3, cy - 2), (x1, cy - 2))
    elif kind == "stairs":
        q = w // 5; p.line(*sum([[(x0 + k * q, y1 - k * 2), (x0 + (k + 1) * q, y1 - k * 2)] for k in range(5)], []))
    elif kind == "echo":
        for k in range(4): p.rect(x0 + k * 7, cy - (5 - k), x0 + k * 7 + 3, cy + (5 - k), fill=k == 0)
    elif kind == "rev":
        p.line((x1, cy), (x0 + 3, cy)); p.line((x0 + 3, cy), (x0 + 7, cy - 4)); p.line((x0 + 3, cy), (x0 + 7, cy + 4))
        for k in range(3): p.rect(x1 - 4 - k * 6, cy - 2 - k, x1 - 2 - k * 6, cy + 2 + k)
    elif kind == "up":
        p.line((cx, y1), (cx, y0)); p.line((cx, y0), (cx - 4, y0 + 4)); p.line((cx, y0), (cx + 4, y0 + 4))
        p.text("+", cx + 9, cy - 3)
    elif kind == "comp":
        p.line((x0, y1), (cx, cy - 1), (x1, cy - 3)); p.line((x0, y1), (x1, y0))
    elif kind == "gate":
        p.line((x0, cy), (x0 + 6, cy)); p.rect(x0 + 6, y0, x1 - 6, y1); p.line((x1 - 6, cy), (x1, cy))
    elif kind == "glitch":
        for k in range(5): p.rect(x0 + k * 5, cy - 4 + (k * 3) % 7, x0 + k * 5 + 3, cy + (k * 5) % 5, fill=k % 2 == 0)
    elif kind == "ring":
        p.circ(cx - 4, cy, 5); p.circ(cx + 4, cy, 5)
    elif kind == "waves":
        for k in range(3): p.arc((cx - 4 - 4 * k, cy - 4 - 4 * k, cx + 4 + 4 * k, cy + 4 + 4 * k), -50, 50)
        p.circ(cx - 6, cy, 1, fill=True)
    elif kind == "sun":
        p.circ(cx, cy, 4, fill=True)
        for k in range(8):
            a = k / 8 * 2 * math.pi; p.line(cx + round(6 * math.cos(a)), cy + round(6 * math.sin(a)), cx + round(8 * math.cos(a)), cy + round(8 * math.sin(a)))
    elif kind == "skull":
        p.circ(cx, cy - 1, 5, fill=True); p.clear(cx - 3, cy - 2, cx - 2, cy - 1); p.clear(cx + 2, cy - 2, cx + 3, cy - 1); p.rect(cx - 2, cy + 3, cx + 2, cy + 5)
    elif kind == "tape":
        p.circ(cx - 6, cy, 4); p.circ(cx + 6, cy, 4); p.line((cx - 6, cy + 4), (cx + 6, cy + 4))
    elif kind == "vinyl":
        p.circ(cx, cy, 6); p.circ(cx, cy, 3); p.dot(cx, cy)
    else:   # "dots"
        for k in range(5): p.circ(x0 + 3 + k * 5, cy, 1, fill=True)

# ---------------------------------------------------------------- gear
def stompbox(p, name, knobs=3, emb="zig", shape="std", v=0, label=True):
    """a stompbox seen from the top: body, knobs, a label panel with an emblem, LED, footswitch, jacks"""
    if shape == "round":      # a Fuzz Face-style round pedal
        cx, cy, r = 80, 52, 44
        p.circ(cx, cy, r, w=2); p.circ(cx, cy, r - 4)
        knob(p, cx - 14, cy - 22, 5); knob(p, cx + 14, cy - 22, 5, 200)
        emblem(p, emb, cx, cy - 4, 30, 10)
        p.rect(cx - 20, cy + 6, cx + 20, cy + 10, fill=True)
        footswitch(p, cx, cy + 25, 7)
        for jx in (cx - r - 4, cx + r):   # jacks
            p.rect(jx, cy - 3, jx + 4, cy + 3, fill=True)
        return
    if shape == "wide":       # a Big Muff-style wide box
        x0, y0, x1, y1 = 22, 6, 138, 96
    elif shape == "small":    # a mini booster
        x0, y0, x1, y1 = 52, 14, 108, 96
    elif shape == "wedge":    # a RAT-style wedge (drawn with a slanted top edge)
        x0, y0, x1, y1 = 42, 8, 118, 96
    elif shape == "twin":     # a dual-footswitch box
        x0, y0, x1, y1 = 30, 8, 130, 96
    else:
        x0, y0, x1, y1 = 46, 6, 114, 96
    if shape == "wedge": p.poly([(x0, y0 + 8), (x1, y0), (x1, y1), (x0, y1)])
    else: p.rrect(x0, y0, x1, y1, 4, w=2)
    p.rect(x0 - 4, y0 + 22, x0, y0 + 30, fill=True); p.rect(x1, y0 + 22, x1 + 4, y0 + 30, fill=True)   # jacks
    k = max(1, min(knobs, 6 if shape in ("wide", "twin") else 4))
    rows = 1 if k <= 3 or shape in ("wide", "twin") else 2
    per = k if rows == 1 else (k + 1) // 2
    span = x1 - x0 - 14
    for i in range(k):
        r_, c_ = (0, i) if rows == 1 else (i // per, i % per)
        kx = x0 + 7 + (span * (2 * c_ + 1)) // (2 * per)
        ky = y0 + 14 + r_ * 16 + (4 if shape == "wedge" else 0)
        knob(p, kx, ky, 5 if k <= 3 else 4, -120 + (_h(name, i) % 240))
    var = _h(name, 77) % 4
    if var == 1 and shape in ("std", "wide"):   # a mini toggle switch
        p.rect(x1 - 14, y0 + 30, x1 - 10, y0 + 33, fill=True); p.line((x1 - 12, y0 + 30), (x1 - 9, y0 + 26))
    elif var == 2:                               # four screws
        for (sx, sy) in ((x0 + 4, y0 + 4), (x1 - 4, y0 + 4), (x0 + 4, y1 - 4), (x1 - 4, y1 - 4)): p.dot(sx, sy)
    elif var == 3 and shape == "std":            # a stripe across the body
        p.line((x0 + 2, y1 - 26), (x1 - 2, y1 - 26))
    ly = y0 + (34 if rows == 1 else 48)
    p.rect(x0 + 6, ly, x1 - 6, ly + 18)                       # the label panel
    emblem(p, emb, (x0 + x1) // 2, ly + 9, min(30, x1 - x0 - 20), 12)
    p.circ((x0 + x1) // 2, ly + 25, 2, fill=True)            # LED
    if shape == "twin":
        footswitch(p, x0 + (x1 - x0) // 4, y1 - 12, 6); footswitch(p, x1 - (x1 - x0) // 4, y1 - 12, 6)
    else:
        footswitch(p, (x0 + x1) // 2, y1 - 13, 7)

def treadle(p, name, kind="wah"):
    """a wah / whammy treadle in side view"""
    p.poly([(26, 88), (134, 88), (134, 80), (30, 80)])          # the base
    p.poly([(30, 78), (134, 52), (134, 60), (34, 82)], fill=False)   # the rocker
    for k in range(6): p.line((48 + k * 14, 76 - k * 3), (54 + k * 14, 74 - k * 3))   # grip
    p.rect(24, 88, 136, 92, fill=True)
    if kind == "whammy":
        p.rect(36, 20, 86, 44); emblem(p, "up", 61, 32, 30, 14)
        for k in range(3): knob(p, 100 + k * 12, 30, 4)
    else:
        p.circ(116, 88, 3, fill=True); p.line((120, 70), (130, 66))
        emblem(p, "vee", 70, 28, 40, 16)

def amp_combo(p, name, grille="black", knobs=6, v=0):
    x0, y0, x1, y1 = 12, 14, 148, 96
    p.rrect(x0, y0, x1, y1, 3, w=2)
    p.rect(64, 6, 96, 10); p.line((64, 10), (64, 14)); p.line((96, 10), (96, 14))   # the handle
    if grille == "chime":   # Class-A: control panel on top, diamond grille, a top vent
        p.rect(x0 + 4, y0 + 4, x1 - 4, y0 + 16)
        for i in range(knobs): knob(p, x0 + 16 + i * ((x1 - x0 - 30) // max(1, knobs - 1)), y0 + 10, 3)
        gy0 = y0 + 20
        def diamonds(t):
            for x in range(x0 + 4, x1, 8):
                for y in range(gy0, y1, 8): t.poly([(x + 4, y), (x + 8, y + 4), (x + 4, y + 8), (x, y + 4)])
        p.pattern(x0 + 4, gy0, x1 - 4, y1 - 4, diamonds)
        p.clear(68, 58, 92, 66); p.rect(68, 58, 92, 66); p.text("~", 80, 59)
        return
    p.rect(x0 + 4, y0 + 4, x1 - 4, y0 + 16, fill=grille == "black")      # the control panel (black on blackface)
    for i in range(knobs):
        kx = x0 + 14 + i * ((x1 - x0 - 28) // max(1, knobs - 1))
        if grille == "black": p.clear(kx - 3, y0 + 7, kx + 3, y0 + 13); knob(p, kx, y0 + 10, 3)
        else: knob(p, kx, y0 + 10, 3)
    gx0, gy0, gx1, gy1 = x0 + 5, y0 + 21, x1 - 5, y1 - 5
    p.rect(gx0, gy0, gx1, gy1)
    if grille == "tweed":
        p.pattern(gx0, gy0, gx1, gy1, lambda t: [t.line((gx0 + k, gy1), (gx0 + k + (gy1 - gy0), gy0)) for k in range(-80, 160, 5)])
        p.rect(gx0, gy0, gx1, gy1)
    elif grille == "orange":
        for y in range(gy0 + 3, gy1, 3): p.line((gx0 + 2, y), (gx1 - 2, y))
        p.rect(gx0 - 2, gy0 - 2, gx1 + 2, gy1 + 2)
    else:   # blackface / brown / silver: thin vertical threads, the speakers showing through
        for x in range(gx0 + 2, gx1, 3): p.line((x, gy0 + 1), (x, gy1 - 1))
        n = 2 if knobs >= 6 else 1
        for i in range(n):
            cx = (gx0 + gx1) // 2 + (i * 2 - (n - 1)) * 30
            p.clear(cx - 18, (gy0 + gy1) // 2 - 18, cx + 18, (gy0 + gy1) // 2 + 18)
            p.circ(cx, (gy0 + gy1) // 2, 17); p.circ(cx, (gy0 + gy1) // 2, 6)
    p.clear(118, 74, 140, 82); p.rect(118, 74, 140, 82)   # the logo plate
    p.line((122, 78), (136, 78))

def amp_stack(p, name, head="plate", cab="4x12", knobs=6, v=0):
    """a head on its cabinet"""
    hx0, hy0, hx1, hy1 = 22, 4, 138, 30
    p.rrect(hx0, hy0, hx1, hy1, 2, w=2)
    if head == "plate":      # a gold/white control plate across the front
        p.rect(hx0 + 4, hy0 + 14, hx1 - 4, hy1 - 4)
        for i in range(knobs): knob(p, hx0 + 14 + i * ((hx1 - hx0 - 28) // max(1, knobs - 1)), hy0 + 20, 2)
        p.rect(hx0 + 30, hy0 + 4, hx1 - 30, hy0 + 10)   # the logo
        p.line((hx0 + 36, hy0 + 7), (hx1 - 36, hy0 + 7))
    elif head == "diamond":  # a diamond-plate face
        for x in range(hx0 + 4, hx1 - 4, 6):
            for y in range(hy0 + 4, hy0 + 12, 6): p.poly([(x + 3, y), (x + 6, y + 3), (x + 3, y + 6), (x, y + 3)])
        p.rect(hx0 + 4, hy0 + 15, hx1 - 4, hy1 - 3, fill=True)
        for i in range(knobs):
            kx = hx0 + 12 + i * ((hx1 - hx0 - 24) // max(1, knobs - 1)); p.clear(kx - 2, hy0 + 17, kx + 2, hy0 + 21); p.dot(kx, hy0 + 19)
    elif head == "frame":    # picture-frame head
        p.rect(hx0 + 4, hy0 + 4, hx1 - 4, hy1 - 4, w=2)
        for i in range(knobs): knob(p, hx0 + 14 + i * ((hx1 - hx0 - 28) // max(1, knobs - 1)), hy0 + 17, 3)
    else:                    # plain black front, silver knobs
        p.rect(hx0 + 4, hy0 + 6, hx1 - 4, hy1 - 4, fill=True)
        for i in range(knobs):
            kx = hx0 + 12 + i * ((hx1 - hx0 - 24) // max(1, knobs - 1)); p.clear(kx - 3, hy0 + 15, kx + 3, hy0 + 21); p.circ(kx, hy0 + 18, 2)
    cx0, cy0, cx1, cy1 = 18, 33, 142, 98
    p.rrect(cx0, cy0, cx1, cy1, 2, w=2)
    if cab == "8x10":
        for i in range(8): p.circ(cx0 + 18 + (i % 4) * 29, cy0 + 16 + (i // 4) * 32, 11)
    elif cab == "2x15":
        for i in range(2): p.circ(cx0 + 33 + i * 58, (cy0 + cy1) // 2, 24); p.circ(cx0 + 33 + i * 58, (cy0 + cy1) // 2, 8)
    elif cab == "checker":   # the classic basket-weave grille
        for x in range(cx0 + 4, cx1 - 3, 4):
            for y in range(cy0 + 4, cy1 - 3, 4):
                if (x // 4 + y // 4) % 2: p.dot(x, y); p.dot(x + 1, y + 1)
        p.clear(cx1 - 30, cy1 - 14, cx1 - 6, cy1 - 6); p.rect(cx1 - 30, cy1 - 14, cx1 - 6, cy1 - 6)
    else:
        for i in range(4):
            sx, sy = cx0 + 34 + (i % 2) * 56, cy0 + 17 + (i // 2) * 31
            p.circ(sx, sy, 13); p.circ(sx, sy, 4)

def bass_head_cab(p, name, knobs=6):
    big = "8x10" if any(k in DESC.get(name, "") for k in ("8x10", "SVT")) else "2x15" if "B-15" in DESC.get(name, "") or "Flip" in name else "4x10" if "Bassman" in DESC.get(name, "") else "8x10"
    if big == "4x10":
        amp_stack(p, name, "plain", "4x12", knobs)
    else:
        amp_stack(p, name, "plain", big, knobs)

def cabinet(p, name, n=4):
    x0, y0, x1, y1 = 14, 6, 120, 96
    p.rrect(x0, y0, x1, y1, 3, w=2)
    pos = [(41, 29), (93, 29), (41, 73), (93, 73)] if n == 4 else [(67, 51)]
    for (sx, sy) in pos: p.circ(sx, sy, 19 if n == 4 else 34); p.circ(sx, sy, 7 if n == 4 else 12); p.dot(sx, sy)
    # the mic on its stand, in front
    p.rect(126, 34, 134, 50, fill=True); p.line((130, 50), (130, 96)); p.line((122, 96), (138, 96))
    p.line((126, 40), (122, 40)); p.line((122, 40), (118, 38))

def tape_echo(p, name, v=0):
    """a tape echo: two reels, the tape path past the heads, a control strip"""
    p.rrect(8, 8, 152, 96, 4, w=2)
    for cx in (40, 120):
        p.circ(cx, 40, 24); p.circ(cx, 40, 5, fill=True)
        for k in range(3):
            a = k / 3 * 2 * math.pi + v; p.line(cx + round(7 * math.cos(a)), 40 + round(7 * math.sin(a)), cx + round(20 * math.cos(a)), 40 + round(20 * math.sin(a)))
    p.line((40, 64), (64, 70), (96, 70), (120, 64))
    for hx in (66, 80, 94): p.rect(hx - 3, 70, hx + 3, 76, fill=True)
    p.rect(14, 82, 146, 92)
    for i in range(6): knob(p, 26 + i * 22, 87, 3)

def cassette(p, name, deck=False):
    x0, y0, x1, y1 = 16, 14, 144, 92
    p.rrect(x0, y0, x1, y1, 5, w=2)
    p.rect(x0 + 10, y0 + 8, x1 - 10, y0 + 18)       # the label
    p.line((x0 + 14, y0 + 13), (x1 - 40, y0 + 13))
    p.rrect(48, 40, 112, 62, 3)                     # the window
    for cx in (60, 100):
        p.circ(cx, 51, 8); p.circ(cx, 51, 3)
        for k in range(6): a = k / 6 * 2 * math.pi; p.dot(cx + round(5 * math.cos(a)), 51 + round(5 * math.sin(a)))
    p.poly([(36, y1), (44, 76), (116, 76), (124, y1)])
    for hx in (56, 80, 104): p.circ(hx, 84, 2)

def dictaphone(p, name):
    p.rrect(54, 4, 106, 96, 6, w=2)
    for y in range(12, 36, 4): p.line((62, y), (98, y))
    p.rrect(62, 42, 98, 62, 2); p.circ(72, 52, 4); p.circ(88, 52, 4)
    for i, bx in enumerate((62, 74, 86)): p.rect(bx, 70, bx + 10, 78, fill=i == 1)
    p.circ(80, 88, 3, fill=True)

def turntable(p, name):
    p.rrect(8, 8, 152, 94, 3, w=2)
    cx, cy = 66, 51
    p.circ(cx, cy, 38)
    for r in (34, 29, 24, 19): p.arc((cx - r, cy - r, cx + r, cy + r), 200, 330)
    p.circ(cx, cy, 11); p.circ(cx, cy, 2, fill=True)
    p.circ(130, 22, 6); p.circ(130, 22, 2, fill=True)          # the tonearm pivot
    p.line((130, 22), (132, 64), (104, 78), w=2)
    p.rect(100, 76, 108, 82, fill=True)
    knob(p, 136, 84, 4)

def radio(p, name):
    p.line((112, 4), (138, 30), w=1); p.circ(112, 4, 1, fill=True)   # the antenna
    p.rrect(14, 28, 146, 96, 8, w=2)
    p.circ(52, 62, 26)
    for r in (20, 14, 8): p.circ(52, 62, r)
    p.rect(88, 38, 138, 56)
    for x in range(92, 136, 4): p.line((x, 52), (x, 54 if x % 8 else 48))
    p.line((110, 40), (110, 55), w=2)
    knob(p, 98, 76, 7); knob(p, 126, 76, 7, 30)

def sampler(p, name):
    p.rrect(10, 8, 150, 96, 4, w=2)
    p.rect(18, 16, 78, 36, fill=True); p.clear(21, 19, 75, 33); p.text("12-BIT", 48, 23)
    for i in range(4): knob(p, 96 + i * 13, 24, 4)
    for r in range(2):
        for c in range(6):
            p.rrect(18 + c * 22, 46 + r * 22, 34 + c * 22, 62 + r * 22, 2, fill=(c + r) % 5 == 0)

def rack(p, name, meter=True, knobs=4):
    """a rack unit: ears, a VU meter, knobs"""
    p.rect(4, 22, 156, 80, w=2)
    for ex in (8, 152): p.circ(ex, 30, 2); p.circ(ex, 72, 2)
    if meter:
        p.rect(16, 30, 64, 72)
        p.arc((20, 40, 60, 80), 200, 340)
        for k in range(7):
            a = math.radians(200 + k * 140 / 6); p.line(40 + round(17 * math.cos(a)), 60 + round(17 * math.sin(a)), 40 + round(20 * math.cos(a)), 60 + round(20 * math.sin(a)))
        a = math.radians(250 + _h(name) % 60); p.line((40, 66), (40 + round(22 * math.cos(a)), 66 + round(22 * math.sin(a))))
        x0 = 76
    else:
        x0 = 20
    n = knobs
    for i in range(n): knob(p, x0 + 8 + i * ((148 - x0 - 16) // max(1, n - 1)) if n > 1 else 110, 46, 6, -100 + (_h(name, i) % 200))
    for i in range(n): p.line((x0 + 4 + i * ((148 - x0 - 16) // max(1, n - 1)), 58), (x0 + 12 + i * ((148 - x0 - 16) // max(1, n - 1)), 58))
    p.rect(x0, 64, 148, 72)

def graphic_eq(p, name, bands=7):
    stompbox(p, name, 0, "dots", "wide")
    p.clear(28, 10, 132, 54)
    for i in range(bands):
        x = 36 + i * (88 // max(1, bands - 1))
        p.line((x, 14), (x, 52))
        y = 20 + (_h(name, i) % 26); p.rect(x - 3, y, x + 3, y + 4, fill=True)

def di_box(p, name):
    p.rrect(36, 16, 124, 92, 4, w=2)
    for i in range(3): knob(p, 54 + i * 26, 32, 6)
    p.circ(60, 66, 9); p.circ(60, 66, 2, fill=True)
    for k in range(3): a = k / 3 * 2 * math.pi + 0.5; p.dot(60 + round(5 * math.cos(a)), 66 + round(5 * math.sin(a)))
    p.rect(84, 58, 112, 74); p.text("DI", 98, 63)

def spring_tank(p, name):
    p.rect(6, 30, 154, 74, w=2)
    p.rect(12, 38, 24, 66, fill=True); p.rect(136, 38, 148, 66, fill=True)
    for k, y in enumerate((45, 59)):
        pts = []
        for x in range(26, 135):
            pts.append((x, y + round(4 * math.sin((x - 26) * 0.9 + k))))
        p.line(*pts)
    p.text("~ SPRING ~", 80, 82)

def plate(p, name):
    p.rect(14, 10, 146, 92, w=2)
    p.rect(24, 20, 136, 82)
    for (x, y) in ((24, 20), (136, 20), (24, 82), (136, 82)):
        p.line((x, y), (14 if x < 80 else 146, 10 if y < 50 else 92))
    p.rect(74, 44, 86, 58, fill=True)
    for r in (16, 26, 36): p.arc((80 - r, 51 - r, 80 + r, 51 + r), 300, 60)

def hall(p, name, kind="hall"):
    if kind == "cathedral":
        p.poly([(80, 2), (92, 30), (68, 30)])
        p.rect(64, 30, 96, 96, w=2)
        p.rect(30, 46, 64, 96); p.rect(96, 46, 130, 96)
        p.poly([(30, 46), (47, 32), (64, 46)]); p.poly([(96, 46), (113, 32), (130, 46)])
        p.circ(80, 46, 8); p.line((80, 38), (80, 54)); p.line((72, 46), (88, 46))
        for x in (40, 54, 106, 120): p.arc((x - 4, 60, x + 4, 68), 180, 360); p.line((x - 4, 64), (x - 4, 80)); p.line((x + 4, 64), (x + 4, 80))
        p.arc((72, 70, 88, 86), 180, 360); p.line((72, 78), (72, 96)); p.line((88, 78), (88, 96))
    elif kind == "cave":
        p.rect(4, 4, 156, 96, w=2)
        pts = [(4, 4)] + [(4 + i * 8, 4 + (6 + _h(name, i) % 26) * (i % 2)) for i in range(20)] + [(156, 4)]
        p.line(*pts)
        pts = [(4, 96)] + [(4 + i * 10, 96 - (4 + _h(name, i + 9) % 16) * (i % 2)) for i in range(16)] + [(156, 96)]
        p.line(*pts)
        for k in range(4): p.circ(40 + k * 26, 30 + (k % 2) * 8, 1, fill=True)
    elif kind == "room":
        p.rect(30, 22, 130, 78)
        for (a, b) in (((30, 22), (6, 6)), ((130, 22), (154, 6)), ((30, 78), (6, 96)), ((130, 78), (154, 96))): p.line(a, b)
        p.rect(66, 46, 94, 78)
        for r in (6, 12): p.arc((40 - r, 50 - r, 40 + r, 50 + r), -40, 40)
    elif kind == "arena":
        p.ell(6, 30, 154, 96, w=2); p.ell(34, 48, 126, 82)
        for k in range(10): x = 12 + k * 15; p.line((x, 40 + abs(k - 4.5) * 2), (x, 50 + abs(k - 4.5) * 2))
        for k in range(4): p.line((22 + k * 40, 6), (22 + k * 40, 30)); p.circ(22 + k * 40, 6, 2, fill=True)
    elif kind == "space":
        for k in range(40): p.dot(_h(name, k) % 160, _h(name, k + 99) % 98)
        p.circ(80, 50, 22, w=2); p.ell(40, 44, 120, 56)
        p.clear(58, 44, 102, 49); p.circ(80, 50, 22, w=2)
    elif kind == "shimmer":
        for k in range(14):
            x, y, r = 10 + _h(name, k) % 140, 6 + _h(name, k + 50) % 86, 2 + _h(name, k + 7) % 4
            p.line((x - r, y), (x + r, y)); p.line((x, y - r), (x, y + r))
            if r > 3: p.line((x - 2, y - 2), (x + 2, y + 2)); p.line((x - 2, y + 2), (x + 2, y - 2))
        for r in (16, 26, 36): p.arc((80 - r, 96 - r, 80 + r, 96 + r), 200, 340)
    else:   # a concert hall: stage, rows of seats, columns
        p.line((4, 96), (40, 30), (120, 30), (156, 96))
        p.rect(52, 14, 108, 30)
        p.arc((52, 2, 108, 26), 180, 360)
        for k in range(7):
            y = 40 + k * 8; xa = 40 - (k * 4.6); xb = 120 + (k * 4.6)
            for x in np.arange(xa + 4, xb - 2, 6): p.dot(int(x), y)
        for x in (60, 72, 88, 100): p.line((x, 16), (x, 30))

def rotary(p, name):
    p.rrect(40, 4, 120, 96, 3, w=2)
    p.rect(48, 12, 112, 40)
    for x in range(52, 110, 3): p.line((x, 14), (x, 38))
    p.clear(64, 20, 96, 32); p.poly([(64, 26), (80, 20), (96, 26), (80, 32)], fill=True)   # the horn
    p.rect(48, 48, 112, 88)
    p.circ(80, 68, 16); p.circ(80, 68, 6)
    for k in range(4): a = k / 4 * 2 * math.pi; p.line(80 + round(8 * math.cos(a)), 68 + round(8 * math.sin(a)), 80 + round(14 * math.cos(a)), 68 + round(14 * math.sin(a)))

def keyboard(p, name):
    p.rrect(4, 22, 156, 92, 3, w=2)
    p.rect(10, 28, 150, 46)
    for i in range(7): knob(p, 22 + i * 19, 37, 4)
    for i in range(19): p.rect(10 + i * 7, 52, 16 + i * 7, 86)
    for i in range(18):
        if i % 7 not in (2, 6): p.rect(14 + i * 7, 52, 18 + i * 7, 72, fill=True)

def looper(p, name):
    p.rrect(36, 6, 124, 96, 5, w=2)
    p.circ(80, 36, 20, w=2)
    p.poly([(96, 22), (104, 30), (94, 32)], fill=True)
    knob(p, 56, 72, 4); knob(p, 104, 72, 4)
    footswitch(p, 80, 82, 8)

def wavefold(p, name):
    stompbox(p, name, 4, "zig", "std")

def empty(p):
    for x in range(20, 141, 4): p.dot(x, 10); p.dot(x, 90)
    for y in range(10, 91, 4): p.dot(20, y); p.dot(140, y)
    p.text("EMPTY", 80, 42, 2, 2, True)

# ---------------------------------------------------------------- what to draw for each effect
def has(name, *words):
    d = (name + " " + DESC.get(name, "")).lower()
    return any(w.lower() in d for w in words)

def draw_gear(p, name, fam, flav, np_):
    v = _h(name) % 7
    if fam == "THRU": empty(p); return
    if fam == "AMP":
        kn = 6 if np_ >= 8 else 5
        if flav == "AM_BASS": bass_head_cab(p, name, kn); return
        if has(name, "Coliseum", "solid-state head", "SLO-100", "Powerball", "Invader", "Herbert", "Rectifier", "Revolution", "Ecstasy", "Mark ", "Mercury", "Custom 100", "Graphic 120", "OR120", "Major", "JCM", "Plexi", "JTM", "Silver", "head", "stack", "Matamp", "doom head", "Solid-Sun", "lead amp"):
            head = "diamond" if has(name, "Rectifier", "Mark ", "Dual") else "frame" if has(name, "Graphic 120", "OR120", "orange", "Citrus") else "plain" if has(name, "Coliseum", "Powerball", "Invader", "Herbert", "Revolution", "SLO", "Solid-Sun", "Ecstasy", "solid-state") else "plate"
            cab = "checker" if head == "plate" else "4x12"
            if has(name, "Coliseum"): cab = "2x15"
            amp_stack(p, name, head, cab, kn); return
        if flav == "AM_VOX" or has(name, "AC30", "AC15", "AC4", "Class-A", "DC-30", "Chime"): amp_combo(p, name, "chime", 4); return
        if has(name, "tweed", "Bassman", "Champ", "Deluxe-style 5E3", "US BLUES", "4x10"): amp_combo(p, name, "tweed", 4); return
        if has(name, "Brown", "Emerald", "TONE CITY"): amp_combo(p, name, "silver", 5); return
        if flav == "AM_FENDER" or has(name, "Twin", "Deluxe", "Vibroverb", "Blues Junior", "combo"): amp_combo(p, name, "black", 6 if has(name, "Twin") else 5); return
        if flav in ("AM_BRIT", "AM_HIGAIN"): amp_stack(p, name, "plate" if flav == "AM_BRIT" else "plain", "checker" if flav == "AM_BRIT" else "4x12", kn); return
        amp_combo(p, name, "black", 5); return
    if fam == "CAB": cabinet(p, name, 4); return
    if fam == "DRIVE":
        if has(name, "tape"): tape_echo(p, name, v); return
        if has(name, "Beheader", "saturator"): rack(p, name, False, 6); return
        if has(name, "Fuzz Face", "FuzzSmile", "BaFzSmile", "Tone Bender"): stompbox(p, name, 2, "fuzz", "round"); return
        if has(name, "Big Muff", "Muff", "Tundra", "wall-of-fuzz", "Bon-Fire"): stompbox(p, name, 3, "sun" if has(name, "Bon-Fire") else "fuzz", "wide"); return
        if has(name, "RAT", "Rodent", "Squeak"): stompbox(p, name, 3, "zig", "wedge"); return
        if has(name, "boost", "Booster", "Rangemaster", "EP Booster"): stompbox(p, name, 1 if not has(name, "bass and treble") else 3, "bolt", "small"); return
        if has(name, "King of Tone", "dual", "two-channel"): stompbox(p, name, 6, "zig", "twin"); return
        if has(name, "black-metal", "black metal", "necro", "HM-2", "chainsaw"): stompbox(p, name, 4, "skull", "std"); return
        if has(name, "metal", "Metal Zone", "high-gain"): stompbox(p, name, 4, "zig", "std"); return
        if has(name, "fuzz", "octave", "rectifier", "sputter"): stompbox(p, name, 3, "fuzz", "std"); return
        if has(name, "Centaur"): stompbox(p, name, 3, "bolt", "std"); return
        stompbox(p, name, min(max(np_, 2), 4), "zig", "std"); return
    if fam == "COMP":
        if has(name, "160", "Rack", "studio", "Optical", "Compressor Plus", "lo-fi squash"): rack(p, name, True, 4 if np_ >= 4 else 3); return
        stompbox(p, name, min(max(np_, 2), 4), "comp", "std"); return
    if fam == "GATE": stompbox(p, name, min(max(np_, 1), 3), "gate", "small" if np_ <= 2 else "std"); return
    if fam == "EQ":
        if has(name, "graphic EQ", "GEQ"): graphic_eq(p, name, 7 if np_ >= 8 else 6); return
        if has(name, "DI", "direct box", "preamp", "Driver DI"): di_box(p, name); return
        if has(name, "parametric", "PEQ", "SyncEQ", "Splitter"): rack(p, name, False, 6); return
        stompbox(p, name, min(max(np_, 2), 4), "vee", "std"); return
    if fam == "FILTER":
        if has(name, "Pedal", "WAH100", "Cry Baby", "British wah"): treadle(p, name, "wah"); return
        if has(name, "Mu-Tron", "envelope", "talking", "harder you pick", "Auto"): stompbox(p, name, min(max(np_, 2), 4), "env", "std"); return
        stompbox(p, name, min(max(np_, 2), 4), "vee", "std"); return
    if fam == "CHORUS":
        if has(name, "Rotary"): rotary(p, name); return
        if has(name, "flanger", "FLNGR", "FLG", "jet"): stompbox(p, name, min(max(np_, 2), 4), "sine2", "std"); return
        if has(name, "CE-1", "ensemble", "Ensmbl", "Tri"): stompbox(p, name, min(max(np_, 2), 4), "sine2", "wide"); return
        stompbox(p, name, min(max(np_, 2), 4), "sine", "std"); return
    if fam == "PHASER":
        if has(name, "Uni-Vibe", "Univibe", "TheVibe", "MojoRolle"): stompbox(p, name, min(max(np_, 2), 4), "swirl", "wide"); return
        stompbox(p, name, 1 if has(name, "Phase 90", "Script", "Small Stone") else min(max(np_, 2), 4), "swirl", "small" if has(name, "Phase 90", "Script", "Small Stone") else "std"); return
    if fam == "TREM": stompbox(p, name, min(max(np_, 2), 4), "square", "std"); return
    if fam == "PITCH":
        if has(name, "Pedal pitch", "PDL", "Whammy", "pedal pitch"): treadle(p, name, "whammy"); return
        stompbox(p, name, min(max(np_, 2), 4), "up", "std"); return
    if fam == "RING": stompbox(p, name, min(max(np_, 2), 4), "ring", "std"); return
    if fam == "SYNTH":
        if has(name, "Organ", "keys"): keyboard(p, name); return
        keyboard(p, name); return
    if fam == "LOFI":
        if has(name, "vinyl", "record"): turntable(p, name); return
        if has(name, "Dictaphone", "micro-cassette"): dictaphone(p, name); return
        if has(name, "cassette", "warble", "Tape generation"): cassette(p, name); return
        if has(name, "radio"): radio(p, name); return
        if has(name, "sampler", "12-bit"): sampler(p, name); return
        stompbox(p, name, min(max(np_, 2), 4), "stairs", "std"); return
    if fam == "GLITCH": stompbox(p, name, min(max(np_, 2), 4), "glitch", "std"); return
    if fam == "LOOPER": looper(p, name); return
    if fam == "DELAY":
        if has(name, "tape", "Echoplex", "Space Echo", "cassette", "Capstan", "Spool", "Oxide", "wow"): tape_echo(p, name, v * 0.4); return
        if has(name, "reverse"): stompbox(p, name, min(max(np_, 2), 4), "rev", "std"); return
        if has(name, "vinyl", "lo-fi", "dusty"): turntable(p, name); return
        if has(name, "analog", "BBD", "Memory Man", "Carbon Copy"): stompbox(p, name, min(max(np_, 3), 4), "echo", "wide" if has(name, "Memory Man") else "std"); return
        stompbox(p, name, min(max(np_, 2), 4), "echo", "std"); return
    if fam == "REVERB":
        if has(name, "spring", "tank", "'63"): spring_tank(p, name); return
        if has(name, "plate"): plate(p, name); return
        if has(name, "cathedral", "church", "BlackHall"): hall(p, name, "cathedral"); return
        if has(name, "cave"): hall(p, name, "cave"); return
        if has(name, "arena"): hall(p, name, "arena"); return
        if has(name, "room", "tiled", "ambience", "early reflections", "Air"): hall(p, name, "room"); return
        if has(name, "shimmer", "glow", "halo", "particle", "snow"): hall(p, name, "shimmer"); return
        if has(name, "space", "galactic", "cosmic", "nebula", "cloud", "vast"): hall(p, name, "space"); return
        if has(name, "hall", "concert", "fog", "studio reverb", "HD"): hall(p, name, "hall"); return
        stompbox(p, name, min(max(np_, 2), 4), "waves", "std"); return
    stompbox(p, name, min(max(np_, 2), 4), "dots", "std")

# ---------------------------------------------------------------- the name band and the whole title
def name_band(p, name):
    for sx, sy, bold in ((2, 3, True), (2, 3, False), (2, 2, True), (2, 2, False), (1, 3, True), (1, 2, True), (1, 2, False)):
        g = pixel.text_grid(name, sx, sy, bold)
        if g.shape[1] <= 154:
            y = ART_H + 3 + (TH - ART_H - 3 - g.shape[0]) // 2
            p.text(name, 80, y, sx, sy, bold); return
    p.text(name[:24], 80, ART_H + 8)

def title(name, fam, flav, np_, cover=None):
    p = Pic()
    if cover:   # the community pack's own 128 x 64 on-device cover, centred above the name
        import base64
        bits = np.unpackbits(np.frombuffer(base64.b64decode(cover), np.uint8)).reshape(64, 128).astype(bool)
        g = np.zeros((TH, TW), bool); g[18:82, 16:144] = bits
        p.im = Image.fromarray((g * 255).astype(np.uint8)).convert("1"); p.d = ImageDraw.Draw(p.im)
        p.clear(0, ART_H, TW, TH)
    else:
        draw_gear(p, name, fam, flav, np_)
        p.clear(0, ART_H + 1, TW, TH)
    for x in range(4, TW - 4, 2): p.dot(x, ART_H + 1)   # a dotted rule over the name
    name_band(p, name)
    return p.grid()

# ---------------------------------------------------------------- 3.3: the OLED title (80 x 64 dots, 2 px each)
SW, SH, SART = 80, 64, 50
def shrink(g, need=1):
    """2 x 2 dots -> 1: lit when at least `need` of the four were lit (keeps thin lines)"""
    h, w = g.shape
    c = g[:h // 2 * 2, :w // 2 * 2].reshape(h // 2, 2, w // 2, 2).sum(axis=(1, 3))
    return c >= need

def title_small(name, fam, flav, np_, cover=None):
    """3.3: the gear picture drawn as before, then halved to 80 x 50 dots; the name below it in the 5 x 7 font"""
    g = np.zeros((SH, SW), bool)
    if cover:
        import base64
        bits = np.unpackbits(np.frombuffer(base64.b64decode(cover), np.uint8)).reshape(64, 128).astype(bool)
        sm = shrink(bits)                       # 64 x 32
        g[9:41, 8:72] = sm
    else:
        p = Pic(); draw_gear(p, name, fam, flav, np_)
        g[:SART] = shrink(p.grid()[:ART_H])
    for x in range(3, SW - 3, 2): g[SART + 2, x] = True   # a dotted rule over the name
    for sx, bold in ((1, True), (1, False)):
        t = pixel.text_grid(name, sx, 1, bold)
        if t.shape[1] <= SW - 2: break
    t = t[:, :SW]
    th, tw = t.shape; x0 = (SW - tw) // 2; y0 = SART + 4 + (SH - SART - 4 - th) // 2
    g[y0:y0 + th, x0:x0 + tw] |= t
    return g

# ---------------------------------------------------------------- 3.4: the title fills the screen (128 x 67 dots, 2 px each)
FW, FH = 128, 67
def fit(src, bw, bh, cover_min=0.3, fmax=1.0):
    """the lit part of a full-size drawing, cropped to its bounding box and scaled (at most fmax) to fit bw x bh dots:
    a dot is lit when the drawing covers at least cover_min of it, so one-dot lines survive the reduction"""
    ys, xs = np.nonzero(src)
    if not len(xs): return np.zeros((0, 0), bool)
    c = src[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = c.shape
    f = min(bw / w, bh / h, fmax)
    nw, nh = max(1, int(round(w * f))), max(1, int(round(h * f)))
    if f >= 1.0: return c
    a = Image.fromarray(c.astype(np.uint8) * 255, "L").resize((nw, nh), Image.BOX)
    return np.asarray(a) >= cover_min * 255

def title_fill(name, fam, flav, np_, cover=None):
    """3.4: the gear picture (or the community cover) cropped to what is drawn and made as big as the screen allows above
    the name; the name in the 5 x 7 font at double size when it fits, with a dotted rule over it"""
    g = np.zeros((FH, FW), bool)
    for sx, sy, bold in ((2, 2, False), (1, 2, True), (1, 1, True), (1, 1, False)):
        t = pixel.text_grid(name, sx, sy, bold)
        if t.shape[1] <= FW - 2: break
    t = t[:, :FW]
    th, tw = t.shape
    g[FH - th:, (FW - tw) // 2:(FW - tw) // 2 + tw] |= t
    rule = FH - th - 3
    for x in range(1, FW - 1, 2): g[rule, x] = True
    ah = rule - 2                                   # rows for the picture
    if cover:
        import base64
        src = np.unpackbits(np.frombuffer(base64.b64decode(cover), np.uint8)).reshape(64, 128).astype(bool)
    else:
        p = Pic(); draw_gear(p, name, fam, flav, np_); src = p.grid()[:ART_H]
    a = fit(src, FW, ah)
    if a.size:
        h, w = a.shape; y0 = (ah - h) // 2; x0 = (FW - w) // 2
        g[y0:y0 + h, x0:x0 + w] |= a
    return g

# ---------------------------------------------------------------- 3.5: banner titles -- the name baked into the picture
BH = 21                      # the banner's rows at the bottom of the 128 x 67 picture
def _name(name, room, bold_first=True):
    for sx, sy, bold in ((2, 2, True), (2, 2, False), (1, 2, True), (1, 2, False), (1, 1, True)):
        if not bold_first and bold and sx == 2: continue
        t = pixel.text_grid(name, sx, sy, bold)
        if t.shape[1] <= room: return t
    return pixel.text_grid(name, 1, 1, False)[:, :room]

def _canvas():
    im = Image.new("1", (FW, FH), 0); return im, ImageDraw.Draw(im)
def _arr(im): return np.asarray(im, bool).copy()
def _shape(fn):
    im, d = _canvas(); fn(d); return _arr(im)

def banner(g, name, cat, seed):
    """draw the name's banner into g (lit dots), clearing what it covers. The style follows the effect type:
    drive -- a swallowtail ribbon with the name cut out of it; dynamics / filter -- a screwed name plate;
    amp / cab -- the maker's-logo look: the name over grille-cloth stripes; modulation -- a box with wavy edges;
    sfx -- a torn tape label; delay -- the name with its fading repeats; reverb -- a marquee of bulbs"""
    H, W = g.shape
    y0, y1 = H - BH, H - 1                   # the band
    cy = (y0 + y1) // 2
    def put(t, x, y, on=True):
        th, tw = t.shape
        x = max(0, min(W - tw, x)); y = max(0, min(H - th, y))
        if on: g[y:y + th, x:x + tw] |= t
        else: g[y:y + th, x:x + tw] &= ~t
    def clear(mask, grow=1):
        m = mask.copy()
        for _ in range(grow):
            m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
        g[m] = False
    if cat == 3:     # ribbon
        t = _name(name, W - 22); th, tw = t.shape
        bx0, bx1 = (W - tw) // 2 - 5, (W + tw) // 2 + 4
        top, bot = cy - th // 2 - 3, cy + (th + 1) // 2 + 2
        body = _shape(lambda d: d.rectangle((bx0, top, bx1, bot), fill=1))
        tails = _shape(lambda d: (d.polygon([(bx0 - 1, top + 3), (bx0 - 10, top + 3), (bx0 - 6, (top + bot) // 2 + 2), (bx0 - 10, bot + 2), (bx0 - 1, bot + 2)], fill=1),
                                   d.polygon([(bx1 + 1, top + 3), (bx1 + 10, top + 3), (bx1 + 6, (top + bot) // 2 + 2), (bx1 + 10, bot + 2), (bx1 + 1, bot + 2)], fill=1)))
        clear(body | tails); g[tails] = True; g[body] = True
        for x in (bx0 - 1, bx1 + 1):           # the fold shadow between ribbon and tails
            g[top + 3:bot + 3, x] = False
        put(t, (W - tw) // 2, cy - th // 2, on=False)
    elif cat in (1, 2):   # name plate
        t = _name(name, W - 20); th, tw = t.shape
        bx0, bx1 = (W - tw) // 2 - 8, (W + tw) // 2 + 7
        top, bot = cy - th // 2 - 4, cy + (th + 1) // 2 + 3
        plate = _shape(lambda d: d.rounded_rectangle((bx0, top, bx1, bot), 3, fill=1))
        clear(plate)
        g |= _shape(lambda d: (d.rounded_rectangle((bx0, top, bx1, bot), 3, outline=1), d.rectangle((bx0 + 2, top + 2, bx1 - 2, bot - 2), outline=1)))
        for x in (bx0 + 4, bx1 - 4):          # screws
            g[cy - 1:cy + 2, x] = True; g[cy, x - 1:x + 2] = True
        put(t, (W - tw) // 2, cy - th // 2 + 1)
    elif cat in (4, 10):  # amp: a logo plate with the name cut out, set in a strip of grille cloth
        t = _name(name, W - 14); th, tw = t.shape
        band = np.zeros_like(g); band[y0 + 1:y1, :] = True
        clear(band, 0)
        for y in range(y0 + 2, y1 - 1, 2): g[y, (y // 2) % 2 + 1:W - 1:2] = True   # the cloth's weave
        g[y0 + 1, :] = True; g[y1 - 1, :] = True                                     # the piping
        bx0, bx1 = (W - tw) // 2 - 4, (W + tw) // 2 + 3
        top, bot = cy - th // 2 - 3, cy + (th + 1) // 2 + 2
        logo = _shape(lambda d: d.rounded_rectangle((bx0, top, bx1, bot), 2, fill=1))
        clear(logo, 1); g[logo] = True
        put(t, (W - tw) // 2, cy - th // 2, on=False)
    elif cat == 5:        # wavy box
        t = _name(name, W - 12); th, tw = t.shape
        bx0, bx1 = (W - tw) // 2 - 5, (W + tw) // 2 + 4
        top, bot = cy - th // 2 - 3, min(H - 2, cy + (th + 1) // 2 + 2)
        box = np.zeros_like(g); box[top - 1:bot + 2, bx0:bx1 + 1] = True
        clear(box)
        for x in range(bx0, bx1 + 1):
            o = int(round(1.2 * math.sin((x - bx0) * 2 * math.pi / 12)))
            g[top + o, x] = True; g[bot + o, x] = True
        g[top - 1:bot + 2, bx0] = False; g[top + 1:bot, bx0] = True; g[top + 1:bot, bx1] = True
        put(t, (W - tw) // 2, cy - th // 2)
    elif cat == 6:        # torn tape label
        t = _name(name, W - 14); th, tw = t.shape
        bx0, bx1 = (W - tw) // 2 - 6, (W + tw) // 2 + 5
        top, bot = cy - th // 2 - 3, cy + (th + 1) // 2 + 2
        lab = np.zeros_like(g); lab[top:bot + 1, bx0:bx1 + 1] = True
        for y in range(top, bot + 1):           # torn ends
            k = (y * 7 + seed) % 3
            lab[y, bx0:bx0 + k] = False; lab[y, bx1 - (2 - k) + 1:bx1 + 1] = False
        clear(lab); g[lab] = True
        put(t, (W - tw) // 2, cy - th // 2, on=False)
        g[top + 1, bx0 + 3:bx1 - 2:3] = False    # the tape's grain
    elif cat == 7:        # delay: a tag with the name cut out, its repeats fading away on both sides
        t = _name(name, W - 26); th, tw = t.shape
        bx0, bx1 = (W - tw) // 2 - 4, (W + tw) // 2 + 3
        top, bot = cy - th // 2 - 3, cy + (th + 1) // 2 + 2
        tag = _shape(lambda d: d.rounded_rectangle((bx0, top, bx1, bot), 3, fill=1))
        reps = np.zeros_like(g)
        for k, sh in enumerate((3, 6, 8)):               # three repeats each side, shorter and further out
            for x in (bx0 - 3 - 4 * k, bx1 + 3 + 4 * k):
                if 0 <= x < W: reps[top + sh:bot - sh + 1, x:x + 2 if x > bx1 else x + 2] = True
        clear(tag | reps, 1); g[tag] = True; g |= reps
        put(t, (W - tw) // 2, cy - th // 2, on=False)
    elif cat == 8:        # marquee of bulbs
        t = _name(name, W - 16); th, tw = t.shape
        bx0, bx1 = (W - tw) // 2 - 6, (W + tw) // 2 + 5
        top, bot = cy - th // 2 - 4, cy + (th + 1) // 2 + 3
        box = np.zeros_like(g); box[top:bot + 1, bx0:bx1 + 1] = True
        clear(box)
        for x in range(bx0, bx1 + 1, 3): g[top, x] = g[bot, x] = True
        for y in range(top, bot + 1, 3): g[y, bx0] = g[y, bx1] = True
        g[top + 2, bx0 + 2:bx1 - 1] = True; g[bot - 2, bx0 + 2:bx1 - 1] = True   # the sign's inner frame
        put(t, (W - tw) // 2, cy - th // 2 + 1)
    else:                 # THRU / anything else: plain
        t = _name(name, W - 4); th, tw = t.shape
        tm = np.zeros_like(g); tm[cy - th // 2:cy - th // 2 + th, (W - tw) // 2:(W - tw) // 2 + tw] = t
        clear(tm, 1); g |= tm

def title_banner(name, fam, flav, np_, cover=None, cat=0):
    """3.5: one picture per effect -- the gear (or community cover) as large as fits, its banner across the bottom,
    overlapping the gear's foot so the two read as one"""
    g = np.zeros((FH, FW), bool)
    ah = FH - BH + 6                                # the gear may run 6 rows under the banner
    if cover:
        import base64
        src = np.unpackbits(np.frombuffer(base64.b64decode(cover), np.uint8)).reshape(64, 128).astype(bool)
    else:
        p = Pic(); draw_gear(p, name, fam, flav, np_); src = p.grid()[:ART_H]
    a = fit(src, FW, ah)
    if a.size:
        h, w = a.shape; g[(ah - h) // 2:(ah - h) // 2 + h, (FW - w) // 2:(FW - w) // 2 + w] |= a
    banner(g, name, cat, _h(name) % 3)
    return g

def render_oled(grid, px=2):
    """lit dots as solid px x px blocks, nothing drawn for unlit ones: an 8-bit alpha mask (0 or 255)"""
    return Image.fromarray(np.kron(grid.astype(np.uint8) * 255, np.ones((px, px), np.uint8)), "L")

def render(grid, pitch=8, dot=6, out=(256, 205)):
    """lit dots as small squares on a fine LCD grid (supersampled, then reduced): RGBA white ink, alpha = coverage"""
    k = np.zeros((pitch, pitch), np.uint8); o = (pitch - dot) // 2; k[o:o + dot, o:o + dot] = 255
    big = np.kron(grid.astype(np.uint8), k)
    a = Image.fromarray(big, "L").resize(out, Image.BOX)
    w = Image.new("RGBA", out, (255, 255, 255, 0)); w.putalpha(a)
    return w

if __name__ == "__main__":
    # a contact sheet of a few effects, for a look
    import json
    browse = json.load(open(os.path.join(os.path.dirname(HERE), "vst", "build", "browse.json")))
    pick = [x for x in browse if x["name"] in sys.argv[2:]] if len(sys.argv) > 2 else browse[::12]
    cols = 6; rows_ = (len(pick) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 270, rows_ * 220), (9, 11, 14))
    for i, x in enumerate(pick):
        g = title(x["name"], x["fam"], x.get("flav", ""), len(x["params"]), x["cover"])
        im = render(g)
        sheet.paste((150, 230, 255), (7 + (i % cols) * 270, 7 + (i // cols) * 220), im)
    sheet.save(sys.argv[1])
    print(len(pick), "titles")
