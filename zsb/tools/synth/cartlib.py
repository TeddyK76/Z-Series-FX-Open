"""cartlib.py -- the cart model for Z-Synth's cart lists (carts_*.py) and the header writer (gen_carts.py).

A cart: a name, a type (the art motif and the INFO tab's tag), a description, the 16 knobs' settings and the engine's
hidden values. Knobs are given in real units through the helpers (seconds, Hz) and stored 0..1 as the engine maps
them (src/synth/poly.h, zsynth.cc)."""
import math

KN = ["t1", "t2", "t3", "t4", "cut", "res", "env", "drive", "a", "d", "s", "r", "rate", "depth", "space", "vol"]
COMMON_X = ["poly", "ftype", "fdec", "fsus", "keytrk", "vels", "lfodest", "lfoshape", "chorus", "dldiv", "dlfb", "dlmix",
            "rvsize", "rvmix", "oct", "glide"]
DEF_X = dict(poly=8, ftype=0, fdec=0.4, fsus=0.0, keytrk=0.5, vels=0.5, lfodest=0, lfoshape=0, chorus=0.0, dldiv=2, dlfb=0.3,
             dlmix=0.0, rvsize=0.5, rvmix=0.15, oct=0, glide=0)
# LFO destinations, filter types, delay divisions
VIB, FILT, AMP, TONE, PAN = 0, 1, 2, 3, 4
LP24, LP12, BP, HP, NOTCH, OFF = 0, 1, 2, 3, 4, 5
D16, D16D, D8, D8D, D4, D4D, D2, D8T = range(8)

def ka(sec): return clamp(math.log(max(sec, 0.0008) / 0.0008) / math.log(10 / 0.0008))
def kt(sec): return clamp(math.log(max(sec, 0.005) / 0.005) / math.log(3000))
def kc(hz): return clamp(math.log2(max(hz, 20) / 20) / 10)
def kr(hz): return clamp(math.log(max(hz, 0.05) / 0.05) / math.log(400))
def kv(db): return clamp(math.sqrt(10 ** (db / 20) / 2))
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))

class Cart:
    def __init__(self, name, typ, desc, knobs, x, dx=None):
        self.name, self.type, self.desc, self.knobs, self.x, self.dx = name, typ, desc, knobs, x, dx

def make(engine_x, name, typ, desc, t=(0.5, 0.5, 0.5, 0.5), f=(2000, 0.15, 0.3, 0.0), e=(0.005, 0.4, 0.7, 0.3),
         m=(5.0, 0.0, 0.3, 0.0), dx=None, **x):
    """t: the four Tone knobs (0..1); f: cutoff Hz, resonance, env amount, drive; e: attack s, decay s, sustain 0..1,
    release s; m: LFO Hz, LFO depth, space (0..1), volume dB; x: hidden values (common and the engine's own)"""
    k = list(t) + [kc(f[0]), f[1], f[2], f[3], ka(e[0]), kt(e[1]), e[2], kt(e[3]), kr(m[0]), m[1], m[2], kv(m[3])]
    xx = dict(DEF_X)
    names = COMMON_X + engine_x
    clash = set(COMMON_X) & set(engine_x)
    if clash: raise SystemExit("engine values clash with the common ones: %s" % clash)
    for key, val in x.items():
        if key not in names: raise SystemExit("cart %s: unknown value %r" % (name, key))
        xx[key] = val
    vals = [float(xx.get(n, 0.0)) for n in names]
    return Cart(name, typ, desc, [round(v, 4) for v in k], vals, dx)

def wrap(text, width=34, lines=4):
    words, out, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) > width:
            out.append(cur); cur = w
        else: cur = (cur + " " + w) if cur else w
    if cur: out.append(cur)
    if len(out) > lines: raise SystemExit("description too long (%d lines): %s" % (len(out), text))
    return out
