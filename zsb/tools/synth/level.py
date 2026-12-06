#!/usr/bin/env python3
"""level.py <measured gains json> -- folds the gains the engine test measured (synth/test/zstest ... levels_raw.json)
into tools/synth/levels.json (multiplying what is there), so every cart's loudest 300 ms lands near -15 dBFS."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(HERE, "levels.json")
cur = json.load(open(p)) if os.path.exists(p) else {}
raw = json.load(open(sys.argv[1]))
out = {}
for k, g in raw.items():
    v = cur.get(k, 1.0) * g
    out[k] = round(max(0.03, min(16.0, v)), 4)
json.dump(out, open(p, "w"), indent=0, sort_keys=True)
moved = sorted(raw.items(), key=lambda kv: abs(__import__("math").log(kv[1])), reverse=True)[:5]
print("levels: %d carts; biggest corrections %s" % (len(out), ", ".join("%s x%.2f" % kv for kv in moved)))
