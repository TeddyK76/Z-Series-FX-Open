#!/usr/bin/env python3
"""level_presets.py <data dir> -- 3.6: level-match the factory patches. Builds factory.h, plays every patch through the
engine (tests/presettest.c, the same riff each time), and moves each patch's last plain Level knob so the patch lands
near TARGET dB; a few passes, since drive stages before it are not linear. Writes tools/preset_trims.json, which
gen_factory.py applies. Run by hand after changing presets.py, then rebuild."""
import json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET, TOL = -21.0, 1.0
data = sys.argv[1]
RACK = "--rack" in sys.argv   # 4.0: Z-Rack's own list (four units)
MV = os.environ.get("MPC_VST", "/root/mpc-vst-plugins")
exe = os.path.join(ROOT, "vst", "build", "presettest_rack" if RACK else "presettest")
tp = os.path.join(ROOT, "tools", "preset_trims_rack.json" if RACK else "preset_trims.json")
trims = json.load(open(tp)) if os.path.exists(tp) else {}
for rnd in range(5):
    subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "gen_factory.py")], stderr=subprocess.DEVNULL)
    subprocess.check_call(["gcc", "-O2"] + (["-DZFX", "-DNSLOT=4", "-Izfx/vst/build"] if RACK else []) + ["-Isrc", "-Ivst/build", "-I" + MV + "/wrapper", "src/engine.c", "src/fx.c", "src/ir.c",
                           "src/json.c", "src/patch.c", "src/u_chroma.c", "src/u_terra.c", "src/ext/chroma.c", "src/ext/terra.c", "src/nam.c"] + sorted("src/boutique/" + f for f in os.listdir(os.path.join(ROOT, "src", "boutique")) if f.endswith(".c")) + ["-DZB_LIB", "-ffast-math", "tests/presettest.c", "-lm", "-lpthread", "-o", exe], cwd=ROOT)
    out = subprocess.run([exe, data], capture_output=True, text=True).stdout
    lv = json.load(open(os.path.join(ROOT, "vst", "build", "preset_levels_rack.json" if RACK else "preset_levels.json")))
    moved, off = 0, []
    for line in out.splitlines():
        m = re.match(r"\s*\d+ (.{10}) .{11} +(-?[\d.]+) dB", line)
        if not m: continue
        name, db = m.group(1).rstrip(), float(m.group(2))
        if abs(db - TARGET) <= TOL or not lv.get(name): 
            if abs(db - TARGET) > TOL: off.append((name, db))
            continue
        _, cur, mx = lv[name][:3]
        step = lv[name][4] if len(lv[name]) > 4 else 0
        exp = lv[name][5] if len(lv[name]) > 5 else 0
        if exp: new = max(5, min(90, round(cur * 10 ** ((TARGET - db) / (20 * exp)))))   # 4.5: a boutique pedal's audio-taper output knob
        elif step: new = max(0, min(mx, cur + round((TARGET - db) / step)))   # 4.0: a dB knob
        else: new = max(5, min(mx, round(cur * 10 ** ((TARGET - db) / 20))))
        if new != cur: trims[name] = new; moved += 1
        else: off.append((name, db))
    json.dump(trims, open(tp, "w"), indent=0, sort_keys=True)
    print("pass %d: %d patches moved, %d can't reach %.0f dB" % (rnd + 1, moved, len(off), TARGET))
    if not moved: break
print("off target:", ", ".join("%s %.1f" % o for o in off))
