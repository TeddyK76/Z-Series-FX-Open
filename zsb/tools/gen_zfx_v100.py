#!/usr/bin/env python3
"""gen_zfx.py -- Z-FX: the one-pedal recording-channel version of Z Stomp. Same engine (built with -DNSLOT=1 -DZFX),
same 363 effects, title banners, knobs and descriptions as Z Stomp's PEDAL page, without the pedal housing: the screen
and its name, the nine knobs, an on switch and the output level; the cab IR loader shows only when the CabIR effect is
picked. MPC's PRESET menu lists the effects (the programs are the effect selector).

Run after gen_ui.py (it reuses Z Stomp's built art and layout): writes zfx/vst/{vst.json, params.json, layout.conf,
art/}. Its parameter list is its own (zfx/vst/params.lock, append-only from 1.0)."""
import json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import art_lib as A
import flat as FL
from PIL import Image, ImageDraw, ImageFont
import gen_ui as U

ROOT = os.path.dirname(HERE)
ZV = os.path.join(ROOT, "zfx", "vst"); ZART = os.path.join(ZV, "art")
os.makedirs(ZART, exist_ok=True)
S, W, H, YOFF = A.S, A.W, A.H, A.YOFF
VERSION = 1000
CATS = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK"]
def s(v): return int(round(v * S))
def Y(v): return v + YOFF

# ---------------------------------------------------------------- params: Z Stomp's, pedal 1 only, its own order
ZP = json.load(open(os.path.join(ROOT, "vst", "params.json")))
ZP = ZP["params"] if isinstance(ZP, dict) else ZP
BY = {q["key"]: dict(q) for q in ZP}
KEYS = (["master", "s1_sel", "s1_on"] + ["s1_p%d" % j for j in range(1, 10)] + ["ir_file", "rescan", "s1_tg", "s1_tf", "s1_cat",
        "status", "s1_num", "s1_tnum", "s1_info", "s1_e1", "s1_e2", "s1_e3"])
P = []
for k in KEYS:
    q = BY[k]; q.pop("legacy", None)
    if k.startswith("s1_"): q["name"] = q["name"].replace("FX1 ", "")
    if k == "s1_sel": q.update(name="Effect", default=0)
    if k == "s1_on": q.update(name="Effect On", default=1)
    if k == "s1_tg": q["default"] = 0
    if k == "s1_tf": q.update(default=0, legacy=True)   # (the engine sets it -- the title picture; host_test must not step it)
    if k == "master": q["name"] = "Output"
    P.append(q)
json.dump({"name": "Z-FX", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

# ---------------------------------------------------------------- vst.json
Z = json.load(open(os.path.join(ROOT, "vst", "vst.json")))
Z.update(name="Z-FX", uid="ZFxM", version=VERSION, so="z_fx.so", programs={"param": "s1_sel"}, tile="art/tile.png")
Z["defines"] = dict(Z["defines"], MODULE_SUBDIR='"ZFXData"')
Z["build"] = dict(Z["build"], root="../..", cflags=Z["build"]["cflags"] + ["-DNSLOT=1", "-DZFX"])
json.dump(Z, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

# ---------------------------------------------------------------- art
def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ZART, name)); return "art/" + name
LEFT, MID, RIGHT = (16, 16, 444, 612), (448, 16, 1012, 612), (1028, 16, 1264, 612)
IRP = dict(label=456, knob=456, name=516, note=574)   # 1.0: the CabIR pedal's own Cab knob picks the IR; this panel names it (one display)
def bg():
    img = Image.new("RGB", (s(W), s(H)), FL.BG)
    for box in (LEFT, MID, RIGHT): FL.card(img, box, r=16, fill=FL.SURF, lift=3)
    U.lcd_window(img, U.EG, r=10)
    U.lcd_rule(img, U.EG[0] + 10, U.E_ART[1] + U.ART_H + 6, U.EG[2] - 10)
    FL.text(img, (230, 424), "DRAG THE PICTURE TO CHANGE THE EFFECT", "Medium", 11, FL.TXT2, spacing=0.6)
    cx = (RIGHT[0] + RIGHT[2]) // 2
    FL.text(img, (cx, 62), "Z-FX", "Bold", 40, FL.TXT)
    FL.text(img, (cx, 98), "RECORDING  FX", "Medium", 12, FL.TXT2, spacing=1.2)
    FL.rule(img, RIGHT[0] + 18, 128, RIGHT[2] - 18, col=FL.LINE)
    FL.text(img, (cx, 152), "EFFECT", "Bold", 12, FL.TXT2, spacing=1.0)
    FL.text(img, (cx, 238), "OUTPUT", "Bold", 12, FL.TXT2, spacing=1.0)
    FL.rule(img, RIGHT[0] + 18, 398, RIGHT[2] - 18, col=FL.LINE)
    FL.text(img, (cx, 422), "Q-LINKS", "Bold", 12, FL.TXT2, spacing=1.0)
    for j, t in enumerate(("1     EFFECT", "2-10  KNOBS 1-9", "11    CAB IR", "12    OUTPUT")):
        FL.text(img, (RIGHT[0] + 34, 458 + j * 30), t, "Medium", 14, FL.TXT2, "lm", spacing=0.4)
    FL.text(img, (cx, 590), "PRESET MENU = EFFECT LIST", "Medium", 10.5, FL.TXT2, spacing=0.4)
    return save(img, "bg_zfx.png", (W, H))

def ir_panel():
    """the cab IR panel's backdrop: a 12-frame strip on the category (only the CAB frame is drawn), so it shows only with
    the CabIR effect"""
    x0, y0, x1, y1 = 24, 436, 436, 606
    fw, fh = x1 - x0, y1 - y0
    frames = []
    for c in range(len(CATS)):
        im = Image.new("RGBA", (s(fw), s(fh)), (0, 0, 0, 0))
        if CATS[c] == "CAB":
            FL.text(im, (16, IRP["label"] - y0), "CAB IR", "Bold", 12, FL.TXT2, "lm", spacing=1.0)
            FL.text(im, (16, IRP["note"] - y0), "IRS: ZFXDATA/IR  ·  RESCAN AFTER ADDING FILES", "Medium", 10.5, FL.TXT2, "lm", spacing=0.4)
            FL.screen(im, (10, IRP["name"] - 26 - y0, fw - 10, IRP["name"] + 26 - y0), r=8)
        frames.append(im.resize((fw, fh), Image.LANCZOS))
    st = Image.new("RGBA", (fw, fh * len(frames)), (0, 0, 0, 0))
    for i, f in enumerate(frames): st.paste(f, (0, i * fh))
    st.save(os.path.join(ZART, "ir_panel.png"), optimize=True)
    return "art/ir_panel.png", (x0 + x1) // 2, (y0 + y1) // 2, fw, fh

def tile():
    Wt, Ht = 540, 220
    img = Image.new("RGB", (Wt, Ht), FL.BG); d = ImageDraw.Draw(img)
    d.rounded_rectangle((26, 34, 218, 186), 12, fill=FL.SCREEN)
    for k, kx in enumerate((62, 122, 182)): d.ellipse((kx - 14, 130, kx + 14, 158), fill=FL.WELL); d.line((kx, 144, kx + 9, 136), fill=FL.TXT, width=3)
    d.rounded_rectangle((44, 52, 200, 108), 6, outline=FL.ACC, width=3)
    d.text((122, 80), "FX", font=FL.font("Bold", 30), fill=FL.ACC, anchor="mm")
    d.text((250, 96), "Z-FX", font=ImageFont.truetype(U.GF + "Poppins-Bold.ttf", 54), fill=FL.TXT, anchor="lm")
    d.text((252, 142), "R E C O R D I N G   F X", font=ImageFont.truetype(U.GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
    img.resize((270, 110), Image.LANCZOS).save(os.path.join(ZART, "tile.png"))

# ---------------------------------------------------------------- layout: Z Stomp's PEDAL 1 screen and knobs, reused
src = open(os.path.join(ROOT, "vst", "layout.conf")).read().splitlines()
edit, on = [], False
for line in src:
    if line.startswith("[tab "): on = line == "[tab EDIT]"; continue
    if not on or not line.strip() or line.startswith("art ") or line.startswith("qlinks"): continue
    if 'banks="PEDAL 1"' not in line and "banks=" in line: continue
    if re.search(r"key=s1_(case|lock|fsw|led)\b", line) or "key=status" in line: continue
    edit.append(line.replace(' banks="PEDAL 1"', ""))
used = set(re.findall(r'(?:strip|img|img_on)=(art/[^ ]+)', "\n".join(edit)))
bgp = bg(); irs, icx, icy, iw, ih = ir_panel(); tile()
for f in sorted(used | {"art/pedal_on.png", "art/pedal_off.png", "art/rescan_on.png", "art/rescan_off.png", "art/knob_big_strip.png"}):
    shutil.copy(os.path.join(ROOT, "vst", f), os.path.join(ZV, f))
first_tab = next(i for i, x in enumerate(src) if x.startswith("[tab "))
L = ["# Generated by tools/gen_zfx.py -- edit that, not this."] + [l for l in src[1:first_tab] if l.strip() and not l.startswith("qlinks_track")]
L += ["", "[tab Z-FX]", "art file=%s fit=stretch" % bgp]
L += ['meter cx=%d cy=%d w=%d h=%d key=s1_cat strip=%s frames=%d' % (icx, Y(icy), iw, ih, irs, len(CATS))]
L += edit
cx = (RIGHT[0] + RIGHT[2]) // 2
L += ['readout cx=230 cy=%d w=376 h=20 label="" key=status box=0 tsize=16 tcolor=7fb3d6 talign=left' % Y(U.EG[3] - 12)]
L += ['toggle cx=%d cy=%d label="" key=s1_on img=art/pedal_off.png img_on=art/pedal_on.png w=150 h=40 ns=0 bw=150' % (cx, Y(190))]
L += ['knob cx=%d cy=%d r=40 label="" key=master strip=art/knob_big_strip.png frames=64 ns=0 vs=24 bw=150 ink=e8eaed ink_dim=969ca3' % (cx, Y(306))]
L += ['button cx=370 cy=%d w=120 h=40 label="" key=rescan img=art/rescan_off.png img_on=art/rescan_on.png when=s1_cat:CAB' % Y(IRP["knob"])]
L += ['readout cx=230 cy=%d w=384 h=30 label="" key=ir_file box=0 tsize=21 tcolor=eefaff tweight=700 talign=left when=s1_cat:CAB' % Y(IRP["name"])]
L += ['qlinks "Z-FX" = s1_sel,s1_p1,s1_p2,s1_p3,s1_p4,s1_p5,s1_p6,s1_p7,s1_p8,s1_p9,ir_file,master']
open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
os.makedirs(os.path.join(ZV, "build"), exist_ok=True)   # the Q-Link frames: knobs and screen; the cab IR loader; the right column
json.dump({"Z-FX": ["16 14 996 600", "18 %d 424 %d" % (IRP["label"] - 20, 604 - (IRP["label"] - 20)), "%d 14 %d 598" % (RIGHT[0] + 2, RIGHT[2] - RIGHT[0] - 4)]},
          open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
print("zfx: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))
