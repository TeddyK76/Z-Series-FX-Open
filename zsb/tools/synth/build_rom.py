#!/usr/bin/env python3
"""build_rom.py -- Z-Synth's sample ROM (ZSynthData/ROM/zrom.bin, read by src/synth/rom.cc).

Two kinds of sets:
  * orchestral and keyboard sets from VSCO 2 Community Edition (CC0, github.com/sgossner/VSCO-2-CE): one dynamic layer,
    a zone every few semitones, the pitch measured (not trusted from the file name), trimmed, sustained instruments
    given a crossfaded loop;
  * Z-Synth's own instruments, rendered here (tine and reed pianos, plucked strings, choirs, mallets, pads, textures).
All mono, 32 kHz (44.1 kHz for the bright mallets). Writes the bank, tools/synth/rom_sets.json (set order) and
ROM/CREDITS.txt.

  build_rom.py <VSCO-2-CE checkout> <out dir>"""
import json, math, os, re, struct, sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, butter, lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

def name_note(fn):
    m = re.search(r"_([A-G])(#|b)?(-?\d)(?=[_.])", fn)
    if not m: return None
    n = NOTE[m.group(1)] + (1 if m.group(2) == "#" else -1 if m.group(2) == "b" else 0)
    return n + 12 * (int(m.group(3)) + 1)

def load(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float64)
    if x.ndim > 1: x = x.mean(axis=1)
    peak = {np.dtype("int16"): 32768.0, np.dtype("int32"): 2147483648.0}.get(np.dtype(wavfile.read(path)[1].dtype), 1.0)
    return sr, x / peak

def to_rate(x, sr, out):
    if sr == out: return x
    g = math.gcd(sr, out)
    return resample_poly(x, out // g, sr // g)

def pitch_of(x, sr, lo=25.0, hi=2200.0):
    """a YIN-style period estimate over a steady stretch; returns a MIDI note (float) or None"""
    n = len(x)
    a = int(min(n * 0.25, sr * 0.15)); seg = x[a:a + int(sr * 0.25)]
    if len(seg) < 2048: seg = x[:4096]
    seg = seg - seg.mean()
    W = len(seg) // 2
    tmax = min(int(sr / lo), W - 1); tmin = max(2, int(sr / hi))
    d = np.zeros(tmax + 1)
    s0 = seg[:W]
    for t in range(tmin, tmax + 1):
        df = s0 - seg[t:t + W]; d[t] = np.dot(df, df)
    cm = np.ones_like(d); acc = 0.0
    for t in range(1, tmax + 1):
        acc += d[t]; cm[t] = d[t] * t / acc if acc > 0 else 1
    cm[:tmin] = 1
    cand = np.where(cm < 0.15)[0]
    if len(cand):
        t = cand[0]
        while t + 1 <= tmax and cm[t + 1] < cm[t]: t += 1
    else:
        t = int(np.argmin(cm))
        if cm[t] > 0.5: return None
    if 1 <= t < tmax:
        a_, b_, c_ = cm[t - 1], cm[t], cm[t + 1]; den = a_ - 2 * b_ + c_
        tt = t + (0.5 * (a_ - c_) / den if den else 0)
    else: tt = t
    f = sr / tt
    return 69 + 12 * math.log2(f / 440.0)

def trim(x, sr, maxs, fade=0.05):
    x = x[:int(maxs * sr)].copy()
    i = np.argmax(np.abs(x) > 0.002) if np.any(np.abs(x) > 0.002) else 0
    i = max(0, i - int(0.002 * sr)); x = x[i:]
    f = int(fade * sr)
    if len(x) > f: x[-f:] *= np.linspace(1, 0, f) ** 2
    return x

def make_loop(x, sr, f0, start_s=0.45, end_s=1.6, xf_s=0.12):
    """a sustain loop: the end near end_s, the start one whole number of periods (~0.6 s+) earlier where the
    waveform matches best, then an equal-power crossfade of xf_s into the end"""
    n = len(x)
    le = min(int(end_s * sr), n - 1)
    per = sr / (440.0 * 2 ** ((f0 - 69) / 12.0)) if f0 else 100
    want = max(int(0.55 * sr), le - int(start_s * sr) - int(0.2 * sr))
    best, bi = -9, None
    W = int(min(per * 4, 0.02 * sr)) + 8
    ref = x[le - W:le]
    for k in range(int(want / per) - 6, int(want / per) + 6):
        ls = int(round(le - k * per))
        if ls - W < int(start_s * sr * 0.6) or ls >= le - int(0.25 * sr): continue
        for j in range(-3, 4):
            c = x[ls + j - W:ls + j]
            if len(c) != W: continue
            sc = np.dot(c, ref) / (np.linalg.norm(c) * np.linalg.norm(ref) + 1e-9)
            if sc > best: best, bi = sc, ls + j
    if bi is None: bi = le - int(0.6 * sr)
    ls = bi
    xf = min(int(xf_s * sr), ls - 1, (le - ls) // 2)
    y = x[:le].copy()
    t = np.linspace(0, 1, xf)
    a, b = np.sqrt(1 - t), np.sqrt(t)
    y[le - xf:le] = x[le - xf:le] * a + x[ls - xf:ls] * b
    return y, ls, le

# ---------------------------------------------------------------- VSCO sets
VS = [
    # name, folder, file filter regex, keep every n-th (by measured pitch spacing), loop?, max seconds, rate
    ("Upright Piano", "Keys/Upright Piano", r"dyn2_rr1_\d+\.wav$", 6, False, 2.6, 32000),
    ("Pipe Organ", "Keys/Organ/Loud", r"Man3Open_\d+\.wav$", 6, True, 1.4, 32000),
    ("Violins", "Strings/Violin Section/susVib", r"_v2\.wav$", 4, True, 1.4, 32000),
    ("Violas", "Strings/Viola Section/susvib", r"_v2_1\.wav$", 4, True, 1.4, 32000),
    ("Cellos", "Strings/Cello Section/susvib", r"_v3_1\.wav$", 4, True, 1.4, 32000),
    ("Cello Tremolo", "Strings/Cello Section/trem", r"_v2_1\.wav$", 4, True, 1.4, 32000),
    ("Solo Violin", "Strings/Solo Violin/Arco Vib", r"_f\.wav$", 4, True, 1.4, 32000),
    ("Pizzicato", "Strings/Violin Section/Pizz", r"_v2_rr1\.wav$", 4, False, 1.2, 32000),
    ("Harp", "Strings/Harp", r"\.wav$", 4, False, 2.2, 32000),
    ("Upright Bass", "Strings/Solo Contrabass/Pizz", r"_v1_rr1\.wav$", 4, False, 2.0, 32000),
    ("French Horn", "Brass/F Horn/sus", r"_v2_1\.wav$", 4, True, 1.4, 32000),
    ("Trumpet", "Brass/Trumpet/sus", r"_v3_rr1\.wav$", 4, True, 1.4, 32000),
    ("Muted Trumpet", "Brass/Trumpet/straightM-sus", r"_v3_rr1\.wav$", 4, True, 1.4, 32000),
    ("Trombone", "Brass/Tenor Trombone/sus", r"_v2_1\.wav$", 4, True, 1.4, 32000),
    ("Tuba", "Brass/Tuba/sus", r"_v2_rr1_Mid\.wav$", 4, True, 1.4, 32000),
    ("Flute", "Woodwinds/Flute/susvib", r"_v1_1\.wav$", 4, True, 1.4, 32000),
    ("Oboe", "Woodwinds/Oboe/Vib", r"_v3_Main\.wav$", 4, True, 1.4, 32000),
    ("Clarinet", "Woodwinds/Clarinet/susLong", r"_v2_rr1_sum\.wav$", 4, True, 1.4, 32000),
    ("Bassoon", "Woodwinds/Bassoon/sus", r"_v2_1\.wav$", 4, True, 1.4, 32000),
    ("Glockenspiel", "Percussion/Glock", r"\.wav$", 1, False, 2.5, 44100),
    ("Marimba", "Percussion/Marimba", r"\.wav$", 1, False, 1.6, 44100),
    ("Xylophone", "Percussion/Xylo", r"\.wav$", 1, False, 1.2, 44100),
]

def vsco_set(root, name, folder, rx, spacing, loop, maxs, rate):
    d = os.path.join(root, folder)
    files = sorted(f for f in os.listdir(d) if re.search(rx, f))
    zones = []
    for f in files:
        sr, x = load(os.path.join(d, f))
        p = pitch_of(x, sr)
        nn = name_note(f)
        if folder.startswith("Keys/Upright"):       # numbered by key: MappingChart.txt
            idx = int(re.search(r"_(\d+)\.wav$", f).group(1)); nn = 21 + 2 * idx
        if folder.startswith("Keys/Organ"):
            idx = int(re.search(r"_(\d+)\.wav$", f).group(1)); nn = 35 + idx
        root_note = None
        if p is not None and nn is not None:
            for o in (0, -12, 12, -24, 24):          # the name's octave convention varies across instruments
                if abs(p - (nn + o)) < 0.75: root_note = nn + o; break
        if root_note is None: root_note = int(round(p)) if p is not None else nn
        if root_note is None: continue
        zones.append((root_note, f, sr, x, p))
    zones.sort(key=lambda z: z[0])
    keep = []
    for z in zones:
        if not keep or z[0] - keep[-1][0] >= spacing: keep.append(z)
    out = []
    for root_note, f, sr, x, p in keep:
        zr = 22050 if (root_note < 50 and rate == 32000) else rate
        x = to_rate(trim(x, sr, maxs + 0.6 if loop else maxs), sr, zr)
        cents = (p - root_note) if p is not None and abs(p - root_note) < 0.6 else 0.0
        if loop:
            y, ls, le = make_loop(x, zr, p, start_s=0.4, end_s=min(maxs, len(x) / zr - 0.05))
            out.append(dict(root=root_note, x=y, rate=zr, loop=1, ls=ls, le=le, tune=cents, src=f))
        else:
            out.append(dict(root=root_note, x=x, rate=zr, loop=0, ls=0, le=0, tune=cents, src=f))
    return out

# ---------------------------------------------------------------- Z-Synth's own instruments
SR32 = 32000
rng = np.random.default_rng(7)

def env_exp(n, sr, t): return np.exp(-np.arange(n) / (t * sr))

def modal(f0, partials, dur, sr=SR32, click=0.0):
    """partials: (ratio, amp, decay s); a struck/plucked bar or tine"""
    n = int(dur * sr); t = np.arange(n) / sr; y = np.zeros(n)
    for r, a, dec in partials:
        f = f0 * r
        if f >= sr * 0.45: continue
        y += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / dec)
    if click:
        c = rng.standard_normal(int(0.004 * sr)) * np.linspace(1, 0, int(0.004 * sr)) ** 2
        b, a_ = butter(2, min(0.95, f0 * 8 / (sr / 2)))
        y[:len(c)] += lfilter(b, a_, c) * click
    att = int(0.0015 * sr); y[:att] *= np.linspace(0, 1, att)
    return y

def ks(f0, dur, sr=SR32, bright=0.5, damp=0.996, pick=0.2, body=None):
    """Karplus-Strong: a noise burst (shaped by brightness and a pick-position comb) in a delay loop with a
    two-point loss filter. The integer loop length leaves a small pitch error; gen_set measures and retunes."""
    n = int(dur * sr); L = max(2, int(round(sr / f0 - 0.5)))
    exc = rng.uniform(-1, 1, L)
    b, a = butter(1, min(0.99, 0.08 + bright * 0.8)); exc = lfilter(b, a, exc)
    p = max(1, int(pick * L)); exc = exc - np.roll(exc, p) * 0.9
    s = 0.5 + 0.45 * bright
    y = np.zeros(n); ring = list(exc); prev = ring[-1]
    for i in range(n):
        x0 = ring[i % L]
        y[i] = x0
        ring[i % L] = damp * (s * x0 + (1 - s) * prev)
        prev = x0
    if body is not None:
        for fb, q, g in body:
            bb, aa = butter(2, [max(1e-3, (fb / q) / (sr / 2)), min(0.99, (fb * q) / (sr / 2))], btype="band")
            y = y + lfilter(bb, aa, y) * g
    att = int(0.001 * sr); y[:att] *= np.linspace(0, 1, att)
    return y

def formant_voice(f0, dur, vowel, sr=SR32):
    F = {"a": [(800, 80, 1.0), (1150, 90, 0.5), (2900, 120, 0.25), (3900, 130, 0.1)],
         "o": [(400, 70, 1.0), (750, 80, 0.4), (2400, 100, 0.08), (2600, 120, 0.05)],
         "u": [(325, 60, 1.0), (700, 70, 0.2), (2530, 100, 0.03)]}[vowel]
    n = int(dur * sr); y = np.zeros(n)
    for v in range(4):                     # a little section: four detuned singers
        det = 2 ** (rng.uniform(-12, 12) / 1200)
        vib = 1 + 0.006 * np.sin(2 * np.pi * (5.0 + rng.uniform(-0.6, 0.6)) * np.arange(n) / sr + rng.uniform(0, 6))
        ph = np.cumsum(f0 * det * vib / sr)
        src = np.zeros(n)
        k = 1
        while f0 * k < sr * 0.4:
            src += np.sin(2 * np.pi * k * ph) / k ** 1.1; k += 1
        src += rng.standard_normal(n) * 0.03
        out = np.zeros(n)
        for fc, bw, g in F:
            r = math.exp(-math.pi * bw / sr); th = 2 * math.pi * fc / sr
            out += lfilter([1 - r], [1, -2 * r * math.cos(th), r * r], src) * g
        y += out
    att = int(0.25 * sr); y[:att] *= np.linspace(0, 1, att) ** 1.5
    return y

def saw_ens(f0, dur, sr=SR32, voices=7, det=14):
    n = int(dur * sr); y = np.zeros(n); t = np.arange(n) / sr
    for v in range(voices):
        c = (v - (voices - 1) / 2) / ((voices - 1) / 2) * det
        f = f0 * 2 ** (c / 1200); ph = (f * t + rng.uniform()) % 1.0
        k = 1; s = np.zeros(n)
        while f * k < sr * 0.42: s += np.sin(2 * np.pi * k * (f * t + rng.uniform())) / k; k += 1
        y += s
    b, a = butter(2, min(0.95, 5000 / (sr / 2))); y = lfilter(b, a, y)
    att = int(0.2 * sr); y[:att] *= np.linspace(0, 1, att)
    return y

def additive_pad(f0, dur, sr=SR32, amps=None):
    n = int(dur * sr); t = np.arange(n) / sr; y = np.zeros(n)
    amps = amps or [1, 0.5, 0.7, 0.2, 0.4, 0.1, 0.25, 0.05, 0.15]
    for k, a in enumerate(amps, 1):
        f = f0 * k
        if f > sr * 0.42: break
        for d in (-6, 6):
            y += a * np.sin(2 * np.pi * f * 2 ** (d / 1200) * t + rng.uniform(0, 6)) * (1 + 0.2 * np.sin(2 * np.pi * 0.3 * k * t))
    att = int(0.3 * sr); y[:att] *= np.linspace(0, 1, att)
    return y

def breath(f0, dur, sr=SR32):
    n = int(dur * sr); x = rng.standard_normal(n); y = np.zeros(n)
    for k, g in ((1, 1.0), (2, 0.35), (3, 0.15)):
        fc = f0 * k
        if fc > sr * 0.4: break
        r = math.exp(-math.pi * (fc * 0.025 + 8) / sr); th = 2 * math.pi * fc / sr
        y += lfilter([1 - r], [1, -2 * r * math.cos(th), r * r], x) * g
    y += lfilter(*butter(2, min(0.95, 3000 / (sr / 2))), x) * 0.04
    att = int(0.15 * sr); y[:att] *= np.linspace(0, 1, att)
    return y

def wavetable_tone(f0, dur, sr=SR32):
    """a fixed digital wave: a saw with its spectrum combed (the hollow PPG-ish sort)"""
    n = int(dur * sr); t = np.arange(n) / sr; y = np.zeros(n); k = 1
    while f0 * k < sr * 0.42:
        a = (1.0 / k) * (0.3 + 0.7 * abs(math.sin(k * 0.9))) * (1.6 if k in (4, 5, 9) else 1)
        y += a * np.sin(2 * np.pi * f0 * k * t); k += 1
    att = int(0.004 * sr); y[:att] *= np.linspace(0, 1, att)
    return y

def gen_set(fn, notes, loop, dur, **kw):
    out = []
    for nn in notes:
        f0 = 440 * 2 ** ((nn - 69) / 12)
        x = fn(f0, dur, **kw) if kw else fn(f0, dur)
        x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
        p = pitch_of(x, SR32)
        tune = (p - nn) if p is not None and abs(p - nn) < 1.0 else 0.0
        if loop:
            y, ls, le = make_loop(x, SR32, nn, start_s=0.5, end_s=dur - 0.05, xf_s=0.15)
            out.append(dict(root=nn, x=y, rate=SR32, loop=1, ls=ls, le=le, tune=tune, src="render"))
        else:
            f = int(0.03 * SR32); x[-f:] *= np.linspace(1, 0, f)
            out.append(dict(root=nn, x=x, rate=SR32, loop=0, ls=0, le=0, tune=tune, src="render"))
    return out

def own_sets():
    S = []
    oct6 = [28, 36, 43, 50, 57, 64, 71, 78, 85]
    S.append(("Tine Piano", gen_set(lambda f, d: modal(f, [(1, 1, 1.6 + 80 / f), (2, 0.25, 0.6), (3.0, 0.05, 0.3), (7.1, 0.18, 0.05), (14.2, 0.06, 0.02)], d, click=0.25), [33, 40, 47, 54, 61, 68, 75, 82, 89], False, 2.4)))
    S.append(("Reed Piano", gen_set(lambda f, d: modal(f, [(1, 1, 1.2 + 40 / f), (2, 0.15, 0.8), (3, 0.4, 0.5), (5, 0.2, 0.3), (7, 0.1, 0.2), (9, 0.06, 0.1)], d, click=0.4), [33, 40, 47, 54, 61, 68, 75, 82, 89], False, 2.2)))
    S.append(("Nylon Guitar", gen_set(lambda f, d: ks(f, d, bright=0.3, damp=0.9975, body=[(110, 1.6, 0.5), (220, 1.8, 0.2)]), [40, 46, 52, 58, 64, 70, 76, 82], False, 2.0)))
    S.append(("Steel Guitar", gen_set(lambda f, d: ks(f, d, bright=0.75, damp=0.9985, body=[(100, 1.6, 0.4)]), [40, 46, 52, 58, 64, 70, 76, 82], False, 2.0)))
    S.append(("Clean Guitar", gen_set(lambda f, d: ks(f, d, bright=0.55, damp=0.999, pick=0.1), [40, 46, 52, 58, 64, 70, 76, 82], False, 2.0)))
    S.append(("Finger Bass", gen_set(lambda f, d: ks(f, d, bright=0.2, damp=0.9985, pick=0.3), [24, 29, 34, 39, 44, 49, 54], False, 2.4)))
    S.append(("Choir Aah", gen_set(lambda f, d: formant_voice(f, d, "a"), [43, 50, 57, 64, 71, 78], True, 1.5)))
    S.append(("Choir Ooh", gen_set(lambda f, d: formant_voice(f, d, "o"), [43, 50, 57, 64, 71, 78], True, 1.5)))
    S.append(("Vibraphone", gen_set(lambda f, d: modal(f, [(1, 1, 3.0), (3.98, 0.3, 0.9), (9.8, 0.08, 0.2)], d, click=0.1), [53, 60, 67, 74, 81, 88], False, 2.4)))
    S.append(("Kalimba", gen_set(lambda f, d: modal(f, [(1, 1, 0.9), (5.9, 0.25, 0.12), (13.1, 0.08, 0.04)], d, click=0.5), [48, 55, 62, 69, 76, 83], False, 1.6)))
    S.append(("Music Box", gen_set(lambda f, d: modal(f, [(1, 1, 1.4), (2.0, 0.3, 0.6), (4.2, 0.4, 0.25), (8.7, 0.15, 0.1)], d, click=0.2), [60, 67, 74, 81, 88, 95], False, 2.0)))
    S.append(("Steel Drum", gen_set(lambda f, d: modal(f, [(1, 1, 0.9), (2.0, 0.6, 0.6), (3.0, 0.3, 0.3), (2.99, 0.1, 0.25), (5.1, 0.05, 0.1)], d, click=0.3), [48, 55, 62, 69, 76, 83], False, 1.6)))
    S.append(("Analog Strings", gen_set(saw_ens, [36, 43, 50, 57, 64, 71, 78, 85], True, 1.5)))
    S.append(("Breath", gen_set(breath, [36, 48, 60, 72, 84], True, 1.5)))
    S.append(("Digital Wave", gen_set(wavetable_tone, oct6, True, 1.2)))
    S.append(("Air Pad", gen_set(additive_pad, [36, 43, 50, 57, 64, 71, 78, 85], True, 1.6)))
    S.append(("Glass Pad", gen_set(lambda f, d: additive_pad(f, d, amps=[1, 0, 0.3, 0, 0.5, 0, 0.2, 0, 0.35, 0, 0.1]), [36, 43, 50, 57, 64, 71, 78, 85], True, 1.6)))
    return S

def write_bank(sets, out_dir):
    os.makedirs(os.path.join(out_dir, "ROM"), exist_ok=True)
    data = []; off = 0; hdr = b""
    names = []
    for name, zones in sets:
        zones = sorted(zones, key=lambda z: z["root"])
        rec = name.encode()[:23].ljust(24, b"\0") + struct.pack("<I", len(zones))
        for i, z in enumerate(zones):
            lo = 0 if i == 0 else (zones[i - 1]["root"] + z["root"]) // 2 + 1
            hi = 127 if i == len(zones) - 1 else (z["root"] + zones[i + 1]["root"]) // 2
            x = z["x"]
            pk = np.max(np.abs(x)) + 1e-9
            # level the zones of a set to one loudness (RMS of the first second), then peak-normalise the samples
            q = np.clip(np.round(x / pk * 32000), -32767, 32767).astype("<i2")
            rms = np.sqrt(np.mean((x[:int(z["rate"])] / pk) ** 2)) + 1e-9
            gain = float(0.22 / rms)
            root = z["root"]
            # a measured offset of the zone's pitch shifts its root (in hundredths: carried as a fractional root
            # would need a float; the bank keeps semitone roots, so the sample is re-tuned instead)
            if abs(z["tune"]) > 0.08:
                r = 2 ** (-z["tune"] / 12)
                L = len(q); xi = np.arange(0, L - 1, 1 / r)
                q = np.clip(np.round(np.interp(xi, np.arange(L), q.astype(np.float64))), -32767, 32767).astype("<i2")
                if z["loop"]: z["ls"] = int(z["ls"] * r); z["le"] = min(int(z["le"] * r), len(q))
            rec += struct.pack("<BBBB", root, lo, hi, z["loop"]) + struct.pack("<IIIII", z["rate"], off, len(q), z["ls"], z["le"]) + struct.pack("<f", gain)
            data.append(q.tobytes()); off += len(q)
        hdr += rec
        names.append(name)
    with open(os.path.join(out_dir, "ROM", "zrom.bin"), "wb") as f:
        f.write(b"ZROM1\0\0\0" + struct.pack("<II", len(sets), off)); f.write(hdr)
        for d in data: f.write(d)
    json.dump(names, open(os.path.join(HERE, "rom_sets.json"), "w"), indent=1)
    return off

CREDITS = """Z-Synth sample ROM (zrom.bin)

Orchestral and keyboard sets (Upright Piano, Pipe Organ, Violins, Violas, Cellos, Cello Tremolo, Solo Violin,
Pizzicato, Harp, Upright Bass, French Horn, Trumpet, Muted Trumpet, Trombone, Tuba, Flute, Oboe, Clarinet, Bassoon,
Glockenspiel, Marimba, Xylophone): Versilian Studios Chamber Orchestra 2 Community Edition (VSCO-2-CE),
https://github.com/sgossner/VSCO-2-CE -- released under CC0 1.0 (public domain dedication). Z-Synth took one
dynamic layer, a zone every few semitones, resampled to mono, trimmed them and looped the sustained ones.

All other sets (Tine Piano, Reed Piano, Nylon Guitar, Steel Guitar, Clean Guitar, Finger Bass, Choir Aah, Choir Ooh,
Vibraphone, Kalimba, Music Box, Steel Drum, Analog Strings, Breath, Digital Wave, Air Pad, Glass Pad) were rendered
by Z-Synth's own build script (tools/synth/build_rom.py) and ship under the plugin's licence.
"""

def main():
    root, out = sys.argv[1], sys.argv[2]
    sets = []
    for name, folder, rx, sp, loop, maxs, rate in VS:
        z = vsco_set(root, name, folder, rx, sp, loop, maxs, rate)
        print("%-15s %2d zones  roots %s" % (name, len(z), [q["root"] for q in z]))
        sets.append((name, z))
    for name, z in own_sets():
        print("%-15s %2d zones (rendered)" % (name, len(z)))
        sets.append((name, z))
    n = write_bank(sets, out)
    open(os.path.join(out, "ROM", "CREDITS.txt"), "w").write(CREDITS)
    print("bank: %d sets, %.1f MB" % (len(sets), n * 2 / 1e6))

if __name__ == "__main__":
    main()
