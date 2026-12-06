#!/usr/bin/env python3
"""sdk_look.py -- the MPC Plugin SDK's control look (ui-kit, theme mpc-red) for Z-Stomp Boutique 1.1.

The SDK's tools/make_ui_kit.py draws its knobs and buttons at any size; this module calls it so the controls keep the
sizes the pages were laid out for (the MPC draws images at their native size, it never scales them):
  - flat.button / flat.arrow use button()/arrow() here when ZS_LOOK=sdk (build.sh sets it): the SDK's push button,
    its LED lit when on for labelled toggles (BYPASS), filled with the accent when pressed for actions (RESCAN, arrows);
  - skin_post.py swaps the drawn knob film strips (sh_knob_r30 / r40) for the SDK knob at the same size and frame count.
The pedal pictures, screens, footswitches and backgrounds are kept.

Needs the SDK (MPC_SDK, default ../../inmusic-software/mpc-plugin-builder-sdk or /home/claude/inmusic-software/...)."""
import importlib.util, os, sys
from PIL import Image, ImageDraw, ImageFont

def enabled(): return os.environ.get("ZS_LOOK", "") == "sdk"

def _sdk():
    for d in (os.environ.get("MPC_SDK"), "/home/claude/inmusic-software/mpc-plugin-builder-sdk",
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../third_party/mpc-plugin-builder-sdk")):
        if d and os.path.exists(os.path.join(d, "tools", "make_ui_kit.py")): return d
    raise SystemExit("sdk_look: the MPC Plugin SDK was not found (set MPC_SDK)")

_MK = None
def mk():
    global _MK
    if _MK is None:
        spec = importlib.util.spec_from_file_location("make_ui_kit", os.path.join(_sdk(), "tools", "make_ui_kit.py"))
        _MK = importlib.util.module_from_spec(spec); spec.loader.exec_module(_MK)
    return _MK

THEME = os.environ.get("ZS_KIT", "mpc-red")
def theme():
    """the SDK theme ZS_KIT names, or "z-purple" (Z-Rack 4.7): the SDK's violet with a brighter purple arc, and the unlit track,
    the knobs' lit edge and the buttons' LED-off tinted with it so the whole control reads purple rather than red-on-grey"""
    M = mk()
    if THEME != "z-purple": return M.make_theme(THEME)
    th = M.make_theme("violet", accent="ffa45cff")
    th["track"] = M.mix(th["track"], th["accent"], 0.24)
    th["bodyLight"] = M.mix(th["bodyLight"], th["accent"], 0.14)
    th["accentDark"] = M.mix(th["accent"], th["outline"], 0.45)
    return th

def _img(rows, w):
    return Image.frombytes("RGBA", (w, len(rows)), b"".join(rows))

FONT = "/root/mpc-vst-plugins/tools/html_art/fonts/TitilliumWeb-SemiBold.ttf"
def _font(px):
    for p in (FONT, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../mpc-vst-plugins/tools/html_art/fonts/TitilliumWeb-SemiBold.ttf")):
        if os.path.exists(p): return ImageFont.truetype(p, px)
    return ImageFont.load_default()

def tint_leds(path):
    """z-purple (Z-Rack 4.7, Z-FX-Nano 1.5): a product's own copy of the LED strip lit purple (Z-Stomp's pedals keep red)"""
    import numpy as np
    if THEME != "z-purple" or not os.path.exists(path): return
    im = Image.open(path).convert("RGBA")
    hsv = np.asarray(im.convert("RGB").convert("HSV")).copy()
    hsv[..., 0] = np.where(hsv[..., 1] > 40, 196, hsv[..., 0])   # PIL hue 0-255: 196 = 277 degrees, violet
    rgb = Image.fromarray(hsv, "HSV").convert("RGB"); rgb.putalpha(im.getchannel("A"))
    rgb.save(path)

def knob_strip(size, frames, bipolar=False):
    """the SDK knob, size x size, `frames` frames top to bottom (frame 0 = minimum)"""
    return _img(mk().render_knob(size, frames, theme(), bipolar), size)

def _chevron(d, cx, cy, h, left, col, w):
    dx = h * 0.45
    pts = [(cx + dx * 0.5, cy - h / 2), (cx - dx * 0.5, cy), (cx + dx * 0.5, cy + h / 2)] if left else \
          [(cx - dx * 0.5, cy - h / 2), (cx + dx * 0.5, cy), (cx - dx * 0.5, cy + h / 2)]
    d.line(pts, fill=col, width=w, joint="curve")

def _caption(im, label, px, x0=0):
    d = ImageDraw.Draw(im); w, h = im.size
    d.text(((x0 + w) / 2, (h - 3) / 2), label, font=_font(px), fill=(255, 255, 255, 255), anchor="mm")

def button(w, h, label, on, px=14):
    """the SDK push button at w x h. A labelled toggle (BYPASS) keeps the SDK's LED (lit when on); actions and
    arrows drop it and fill with the accent while pressed."""
    th = theme()
    led = label not in ("<", ">") and label.upper() in ("BYPASS",)
    im = _img(mk().render_button(th, on, w, h, led=led)[0], w)
    if label in ("<", ">"):
        _chevron(ImageDraw.Draw(im), w / 2, (h - 3) / 2, min(w, h) * 0.38, label == "<", (255, 255, 255, 255), 3)
    else:
        _caption(im, label, int(px * 1.1), x0=24 if led else 0)
    return im

def arrow(w, h, left, on):
    return button(w, h, "<" if left else ">", on)

if __name__ == "__main__":   # a preview sheet: python3 sdk_look.py out.png
    sheet = Image.new("RGBA", (560, 200), (30, 29, 30, 255))
    k = knob_strip(90, 32); sheet.alpha_composite(k.crop((0, 90 * 20, 90, 90 * 21)), (10, 10))
    k = knob_strip(70, 32); sheet.alpha_composite(k.crop((0, 70 * 10, 70, 70 * 11)), (110, 20))
    x = 200
    for lab, (bw, bh), on in (("BYPASS", (150, 48), True), ("BYPASS", (150, 48), False), ("RESCAN", (120, 40), False), ("<", (54, 40), False), (">", (54, 40), True)):
        b = button(bw, bh, lab, on); sheet.alpha_composite(b, (x, 10 if x < 520 else 110)); x += bw + 8
        if x > 480: x = 200
    sheet.alpha_composite(arrow(40, 64, True, False), (10, 120)); sheet.alpha_composite(arrow(40, 64, False, True), (60, 120))
    sheet.save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/sdk_look.png")
