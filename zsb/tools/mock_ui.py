#!/usr/bin/env python3
"""mock_ui.py <zshell> <data dir> <out dir> -- render the skin's pages as they look with real engine values: the
layout.conf widgets drawn from the built art (meters and knobs at the engine's frames, readouts in Titillium with
the engine's text). For checking the screens before a build goes to the device, and for showing the pages."""
import os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VST = os.environ.get("MOCK_VST") or os.path.join(ROOT, "vst")   # (Z-FX: zfx/vst)
YOFF = 86
FONTS = "/root/mpc-vst-plugins/tools/html_art/fonts/"

import json as _j
_P = _j.load(open(os.path.join(VST, "params.json"))); _P = _P["params"] if isinstance(_P, dict) else _P
PMAX = {q["key"]: q.get("max", 1) for q in _P}
PMIN = {q["key"]: q.get("min", 0) for q in _P}
POPTS = {q["key"]: q["options"] for q in _P if "options" in q}

_SDK_KNOBS = {}
sys.path.insert(0, HERE)

def parse_layout():
    tabs, cur = {}, None
    for line in open(os.path.join(VST, "layout.conf")):
        line = line.strip()
        m = re.match(r"\[tab (.+)\]", line)
        if m: cur = tabs.setdefault(m.group(1), []); continue
        if cur is None or not line or line.startswith("#"): continue
        kind, rest = line.split(" ", 1)
        attrs = dict((a, b.strip('"')) for a, b in re.findall(r'(\w+)=("[^"]*"|\S+)', rest))
        cur.append((kind, attrs))
    return tabs

class Engine:
    def __init__(self, exe, data):
        self.p = subprocess.Popen([exe, data], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def set(self, k, v): self.p.stdin.write("set %s %s\n" % (k, v)); self.p.stdin.flush()
    def get(self, k):
        self.p.stdin.write("get %s\n" % k); self.p.stdin.flush()
        return self.p.stdout.readline().rstrip("\n")
    def play(self, n): self.p.stdin.write("play %d\n" % n); self.p.stdin.flush()

_strips = {}
def frame(path, frames, i, w, h):
    if path not in _strips: _strips[path] = Image.open(os.path.join(VST, path)).convert("RGBA")
    st = _strips[path]
    fh = st.size[1] // frames
    i = max(0, min(frames - 1, i))
    return st.crop((0, i * fh, st.size[0], (i + 1) * fh)).resize((w, h), Image.LANCZOS) if (st.size[0], fh) != (w, h) else st.crop((0, i * fh, st.size[0], (i + 1) * fh))

def render(eng, items, bank=None):
    img = None
    for kind, a in items:
        if "banks" in a and bank and a["banks"] != bank: continue
        if kind == "art":
            pic = Image.open(os.path.join(VST, a["file"])).convert("RGBA")
            if "x" in a and img is not None:   # a picture baked on part of the page (the right panel's title)
                img.alpha_composite(pic.resize((int(a["w"]), int(a["h"]))), (int(a["x"]), int(a["y"]) - YOFF)); continue
            img = pic.resize((1280, 628)); continue
        if "when" in a:
            k, v = a["when"].split(":")
            CATN = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK", "STUDIO", "ARTIST"]
            cur = eng.get(k)
            want = {"A": "0", "B": "1", "Loop": "1", "ON": "1", "OFF": "0"}.get(v, str(CATN.index(v)) if v in CATN else str(int(v[1:]) - 1) if v[:1] == "G" and v[1:].isdigit() else v)
            if cur != want: continue
        cx, cy = int(a.get("cx", 0)), int(a.get("cy", 0)) - YOFF
        if kind == "meter":
            w, h = int(a["w"]), int(a["h"])
            try: i = int(float(eng.get(a["key"])))
            except ValueError: i = 0
            fr = frame(a["strip"], int(a["frames"]), i, w, h)
            img.alpha_composite(fr, (cx - fr.size[0] // 2, cy - fr.size[1] // 2))
        elif kind == "knob" and "strip" in a and a.get("r") != "16":
            try: v = float(eng.get(a["key"]))
            except ValueError: v = 0.0
            if PMIN.get(a["key"], 0) < 0: v = (v - PMIN[a["key"]]) / (PMAX[a["key"]] - PMIN[a["key"]])
            elif v > 1: v = v / PMAX.get(a["key"], 100)
            v = max(0.0, min(1.0, v))
            if os.environ.get("ZS_LOOK") == "sdk":   # 1.1: the SDK knob skin_post puts in the skin (2r+10 square)
                import sdk_look
                sz = 2 * int(a["r"]) + 10
                if sz not in _SDK_KNOBS: _SDK_KNOBS[sz] = sdk_look.knob_strip(sz, 64)
                st, n = _SDK_KNOBS[sz], 64
            else:
                st = Image.open(os.path.join(VST, a["strip"])).convert("RGBA"); n = int(a["frames"])
            fw = st.size[0]; fh = st.size[1] // n
            fr = st.crop((0, int(round(v * (n - 1))) * fh, fw, (int(round(v * (n - 1))) + 1) * fh))
            img.alpha_composite(fr, (cx - fw // 2, cy - fh // 2))
            if int(a.get("vs", 0)) > 0 and int(a.get("ns", 0)) == 0:
                f = ImageFont.truetype(FONTS + "TitilliumWeb-Bold.ttf", 18)
                ImageDraw.Draw(img).text((cx, cy + int(a["r"]) + 22), eng.get(a["key"] + "_display") or eng.get(a["key"]), font=f, fill="#eeeeee", anchor="mm")
            if int(a.get("ns", 0)) > 0:   # the knob's own name + value (MPC draws these under it)
                nm, val = eng.get(a["key"] + "_name"), eng.get(a["key"] + "_display")
                if nm.strip() and nm != "-":
                    f = ImageFont.truetype(FONTS + "TitilliumWeb-Bold.ttf", 20)
                    ImageDraw.Draw(img).text((cx, cy + int(a["r"]) + 50), "%s  %s" % (nm, val), font=f, fill="#" + a.get("ink", "2a2420"), anchor="mm")
        elif kind in ("button", "toggle") and "img" in a:
            on = kind == "toggle" and eng.get(a["key"]) in ("1", "ON")
            p = a["img_on"] if on else a["img"]
            fr = Image.open(os.path.join(VST, p)).convert("RGBA")
            if fr.size[1] > int(a.get("h", fr.size[1])) * 1.5: fr = fr.crop((0, 0, fr.size[0], fr.size[1] // 2))
            img.alpha_composite(fr, (cx - fr.size[0] // 2, cy - fr.size[1] // 2))
        elif kind == "list":
            x, y, w_, th, gap = int(a["x"]), int(a["y"]) - YOFF, int(a["w"]), int(a["th"]), int(a["gap"])
            f = ImageFont.truetype(FONTS + "TitilliumWeb-Bold.ttf", int(a.get("tsize", 24)))
            key = a["key"]
            cols, rows = int(a.get("cols", 1)), int(a["rows"])
            tw = (w_ - (cols - 1) * gap) // cols
            for t in range(cols * rows):
                r, c = divmod(t, cols)
                n = (rows - 1 - r) * cols + c + 1 if a.get("order") == "pads" else t + 1
                on = eng.get("%s_%d_on" % (key, n)) == "1"
                im = Image.open(os.path.join(VST, a["img_on"] if on else a["img"])).convert("RGBA")
                if im.size[1] > th * 1.5: im = im.crop((0, 0, im.size[0], im.size[1] // 2))
                if im.size != (tw, th): im = im.resize((tw, th), Image.LANCZOS)
                xx, yy = x + c * (tw + gap), y + r * (th + gap)
                img.alpha_composite(im, (xx, yy))
                ImageDraw.Draw(img).text((xx + int(a.get("tx", 20)), yy + th // 2), eng.get("%s_%d" % (key, n)), font=f, fill="#" + a.get("tcolor", "ffffff"), anchor="lm")
        elif kind == "enum_h":
            opts = POPTS.get(a["key"], [])
            sw, sh_ = int(a["sw"]), int(a["sh"])
            cur = eng.get(a["key"])
            x0 = cx - sw * len(opts) // 2
            f = ImageFont.truetype(FONTS + "TitilliumWeb-Bold.ttf", 15)
            for k, o in enumerate(opts):
                on = cur in (str(k), o)
                im = Image.open(os.path.join(VST, a["img_on"] if on else a["img"])).convert("RGBA").resize((sw, sh_))
                img.alpha_composite(im, (x0 + k * sw, cy - sh_ // 2))
                ImageDraw.Draw(img).text((x0 + k * sw + sw // 2, cy), o, font=f, fill="#111111" if on else "#dddddd", anchor="mm")
        elif kind == "readout":
            key = a["key"]
            txt = eng.get(key + "_display") if key in ("ir_file", "style") or re.match(r"(s\d_(case|p\d)|k\d+|c\d+)$", key) else eng.get(key)
            if key in ("x", "y"): txt = eng.get(key + "_display")
            if key in POPTS and txt.strip().lstrip("-").isdigit() and 0 <= int(txt) < len(POPTS[key]): txt = POPTS[key][int(txt)]
            if not txt.strip(): continue
            size = int(a.get("tsize", 16)); wt = int(a.get("tweight", 400))
            f = ImageFont.truetype(FONTS + ("TitilliumWeb-Bold.ttf" if wt >= 700 else "TitilliumWeb-SemiBold.ttf"), size)
            w = int(a["w"]); col = "#" + a.get("tcolor", "ffffff")
            d = ImageDraw.Draw(img)
            al = a.get("talign", "center")
            x = cx - w // 2 if al == "left" else cx + w // 2 if al == "right" else cx
            anchor = {"left": "lm", "right": "rm"}.get(al, "mm")
            d.text((x, cy), txt, font=f, fill=col, anchor=anchor)
    return img.convert("RGB")

def main():
    exe, data, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    tabs = parse_layout()
    eng = Engine(exe, data)
    idx = {}
    import json
    if not os.environ.get("MOCK_ALL"):
        browse = json.load(open(os.path.join(ROOT, "vst", "build", "browse.json")))
        idx = {x["name"]: x["index"] for x in browse}
    if "PEDAL" in tabs and "INFO" in tabs:   # Z-Boutique: one pedal's page and its INFO
        tag = sys.argv[4] if len(sys.argv) > 4 else ""
        eng.set("pedal", os.environ.get("MOCK_PEDAL", "0"))
        for kv in os.environ.get("MOCK_SET", "").split():
            k, v = kv.split("="); eng.set(k, v)
        eng.play(8)
        render(eng, tabs["PEDAL"]).save(os.path.join(out, "mock_pedal%s.png" % tag))
        if os.environ.get("MOCK_INFO"): render(eng, tabs["INFO"]).save(os.path.join(out, "mock_info%s.png" % tag))
        print("wrote", out); return
    if os.environ.get("MOCK_ALL"):   # any plugin: every tab after MOCK_SET (k=v ...)
        import time
        for kv in os.environ.get("MOCK_SET", "").split():
            k, v = kv.split("="); eng.set(k, v)
        for _ in range(6): time.sleep(0.1); eng.play(20)
        tag = sys.argv[4] if len(sys.argv) > 4 else ""
        for name, items in tabs.items():
            render(eng, items).save(os.path.join(out, "mock_%s%s.png" % (name.lower().replace(" ", "_"), tag)))
        print("wrote", out); return
    if "PAD" in tabs:   # Z-XY Pad: the pad page with a preset picked and a square touched, and the effects page
        import time
        eng.set("preset", os.environ.get("MOCK_PRESET", "0")); eng.play(4)
        for kv in os.environ.get("MOCK_SET", "").split():
            k, v = kv.split("="); eng.set(k, v)
        for _ in range(8): time.sleep(0.15); eng.play(40)
        tag = sys.argv[4] if len(sys.argv) > 4 else ""
        render(eng, tabs["PAD"]).save(os.path.join(out, "mock_pad%s.png" % tag))
        render(eng, tabs["EFFECTS"]).save(os.path.join(out, "mock_fx%s.png" % tag)); print("wrote", out); return
    if list(tabs) == ["EFFECT"]:   # Z-FX-Nano: one effect
        import time
        eng.set("s1_sel", os.environ.get("MOCK_SEL", "129")); eng.play(4)
        for _ in range(8): time.sleep(0.15); eng.play(4)
        render(eng, tabs["EFFECT"]).save(os.path.join(out, "mock_nano%s.png" % (sys.argv[4] if len(sys.argv) > 4 else ""))); print("wrote", out); return
    if "CHAIN" in tabs:   # Z-FX-Nano-4: the front page with a chain picked, and one slot's editor
        import time
        eng.set("preset", os.environ.get("MOCK_PRESET", "0")); eng.play(4)
        for _ in range(8): time.sleep(0.15); eng.play(4)
        tag = sys.argv[4] if len(sys.argv) > 4 else ""
        render(eng, tabs["CHAIN"]).save(os.path.join(out, "mock_chain%s.png" % tag))
        render(eng, tabs["EFFECTS"], bank="SLOT %s" % os.environ.get("MOCK_UNIT", "1")).save(os.path.join(out, "mock_slot%s.png" % tag)); print("wrote", out); return
    picks = sys.argv[4].split(",") if len(sys.argv) > 4 else ["Noir Sunn", "Solo 100", "TwinVerb", "VinylDust"]
    for s, nm in enumerate(picks, 1):
        eng.set("s%d_sel" % s, idx[nm]); eng.set("s%d_on" % s, 1)
    eng.set("s3_k1", "0.3")   # pedal 3: a knob turned -- back on its knob page
    eng.play(4)
    import time
    for _ in range(6): time.sleep(0.15); eng.play(4)   # 4.0 rebuild: the worker attaches memory, then loads each pedal's IR
    tag = sys.argv[5] if len(sys.argv) > 5 else ""
    if "QUAD" in tabs:   # Z-Quad: the front page and slot 1
        render(eng, tabs["QUAD"]).save(os.path.join(out, "mock_quad%s.png" % tag))
        render(eng, tabs["EFFECTS"], bank="SLOT %s" % os.environ.get("MOCK_UNIT", "1")).save(os.path.join(out, "mock_slot%s.png" % tag)); print("wrote", out); return
    if "RACK" in tabs:   # Z-FX: the rack and unit 1
        render(eng, tabs["RACK"]).save(os.path.join(out, "mock_rack%s.png" % tag))
        render(eng, tabs["EDIT"], bank="UNIT %s" % os.environ.get("MOCK_UNIT", "1")).save(os.path.join(out, "mock_unit%s.png" % tag)); print("wrote", out); return
    for half in ("1-4", "5-8"):   # 4.0: PEDALS 1-4 / 5-8; EFFECTS: one sub-page per pedal
        render(eng, tabs["PEDALS"], bank="PEDALS %s" % half).save(os.path.join(out, "mock_pedals%s%s.png" % (half[0], tag)))
    for n in (1, 2, 3, 4):
        render(eng, tabs["EFFECTS"], bank="FX %d" % n).save(os.path.join(out, "mock_effects_fx%d%s.png" % (n, tag)))
    print("wrote", out)

if __name__ == "__main__":
    main()
