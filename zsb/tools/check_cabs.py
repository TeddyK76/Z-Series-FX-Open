#!/usr/bin/env python3
"""check_cabs.py <IR folder> <cabtest out.f32> <cabtest listing> -- does each picked IR sound like its file?
Compares the engine's click response with the IR (both normalised, 1/3-octave band response): the bands must agree
within 2 dB on average. Exit status = failures."""
import os, sys, re
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from curate_irs import read_wav, bands
folder, raw, listing = sys.argv[1:4]
files = sorted((os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f.lower().endswith(".wav")), key=lambda p: p.lower())
resp = np.fromfile(raw, np.float32).reshape(-1, 4096)
lines = open(listing).read().strip().splitlines()
fails = 0; worst = 0
for k, line in enumerate(lines):
    ir = read_wav(files[k])[:4096]
    y = resp[k]
    i0 = int(np.argmax(np.abs(y) > np.abs(y).max() * 0.05)); y = y[max(0, i0 - 16):][:4096]
    d = np.mean(np.abs(bands(y / (np.abs(y).max() + 1e-12)) - bands(ir / np.abs(ir).max())))
    worst = max(worst, d)
    name = os.path.splitext(os.path.basename(files[k]))[0]
    ok = d < 2.0 and np.abs(y).max() > 1e-3 and name[:20].lower() in line.lower()
    if not ok: fails += 1; print("FAIL", line, "| file", name, "| band diff %.2f dB" % d)
print("%d IRs checked through the engine, %d failed, worst band difference %.2f dB" % (len(lines), fails, worst))
sys.exit(fails)
