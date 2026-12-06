#!/usr/bin/env python3
"""gen_xy.py -- Z-XY Pad's plugin files: xy/vst/{params.json, vst.json, layout.conf, art/} and xy/vst/build/qlink_rects.json.
Run tools/xy/gen_xy_tables.py first (xy.json).

PAD tab: the header (preset type, number and name, PRESET < >), on the left the 8 x 8 pad (pad 1 bottom left, X to the
right, Y up) and beside it what each axis moves, the touch light, RELEASE, MIX, GLIDE and the route; on the right third
Module A and Module B (category, name, < >, what macro 1 and 2 move). EFFECTS tab: both modules' nine knobs, what they
do, and the pad settings per module (macro depths, axis swap). No bypass, no log, nothing written to disk."""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, TOOLS)
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import flat as FL

ROOT = os.path.dirname(TOOLS)
ZV = os.path.join(ROOT, "xy", "vst"); ZART = os.path.join(ZV, "art")
shutil.rmtree(ZART, ignore_errors=True); os.makedirs(ZART); os.makedirs(os.path.join(ZV, "build"), exist_ok=True)
FL.ART = ZART
W, H, YOFF, S = 1280, 628, 86, 2
VERSION = 1200
def Y(v): return int(round(v + YOFF))
J = json.load(open(os.path.join(HERE, "xy.json")))
MODS, CATS, PRE = J["modules"], J["cats"], J["presets"]
NCELL = 64
MAG = (255, 120, 214)      # the Y axis colour (X is the screens' cyan)

# ---------------------------------------------------------------- params (append-only from 1.0: xy/vst/params.lock)
def step(key, name, of, d): return dict(key=key, name=name, min=0, max=1, momentary=True, step_of=of, step_delta=d)
def ro(key, name): return dict(key=key, name=name, type="readout", display="string")
P = [dict(key="master", name="Output", min=0, max=150, default=100),
     dict(key="preset", name="Preset", min=0, max=len(PRE) - 1, default=0, display="int", dynamic_display=True, refresh_display=True, nudge_pct=3),
     step("preset_prev", "Preset <", "preset", -1), step("preset_next", "Preset >", "preset", 1),
     dict(key="pcat", name="Preset Type", options=CATS, default=0),
     step("pcat_prev", "Type <", "pcat", -1), step("pcat_next", "Type >", "pcat", 1),
     dict(key="x", name="X", min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True),
     dict(key="y", name="Y", min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True),
     dict(key="mix", name="Mix", min=0, max=100, default=100, display="int"),
     dict(key="glide", name="Glide", min=0, max=100, default=20, display="int"),
     dict(key="route", name="Route", options=["A > B", "B > A", "A + B"], default=0),
     step("route_prev", "Route <", "route", -1), step("route_next", "Route >", "route", 1),
     dict(key="touch", name="Touch", options=["OFF", "ON"], default=0, live=True),
     dict(key="release", name="Release", min=0, max=1, momentary=True)]
names = ["OFF"] + [m["name"] for m in MODS]
for s, l in ((1, "a"), (2, "b")):
    L_ = l.upper()
    P += [dict(key="m" + l, name="Module %s" % L_, options=names, default=0, nudge_pct=3),
          step("m%s_prev" % l, "Module %s <" % L_, "m" + l, -1), step("m%s_next" % l, "Module %s >" % L_, "m" + l, 1),
          dict(key="%s_sw" % l, name="%s Axis Swap" % L_, options=["NORMAL", "SWAPPED"], default=0),
          dict(key="%s_d1" % l, name="%s Macro 1 Depth" % L_, min=-100, max=100, default=100, display="int"),
          dict(key="%s_d2" % l, name="%s Macro 2 Depth" % L_, min=-100, max=100, default=100, display="int")]
    for k in range(1, 10):
        P.append(dict(key="s%d_p%d" % (s, k), name="%s Knob %d" % (L_, k), min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True))
for s_ in (1, 2):
    for k in range(1, 10): P.append(dict(key="s%d_kv%d" % (s_, k), name="%s Knob %d Used" % ("AB"[s_ - 1], k), options=["OFF", "ON"], default=1, live=True))
for c in range(1, NCELL + 1): P.append(dict(key="cell_%d" % c, name="Pad %d" % c, type="slot", display="string"))
for k, nm in (("status", "Status"), ("pname", "Preset Name"), ("pinfo", "Preset Info"), ("xinfo", "X Moves"), ("yinfo", "Y Moves")):
    P.append(ro(k, nm))
for s, l in ((1, "A"), (2, "B")):
    for k, nm in (("mname", "Name"), ("mcat", "Category"), ("msrc", "Source"), ("mac1", "Macro 1"), ("mac2", "Macro 2"),
                  ("e1", "About 1"), ("e2", "About 2"), ("e3", "About 3")):
        P.append(ro("s%d_%s" % (s, k), "%s %s" % (l, nm)))
    for k in range(1, 10): P.append(ro("s%d_pn%d" % (s, k), "%s Knob %d Name" % (l, k)))
# 1.1: the touch mode, and one button per square (a press when the finger goes down, another when it lifts)
P.append(dict(key="latch", name="Pad Mode", options=["MOMENTARY", "LATCH"], default=0))
# 1.2 (MPC Plugin SDK): each square's button is bound through ResetOnGestureEnd (tools/sdk_skin.py), so the MPC sends 1 when
# a finger goes down and 0 when it lifts; a plain 0/1 parameter, not a wrapper trigger
for c in range(1, NCELL + 1): P.append(dict(key="pad_%d" % c, name="Touch %d" % c, min=0, max=1, default=0))
json.dump({"steps": {"preset": ["%03d %s" % (i + 1, q["name"]) for i, q in enumerate(PRE)]},
           "momentary_touch": ["pad_%d" % c for c in range(1, NCELL + 1)]}, open(os.path.join(ZV, "sdk_extra.json"), "w"))
json.dump({"name": "Z-XY Pad", "params": P}, open(os.path.join(ZV, "params.json"), "w"), indent=1)

GUARD = ["=x", "=y", "=ma", "=mb", "=preset", "=pcat", "=route", "=latch", "_sw", "_d1", "_d2"] + ["_p%d" % k for k in range(1, 10)] + \
        ["cell_%d" % c for c in range(1, NCELL + 1)] + ["pad_%d" % c for c in range(1, NCELL + 1)]
VST = {"name": "Z-XY Pad", "vendor": "RB", "uid": "ZXYp", "version": VERSION, "so": "z_xy_pad.so",
       "params": "params.json", "layout": "layout.conf", "art": "html", "effect": True, "cc": False, "tile": "art/tile.png",
       "defines": {"HAS_DISPLAY_REV": 1, "HAS_LFO_BPM": 1, "PARAM_TEXT_MAX": 64, "MODULE_SUBDIR": '"ZXYPadData"',
                   "RESTART_GUARD": '"%s"' % ",".join(GUARD)},
       "build": {"root": "../..", "sources": ["src/xy/xy.c", "src/xy/native.c", "src/fx.c", "src/ir.c", "src/json.c", "src/nam.c",
                                              "src/u_chroma.c", "src/u_terra.c", "src/ext/chroma.c", "src/ext/terra.c"],
                 "cflags": ["-Isrc", "-Isrc/xy", "-O3", "-ffast-math"],
                 "cflags_arm": ["-march=armv7-a", "-mtune=cortex-a17", "-mfpu=neon-vfpv4", "-mfloat-abi=hard"], "libs": ["-lm"]}}
json.dump(VST, open(os.path.join(ZV, "vst.json"), "w"), indent=2)

# ---------------------------------------------------------------- geometry (plugin pixels)
PLCD = (270, 11, 850, 47)
PA = (886, 945, 1004)
PADC = (10, 64, 846, 620)                       # the pad card
TS, TG = 61, 5                                  # tile size, gap
GX, GY = 44, 74                                 # the grid's top left
GW = 8 * TS + 7 * TG                            # 523
SIDE = (GX + GW + 22, 64, 846, 620)             # the column beside the pad
SCX = (SIDE[0] + SIDE[2]) // 2
MODC = [(856, 64, 1270, 336), (856, 348, 1270, 620)]
EFC = [(10, 64, 634, 620), (646, 64, 1270, 620)]

def save(img, name, size=None):
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(os.path.join(ZART, name)); return "art/" + name

def board():
    FL.S = S
    return Image.new("RGB", (W * S, H * S), FL.BG)

def s(v): return int(round(v * S))

def header(img, sub):
    FL.card(img, (10, 5, 1270, 55), r=10, fill=FL.SURF, lift=2)
    FL.family_dots(img, 30, 30, r=5, gap=14)
    FL.text(img, (88, 25), "Z-XY PAD", "Bold", 22, FL.TXT, "lm")
    FL.text(img, (89, 44), sub, "Medium", 8.5, FL.TXT2, "lm", spacing=1.6)
    FL.screen(img, PLCD, r=8)
    FL.text(img, (PA[1], 30), "PRESET", "Bold", 11.5, FL.TXT2, spacing=0.8)

def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def bg_pad():
    img = board()
    header(img, "8 x 8 TOUCH FX  ·  %d PRESETS" % len(PRE))
    FL.card(img, PADC, r=12, fill=FL.SURF, lift=3)
    d = ImageDraw.Draw(img)
    # the pad: a dark well, then 64 squares tinted by where they sit (X cyan to the right, Y magenta up)
    FL.rr(d, [s(v) for v in (GX - 8, GY - 8, GX + GW + 8, GY + GW + 8)], s(12), fill=FL.SCREEN, outline=FL.SCREEN_LINE, width=s(1))
    for r in range(8):
        for c in range(8):
            x0, y0 = GX + c * (TS + TG), GY + r * (TS + TG)
            tx, ty = c / 7, (7 - r) / 7
            base = (30, 34, 40)
            col = mix(base, FL.ACC, 0.10 + 0.22 * tx)
            col = mix(col, MAG, 0.06 + 0.20 * ty)
            FL.rr(d, [s(v) for v in (x0, y0, x0 + TS, y0 + TS)], s(8), fill=col, outline=mix(col, (255, 255, 255), 0.12), width=s(1))
            n = (7 - r) * 8 + c + 1
            d.text((s(x0 + 7), s(y0 + 5)), str(n), font=FL.font("Medium", 8.5), fill=mix(col, (255, 255, 255), 0.35), anchor="lt")
    # the axes: Y up the left edge, X along the bottom
    ax = GX - 22
    d.line((s(ax), s(GY + GW), s(ax), s(GY + 4)), fill=MAG, width=s(2))
    d.polygon([(s(ax - 6), s(GY + 12)), (s(ax + 6), s(GY + 12)), (s(ax), s(GY))], fill=MAG)
    FL.text(img, (ax, GY + GW + 10), "Y", "Bold", 13, MAG)
    ay = GY + GW + 18
    d.line((s(GX), s(ay), s(GX + 100), s(ay)), fill=FL.ACC, width=s(2))
    d.polygon([(s(GX + 100), s(ay - 6)), (s(GX + 100), s(ay + 6)), (s(GX + 112), s(ay))], fill=FL.ACC)
    # beside the pad
    x0, x1 = SIDE[0], SIDE[2] - 14
    d.line((s(x0 - 10), s(SIDE[1] + 14), s(x0 - 10), s(SIDE[3] - 14)), fill=FL.LINE, width=s(1))
    FL.screen(img, (x0, 76, x1, 176), r=10)
    FL.screen(img, (x0, 186, x1, 286), r=10)
    FL.text(img, (x0 + 16, 98), "X", "Bold", 19, FL.ACC, "lm")
    FL.text(img, (x0 + 16, 208), "Y", "Bold", 19, MAG, "lm")
    FL.text(img, (x1 - 14, 98), "MOVES", "Medium", 8, FL.TXT2, "rm", spacing=1.2)
    FL.text(img, (x1 - 14, 208), "MOVES", "Medium", 8, FL.TXT2, "rm", spacing=1.2)
    FL.rule(img, x0, 364, x1, FL.LINE)
    for k, lab in enumerate(("MIX", "GLIDE", "OUTPUT")):
        FL.text(img, (SIDE[0] + 40 + k * 81, 384), lab, "Bold", 10, FL.TXT2, spacing=1.2)
    FL.rule(img, x0, 512, x1, FL.LINE)
    FL.text(img, (SCX - 7, 530), "ROUTE", "Bold", 10, FL.TXT2, spacing=1.2)
    FL.screen(img, (x0 + 50, 546, x1 - 50, 594), r=10)
    for k, (box, lab, col) in enumerate(zip(MODC, ("MODULE A", "MODULE B"), (FL.ACC, MAG))):
        FL.card(img, box, r=12, fill=FL.SURF, lift=3)
        FL.text(img, (box[0] + 20, box[1] + 24), lab, "Bold", 11, col, "lm", spacing=1.6)
        FL.screen(img, (box[0] + 14, box[1] + 44, box[2] - 14, box[1] + 112), r=10)
        FL.screen(img, (box[0] + 14, box[1] + 122, box[2] - 14, box[3] - 14), r=10)
        FL.text(img, (box[0] + 82, box[1] + 140), "MACRO 1 DEPTH", "Bold", 8, FL.TXT2, "lm", spacing=1.2)
        FL.text(img, (box[0] + 82, box[1] + 194), "MACRO 2 DEPTH", "Bold", 8, FL.TXT2, "lm", spacing=1.2)
        FL.text(img, (box[2] - 68, box[1] + 158), "AXES", "Bold", 8, FL.TXT2, spacing=1.2)
    return save(img, "bg_pad.png", (W, H))

def bg_fx():
    img = board()
    header(img, "THE TWO MODULES")
    for box, lab, col in zip(EFC, ("MODULE A", "MODULE B"), (FL.ACC, MAG)):
        FL.card(img, box, r=12, fill=FL.SURF, lift=3)
        FL.screen(img, (box[0] + 12, box[1] + 12, box[2] - 12, box[1] + 150), r=10)
        FL.text(img, (box[0] + 30, box[1] + 32), lab, "Bold", 10, col, "lm", spacing=1.6)
        FL.rule(img, box[0] + 24, box[1] + 80, box[2] - 24)
        FL.rule(img, box[0] + 24, 504, box[2] - 24, FL.LINE)
        FL.text(img, (box[0] + 30, 522), "ON THE PAD", "Bold", 9, col, "lm", spacing=1.4)
        FL.text(img, (box[2] - 105, 546), "AXES", "Bold", 8, FL.TXT2, spacing=1.2)
    return save(img, "bg_fx.png", (W, H))

def tile():
    t = Image.new("RGB", (540, 220), FL.BG); d = ImageDraw.Draw(t)
    for r in range(5):
        for c in range(5):
            col = mix(mix((30, 34, 40), FL.ACC, 0.12 + 0.3 * c / 4), MAG, 0.08 + 0.3 * (4 - r) / 4)
            if (r, c) == (1, 3): col = FL.ACC
            d.rounded_rectangle((24 + c * 38, 18 + r * 38, 56 + c * 38, 50 + r * 38), 6, fill=col)
    d.text((240, 92), "Z-XY PAD", font=ImageFont.truetype(FL.GF + "Poppins-Bold.ttf", 44), fill=FL.TXT, anchor="lm")
    d.text((243, 140), "T O U C H   F X", font=ImageFont.truetype(FL.GF + "Poppins-Medium.ttf", 18), fill=FL.TXT2, anchor="lm")
    t.resize((270, 110), Image.LANCZOS).save(os.path.join(ZART, "tile.png"))

def cell_pics():
    """the pad squares: off is clear (the drawn square shows), lit is a bright square with a glow"""
    off = Image.new("RGBA", (TS, TS), (0, 0, 0, 0)); off.save(os.path.join(ZART, "cell_off.png"))
    z = 4; im = Image.new("RGBA", (TS * z, TS * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, TS * z - 1, TS * z - 1), 8 * z, fill=(236, 252, 255, 255))
    d.rounded_rectangle((3 * z, 3 * z, TS * z - 3 * z, TS * z - 3 * z), 6 * z, fill=FL.ACC + (255,))
    c = TS * z / 2; R = 9 * z
    d.ellipse((c - R, c - R, c + R, c + R), fill=(255, 255, 255, 255))
    d.ellipse((c - R / 2, c - R / 2, c + R / 2, c + R / 2), fill=MAG + (255,))
    im.resize((TS, TS), Image.LANCZOS).save(os.path.join(ZART, "cell_on.png"))
    # the touch buttons over the squares: clear, and a white ring while the finger is down
    im = Image.new("RGBA", (TS * z, TS * z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((z, z, TS * z - z, TS * z - z), 8 * z, outline=(255, 255, 255, 235), width=3 * z)
    im.resize((TS, TS), Image.LANCZOS).save(os.path.join(ZART, "touch_on.png"))
    return "art/cell_off.png", "art/cell_on.png"

def clear(r, name):
    size = 2 * r; Image.new("RGBA", (size, size * 64), (0, 0, 0, 0)).save(os.path.join(ZART, name + ".png")); return "art/%s.png" % name

def led_strip():
    on, off = FL.leds(44)[1], FL.leds(44)[0]
    a, b = Image.open(os.path.join(ZART, off[4:])), Image.open(os.path.join(ZART, on[4:]))
    out = Image.new("RGBA", (44, 88), (0, 0, 0, 0)); out.paste(a, (0, 0)); out.paste(b, (0, 44))
    out.save(os.path.join(ZART, "touch_led.png")); return "art/touch_led.png"

def RO(cx, cy, w, h, key, size, col="eefaff", weight=700, align=None):
    return 'readout cx=%d cy=%d w=%d h=%d label="" key=%s box=0 tsize=%d tcolor=%s tweight=%d%s' % (
        cx, Y(cy), w, h, key, size, col, weight, " talign=%s" % align if align else "")

def main():
    kn = FL.knob_strip(24, "knob")          # 62 px
    ks = FL.knob_strip(19, "knobs")         # 52 px
    kb = FL.knob_strip(26, "knobfx")        # 66 px
    ck = clear(16, "clear16")
    pl, pr = FL.button(54, 40, "<", "pl"), FL.button(54, 40, ">", "pr")
    sl, sr = FL.button(40, 34, "<", "sl"), FL.button(40, 34, ">", "sr")
    rel = FL.button(96, 44, "RELEASE", "rel", px=12.5)
    lat = FL.switch(96, 34, ("LATCH", "LATCH"), "latch")
    tg = FL.switch(150, 38, ("X / Y", "SWAP"), "swap")
    tsm = FL.switch(104, 34, ("X/Y", "SWAP"), "swaps")
    led = led_strip()
    coff, con = cell_pics()
    L = ["# Generated by tools/xy/gen_xy.py -- edit that, not this.",
         "style=html", "theme_bg=141619", "theme_panel=1f2227", "theme_ink=eefaff", "theme_ink_dim=b4b0a4", "theme_accent=8ef0ff",
         "theme_accent_hi=c0f8ff", "theme_lcd=090b0e", "theme_box=090b0e", "theme_line=3c4148", "theme_knob_dot=8ef0ff",
         "scale_names=1", "knob_look=drawn", "qlink_bounds=column",
         "qlinks_track = x,y,mix,glide,ma,mb,route,preset,a_d1,a_d2,b_d1,b_d2,a_sw,b_sw,master,latch"]
    hy = (PLCD[1] + PLCD[3]) // 2
    def head():
        out = [RO(PLCD[0] + 14 + 135, hy, 270, 30, "pinfo", 17, "7fb3d6", 700, "left"),
               RO(PLCD[2] - 14 - 140, hy, 280, 32, "pname", 24, "ffffff", 700, "right"),
               'knob cx=%d cy=%d r=16 label="" key=pcat strip=%s frames=64 ns=0 vs=0 bw=270' % (PLCD[0] + 14 + 135, Y(hy), ck),
               'knob cx=%d cy=%d r=16 label="" key=preset strip=%s frames=64 ns=0 vs=0 bw=280' % (PLCD[2] - 14 - 140, Y(hy), ck),
               'button cx=%d cy=%d w=54 h=40 label="" key=preset_prev img=%s img_on=%s' % (PA[0], Y(30), pl["off"], pl["on"]),
               'button cx=%d cy=%d w=54 h=40 label="" key=preset_next img=%s img_on=%s' % (PA[2], Y(30), pr["off"], pr["on"])]
        return out
    # ------------------------------------------------ PAD
    L += ["", "[tab PAD]", "art file=%s fit=stretch" % bg_pad()] + head()
    L += ["list x=%d y=%d w=%d h=%d cols=8 rows=8 th=%d gap=%d key=cell order=pads tap=no img=%s img_on=%s tsize=1" % (GX, Y(GY), GW, GW, TS, TG, coff, con)]
    for c in range(NCELL):   # pad 1 bottom left
        r, k = divmod(c, 8)
        bx, by = GX + k * (TS + TG) + TS // 2, GY + (7 - r) * (TS + TG) + TS // 2
        L += ['button cx=%d cy=%d w=%d h=%d label="" key=pad_%d img=art/cell_off.png img_on=art/touch_on.png' % (bx, Y(by), TS, TS, c + 1)]
    L += [RO(GX + 130 + 170, GY + GW + 18, 340, 22, "xinfo", 14, "8ef0ff", 700, "left")]
    x0, x1 = SIDE[0], SIDE[2] - 14
    for ax, top, col in (("x", 76, "8ef0ff"), ("y", 186, "ff78d6")):
        L += [RO((x0 + x1) // 2, top + 34, x1 - x0 - 90, 44, ax, 34, "ffffff", 700)]
        L += [RO((x0 + x1) // 2, top + 78, x1 - x0 - 20, 22, ax + "info", 13, col, 700)]
    L += ["meter cx=%d cy=%d w=44 h=44 key=touch strip=%s frames=2" % (x0 + 12, Y(322), led)]
    L += ['toggle cx=%d cy=%d label="" key=latch img=%s img_on=%s w=96 h=34 ns=0 bw=96' % (x0 + 84, Y(322), lat["off"], lat["on"])]
    L += ['button cx=%d cy=%d w=96 h=44 label="" key=release img=%s img_on=%s' % (x1 - 48, Y(322), rel["off"], rel["on"])]
    for k, key in enumerate(("mix", "glide", "master")):
        cx = SIDE[0] + 40 + k * 81
        L += ['knob cx=%d cy=%d r=%d label="" key=%s strip=%s frames=64 ns=0 vs=0 bw=76' % (cx, Y(436), 62 // 2 - 4, key, kn)]
        L += [RO(cx, 486, 78, 22, key, 16)]
    rcx = (x0 + x1) // 2
    L += [RO(rcx, 570, 120, 32, "route", 20, "ffffff")]
    L += ['knob cx=%d cy=%d r=16 label="" key=route strip=%s frames=64 ns=0 vs=0 bw=120' % (rcx, Y(570), ck)]
    L += ['button cx=%d cy=%d w=40 h=34 label="" key=route_prev img=%s img_on=%s' % (x0 + 22, Y(570), sl["off"], sl["on"])]
    L += ['button cx=%d cy=%d w=40 h=34 label="" key=route_next img=%s img_on=%s' % (x1 - 22, Y(570), sr["off"], sr["on"])]
    for k, box in enumerate(MODC):
        sn, l = k + 1, "ab"[k]
        L += [RO(box[2] - 20 - 90, box[1] + 24, 180, 22, "s%d_mcat" % sn, 13, "8a96a4", 700, "right")]
        ncx = (box[0] + box[2]) // 2
        L += [RO(ncx, box[1] + 78, 250, 40, "s%d_mname" % sn, 28, "ffffff", 700)]
        L += ['knob cx=%d cy=%d r=16 label="" key=m%s strip=%s frames=64 ns=0 vs=0 bw=250' % (ncx, Y(box[1] + 78), l, ck)]
        L += ['button cx=%d cy=%d w=40 h=34 label="" key=m%s_prev img=%s img_on=%s' % (box[0] + 40, Y(box[1] + 78), l, sl["off"], sl["on"])]
        L += ['button cx=%d cy=%d w=40 h=34 label="" key=m%s_next img=%s img_on=%s' % (box[2] - 40, Y(box[1] + 78), l, sr["off"], sr["on"])]
        w_ = box[2] - box[0] - 60
        for j in range(2):
            ky = box[1] + 162 + j * 54
            L += ['knob cx=%d cy=%d r=%d label="" key=%s_d%d strip=%s frames=64 ns=0 vs=0 bw=56' % (box[0] + 48, Y(ky), 52 // 2 - 4, l, j + 1, ks)]
            L += [RO(box[0] + 82 + 100, ky + 6, 200, 22, "s%d_mac%d" % (sn, j + 1), 15, ("8ef0ff", "ff78d6")[j], 700, "left")]
        L += ['toggle cx=%d cy=%d label="" key=%s_sw img=%s img_on=%s w=104 h=34 ns=0 bw=104' % (box[2] - 68, Y(box[1] + 188), l, tsm["off"], tsm["on"])]
    L += ['qlinks "PAD" = x,y,mix,glide,ma,mb,route,preset,a_d1,a_d2,b_d1,b_d2,a_sw,b_sw,master,latch']
    rects = {"PAD": ["%d %d %d %d" % (PADC[0], PADC[1], PADC[2] - PADC[0], PADC[3] - PADC[1])]}
    # ------------------------------------------------ EFFECTS
    L += ["", "[tab EFFECTS]", "art file=%s fit=stretch" % bg_fx()] + head()
    for k, box in enumerate(EFC):
        sn, l = k + 1, "ab"[k]
        col = ("8ef0ff", "ff78d6")[k]
        bx0, bx1 = box[0], box[2]; cw = bx1 - bx0
        L += [RO(bx1 - 30 - 110, box[1] + 32, 220, 20, "s%d_mcat" % sn, 12, "8a96a4", 700, "right")]
        L += [RO(bx0 + 30 + 150, box[1] + 58, 300, 36, "s%d_mname" % sn, 26, "ffffff", 700, "left")]
        L += ['knob cx=%d cy=%d r=16 label="" key=m%s strip=%s frames=64 ns=0 vs=0 bw=300' % (bx0 + 30 + 150, Y(box[1] + 58), l, ck)]
        for i in range(3):
            L += [RO((bx0 + bx1) // 2, box[1] + 98 + i * 18, cw - 60, 18, "s%d_e%d" % (sn, i + 1), 13, "d6e2ee", 500, "left")]
        for i in range(9):
            r, c = divmod(i, 3)
            cx = bx0 + cw * (2 * c + 1) // 6
            ny, ky, vy = 236 + r * 92 - 40, 236 + r * 92, 236 + r * 92 + 40
            ky = 262 + r * 84
            wh = " when=s%d_kv%d:ON" % (sn, i + 1)
            L += ['knob cx=%d cy=%d r=%d label="" key=s%d_p%d strip=%s frames=64 ns=0 vs=0 bw=96%s' % (cx - 56, Y(ky), 66 // 2 - 4, sn, i + 1, kb, wh)]
            L += [RO(cx + 40, ky - 13, 136, 20, "s%d_pn%d" % (sn, i + 1), 12, "8a96a4", 700, "left")]
            L += [RO(cx + 40, ky + 12, 136, 24, "s%d_p%d" % (sn, i + 1), 17, "eefaff", 700, "left")]
        # on the pad: depth 1, depth 2, axis swap
        for j, key in enumerate(("d1", "d2")):
            cx = bx0 + 60 + j * 200
            L += ['knob cx=%d cy=%d r=%d label="" key=%s_%s strip=%s frames=64 ns=0 vs=0 bw=96' % (cx, Y(572), 66 // 2 - 4, l, key, kb)]
            L += [RO(cx + 108, 560, 140, 20, "s%d_mac%d" % (sn, j + 1), 11, "8ef0ff" if j == 0 else "ff78d6", 700, "left")]
            L += [RO(cx + 108, 584, 140, 22, "%s_%s" % (l, key), 16, "eefaff", 700, "left")]
        L += ['toggle cx=%d cy=%d label="" key=%s_sw img=%s img_on=%s w=150 h=38 ns=0 bw=150' % (bx1 - 30 - 75, Y(576), l, tg["off"], tg["on"])]
    L += ['qlinks "MODULE A" = %s,a_d1,a_d2,a_sw,ma,mix,glide,master' % ",".join("s1_p%d" % k for k in range(1, 10))]
    L += ['qlinks "MODULE B" = %s,b_d1,b_d2,b_sw,mb,mix,glide,master' % ",".join("s2_p%d" % k for k in range(1, 10))]
    rects["MODULE A"] = ["%d %d %d %d" % (EFC[0][0], EFC[0][1], EFC[0][2] - EFC[0][0], EFC[0][3] - EFC[0][1])]
    rects["MODULE B"] = ["%d %d %d %d" % (EFC[1][0], EFC[1][1], EFC[1][2] - EFC[1][0], EFC[1][3] - EFC[1][1])]
    open(os.path.join(ZV, "layout.conf"), "w").write("\n".join(L) + "\n")
    json.dump(rects, open(os.path.join(ZV, "build", "qlink_rects.json"), "w"))
    tile()
    print("xy: %d params, layout %d lines, %d art files" % (len(P), len(L), len(os.listdir(ZART))))

if __name__ == "__main__":
    main()
