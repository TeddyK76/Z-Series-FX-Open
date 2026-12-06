#!/usr/bin/env python3
"""gen_quad.py -- Z-Quad 1.0: four effect slots with every Z-Stomp module and nothing else (no presets, no patch files).
QUAD: the four slots as Z-Rack's front page (each laid out like a Z-Stomp pedal: screen, three knobs, LED, bypass).
EFFECTS: one editor per slot (Z-Stomp's EFFECTS page: the screen and description, nine knobs, the IR, bypass, output),
a sub-page per slot. Engine: src/quad.c.

Run after gen_ui.py (it reuses Z-Stomp's built art): writes quad/vst/{vst.json, params.json, layout.conf, art/}."""
import json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import art_lib as A
import flat as FL
from PIL import Image, ImageDraw, ImageFont
import gen_ui as U

ROOT = os.path.dirname(HERE)
ZV = os.path.join(ROOT, "quad", "vst"); ZART = os.path.join(ZV, "art")
os.makedirs(ZART, exist_ok=True)
S, W, H, YOFF = A.S, A.W, A.H, A.YOFF
VERSION = 1001
def s(v): return int(round(v * S))
def Y(v): return v + YOFF

# ---------------------------------------------------------------- params: a fresh list (append-only from 1.0: quad/vst/params.lock)
ZP = json.load(open(os.path.join(ROOT, "vst", "params.json")))
ZP = ZP["params"] if isinstance(ZP, dict) else ZP
BY = {q["key"]: dict(q) for q in ZP}
KEYS = ["master", "pedal", "rescan", "status"]
for n in range(1, 5):
    KEYS += ["s%d_%s" % (n, k) for k in ["sel", "on", "fsw", "led", "cat", "tg", "tf"] + ["p%d" % j for j in range(1, 10)] +
             ["pn%d" % j for j in range(1, 10)] + ["name", "info", "tnum", "num", "ir", "e1", "e2", "e3", "e4"]]
P = []
for k in KEYS:
    q = dict(BY[k])
    q.pop("legacy", None)
    m = re.match(r"s(\d)_", k)
    if m: q["name"] = q["name"].replace("FX%s " % m.group(1), "Slot %s " % m.group(1))
    if re.match(r"s\d_pn\d$", k): q["name"] = "Slot %s Knob %s Name" % (k[1], k[-1])
    if re.match(r"s\d_sel$", k): q.update(name="Slot %s Effect" % m.group(1), default=0)
    if re.match(r"s\d_on$", k): q.update(name="Slot %s On" % m.group(1), default=1)
    if re.match(r"s\d_tg$", k): q["default"] = 0
    if re.match(r"s\d_tf$", k): q.update(default=0, legacy=True)   # (the engine sets it -- the title picture)
    if k == "master": q["name"] = "Output"
    if k == "pedal": q["name"] = "All Slots"
    P.append(q)
json.dump({"name": "Z-Quad", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

# ---------------------------------------------------------------- vst.json
Z = json.load(open(os.path.join(ROOT, "vst", "vst.json")))
Z.pop("programs", None)
Z.update(name="Z-Quad", uid="ZQud", version=VERSION, so="z_quad.so", tile="art/tile.png")
Z["defines"] = dict(Z["defines"], MODULE_SUBDIR='"ZQuadData"', RESTART_GUARD='"_sel,_on"', HOST_TRACE=1)
Z["build"] = dict(Z["build"], root="../..", sources=["src/quad.c", "src/fx.c", "src/ir.c", "src/json.c", "src/nam.c", "src/u_chroma.c",
                                                     "src/u_terra.c", "src/ext/chroma.c", "src/ext/terra.c"])
json.dump(Z, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

FACE = (40, 43, 49)
# ---------------------------------------------------------------- art
def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ZART, name)); return "art/" + name

# RACK (4.0 beta 4): the banner on top as on Z-Stomp (status, save, patch arrows, all-FX switch), then four units side by
# side. Each unit: its name, LED and bypass in a head row (as on Z-Stomp), a screen (type icon and numbers, the title
# picture, the loaded IR, knobs 1-3's names and values), knobs 1-3, knobs 4-6 under small screens that name them.
# 4.1.1: the units stand where Z-Stomp's pedals stand, laid out like them: the screen, three knobs, the LED, the bypass
BX = list(U.PX); BW = U.PW                           # the units (Z-Stomp's pedal columns)
BT, BB = U.PY0, U.PY1
HDR = BT + 16                                        # the head row: UNIT n
SCR = (U.LCD[0], BT + U.LCD[1], U.LCD[2], BT + U.LCD[3])   # the screen: Z-Stomp's (unit-relative x, absolute y)
ART_Y = BT + U.ART_Y                                 # the title picture's top (256 x 134)
KX3 = list(U.COLS)                                   # the knob columns, unit-relative
KA_Y = BT + U.KNOB_Y                                 # knobs 1-3
LED_Y, BYP_Y = BT + U.LED_Y, BT + U.FSW_Y              # the LED and the bypass button, where Z-Stomp has them

def rack_bg():
    img = U.family_board()
    U.top_bar(img, "Z-QUAD", "4 SLOT FX", lcd_box=None)   # Z-Stomp's header: the name and the ON switch
    for k, x0 in enumerate(BX):
        FL.card(img, (x0, BT, x0 + BW, BB), r=8, fill=FACE, lift=3)
        d = ImageDraw.Draw(img)
        d.rectangle((s(x0 + 6), s(BT), s(x0 + BW - 6), s(BT + 1)), fill=(64, 69, 77))         # the top edge's light
        FL.text(img, (x0 + BW - 22, HDR), "SLOT %d" % (k + 1), "Bold", 18, FL.TXT, "rm", spacing=1.0)   # where a pedal has FX n
        x, y0_, x1_, y1_ = SCR
        FL.screen(img, (x0 + x, y0_, x0 + x1_, y1_), r=10)
        U.lcd_rule(img, x0 + x + 8, BT + U.LCD_RULE, x0 + x1_ - 8)
    return save(img, "bg_quad.png", (W, H))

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
    d.text((250, 96), "Z-QUAD", font=ImageFont.truetype(U.GF + "Poppins-Bold.ttf", 50), fill=FL.TXT, anchor="lm")
    d.text((252, 142), "4   S L O T   F X", font=ImageFont.truetype(U.GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
    img.resize((270, 110), Image.LANCZOS).save(os.path.join(ZART, "tile.png"))

# ---------------------------------------------------------------- layout
src = open(os.path.join(ROOT, "vst", "layout.conf")).read().splitlines()
unit = [l for l in open(os.path.join(ROOT, "vst", "build", "unit_quad.conf")).read().splitlines() if l.strip()]   # gen_ui writes the SLOT pages
bgr = rack_bg(); tile()
byp = FL.button(160, 64, "BYPASS", "rk_byp", 17)                 # 4.1.1: where Z-Stomp's footswitch is
allsw = FL.switch(150, 40, ("BYPASS", "ON"), "pedal")
first_tab = next(i for i, x in enumerate(src) if x.startswith("[tab "))
L = ["# Generated by tools/gen_quad.py -- edit that, not this."] + [l for l in src[1:first_tab] if l.strip() and not l.startswith("qlinks_track")]
# RACK
L += ["", "[tab QUAD]", "art file=%s fit=stretch" % bgr]
L += ['toggle cx=1170 cy=%d label="" key=pedal img=%s img_on=%s w=150 h=40 ns=0 bw=150' % (Y(29), allsw["off"], allsw["on"])]
titles = sorted(set(re.findall(r"strip=(art/titles_\d+\.png) frames=(\d+) when=s1_tg:(G\d+)", "\n".join(src))), key=lambda t: t[2])
for k, x0 in enumerate(BX):   # 4.1.1: Z-Stomp's pedal layout -- screen, three knobs, LED, bypass
    n = k + 1; cx = x0 + BW // 2
    gx0, gy0, gx1 = x0 + SCR[0], SCR[1], x0 + SCR[2]
    L += ['meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=art/icons24.png frames=14' % (gx0 + 18, Y(gy0 + 16), n)]
    L += ['readout cx=%d cy=%d w=68 h=24 label="" key=s%d_tnum box=0 tsize=18 tcolor=7fb3d6 tweight=700 talign=left' % (gx0 + 68, Y(gy0 + 15), n)]
    L += ['readout cx=%d cy=%d w=110 h=24 label="" key=s%d_num box=0 tsize=18 tcolor=ffffff tweight=700 talign=right' % (gx1 - 66, Y(gy0 + 15), n)]   # 4.1.2: top right of the screen, as before
    for f, fr, g in titles:
        L += ['meter cx=%d cy=%d w=256 h=134 key=s%d_tf strip=%s frames=%s when=s%d_tg:%s' % (cx, Y(ART_Y + 67), n, f, fr, n, g)]
    L += ['knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=art/clear_knob16.png frames=64 ns=0 vs=0 bw=256' % (cx, Y(ART_Y + 67), n)]
    for j in range(3):   # knobs 1-3, named and valued on the screen
        L += ['readout cx=%d cy=%d w=86 h=24 label="" key=s%d_pn%d box=0 tsize=19 tcolor=7fb3d6 tweight=700' % (x0 + KX3[j], Y(BT + U.ROW_N), n, j + 1)]
        L += ['readout cx=%d cy=%d w=88 h=32 label="" key=s%d_p%d box=0 tsize=30 tcolor=eefaff tweight=700' % (x0 + KX3[j], Y(BT + U.ROW_V), n, j + 1)]
        L += ['knob cx=%d cy=%d r=%d label="" key=s%d_p%d strip=art/knob_strip.png frames=64 ns=0 vs=0 bw=84' % (x0 + KX3[j], Y(KA_Y), U.KR, n, j + 1)]
    L += ['meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=art/leds.png frames=2' % (x0 + U.LED_X, Y(LED_Y), n)]
    L += ['button cx=%d cy=%d w=160 h=64 label="" key=s%d_fsw img=%s img_on=%s' % (x0 + U.LED_X, Y(BYP_Y), n, byp["off"], byp["on"])]
L += ['qlinks "QUAD" = ' + ",".join("s%d_sel,s%d_p1,s%d_p2,s%d_p3" % (n, n, n, n) for n in range(1, 5))]
# SLOT 1..4: gen_ui's unit page (Z-Stomp's EFFECTS page) without SAVE
L += ["", "[tab EFFECTS]"] + unit
used = set(re.findall(r'(?:strip|img|img_on|file)=(art/[^\s]+)', "\n".join(L)))
for f in sorted(used):                     # Z-Stomp's built art the pages use (Z-Quad's own is drawn above)
    if os.path.exists(os.path.join(ROOT, "vst", f)): shutil.copy(os.path.join(ROOT, "vst", f), os.path.join(ZV, f))
for f in os.listdir(ZART):                 # drop art no page uses
    if "art/" + f not in used and f != "tile.png": os.remove(os.path.join(ZART, f))
open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
rects = {"QUAD": ["%d %d %d %d" % (x0 - 2, BT - 2, BW + 4, BB - BT + 4) for x0 in BX]}      # one per slot
for n in range(1, 5): rects["SLOT %d" % n] = U.UNIT_RECTS
json.dump(rects, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
print("quad: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))
