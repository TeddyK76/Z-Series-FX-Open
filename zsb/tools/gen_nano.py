#!/usr/bin/env python3
"""gen_nano.py -- Z-FX-Nano 1.0: one effect per instance, every Z-Stomp module, one page (Z-Rack's UNIT / EFFECTS page:
the screen and description, nine knobs, the IR, bypass, output). Presets: the effects themselves (1.2), no log, no files written. Engine: src/nano.c.

Run after gen_ui.py (it writes vst/build/unit_nano.conf and the art): writes nano/vst/{vst.json, params.json,
layout.conf, art/}."""
import json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import flat as FL
from PIL import Image, ImageDraw, ImageFont
import gen_ui as U

ROOT = os.path.dirname(HERE)
ZV = os.path.join(ROOT, "nano", "vst"); ZART = os.path.join(ZV, "art")
shutil.rmtree(ZART, ignore_errors=True); os.makedirs(ZART)
VERSION = 1500

# ---------------------------------------------------------------- params (append-only from 1.0)
ZP = json.load(open(os.path.join(ROOT, "vst", "params.json")))
ZP = ZP["params"] if isinstance(ZP, dict) else ZP
BY = {q["key"]: dict(q) for q in ZP}
KEYS = ["s1_sel"] + ["s1_p%d" % j for j in range(1, 10)] + ["master", "rescan", "status", "s1_led", "s1_cat", "s1_tg", "s1_tf"] + \
       ["s1_info", "s1_tnum", "s1_num", "s1_ir", "s1_e1", "s1_e2", "s1_e3", "s1_e4"]
P = []
for k in KEYS:
    q = dict(BY[k]); q.pop("legacy", None)
    q["name"] = q["name"].replace("FX1 ", "")
    if re.match(r"s1_pn\d$", k): q["name"] = "Knob %s Name" % k[-1]
    if k == "s1_sel": q.update(name="Effect", default=0, max=q["max"] - 1)   # 1.0.2: without Loop
    if k == "s1_tg": q["default"] = 0
    if k == "s1_tf": q.update(default=0, legacy=True)
    if k == "master": q["name"] = "Output"
    P.append(q)

# 2026-11: previous / next effect arrows either side of the effect picture on the screen
AL, AR = FL.arrow(40, 64, True, "fxarr_l"), FL.arrow(40, 64, False, "fxarr_r")
def arrow_lines(n, extra=""):
    return ['button cx=62 cy=%d w=40 h=64 label="" key=s%d_prev img=%s img_on=%s%s' % (200, n, AL["off"], AL["on"], extra),
            'button cx=398 cy=%d w=40 h=64 label="" key=s%d_next img=%s img_on=%s%s' % (200, n, AR["off"], AR["on"], extra)]
def arrow_params(n, label):
    return [dict(key="s%d_prev" % n, name="%s Effect <" % label, min=0, max=1, momentary=True, step_of="s%d_sel" % n, step_delta=-1),
            dict(key="s%d_next" % n, name="%s Effect >" % label, min=0, max=1, momentary=True, step_of="s%d_sel" % n, step_delta=1)]
P += arrow_params(1, "")   # 1.3: appended (indices stay)
for q in P[-2:]: q["name"] = q["name"].strip()
json.dump({"name": "Z-FX-Nano", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

Z = json.load(open(os.path.join(ROOT, "vst", "vst.json")))
Z["programs"] = {"param": "s1_sel"}   # 1.2: MPC's PRESET list = every effect by name, one program each
Z.update(name="Z-FX-Nano", uid="ZFXn", version=VERSION, so="z_fx_nano.so", tile="art/tile.png")
D = dict(Z["defines"]); D.pop("HOST_TRACE", None)          # no log
D.update(MODULE_SUBDIR='"ZFXNanoData"', RESTART_GUARD='"_sel,_on"', TEXT_AUTOMATE=1, TEXT_POLL_HZ=20)   # 1.5: live readouts (as Z-Rack 4.7)
Z["defines"] = D
Z["build"] = dict(Z["build"], root="../..", sources=["src/nano.c", "src/fx.c", "src/ir.c", "src/json.c", "src/nam.c", "src/u_chroma.c",
                                                     "src/u_terra.c", "src/ext/chroma.c", "src/ext/terra.c"] +
                    [x for x in Z["build"]["sources"] if x.startswith("src/boutique/")])   # 1.4: the boutique pedals
json.dump(Z, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

def tile():
    Wt, Ht = 540, 220
    img = Image.new("RGB", (Wt, Ht), FL.BG); d = ImageDraw.Draw(img)
    d.rounded_rectangle((28, 30, 210, 190), 10, fill=(40, 43, 49))
    d.rounded_rectangle((40, 42, 198, 104), 6, fill=FL.SCREEN)
    d.rectangle((52, 54, 186, 92), outline=FL.ACC, width=2)
    for kx in (62, 100, 138, 176):
        for ky in (128, 164): d.ellipse((kx - 9, ky - 9, kx + 9, ky + 9), fill=FL.WELL)
    d.text((238, 96), "Z-FX", font=ImageFont.truetype(U.GF + "Poppins-Bold.ttf", 54), fill=FL.TXT, anchor="lm")
    d.text((240, 144), "N A N O   ·   1   F X", font=ImageFont.truetype(U.GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
    img.resize((270, 110), Image.LANCZOS).save(os.path.join(ZART, "tile.png"))

src = open(os.path.join(ROOT, "vst", "layout.conf")).read().splitlines()
unit = [l.rstrip() for l in open(os.path.join(ROOT, "vst", "build", "unit_nano.conf")).read().splitlines() if l.strip()]
tile()
# 1.0.1: no bypass (the MPC has its own): the LED and the BYPASS button go; the name plate is lit while an effect is loaded;
# the one module that needs a footswitch (Loop: record / play) gets a button in that place while it is picked
u2 = []
for l in unit:
    if "key=s1_led" in l: continue
    if "key=s1_on" in l: l = l.replace("key=s1_on", "key=s1_led")
    if "key=s1_fsw" in l: continue
    u2.append(l)
unit = u2
first_tab = next(i for i, x in enumerate(src) if x.startswith("[tab "))
L = ["# Generated by tools/gen_nano.py -- edit that, not this."] + [l for l in src[1:first_tab] if l.strip() and not l.startswith("qlinks_track")]
L += ["", "[tab EFFECT]"] + unit + arrow_lines(1)
used = set(re.findall(r'(?:strip|img|img_on|file)=(art/[^\s]+)', "\n".join(L)))
for f in sorted(used):
    shutil.copy(os.path.join(ROOT, "vst", f), os.path.join(ZV, f))   # always: a stale picture must not survive
import sdk_look; sdk_look.tint_leds(os.path.join(ZART, "leds.png"))   # 1.5: the LED purple with z-purple
open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
json.dump({"FX": U.UNIT_RECTS}, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
print("nano: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))
