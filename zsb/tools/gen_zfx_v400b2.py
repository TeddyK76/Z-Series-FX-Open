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
VERSION = 4000
CATS = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK"]
def s(v): return int(round(v * S))
def Y(v): return v + YOFF

# ---------------------------------------------------------------- params: Z Stomp's, pedal 1 only, its own order
ZP = json.load(open(os.path.join(ROOT, "vst", "params.json")))
ZP = ZP["params"] if isinstance(ZP, dict) else ZP
BY = {q["key"]: dict(q) for q in ZP}
KEYS = (["master", "s1_sel", "s1_on"] + ["s1_p%d" % j for j in range(1, 10)] + ["ir_file", "rescan", "s1_tg", "s1_tf", "s1_cat",
        "status", "s1_num", "s1_tnum", "s1_info", "s1_e1", "s1_e2", "s1_e3"])            # 1.0's, in 1.0's order
KEYS += ["s1_k1", "s1_k2", "s1_k3", "s1_n1", "s1_n2", "s1_n3", "s1_v1", "s1_v2", "s1_v3", "s1_page", "s1_pg", "s1_fsw", "s1_led"]
for n in (2, 3, 4):                                                                          # 2.0: units 2..4 (appended)
    KEYS += ["s%d_%s" % (n, k) for k in ["sel", "on"] + ["p%d" % j for j in range(1, 10)] + ["tg", "tf", "cat", "num", "tnum", "info",
             "e1", "e2", "e3", "k1", "k2", "k3", "n1", "n2", "n3", "v1", "v2", "v3", "page", "pg", "fsw", "led"]]
KEYS += ["patch"]
for n in (1, 2, 3, 4):                                                                       # 4.0 (appended): the blades' screens, save
    KEYS += ["s%d_pn%d" % (n, j) for j in (4, 5, 6)]
KEYS += ["save"]
KEYS += ["s%d_e4" % n for n in (1, 2, 3, 4)]   # 4.0 beta 2: a fourth description line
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

# RACK (4.0): four server-blade units side by side. Each blade: its name and LED, a screen (type icon and numbers, the
# title picture), knobs 1-3 with their names and values under them, knobs 4-6 under small screens that name them and
# show their values (as on MPC X), and the bypass button.
BX = [8 + k * 318 for k in range(4)]; BW = 310        # the blades
BT, BB = 6, 622
SCR = (10, 40, 300, 290)                              # the screen, blade-relative
ART_Y = 74                                           # the title picture's top (256 x 134)
KX3 = [56, 155, 254]                                 # the knob columns, blade-relative
KA_Y, MINI_Y, KB_Y = 330, 410, 482                    # knobs 1-3; the small screens; knobs 4-6
BYP_Y = 578
FACE, EARC, RAIL = (40, 43, 49), (48, 52, 58), (26, 28, 32)

def screw(d, cx, cy):
    d.ellipse((s(cx - 7), s(cy - 7), s(cx + 7), s(cy + 7)), fill=(22, 24, 27))
    d.ellipse((s(cx - 5.5), s(cy - 5.5), s(cx + 5.5), s(cy + 5.5)), fill=(92, 98, 106))
    d.line((s(cx - 3.5), s(cy), s(cx + 3.5), s(cy)), fill=(30, 32, 36), width=s(1.6))

def rack_bg():
    img = Image.new("RGB", (s(W), s(H)), FL.BG); d = ImageDraw.Draw(img)
    for k, x0 in enumerate(BX):
        FL.card(img, (x0, BT, x0 + BW, BB), r=8, fill=FACE, lift=3)
        d = ImageDraw.Draw(img)
        d.rectangle((s(x0 + 6), s(BT), s(x0 + BW - 6), s(BT + 1)), fill=(64, 69, 77))         # the top edge's light
        for sx in (x0 + 16, x0 + BW - 16): screw(d, sx, BT + 16); screw(d, sx, BB - 16)
        for y in range(BB - 52, BB - 24, 6):                                                   # the vent slots
            d.rounded_rectangle((s(x0 + 34), s(y), s(x0 + 92), s(y + 3)), s(1.5), fill=(28, 30, 34))
            d.rounded_rectangle((s(x0 + BW - 92), s(y), s(x0 + BW - 34), s(y + 3)), s(1.5), fill=(28, 30, 34))
        FL.text(img, (x0 + 32, BT + 17), "UNIT %d" % (k + 1), "Bold", 14.5, FL.TXT2, "lm", spacing=1.2)
        x, y0_, x1_, y1_ = SCR
        FL.screen(img, (x0 + x, y0_, x0 + x1_, y1_), r=8)
        for j in range(3):
            cx = x0 + KX3[j]
            FL.screen(img, (cx - 46, MINI_Y - 26, cx + 46, MINI_Y + 26), r=6)                # the small screens (MPC X style)
    return save(img, "bg_rack.png", (W, H))

LEFT, MID, RIGHT = (16, 16, 444, 612), (448, 16, 1012, 612), (1028, 16, 1264, 612)
IRP = dict(label=456, knob=456, name=516, note=574)   # the CabIR effect's own Cab knob picks the IR; this panel names it
def unit_bg():
    img = Image.new("RGB", (s(W), s(H)), FL.BG)
    for box in (LEFT, MID, RIGHT): FL.card(img, box, r=16, fill=FL.SURF, lift=3)
    U.lcd_window(img, U.EG, r=10)
    U.lcd_rule(img, U.EG[0] + 10, U.E_ART[1] + U.ART_H + 6, U.EG[2] - 10)
    FL.text(img, (230, 424), "DRAG THE PICTURE TO CHANGE THE EFFECT", "Medium", 12.5, FL.TXT2, spacing=0.6)
    cx = (RIGHT[0] + RIGHT[2]) // 2
    FL.text(img, (cx, 152), "UNIT", "Bold", 13.5, FL.TXT2, spacing=1.0)
    FL.text(img, (cx, 238), "OUTPUT", "Bold", 13.5, FL.TXT2, spacing=1.0)
    FL.rule(img, RIGHT[0] + 18, 398, RIGHT[2] - 18, col=FL.LINE)
    FL.text(img, (cx, 422), "Q-LINKS", "Bold", 13.5, FL.TXT2, spacing=1.0)
    for j, t in enumerate(("1     EFFECT", "2-10  KNOBS 1-9", "11    CAB IR", "12    OUTPUT")):
        FL.text(img, (RIGHT[0] + 34, 452 + j * 26), t, "Medium", 14, FL.TXT2, "lm", spacing=0.4)
    FL.text(img, (cx, 554), "PRESETS: FACTORY + YOUR CHAINS", "Medium", 12, FL.TXT2, spacing=0.3)
    return save(img, "bg_unit.png", (W, H))

def unit_plates():
    """the right column's head on each UNIT page: "Z-RACK / UNIT n", lit while the unit is on (2 frames on s<n>_on)"""
    out = []
    for n in range(1, 5):
        fw, fh = 220, 96
        st = Image.new("RGBA", (fw, fh * 2), (0, 0, 0, 0))
        for f, on in enumerate((False, True)):
            im = Image.new("RGBA", (s(fw), s(fh)), (0, 0, 0, 0))
            FL.text(im, (fw / 2, 28), "Z-RACK", "Bold", 30, FL.TXT)
            FL.text(im, (fw / 2, 70), "UNIT %d" % n, "Bold", 18, FL.ACC if on else FL.TXT2, spacing=2.0)
            st.paste(im.resize((fw, fh), Image.LANCZOS), (0, f * fh))
        st.save(os.path.join(ZART, "unit_plate%d.png" % n), optimize=True); out.append("art/unit_plate%d.png" % n)
    return out

def ir_panel():
    """the cab IR panel's backdrop: a 12-frame strip on the category (only the CAB frame is drawn), so it shows only with
    the CabIR effect"""
    x0, y0, x1, y1 = 24, 436, 436, 606
    fw, fh = x1 - x0, y1 - y0
    frames = []
    for c in range(len(CATS)):
        im = Image.new("RGBA", (s(fw), s(fh)), (0, 0, 0, 0))
        if CATS[c] == "CAB":
            FL.text(im, (16, IRP["label"] - y0), "CAB IR", "Bold", 13.5, FL.TXT2, "lm", spacing=1.0)
            FL.text(im, (16, IRP["note"] - y0), "IRS: ZRACKDATA/IR  ·  RESCAN AFTER ADDING FILES", "Medium", 12, FL.TXT2, "lm", spacing=0.4)
            FL.screen(im, (10, IRP["name"] - 26 - y0, fw - 10, IRP["name"] + 26 - y0), r=8)
        frames.append(im.resize((fw, fh), Image.LANCZOS))
    st = Image.new("RGBA", (fw, fh * len(frames)), (0, 0, 0, 0))
    for i, f in enumerate(frames): st.paste(f, (0, i * fh))
    st.save(os.path.join(ZART, "ir_panel.png"), optimize=True)
    return "art/ir_panel.png", (x0 + x1) // 2, (y0 + y1) // 2, fw, fh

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
edit, on = [], False
for line in src:          # Z Stomp's PEDAL pages -> UNIT pages, without the case badge, lock and footswitch row
    if line.startswith("[tab "): on = line == "[tab EDIT]"; continue
    if not on or not line.strip() or line.startswith("art ") or line.startswith("qlinks"): continue
    if re.search(r"key=s\d_(case|lock|fsw|led)\b", line) or "key=status" in line: continue
    edit.append(re.sub(r'banks="PEDAL (\d)"', r'banks="UNIT \1"', line))
bgr, bgu = rack_bg(), unit_bg(); plates = unit_plates(); irs, icx, icy, iw, ih = ir_panel(); tile()
byp = FL.button(140, 48, "BYPASS", "byp", 13)
sv = FL.button(160, 44, "SAVE CHAIN", "zr_save", 13)
first_tab = next(i for i, x in enumerate(src) if x.startswith("[tab "))
L = ["# Generated by tools/gen_zfx.py -- edit that, not this."] + [l for l in src[1:first_tab] if l.strip() and not l.startswith("qlinks_track")]
# RACK
L += ["", "[tab RACK]", "art file=%s fit=stretch" % bgr]
titles = sorted(set(re.findall(r"strip=(art/titles_\d+\.png) frames=(\d+) when=s1_tg:(G\d+)", "\n".join(src))), key=lambda t: t[2])
for k, x0 in enumerate(BX):
    n = k + 1; cx = x0 + BW // 2
    L += ['meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=art/leds.png frames=2' % (x0 + BW - 44, Y(BT + 17), n)]
    L += ['meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=art/icons24.png frames=14' % (x0 + 30, Y(SCR[1] + 22), n)]
    L += ['readout cx=%d cy=%d w=80 h=24 label="" key=s%d_tnum box=0 tsize=20 tcolor=7fb3d6 tweight=700 talign=left' % (x0 + 86, Y(SCR[1] + 22), n)]
    L += ['readout cx=%d cy=%d w=110 h=24 label="" key=s%d_num box=0 tsize=20 tcolor=ffffff tweight=700 talign=right' % (x0 + SCR[2] - 66, Y(SCR[1] + 22), n)]
    for f, fr, g in titles:
        L += ['meter cx=%d cy=%d w=256 h=134 key=s%d_tf strip=%s frames=%s when=s%d_tg:%s' % (cx, Y(ART_Y + 67), n, f, fr, n, g)]
    L += ['knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=art/clear_knob16.png frames=64 ns=0 vs=0 bw=270' % (cx, Y(ART_Y + 67), n)]
    for j in range(3):   # knobs 1-3: named and valued on the top screen, as on Z-Stomp's pedals
        L += ['readout cx=%d cy=%d w=94 h=22 label="" key=s%d_n%d box=0 tsize=18 tcolor=7fb3d6 tweight=700' % (x0 + KX3[j], Y(ART_Y + 156), n, j + 1)]
        L += ['readout cx=%d cy=%d w=96 h=30 label="" key=s%d_v%d box=0 tsize=26 tcolor=eefaff tweight=700' % (x0 + KX3[j], Y(ART_Y + 184), n, j + 1)]
        L += ['knob cx=%d cy=%d r=30 label="" key=s%d_p%d strip=art/knob_strip.png frames=64 ns=0 vs=0 bw=96' % (x0 + KX3[j], Y(KA_Y), n, j + 1)]
    for j in range(3):   # knobs 4-6 under their small screens
        L += ['readout cx=%d cy=%d w=88 h=20 label="" key=s%d_pn%d box=0 tsize=17 tcolor=7fb3d6 tweight=700' % (x0 + KX3[j], Y(MINI_Y - 11), n, j + 4)]
        L += ['readout cx=%d cy=%d w=88 h=24 label="" key=s%d_p%d box=0 tsize=21 tcolor=eefaff tweight=700' % (x0 + KX3[j], Y(MINI_Y + 11), n, j + 4)]
        L += ['knob cx=%d cy=%d r=30 label="" key=s%d_p%d strip=art/knob_strip.png frames=64 ns=0 vs=0 bw=84' % (x0 + KX3[j], Y(KB_Y), n, j + 4)]
    L += ['button cx=%d cy=%d w=140 h=48 label="" key=s%d_fsw img=%s img_on=%s' % (cx, Y(BYP_Y - 30), n, byp["off"], byp["on"])]
L += ['qlinks "RACK" = ' + ",".join("s%d_sel,s%d_p1,s%d_p2,s%d_p3" % (n, n, n, n) for n in range(1, 5))]
# UNIT 1..4
L += ["", "[tab EDIT]", "art file=%s fit=stretch" % bgu]
L += edit
cx = (RIGHT[0] + RIGHT[2]) // 2
for n in range(1, 5):
    b = 'banks="UNIT %d"' % n
    L += ['meter cx=%d cy=%d w=220 h=96 key=s%d_on strip=%s frames=2 %s' % (cx, Y(78), n, plates[n - 1], b)]
    L += ['meter cx=%d cy=%d w=%d h=%d key=s%d_cat strip=%s frames=%d %s' % (icx, Y(icy), iw, ih, n, irs, len(CATS), b)]
    L += ['readout cx=230 cy=%d w=376 h=20 label="" key=status box=0 tsize=18 tcolor=7fb3d6 talign=left %s' % (Y(U.EG[3] - 12), b)]
    L += ['toggle cx=%d cy=%d label="" key=s%d_on img=art/pedal_off.png img_on=art/pedal_on.png w=150 h=40 ns=0 bw=150 %s' % (cx, Y(190), n, b)]
    L += ['knob cx=%d cy=%d r=40 label="" key=master strip=art/knob_big_strip.png frames=64 ns=0 vs=24 bw=150 ink=e8eaed ink_dim=969ca3 %s' % (cx, Y(306), b)]
    L += ['button cx=370 cy=%d w=120 h=40 label="" key=rescan img=art/rescan_off.png img_on=art/rescan_on.png when=s%d_cat:CAB %s' % (Y(IRP["knob"]), n, b)]
    L += ['readout cx=230 cy=%d w=384 h=30 label="" key=ir_file box=0 tsize=21 tcolor=eefaff tweight=700 talign=left when=s%d_cat:CAB %s' % (Y(IRP["name"]), n, b)]
    L += ['button cx=%d cy=%d w=160 h=44 label="" key=save img=%s img_on=%s %s' % (cx, Y(590), sv["off"], sv["on"], b)]   # 4.0: save the chain (User/)
    L += ['qlinks "UNIT %d" = s%d_sel,%s,ir_file,master' % (n, n, ",".join("s%d_p%d" % (n, j) for j in range(1, 10)))]
used = set(re.findall(r'(?:strip|img|img_on|file)=(art/[^\s]+)', "\n".join(L)))
for f in sorted(used):                     # Z Stomp's built art that the pages use (Z-FX's own is drawn above)
    if os.path.exists(os.path.join(ROOT, "vst", f)): shutil.copy(os.path.join(ROOT, "vst", f), os.path.join(ZV, f))
for f in os.listdir(ZART):                 # drop art no page uses any more (1.0's)
    if "art/" + f not in used and f != "tile.png": os.remove(os.path.join(ZART, f))
open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
rects = {"RACK": ["%d %d %d %d" % (x0 - 2, BT - 2, BW + 4, BB - BT + 4) for x0 in BX]}      # one per blade
for n in range(1, 5):
    rects["UNIT %d" % n] = ["16 14 996 600", "18 %d 424 %d" % (IRP["label"] - 20, 604 - (IRP["label"] - 20)), "%d 14 %d 598" % (RIGHT[0] + 2, RIGHT[2] - RIGHT[0] - 4)]
json.dump(rects, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
print("zfx: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))
