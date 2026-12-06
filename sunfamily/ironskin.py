#!/usr/bin/env python3
"""ironskin.py -- the Road Iron look for the Solid-Sun Amplifier and the Bon-Fire Distortion Unit (2026-11-25).

    python3 ironskin.py solidsun <project dir>      (or: pyre)

Runs after the plugin's tools/gen_ui.py and before gen_vst.py. It repaints every picture the layout names, at the size
and frame count the layout gives, and fixes layout.conf: the read-out colours, and roomier boxes for the bat toggles, the
jewel and the stomp switch. Nothing else in the layout moves, so every control, parameter and Q-Link stays as it was.

The look: black pebbled tolex with steel corner caps, a black crinkle faceplate with fire-orange print, a perforated steel
grille with the plugin's badge, purple jewel lamps, the coloured slide switches of the Titanium look, dark push-buttons with an orange lamp strip, black
knobs with an orange index, and (Bon-Fire) a chrome stomp switch. All original artwork: no other maker's marks.

Everything is drawn at 2x and saved at the layout's 1x size (the MPC's own pixels), so edges and print are clean."""
import math, os, re, sys
from PIL import Image, ImageDraw, ImageFilter, ImageChops
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ampskin import *          # noqa: F401,F403 -- the drawing parts (S = 2)

# ------------------------------------------------------------------ the theme
T = dict(tolex="#151517", grain=1.3, plate="#202022", legend=(255, 120, 48, 255), dim=(190, 120, 80, 255),
         scale=(255, 140, 70, 255), knob_acc="#ff6a24", glass="#070403", tint="#ff5a1a", btn="#2a2a2d",
         btn_ink=(240, 226, 210, 255), btn_lamp="#ff6a24", jewel="#b44cff", corners=(176, 178, 184),
         fader_cap="#1c1c1e", fader_line="#ff6a24", value_ink=(240, 226, 210, 255))
# the read-out colours (written into layout.conf): bright, mid, dim; the knob value ink; the lit segment's text
COLOURS = {"bae6ff": "ffb27a", "82d2ff": "ff8a48", "619dbf": "d27848", "e2ecf8": "f0e2d2", "a03018": "c88a64"}
SEG_ON_TX = "f6e8d8"

def save(img2x, path, size):
    img2x.resize(size, Image.LANCZOS).save(path, optimize=True)

def canvas(w, h):
    return Image.new("RGBA", (P(w), P(h)), (0, 0, 0, 0))

def centred(draw_fn, w, h, room=220):
    """draw a control centred on a roomy 2x canvas, then cut the w x h box out of its middle"""
    big = canvas(room, room)
    draw_fn(big, room / 2, room / 2)
    x0, y0 = P(room / 2 - w / 2), P(room / 2 - h / 2)
    return big.crop((x0, y0, x0 + P(w), y0 + P(h)))

# ------------------------------------------------------------------ the cabinet
def legend(img, x, y, s, size=15, dim=False, tracking=1.2):
    text(img, (P(x), P(y)), s, font("tw-b", size), T["dim"] if dim else T["legend"], tracking=tracking)

def section(img, x0, x1, y, title):
    d = ImageDraw.Draw(img); f = font("tw-b", 11)
    tw = (d.textlength(title, font=f) + P(1.6) * len(title)) / S
    xm = (x0 + x1) / 2
    d.line(box(x0, y, xm - tw / 2 - 10, y), fill=T["dim"], width=max(1, P(1)))
    d.line(box(xm + tw / 2 + 10, y, x1, y), fill=T["dim"], width=max(1, P(1)))
    text(img, (P(xm), P(y)), title, f, T["dim"], tracking=1.6)

def plate(img, rect, seed=21, screws=True):
    x0, y0, x1, y1 = [P(v) for v in rect]
    shadow(img, (x0, y0, x1, y1), P(8), P(6), (0, P(5)), 190)
    w, h = x1 - x0, y1 - y0
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=P(8), fill=255)
    img.paste(crinkle(w, h, T["plate"], seed), (x0, y0), m)
    edge_light(img, (x0, y0, x1, y1), P(8), (255, 255, 255, 90), (0, 0, 0, 140), P(2))
    if screws:
        for sx, sy in ((rect[0] + 12, rect[1] + 12), (rect[2] - 12, rect[1] + 12), (rect[0] + 12, rect[3] - 12), (rect[2] - 12, rect[3] - 12)):
            screw(img, sx, sy, 4.8)

def grille_panel(img, rect):
    gx0, gy0, gx1, gy1 = [P(v) for v in rect]
    gw, gh = gx1 - gx0, gy1 - gy0
    shadow(img, (gx0, gy0, gx1, gy1), P(8), P(6), (0, P(4)), 200)
    m = Image.new("L", (gw, gh), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, gw - 1, gh - 1), radius=P(8), fill=255)
    img.paste(perforated(gw, gh, "#4a4c52", 2.6, 7.0), (gx0, gy0), m)
    inner_shadow(img, (gx0, gy0, gx1, gy1), P(8), P(8), 200, (0, P(4)))

def cabinet(seed=2):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    img.alpha_composite(tolex(W, H, T["tolex"], seed, T["grain"]))
    v = Image.new("L", (W, H), 0); ImageDraw.Draw(v).rounded_rectangle((P(10), P(10), W - P(10), H - P(10)), radius=P(30), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(P(26)))
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 255)); dark.putalpha(ImageChops.invert(v).point(lambda a: a * 150 // 255))
    img.alpha_composite(dark)
    return img

def corners(img):
    for (x, y, fx, fy) in ((0, 0, 0, 0), (1280 - 46, 0, 1, 0), (0, 628 - 46, 0, 1), (1280 - 46, 628 - 46, 1, 1)):
        corner(img, x, y, fx, fy, T["corners"])

def badge(img, name, cx, cy, vertical=True, size=1.0):
    lay = Image.new("RGBA", (P(420), P(116)), (0, 0, 0, 0))
    from ampskin import badge as plate_badge
    plate_badge(lay, (8, 14, 412, 102), "", font("tw-b", 10), (34, 34, 36), radius=6)
    f = font("pop-bi", 56)
    gl = Image.new("RGBA", lay.size, (0, 0, 0, 0)); ImageDraw.Draw(gl).text((P(212), P(57)), name, font=f, fill=(255, 90, 20, 200), anchor="mm")
    lay.alpha_composite(gl.filter(ImageFilter.GaussianBlur(P(6))))
    ImageDraw.Draw(lay).text((P(212), P(57)), name, font=f, fill=(255, 150, 70, 255), anchor="mm")
    for sx in (24, 396): screw(lay, sx, 58, 5)
    if vertical: lay = lay.rotate(90, expand=True, resample=Image.BICUBIC)
    if size != 1.0: lay = lay.resize((int(lay.size[0] * size), int(lay.size[1] * size)), Image.LANCZOS)
    img.alpha_composite(lay, (P(cx) - lay.size[0] // 2, P(cy) - lay.size[1] // 2))

def window(img, rect, radius=10):
    display(img, rect, T["glass"], (150, 152, 158), radius, T["tint"])

def knob_bed(img, cx, cy, r, numbers=True, num_size=9.5, rr=1.24, ticks=11):
    """what stays put round a knob: its printed scale and the shadow it casts"""
    scale(img, cx, cy, r, T["scale"], numbers, font("tw-b", num_size), ticks, rr)
    k = r - 4
    sh = Image.new("RGBA", (P(k * 2 + 40), P(k * 2 + 40)), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((P(20), P(20), P(20 + 2 * k), P(20 + 2 * k)), fill=(0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(P(k * 0.14 + 2)))
    img.alpha_composite(sh, (P(cx - k - 20 + k * 0.10), P(cy - k - 20 + k * 0.16)))

def on_off(img, x, y_on, y_off):
    legend(img, x, y_on, "ON", 9, True, 0.8); legend(img, x, y_off, "OFF", 9, True, 0.8)

# ------------------------------------------------------------------ moving parts
def knob_strip(path, width, frames=64):
    """the knob alone, one frame per step (no shadow: that is printed on the panel under it)"""
    r = width / 2 - 8
    out = Image.new("RGBA", (width, width * frames), (0, 0, 0, 0))
    for f in range(frames):
        fr = canvas(width, width)
        knob(fr, width / 2, width / 2, r, f / (frames - 1), "fire", T["knob_acc"], shadow=False)
        out.paste(fr.resize((width, width), Image.LANCZOS), (0, f * width))
    out.save(path, optimize=True)

def toggle_pair(prefix, w, h):
    for st in ("off", "on"):
        im = centred(lambda c, x, y: bat_toggle(c, x, y, st == "on", sc=1.0), w, h)
        save(im, prefix + "_%s.png" % st, (w, h))

def seg_pair(prefix, w, h, label=None, inset=3):
    for st in ("off", "on"):
        im = centred(lambda c, x, y: push_button(c, (x - w / 2 + inset, y - h / 2 + 2, x + w / 2 - inset, y + h / 2 - 2), label or "",
                                                 st == "on", T["btn"], T["btn_lamp"], font("tw-b", 14), T["btn_ink"]), w, h)
        save(im, prefix + "_%s.png" % st, (w, h))

def arrow_buttons(art, w, h, plain=False):
    for side, left in (("l", True), ("r", False)):
        for st in ("off", "on"):
            if plain:     # an arrow printed on the display glass, glowing when pressed
                im = centred(lambda c, x, y: arrow(c, x, y, 8, left, (255, 128, 60, 255) if st == "off" else (255, 190, 130, 255),
                                                   (255, 90, 30, 150) if st == "off" else (255, 120, 40, 230)), w, h)
            else:
                im = centred(lambda c, x, y: push_button(c, (x - w / 2 + 1, y - h / 2 + 1, x + w / 2 - 1, y + h / 2 - 1), "<" if left else ">",
                                                         st == "on", T["btn"], T["btn_lamp"], font("pop-b", 16), T["btn_ink"]), w, h)
            save(im, os.path.join(art, "btn_%s_%s.png" % (side, st)), (w, h))

def jewel_strip(path, size):
    out = Image.new("RGBA", (size, size * 2), (0, 0, 0, 0))
    for i, lit in enumerate((False, True)):
        fr = canvas(size, size)
        jewel(fr, size / 2, size / 2, 13, T["jewel"], lit, glow=1.6)
        out.paste(fr.resize((size, size), Image.LANCZOS), (0, i * size))
    out.save(path, optimize=True)

def stomp_pair(art, size):
    for st in ("off", "on"):
        im = centred(lambda c, x, y: stomp(c, x, y + (1 if st == "on" else 0), 34), size, size)
        save(im, os.path.join(art, "fsw_%s.png" % st), (size, size))

def fader_strip(path, w=44, h=146, frames=49):
    out = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    for f in range(frames):
        fr = canvas(w, h)
        fader(fr, w / 2, h / 2, h, f / (frames - 1), T["fader_cap"], T["fader_line"], slot=None)
        out.paste(fr.resize((w, h), Image.LANCZOS), (0, f * h))
    out.save(path, optimize=True)

def tile(path, name):
    """the browser tile: a little cabinet with the badge and a lit jewel"""
    w, h = 270, 110
    big = Image.new("RGBA", (P(w), P(h)), (0, 0, 0, 255))
    big.alpha_composite(tolex(P(w), P(h), T["tolex"], 9, T["grain"]))
    plate(big, (10, 10, 260, 100), 31, screws=False)
    for sx, sy in ((20, 20), (250, 20), (20, 90), (250, 90)): screw(big, sx, sy, 3.6)
    f = font("pop-bi", 30 if len(name) < 10 else 25)
    gl = Image.new("RGBA", big.size, (0, 0, 0, 0)); ImageDraw.Draw(gl).text((P(120), P(55)), name, font=f, fill=(255, 90, 20, 200), anchor="mm")
    big.alpha_composite(gl.filter(ImageFilter.GaussianBlur(P(5))))
    ImageDraw.Draw(big).text((P(120), P(55)), name, font=f, fill=(255, 150, 70, 255), anchor="mm")
    jewel(big, 232, 55, 9, T["jewel"], True, glow=1.5)
    big.convert("RGB").resize((w, h), Image.LANCZOS).save(path, optimize=True)

# ------------------------------------------------------------------ Solid-Sun Amplifier
SS_BIG = ["GAIN", "BASS", "MIDDLE", "TREBLE", "PRESENCE", "DEPTH", "MASTER", "OUTPUT"]
SS_BIG_X = [106, 230, 355, 479, 604, 728, 853, 977]
SS_SM = ["TIGHT", "GATE", "SAG", "LOW BLEND"]
SS_SM_X = [92, 196, 300, 404]

def ss_head(img):
    window(img, (44, 52, 880, 172))
    legend(img, 970, 66, "PRESET", 13)

def ss_amp_bg():
    img = cabinet()
    plate(img, (24, 24, 1036, 604), 11)
    grille_panel(img, (1060, 24, 1256, 604))
    corners(img)
    ss_head(img)
    section(img, 44, 1030, 188, "PREAMP   ·   TONE STACK   ·   POWER")
    for lab, x in zip(SS_BIG, SS_BIG_X):
        legend(img, x, 216, lab, 14)
        knob_bed(img, x, 302, 44)
    legend(img, 338, 408, "VOICE", 12, True, 2.0)
    legend(img, 857, 408, "CHANNEL", 12, True, 2.0)
    for lab, x in zip(SS_SM, SS_SM_X):
        legend(img, x, 482, lab, 12)
        knob_bed(img, x, 532, 32, False)
    for lab, x in (("BOOST", 512), ("BRIGHT", 608), ("CAB", 704), ("HQ", 800)):
        legend(img, x, 482, lab, 12)
    legend(img, 946, 482, "CAB IR", 12)
    window(img, (862, 502, 1030, 562), 6)
    badge(img, "SOLID-SUN", 1158, 290, True, 0.92)
    jewel(img, 1158, 560, 13, T["jewel"], True)
    return img

def ss_cab_bg():
    img = cabinet(4)
    plate(img, (24, 24, 1036, 190), 11)
    grille_panel(img, (1060, 24, 1256, 190))
    grille_panel(img, (24, 206, 1256, 604))
    corners(img)
    ss_head(img)
    badge(img, "SOLID-SUN", 1158, 107, False, 0.42)
    plate(img, (44, 230, 270, 596), 21)
    legend(img, 156, 262, "CAB IR", 17)
    knob_bed(img, 156, 412, 58, False, ticks=21)
    plate(img, (330, 318, 1036, 520), 22)
    for lab, x in (("LOW CUT", 384), ("HIGH CUT", 500), ("LOW BLEND", 616), ("OUTPUT", 732)):
        legend(img, x, 352, lab, 13)
        knob_bed(img, x, 432, 40, False)
    legend(img, 844, 372, "CAB", 13)
    legend(img, 976, 372, "IR FOLDER", 13)
    window(img, (330, 222, 1036, 302), 8)
    window(img, (330, 552, 1036, 582), 6)
    return img

def solidsun(root):
    art = os.path.join(root, "vst", "art")
    save(ss_amp_bg().convert("RGB"), os.path.join(art, "bg_amp.png"), (1280, 628))
    save(ss_cab_bg().convert("RGB"), os.path.join(art, "bg_cab.png"), (1280, 628))
    for name, w in (("knob_strip", 96), ("knob_sm_strip", 72), ("knob_md_strip", 88), ("knob_ir_strip", 124)):
        knob_strip(os.path.join(art, name + ".png"), w)
    # 2026-11-25: the slide switches from the Titanium look stay (gen_ui draws them): tog_boost/bright/cab/hq
    seg_pair(os.path.join(art, "seg_voice"), 84, 40)
    seg_pair(os.path.join(art, "seg_chan"), 118, 40, inset=4)
    seg_pair(os.path.join(art, "btn_rescan"), 110, 40, "RESCAN", inset=1)
    arrow_buttons(art, 54, 40)
    tile(os.path.join(art, "tile.png"), "SOLID-SUN")
    relayout(os.path.join(root, "vst", "layout.conf"), {})

# ------------------------------------------------------------------ Bon-Fire Distortion Unit
def bf_bg():
    img = cabinet()
    plate(img, (24, 24, 1036, 604), 11)
    grille_panel(img, (1060, 24, 1256, 604))
    corners(img)
    legend(img, 520, 58, "CIRCUIT", 13, True, 2.4)
    window(img, (266, 192, 786, 240), 8)
    legend(img, 150, 104, "GAIN", 22, False, 2.0)
    knob_bed(img, 150, 200, 58, True, 12, 1.30)
    for lab, y in (("TONE", 112), ("LEVEL", 280)):
        legend(img, 920, y - 70, lab, 17, False, 1.6)
        knob_bed(img, 920, y, 40, True, 10, 1.34)
    for lab, x in (("ALT VOICE", 330), ("BOOST", 520), ("HQ", 690)):
        legend(img, x, 264, lab, 13)
    section(img, 44, 640, 384, "SHAPE")
    for lab, x in (("BODY", 96), ("GATE", 218), ("BLEND", 340), ("OCTAVE", 462), ("BIAS", 584)):
        legend(img, x, 412, lab, 14)
        knob_bed(img, x, 474, 36, False)
    legend(img, 840, 384, "GRAPHIC EQ", 12, True, 2.4)
    x0, y0, x1, y1 = box(664, 398, 1020, 594)
    inner_shadow(img, (x0, y0, x1, y1), P(8), P(6), 190, (0, P(4)))
    ImageDraw.Draw(img).rounded_rectangle((x0, y0, x1, y1), radius=P(8), outline=(0, 0, 0, 90), width=P(1))
    for i, f_ in enumerate(("80", "240", "750", "2.2K", "6.6K")):
        x = 704 + i * 54
        for k in range(9):
            yy = 482 - 56 + k * 14
            ImageDraw.Draw(img).line(box(x - 13, yy, x - 8, yy), fill=T["dim"], width=max(1, P(1)))
        slot(img, x, 482, 146)
        legend(img, x, 574, f_, 11)
    legend(img, 982, 420, "EQ", 12)
    badge(img, "BON-FIRE", 1158, 240, True, 0.92)
    return img

def pyre(root):
    art = os.path.join(root, "vst", "art")
    save(bf_bg().convert("RGB"), os.path.join(art, "bg.png"), (1280, 628))
    for name, w in (("knob_big", 132), ("knob_md", 96), ("knob_sm", 88)):
        knob_strip(os.path.join(art, name + ".png"), w)
    # 2026-11-25: the slide switches from the Titanium look stay (gen_ui draws them): tog_alt/boost/hq, tog_eq_on
    seg_pair(os.path.join(art, "key"), 120, 46, inset=1)
    arrow_buttons(art, 40, 30, plain=True)
    fader_strip(os.path.join(art, "fader.png"))
    jewel_strip(os.path.join(art, "led.png"), 84)
    stomp_pair(art, 100)
    tile(os.path.join(art, "tile.png"), "BON-FIRE")
    relayout(os.path.join(root, "vst", "layout.conf"), {
        r"meter cx=1151 cy=546 w=44 h=44 key=on": "meter cx=1151 cy=538 w=84 h=84 key=on",
        r"(toggle cx=1151 cy=)602( label=\"\" key=on img=art/fsw_off.png img_on=art/fsw_on.png) w=80 h=80 ns=0 bw=80": r"\g<1>608\2 w=100 h=100 ns=0 bw=100",
        r"(list x=268 y=168 w=504 h=100 cols=4 rows=2 th=46 gap=8 key=circ img=art/key_off.png img_on=art/key_on.png tsize=17 tcolor=\w+ tweight=700) tx=0":
            r"\1 tx=0 ttw=120 talign=center"})   # the circuit names centred on their buttons

# ------------------------------------------------------------------ layout.conf
def relayout(path, subs):
    t = open(path).read()
    for k, v in COLOURS.items(): t = t.replace(k, v)
    t = re.sub(r"theme_seg_active_tx=[0-9a-fA-F]{6}", "theme_seg_active_tx=" + SEG_ON_TX, t)
    for pat, rep in subs.items():
        t, n = re.subn(pat, rep, t)
        if not n: sys.exit("ironskin: layout line not found: " + pat)
    open(path, "w").write(t)

if __name__ == "__main__":
    which, root = sys.argv[1], os.path.abspath(sys.argv[2])
    {"solidsun": solidsun, "pyre": pyre}[which](root)
    print("ironskin: %s repainted (Road Iron)" % which)
