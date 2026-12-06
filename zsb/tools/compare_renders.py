#!/usr/bin/env python3
"""compare_renders.py <old.raw> <new.raw> <browse.json> -- per effect, how far the new render is from the old one:
the difference's level against the old signal (dB; -inf = identical) and the largest sample difference (int16 steps).
Exit status = effects over the limit (-60 dB relative, i.e. inaudible)."""
import sys, json, numpy as np
a = np.fromfile(sys.argv[1], np.int16).astype(np.float64); b = np.fromfile(sys.argv[2], np.int16).astype(np.float64)
names = [x["name"] for x in json.load(open(sys.argv[3]))]
rec = len(a) // len(names)
bad, exact, rows = 0, 0, []
for i, n in enumerate(names):
    x, y = a[i * rec:(i + 1) * rec], b[i * rec:(i + 1) * rec]
    d = x - y; e = np.sqrt(np.mean(x * x)) + 1e-9; r = np.sqrt(np.mean(d * d))
    db = 20 * np.log10(r / e) if r > 0 else -np.inf
    if r == 0: exact += 1
    rows.append((db, n, np.abs(d).max()))
    if db > -60: bad += 1
rows.sort(reverse=True)
print("%d effects: %d bit-identical, %d over -60 dB" % (len(names), exact, bad))
for db, n, mx in rows[:15]: print("  %-10s %7.1f dB  max %5d" % (n, db, mx))
sys.exit(bad)
