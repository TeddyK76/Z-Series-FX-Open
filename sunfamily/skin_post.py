#!/usr/bin/env python3
"""skin_post.py <skin folder> -- shrink the built skin's PNGs without changing a pixel's look:
 - every PNG re-encoded at maximum zlib compression;
 - images with at most 256 distinct RGBA colours (the dot-matrix strips, LEDs, icons, flat buttons) stored as palette
   PNGs, exactly (no quantising, so nothing changes);
 - other images (knob filmstrips) as 256-colour palettes with alpha when the mean error stays within 2 levels;
 - large photographic RGB images (backgrounds) quantised to a 256-colour palette with dithering ONLY when the
   result stays within 2 levels on average (the grit hides it); otherwise kept as true colour.
Prints the before/after sizes."""
import os, sys
import numpy as np
from PIL import Image

def shrink(path):
    im = Image.open(path); im.load()
    before = os.path.getsize(path)
    mode = im.mode
    rgba = im.convert("RGBA")
    a = np.asarray(rgba)
    flat = a.reshape(-1, 4).view(np.uint32).ravel()
    n = len(np.unique(flat)) if flat.size < 30_000_000 else 1 << 30
    tmp = path + ".tmp.png"
    if n <= 256:                                       # exact palette
        pal = rgba.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        if np.array_equal(np.asarray(pal.convert("RGBA")), a):
            pal.save(tmp, optimize=True)
        else:
            rgba.save(tmp, optimize=True, compress_level=9)
    elif a[..., 3].min() == 255 and a.shape[0] * a.shape[1] >= 200_000:   # opaque and big: a background
        rgb = rgba.convert("RGB")
        q = rgb.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
        err = np.abs(np.asarray(q.convert("RGB"), np.int16) - np.asarray(rgb, np.int16)).mean()
        (q if err <= 2.0 else rgb).save(tmp, optimize=True)
    else:
        # anything else (the knob filmstrips: 64 frames that differ only in the pointer): a 256-colour palette with alpha,
        # when it stays within 2 levels on average -- it cuts a chrome knob strip from ~1.5 MB to ~35 kB
        q = rgba.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        err = np.abs(np.asarray(q.convert("RGBA"), np.int16) - a.astype(np.int16)).mean()
        (q if err <= 2.0 else (rgba if mode == "RGBA" else im)).save(tmp, optimize=True, compress_level=9)
    if os.path.getsize(tmp) < before: os.replace(tmp, path)
    else: os.remove(tmp)
    return before, os.path.getsize(path)

def qlink_outlines(folder):
    """replace each page's Q-Link column rectangles with the ones gen_ui.py drew for it (vst/build/qlink_rects.json)"""
    import json
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vst", "build", "qlink_rects.json")
    tui = os.path.join(folder, "Plugin Skins", "TUI.json")
    if not (os.path.exists(src) and os.path.exists(tui)): return
    rects = json.load(open(src))
    raw = open(tui, encoding="utf-8").read()
    t = json.loads(raw)
    done = []
    for tab in t["pageData"]["tabs"]:
        r = rects.get(tab.get("tabName"))
        if r and len(r) == len(tab.get("qlinkBoundsData", [])):
            tab["qlinkBoundsData"] = r; done.append(tab["tabName"])
    open(tui, "w", encoding="utf-8").write(json.dumps(t, indent=4, ensure_ascii=False))
    print("skin_post: Q-Link outlines set on", ", ".join(done))

def main(folder):
    qlink_outlines(folder)
    tb = ta = 0
    for root, _, files in os.walk(folder):
        for f in files:
            if f.lower().endswith(".png"):
                b, a = shrink(os.path.join(root, f)); tb += b; ta += a
    print("skin_post: PNGs %.1f MB -> %.1f MB" % (tb / 1e6, ta / 1e6))

if __name__ == "__main__":
    main(sys.argv[1])
