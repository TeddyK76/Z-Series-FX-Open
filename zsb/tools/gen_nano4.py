#!/usr/bin/env python3
"""gen_nano4.py -- Z-FX-Nano-4 1.0: Z-FX-Nano with four slots in a row and 300 built-in chains (guitar, bass, drums,
synths, vocals, studio FX). CHAIN: the chain picker in the header, the four slots side by side (each: screen, knobs 1-3,
a second screen and knobs 4-6). EFFECTS: one editor per slot (Z-FX-Nano's page), a sub-page per slot. No bypass, no
Loop, no log, no files written. Engine: src/nano4.c; chains: tools/presets_n4.py.

Run after gen_ui.py (it writes vst/build/unit_n4.conf and the art): writes nano4/vst/{vst.json, params.json,
layout.conf, art/}."""
import json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import art_lib as A
import flat as FL
from PIL import Image, ImageDraw, ImageFont
import gen_ui as U
from presets_n4 import CATS, G4

ROOT = os.path.dirname(HERE)
ZV = os.path.join(ROOT, "nano4", "vst"); ZART = os.path.join(ZV, "art")
shutil.rmtree(ZART, ignore_errors=True); os.makedirs(ZART)
S, W, H, YOFF = A.S, A.W, A.H, A.YOFF
VERSION = 1000
def s(v): return int(round(v * S))
def Y(v): return v + YOFF

# ---------------------------------------------------------------- params (append-only from 1.0: nano4/vst/params.lock)
ZP = json.load(open(os.path.join(ROOT, "vst", "params.json")))
ZP = ZP["params"] if isinstance(ZP, dict) else ZP
BY = {q["key"]: dict(q) for q in ZP}
def step(key, name, of, d): return dict(key=key, name=name, min=0, max=1, momentary=True, step_of=of, step_delta=d)
P = [dict(BY["master"], name="Output"),
     dict(key="preset", name="Preset", min=0, max=len(G4) - 1, default=0, display="int", dynamic_display=True, refresh_display=True, nudge_pct=5),
     step("preset_prev", "Preset <", "preset", -1), step("preset_next", "Preset >", "preset", 1),
     dict(key="pcat", name="Preset Type", options=CATS, default=0),
     step("pcat_prev", "Type <", "pcat", -1), step("pcat_next", "Type >", "pcat", 1),
     dict(BY["rescan"]), dict(BY["status"]),
     dict(key="pname", name="Preset Name", type="readout", display="string"),
     dict(key="pinfo", name="Preset Info", type="readout", display="string")]
for n in range(1, 5):
    for k in ["sel", "led", "cat", "tg", "tf"] + ["p%d" % j for j in range(1, 10)] + ["pn%d" % j for j in range(1, 7)] + \
             ["info", "tnum", "num", "ir", "e1", "e2", "e3", "e4"]:
        q = dict(BY["s%d_%s" % (n, k)]); q.pop("legacy", None)
        q["name"] = q["name"].replace("FX%d " % n, "Slot %d " % n)
        if re.match(r"pn\d$", k): q["name"] = "Slot %d Knob %s Name" % (n, k[-1])
        if k == "sel": q.update(name="Slot %d Effect" % n, default=0, max=q["max"] - 1)   # without Loop
        if k == "tg": q["default"] = 0
        if k == "tf": q.update(default=0, legacy=True)
        P.append(q)
json.dump({"name": "Z-FX-Nano-4", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

Z = json.load(open(os.path.join(ROOT, "vst", "vst.json")))
Z.pop("programs", None)
Z.update(name="Z-FX-Nano-4", uid="ZFX4", version=VERSION, so="z_fx_nano4.so", tile="art/tile.png")
D = dict(Z["defines"]); D.pop("HOST_TRACE", None)          # no log
D.update(MODULE_SUBDIR='"ZFXNano4Data"', RESTART_GUARD='"_sel,preset,pcat"')
Z["defines"] = D
Z["build"] = dict(Z["build"], root="../..", sources=["src/nano4.c", "src/fx.c", "src/ir.c", "src/json.c", "src/nam.c", "src/u_chroma.c",
                                                     "src/u_terra.c", "src/ext/chroma.c", "src/ext/terra.c"])
json.dump(Z, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

FACE = (40, 43, 49)
def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ZART, name)); return "art/" + name

# CHAIN: Z-Quad's front page without the LEDs and bypass buttons; in their place a second screen and knobs 4-6
BX = list(U.PX); BW = U.PW
BT, BB = U.PY0, U.PY1
HDR = BT + 16
SCR = (U.LCD[0], BT + U.LCD[1], U.LCD[2], BT + U.LCD[3])
ART_Y = BT + U.ART_Y
KX3 = list(U.COLS)
KA_Y = BT + U.KNOB_Y                                 # knobs 1-3
SC2 = (U.LCD[0], BT + 372, U.LCD[2], BT + 440)       # the second screen: knobs 4-6's names and values
N2_Y, V2_Y, KB_Y = BT + 391, BT + 419, BT + 500      # ... and knobs 4-6
PLCD = (270, 11, 850, 47)                            # the header's screen: the chain's type, number and name
PA = (886, 945, 1004)                                # PRESET  < label >
TA = (1076, 1135, 1194)                              # TYPE    < label >

def chain_bg():
    img = U.family_board()
    U.top_bar(img, "Z-FX NANO 4", "4 SLOTS  ·  %d CHAINS" % (len(G4) - 1), lcd_box=PLCD)
    FL.text(img, (PA[1], 30), "PRESET", "Bold", 11.5, FL.TXT2, spacing=0.8)
    FL.text(img, (TA[1], 30), "TYPE", "Bold", 11.5, FL.TXT2, spacing=0.8)
    for k, x0 in enumerate(BX):
        FL.card(img, (x0, BT, x0 + BW, BB), r=8, fill=FACE, lift=3)
        d = ImageDraw.Draw(img)
        d.rectangle((s(x0 + 6), s(BT), s(x0 + BW - 6), s(BT + 1)), fill=(64, 69, 77))
        FL.text(img, (x0 + BW - 22, HDR), "SLOT %d" % (k + 1), "Bold", 18, FL.TXT, "rm", spacing=1.0)
        x, y0_, x1_, y1_ = SCR
        FL.screen(img, (x0 + x, y0_, x0 + x1_, y1_), r=10)
        U.lcd_rule(img, x0 + x + 8, BT + U.LCD_RULE, x0 + x1_ - 8)
        FL.screen(img, (x0 + SC2[0], SC2[1], x0 + SC2[2], SC2[3]), r=10)
    return save(img, "bg_chain.png", (W, H))

def tile():
    Wt, Ht = 540, 220
    img = Image.new("RGB", (Wt, Ht), FL.BG); d = ImageDraw.Draw(img)
    for k in range(4):
        x = 22 + k * 52
        d.rounded_rectangle((x, 30, x + 46, 190), 5, fill=FACE)
        d.rounded_rectangle((x + 5, 40, x + 41, 74), 3, fill=FL.SCREEN)
        d.rectangle((x + 10, 47, x + 36, 67), outline=FL.ACC, width=2)
        d.rounded_rectangle((x + 5, 118, x + 41, 134), 3, fill=FL.SCREEN)
        for ky in (96, 160):
            for kx in (x + 12, x + 34): d.ellipse((kx - 6, ky - 6, kx + 6, ky + 6), fill=FL.WELL)
    d.text((250, 96), "Z-FX", font=ImageFont.truetype(U.GF + "Poppins-Bold.ttf", 54), fill=FL.TXT, anchor="lm")
    d.text((252, 144), "N A N O  4  ·  %d" % (len(G4) - 1), font=ImageFont.truetype(U.GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
    img.resize((270, 110), Image.LANCZOS).save(os.path.join(ZART, "tile.png"))

# ---------------------------------------------------------------- layout
src = open(os.path.join(ROOT, "vst", "layout.conf")).read().splitlines()
unit = []
for l in open(os.path.join(ROOT, "vst", "build", "unit_n4.conf")).read().splitlines():   # the SLOT pages, without the bypass
    l = l.rstrip()
    if not l.strip() or re.search(r"key=s\d_led", l) or re.search(r"key=s\d_fsw", l): continue
    unit.append(re.sub(r"key=(s\d)_on\b", r"key=\1_led", l))   # the name plate is lit while an effect is loaded
bgc = chain_bg(); tile()
first_tab = next(i for i, x in enumerate(src) if x.startswith("[tab "))
L = ["# Generated by tools/gen_nano4.py -- edit that, not this."] + [l for l in src[1:first_tab] if l.strip() and not l.startswith("qlinks_track")]
L += ["", "[tab CHAIN]", "art file=%s fit=stretch" % bgc]
py = Y((PLCD[1] + PLCD[3]) // 2)
L += ['readout cx=%d cy=%d w=270 h=30 label="" key=pinfo box=0 tsize=20 tcolor=7fb3d6 tweight=700 talign=left' % (PLCD[0] + 14 + 135, py)]
L += ['readout cx=%d cy=%d w=280 h=32 label="" key=pname box=0 tsize=25 tcolor=ffffff tweight=700 talign=right' % (PLCD[2] - 14 - 140, py)]
L += ['knob cx=%d cy=%d r=16 label="" key=pcat strip=art/clear_knob16.png frames=64 ns=0 vs=0 bw=270' % (PLCD[0] + 14 + 135, py)]     # drag the type
L += ['knob cx=%d cy=%d r=16 label="" key=preset strip=art/clear_knob16.png frames=64 ns=0 vs=0 bw=280' % (PLCD[2] - 14 - 140, py)]   # drag the name
for (xa, _, xb), key in ((PA, "preset"), (TA, "pcat")):
    L += ['button cx=%d cy=%d w=54 h=40 label="" key=%s_prev img=art/pl_off.png img_on=art/pl_on.png' % (xa, Y(30), key)]
    L += ['button cx=%d cy=%d w=54 h=40 label="" key=%s_next img=art/pr_off.png img_on=art/pr_on.png' % (xb, Y(30), key)]
titles = sorted(set(re.findall(r"strip=(art/titles_\d+\.png) frames=(\d+) when=s1_tg:(G\d+)", "\n".join(src))), key=lambda t: t[2])
for k, x0 in enumerate(BX):
    n = k + 1; cx = x0 + BW // 2
    gx0, gy0, gx1 = x0 + SCR[0], SCR[1], x0 + SCR[2]
    L += ['meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=art/icons24.png frames=14' % (gx0 + 18, Y(gy0 + 16), n)]
    L += ['readout cx=%d cy=%d w=68 h=24 label="" key=s%d_tnum box=0 tsize=18 tcolor=7fb3d6 tweight=700 talign=left' % (gx0 + 68, Y(gy0 + 15), n)]
    L += ['readout cx=%d cy=%d w=110 h=24 label="" key=s%d_num box=0 tsize=18 tcolor=ffffff tweight=700 talign=right' % (gx1 - 66, Y(gy0 + 15), n)]
    for f, fr, g in titles:
        L += ['meter cx=%d cy=%d w=256 h=134 key=s%d_tf strip=%s frames=%s when=s%d_tg:%s' % (cx, Y(ART_Y + 67), n, f, fr, n, g)]
    L += ['knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=art/clear_knob16.png frames=64 ns=0 vs=0 bw=256' % (cx, Y(ART_Y + 67), n)]
    for j in range(6):   # knobs 1-3 on the big screen, 4-6 on the second
        ny, vy, ky = (BT + U.ROW_N, BT + U.ROW_V, KA_Y) if j < 3 else (N2_Y, V2_Y, KB_Y)
        L += ['readout cx=%d cy=%d w=86 h=24 label="" key=s%d_pn%d box=0 tsize=19 tcolor=7fb3d6 tweight=700' % (x0 + KX3[j % 3], Y(ny), n, j + 1)]
        L += ['readout cx=%d cy=%d w=88 h=32 label="" key=s%d_p%d box=0 tsize=30 tcolor=eefaff tweight=700' % (x0 + KX3[j % 3], Y(vy), n, j + 1)]
        L += ['knob cx=%d cy=%d r=%d label="" key=s%d_p%d strip=art/knob_strip.png frames=64 ns=0 vs=0 bw=84' % (x0 + KX3[j % 3], Y(ky), U.KR, n, j + 1)]
L += ['qlinks "CHAIN" = ' + ",".join("s%d_sel,s%d_p1,s%d_p2,s%d_p3" % (n, n, n, n) for n in range(1, 5))]
L += ['qlinks "KNOBS 4-6" = ' + ",".join("s%d_p4,s%d_p5,s%d_p6,-" % (n, n, n) for n in range(1, 5))]
L += ['qlinks "PRESET" = preset,pcat']
L += ["", "[tab EFFECTS]"] + unit
used = set(re.findall(r'(?:strip|img|img_on|file)=(art/[^\s]+)', "\n".join(L)))
for f in sorted(used):
    if not os.path.exists(os.path.join(ZV, f)): shutil.copy(os.path.join(ROOT, "vst", f), os.path.join(ZV, f))
open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
slots = ["%d %d %d %d" % (x0 - 2, BT - 2, BW + 4, BB - BT + 4) for x0 in BX]
rects = {"CHAIN": slots, "KNOBS 4-6": slots, "PRESET": ["%d %d %d %d" % (PLCD[0] - 4, 7, 1228 - PLCD[0], 46)]}
for n in range(1, 5): rects["SLOT %d" % n] = U.UNIT_RECTS
json.dump(rects, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
print("nano4: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))
