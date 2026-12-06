#!/usr/bin/env python3
"""level_n4.py <data dir> -- level-match Z-FX-Nano-4's chains (as tools/level_presets.py does for Z-Stomp): plays every
chain through src/nano4.c (tests/n4test.c --levels) and moves each chain's last plain level knob towards TARGET dB.
Writes tools/preset_trims_n4.json, which gen_n4_factory.py applies. Run by hand after changing presets_n4.py."""
import json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET, TOL = -21.0, 1.0
data = sys.argv[1]
MV = os.environ.get("MPC_VST", "/root/mpc-vst-plugins")
exe = os.path.join(ROOT, "nano4", "vst", "build", "n4test")
tp = os.path.join(ROOT, "tools", "preset_trims_n4.json")
trims = json.load(open(tp))
for rnd in range(5):
    subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "gen_n4_factory.py")], stdout=subprocess.DEVNULL)
    subprocess.check_call(["gcc", "-O2", "-w", "-Isrc", "-Ivst/build", "-I" + MV + "/wrapper", "src/nano4.c", "src/fx.c", "src/ir.c", "src/json.c",
                           "src/u_chroma.c", "src/u_terra.c", "src/ext/chroma.c", "src/ext/terra.c", "src/nam.c", "tests/n4test.c", "-lm", "-lpthread", "-o", exe], cwd=ROOT)
    out = subprocess.run([exe, data, "--levels"], capture_output=True, text=True).stdout
    lv = json.load(open(os.path.join(ROOT, "nano4", "vst", "build", "preset_levels.json")))
    moved, off = 0, []
    for line in out.splitlines():
        m = re.match(r"\s*\d+ (.{10}) .{11} +(-?[\d.]+) dB", line)
        if not m: continue
        name, db = m.group(1).rstrip(), float(m.group(2))
        if abs(db - TARGET) <= TOL: continue
        if not lv.get(name): off.append((name, db)); continue
        _, cur, mx = lv[name][:3]
        step = lv[name][4] if len(lv[name]) > 4 else 0
        if step: new = max(0, min(mx, cur + round((TARGET - db) / step)))
        else: new = max(5, min(mx, round(cur * 10 ** ((TARGET - db) / 20))))
        if new != cur: trims[name] = new; moved += 1
        else: off.append((name, db))
    json.dump(trims, open(tp, "w"), indent=0, sort_keys=True)
    print("pass %d: %d chains moved, %d can't reach %.0f dB" % (rnd + 1, moved, len(off), TARGET), flush=True)
    if not moved: break
print("off target:", ", ".join("%s %.1f" % o for o in off))
