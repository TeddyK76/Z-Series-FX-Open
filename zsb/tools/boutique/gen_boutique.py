#!/usr/bin/env python3
"""gen_boutique.py -- Z-Boutique's plugin files: boutique/vst/{params.json, vst.json, layout.conf, art/} and
boutique/vst/build/qlink_rects.json. Run tools/boutique/gen_pedals.py first (pedals.json).

PEDAL tab: the header (name, PEDAL < >), on the left the pedal's card (name, kind, what it follows, what it does), in
the middle the pedal itself (its face, knobs, switches, footswitches and LEDs, shown only while it is picked), on the
right every control's name and value. INFO tab: what every control and footswitch does.
Q-Links: PEDAL (controls 1-16, column by column) and MORE (17-24)."""
import json, re, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, TOOLS)
from PIL import Image, ImageDraw, ImageFont
import bq_art as B
import bq_motifs as BM
import bq_motifs2 as BM2
import bq_real as RL
import flat as FL
from multiprocessing import Pool

ROOT = os.path.dirname(TOOLS)
ZV = os.path.join(ROOT, "boutique", "vst"); ZART = os.path.join(ZV, "art")
if not os.environ.get("ZB_ONLY"): shutil.rmtree(ZART, ignore_errors=True)
os.makedirs(ZART, exist_ok=True); os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
B.ART = ZART; FL.ART = ZART
W, H, YOFF, S = 1280, 628, 86, 2
VERSION = 2300
def Y(v): return int(round(v + YOFF))
PEDALS = json.load(open(os.path.join(HERE, "pedals.json")))
NCTL, NFS = 24, 3

# where each face puts its name, its kind, its section titles (enclosure pixels)
EXTRA = {
    "aurora": dict(name_at=(200, 348, 40), type_at=(200, 378)),
    "moth": dict(name_at=(165, 470, 38), type_at=(165, 497), mark_at=(165, 510)),
    "skip": dict(name_at=(165, 462, 34), type_at=(165, 490)),
    "voltaic": dict(name_at=(330, 306, 30), type_at=(330, 332),
                    sections=[("MASTER", 55, 44), ("VOICE 1", 147, 44), ("VOICE 2", 239, 44), ("VOICE 3", 331, 44), ("VOICE 4", 423, 44),
                              ("FILTER", 515, 44), ("CHORUS", 607, 44)], mark_at=(620, 398), tog_below=True),
    "tempest": dict(name_at=(150, 300, 38), type_at=(150, 330)),
    "tidepool": dict(name_at=(165, 380, 36), type_at=(165, 404)),
    "halation": dict(name_at=(165, 458, 42), type_at=(165, 488)),
    "hearth": dict(name_at=(115, 392, 36), type_at=(115, 424)),
    "granite": dict(name_at=(165, 456, 38), type_at=(165, 486)),
    "lantern": dict(name_at=(165, 386, 36), type_at=(165, 410), mark_at=(66, 506)),
    "parlor": dict(name_at=(115, 398, 40), type_at=(115, 432)),
    "roadhouse": dict(name_at=(330, 246, 26), type_at=(330, 277), sections=[("DRIVE", 107, 36), ("DELAY", 330, 36), ("REVERB", 543, 36)], mark_at=(220, 388)),
    "twinreel": dict(name_at=(280, 272, 30), type_at=(280, 298), sections=[("TAPE", 115, 36), ("DOUBLER", 445, 36)], mark_at=(280, 388)),
    "daybreak": dict(name_at=(165, 455, 40), type_at=(165, 486), name_ink=(255, 240, 206)),
    "twohead": dict(name_at=(300, 290, 30), type_at=(300, 318), sections=[("HEAD A", 160, 16), ("HEAD B", 480, 16)], mark_at=(300, 368)),
    "twintide": dict(name_at=(330, 324, 28), type_at=(330, 348), sections=[("FILTER 2", 100, 22), ("FILTER 1", 560, 22)], mark_at=(330, 408), tog_below=True),
    "pulsar": dict(name_at=(165, 384, 34), type_at=(165, 408)),
    "velvet": dict(name_at=(165, 452, 36), type_at=(165, 480), mark_at=(165, 495)),
    "varimu": dict(name_at=(165, 456, 38), type_at=(165, 486)),
    "poly": dict(name_at=(112, 178, 28), type_at=(112, 204), sections=[("MOD", 300, 22), ("TREM", 423, 22), ("PAN", 507, 22), ("FILTER", 621, 22)], mark_at=(110, 252)),
}
# 2.0: the first twenty get a finish and a scene too (the new ones carry theirs in pedals2.py)
OLD_LOOK = {"aurora": ("gloss", "velvet"), "moth": ("powder", "rug"), "skip": ("matte", "concrete"), "voltaic": ("anodized", "steel"),
            "tempest": ("sparkle", "carpet"), "tidepool": ("gloss", "wood"), "halation": ("gloss", "velvet"), "hearth": ("hammer", "wood"),
            "granite": ("hammer", "concrete"), "lantern": ("powder", "rug"), "parlor": ("gloss", "tolex"), "roadhouse": ("powder", "wood"),
            "twinreel": ("hammer", "carpet"), "daybreak": ("gloss", "wood"), "twohead": ("powder", "rug"), "twintide": ("powder", "stone"),
            "pulsar": ("matte", "concrete"), "velvet": ("gloss", "velvet"), "varimu": ("hammer", "steel"), "poly": ("anodized", "concrete")}
for p in PEDALS:
    p.update(EXTRA.get(p["key"], {})); p["size"] = tuple(p["size"])
    if p["key"] in OLD_LOOK: p["finish"], p["scene"] = OLD_LOOK[p["key"]]

# ---------------------------------------------------------------- params (append-only from 1.0: boutique/vst/params.lock)
P = [dict(key="pedal", name="Pedal", options=[p["name"] for p in PEDALS], default=0)]
for i in range(1, NCTL + 1):
    P.append(dict(key="c%d" % i, name="Control %d" % i, min=0.0, max=1.0, default=PEDALS[0]["ctl"][i - 1]["d"] if i <= len(PEDALS[0]["ctl"]) else 0.0,
                  dynamic_name=True, dynamic_display=True))
for i in range(1, NFS + 1): P.append(dict(key="f%d" % i, name="Footswitch %d" % i, min=0, max=1, momentary=True))
P += [dict(key="pedal_prev", name="Pedal <", min=0, max=1, momentary=True, step_of="pedal", step_delta=-1),
      dict(key="pedal_next", name="Pedal >", min=0, max=1, momentary=True, step_of="pedal", step_delta=1)]
for i in range(1, NFS + 1): P.append(dict(key="l%d" % i, name="LED %d" % i, options=["OFF", "ON"], default=0, live=True))
P.append(dict(key="face", name="Face", min=0, max=len(PEDALS) - 1, default=0, display="int", live=True, legacy=True))
for k, nm in (("pname", "Pedal Name"), ("ptype", "Pedal Kind"), ("pmodel", "Pedal Model"), ("pnum", "Pedal Number"), ("status", "Status")):
    P.append(dict(key=k, name=nm, type="readout", display="string"))
for i in range(1, NCTL + 1): P.append(dict(key="kn%d" % i, name="Name %d" % i, type="readout", display="string"))
for i in range(1, 10): P.append(dict(key="d%d" % i, name="About %d" % i, type="readout", display="string"))
for i in range(1, 7): P.append(dict(key="i%d" % i, name="Info %d" % i, type="readout", display="string"))
for i in range(1, 33): P.append(dict(key="h%d" % i, name="Help %d" % i, type="readout", display="string"))
# 2.1: presets (0 the pedal's defaults, then up to eight), and three more lines of description for the bigger type
P.append(dict(key="preset", name="Preset", options=["Default"] + ["Preset %d" % k for k in range(1, 9)], default=0, dynamic_display=True))
P += [dict(key="preset_prev", name="Preset <", min=0, max=1, momentary=True, step_of="preset", step_delta=-1),
      dict(key="preset_next", name="Preset >", min=0, max=1, momentary=True, step_of="preset", step_delta=1)]
for i in range(10, 13): P.append(dict(key="d%d" % i, name="About %d" % i, type="readout", display="string"))
P.append(dict(key="prename", name="Preset Name", type="readout", display="string"))
# 2.3: the MPC's own preset list (its PRESET menu): "Init", then every pedal's presets, as one int parameter the
# wrapper turns into VST programs (vst.json "programs")
NPROG = 1 + sum(len(p["presets"]) for p in PEDALS)   # as gen_pedals.py compiled them
P.append(dict(key="sysprog", name="Program", min=0, max=NPROG - 1, default=0, display="int"))
json.dump({"name": "Z-Boutique", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

VST = {"name": "Z-Boutique", "vendor": "RB", "uid": "ZBtq", "version": VERSION, "so": "z_boutique.so",
       "params": "params.json", "programs": {"param": "sysprog"}, "layout": "layout.conf", "art": "html", "effect": True, "cc": False, "tile": "art/tile.png",
       "defines": {"HAS_DISPLAY_REV": 1, "HAS_LFO_BPM": 1, "PARAM_TEXT_MAX": 64, "RESTART_GUARD": '"pedal,preset,sysprog,%s"' % ",".join("c%d" % i for i in range(1, NCTL + 1))},
       "build": {"root": "../..", "sources": ["src/boutique/zb.c", "src/boutique/p_space.c", "src/boutique/p_drive.c", "src/boutique/p_jhs.c", "src/boutique/p_dirt.c", "src/boutique/p_mod.c", "src/boutique/p_time.c", "src/boutique/p_odd.c"],
                 "cflags": ["-Isrc/boutique", "-O3", "-ffast-math"],
                 "cflags_arm": ["-march=armv7-a", "-mtune=cortex-a17", "-mfpu=neon-vfpv4", "-mfloat-abi=hard"], "libs": ["-lm"]}}
json.dump(VST, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

# ---------------------------------------------------------------- geometry (plugin pixels)
LP = (10, 64, 300, 620)      # the pedal card
FA = (310, 64, 1012, 620)    # the face area
RP = (1022, 64, 1270, 620)   # the control list
FCX, FCY = (FA[0] + FA[2]) // 2, (FA[1] + FA[3]) // 2 + 2
PLCD = (270, 11, 850, 47)
# Q-Links, four to a column (one press of the Q-Link button on a four-knob MPC): the first column picks the pedal and
# its preset, the next three are the pedal's controls 1-12; the MORE page has controls 13-24 and the footswitches
QL_MAIN = ["pedal", "preset", "-", "-"] + ["c%d" % i for i in range(1, 13)]
QL_MORE = ["c%d" % i for i in range(13, 25)] + ["f1", "f2", "f3", "-"]
TEXT_SCALE = 1.6   # see the end of main()
PRE_Y = 262   # the preset box's readout line (plugin pixels, before YOFF)
PA = (886, 945, 1004)

def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ZART, name)); return "art/" + name

def board():
    z = S
    img = Image.new("RGB", (W * z, H * z), FL.BG)
    FL.S = z
    return img

DOTS = [(156, 92, 230), (240, 190, 60), (40, 200, 190), (240, 90, 150)]   # Z-Boutique's own four colours
def header(img, sub):
    """the top bar: the logo (four coloured dots and the name) and nothing else"""
    FL.card(img, (10, 5, 1270, 55), r=10, fill=FL.SURF, lift=2)
    d = ImageDraw.Draw(img)
    for k, c in enumerate(DOTS):
        cx = 30 + k * 15
        d.ellipse((S * (cx - 5.5), S * (30 - 5.5), S * (cx + 5.5), S * (30 + 5.5)), fill=c)
    FL.text(img, (96, 25), "Z-BOUTIQUE", "Bold", 22, FL.TXT, "lm")
    FL.text(img, (97, 44), sub, "Medium", 8.5, FL.TXT2, "lm", spacing=1.6)

def bg_pedal():
    img = board()
    header(img, "%d BOUTIQUE PEDALS" % len(PEDALS))
    FL.card(img, LP, r=12, fill=FL.SURF, lift=3)
    FL.screen(img, (LP[0] + 12, LP[1] + 12, LP[2] - 12, LP[3] - 12), r=10)
    FL.card(img, (LP[0] + 20, PRE_Y - 34, LP[2] - 20, PRE_Y + 22), r=8, fill=FL.SURF2, lift=1)
    FL.text(img, ((LP[0] + LP[2]) // 2, PRE_Y - 22), "PRESET", "Bold", 10, FL.TXT2, spacing=1.6)
    # the pedalboard: a dark felt with a faint weave
    FL.card(img, FA, r=12, fill=(27, 29, 33), lift=3)
    d = ImageDraw.Draw(img)
    for k in range(FA[0] * S, FA[2] * S, 6 * S): d.line((k, FA[1] * S + 4 * S, k, FA[3] * S - 4 * S), fill=(31, 33, 37), width=S)
    FL.card(img, RP, r=12, fill=FL.SURF, lift=3)
    FL.screen(img, (RP[0] + 10, RP[1] + 10, RP[2] - 10, RP[3] - 10), r=10)
    FL.text(img, ((RP[0] + RP[2]) // 2, RP[1] + 28), "CONTROLS", "Bold", 11, FL.TXT2, spacing=1.6)
    FL.rule(img, RP[0] + 22, RP[1] + 42, RP[2] - 22)
    FL.text(img, ((LP[0] + LP[2]) // 2, LP[3] - 22), "Z-BOUTIQUE  ·  ORIGINAL PEDALS", "Medium", 7.5, FL.TXT2, spacing=1.0)
    return save(img, "bg_pedal.png", (W, H))

def bg_info():
    img = board()
    header(img, "ABOUT THIS PEDAL")
    FL.card(img, (10, 64, 1270, 620), r=12, fill=FL.SURF, lift=3)
    FL.screen(img, (22, 76, 1258, 608), r=10)
    FL.rule(img, 40, 248, 1240)
    FL.text(img, (40, 266), "CONTROLS AND FOOTSWITCHES", "Bold", 10, FL.TXT2, "lm", spacing=1.4)
    return save(img, "bg_info.png", (W, H))

def tile():
    t = Image.new("RGB", (540, 220), FL.BG); d = ImageDraw.Draw(t)
    for k, p in enumerate(PEDALS[:8]):
        x = 18 + k * 30; h = 120 if k % 3 else 150
        d.rounded_rectangle((x, 190 - h, x + 26, 190), 5, fill=tuple(p["col"]))
        d.ellipse((x + 8, 190 - h + 12, x + 18, 190 - h + 22), fill=(230, 230, 230))
    d.text((272, 96), "Z-BOUTIQUE", font=ImageFont.truetype(FL.GF + "Poppins-Bold.ttf", 40), fill=FL.TXT, anchor="lm")
    d.text((274, 140), "  ".join("%d PEDALS" % len(PEDALS)), font=ImageFont.truetype(FL.GF + "Poppins-Medium.ttf", 17), fill=FL.TXT2, anchor="lm")
    t.resize((270, 110), Image.LANCZOS).save(os.path.join(ZART, "tile.png"))

# ---------------------------------------------------------------- strips shared by the faces
strips = {}
def kstrip(style, r, n=None):
    k = (style, r, n)
    if k not in strips: strips[k] = RL.knob_strip(style, r, n, B.sel_span(n) if n else 270)
    return strips[k]
tog = {2: RL.toggle_strip(2), 3: RL.toggle_strip(3)}
fsw, fsize = RL.footswitch()
leds = {}
def led(col):
    k = "%02x%02x%02x" % tuple(col)
    if k not in leds: leds[k] = RL.led_strip(col, k)
    return leds[k]

AREA = (FA[2] - FA[0], FA[3] - FA[1])
def render_face(pi):
    """one pedal's whole picture (scene, cables, shadow, the pedal), the size of the face area"""
    p = PEDALS[pi]; w, h = p["size"]
    fn = BM2.MOTIF2[p["motif"]] if pi >= 20 else BM.MOTIF[p["motif"]]
    at = (FCX - w // 2 - FA[0], FCY - h // 2 - FA[1])
    img = RL.composite(p, fn, AREA, at)
    fname = "face_%s.png" % p["key"]
    img.save(os.path.join(ZART, fname), optimize=True)
    return fname
clear_hdr = B.clear_strip(16, "clear16")
pl, pr = FL.button(54, 40, "<", "pl"), FL.button(54, 40, ">", "pr")

def main():
    L = ["# Generated by tools/boutique/gen_boutique.py -- edit that, not this.",
         "style=html", "theme_bg=141619", "theme_panel=1f2227", "theme_ink=eefaff", "theme_ink_dim=b4b0a4", "theme_accent=8ef0ff",
         "theme_accent_hi=c0f8ff", "theme_lcd=090b0e", "theme_box=090b0e", "theme_line=3c4148", "theme_knob_dot=8ef0ff",
         "scale_names=1", "knob_look=drawn", "qlink_bounds=column",
         "qlinks_track = " + ",".join(["pedal", "preset"] + ["c%d" % i for i in range(1, 15)]),
         "", "[tab PEDAL]", "art file=%s fit=stretch" % bg_pedal()]
    cx = (LP[0] + LP[2]) // 2
    pl2, pr2 = FL.button(44, 34, "<", "pl2"), FL.button(44, 34, ">", "pr2")
    def stepper(y, prev, nxt):
        return ['button cx=%d cy=%d w=44 h=34 label="" key=%s img=%s img_on=%s' % (LP[0] + 44, Y(y), prev, pl2["off"], pl2["on"]),
                'button cx=%d cy=%d w=44 h=34 label="" key=%s img=%s img_on=%s' % (LP[2] - 44, Y(y), nxt, pr2["off"], pr2["on"])]
    # the pedal: its number with < >, its name (the data wheel picks the pedal here), kind and model
    L += ['readout cx=%d cy=%d w=160 h=26 label="" key=pnum box=0 tsize=16 tcolor=7fb3d6 tweight=700' % (cx, Y(98))]
    L += stepper(98, "pedal_prev", "pedal_next")
    L += ['readout cx=%d cy=%d w=262 h=40 label="" key=pname box=0 tsize=30 tcolor=ffffff tweight=700' % (cx, Y(140))]
    L += ['knob cx=%d cy=%d r=16 label="" key=pedal strip=%s frames=64 ns=0 vs=0 bw=250' % (cx, Y(142), clear_hdr)]
    L += ['readout cx=%d cy=%d w=262 h=24 label="" key=ptype box=0 tsize=15 tcolor=8ef0ff tweight=700' % (cx, Y(173))]
    L += ['readout cx=%d cy=%d w=262 h=22 label="" key=pmodel box=0 tsize=13 tcolor=8a96a4 tweight=600' % (cx, Y(196))]
    # the preset: < name >, the data wheel steps through them
    L += ['readout cx=%d cy=%d w=172 h=28 label="" key=prename box=0 tsize=17 tcolor=ffe08a tweight=700' % (cx, Y(PRE_Y + 2))]
    L += stepper(PRE_Y + 2, "preset_prev", "preset_next")
    L += ['knob cx=%d cy=%d r=16 label="" key=preset strip=%s frames=64 ns=0 vs=0 bw=150' % (cx, Y(PRE_Y + 2), clear_hdr)]
    for i in range(12):
        L += ['readout cx=%d cy=%d w=262 h=24 label="" key=d%d box=0 tsize=18 tcolor=d6e2ee tweight=500 talign=left' % (cx, Y(312 + i * 23.5), i + 1)]
    # the control list
    for i in range(NCTL):
        y = Y(RP[1] + 58 + i * 20.6)
        L += ['readout cx=%d cy=%d w=130 h=20 label="" key=kn%d box=0 tsize=16 tcolor=9aa6b4 tweight=700 talign=left' % (RP[0] + 18 + 65, y, i + 1)]
        L += ['readout cx=%d cy=%d w=92 h=20 label="" key=c%d box=0 tsize=17 tcolor=eefaff tweight=700 talign=right' % (RP[2] - 18 - 46, y, i + 1)]
    # the faces
    rects = {"PEDAL": [], "MORE": []}
    only = os.environ.get("ZB_ONLY")
    idx = [i for i, p in enumerate(PEDALS) if not only or p["key"] in only.split(",")]
    with Pool(int(os.environ.get("ZB_JOBS", "2"))) as pool: names = dict(zip(idx, pool.map(render_face, idx)))
    for pi, p in enumerate(PEDALS):
        w, h = p["size"]
        fname = names.get(pi, "face_%s.png" % p["key"])
        ex, ey = FCX - w // 2, FCY - h // 2
        when = "when=pedal:%d" % pi
        L += ["meter cx=%d cy=%d w=%d h=%d key=face strip=art/%s frames=1 %s" % ((FA[0] + FA[2]) // 2, Y((FA[1] + FA[3]) // 2), AREA[0], AREA[1], fname, when)]
        def room(i):   # touch width: no wider than the gap to a neighbour in the same row
            c = p["ctl"][i]; g = 999
            for j, o in enumerate(p["ctl"]):
                if j != i and abs(o["y"] - c["y"]) < 72: g = min(g, abs(o["x"] - c["x"]))
            for f in p["fs"]:
                if abs(f["y"] - c["y"]) < 72: g = min(g, abs(f["x"] - c["x"]))
            return g - 2
        for i, c in enumerate(p["ctl"]):
            x, y = ex + c["x"], ey + c["y"]
            if c["t"] == "sw":
                st, (tw, th) = tog[len(c["opts"])]
                L += ['knob cx=%d cy=%d r=%d label="" key=c%d strip=%s frames=64 ns=0 vs=0 bw=%d %s' % (x, Y(y), th // 2 - 4, i + 1, st, min(44, room(i)), when)]
            else:
                st, size = kstrip(p["knob"], c["r"], len(c["opts"]) if c["t"] == "rot" else None)
                L += ['knob cx=%d cy=%d r=%d label="" key=c%d strip=%s frames=64 ns=0 vs=0 bw=%d %s' % (x, Y(y), size // 2 - 4, i + 1, st, min(2 * c["r"] + 26, 96, room(i)), when)]
        for k, f in enumerate(p["fs"]):
            L += ['button cx=%d cy=%d w=%d h=%d label="" key=f%d img=%s img_on=%s %s' % (ex + f["x"], Y(ey + f["y"]), fsize, fsize, k + 1, fsw["off"], fsw["on"], when)]
            if f["kind"] != "tap":
                st, n = led(p["acc"])
                L += ["meter cx=%d cy=%d w=%d h=%d key=l%d strip=%s frames=2 %s" % (ex + f["led"][0], Y(ey + f["led"][1]), n, n, k + 1, st, when)]
            else:
                st, n = led((255, 70, 60))
                L += ["meter cx=%d cy=%d w=%d h=%d key=l%d strip=%s frames=2 %s" % (ex + f["led"][0], Y(ey + f["led"][1]), n, n, k + 1, st, when)]
    rects["PEDAL"] = rects["MORE"] = {"all": "%d %d %d %d" % (FA[0], FA[1], FA[2] - FA[0], FA[3] - FA[1])}   # 1.1: every column outlines the pedal panel
    L += ['qlinks "PEDAL" = ' + ",".join(QL_MAIN)]
    L += ['qlinks "MORE" = ' + ",".join(QL_MORE)]
    # INFO
    L += ["", "[tab INFO]", "art file=%s fit=stretch" % bg_info()]
    L += ['knob cx=%d cy=%d r=16 label="" key=pedal strip=%s frames=64 ns=0 vs=0 bw=520' % (40 + 280, Y(104), clear_hdr)]
    L += ['readout cx=%d cy=%d w=560 h=40 label="" key=pname box=0 tsize=30 tcolor=ffffff tweight=700 talign=left' % (40 + 280, Y(104))]
    L += ['readout cx=%d cy=%d w=640 h=26 label="" key=ptype box=0 tsize=15 tcolor=8ef0ff tweight=700 talign=right' % (1240 - 320, Y(98))]
    L += ['readout cx=%d cy=%d w=640 h=24 label="" key=pmodel box=0 tsize=13 tcolor=8a96a4 tweight=600 talign=right' % (1240 - 320, Y(120))]
    for i in range(6):
        L += ['readout cx=%d cy=%d w=1180 h=22 label="" key=i%d box=0 tsize=17 tcolor=d6e2ee tweight=500 talign=left' % (40 + 590, Y(146 + i * 17), i + 1)]
    for i in range(32):
        col, row = divmod(i, 16)
        L += ['readout cx=%d cy=%d w=600 h=20 label="" key=h%d box=0 tsize=15 tcolor=d6e2ee tweight=500 talign=left' % (40 + 300 + col * 610, Y(290 + row * 19.5), i + 1)]
    L += ['qlinks "INFO" = ' + ",".join(QL_MAIN)]
    rects["INFO"] = ["%d %d %d %d" % (22, 76, 1236, 532)]
    # The MPC draws live text with tsize as the font's FULL height (ascent + descent, JUCE), which for Titillium Web is
    # 1.52 x its em size: TEXT_SCALE scales every readout so it shows at (a touch over) the size the page was drawn
    # for, and grows its box to hold it.
    def big(line):
        if not line.startswith("readout"): return line
        ts = float(re.search(r"tsize=([\d.]+)", line).group(1)); nts = round(ts * TEXT_SCALE, 1)
        line = re.sub(r"tsize=[\d.]+", "tsize=%g" % nts, line)
        h = int(re.search(r" h=(\d+)", line).group(1))
        return re.sub(r" h=\d+", " h=%d" % max(h, int(nts + 4)), line, count=1)
    L = [big(l) for l in L]
    open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
    json.dump(rects, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
    tile()
    print("boutique: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))

if __name__ == "__main__":
    main()
