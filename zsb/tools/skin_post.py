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

def qlink_outlines(folder, src=None):
    """replace each page's Q-Link column rectangles with the ones gen_ui.py drew for it (vst/build/qlink_rects.json;
    Z-FX passes its own)"""
    import json
    src = src or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vst", "build", "qlink_rects.json")
    tui = os.path.join(folder, "Plugin Skins", "TUI.json")
    if not (os.path.exists(src) and os.path.exists(tui)): return
    rects = json.load(open(src))
    raw = open(tui, encoding="utf-8").read()
    t = json.loads(raw)
    done = []
    for tab in t["pageData"]["tabs"]:
        r = rects.get(tab.get("tabName"))
        if isinstance(r, dict) and "all" in r:   # one outline for every Q-Link column of the page (Z-Boutique: the pedal's panel)
            r = [r["all"]] * len(tab.get("qlinkBoundsData", []))
        if r and len(r) == len(tab.get("qlinkBoundsData", [])):
            tab["qlinkBoundsData"] = r; done.append(tab["tabName"])
    # 2.5: written compact -- a third of the size for MPC to read and parse every time the plugin opens
    open(tui, "w", encoding="utf-8").write(json.dumps(t, separators=(",", ":"), ensure_ascii=False))
    print("skin_post: Q-Link outlines set on", ", ".join(done))

def dedupe(folder):
    """3.0: identical pictures (each pedal's copy of the same button, the background crops behind type-coloured text)
    become one file, every reference in the skin's JSON pointed at it: fewer files to open and decode at load"""
    import hashlib
    skins = os.path.join(folder, "Plugin Skins")
    seen, dup = {}, {}
    for f in sorted(os.listdir(skins)):
        if not f.lower().endswith(".png"): continue
        im = Image.open(os.path.join(skins, f)).convert("RGBA")
        h = hashlib.sha1(im.tobytes() + repr(im.size).encode()).hexdigest()
        if h in seen: dup[f] = seen[h]
        else: seen[h] = f
    if not dup: return
    for j in os.listdir(skins):
        if not j.endswith(".json"): continue
        p = os.path.join(skins, j)
        raw = open(p, encoding="utf-8").read()
        for f, keep in dup.items(): raw = raw.replace('"%s"' % f, '"%s"' % keep)
        open(p, "w", encoding="utf-8").write(raw)
    for f in dup: os.remove(os.path.join(skins, f))
    print("skin_post: %d duplicate pictures merged" % len(dup))

def drop_blank_modes(folder):
    """3.0: shadow_skin bakes a per-mode background crop for every when= readout (in case it has a label or box). Ours
    have neither, so those crops are exact copies of the background under them: dead weight MPC loads anyway. Drop
    every Mode image identical to the background it sits on (component and file)."""
    import json
    ps = os.path.join(folder, "Plugin Skins")
    tui = os.path.join(ps, "TUI.json")
    t = json.load(open(tui, encoding="utf-8"))
    cache, dropped, kept = {}, set(), set()
    def img(name):
        if name not in cache: cache[name] = np.asarray(Image.open(os.path.join(ps, name)).convert("RGBA"), np.int16)
        return cache[name]
    for cd in t["pageData"]["componentDefinitions"]["localComponentDefinitions"]:
        kids = cd.get("value", {}).get("componentsData")
        if not isinstance(kids, list): continue
        bg = next((k["componentData"]["data"]["image"] for k in kids if k.get("componentData", {}).get("name") == "Background"), None)
        if not bg: continue
        out = []
        for k in kids:
            c = k.get("componentData", {})
            if c.get("name") == "Mode" and c.get("type") == "Image":
                name = c["data"]["image"]
                x, y, w, h = map(int, k["bounds"]["bounds"].split())
                a, b = img(name), img(bg)[y:y + h, x:x + w]
                if a.shape == b.shape and np.abs(a - b).max() == 0:
                    dropped.add(name); continue
                kept.add(name)
            out.append(k)
        cd["value"]["componentsData"] = out
    for name in dropped - kept: os.remove(os.path.join(ps, name))
    open(tui, "w", encoding="utf-8").write(json.dumps(t, separators=(",", ":"), ensure_ascii=False))
    print("skin_post: %d blank mode images dropped" % len(dropped - kept))

def knob_frames(folder, want=64):
    """3.3: the framework emits every knob filmstrip at 128 frames (numFrames 127). MPC decodes each strip into raw RGBA in
    its filmstrip cache on every load (frames x area x 4 bytes, never freed until a reboot), so ours go to 64 frames (a
    4.3 degree step on a 270 degree knob, finer than a Q-Link click moves it), and the invisible drag knobs over the
    title pictures (all clear) to 2: half or less of the knob pixels, the same look"""
    import json
    ps = os.path.join(folder, "Plugin Skins")
    tui = os.path.join(ps, "TUI.json")
    t = json.load(open(tui, encoding="utf-8"))
    done = {}
    def visit(o):
        if isinstance(o, dict):
            if o.get("knobType") == "FilmStrip" and o.get("numFrames") == 127 and o.get("filmStrip", "").startswith("sh_knob_"):
                f = o["filmStrip"]
                if f not in done:
                    im = Image.open(os.path.join(ps, f)).convert("RGBA")
                    w, h = im.size; n = h // w
                    clear = np.asarray(im)[..., 3].max() == 0
                    k = 2 if clear else want
                    if n != 128: done[f] = None
                    else:
                        out = Image.new("RGBA", (w, w * k), (0, 0, 0, 0))
                        for i in range(k):
                            src = int(round(i * (n - 1) / (k - 1)))
                            out.paste(im.crop((0, src * w, w, (src + 1) * w)), (0, i * w))
                        out.save(os.path.join(ps, f), optimize=True)
                        done[f] = k
                if done[f]: o["numFrames"] = done[f] - 1
            for v in o.values(): visit(v)
        elif isinstance(o, list):
            for v in o: visit(v)
    visit(t)
    open(tui, "w", encoding="utf-8").write(json.dumps(t, separators=(",", ":"), ensure_ascii=False))
    print("skin_post: knob strips resampled:", ", ".join("%s %d" % (f, k) for f, k in sorted(done.items()) if k))

def sdk_knobs(folder):
    """1.1 (Z-Stomp Boutique): the MPC Plugin SDK's knob (tools/sdk_look.py) in place of each drawn knob strip, at the
    same size and frame count, so nothing in TUI.json moves. Clear strips (the drag areas over pictures) stay clear."""
    import sdk_look
    ps = os.path.join(folder, "Plugin Skins")
    done = []
    for f in sorted(os.listdir(ps)):
        if not (f.startswith("sh_knob_") and f.endswith(".png")): continue
        im = Image.open(os.path.join(ps, f)).convert("RGBA")
        w, h = im.size
        if np.asarray(im)[..., 3].max() == 0 or h % w: continue
        sdk_look.knob_strip(w, h // w).save(os.path.join(ps, f), optimize=True)
        # a new name for new pixels: MPC may keep a decoded strip by its file name (docs/NOTES.md, filmstrip cache)
        import hashlib, re
        nf = re.sub(r"_[0-9a-f]{8}\.png$", "", f) + "_%s.png" % hashlib.md5(open(os.path.join(ps, f), "rb").read()).hexdigest()[:8]
        if nf != f:
            os.replace(os.path.join(ps, f), os.path.join(ps, nf))
            for j in os.listdir(ps):
                if j.endswith(".json"):
                    t = open(os.path.join(ps, j)).read()
                    if f in t: open(os.path.join(ps, j), "w").write(t.replace(f, nf))
        done.append("%s %dx%d" % (nf, w, w))
    print("skin_post: SDK knobs:", ", ".join(done) or "none")

def main(folder, rects=None):
    import sdk_look
    if sdk_look.enabled(): sdk_knobs(folder)
    qlink_outlines(folder, rects)
    # knob_frames(folder)   # 3.3.1: off -- 64-frame knob strips animated wrongly on the device; the framework's 128 stay
    drop_blank_modes(folder)
    tb = ta = 0
    for root, _, files in os.walk(folder):
        for f in files:
            if f.lower().endswith(".png"):
                b, a = shrink(os.path.join(root, f)); tb += b; ta += a
    print("skin_post: PNGs %.1f MB -> %.1f MB" % (tb / 1e6, ta / 1e6))
    dedupe(folder)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
