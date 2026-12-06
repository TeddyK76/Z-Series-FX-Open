#!/usr/bin/env python3
"""gen_synth.py -- Z-Synth's skin and plugin files: synth/vst/{params.json, vst.json, layout.conf, art/} and
synth/vst/build/qlink_rects.json. Run tools/synth/gen_carts.py first (carts.json).

SYNTH tab: the Z-Rack look -- the header; on the left the engine's title screen, the seven engine buttons, the cart's
title screen (drag it, or the arrows, to change cart) with its name and type; on the right sixteen knobs in four rows
(TONE / FILTER / AMP / MOD+FX), each under a small OLED that names it and shows its value, as on an MPC X.
INFO tab: the engine's screen (what it is, where it comes from, what its knobs do) and the cart's screen (its title
screen, name, type and description). Q-Links: the sixteen knobs on both tabs."""
import json, math, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, TOOLS)
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import art_lib as AL
import flat as FL
import cart_art as CA

ROOT = os.path.dirname(TOOLS)
SV = os.path.join(ROOT, "synth", "vst"); ART = os.path.join(SV, "art")
shutil.rmtree(ART, ignore_errors=True); os.makedirs(ART); os.makedirs(os.path.join(SV, "build"), exist_ok=True)
FL.ART = ART
S, W, H, YOFF = AL.S, AL.W, AL.H, AL.YOFF
VERSION = 1100
def s(v): return int(round(v * S))
def Y(v): return v + YOFF

META = json.load(open(os.path.join(HERE, "carts.json")))
NE = len(META)
NMAX = max(len(E["carts"]) for E in META)
ENG_COL = {"VA": ((255, 168, 72), (60, 30, 8)), "CHIP": ((126, 255, 140), (14, 52, 22)), "ACID": ((250, 238, 90), (52, 48, 8)),
           "FM": ((120, 224, 255), (10, 44, 60)), "ROM": ((255, 132, 206), (60, 14, 44)), "GRAIN": ((188, 150, 255), (36, 24, 70)),
           "HYB": ((255, 112, 96), (66, 16, 14))}
SHORT = {"VA": "VA", "CHIP": "CHIP", "ACID": "ACID", "FM": "FM", "ROM": "ROM", "GRAIN": "GRAIN", "HYB": "HYBRID"}
EKEYS = ["e_va", "e_chip", "e_acid", "e_fm", "e_rom", "e_grain", "e_hyb"]

# ---------------------------------------------------------------- params (append-only from 1.0: synth/vst/params.lock)
P = [dict(key="engine", name="Engine", options=[E["name"].title() for E in META], default=0),
     dict(key="cart", name="Cart", min=0, max=sum(len(E["carts"]) for E in META) - 1, default=0, display="int", dynamic_display=True, nudge_pct=10)]
KNAMES = ["Tone 1", "Tone 2", "Tone 3", "Tone 4", "Cutoff", "Resonance", "Env Amount", "Drive", "Attack", "Decay", "Sustain",
          "Release", "LFO Rate", "LFO Depth", "Space", "Volume"]
for i in range(16):
    P.append(dict(key="k%d" % (i + 1), name=KNAMES[i], min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True))
for k, E in zip(EKEYS, META): P.append(dict(key=k, name="Engine " + SHORT[E["key"]].title(), min=0, max=1, momentary=True))
P += [dict(key="cart_prev", name="Cart <", min=0, max=1, momentary=True), dict(key="cart_next", name="Cart >", min=0, max=1, momentary=True),
      dict(key="reload", name="Reload Cart", min=0, max=1, momentary=True), dict(key="panic", name="All Notes Off", min=0, max=1, momentary=True),
      dict(key="cart_tg", name="Cart Art Group", options=["G%d" % (i + 1) for i in range(NE)], default=0, live=True),
      dict(key="cart_tf", name="Cart Art Frame", min=0, max=NMAX - 1, default=0, display="int", live=True, legacy=True)]
for k, nm in (("cartname", "Cart Name"), ("cart_type", "Cart Type"), ("cart_num", "Cart Number"), ("engtitle", "Engine Title"), ("status", "Status")):
    P.append(dict(key=k, name=nm, type="readout", display="string"))
for i in range(1, 5): P.append(dict(key="c%d" % i, name="Cart Line %d" % i, type="readout", display="string"))
for i in range(1, 9): P.append(dict(key="i%d" % i, name="Engine Line %d" % i, type="readout", display="string"))
for i in range(1, 17): P.append(dict(key="kn%d" % i, name="Knob %d Name" % i, type="readout", display="string"))
json.dump({"name": "Z-Synth", "params": P}, open(os.path.join(SV, "params.json"), "w"), indent=1)

VST = {
    "name": "Z-Synth", "vendor": "RB", "uid": "ZSyn", "version": VERSION, "so": "z_synth.so",
    "params": "params.json", "layout": "layout.conf", "art": "html", "cc": False, "tile": "art/tile.png",
    "defines": {"HAS_DISPLAY_REV": 1, "HAS_LFO_BPM": 1, "PARAM_TEXT_MAX": 48, "MODULE_SUBDIR": '"ZSynthData"'},
    "build": {"root": "../..", "sources": [], "cflags": ["-Isrc/synth", "-Isrc/synth/vendor", "-Isrc/synth/vendor/stmlib", "-DTEST", "-O2", "-fwrapv"],
              "libs": ["-lm"]},
}
import glob
def _rel(paths): return sorted(os.path.relpath(p, ROOT) for p in paths)
VST["build"]["sources"] = (["src/synth/%s" % f for f in ("zsynth.cc", "rom.cc", "eng_va.cc", "eng_chip.cc", "eng_acid.cc", "eng_fm.cc", "eng_rom.cc",
                                                         "eng_grain.cc", "eng_hybrid.cc")] +
    _rel(glob.glob(os.path.join(ROOT, "src/synth/vendor/open303/*.cpp"))) + ["src/synth/vendor/open303/fft4g.c"] +
    ["src/synth/vendor/msfa/%s.cc" % f for f in ("dx7note", "env", "exp2", "fm_core", "fm_op_kernel", "freqlut", "lfo", "pitchenv", "sin", "patch")] +
    _rel(glob.glob(os.path.join(ROOT, "src/synth/vendor/plaits/**/*.cc"), recursive=True)) +
    ["src/synth/vendor/stmlib/stmlib/dsp/units.cc", "src/synth/vendor/stmlib/stmlib/utils/random.cc", "src/synth/vendor/stmlib/stmlib/dsp/atan.cc"])
json.dump(VST, open(os.path.join(SV, "vst.json"), "w"), indent=2)

# ---------------------------------------------------------------- geometry (plugin pixels; the layout adds YOFF)
LX0, LX1 = 12, 436                       # the left column
LCX = (LX0 + LX1) // 2
ENG_SCR = (LX0, 64, LX1, 150)            # the engine's title screen
BAR_Y, BAR_H = 176, 40                   # the engine buttons
CART_SCR = (LX0, 204, LX1, 560)          # the cart screen
CART_ART_Y = 228                         # its picture's top (384 x 201)
NAME_Y, TYPE_Y = 462, 494
ARROW_Y = 592
RX0, RX1 = 448, 1268                      # the knob area
# 1.1: the grid is turned: each group (TONE, FILTER, AMP, MOD / FX) is a column of four knobs, top to bottom, like the
# MPC Live's column of four Q-Links; the Q-Link button steps across the columns
HEAD_Y = 76                              # the column titles
ROW_TOP = [92, 225, 358, 491]; ROW_H = 131
COLW = (RX1 - RX0) / 4.0
def col_x(c): return int(RX0 + COLW * (c + 0.5))
OLED_W, OLED_H = 168, 50
KR = 30
ROWS = ["TONE", "FILTER", "AMP", "MOD / FX"]

# ---------------------------------------------------------------- art
def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ART, name)); return "art/" + name

GF = FL.GF
def pf(weight, px): return ImageFont.truetype(GF + "Poppins-%s.ttf" % weight, int(px))

def eng_titles():
    """the engine title screens, one frame each (400 x 80)"""
    strip = Image.new("RGBA", (400, 80 * NE), (0, 0, 0, 0))
    for i, E in enumerate(META):
        g = CA.engine_title(E["key"], E["name"])
        light, deep = ENG_COL[E["key"]]
        strip.alpha_composite(CA.colour(g, light, None, scale=2), (0, i * 80))
    strip.save(os.path.join(ART, "eng_titles.png")); return "art/eng_titles.png"

def eng_bar():
    """the seven engine buttons, one frame per engine with that one lit in its colour"""
    w, h = LX1 - LX0, BAR_H
    n = NE; gap = 4; bw = (w - gap * (n - 1)) / n
    strip = Image.new("RGBA", (w, h * n), (0, 0, 0, 0))
    for cur in range(n):
        z = 3; im = Image.new("RGBA", (w * z, h * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for k, E in enumerate(META):
            x0 = k * (bw + gap)
            on = k == cur
            light, deep = ENG_COL[E["key"]]
            FL.rr(d, (x0 * z, 0, (x0 + bw) * z, h * z), 8 * z, fill=(deep if on else FL.SURF2) + (255,), outline=(light if on else FL.LINE) + (255,), width=(2 if on else 1) * z)
            lab = SHORT[E["key"]] if E["key"] != "HYB" else "HYB"
            d.text(((x0 + bw / 2) * z, h * z / 2), lab, font=pf("Medium", 13 * z), fill=(light if on else FL.TXT2) + (255,), anchor="mm")
        strip.paste(im.resize((w, h), Image.LANCZOS), (0, cur * h))
    strip.save(os.path.join(ART, "eng_bar.png")); return "art/eng_bar.png", bw, gap

def cart_strips():
    """each engine's carts' title screens (384 x 201: 128 x 67 dots at 3 px), one strip per engine"""
    out = []
    for i, E in enumerate(META):
        light, deep = ENG_COL[E["key"]]
        n = len(E["carts"])
        strip = Image.new("RGBA", (384, 201 * n), (0, 0, 0, 0))
        for j, c in enumerate(E["carts"]):
            g = CA.cart_picture(c["name"], c["type"], E["key"], j)
            strip.alpha_composite(CA.colour(g, light, tuple(int(v * 0.45) for v in deep), scale=3), (0, j * 201))
        name = "carts_%d.png" % i; strip.save(os.path.join(ART, name)); out.append(("art/" + name, n))
    return out

def clear(w, h, name, alpha=0):
    Image.new("RGBA", (w, h), (140, 240, 255, alpha)).save(os.path.join(ART, name)); return "art/" + name

def clear_knob(r):
    size = 2 * (r + 7)
    Image.new("RGBA", (size, size * 64), (0, 0, 0, 0)).save(os.path.join(ART, "clear_knob%d.png" % r)); return "art/clear_knob%d.png" % r

def header(img, sub):
    FL.card(img, (10, 5, 1270, 55), r=10, fill=FL.SURF, lift=2)
    d = ImageDraw.Draw(img)
    for k, E in enumerate(META):               # seven dots: the engines' colours
        cx = 26 + k * 12
        d.ellipse((s(cx - 4), s(30 - 4), s(cx + 4), s(30 + 4)), fill=ENG_COL[E["key"]][0])
    FL.text(img, (116, 25), "Z-SYNTH", "Bold", 22, FL.TXT, "lm")
    FL.text(img, (117, 44), sub, "Medium", 8.5, FL.TXT2, "lm", spacing=1.6)

def bg_synth():
    img = Image.new("RGB", (s(W), s(H)), FL.BG)
    header(img, "7 ENGINE CART SYNTH")
    FL.text(img, (700, 30), "DRAG THE CART SCREEN OR USE THE ARROWS TO CHANGE CART   -   Q-LINKS: ONE COLUMN OF 4 KNOBS PER BANK", "Medium", 12, FL.TXT2, spacing=0.5)
    FL.card(img, (LX0 - 2, 60, LX1 + 2, 624), r=8, fill=FL.SURF, lift=3)
    FL.screen(img, (ENG_SCR[0] + 8, ENG_SCR[1] + 4, ENG_SCR[2] - 8, ENG_SCR[3]), r=8)
    FL.screen(img, (CART_SCR[0] + 8, CART_SCR[1], CART_SCR[2] - 8, CART_SCR[3]), r=10)
    FL.rule(img, CART_SCR[0] + 18, CART_ART_Y + 208, CART_SCR[2] - 18)
    FL.text(img, (CART_SCR[0] + 24, CART_SCR[1] + 14), "CART", "Medium", 11, (111, 156, 200), "lm", spacing=1.2)
    FL.card(img, (RX0, 60, RX1, 624), r=8, fill=FL.SURF, lift=3)
    d = ImageDraw.Draw(img)
    for c in range(4):
        cx = col_x(c)
        FL.text(img, (cx, HEAD_Y), ROWS[c], "Bold", 14, FL.TXT, "mm", spacing=1.4)
        if c: d.line((s(RX0 + COLW * c), s(70), s(RX0 + COLW * c), s(614)), fill=FL.LINE, width=s(1))
        for top in ROW_TOP:                     # the OLEDs, MPC X style
            oy = top + 2
            FL.rr(d, (s(cx - OLED_W / 2), s(oy), s(cx + OLED_W / 2), s(oy + OLED_H)), s(7), fill=(4, 6, 8), outline=(46, 52, 60), width=s(1))
    return save(img, "bg_synth.png", (W, H))

INFO_L = (12, 62, 636, 622); INFO_R = (648, 62, 1268, 622)
def bg_info():
    img = Image.new("RGB", (s(W), s(H)), FL.BG)
    header(img, "ENGINE AND CART INFO")
    for box in (INFO_L, INFO_R):
        FL.card(img, (box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2), r=8, fill=FL.SURF, lift=3)
        FL.screen(img, (box[0] + 8, box[1] + 6, box[2] - 8, box[3] - 8), r=10)
    FL.rule(img, INFO_L[0] + 24, 400, INFO_L[2] - 24)
    FL.text(img, (INFO_L[0] + 30, 414), "THE KNOBS", "Medium", 12, (111, 156, 200), "lm", spacing=1.2)
    for c in range(4):
        FL.text(img, (INFO_L[0] + 90 + c * 148, 438), ROWS[c], "Medium", 12, (111, 156, 200), "mm", spacing=0.8)
    FL.rule(img, INFO_R[0] + 24, 300, INFO_R[2] - 24)
    return save(img, "bg_info.png", (W, H))

def tile():
    Wt, Ht = 540, 220
    img = Image.new("RGB", (Wt, Ht), FL.BG); d = ImageDraw.Draw(img)
    d.rounded_rectangle((20, 26, 240, 194), 12, fill=FL.SURF)
    d.rounded_rectangle((32, 38, 228, 120), 8, fill=FL.SCREEN)
    for k, E in enumerate(META):
        d.rectangle((40 + k * 26, 50 + (k % 3) * 18, 58 + k * 26, 62 + (k % 3) * 18), fill=ENG_COL[E["key"]][0])
    for kx in range(4):
        for ky in range(2): d.ellipse((44 + kx * 46 - 10, 140 + ky * 30 - 10, 44 + kx * 46 + 10, 140 + ky * 30 + 10), fill=FL.WELL)
    d.text((262, 96), "Z-SYNTH", font=pf("Bold", 50), fill=FL.TXT, anchor="lm")
    d.text((264, 142), "7  E N G I N E S   ·   C A R T S", font=pf("Medium", 16), fill=FL.TXT2, anchor="lm")
    img.resize((270, 110), Image.LANCZOS).save(os.path.join(ART, "tile.png"))

# ---------------------------------------------------------------- build the art
titles = eng_titles()
bar, BW_, GAP_ = eng_bar()
carts = cart_strips()
bgs, bgi = bg_synth(), bg_info()
tile()
knob = FL.knob_strip(KR, "zs_knob")
ck16 = clear_knob(16)
b_prev, b_next = FL.button(64, 44, "<", "b_prev"), FL.button(64, 44, ">", "b_next")
b_reload = FL.button(150, 44, "RELOAD CART", "b_reload", 13)
eclear, eon = clear(int(BW_), BAR_H, "eng_hit.png"), clear(int(BW_), BAR_H, "eng_hit_on.png", 40)

# ---------------------------------------------------------------- layout
LCD_INK, LCD_DIM, LCD_ACC = "d6ecff", "6f9cc8", "7fe0ff"
qsrc = open(os.path.join(ROOT, "quad", "vst", "layout.conf")).read().splitlines()
ft = next(i for i, x in enumerate(qsrc) if x.startswith("[tab "))
L = ["# Generated by tools/synth/gen_synth.py -- edit that, not this."] + [l for l in qsrc[1:ft] if l.strip() and not l.startswith("qlinks_track")]
# Q-Links in column order (MPC's "Bank Direction: Column"): the MPC X's 4 x 4 knobs sit like the screen's 4 x 4
# grid, and the 4-knob MPCs step through the screen's columns (outlined) with the Q-Link button
KEYS16 = ",".join("k%d" % i for i in range(1, 17))   # 1.1: a screen column = a group = Q-Links top to bottom

def cart_lines(cx, cy, w, h):
    out = []
    for i, (strip, n) in enumerate(carts):
        out.append('meter cx=%d cy=%d w=%d h=%d key=cart_tf strip=%s frames=%d when=cart_tg:G%d' % (cx, Y(cy), w, h, strip, n, i + 1))
    return out

# SYNTH
L += ["", "[tab SYNTH]", "art file=%s fit=stretch" % bgs]
L += ['meter cx=%d cy=%d w=400 h=80 key=engine strip=%s frames=%d' % (LCX, Y((ENG_SCR[1] + ENG_SCR[3]) // 2 + 2), titles, NE)]
L += ['meter cx=%d cy=%d w=%d h=%d key=engine strip=%s frames=%d' % (LCX, Y(BAR_Y), LX1 - LX0, BAR_H, bar, NE)]
for k in range(NE):
    bx = LX0 + k * (BW_ + GAP_) + BW_ / 2
    L += ['button cx=%d cy=%d w=%d h=%d label="" key=%s img=%s img_on=%s' % (int(bx), Y(BAR_Y), int(BW_), BAR_H, EKEYS[k], eclear, eon)]
L += ['readout cx=%d cy=%d w=120 h=24 label="" key=cart_num box=0 tsize=18 tcolor=ffffff tweight=700 talign=right' % (CART_SCR[2] - 84, Y(CART_SCR[1] + 14))]
L += cart_lines(LCX, CART_ART_Y + 100, 384, 201)
L += ['knob cx=%d cy=%d r=16 label="" key=cart strip=%s frames=64 ns=0 vs=0 bw=384' % (LCX, Y(CART_ART_Y + 100), ck16)]
L += ['readout cx=%d cy=%d w=390 h=36 label="" key=cartname box=0 tsize=30 tcolor=ffffff tweight=700' % (LCX, Y(NAME_Y))]
L += ['readout cx=%d cy=%d w=390 h=26 label="" key=cart_type box=0 tsize=18 tcolor=%s tweight=700' % (LCX, Y(TYPE_Y), LCD_ACC)]
L += ['readout cx=%d cy=%d w=390 h=22 label="" key=status box=0 tsize=15 tcolor=%s' % (LCX, Y(CART_SCR[3] - 32), LCD_DIM)]
L += ['button cx=%d cy=%d w=64 h=44 label="" key=cart_prev img=%s img_on=%s' % (LX0 + 44, Y(ARROW_Y), b_prev["off"], b_prev["on"])]
L += ['button cx=%d cy=%d w=150 h=44 label="" key=reload img=%s img_on=%s' % (LCX, Y(ARROW_Y), b_reload["off"], b_reload["on"])]
L += ['button cx=%d cy=%d w=64 h=44 label="" key=cart_next img=%s img_on=%s' % (LX1 - 44, Y(ARROW_Y), b_next["off"], b_next["on"])]
for c in range(4):
    for r, top in enumerate(ROW_TOP):
        i = c * 4 + r + 1; cx = col_x(c); oy = top + 2
        L += ['readout cx=%d cy=%d w=%d h=20 label="" key=kn%d box=0 tsize=15 tcolor=%s tweight=700' % (cx, Y(oy + 14), OLED_W - 12, i, LCD_ACC)]
        L += ['readout cx=%d cy=%d w=%d h=26 label="" key=k%d box=0 tsize=22 tcolor=ffffff tweight=700' % (cx, Y(oy + 35), OLED_W - 12, i)]
        L += ['knob cx=%d cy=%d r=%d label="" key=k%d strip=%s frames=64 ns=0 vs=0 bw=%d' % (cx, Y(top + 92), KR, i, knob, OLED_W)]
L += ['qlinks "SYNTH" = ' + KEYS16]

# INFO
L += ["", "[tab INFO]", "art file=%s fit=stretch" % bgi]
ilcx = (INFO_L[0] + INFO_L[2]) // 2; ircx = (INFO_R[0] + INFO_R[2]) // 2
L += ['meter cx=%d cy=%d w=400 h=80 key=engine strip=%s frames=%d' % (ilcx, Y(120), titles, NE)]
for i in range(8):
    L += ['readout cx=%d cy=%d w=560 h=28 label="" key=i%d box=0 tsize=21 tcolor=%s tweight=600 talign=left' % (ilcx + 6, Y(180 + i * 27), i + 1, LCD_INK)]
for c in range(4):
    for r in range(4):
        i = c * 4 + r + 1
        L += ['readout cx=%d cy=%d w=140 h=18 label="" key=kn%d box=0 tsize=14 tcolor=%s tweight=700' % (INFO_L[0] + 90 + c * 148, Y(460 + r * 38), i, LCD_ACC)]
        L += ['readout cx=%d cy=%d w=140 h=20 label="" key=k%d box=0 tsize=16 tcolor=ffffff tweight=700' % (INFO_L[0] + 90 + c * 148, Y(477 + r * 38), i)]
L += cart_lines(ircx, 176, 384, 201)
L += ['readout cx=%d cy=%d w=120 h=24 label="" key=cart_num box=0 tsize=18 tcolor=ffffff tweight=700 talign=right' % (INFO_R[2] - 84, Y(86))]
L += ['readout cx=%d cy=%d w=560 h=40 label="" key=cartname box=0 tsize=32 tcolor=ffffff tweight=700' % (ircx, Y(330))]
L += ['readout cx=%d cy=%d w=560 h=26 label="" key=cart_type box=0 tsize=19 tcolor=%s tweight=700' % (ircx, Y(364), LCD_ACC)]
for i in range(4):
    L += ['readout cx=%d cy=%d w=540 h=32 label="" key=c%d box=0 tsize=24 tcolor=%s tweight=700 talign=left' % (ircx, Y(408 + i * 34), i + 1, LCD_INK)]
L += ['readout cx=%d cy=%d w=540 h=22 label="" key=status box=0 tsize=15 tcolor=%s talign=left' % (ircx, Y(INFO_R[3] - 70), LCD_DIM)]
L += ['button cx=%d cy=%d w=64 h=44 label="" key=cart_prev img=%s img_on=%s' % (INFO_R[0] + 54, Y(INFO_R[3] - 36), b_prev["off"], b_prev["on"])]
L += ['button cx=%d cy=%d w=64 h=44 label="" key=cart_next img=%s img_on=%s' % (INFO_R[2] - 54, Y(INFO_R[3] - 36), b_next["off"], b_next["on"])]
L += ['qlinks "INFO" = ' + KEYS16]
open(os.path.join(SV, "layout.conf"), "w").write("\n".join(L) + "\n")
rects = {"SYNTH": ["%d %d %d %d" % (col_x(c) - OLED_W // 2 - 6, 64, OLED_W + 12, 556) for c in range(4)],
         "INFO": ["%d %d %d %d" % (INFO_L[0] + 90 + c * 148 - 72, 428, 144, 184) for c in range(4)]}
json.dump(rects, open(os.path.join(SV, "build", "qlink_rects.json"), "w"))
print("synth: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ART))))
