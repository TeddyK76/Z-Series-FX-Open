#!/usr/bin/env python3
"""gen_zfx.py -- Z-FX 2: Z Stomp's engine and effects as four rack units for a recording channel. RACK: the four units
stacked (each a 1U-style faceplate with its screen -- title banner, numbers, the knob page's names and values -- three
knobs and a bypass button with its LED). UNIT 1..4: one editor per unit like Z Stomp's PEDAL pages (the title banner
and description, nine knobs, on switch, output, the cab IR panel with the CabIR effect). No library or settings pages;
MPC's PRESET menu lists Z Stomp's factory patches.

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
VERSION = 4100
CATS = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK"]
def s(v): return int(round(v * S))
def Y(v): return v + YOFF

# ---------------------------------------------------------------- params: Z Stomp's, pedal 1 only, its own order
ZP = json.load(open(os.path.join(ROOT, "vst", "params.json")))
ZP = ZP["params"] if isinstance(ZP, dict) else ZP
BY = {q["key"]: dict(q) for q in ZP}
# 4.0 rebuild: a fresh list, Z-Stomp's own order -- the plugin-wide controls, then units 1-4 (no case colours)
KEYS = [q["key"] for q in ZP if not re.match(r"s[5-8]_", q["key"]) and not re.match(r"s\d_case$", q["key"])]
P = []
for k in KEYS:
    q = dict(BY[k]) if k in BY else dict(key=k, name=k, type="readout", display="string")
    q.pop("legacy", None)
    if re.match(r"s\d_pn\d$", k): q["name"] = "Unit %s Knob %s Name" % (k[1], k[-1])
    m = re.match(r"s(\d)_", k)
    if m: q["name"] = q["name"].replace("FX%s " % m.group(1), "Unit %s " % m.group(1))
    if re.match(r"s\d_sel$", k): q.update(name="Unit %s Effect" % m.group(1), default=0)
    if re.match(r"s\d_on$", k): q.update(name="Unit %s On" % m.group(1), default=1)
    if re.match(r"s\d_tg$", k): q["default"] = 0
    if re.match(r"s\d_tf$", k): q.update(default=0, legacy=True)   # (the engine sets it -- the title picture; host_test must not step it)
    if k == "master": q["name"] = "Output"
    if k == "patch": q.update(name="Patch", default=0)
    P.append(q)
json.dump({"name": "Z-Rack", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

# ---------------------------------------------------------------- vst.json
Z = json.load(open(os.path.join(ROOT, "vst", "vst.json")))
Z.update(name="Z-Rack", uid="ZFxM", version=VERSION, so="z_rack.so", programs={"param": "patch"}, tile="art/tile.png")   # 4.0: Z-FX is Z-Rack
Z["defines"] = dict(Z["defines"], MODULE_SUBDIR='"ZRackData"')
Z["build"] = dict(Z["build"], root="../..", cflags=Z["build"]["cflags"] + ["-DZFX", "-DNSLOT=4"])
json.dump(Z, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

# ---------------------------------------------------------------- art
def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ZART, name)); return "art/" + name

# RACK (4.0 beta 4): the banner on top as on Z-Stomp (status, save, patch arrows, all-FX switch), then four units side by
# side. Each unit: its name, LED and bypass in a head row (as on Z-Stomp), a screen (type icon and numbers, the title
# picture, the loaded IR, knobs 1-3's names and values), knobs 1-3, knobs 4-6 under small screens that name them.
BX = [8 + k * 318 for k in range(4)]; BW = 310        # the units
BT, BB = 62, 622
HDR = 82                                             # the head row
SCR = (10, 102, 300, 342)                             # the screen, unit-relative x (absolute y)
ART_Y = 128                                          # the title picture's top (256 x 134)
KX3 = [56, 155, 254]                                 # the knob columns, unit-relative
KA_Y, MINI_Y, KB_Y = 390, 474, 552                    # knobs 1-3; the small screens; knobs 4-6
FACE = (40, 43, 49)

def rack_bg():
    img = U.family_board()
    U.top_bar(img, "Z-RACK", "RACK", lcd_box=(270, 11, 820, 47))
    for k, x0 in enumerate(BX):
        FL.card(img, (x0, BT, x0 + BW, BB), r=8, fill=FACE, lift=3)
        d = ImageDraw.Draw(img)
        d.rectangle((s(x0 + 6), s(BT), s(x0 + BW - 6), s(BT + 1)), fill=(64, 69, 77))         # the top edge's light
        FL.text(img, (x0 + 18, HDR), "UNIT %d" % (k + 1), "Bold", 18, FL.TXT, "lm", spacing=1.0)
        x, y0_, x1_, y1_ = SCR
        FL.screen(img, (x0 + x, y0_, x0 + x1_, y1_), r=8)
        for j in range(3):
            cx = x0 + KX3[j]
            FL.screen(img, (cx - 46, MINI_Y - 26, cx + 46, MINI_Y + 26), r=6)                # the small screens (MPC X style)
    return save(img, "bg_rack.png", (W, H))

def tile():
    Wt, Ht = 540, 220
    img = Image.new("RGB", (Wt, Ht), FL.BG); d = ImageDraw.Draw(img)
    for k in range(4):                     # four little blades
        x = 22 + k * 52
        d.rounded_rectangle((x, 30, x + 46, 190), 5, fill=FACE)
        d.rounded_rectangle((x + 5, 40, x + 41, 74), 3, fill=FL.SCREEN)
        d.rectangle((x + 10, 47, x + 36, 67), outline=FL.ACC, width=2)
        for ky in (96, 128, 160):
            for kx in (x + 12, x + 34): d.ellipse((kx - 6, ky - 6, kx + 6, ky + 6), fill=FL.WELL)
    d.text((250, 96), "Z-RACK", font=ImageFont.truetype(U.GF + "Poppins-Bold.ttf", 50), fill=FL.TXT, anchor="lm")
    d.text((252, 142), "R E C O R D I N G   F X", font=ImageFont.truetype(U.GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
    img.resize((270, 110), Image.LANCZOS).save(os.path.join(ZART, "tile.png"))

# ---------------------------------------------------------------- layout
src = open(os.path.join(ROOT, "vst", "layout.conf")).read().splitlines()
unit = [l for l in open(os.path.join(ROOT, "vst", "build", "unit_rack.conf")).read().splitlines() if l.strip()]   # gen_ui writes the UNIT pages
bgr = rack_bg(); tile()
byp = FL.button(100, 34, "BYPASS", "fx_byp", 13)                 # Z-Stomp's head-row bypass
savb = FL.button(120, 40, "SAVE", "save", 14)
parr = {"l": FL.button(54, 40, "<", "pl"), "r": FL.button(54, 40, ">", "pr")}
allsw = FL.switch(150, 40, ("BYPASS", "ON"), "pedal")
first_tab = next(i for i, x in enumerate(src) if x.startswith("[tab "))
L = ["# Generated by tools/gen_zfx.py -- edit that, not this."] + [l for l in src[1:first_tab] if l.strip() and not l.startswith("qlinks_track")]
# RACK
L += ["", "[tab RACK]", "art file=%s fit=stretch" % bgr]
L += ['readout cx=545 cy=%d w=530 h=26 label="" key=status box=0 tsize=19 tcolor=7fb3d6 tweight=600 talign=left' % Y(29)]
L += ['button cx=880 cy=%d w=120 h=40 label="" key=save img=%s img_on=%s' % (Y(30), savb["off"], savb["on"])]
L += ['button cx=978 cy=%d w=54 h=40 label="" key=patch_prev img=%s img_on=%s' % (Y(30), parr["l"]["off"], parr["l"]["on"])]
L += ['button cx=1038 cy=%d w=54 h=40 label="" key=patch_next img=%s img_on=%s' % (Y(30), parr["r"]["off"], parr["r"]["on"])]
L += ['toggle cx=1170 cy=%d label="" key=pedal img=%s img_on=%s w=150 h=40 ns=0 bw=150' % (Y(29), allsw["off"], allsw["on"])]
titles = sorted(set(re.findall(r"strip=(art/titles_\d+\.png) frames=(\d+) when=s1_tg:(G\d+)", "\n".join(src))), key=lambda t: t[2])
for k, x0 in enumerate(BX):
    n = k + 1; cx = x0 + BW // 2
    L += ['meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=art/leds.png frames=2' % (x0 + BW - 128, Y(HDR), n)]
    L += ['button cx=%d cy=%d w=100 h=34 label="" key=s%d_fsw img=%s img_on=%s' % (x0 + BW - 62, Y(HDR), n, byp["off"], byp["on"])]
    L += ['meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=art/icons24.png frames=14' % (x0 + 30, Y(SCR[1] + 15), n)]
    L += ['readout cx=%d cy=%d w=80 h=24 label="" key=s%d_tnum box=0 tsize=20 tcolor=7fb3d6 tweight=700 talign=left' % (x0 + 86, Y(SCR[1] + 15), n)]
    L += ['readout cx=%d cy=%d w=110 h=24 label="" key=s%d_num box=0 tsize=20 tcolor=ffffff tweight=700 talign=right' % (x0 + SCR[2] - 66, Y(SCR[1] + 15), n)]
    L += ['readout cx=%d cy=%d w=276 h=20 label="" key=s%d_ir box=0 tsize=16 tcolor=8ef0ff tweight=700' % (cx, Y(ART_Y + 146), n)]   # the loaded IR
    for f, fr, g in titles:
        L += ['meter cx=%d cy=%d w=256 h=134 key=s%d_tf strip=%s frames=%s when=s%d_tg:%s' % (cx, Y(ART_Y + 67), n, f, fr, n, g)]
    L += ['knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=art/clear_knob16.png frames=64 ns=0 vs=0 bw=270' % (cx, Y(ART_Y + 67), n)]
    for j in range(3):   # knobs 1-3: named and valued on the top screen, as on Z-Stomp's pedals
        L += ['readout cx=%d cy=%d w=94 h=22 label="" key=s%d_n%d box=0 tsize=18 tcolor=7fb3d6 tweight=700' % (x0 + KX3[j], Y(ART_Y + 170), n, j + 1)]
        L += ['readout cx=%d cy=%d w=96 h=30 label="" key=s%d_v%d box=0 tsize=26 tcolor=eefaff tweight=700' % (x0 + KX3[j], Y(ART_Y + 197), n, j + 1)]
        L += ['knob cx=%d cy=%d r=30 label="" key=s%d_p%d strip=art/knob_strip.png frames=64 ns=0 vs=0 bw=96' % (x0 + KX3[j], Y(KA_Y), n, j + 1)]
    for j in range(3):   # knobs 4-6 under their small screens
        L += ['readout cx=%d cy=%d w=88 h=20 label="" key=s%d_pn%d box=0 tsize=17 tcolor=7fb3d6 tweight=700' % (x0 + KX3[j], Y(MINI_Y - 11), n, j + 4)]
        L += ['readout cx=%d cy=%d w=88 h=24 label="" key=s%d_p%d box=0 tsize=21 tcolor=eefaff tweight=700' % (x0 + KX3[j], Y(MINI_Y + 11), n, j + 4)]
        L += ['knob cx=%d cy=%d r=30 label="" key=s%d_p%d strip=art/knob_strip.png frames=64 ns=0 vs=0 bw=84' % (x0 + KX3[j], Y(KB_Y), n, j + 4)]
L += ['qlinks "RACK" = ' + ",".join("s%d_sel,s%d_p1,s%d_p2,s%d_p3" % (n, n, n, n) for n in range(1, 5))]
# UNIT 1..4 (gen_ui's unit page, the same as Z-Stomp's EFFECTS page)
L += ["", "[tab EDIT]"] + unit
used = set(re.findall(r'(?:strip|img|img_on|file)=(art/[^\s]+)', "\n".join(L)))
for f in sorted(used):                     # Z Stomp's built art that the pages use (Z-FX's own is drawn above)
    if os.path.exists(os.path.join(ROOT, "vst", f)): shutil.copy(os.path.join(ROOT, "vst", f), os.path.join(ZV, f))
for f in os.listdir(ZART):                 # drop art no page uses any more (1.0's)
    if "art/" + f not in used and f != "tile.png": os.remove(os.path.join(ZART, f))
open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
rects = {"RACK": ["%d %d %d %d" % (x0 - 2, BT - 2, BW + 4, BB - BT + 4) for x0 in BX]}      # one per unit
for n in range(1, 5): rects["UNIT %d" % n] = U.UNIT_RECTS
json.dump(rects, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
print("zfx: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))
