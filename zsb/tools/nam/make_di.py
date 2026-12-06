#!/usr/bin/env python3
"""make_di.py out.f32 [seconds] -- 4.0: a synthetic guitar/bass DI for distilling NAM captures: plucked strings
(Karplus-Strong) as single notes, power chords, open chords, palm mutes, bends and slides at many picking strengths,
plus a few quiet sine sweeps and noise bursts. 44.1 kHz mono float32, peaks about -3 dBFS."""
import sys, numpy as np
SR = 44100
rng = np.random.default_rng(7)
def ks(f, dur, vel, damp=0.996, bright=0.5):
    n = int(dur * SR); L = max(2, int(SR / f))
    buf = rng.uniform(-1, 1, L) * vel
    # pick position / brightness: a one-pole low-pass over the burst
    for i in range(1, L): buf[i] = bright * buf[i] + (1 - bright) * buf[i - 1]
    out = np.zeros(n); b = buf.copy(); j = 0
    for i in range(n):
        out[i] = b[j]; nj = (j + 1) % L
        b[j] = damp * 0.5 * (b[j] + b[nj]); j = nj
    return out
def note(f, dur, vel, mute=False):
    y = ks(f, dur, vel, damp=0.985 if mute else 0.997, bright=rng.uniform(0.3, 0.9))
    if mute: y *= np.exp(-np.arange(len(y)) / (0.06 * SR))
    return y
total = float(sys.argv[2]) if len(sys.argv) > 2 else 90.0
out = np.zeros(int(total * SR) + SR)
pos = 0
E2 = 82.41
def put(y):
    global pos
    e = min(len(out), pos + len(y)); out[pos:e] += y[:e - pos]
while pos < total * SR:
    kind = rng.integers(0, 7)
    vel = 10 ** rng.uniform(-1.6, -0.2)
    root = E2 * 2 ** (rng.integers(-5, 17) / 12)
    if kind == 0:   # single notes run
        for _ in range(rng.integers(3, 9)):
            f = root * 2 ** (rng.integers(0, 15) / 12); d = rng.uniform(0.12, 0.6)
            put(note(f, d + 0.3, vel * rng.uniform(0.6, 1.2))); pos += int(d * SR)
    elif kind == 1:   # power chord, let ring
        y = sum(note(root * r, 2.0, vel) for r in (1, 1.4983, 2))
        put(y); pos += int(rng.uniform(0.6, 1.8) * SR)
    elif kind == 2:   # palm-muted chugs
        for _ in range(rng.integers(4, 16)):
            y = sum(note(root * r, 0.25, vel, True) for r in (1, 1.4983)); put(y); pos += int(rng.uniform(0.09, 0.2) * SR)
    elif kind == 3:   # open chord strum
        y = np.zeros(int(2.5 * SR))
        for k, r in enumerate((1, 1.5, 2, 2.52, 3, 4)):
            s = note(root * r, 2.4, vel * 0.7); o = int(k * rng.uniform(0.004, 0.02) * SR); y[o:o + len(s)] += s[:len(y) - o]
        put(y); pos += int(rng.uniform(0.8, 2.0) * SR)
    elif kind == 4:   # bend / slide: a swept sine-ish tone with harmonics
        d = rng.uniform(0.5, 1.5); t = np.arange(int(d * SR)) / SR
        f = root * 2 ** (np.linspace(0, rng.uniform(-0.3, 0.3), len(t)))
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = vel * (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * np.exp(-t * 1.5)
        put(y); pos += len(y)
    elif kind == 5:   # quiet log sweep
        d = 1.5; t = np.arange(int(d * SR)) / SR
        f0, f1 = 40, 8000; ph = 2 * np.pi * f0 * d / np.log(f1 / f0) * (np.exp(t / d * np.log(f1 / f0)) - 1)
        put(vel * 0.5 * np.sin(ph)); pos += len(t)
    else:   # silence or a noise burst
        if rng.random() < 0.5: put(rng.normal(0, vel * 0.1, int(0.3 * SR)))
        pos += int(rng.uniform(0.1, 0.5) * SR)
out = out[:int(total * SR)]
out *= 0.7 / max(1e-9, np.abs(out).max())
out.astype(np.float32).tofile(sys.argv[1])
print("%s: %.1f s, rms %.1f dBFS" % (sys.argv[1], len(out) / SR, 20 * np.log10(np.sqrt(np.mean(out ** 2)))))
