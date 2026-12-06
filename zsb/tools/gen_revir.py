#!/usr/bin/env python3
"""gen_revir.py -- the IR Verb's 100 impulse responses, synthesized from scratch (so they are free to ship):
rooms, chambers, halls, plates, springs and odd spaces. Each IR is stereo, 44.1 kHz, 16-bit, 0.37 s long: the IR Verb
convolves the first 186 ms and continues the room with its own tail, matched to the numbers in each file's ZRV1
chunk (RT60, the level where the convolution stops, brightness), measured here on the full synthesized decay.

How one is made: sparse early reflections (an image-source-like scatter for the room's size), then a late tail of
decorrelated noise shaped in six octave bands, each with its own RT60 (lows and highs decay differently), with a
diffusion build-up. Plates skip the reflections and build instantly and bright; springs are a click through a chain
of dispersive all-passes, repeating at the spring's round trip; odd spaces add flutter, resonances or slap echoes.
Writes data/ReverbIR/NNN Name.wav and src/revir.h (the names the knob shows).
"""
import os, struct, zlib
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data", "ReverbIR")
SR = 44100
KEEP = 16384           # samples per file
CONV = 8192            # what the IR Verb convolves
BANDS = [125, 250, 500, 1000, 2000, 4000, 8000]

# name, kind, size (m, sets reflections), rt60 (mid, s), low x, high x, predelay ms, build ms, bright (0..1), extra
SPACES = [
    # rooms
    ("Booth", "room", 2.0, 0.18, 1.1, 0.6, 1, 2, 0.5, {}), ("VocalBth", "room", 2.5, 0.25, 1.1, 0.6, 1, 3, 0.55, {}),
    ("DrumRoom", "room", 5.0, 0.45, 1.2, 0.7, 2, 6, 0.6, {}), ("StudioA", "room", 7.0, 0.6, 1.15, 0.65, 3, 8, 0.55, {}),
    ("StudioB", "room", 5.5, 0.5, 1.1, 0.7, 2, 6, 0.5, {}), ("LiveRoom", "room", 9.0, 0.9, 1.1, 0.7, 4, 12, 0.6, {}),
    ("WoodRoom", "room", 6.0, 0.7, 1.25, 0.55, 3, 8, 0.4, {}), ("StoneRm", "room", 6.0, 1.1, 1.0, 0.85, 3, 8, 0.75, {}),
    ("Garage", "room", 7.0, 1.0, 1.0, 0.8, 3, 6, 0.7, {"flutter": 0.25}), ("Basement", "room", 6.0, 0.8, 1.4, 0.5, 3, 8, 0.35, {}),
    ("Kitchen", "room", 4.0, 0.6, 1.0, 0.9, 2, 4, 0.8, {}), ("Bedroom", "room", 3.5, 0.35, 1.2, 0.45, 2, 4, 0.35, {}),
    ("Classrm", "room", 8.0, 0.9, 1.1, 0.75, 4, 10, 0.6, {}), ("Bathroom", "room", 2.5, 0.9, 0.9, 1.0, 1, 2, 0.9, {"flutter": 0.3}),
    ("Closet", "room", 1.5, 0.12, 1.2, 0.4, 0, 1, 0.3, {}), ("Lounge", "room", 8.0, 0.7, 1.3, 0.6, 4, 12, 0.45, {}),
    # chambers
    ("EchoChmb", "chamber", 6.0, 1.6, 1.1, 0.75, 4, 10, 0.65, {}), ("ConcChmb", "chamber", 7.0, 2.2, 1.0, 0.8, 5, 12, 0.7, {}),
    ("TileChmb", "chamber", 5.0, 1.8, 0.9, 0.95, 3, 8, 0.85, {}), ("Stairwel", "chamber", 4.0, 2.4, 1.0, 0.8, 2, 6, 0.7, {"flutter": 0.4}),
    ("Chamber1", "chamber", 6.0, 1.3, 1.1, 0.7, 4, 10, 0.6, {}), ("Chamber2", "chamber", 8.0, 1.9, 1.15, 0.7, 6, 14, 0.6, {}),
    ("DarkChmb", "chamber", 7.0, 2.0, 1.3, 0.45, 5, 12, 0.3, {}), ("BrtChmb", "chamber", 6.0, 1.7, 0.9, 1.0, 4, 10, 0.9, {}),
    ("WellChmb", "chamber", 3.0, 2.8, 1.0, 0.8, 2, 5, 0.6, {"reso": 220}), ("CaveChmb", "chamber", 9.0, 2.6, 1.2, 0.6, 8, 16, 0.5, {}),
    # halls
    ("SmallHal", "hall", 14.0, 1.4, 1.2, 0.65, 10, 20, 0.55, {}), ("Recital", "hall", 18.0, 1.8, 1.2, 0.6, 14, 25, 0.5, {}),
    ("Concert", "hall", 26.0, 2.2, 1.25, 0.6, 20, 30, 0.55, {}), ("OperaHse", "hall", 28.0, 1.7, 1.15, 0.55, 22, 30, 0.45, {}),
    ("BigHall", "hall", 34.0, 2.8, 1.3, 0.55, 26, 35, 0.5, {}), ("Ballroom", "hall", 22.0, 1.9, 1.1, 0.7, 18, 25, 0.65, {}),
    ("Theater", "hall", 20.0, 1.5, 1.1, 0.55, 15, 22, 0.4, {}), ("Church", "hall", 30.0, 3.5, 1.2, 0.6, 22, 35, 0.55, {}),
    ("Chapel", "hall", 16.0, 2.4, 1.15, 0.65, 12, 20, 0.6, {}), ("Cathedrl", "hall", 50.0, 6.0, 1.3, 0.55, 40, 60, 0.5, {}),
    ("Basilica", "hall", 45.0, 5.0, 1.25, 0.6, 35, 50, 0.55, {}), ("Auditrm", "hall", 30.0, 2.0, 1.2, 0.6, 22, 30, 0.5, {}),
    ("Arena", "hall", 60.0, 3.2, 1.2, 0.6, 50, 60, 0.55, {}), ("Stadium", "hall", 90.0, 4.0, 1.1, 0.55, 80, 80, 0.5, {"slap": 0.3}),
    ("Atrium", "hall", 25.0, 2.6, 1.0, 0.85, 18, 25, 0.8, {}), ("Museum", "hall", 24.0, 2.3, 1.05, 0.8, 18, 25, 0.75, {}),
    # plates
    ("Plate140", "plate", 0, 2.2, 0.9, 0.9, 0, 0, 0.85, {}), ("GoldPlat", "plate", 0, 2.6, 1.0, 0.85, 0, 0, 0.8, {}),
    ("BrtPlate", "plate", 0, 1.8, 0.85, 1.05, 0, 0, 1.0, {}), ("DarkPlat", "plate", 0, 2.4, 1.1, 0.6, 0, 0, 0.45, {}),
    ("TinPlate", "plate", 0, 1.2, 0.7, 1.0, 0, 0, 1.0, {"reso": 1800}), ("VoxPlate", "plate", 0, 1.6, 0.85, 0.9, 10, 0, 0.85, {}),
    ("DrumPlat", "plate", 0, 1.0, 0.9, 0.85, 0, 0, 0.8, {}), ("LongPlat", "plate", 0, 4.0, 1.0, 0.85, 0, 0, 0.8, {}),
    ("ShrtPlat", "plate", 0, 0.7, 0.9, 0.85, 0, 0, 0.8, {}), ("VintPlat", "plate", 0, 2.0, 1.0, 0.7, 0, 0, 0.6, {}),
    ("Steel", "plate", 0, 3.0, 0.8, 1.0, 0, 0, 0.95, {"reso": 2600}), ("BrassPlt", "plate", 0, 2.3, 0.9, 0.8, 0, 0, 0.75, {"reso": 900}),
    ("FoilPlat", "plate", 0, 1.4, 0.7, 1.1, 0, 0, 1.0, {}), ("Plate 5s", "plate", 0, 5.0, 1.0, 0.8, 0, 0, 0.8, {}),
    # springs
    ("Spring2", "spring", 0, 2.0, 1.0, 0.7, 0, 0, 0.6, {"trip": 0.033}), ("Spring3", "spring", 0, 2.6, 1.0, 0.7, 0, 0, 0.6, {"trip": 0.041}),
    ("TankDry", "spring", 0, 1.2, 1.0, 0.6, 0, 0, 0.5, {"trip": 0.029}), ("TankWet", "spring", 0, 3.2, 1.0, 0.7, 0, 0, 0.65, {"trip": 0.037}),
    ("Surf", "spring", 0, 2.8, 0.9, 0.85, 0, 0, 0.8, {"trip": 0.031}), ("DubSprng", "spring", 0, 3.8, 1.1, 0.6, 0, 0, 0.45, {"trip": 0.045}),
    ("Boing", "spring", 0, 2.2, 1.0, 0.8, 0, 0, 0.75, {"trip": 0.052}), ("ShortSpr", "spring", 0, 1.0, 1.0, 0.7, 0, 0, 0.6, {"trip": 0.025}),
    ("LongSpr", "spring", 0, 4.5, 1.0, 0.7, 0, 0, 0.6, {"trip": 0.047}), ("Twang", "spring", 0, 1.8, 0.8, 1.0, 0, 0, 0.9, {"trip": 0.028}),
    # odd spaces
    ("Cave", "hall", 30.0, 4.0, 1.3, 0.5, 30, 40, 0.4, {"slap": 0.2}), ("Grotto", "chamber", 12.0, 3.0, 1.2, 0.6, 10, 20, 0.5, {"reso": 160}),
    ("Canyon", "odd", 200.0, 3.0, 1.1, 0.5, 120, 60, 0.4, {"slap": 0.6}), ("Tunnel", "odd", 6.0, 3.5, 1.0, 0.7, 4, 10, 0.6, {"flutter": 0.6}),
    ("Pipe", "odd", 1.0, 2.0, 0.8, 0.9, 1, 1, 0.8, {"reso": 330, "flutter": 0.5}), ("Tank", "odd", 3.0, 3.5, 0.8, 1.0, 2, 3, 0.9, {"reso": 640}),
    ("Silo", "odd", 8.0, 6.0, 1.0, 0.8, 6, 12, 0.7, {"flutter": 0.45}), ("Dome", "hall", 30.0, 5.0, 1.0, 0.85, 25, 40, 0.8, {"flutter": 0.35}),
    ("Parking", "chamber", 20.0, 2.5, 1.0, 0.85, 12, 18, 0.8, {}), ("Subway", "odd", 15.0, 2.8, 1.1, 0.7, 10, 15, 0.65, {"flutter": 0.3}),
    ("Sewer", "odd", 4.0, 3.0, 1.2, 0.6, 3, 6, 0.5, {"flutter": 0.5, "reso": 120}), ("Well", "odd", 2.0, 2.5, 1.0, 0.8, 2, 4, 0.7, {"flutter": 0.7}),
    ("Forest", "odd", 40.0, 0.9, 1.0, 0.5, 20, 40, 0.4, {"sparse": 1}), ("Valley", "odd", 150.0, 2.0, 1.0, 0.5, 90, 60, 0.35, {"slap": 0.45, "sparse": 1}),
    ("Hangar", "hall", 60.0, 5.5, 1.1, 0.7, 45, 60, 0.6, {}), ("Warehse", "hall", 35.0, 3.2, 1.0, 0.75, 25, 35, 0.65, {}),
    ("Factory", "hall", 30.0, 2.6, 0.95, 0.85, 20, 30, 0.75, {"reso": 480}), ("Gym", "hall", 28.0, 2.4, 1.0, 0.85, 20, 25, 0.75, {"flutter": 0.3}),
    ("Pool", "hall", 25.0, 3.0, 0.9, 0.95, 18, 25, 0.85, {}), ("Car", "room", 1.5, 0.08, 1.4, 0.5, 0, 1, 0.4, {"reso": 140}),
    ("Elevator", "room", 2.0, 0.3, 1.0, 0.85, 1, 2, 0.7, {"flutter": 0.4}), ("Shower", "room", 1.8, 0.7, 0.9, 1.0, 1, 1, 0.9, {"reso": 520}),
    ("Vault", "chamber", 10.0, 4.5, 1.1, 0.7, 8, 15, 0.6, {}), ("Crypt", "chamber", 7.0, 3.0, 1.3, 0.5, 6, 12, 0.4, {}),
    ("GatedRev", "gated", 10.0, 0.0, 1.0, 0.8, 2, 2, 0.7, {"gate": 0.28}), ("Reverse", "reverse", 10.0, 0.0, 1.0, 0.8, 0, 0, 0.7, {"len": 0.35}),
    ("NonLin", "gated", 12.0, 0.0, 1.0, 0.9, 2, 2, 0.8, {"gate": 0.18}), ("Bloom", "hall", 40.0, 7.0, 1.1, 0.65, 30, 250, 0.6, {}),
    ("Infinite", "hall", 40.0, 12.0, 1.0, 0.75, 30, 120, 0.6, {}), ("Ambience", "room", 6.0, 0.35, 1.0, 0.85, 1, 2, 0.7, {}),
    ("Air", "room", 9.0, 0.25, 0.9, 1.0, 2, 3, 1.0, {}), ("Dungeon", "chamber", 9.0, 3.6, 1.3, 0.45, 8, 14, 0.35, {}),
    ("Glacier", "hall", 40.0, 4.5, 0.9, 1.0, 30, 40, 0.95, {"flutter": 0.2}), ("Abyss", "hall", 80.0, 9.0, 1.4, 0.4, 70, 90, 0.3, {}),
]
assert len(SPACES) == 100, len(SPACES)
assert len({s[0] for s in SPACES}) == 100

def band_noise(n, rng, rts, build, bright):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for b, fc in enumerate(BANDS):
        lo, hi = fc / np.sqrt(2), min(fc * np.sqrt(2), SR / 2 - 100)
        sos = signal.butter(2, [lo, hi], "bandpass", fs=SR, output="sos")
        nz = signal.sosfilt(sos, rng.standard_normal(n))
        rt = rts[b]
        w = 1.0 if fc < 4000 else (0.4 + 0.6 * bright)
        out += nz * np.exp(-6.9078 * t / max(rt, 0.02)) * w
    if build > 0: out *= 1.0 - np.exp(-t / (build / 1000.0))
    return out

def make(sp, seed):
    name, kind, size, rt, lowx, highx, pre, build, bright, ex = sp
    rng = np.random.default_rng(seed)
    if kind == "gated": rt = 0.6
    if kind == "reverse": rt = 0.8
    n = int(SR * min(max(rt * 1.3, 0.6), 14.0))
    rts = [rt * (lowx if fc <= 250 else highx if fc >= 4000 else 1.0 + (lowx - 1.0) * 0.4 if fc == 500 else 1.0 + (highx - 1.0) * 0.5 if fc == 2000 else 1.0) for fc in BANDS]
    chans = []
    for c in range(2):
        late = band_noise(n, rng, rts, build if kind not in ("plate", "spring") else 1.5, bright)
        y = np.zeros(n)
        p0 = int(pre * SR / 1000)
        if kind in ("room", "chamber", "hall", "odd"):
            # early reflections: arrivals spread over the room's first ~3 crossings, sparser and quieter as they spread
            span = max(0.004, size * 3.0 / 343.0)
            k = int(12 + size * (1.5 if not ex.get("sparse") else 0.3))
            for i in range(k):
                d = p0 + int(rng.uniform(0.0, span) ** 1.3 / span ** 0.3 * SR)
                if d < n: y[d] += rng.choice([-1, 1]) * rng.uniform(0.3, 1.0) * (1.0 - 0.7 * (d - p0) / (span * SR + 1)) * 0.9
            y[p0] += 0.0
            y = signal.sosfilt(signal.butter(1, 2500 + 9000 * bright, "low", fs=SR, output="sos"), y)
            late_start = p0 + int(span * SR * 0.3)
            late = np.concatenate([np.zeros(min(late_start, n)), late[: n - min(late_start, n)]])
            y += late * (0.5 if kind == "room" else 0.65)
        elif kind == "plate":
            y = late * 0.8
            if p0: y = np.concatenate([np.zeros(p0), y[: n - p0]])
        elif kind == "spring":
            trip = ex["trip"]
            click = np.zeros(n); click[0] = 1.0
            # dispersion: a cascade of first-order all-passes (high frequencies arrive first, the chirp)
            a = 0.62
            for _ in range(60): click = signal.lfilter([a, 1.0], [1.0, a], click)
            y = np.zeros(n)
            g = 10 ** (-3.0 * trip / rt)
            for r in range(int(rt / trip * 1.3)):
                o = int(r * trip * SR * (1.0 + 0.01 * c)) + c * 37
                if o >= n: break
                y[o:] += click[: n - o] * (g ** r) * (1 if r % 2 == 0 else -0.8)
            y = signal.sosfilt(signal.butter(2, [300, 4500 + 3000 * bright], "bandpass", fs=SR, output="sos"), y)
            y += late * 0.12
        elif kind == "gated":
            g = ex["gate"]; t = np.arange(n) / SR
            env = np.where(t < g, 1.0, np.exp(-(t - g) / 0.012))
            y = band_noise(n, rng, [5.0] * 7, 3, bright) * env
        elif kind == "reverse":
            ln = ex["len"]; t = np.arange(n) / SR
            env = np.where(t < ln, (t / ln) ** 2, np.exp(-(t - ln) / 0.006))
            y = band_noise(n, rng, [5.0] * 7, 1, bright) * env
        if ex.get("flutter"):
            # flutter echo between two parallel walls: a feedback comb
            d = int(SR * max(size, 1.5) * 2 / 343.0 * 0.5) + c * 7
            b = np.zeros(d + 1); b[0] = 1.0
            aa = np.zeros(d + 1); aa[0] = 1.0; aa[d] = -ex["flutter"] * 0.8
            y = signal.lfilter(b, aa, y)
        if ex.get("reso"):
            f = ex["reso"]
            bb, aa = signal.iirpeak(f * (1.0 + 0.02 * c), 8.0, fs=SR)
            y = y + signal.lfilter(bb, aa, y) * 2.5
        if ex.get("slap"):
            d = int(SR * size * 2 / 343.0)
            if d < n:
                e = np.zeros(n); e[d:] = y[: n - d] * ex["slap"]
                y = y + signal.sosfilt(signal.butter(1, 3000, "low", fs=SR, output="sos"), e)
        y[:4] *= np.linspace(0, 1, 4)
        chans.append(y)
    y = np.stack(chans, 1)
    return y, rts[3]

def measure(ch):
    """numbers the IR Verb reads: normalise like ir_load_rev (unit energy over the shipped part), RT60 from the full
    decay (Schroeder, -5..-25 dB), the tail rms where the convolution stops, brightness of that tail"""
    part = ch[:KEEP]
    g = 1.0 / np.sqrt(np.sum(part ** 2) + 1e-20)
    full = ch * g
    edc = np.cumsum((full ** 2)[::-1])[::-1]; edc /= edc[0]
    db = 10 * np.log10(edc + 1e-30)
    i5 = np.argmax(db <= -5); i25 = np.argmax(db <= -25)
    rt = (i25 - i5) / SR * 3.0 if i25 > i5 else 0.5
    w = full[CONV - 441:CONV]
    tail = float(np.sqrt(np.mean(w ** 2))) if len(full) > CONV else 0.0
    d = np.diff(w)
    bright = float(np.sum(d ** 2) / (2 * np.sum(w ** 2) + 1e-20))
    return rt, tail, bright

def write_wav(path, y, zrv):
    y = y[:KEEP]
    if len(y) < KEEP: y = np.concatenate([y, np.zeros((KEEP - len(y), 2))])
    pk = np.max(np.abs(y)); y = y / pk * 0.89
    pcm = (y * 32767).astype("<i2").tobytes()
    fmt = struct.pack("<HHIIHH", 1, 2, SR, SR * 4, 4, 16)
    z = struct.pack("<3f", *zrv)
    body = b"WAVE" + b"fmt " + struct.pack("<I", 16) + fmt + b"ZRV1" + struct.pack("<I", 12) + z + b"data" + struct.pack("<I", len(pcm)) + pcm
    open(path, "wb").write(b"RIFF" + struct.pack("<I", len(body)) + body)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".wav"): os.remove(os.path.join(OUT, f))
    names = []
    for i, sp in enumerate(SPACES):
        y, rtm = make(sp, 1000 + zlib.crc32(sp[0].encode()) % 100000)
        rl, tl, bl = measure(y[:, 0]); rr, tr, br = measure(y[:, 1])
        zrv = (0.5 * (rl + rr), 0.5 * (tl + tr), 0.5 * (bl + br))
        if sp[1] in ("gated", "reverse"): zrv = (0.3, 0.0, zrv[2])   # nothing after the convolution
        write_wav(os.path.join(OUT, "%03d %s.wav" % (i + 1, sp[0])), y, zrv)
        names.append(sp[0])
        print("%03d %-9s rt %.2f s  tail %.4f  bright %.2f" % (i + 1, sp[0], *zrv))
    with open(os.path.join(ROOT, "src", "revir.h"), "w") as f:
        f.write("/* generated by tools/gen_revir.py: the IR Verb's 100 spaces (data/RevIR, in this order) */\n#pragma once\n")
        f.write("#define N_REVIR %d\nstatic const char *const REVIR_NAMES[N_REVIR] = {%s};\n" % (len(names), ", ".join('"%s"' % n for n in names)))
