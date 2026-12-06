#!/usr/bin/env python3
"""gen_ir_pack.py <out> -- Z IR Pack: 100 amp IRs and 100 cab IRs, all original.

Amp IRs are the linear voicing of a guitar or bass amp: the tone stack solved as the real circuit (nodal analysis of the
treble/bass/mid passive stack, a Baxandall, a top-cut, a tweed tone), plus the preamp coupling, a bright cap, the power
amp's presence and resonance, and the output transformer's bandwidth. An IR can't hold distortion, so these are the amp's
EQ: put them after a drive, a NAM capture or an amp model, before a cab.

Cab IRs are drawn the way Solid-Sun's own cabs are (../solidsun/tools/gen_cabs.py): a box resonance, speaker cone peaks
and dips, the cone's break-up roll-off, a mic and its place on the speaker, and the cabinet's reflection, made minimum
phase. Voicings of common cabinet and speaker types, not captures of anyone's cabinet.

Every IR is mono, 44.1 kHz, 24-bit. No two in a set are near-duplicates (checked on 1/6-octave bands, 70 Hz-10 kHz)."""
import os, struct, sys, itertools
import numpy as np

FS, NFFT = 44100, 1 << 16
F = np.fft.rfftfreq(NFFT, 1 / FS)
W = 2 * np.pi * np.maximum(F, 1e-3)

# ------------------------------------------------------------------ shared
def min_phase(db):
    mag = 10 ** (db / 20)
    full = np.concatenate([mag, mag[-2:0:-1]])
    c = np.fft.ifft(np.log(np.maximum(full, 1e-7))).real
    n = len(full); w = np.zeros(n); w[0] = 1; w[1:n // 2] = 2; w[n // 2] = 1
    return np.fft.ifft(np.exp(np.fft.fft(c * w))).real

def write_wav(p, x):
    v = np.clip(np.round(x * 8388607), -8388608, 8388607).astype(np.int32)
    b = np.zeros((len(v), 3), np.uint8); b[:, 0] = v & 255; b[:, 1] = (v >> 8) & 255; b[:, 2] = (v >> 16) & 255
    d = b.tobytes()
    h = b'RIFF' + struct.pack('<I', 36 + len(d)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, FS, FS * 3, 3, 24) + b'data' + struct.pack('<I', len(d))
    open(p, 'wb').write(h + d)

def db(h): return 20 * np.log10(np.abs(h) + 1e-12)
def peak_db(f, f0, g, q):
    x = np.log2(np.maximum(f, 1) / f0) * q * 2.0
    return g / (1 + x * x)
def hp_db(f, f0, order=1, q=0.707):
    s = 1j * f / f0
    if order == 2: return db(s * s / (s * s + s / q + 1))
    return db(s / (s + 1)) * order
def lp_db(f, f0, order=1, q=0.707):
    s = 1j * f / f0
    if order == 2: return db(1 / (s * s + s / q + 1))
    return db(1 / (s + 1)) * order
def shelf_db(f, f0, g, high=True):            # first-order shelf, g dB
    k = 10 ** (g / 20); s = 1j * f / f0
    return db((k * s + 1) / (s + 1)) if high else db((s + k) / (s + 1))

def taper(x):                                  # audio-taper pot, 0..1 knob -> 0..1 resistance share
    return (10 ** (2 * x) - 1) / 99

def bands(d):                                  # 1/6-octave bands 70 Hz - 10 kHz, level-free
    edges = 70 * 2 ** (np.arange(0, 7.16 * 6 + 1) / 6)
    v = np.array([np.mean(d[(F >= a) & (F < b)]) for a, b in zip(edges[:-1], edges[1:])])
    return v - np.mean(v)

# ------------------------------------------------------------------ amp tone stacks (solved as circuits)
def solve(nodes, comps, src, out, rs):
    """Nodal analysis at every frequency. comps: (a, b, kind, value) with kind 'R' or 'C'; node 0 is ground.
    src: the node driven through rs (the preamp's output resistance) by a 1 V source. Returns V(out)."""
    n = nodes; N = len(F)
    Y = np.zeros((N, n, n), complex); I = np.zeros((N, n), complex)
    def add(a, b, y):
        if a: Y[:, a - 1, a - 1] += y
        if b: Y[:, b - 1, b - 1] += y
        if a and b: Y[:, a - 1, b - 1] -= y; Y[:, b - 1, a - 1] -= y
    for a, b, k, v in comps:
        y = (1 / max(v, 1e-3)) * np.ones(N) if k == 'R' else 1j * W * v
        add(a, b, y)
    add(src, 0, np.ones(N) / rs); I[:, src - 1] = 1 / rs
    V = np.linalg.solve(Y, I[..., None])[..., 0]
    return V[:, out - 1]

def tmb(t, m, b, R1, R2, R3, R4, C1, C2, C3, rs=38e3, load=1e6):
    """The classic passive treble/mid/bass stack: A (input), T (treble cap to treble pot top), W (treble wiper, out),
    B (bottom of treble pot), M (between bass and mid pots), N (slope resistor to the bass and mid caps)."""
    A, T, Wp, B, M, Nn = 1, 2, 3, 4, 5, 6
    tt, bb, mm = taper(t), taper(b), m
    comps = [(A, T, 'C', C1), (T, Wp, 'R', (1 - tt) * R1 + 50), (Wp, B, 'R', tt * R1 + 50),
             (B, M, 'R', bb * R2 + 50), (M, 0, 'R', mm * R3 + 50),
             (A, Nn, 'R', R4), (Nn, B, 'C', C2), (Nn, M, 'C', C3), (Wp, 0, 'R', load)]
    return db(solve(6, comps, A, Wp, rs))

STACK = {   # R1 treble, R2 bass, R3 mid, R4 slope, C1 treble cap, C2 bass, C3 mid
    "brit":  (220e3, 1e6, 25e3, 33e3, 470e-12, 22e-9, 22e-9),
    "us":    (250e3, 1e6, 10e3, 100e3, 250e-12, 100e-9, 47e-9),
    "tweedb": (250e3, 1e6, 25e3, 56e3, 250e-12, 20e-9, 20e-9),
    "hg":    (250e3, 250e3, 25e3, 100e3, 470e-12, 22e-9, 22e-9),
    "bass":  (250e3, 1e6, 25e3, 100e3, 330e-12, 47e-9, 22e-9),
    "dark":  (250e3, 1e6, 25e3, 56e3, 100e-12, 47e-9, 22e-9),
}

def topcut(cut, bass, treb):                   # a class-A top-boost style: treble/bass stack then a top cut
    d = tmb(treb, 0.55, bass, 1e6, 1e6, 10e3, 100e3, 50e-12, 22e-9, 22e-9, rs=60e3)
    return d + lp_db(F, 22000 * (1 - 0.88 * cut) + 900)

def tweed_tone(tone):                          # a single tone control: treble bleed into the next stage
    return shelf_db(F, 1800, -14 * (1 - tone), True) + peak_db(F, 900, 2.5, 0.7) + shelf_db(F, 200, -2, False)

def baxandall(bass, treb, mid_f=None, mid_g=0, q=1.0):
    d = shelf_db(F, 250, (bass - 0.5) * 30, False) + shelf_db(F, 2500, (treb - 0.5) * 30, True)
    if mid_f: d += peak_db(F, mid_f, mid_g, q)
    return d

def power(d, low=45, lo_ord=2, high=9000, pres=0.0, res=0.0, res_f=95, bright=0.0, tight=0.0):
    """coupling and transformer bandwidth, bright cap, presence (feedback high shelf), resonance (feedback low peak)"""
    d = d + hp_db(F, low, 2, 0.75 if lo_ord == 2 else 0.707) + lp_db(F, high, 2, 0.6)
    if bright: d += shelf_db(F, 2800, bright, True)
    if pres: d += peak_db(F, 4200, pres * 6, 0.55)
    if res: d += peak_db(F, res_f, res * 6, 1.1)
    if tight: d += hp_db(F, 60 + tight * 140, 1)
    return d

def k3(s): return [int(c) / 10 for c in s]     # "573" -> 0.5, 0.7, 0.3

AMPS = []   # (group, name, db curve)
def amp(group, name, d): AMPS.append((group, name, d))

# 01 Brit Classic: non-master plexi-era voicing
for nm, s, br, pr in [("Bright Ch", "585", 4, 0.2), ("Normal Ch", "466", 0, 0.1), ("Jumped", "675", 2, 0.3),
                       ("Mids Up", "4a5", 1, 0.2), ("Scooped", "737", 1, 0.4), ("Dark Room", "357", 0, 0.0),
                       ("Treble Up", "954", 3, 0.5), ("Bass Up", "549", 0, 0.2), ("Edge", "846", 2, 0.6),
                       ("Full Up", "aaa", 2, 0.5)]:
    t, m, b = k3(s.replace("a", "9"))
    amp("01 Brit Classic", "Brit Classic %s %s" % (nm, s.upper()), power(tmb(t, m, b, *STACK["brit"]), 55, high=8500, pres=pr, bright=br))
# 02 Brit Modern: master volume, tighter low end before the drive, more presence
for nm, s, pr, rs, ti in [("Crunch", "575", 0.4, 0.2, 0.3), ("Lead", "664", 0.5, 0.3, 0.5), ("Lead Tight", "754", 0.6, 0.2, 0.8),
                           ("Lead Fat", "566", 0.3, 0.6, 0.3), ("Hot Mid", "582", 0.4, 0.2, 0.6), ("Chug", "747", 0.5, 0.7, 0.5),
                           ("Smooth", "456", 0.2, 0.3, 0.4), ("Cutting", "963", 0.8, 0.2, 0.7), ("Thick", "478", 0.3, 0.8, 0.2),
                           ("Solo", "593", 0.6, 0.1, 0.6)]:
    t, m, b = k3(s)
    amp("02 Brit Modern", "Brit Modern %s %s" % (nm, s), power(tmb(t, m, b, *STACK["brit"]), 70, high=9500, pres=pr, res=rs, tight=ti))
# 03 US Clean: the scooped clean stack, bright switch, big transformer
for nm, s, br in [("Normal", "636", 0), ("Bright", "636", 6), ("Sparkle", "835", 7), ("Warm", "448", 0), ("Glassy", "925", 5),
                  ("Mid Push", "675", 2), ("Jazz", "347", 0), ("Funk", "754", 4), ("Surf", "846", 5), ("Country", "933", 6)]:
    t, m, b = k3(s)
    amp("03 US Clean", "US Clean %s %s" % (nm, s), power(tmb(t, m, b, *STACK["us"]), 40, high=11000, bright=br))
# 04 Tweed: one tone knob, small transformer, early break-up voicing
for i, (nm, tone, low, hi) in enumerate([("Tone 2", 0.2, 70, 6500), ("Tone 4", 0.4, 70, 6500), ("Tone 6", 0.6, 70, 7000),
                                          ("Tone 8", 0.8, 75, 7500), ("Tone 10", 1.0, 75, 8000), ("Big Box 4", 0.4, 50, 7000),
                                          ("Big Box 7", 0.7, 50, 7500), ("Small Box 5", 0.5, 110, 5800), ("Small Box 8", 0.8, 110, 6200),
                                          ("4x10 Bass Style", 0.55, 45, 7000)]):
    d = tweed_tone(tone)
    if i == 9: d = tmb(0.6, 0.6, 0.55, *STACK["tweedb"]) + 0.0
    amp("04 Tweed", "Tweed %s" % nm, power(d, low, 1, high=hi))
# 05 US High Gain: treble-first stack, graphic EQ curves, tight front end
for nm, s, eq, ti, pr in [("Rhythm", "656", [(80, 3, 1), (240, 0, 1), (750, -4, 1), (2200, 2, 1), (6600, 3, 1)], 0.6, 0.4),
                           ("V Scoop", "747", [(80, 5, 1), (240, 1, 1), (750, -7, 1), (2200, 3, 1), (6600, 5, 1)], 0.7, 0.5),
                           ("Lead", "575", [(80, 1, 1), (240, 0, 1), (750, 1, 1), (2200, 2, 1), (6600, 1, 1)], 0.5, 0.3),
                           ("Tight Djent", "854", [(80, -2, 1), (240, -1, 1), (750, -2, 1), (2200, 4, 1), (6600, 3, 1)], 1.0, 0.6),
                           ("Doom Scoop", "568", [(80, 6, 1), (240, 3, 1), (750, -6, 1), (2200, 0, 1), (6600, -2, 1)], 0.2, 0.2),
                           ("Modern Recto", "646", [(80, 3, 1), (240, -1, 1), (750, -3, 1), (2200, 3, 1), (6600, 2, 1)], 0.6, 0.6),
                           ("Mid Lead", "583", [(80, 0, 1), (240, 1, 1), (750, 3, 1), (2200, 1, 1), (6600, -1, 1)], 0.5, 0.2),
                           ("Bright Chug", "936", [(80, 2, 1), (240, 0, 1), (750, -3, 1), (2200, 2, 1), (6600, 5, 1)], 0.8, 0.7),
                           ("Dark Chug", "347", [(80, 4, 1), (240, 2, 1), (750, -2, 1), (2200, -1, 1), (6600, -3, 1)], 0.6, 0.1),
                           ("Flat EQ", "555", [], 0.5, 0.4)]:
    t, m, b = k3(s)
    d = tmb(t, m, b, *STACK["hg"])
    for f0, g, q in eq: d = d + peak_db(F, f0, g, 1.1)
    amp("05 US High Gain", "US High Gain %s %s" % (nm, s), power(d, 60, high=9000, pres=pr, res=0.4, tight=ti))
# 06 Class-A Top Cut: chime, cut control
for nm, cut, bs, tr in [("Cut 0", 0.0, 0.5, 0.6), ("Cut 3", 0.3, 0.5, 0.6), ("Cut 5", 0.5, 0.5, 0.6), ("Cut 7", 0.7, 0.5, 0.6),
                        ("Chime", 0.15, 0.4, 0.9), ("Jangle", 0.25, 0.3, 0.8), ("Round", 0.55, 0.7, 0.4), ("Brit Pop", 0.35, 0.45, 0.75),
                        ("Dark Top Boost", 0.6, 0.6, 0.3), ("Bass Heavy", 0.4, 0.9, 0.5)]:
    amp("06 Class-A Top Cut", "Class-A %s" % nm, power(topcut(cut, bs, tr) + peak_db(F, 1800, 2.0, 0.8), 70, 1, high=10000))
# 07 Modern Active: Baxandall with a sweepable mid
for nm, b_, t_, mf, mg in [("Flat", 0.5, 0.5, None, 0), ("Hi-Fi Clean", 0.55, 0.62, 3000, 1), ("Scoop 500", 0.62, 0.6, 500, -8),
                           ("Scoop 800", 0.6, 0.6, 800, -6), ("Push 1k", 0.5, 0.5, 1000, 6), ("Push 1k6", 0.45, 0.55, 1600, 6),
                           ("Lo Thump", 0.75, 0.45, 300, -3), ("Air Lift", 0.5, 0.8, 5000, 2), ("Mid Honk", 0.4, 0.4, 700, 7),
                           ("Fusion", 0.45, 0.6, 1200, 4)]:
    amp("07 Modern Active", "Modern Active %s" % nm, power(baxandall(b_, t_, mf, mg), 35, high=12000))
# 08 Bass Amp: passive stack with ultra-lo / ultra-hi style switches, big transformer
for nm, s, ul, uh, cont in [("Flat", "555", 0, 0, 0), ("Ultra Lo", "555", 1, 0, 0), ("Ultra Hi", "555", 0, 1, 0), ("Both", "555", 1, 1, 0),
                            ("Growl", "784", 0, 1, 0), ("Round", "357", 1, 0, 0), ("Contour", "565", 0, 0, 1), ("Punch", "585", 0, 0, 0),
                            ("Fingerstyle", "466", 0, 0, 0), ("Pick Clank", "945", 0, 1, 0)]:
    t, m, b = k3(s)
    d = tmb(t, m, b, *STACK["bass"])
    if ul: d += peak_db(F, 40, 4, 1.2) + peak_db(F, 500, -8, 0.7)
    if uh: d += shelf_db(F, 6000, 5, True)
    if cont: d += peak_db(F, 600, -9, 0.6) + shelf_db(F, 100, 2, False)
    amp("08 Bass Amp", "Bass Amp %s %s" % (nm, s), power(d, 25, high=10000))
# 09 Jazz and Dark: low treble cap, soft top
for nm, s, hi in [("Archtop", "357", 6000), ("Neck Warm", "266", 5500), ("Mellow", "456", 6500), ("Velvet", "375", 6000),
                  ("Smoke", "248", 5000), ("Round Mid", "374", 6800), ("Bloom", "366", 7200), ("Soft Clean", "465", 7500),
                  ("Muted", "154", 4500), ("Silk", "556", 8000)]:
    t, m, b = k3(s)
    amp("09 Jazz and Dark", "Jazz %s %s" % (nm, s), power(tmb(t, m, b, *STACK["dark"]), 45, high=hi))
# 10 Doom and Fuzz Amp: huge low end, carved mids
for nm, s, low, res, hi in [("Sludge", "389", 30, 0.9, 6000), ("Stoner", "478", 35, 0.7, 6500), ("Drone", "299", 25, 1.0, 5000),
                            ("Fuzz Wall", "727", 35, 0.6, 7000), ("Death Saw", "838", 50, 0.5, 8000), ("Swamp", "566", 40, 0.8, 5500),
                            ("Grind", "748", 45, 0.6, 7500), ("Funeral", "189", 25, 1.0, 4500), ("Riff Lord", "567", 35, 0.7, 6500),
                            ("Crust", "946", 60, 0.3, 8500)]:
    t, m, b = k3(s)
    amp("10 Doom and Fuzz", "Doom %s %s" % (nm, s), power(tmb(t, m, b, *STACK["brit"]), low, high=hi, res=res, res_f=75))


# ---- fill candidates: a grid of settings per family, used where named settings land too close to others
def _grid():
    vals = [1, 3, 5, 7, 9]
    for t, m, b in itertools.product(vals, vals, vals): yield t, m, b
FILL = {
    "01 Brit Classic": lambda t, m, b: power(tmb(t / 10, m / 10, b / 10, *STACK["brit"]), 55, high=8500, pres=0.3, bright=2),
    "02 Brit Modern": lambda t, m, b: power(tmb(t / 10, m / 10, b / 10, *STACK["brit"]), 70, high=9500, pres=0.5, res=0.4, tight=0.5),
    "03 US Clean": lambda t, m, b: power(tmb(t / 10, m / 10, b / 10, *STACK["us"]), 40, high=11000, bright=3),
    "04 Tweed": lambda t, m, b: power(tweed_tone(t / 10) + peak_db(F, 300 + 150 * m, b - 5, 0.8), 50 + 8 * m, 1, high=5500 + 400 * b),
    "05 US High Gain": lambda t, m, b: power(tmb(t / 10, m / 10, b / 10, *STACK["hg"]) + peak_db(F, 750, -5, 1.1), 60, high=9000, pres=0.4, res=0.4, tight=0.6),
    "06 Class-A Top Cut": lambda t, m, b: power(topcut(t / 10, b / 10, m / 10) + peak_db(F, 1800, 2.0, 0.8), 70, 1, high=10000),
    "07 Modern Active": lambda t, m, b: power(baxandall(b / 10, t / 10, 250 * 2 ** (m / 2), 6 if m % 4 == 1 else -6), 35, high=12000),
    "08 Bass Amp": lambda t, m, b: power(tmb(t / 10, m / 10, b / 10, *STACK["bass"]), 25, high=10000),
    "09 Jazz and Dark": lambda t, m, b: power(tmb(t / 10, m / 10, b / 10, *STACK["dark"]), 45, high=4000 + 500 * t),
    "10 Doom and Fuzz": lambda t, m, b: power(tmb(t / 10, m / 10, b / 10, *STACK["brit"]), 25 + 4 * b, high=4500 + 450 * t, res=0.5 + m / 20, res_f=75),
}
FILL_NAME = {"01 Brit Classic": "Brit Classic", "02 Brit Modern": "Brit Modern", "03 US Clean": "US Clean", "04 Tweed": "Tweed",
             "05 US High Gain": "US High Gain", "06 Class-A Top Cut": "Class-A", "07 Modern Active": "Modern Active",
             "08 Bass Amp": "Bass Amp", "09 Jazz and Dark": "Jazz", "10 Doom and Fuzz": "Doom"}
FILL_KNOBS = {"04 Tweed": ("Tone", "Mid", "Body"), "06 Class-A Top Cut": ("Cut", "Treble", "Bass"),
              "07 Modern Active": ("Treble", "Mid Freq", "Bass")}

# ------------------------------------------------------------------ cabs
SPK = {   # name: (cone peaks, break-up lp, order, ripple)
    "Modern Ceramic":  ([(190, -1.0, 1), (450, -2.5, 0.8), (1400, 1.5, 1.2), (2600, 5.0, 1.5), (4200, 3.0, 2), (7400, -8, 3)], 5600, 8, 1.2),
    "Vintage Ceramic": ([(400, 1.0, 1), (1200, 3.0, 1), (2400, 2.0, 1.5), (3500, -2.0, 2)], 4600, 8, 1.1),
    "Alnico Bright":   ([(250, 0.5, 1), (1100, 2.5, 1.0), (2800, 4.0, 1.4), (4800, 3.0, 2)], 6000, 6, 1.0),
    "American Ceramic": ([(180, 1.5, 0.8), (700, -1.5, 1), (2400, 2.5, 1.3), (4200, 2.0, 1.8)], 5800, 6, 1.0),
    "Heavy Neo":       ([(130, -1.0, 1), (600, -1.5, 1), (1800, 3.0, 1.2), (3000, 4.5, 1.8), (4800, 2.0, 2)], 6400, 8, 1.2),
    "Smooth 65W":      ([(300, 1.5, 0.9), (900, 1.0, 1), (2000, 2.0, 1.3), (3600, 1.0, 2)], 5000, 8, 0.9),
    "Vintage 10in":    ([(160, 1.5, 0.8), (800, 1.5, 1), (2200, 2.5, 1.3), (3800, 1.0, 2)], 5200, 6, 1.1),
    "Guitar 15in":     ([(120, 1.5, 0.8), (400, -2.5, 0.8), (1500, 2.0, 1), (2600, 3.5, 1.4), (3800, 1.0, 2)], 4200, 8, 1.0),
}
BOX = {   # name: (res Hz, q, extra peaks, reflection ms, dB, open back)
    "Closed 4x12 Straight": (88, 1.3, [(110, 1.0, 1)], 0.9, -17, 0),
    "Closed 4x12 Slant":    (92, 1.2, [(140, 0.5, 1), (3300, 1.0, 1.5)], 1.1, -18, 0),
    "Closed 2x12":          (105, 1.1, [(220, -0.5, 1)], 0.6, -15, 0),
    "Open 2x12":            (112, 0.8, [(300, 1.5, 0.8)], 2.1, -12, 1),
    "Open 1x12":            (120, 0.75, [(180, 1.5, 0.8)], 2.4, -11, 1),
    "Closed 1x12":          (84, 1.0, [(110, 2.5, 0.8)], 0.6, -16, 0),
    "Open 4x10":            (95, 0.9, [(160, 1.5, 0.8)], 1.8, -12, 1),
    "Closed 2x15":          (68, 1.25, [(140, 2.0, 0.8), (500, -2.0, 0.8)], 1.4, -15, 0),
}
MIC = {   # position: extra peaks, lp scale, proximity (low shelf dB), reflection scale
    "Dynamic Cap":      ([(4500, 3.0, 1.2), (180, -1.0, 0.6)], 1.15, 1.5, 1.0),
    "Dynamic Edge":     ([(3000, 1.0, 1.0), (6000, -4.0, 1.0)], 0.82, 2.0, 1.0),
    "Dynamic Off-Axis": ([(5500, -5.0, 0.9), (2500, 1.0, 1.0)], 0.9, 1.0, 1.0),
    "Ribbon":           ([(160, 2.0, 0.7), (5000, -3.5, 0.8), (2500, -1.0, 1.0)], 0.85, 3.0, 1.0),
    "Condenser":        ([(8000, 2.0, 0.8), (3500, 1.0, 1.0)], 1.25, 0.5, 1.2),
    "Room":             ([(250, -2.0, 0.8), (4000, -2.0, 0.8)], 0.95, -2.0, 3.5),
}
# which speakers each box is drawn with
LOAD = {
    "Closed 4x12 Straight": ["Modern Ceramic", "Vintage Ceramic", "Heavy Neo", "Smooth 65W", "Alnico Bright"],
    "Closed 4x12 Slant":    ["Modern Ceramic", "Vintage Ceramic", "Heavy Neo", "Smooth 65W"],
    "Closed 2x12":          ["Modern Ceramic", "Vintage Ceramic", "Alnico Bright", "Heavy Neo", "American Ceramic"],
    "Open 2x12":            ["Alnico Bright", "American Ceramic", "Vintage Ceramic", "Smooth 65W"],
    "Open 1x12":            ["American Ceramic", "Alnico Bright", "Smooth 65W", "Vintage Ceramic"],
    "Closed 1x12":          ["Modern Ceramic", "Smooth 65W", "American Ceramic", "Heavy Neo"],
    "Open 4x10":            ["Vintage 10in", "American Ceramic"],
    "Closed 2x15":          ["Guitar 15in", "Smooth 65W"],
}
BASS = [   # bass cabs: name, res, q, lp, order, peaks, refl ms, dB
    ("Bass 8x10 Fridge", 70, 1.1, 4500, 8, [(110, 2.0, 0.8), (400, -1.5, 0.8), (1100, 1.0, 1), (2500, 3.0, 1.4)], 0.7, -17),
    ("Bass 4x10 Tweeter", 62, 1.0, 7500, 6, [(95, 2.0, 0.8), (400, -1.0, 0.8), (2000, 1.5, 1.2), (5500, 3.0, 2)], 1.0, -16),
    ("Bass 1x15 Ported", 48, 0.9, 2600, 8, [(75, 3.0, 0.8), (300, -1.5, 0.7), (800, 1.0, 1), (1800, 1.5, 1.2)], 1.4, -18),
    ("Bass 2x15 Classic", 55, 1.0, 3200, 8, [(90, 2.5, 0.8), (250, -2.0, 0.7), (700, 1.0, 1), (1500, 2.0, 1.2)], 1.3, -16),
    ("Bass 1x18 Sub", 42, 0.9, 2000, 8, [(70, 3.0, 0.8), (300, -1.5, 0.7), (900, 1.5, 1)], 1.6, -18),
    ("Bass 2x12 Compact", 75, 1.0, 4200, 8, [(120, 1.5, 0.8), (500, -1.0, 0.8), (1600, 2.0, 1.2), (3200, 1.5, 1.6)], 0.8, -15),
]
BASS_MIC = ["Dynamic Cap", "Dynamic Edge", "Condenser"]

def cab_curve(res, q, lp, order, peaks, ripple, seed, mic):
    mp, lps, prox, _ = MIC[mic]
    d = hp_db(F, res, 2, q * 1.25) + lp_db(F, lp * lps * 1.15, 1) * order
    for p in peaks + mp + [(res * 1.3, 2.0, 0.9), (420, -1.5, 0.8)]: d += peak_db(F, *p)
    d += shelf_db(F, 200, prox, False)
    rng = np.random.default_rng(seed)
    lf = np.log2(np.maximum(F, 20) / 20)
    rip = np.interp(lf, np.linspace(0, 10.2, 40), rng.standard_normal(40) * ripple)
    return d + rip * np.clip((F - 800) / 1200, 0, 1)

def render_cab(d, refl_ms, refl_db, nt=2048, open_back=0):
    h = min_phase(d)[:nt].copy()
    r = max(1, int(refl_ms * FS / 1000))
    h[r:] += 10 ** (refl_db / 20) * h[:nt - r] * -1
    if open_back:                                         # the back wave round the cabinet, a little later
        r2 = int((refl_ms + 1.3) * FS / 1000); h[r2:] += 0.12 * h[:nt - r2]
    h *= np.concatenate([np.ones(nt - 512), 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, 512))])
    return h * 10 ** (-1 / 20) / np.max(np.abs(h))

def response(h):
    return db(np.fft.rfft(h, NFFT))

def build(out):
    seen = []          # band vectors already written, for the near-duplicate check
    def distinct(v, pool, lim):
        return all(np.sqrt(np.mean((v - u) ** 2)) >= lim for u in pool)
    # ---- amps: each family's named settings first, then the most different of its grid until it has ten
    amp_dir = os.path.join(out, "Amp IRs"); apool = []; chosen = []
    def prep(d):
        d = d - np.mean(d[(F > 200) & (F < 3000)]) - 6          # same loudness, headroom for the peaks
        h = min_phase(d)[:2048].copy()
        h *= np.concatenate([np.ones(2048 - 512), 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, 512))])
        if np.max(np.abs(h)) > 0.89: h *= 0.89 / np.max(np.abs(h))
        return h, bands(response(h))
    groups = []
    for g, _, _ in AMPS:
        if g not in groups: groups.append(g)
    for g in groups:
        got = 0
        for gg, name, d in AMPS:
            if gg != g or got == 10: continue
            h, v = prep(d)
            if distinct(v, apool, 1.0): apool.append(v); chosen.append((g, name, h)); got += 1
        cands = []
        for t, m, b in _grid():
            h, v = prep(FILL[g](t, m, b))
            kn = FILL_KNOBS.get(g, ("T", "M", "B"))
            nm = "%s %s%d %s%d %s%d" % (FILL_NAME[g], kn[0], t, kn[1], m, kn[2], b) if g in FILL_KNOBS else "%s T%d M%d B%d" % (FILL_NAME[g], t, m, b)
            cands.append((nm, h, v))
        while got < 10:
            best = max(cands, key=lambda c: min([np.sqrt(np.mean((c[2] - u) ** 2)) for u in apool] or [99]))
            if min([np.sqrt(np.mean((best[2] - u) ** 2)) for u in apool] or [99]) < 1.0: sys.exit("family %s: no more distinct settings" % g)
            apool.append(best[2]); chosen.append((g, best[0], best[1])); cands.remove(best); got += 1
    for n, (g, name, h) in enumerate(chosen, 1):
        os.makedirs(os.path.join(amp_dir, g), exist_ok=True)
        write_wav(os.path.join(amp_dir, g, "%03d %s.wav" % (n, name)), h)
    print("amp IRs:", len(chosen))
    # ---- cabs
    cabs = []
    for bi, (box, spks) in enumerate(LOAD.items()):
        res, q, bpeaks, rms_, rdb, ob = BOX[box]
        for si, spk in enumerate(spks):
            peaks, lp, order, rip = SPK[spk]
            for mic in MIC:
                cabs.append((box, spk, mic, res, q, lp, order, peaks + bpeaks, rip, rms_ * MIC[mic][3], rdb + (6 if mic == "Room" else 0), ob, 300 + bi * 10 + si))
    for k, (name, res, q, lp, order, peaks, rms_, rdb) in enumerate(BASS):
        for mic in BASS_MIC:
            cabs.append((name, "", mic, res, q, lp, order, peaks, 1.0, rms_ * MIC[mic][3], rdb, 0, 500 + k))
    GROUP = lambda box, spk: ("Bass Cabs" if box.startswith("Bass") else
                              "%s %s" % ({"Closed 4x12 Straight": "4x12", "Closed 4x12 Slant": "4x12", "Closed 2x12": "2x12", "Open 2x12": "2x12",
                                          "Open 1x12": "1x12", "Closed 1x12": "1x12", "Open 4x10": "4x10 and 2x15", "Closed 2x15": "4x10 and 2x15"}[box], ""))
    ORDER = ["4x12", "2x12", "1x12", "4x10 and 2x15", "Bass Cabs"]
    cab_dir = os.path.join(out, "Cab IRs"); cpool = []; keep = []
    shipped = []
    sp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vst", "build", "extras", "ZStompData", "IR")
    for root, _, fs in os.walk(sp):                       # also unlike the 100 cab IRs Z-Rack already ships
        for fn in fs:
            if fn.endswith(".wav"): shipped.append(bands(response(read_wav(os.path.join(root, fn)))))
    for c in cabs:
        box, spk, mic, res, q, lp, order, peaks, rip, rms_, rdb, ob, seed = c
        d = cab_curve(res, q, lp, order, peaks, rip, seed, mic)
        h = render_cab(d, rms_, rdb, open_back=ob)
        v = bands(response(h))
        if not distinct(v, cpool, 1.3) or not distinct(v, shipped, 1.3): continue
        cpool.append(v); keep.append((GROUP(box, spk).strip(), box, spk, mic, h))
    keep.sort(key=lambda x: ORDER.index(x[0]))
    if len(keep) < 100: sys.exit("only %d distinct cabs" % len(keep))
    # trim to 100, taking evenly across the list so every cabinet keeps its mics
    idx = np.round(np.linspace(0, len(keep) - 1, 100)).astype(int)
    for n, i in enumerate(idx, 1):
        g, box, spk, mic, h = keep[i]
        os.makedirs(os.path.join(cab_dir, "%d %s" % (ORDER.index(g) + 1, g)), exist_ok=True)
        nm = ("%s %s %s" % (box, spk, mic)).replace("  ", " ")
        write_wav(os.path.join(cab_dir, "%d %s" % (ORDER.index(g) + 1, g), "%03d %s.wav" % (n, nm)), h)
    print("cab IRs: 100 of %d distinct candidates (%d drawn)" % (len(keep), len(cabs)))

def read_wav(p):
    b = open(p, 'rb').read(); i = 12; fmt = None; data = None
    while i + 8 <= len(b):
        cid, sz = b[i:i + 4], struct.unpack('<I', b[i + 4:i + 8])[0]
        if cid == b'fmt ': fmt = struct.unpack('<HHIIHH', b[i + 8:i + 24])
        if cid == b'data': data = b[i + 8:i + 8 + sz]
        i += 8 + sz + (sz & 1)
    tag, ch, sr, _, _, bits = fmt
    if tag == 3 or (tag == 0xFFFE and bits == 32 and False): x = np.frombuffer(data, '<f4').astype(float)
    elif bits == 16: x = np.frombuffer(data, '<i2') / 32768.0
    elif bits == 24:
        a = np.frombuffer(data, np.uint8).reshape(-1, 3).astype(np.int32)
        x = ((a[:, 0] | (a[:, 1] << 8) | (a[:, 2] << 16)) << 8 >> 8) / 8388608.0
    elif bits == 32: x = np.frombuffer(data, '<i4') / 2147483648.0
    else: x = np.frombuffer(data, '<f4').astype(float)
    return x[::ch]

if __name__ == "__main__":
    build(sys.argv[1])
