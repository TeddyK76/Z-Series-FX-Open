#!/usr/bin/env python3
"""cal40.py <m40test output> -- level-match the 4.0 modules: each one's default sound lands near its kind's usual
level (drives, amps and rigs about +7 dB over a clean riff, the rest about unity). Accumulates into tools/trim40.json
(dB per module), which gen_fx.py turns into FXT (the engine applies it after the effect). Run, rebuild, run again."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from modules40 import MODS
from rb_models import MODELS
P = os.path.join(HERE, "trim40.json")
trim = json.load(open(P)) if os.path.exists(P) else {}
fam = {m["name"]: m["fam"] for m in MODS}
for m in MODELS:
    if m[2] and m[2].startswith("AM_"): fam.setdefault(m[0], "AMP")
TARGET = {"RIG": 7.0, "DRIVE": 7.0, "AMP": 7.0, "SCREAM": 7.0}
for line in open(sys.argv[1]):
    name = line[:10].strip()
    if name not in fam or "dB" not in line: continue
    db = float(line.split("dB")[0].split()[-1])
    t = TARGET.get(fam[name], 0.5)
    if name in ("ChromaChr",): t = 5.0
    if name in ("MTV Clean", "DreamHvn", "Betty"): t = 3.0
    trim[name] = round(max(-24.0, min(24.0, trim.get(name, 0.0) + (t - db))), 2)
json.dump(trim, open(P, "w"), indent=0, sort_keys=True)
print("trimmed %d modules" % len(trim))
