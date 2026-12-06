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
VERSION = 2000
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
P = []
for k in KEYS:
    q = dict(BY[k]); q.pop("legacy", None)
    m = re.match(r"s(\d)_", k)
    if m: q["name"] = q["name"].replace("FX%s " % m.group(1), "Unit %s " % m.group(1))
    if re.match(r"s\d_sel$", k): q.update(name="Unit %s Effect" % m.group(1), default=0)
    if re.match(r"s\d_on$", k): q.update(name="Unit %s On" % m.group(1), default=1)
    if re.match(r"s\d_tg$", k): q["default"] = 0
    if re.match(r"s\d_tf$", k): q.update(default=0, legacy=True)   # (the engine sets it -- the title picture; host_test must not step it)
    if k == "master": q["name"] = "Output"
    if k == "patch": q.update(name="Patch", default=0)
    P.append(q)
json.dump({"name": "Z-FX", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

# ---------------------------------------------------------------- vst.json
Z = json.load(open(os.path.join(ROOT, "vst", "vst.json")))
Z.update(name="Z-FX", uid="ZFxM", version=VERSION, so="z_fx.so", programs={"param": "patch"}, tile="art/tile.png")
Z["defines"] = dict(Z["defines"], MODULE_SUBDIR='"ZFXData"')
Z["build"] = dict(Z["build"], root="../..", cflags=Z["build"]["cflags"] + ["-DZFX"])
json.dump(Z, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

# ---------------------------------------------------------------- art
def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ZART, name)); return "art/" + name

# RACK: four units, page coordinates
UY = [4 + k * 156 for k in range(4)]; UH = 150
EAR = 46                                   # the rack ears
SCR = (70, 6, 652, 144)                    # the screen, unit-relative
ART_X = 72 + 128                           # the title banner's centre x (256 wide, 134 tall)
COLS = [404, 504, 604]                     # the knob page's names / values on the screen
KX = [744, 840, 936]                       # the three knobs
LEDX, BYPX = 1030, 1132                    # the LED and the bypass button
FACE, EARC, RAIL = (40, 43, 49), (48, 52, 58), (26, 28, 32)

def screw(d, cx, cy):
    d.ellipse((s(cx - 7), s(cy - 7), s(cx + 7), s(cy + 7)), fill=(22, 24, 27))
    d.ellipse((s(cx - 5.5), s(cy - 5.5), s(cx + 5.5), s(cy + 5.5)), fill=(92, 98, 106))
    d.line((s(cx - 3.5), s(cy), s(cx + 3.5), s(cy)), fill=(30, 32, 36), width=s(1.6))

def rack_bg():
    img = Image.new("RGB", (s(W), s(H)), FL.BG); d = ImageDraw.Draw(img)
    for x0 in (2, W - 2 - 30):             # the rails, with their holes
        d.rectangle((s(x0), 0, s(x0 + 30), s(H)), fill=RAIL)
        for y in range(10, H, 26): d.rounded_rectangle((s(x0 + 9), s(y), s(x0 + 21), s(y + 8)), s(3), fill=(12, 13, 15))
    for k, y0 in enumerate(UY):
        FL.card(img, (8, y0, W - 8, y0 + UH), r=6, fill=FACE, lift=3)
        for ex in ((8, 8 + EAR), (W - 8 - EAR, W - 8)):
            ImageDraw.Draw(img).rounded_rectangle((s(ex[0]), s(y0), s(ex[1]), s(y0 + UH)), s(6), fill=EARC)
            for sy in (y0 + 26, y0 + UH - 26): screw(ImageDraw.Draw(img), (ex[0] + ex[1]) / 2, sy)
        d = ImageDraw.Draw(img)
        d.line((s(8 + EAR), s(y0 + 1), s(W - 8 - EAR), s(y0 + 1)), fill=(64, 69, 77), width=s(1))   # the top edge's light
        x0, sy0, x1, sy1 = SCR
        FL.screen(img, (x0, y0 + sy0, x1, y0 + sy1), r=6)
        FL.rule(img, ART_X + 140, y0 + 40, x1 - 10)
        FL.text(img, (W - 8 - EAR - 16, y0 + 20), "UNIT %d" % (k + 1), "Bold", 13, FL.TXT2, "rm", spacing=1.2)
        FL.text(img, (W - 8 - EAR - 16, y0 + UH - 18), "Z-FX", "Bold", 11, (88, 94, 102), "rm", spacing=1.0)
        FL.text(img, (LEDX, y0 + 112), "ON", "Bold", 10, FL.TXT2, spacing=1.0)
        for x in KX: d.ellipse((s(x - 2), s(y0 + UH - 14), s(x + 2), s(y0 + UH - 10)), fill=(70, 76, 84))
    return save(img, "bg_rack.png", (W, H))

LEFT, MID, RIGHT = (16, 16, 444, 612), (448, 16, 1012, 612), (1028, 16, 1264, 612)
IRP = dict(label=456, knob=456, name=516, note=574)   # the CabIR effect's own Cab knob picks the IR; this panel names it
def unit_bg():
    img = Image.new("RGB", (s(W), s(H)), FL.BG)
    for box in (LEFT, MID, RIGHT): FL.card(img, box, r=16, fill=FL.SURF, lift=3)
    U.lcd_window(img, U.EG, r=10)
    U.lcd_rule(img, U.EG[0] + 10, U.E_ART[1] + U.ART_H + 6, U.EG[2] - 10)
    FL.text(img, (230, 424), "DRAG THE PICTURE TO CHANGE THE EFFECT", "Medium", 11, FL.TXT2, spacing=0.6)
    cx = (RIGHT[0] + RIGHT[2]) // 2
    FL.text(img, (cx, 152), "UNIT", "Bold", 12, FL.TXT2, spacing=1.0)
    FL.text(img, (cx, 238), "OUTPUT", "Bold", 12, FL.TXT2, spacing=1.0)
    FL.rule(img, RIGHT[0] + 18, 398, RIGHT[2] - 18, col=FL.LINE)
    FL.text(img, (cx, 422), "Q-LINKS", "Bold", 12, FL.TXT2, spacing=1.0)
    for j, t in enumerate(("1     EFFECT", "2-10  KNOBS 1-9", "11    CAB IR", "12    OUTPUT")):
        FL.text(img, (RIGHT[0] + 34, 458 + j * 30), t, "Medium", 14, FL.TXT2, "lm", spacing=0.4)
    FL.text(img, (cx, 590), "PRESET MENU = PATCHES", "Medium", 10.5, FL.TXT2, spacing=0.4)
    return save(img, "bg_unit.png", (W, H))

def unit_plates():
    """the right column's head on each UNIT page: "Z-FX / UNIT n", lit while the unit is on (2 frames on s<n>_on)"""
    out = []
    for n in range(1, 5):
        fw, fh = 220, 96
        st = Image.new("RGBA", (fw, fh * 2), (0, 0, 0, 0))
        for f, on in enumerate((False, True)):
            im = Image.new("RGBA", (s(fw), s(fh)), (0, 0, 0, 0))
            FL.text(im, (fw / 2, 28), "Z-FX", "Bold", 34, FL.TXT)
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
    for k in range(3):                     # three little rack units
        y = 40 + k * 50
        d.rounded_rectangle((20, y, 222, y + 42), 5, fill=FACE)
        d.rectangle((20, y, 34, y + 42), fill=EARC); d.rectangle((208, y, 222, y + 42), fill=EARC)
        d.rounded_rectangle((44, y + 7, 120, y + 35), 4, fill=FL.SCREEN)
        d.rectangle((52, y + 14, 112, y + 28), outline=FL.ACC, width=2)
        for kx in (144, 168, 192): d.ellipse((kx - 8, y + 13, kx + 8, y + 29), fill=FL.WELL)
    d.text((250, 96), "Z-FX", font=ImageFont.truetype(U.GF + "Poppins-Bold.ttf", 54), fill=FL.TXT, anchor="lm")
    d.text((252, 142), "R E C O R D I N G   R A C K", font=ImageFont.truetype(U.GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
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
byp = FL.button(120, 52, "BYPASS", "byp", 13)
first_tab = next(i for i, x in enumerate(src) if x.startswith("[tab "))
L = ["# Generated by tools/gen_zfx.py -- edit that, not this."] + [l for l in src[1:first_tab] if l.strip() and not l.startswith("qlinks_track")]
# RACK
L += ["", "[tab RACK]", "art file=%s fit=stretch" % bgr]
titles = sorted(set(re.findall(r"strip=(art/titles_\d+\.png) frames=(\d+) when=s1_tg:(G\d+)", "\n".join(src))), key=lambda t: t[2])
for k, y0 in enumerate(UY):
    n = k + 1; cy = y0 + UH // 2
    L += ['meter cx=%d cy=%d w=24 h=24 key=s%d_cat strip=art/icons24.png frames=12' % (ART_X + 156, Y(y0 + 24), n)]
    L += ['readout cx=%d cy=%d w=70 h=24 label="" key=s%d_tnum box=0 tsize=18 tcolor=7fb3d6 tweight=700 talign=left' % (ART_X + 210, Y(y0 + 24), n)]
    L += ['readout cx=%d cy=%d w=90 h=24 label="" key=s%d_num box=0 tsize=18 tcolor=ffffff tweight=700 talign=left' % (ART_X + 300, Y(y0 + 24), n)]
    L += ['readout cx=%d cy=%d w=70 h=24 label="" key=s%d_pg box=0 tsize=18 tcolor=7fb3d6 tweight=700 talign=right' % (SCR[2] - 46, Y(y0 + 24), n)]
    for f, fr, g in titles:
        L += ['meter cx=%d cy=%d w=256 h=134 key=s%d_tf strip=%s frames=%s when=s%d_tg:%s' % (ART_X, Y(y0 + 75), n, f, fr, n, g)]
    L += ['knob cx=%d cy=%d r=16 label="" key=s%d_sel strip=art/clear_knob16.png frames=64 ns=0 vs=0 bw=256' % (ART_X, Y(y0 + 75), n)]
    for j, x in enumerate(COLS):
        L += ['readout cx=%d cy=%d w=96 h=24 label="" key=s%d_n%d box=0 tsize=19 tcolor=7fb3d6 tweight=700' % (x, Y(y0 + 70), n, j + 1)]
        L += ['readout cx=%d cy=%d w=98 h=32 label="" key=s%d_v%d box=0 tsize=30 tcolor=eefaff tweight=700' % (x, Y(y0 + 102), n, j + 1)]
    L += ['button cx=%d cy=%d w=296 h=80 label="" key=s%d_page img=art/clear.png img_on=art/lcd_tap_on.png' % (COLS[1], Y(y0 + 88), n)]
    for j, x in enumerate(KX):
        L += ['knob cx=%d cy=%d r=30 label="" key=s%d_k%d strip=art/knob_strip.png frames=64 ns=0 vs=0 bw=84' % (x, Y(cy - 4), n, j + 1)]
    L += ['meter cx=%d cy=%d w=44 h=44 key=s%d_led strip=art/leds.png frames=2' % (LEDX, Y(cy - 6), n)]
    L += ['button cx=%d cy=%d w=120 h=52 label="" key=s%d_fsw img=%s img_on=%s' % (BYPX, Y(cy), n, byp["off"], byp["on"])]
L += ['qlinks "RACK" = ' + ",".join("s%d_sel,s%d_k1,s%d_k2,s%d_k3" % (n, n, n, n) for n in range(1, 5))]
# UNIT 1..4
L += ["", "[tab EDIT]", "art file=%s fit=stretch" % bgu]
L += edit
cx = (RIGHT[0] + RIGHT[2]) // 2
for n in range(1, 5):
    b = 'banks="UNIT %d"' % n
    L += ['meter cx=%d cy=%d w=220 h=96 key=s%d_on strip=%s frames=2 %s' % (cx, Y(78), n, plates[n - 1], b)]
    L += ['meter cx=%d cy=%d w=%d h=%d key=s%d_cat strip=%s frames=%d %s' % (icx, Y(icy), iw, ih, n, irs, len(CATS), b)]
    L += ['readout cx=230 cy=%d w=376 h=20 label="" key=status box=0 tsize=16 tcolor=7fb3d6 talign=left %s' % (Y(U.EG[3] - 12), b)]
    L += ['toggle cx=%d cy=%d label="" key=s%d_on img=art/pedal_off.png img_on=art/pedal_on.png w=150 h=40 ns=0 bw=150 %s' % (cx, Y(190), n, b)]
    L += ['knob cx=%d cy=%d r=40 label="" key=master strip=art/knob_big_strip.png frames=64 ns=0 vs=24 bw=150 ink=e8eaed ink_dim=969ca3 %s' % (cx, Y(306), b)]
    L += ['button cx=370 cy=%d w=120 h=40 label="" key=rescan img=art/rescan_off.png img_on=art/rescan_on.png when=s%d_cat:CAB %s' % (Y(IRP["knob"]), n, b)]
    L += ['readout cx=230 cy=%d w=384 h=30 label="" key=ir_file box=0 tsize=21 tcolor=eefaff tweight=700 talign=left when=s%d_cat:CAB %s' % (Y(IRP["name"]), n, b)]
    L += ['qlinks "UNIT %d" = s%d_sel,%s,ir_file,master' % (n, n, ",".join("s%d_p%d" % (n, j) for j in range(1, 10)))]
used = set(re.findall(r'(?:strip|img|img_on|file)=(art/[^\s]+)', "\n".join(L)))
for f in sorted(used):                     # Z Stomp's built art that the pages use (Z-FX's own is drawn above)
    if os.path.exists(os.path.join(ROOT, "vst", f)): shutil.copy(os.path.join(ROOT, "vst", f), os.path.join(ZV, f))
for f in os.listdir(ZART):                 # drop art no page uses any more (1.0's)
    if "art/" + f not in used and f != "tile.png": os.remove(os.path.join(ZART, f))
open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
rects = {"RACK": ["%d %d %d %d" % (10, y0 - 1, W - 20, UH + 2) for y0 in UY]}      # one per unit
for n in range(1, 5):
    rects["UNIT %d" % n] = ["16 14 996 600", "18 %d 424 %d" % (IRP["label"] - 20, 604 - (IRP["label"] - 20)), "%d 14 %d 598" % (RIGHT[0] + 2, RIGHT[2] - RIGHT[0] - 4)]
json.dump(rects, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
print("zfx: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))
