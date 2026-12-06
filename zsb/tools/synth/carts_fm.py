"""FM carts: six-operator voices in the DX7 format, written for Z-Synth (not copies of any factory or third-party
voice). Tone: t1 BRIGHT (modulator levels, relative), t2 FEEDBACK (0-7), t3 MOD DECAY (relative), t4 DETUNE (op
spread; 0 = as written). Attack/Decay/Sustain/Release shift the carriers' envelopes (the cart's settings = as written).
Each voice: alg (1-32), fb (0-7), ops listed OP1..OP6 as op(ratio, level, env, vel, rs, det, ks)."""
from cartlib import *

X = []

def ratio_bytes(r):
    if r < 1.0: c = 0; base = 0.5
    else: c = int(math.floor(r + 1e-6)); base = c
    fine = int(round((r / base - 1.0) * 100))
    if fine > 99: c, fine = c + 1, 0
    return c, max(0, fine)

def op(r=1.0, lvl=99, env=(99, 50, 35, 50, 99, 80, 0, 0), vel=2, rs=2, det=7, ks=(39, 0, 0, 0, 0), fixed=None):
    c, f = ratio_bytes(r) if fixed is None else fixed
    return list(env[:4]) + list(env[4:8]) + list(ks) + [rs, 0, vel, lvl, 1 if fixed else 0, c, f, det]

OFF = op(1.0, 0)

def voice(name, alg, fb, ops, lfo=(35, 0, 0, 0, 0, 0), pms=0, peg=(99, 99, 99, 99, 50, 50, 50, 50), transpose=24):
    ops = list(ops) + [OFF] * (6 - len(ops))
    b = []
    for o in reversed(ops): b += o            # stored OP6 first
    b += list(peg) + [alg - 1, fb, 1] + list(lfo) + [pms, transpose]
    nm = (name.upper() + " " * 10)[:10]
    b += [ord(ch) if 32 <= ord(ch) < 127 else 32 for ch in nm]
    b += [63]                                   # operators on
    assert len(b) == 156, len(b)
    for i, v in enumerate(b): assert 0 <= v <= 127, (name, i, v)
    return b

def C(name, typ, desc, dx, cut=20000, ftype=LP12, e=None, m=(5.0, 0.0, 0.3, 0.0), poly=8, **x):
    d = dict(poly=poly, ftype=ftype, vels=0.0, keytrk=0.0, fdec=0.5, rvmix=0.15)
    d.update(x)
    return make(X, name, typ, desc, t=(0.5, 0.0 + dx[135] / 7.0, 0.5, 0.0), f=(cut, 0.0, 0.0, 0.0),
                e=e or (0.0008, 0.4, 0.7, 0.3), m=m, dx=dx, **d)

# envelopes: (R1 R2 R3 R4 L1 L2 L3 L4)
PIANO_C = (96, 25, 25, 67, 99, 75, 0, 0)
PIANO_M = (95, 50, 35, 78, 99, 75, 0, 0)
DECAY_C = (99, 45, 25, 45, 99, 60, 0, 0)
BELL_C = (99, 25, 20, 35, 99, 70, 0, 0)
BELL_M = (99, 30, 20, 35, 99, 60, 0, 0)
ORGAN = (99, 80, 99, 75, 99, 99, 99, 0)
PAD_C = (45, 30, 25, 40, 99, 90, 85, 0)
PAD_M = (40, 30, 25, 40, 99, 85, 75, 0)
BRASS_C = (70, 40, 30, 55, 99, 92, 88, 0)
BRASS_M = (55, 35, 30, 55, 99, 85, 80, 0)
PLUCK_C = (99, 55, 30, 55, 99, 50, 0, 0)
PLUCK_M = (99, 75, 40, 60, 99, 30, 0, 0)

V = [
    ("Tine Piano", "KEYS", "A struck tine and its bell overtone: the classic FM electric piano.",
     voice("TINE EP", 5, 6, [op(1, 99, PIANO_C, 2, 3), op(14, 58, (95, 50, 35, 78, 99, 75, 0, 0), 6, 3), op(1, 99, (95, 20, 20, 50, 99, 95, 0, 0), 2, 3),
                             op(1, 80, (95, 29, 20, 50, 99, 95, 0, 0), 6, 3), op(1, 84, (95, 20, 20, 50, 99, 95, 0, 0), 2, 3, 9), op(1, 66, (95, 29, 20, 50, 99, 95, 0, 0), 6, 3, 5)]),
     dict(chorus=0.35, rvmix=0.2)),
    ("Bright Tine", "KEYS", "More bark and bell: the tine piano played hard, for ballads and pop.",
     voice("BRIGHT EP", 5, 7, [op(1, 99, PIANO_C, 3, 3), op(14, 68, PIANO_M, 7, 3), op(1, 99, (95, 22, 20, 50, 99, 92, 0, 0), 2, 3),
                               op(1, 86, (95, 35, 20, 50, 99, 90, 0, 0), 7, 3), op(1, 85, (95, 20, 20, 50, 99, 95, 0, 0), 2, 3, 10), op(3, 52, (95, 40, 25, 50, 99, 80, 0, 0), 5, 3)]),
     dict(chorus=0.25, rvmix=0.2)),
    ("Soft Tine", "KEYS", "Mellow and round, a whisper of the bell. Late-night chords.",
     voice("SOFT EP", 5, 4, [op(1, 99, PIANO_C, 2, 3), op(14, 42, PIANO_M, 5, 3), op(1, 96, (95, 20, 20, 50, 99, 95, 0, 0), 2, 3),
                             op(1, 70, (95, 29, 20, 50, 99, 95, 0, 0), 5, 3), op(1, 80, (95, 20, 20, 50, 99, 95, 0, 0), 2, 3, 9)]),
     dict(chorus=0.5, rvmix=0.25)),
    ("Glass Piano", "KEYS", "An FM piano with a glassy upper partial. Clear, digital, eighties.",
     voice("GLASS PNO", 5, 5, [op(1, 99, PIANO_C, 3, 4), op(3.5, 62, PIANO_M, 6, 4), op(1, 92, PIANO_C, 2, 4, 8), op(7, 50, PIANO_M, 6, 4),
                               op(2, 80, (95, 40, 25, 50, 99, 70, 0, 0), 3, 4, 6), op(1, 60, PIANO_M, 5, 4)]),
     dict(rvmix=0.25)),
    ("Solid Bass", "BASS", "A punchy FM bass: a hard attack that settles into a round tone.",
     voice("SOLID BS", 5, 6, [op(0.5, 99, (99, 40, 25, 60, 99, 80, 0, 0), 2, 3), op(0.5, 82, (99, 60, 30, 60, 99, 60, 0, 0), 7, 3),
                              op(0.5, 85, (99, 40, 25, 60, 99, 80, 0, 0), 2, 3), op(1, 76, (99, 75, 40, 60, 99, 0, 0, 0), 6, 3)]),
     dict(poly=4, rvmix=0.0)),
    ("Slap FM Bass", "BASS", "A fast feedback snap on the attack: slapped and popping.",
     voice("SLAP BASS", 5, 7, [op(0.5, 99, (99, 50, 30, 65, 99, 70, 0, 0), 2, 3), op(1, 90, (99, 85, 45, 60, 99, 0, 0, 0), 7, 3),
                               op(1, 80, (99, 50, 30, 65, 99, 70, 0, 0), 2, 3), op(3, 70, (99, 90, 50, 60, 99, 0, 0, 0), 7, 3)]),
     dict(poly=4, rvmix=0.0)),
    ("Rubber FM Bass", "BASS", "Soft, bouncy and sub-heavy: the mod envelope gives each note a 'bwow'.",
     voice("RUBBER BS", 1, 5, [op(0.5, 99, (99, 35, 25, 60, 99, 85, 0, 0), 1, 2), op(0.5, 80, (90, 45, 35, 60, 99, 55, 0, 0), 5, 2),
                               op(1, 70, (99, 35, 25, 60, 99, 85, 0, 0), 1, 2), op(1, 75, (85, 55, 30, 60, 99, 40, 0, 0), 6, 2), op(2, 50, (99, 60, 30, 60, 99, 20, 0, 0), 4, 2)]),
     dict(poly=4, rvmix=0.0)),
    ("Wood Bass", "BASS", "Plucked and woody, with a short thump of finger noise.",
     voice("WOOD BASS", 5, 3, [op(0.5, 99, (99, 45, 25, 55, 99, 65, 0, 0), 2, 3), op(0.5, 70, (99, 70, 40, 55, 99, 30, 0, 0), 5, 3),
                               op(1, 75, (99, 50, 30, 55, 99, 50, 0, 0), 2, 3), op(4, 55, (99, 90, 60, 60, 99, 0, 0, 0), 6, 3)]),
     dict(poly=4, rvmix=0.05)),
    ("Tubular Bell", "BELL", "An inharmonic mod ratio and a long ring: church tower bells.",
     voice("TUBULAR", 5, 0, [op(1, 99, BELL_C, 2, 2), op(3.5, 75, BELL_M, 3, 2), op(1, 90, BELL_C, 2, 2, 9), op(3.5, 70, BELL_M, 3, 2, 5),
                             op(2, 70, (99, 30, 20, 35, 99, 50, 0, 0), 2, 2), op(5.19, 55, BELL_M, 2, 2)]),
     dict(rvmix=0.35, rvsize=0.8)),
    ("Glass Bell", "BELL", "Pure, cold and glassy, with a high shimmer.",
     voice("GLASS BEL", 5, 2, [op(1, 99, BELL_C, 2, 3), op(7.07, 60, BELL_M, 4, 3), op(2, 88, BELL_C, 2, 3, 8), op(5.19, 58, BELL_M, 4, 3),
                               op(4, 70, (99, 40, 25, 35, 99, 40, 0, 0), 2, 3), op(1.41, 50, BELL_M, 3, 3)]),
     dict(rvmix=0.35, chorus=0.2)),
    ("Space Bell", "BELL", "Bells that swell out of nowhere and hang in the air.",
     voice("SPACE BEL", 5, 3, [op(1, 99, (60, 25, 20, 30, 99, 80, 0, 0), 2, 2), op(3.5, 70, (55, 25, 20, 30, 99, 70, 0, 0), 3, 2),
                               op(1, 90, (60, 25, 20, 30, 99, 80, 0, 0), 2, 2, 10), op(2.82, 65, (55, 25, 20, 30, 99, 70, 0, 0), 3, 2, 4)]),
     dict(rvmix=0.5, rvsize=0.9, dlmix=0.2, dldiv=D4D, dlfb=0.4)),
    ("Marimba FM", "PERC", "A short wooden bar: a fast mod blip on a quickly fading carrier.",
     voice("MARIMBA", 5, 0, [op(1, 99, (99, 50, 40, 50, 99, 30, 0, 0), 3, 3), op(3, 70, (99, 85, 50, 60, 99, 0, 0, 0), 5, 3),
                             op(4, 70, (99, 70, 50, 50, 99, 0, 0, 0), 3, 3), op(10, 50, (99, 90, 60, 60, 99, 0, 0, 0), 5, 3)]),
     dict(rvmix=0.2)),
    ("Vibes FM", "PERC", "A vibraphone-style bar with a long ring. Tremolo on the LFO.",
     voice("VIBES", 5, 0, [op(1, 99, (99, 30, 22, 40, 99, 70, 0, 0), 3, 3), op(4, 60, (99, 50, 30, 50, 99, 30, 0, 0), 4, 3),
                           op(1, 85, (99, 30, 22, 40, 99, 70, 0, 0), 2, 3, 9), op(10, 45, (99, 70, 50, 60, 99, 0, 0, 0), 4, 3)]),
     dict(rvmix=0.3, lfodest=AMP), ),
    ("Kalimba FM", "PERC", "A thumb piano: a plucked tine with a quick metallic overtone.",
     voice("KALIMBA", 5, 2, [op(1, 99, (99, 45, 30, 45, 99, 40, 0, 0), 3, 3), op(5.9, 62, (99, 80, 50, 60, 99, 0, 0, 0), 5, 3),
                             op(2, 70, (99, 60, 40, 45, 99, 0, 0, 0), 3, 3), op(8, 40, (99, 90, 60, 60, 99, 0, 0, 0), 4, 3)]),
     dict(rvmix=0.25)),
    ("Celesta FM", "BELL", "Tiny bells for the high octaves. Delicate.",
     voice("CELESTA", 5, 0, [op(1, 99, (99, 40, 28, 45, 99, 55, 0, 0), 3, 3), op(4, 55, (99, 60, 40, 50, 99, 20, 0, 0), 4, 3),
                             op(2, 70, (99, 50, 30, 45, 99, 30, 0, 0), 3, 3, 8), op(8, 45, (99, 70, 50, 60, 99, 0, 0, 0), 4, 3)], transpose=36),
     dict(rvmix=0.3)),
    ("Steel Drum FM", "PERC", "Island steel pan: bright, ringing, a little bent.",
     voice("STEEL PAN", 5, 3, [op(1, 99, (99, 40, 30, 45, 99, 50, 0, 0), 3, 3), op(1.5, 65, (99, 60, 40, 50, 99, 25, 0, 0), 5, 3),
                               op(2, 80, (99, 45, 30, 45, 99, 40, 0, 0), 3, 3), op(3, 60, (99, 70, 45, 50, 99, 0, 0, 0), 5, 3)]),
     dict(rvmix=0.25)),
    ("Clav FM", "KEYS", "A clavinet-style bite: buzzy attack, quick damp. Funk comping.",
     voice("CLAV", 5, 6, [op(1, 99, (99, 45, 30, 75, 99, 75, 0, 0), 3, 3), op(1, 82, (99, 55, 40, 75, 99, 60, 0, 0), 6, 3),
                          op(3, 80, (99, 50, 30, 75, 99, 60, 0, 0), 3, 3), op(2, 70, (99, 60, 40, 75, 99, 40, 0, 0), 5, 3)]),
     dict(rvmix=0.1)),
    ("Harpsichord FM", "KEYS", "Plucked, bright and baroque, with a second rank an octave up.",
     voice("HARPSICH", 5, 5, [op(1, 99, (99, 40, 25, 70, 99, 60, 0, 0), 1, 3), op(3, 75, (99, 50, 30, 70, 99, 50, 0, 0), 4, 3),
                              op(2, 85, (99, 40, 25, 70, 99, 60, 0, 0), 1, 3), op(5, 65, (99, 50, 30, 70, 99, 40, 0, 0), 4, 3)]),
     dict(rvmix=0.25)),
    ("Koto FM", "PLUCK", "A plucked silk string with a hard attack and a bending decay.",
     voice("KOTO", 5, 4, [op(1, 99, (99, 50, 30, 50, 99, 45, 0, 0), 3, 3), op(3, 72, (99, 70, 40, 50, 99, 20, 0, 0), 6, 3),
                          op(1, 80, (99, 55, 30, 50, 99, 40, 0, 0), 2, 3, 9), op(5, 55, (99, 80, 50, 50, 99, 0, 0, 0), 5, 3)],
           peg=(99, 60, 99, 99, 54, 50, 50, 50)),
     dict(rvmix=0.3)),
    ("Pluck Guitar FM", "PLUCK", "A nylon-ish pluck: soft attack partials fading to a round tone.",
     voice("FM GUITAR", 5, 3, [op(1, 99, PLUCK_C, 2, 3), op(1, 75, PLUCK_M, 5, 3), op(2, 75, PLUCK_C, 2, 3, 8), op(3, 60, PLUCK_M, 5, 3)]),
     dict(rvmix=0.2)),
    ("Drawbar Organ", "ORGAN", "All six operators as drawbars: sub, unison, octave, twelfth...",
     voice("DRAWBAR", 32, 0, [op(0.5, 85, ORGAN, 0, 0), op(1, 92, ORGAN, 0, 0), op(1.5, 78, ORGAN, 0, 0), op(2, 82, ORGAN, 0, 0),
                              op(3, 72, ORGAN, 0, 0), op(4, 70, ORGAN, 0, 0)]),
     dict(chorus=0.5, rvmix=0.2)),
    ("Perc Organ", "ORGAN", "Drawbars with a percussive third-harmonic click on every key.",
     voice("PERC ORG", 32, 0, [op(0.5, 82, ORGAN, 0, 0), op(1, 92, ORGAN, 0, 0), op(2, 80, ORGAN, 0, 0), op(3, 85, (99, 50, 30, 75, 99, 0, 0, 0), 0, 0),
                               op(4, 60, ORGAN, 0, 0), op(8, 50, ORGAN, 0, 0)]),
     dict(chorus=0.4, rvmix=0.2)),
    ("Reed Organ", "ORGAN", "A breathy harmonium: one stacked reed with a slow swell.",
     voice("HARMONIUM", 1, 4, [op(1, 99, (60, 50, 99, 70, 99, 99, 99, 0), 0, 1), op(1, 70, (55, 50, 99, 70, 99, 95, 95, 0), 1, 1),
                               op(2, 85, (60, 50, 99, 70, 99, 99, 99, 0), 0, 1, 8), op(3, 62, (55, 50, 99, 70, 99, 90, 90, 0), 1, 1)]),
     dict(chorus=0.3, rvmix=0.25)),
    ("FM Flute", "LEAD", "Slow-blown, a little breath from the feedback, gentle vibrato.",
     voice("FLUTE", 2, 7, [op(1, 99, (55, 45, 99, 60, 99, 95, 92, 0), 1, 2), op(1, 55, (50, 40, 99, 60, 99, 80, 75, 0), 2, 2),
                           op(2, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(1, 40, (80, 40, 99, 60, 99, 70, 65, 0), 0, 2)],
           lfo=(34, 40, 6, 0, 0, 4), pms=3),
     dict(poly=4, rvmix=0.3)),
    ("FM Strings", "STRINGS", "Two detuned stacks with a slow bow. Lush ensemble pad.",
     voice("STRINGS", 1, 5, [op(1, 99, PAD_C, 1, 1), op(1, 72, PAD_M, 2, 1), op(1, 95, PAD_C, 1, 1, 10), op(1, 70, PAD_M, 2, 1, 4),
                             op(2, 55, PAD_M, 1, 1), op(1, 0, PAD_M, 0, 1)], lfo=(30, 50, 5, 0, 0, 4), pms=2),
     dict(chorus=0.6, rvmix=0.35)),
    ("Vox Pad", "CHOIR", "A vowel-like formant from a high modulator: soft 'ooh' voices.",
     voice("VOX PAD", 1, 3, [op(1, 99, PAD_C, 1, 1), op(2, 58, PAD_M, 1, 1), op(1, 92, PAD_C, 1, 1, 9), op(3, 50, PAD_M, 1, 1, 5),
                             op(1, 0, PAD_M, 0, 1), op(1, 0, PAD_M, 0, 1)], lfo=(32, 50, 6, 0, 0, 4), pms=2),
     dict(chorus=0.5, rvmix=0.4)),
    ("Pad Wash", "PAD", "Slow everything: a soft digital wash for long chords.",
     voice("PAD WASH", 5, 2, [op(1, 99, (35, 20, 20, 30, 99, 90, 85, 0), 1, 1), op(2, 60, (30, 20, 20, 30, 99, 80, 70, 0), 1, 1),
                              op(1, 90, (35, 20, 20, 30, 99, 90, 85, 0), 1, 1, 11), op(3, 50, (25, 20, 20, 30, 99, 75, 60, 0), 1, 1, 3),
                              op(0.5, 85, (35, 20, 20, 30, 99, 90, 85, 0), 1, 1), op(1, 45, (25, 20, 20, 30, 99, 70, 60, 0), 1, 1)]),
     dict(chorus=0.5, rvmix=0.5, rvsize=0.85)),
    ("Digital Pad", "PAD", "Inharmonic ratios and slow modulators: a metallic, evolving pad.",
     voice("DIGI PAD", 5, 4, [op(1, 99, PAD_C, 1, 1), op(1.41, 65, (30, 15, 20, 30, 99, 60, 90, 0), 1, 1), op(1, 90, PAD_C, 1, 1, 10),
                              op(2.82, 55, (25, 12, 20, 30, 99, 50, 85, 0), 1, 1), op(0.5, 80, PAD_C, 1, 1), op(3.5, 45, (20, 12, 20, 30, 99, 40, 80, 0), 1, 1)]),
     dict(chorus=0.4, rvmix=0.45)),
    ("Brass Section", "BRASS", "Modulators that swell after the attack: a punchy horn section.",
     voice("BRASS", 22, 7, [op(1, 99, BRASS_C, 2, 2), op(1, 80, BRASS_M, 4, 2), op(1, 95, BRASS_C, 2, 2, 9), op(1, 93, BRASS_C, 2, 2, 5),
                            op(1, 90, BRASS_C, 2, 2, 8), op(1, 72, BRASS_M, 4, 2)], peg=(85, 50, 99, 99, 46, 50, 50, 50)),
     dict(rvmix=0.25, chorus=0.2)),
    ("Horn Pad", "BRASS", "Soft French-horn-like swells for slow chords.",
     voice("HORN PAD", 1, 4, [op(1, 99, (50, 35, 30, 45, 99, 92, 88, 0), 1, 1), op(1, 68, (40, 30, 30, 45, 99, 85, 75, 0), 2, 1),
                              op(1, 90, (50, 35, 30, 45, 99, 92, 88, 0), 1, 1, 9), op(1, 60, (40, 30, 30, 45, 99, 80, 70, 0), 2, 1)]),
     dict(chorus=0.3, rvmix=0.35)),
    ("Square Lead FM", "LEAD", "Feedback all the way up on a single stack: a hollow, buzzy lead.",
     voice("SQR LEAD", 1, 7, [op(1, 99, (99, 50, 99, 60, 99, 95, 92, 0), 1, 2), op(1, 82, (99, 50, 99, 60, 99, 90, 85, 0), 2, 2),
                              op(1, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(2, 70, (99, 50, 99, 60, 99, 90, 85, 0), 1, 2)],
           lfo=(35, 35, 7, 0, 0, 4), pms=3),
     dict(poly=1, glide=1, rvmix=0.2, dlmix=0.15, dldiv=D8D)),
    ("Sync Lead FM", "LEAD", "A bright, tearing lead from a high-index stack.",
     voice("SYNC LEAD", 1, 6, [op(1, 99, (99, 50, 99, 60, 99, 95, 92, 0), 1, 2), op(2, 85, (99, 55, 99, 60, 99, 80, 70, 0), 3, 2),
                               op(1, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(3, 80, (99, 60, 99, 60, 99, 70, 60, 0), 3, 2)],
           lfo=(35, 35, 7, 0, 0, 4), pms=3),
     dict(poly=1, glide=1, rvmix=0.2, dlmix=0.2, dldiv=D8D)),
    ("Harmonica FM", "LEAD", "Reedy and nasal with a bluesy wobble.",
     voice("HARMONICA", 5, 6, [op(1, 99, (75, 50, 99, 60, 99, 90, 88, 0), 2, 2), op(3, 66, (70, 50, 99, 60, 99, 85, 80, 0), 4, 2),
                               op(1, 85, (75, 50, 99, 60, 99, 90, 88, 0), 2, 2, 9), op(1, 72, (70, 50, 99, 60, 99, 85, 80, 0), 4, 2)],
           lfo=(40, 30, 9, 0, 0, 4), pms=3),
     dict(poly=4, rvmix=0.2)),
    ("Metallic Hit", "FX", "A clang of inharmonic partials, for hits and accents.",
     voice("METAL HIT", 5, 7, [op(1, 99, (99, 35, 25, 40, 99, 40, 0, 0), 3, 2), op(1.73, 85, (99, 40, 30, 40, 99, 30, 0, 0), 5, 2),
                               op(2.37, 90, (99, 35, 25, 40, 99, 40, 0, 0), 3, 2), op(3.81, 80, (99, 45, 30, 40, 99, 20, 0, 0), 5, 2),
                               op(0.5, 80, (99, 35, 25, 40, 99, 30, 0, 0), 3, 2), op(5.41, 75, (99, 50, 30, 40, 99, 10, 0, 0), 5, 2)]),
     dict(rvmix=0.35)),
    ("Gong", "FX", "A deep, shimmering gong that rings for seconds.",
     voice("GONG", 5, 5, [op(1, 99, (99, 20, 15, 25, 99, 75, 0, 0), 2, 1), op(1.41, 80, (99, 20, 15, 25, 99, 70, 0, 0), 3, 1),
                          op(0.5, 92, (99, 18, 15, 25, 99, 80, 0, 0), 2, 1), op(2.37, 75, (99, 22, 15, 25, 99, 65, 0, 0), 3, 1),
                          op(1.73, 85, (99, 20, 15, 25, 99, 70, 0, 0), 2, 1), op(3.17, 70, (99, 25, 15, 25, 99, 60, 0, 0), 3, 1)]),
     dict(rvmix=0.45, rvsize=0.85, oct=-1)),
    ("Sitar FM", "PLUCK", "A buzzing, sympathetic pluck with a bend on the attack.",
     voice("SITAR", 5, 7, [op(1, 99, (99, 35, 25, 45, 99, 60, 0, 0), 2, 3), op(1, 85, (99, 30, 25, 45, 99, 75, 0, 0), 4, 3),
                           op(2, 80, (99, 35, 25, 45, 99, 50, 0, 0), 2, 3, 9), op(5, 70, (99, 40, 25, 45, 99, 50, 0, 0), 4, 3)],
           peg=(99, 50, 99, 99, 53, 50, 50, 50)),
     dict(rvmix=0.3, chorus=0.2)),
    ("Noise Hit", "DRUM", "Feedback driven into noise: a snare-like FM burst.",
     voice("NOISE HIT", 1, 7, [op(1, 99, (99, 70, 40, 60, 99, 0, 0, 0), 3, 2), op(7.33, 99, (99, 70, 40, 60, 99, 0, 0, 0), 5, 2),
                               op(1, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(1, 0, ORGAN, 0, 0), op(13.7, 99, (99, 60, 40, 60, 99, 0, 0, 0), 5, 2)]),
     dict(poly=4, rvmix=0.15)),
]

ENGINE = dict(
    key="FM", name="FM", title="FM SYNTHESIS",
    info=["Six-operator FM from Raph Levien's MSFA",
          "(Apache-2.0), the DX7-compatible core that",
          "Dexed grew from. Every FM cart is a voice",
          "written for Z-Synth in the DX7 format.",
          "TONE: BRIGHT  FEEDBACK  MOD DECAY  DETUNE",
          "BRIGHT and MOD DECAY shift the modulators;",
          "the AMP column shifts the carriers. Centre =",
          "as written. 8 voices."],
    carts=[C(n, t, d, dx, **kw) for (n, t, d, dx, kw) in V])

# ---- 1.1: fourteen more
V2 = [
    ("Wurli FM", "KEYS", "A reed electric piano: nasal bark when you dig in.",
     voice("WURLI", 5, 5, [op(1, 99, (96, 30, 25, 67, 99, 70, 0, 0), 3, 3), op(1, 78, (95, 45, 35, 70, 99, 60, 0, 0), 7, 3),
                           op(1, 90, (96, 30, 25, 67, 99, 70, 0, 0), 2, 3, 8), op(3, 62, (95, 55, 35, 70, 99, 40, 0, 0), 6, 3)]),
     dict(lfodest=AMP, rvmix=0.2), ),
    ("Toy Piano", "KEYS", "Tiny struck rods, bright and a little out of tune.",
     voice("TOY PIANO", 5, 2, [op(1, 99, (99, 50, 35, 60, 99, 30, 0, 0), 3, 4), op(6.3, 62, (99, 70, 45, 60, 99, 0, 0, 0), 4, 4),
                               op(3, 75, (99, 55, 35, 60, 99, 20, 0, 0), 3, 4, 10), op(9.4, 50, (99, 80, 50, 60, 99, 0, 0, 0), 4, 4)], transpose=36),
     dict(rvmix=0.25)),
    ("Synth Bass FM", "BASS", "Hollow and round with a wide sweet spot: the pop synth bass.",
     voice("SYN BASS", 1, 6, [op(0.5, 99, (99, 40, 30, 65, 99, 85, 0, 0), 2, 3), op(1, 78, (99, 50, 35, 65, 99, 55, 0, 0), 6, 3),
                              op(0.5, 80, (99, 40, 30, 65, 99, 85, 0, 0), 2, 3), op(0.5, 72, (99, 55, 35, 65, 99, 50, 0, 0), 5, 3), op(1, 50, (99, 65, 35, 65, 99, 20, 0, 0), 4, 3)]),
     dict(poly=4, rvmix=0.0)),
    ("Sub Sine Bass", "BASS", "A sine an octave down with a click of attack. Pure weight.",
     voice("SUB SINE", 5, 0, [op(0.5, 99, (99, 35, 30, 60, 99, 95, 0, 0), 1, 2), op(1, 40, (99, 85, 50, 60, 99, 0, 0, 0), 4, 2)]),
     dict(poly=4, rvmix=0.0)),
    ("Ice Bells", "BELL", "High, thin, crystalline bells with a slow shimmer.",
     voice("ICE BELLS", 5, 1, [op(2, 99, BELL_C, 2, 3), op(9.42, 55, BELL_M, 3, 3), op(4, 85, BELL_C, 2, 3, 9), op(11.1, 50, BELL_M, 3, 3, 5),
                               op(1, 70, (99, 35, 25, 35, 99, 40, 0, 0), 2, 3)]),
     dict(rvmix=0.45, chorus=0.3, dlmix=0.15, dldiv=D8D)),
    ("Chime Pad", "PAD", "A bell attack that melts into a held pad.",
     voice("CHIME PAD", 5, 3, [op(1, 99, (80, 30, 20, 35, 99, 90, 80, 0), 1, 1), op(3.5, 62, (99, 35, 25, 35, 99, 40, 20, 0), 3, 1),
                               op(1, 92, (45, 30, 20, 35, 99, 90, 85, 0), 1, 1, 10), op(2, 55, (40, 30, 20, 35, 99, 80, 70, 0), 2, 1, 4)]),
     dict(chorus=0.5, rvmix=0.45)),
    ("Sweep Pad FM", "PAD", "Modulators that take four seconds to open: the pad blooms.",
     voice("SWEEP PAD", 1, 5, [op(1, 99, PAD_C, 1, 1), op(1, 82, (22, 30, 25, 40, 99, 90, 85, 0), 1, 1), op(1, 95, PAD_C, 1, 1, 10),
                               op(2, 76, (18, 30, 25, 40, 99, 85, 80, 0), 1, 1, 4), op(3, 55, (15, 30, 25, 40, 99, 80, 70, 0), 1, 1)]),
     dict(chorus=0.5, rvmix=0.45, rvsize=0.8)),
    ("Jazz Organ", "ORGAN", "Three low drawbars only: mellow chords for comping.",
     voice("JAZZ ORG", 32, 0, [op(0.5, 92, ORGAN, 0, 0), op(1.5, 88, ORGAN, 0, 0), op(1, 92, ORGAN, 0, 0)]),
     dict(chorus=0.6, rvmix=0.2)),
    ("Rock Organ", "ORGAN", "Feedback grit on full drawbars: an overdriven tonewheel roar.",
     voice("ROCK ORG", 31, 6, [op(0.5, 90, ORGAN, 0, 0), op(1, 95, ORGAN, 0, 0), op(1.5, 85, ORGAN, 0, 0), op(2, 88, ORGAN, 0, 0),
                               op(3, 82, ORGAN, 0, 0), op(1, 80, ORGAN, 0, 0)]),
     dict(chorus=0.7, rvmix=0.2)),
    ("Clarinet FM", "LEAD", "Odd harmonics from a 1:2 stack: hollow and woody.",
     voice("CLARINET", 1, 3, [op(1, 99, (60, 50, 99, 60, 99, 95, 92, 0), 1, 2), op(2, 70, (55, 50, 99, 60, 99, 85, 80, 0), 2, 2)],
           lfo=(34, 40, 5, 0, 0, 4), pms=2),
     dict(poly=4, rvmix=0.3)),
    ("Trumpet FM", "BRASS", "One bright stack with a brassy spit on the attack.",
     voice("TRUMPET", 1, 7, [op(1, 99, (75, 45, 35, 60, 99, 92, 88, 0), 2, 2), op(1, 84, (70, 40, 35, 60, 99, 80, 72, 0), 5, 2)],
           lfo=(36, 45, 6, 0, 0, 4), pms=2, peg=(90, 60, 99, 99, 47, 50, 50, 50)),
     dict(poly=4, rvmix=0.25)),
    ("Bass Lead FM", "LEAD", "A fat, buzzy mono lead that doubles as a bass.",
     voice("BASS LEAD", 1, 7, [op(1, 99, (99, 50, 99, 65, 99, 95, 92, 0), 1, 2), op(1, 88, (99, 45, 99, 65, 99, 85, 78, 0), 3, 2),
                               op(0.5, 92, (99, 50, 99, 65, 99, 95, 92, 0), 1, 2), op(1, 80, (99, 45, 99, 65, 99, 80, 70, 0), 3, 2)]),
     dict(poly=1, glide=1, rvmix=0.15, dlmix=0.12)),
    ("Log Drum", "PERC", "A hollow wooden thud with pitch: garage and amapiano bass hits.",
     voice("LOG DRUM", 5, 4, [op(0.5, 99, (99, 45, 35, 55, 99, 40, 0, 0), 3, 2), op(1, 80, (99, 75, 45, 60, 99, 0, 0, 0), 5, 2),
                              op(1, 70, (99, 60, 40, 55, 99, 0, 0, 0), 3, 2), op(2.5, 60, (99, 85, 50, 60, 99, 0, 0, 0), 5, 2)],
           peg=(99, 70, 99, 99, 56, 50, 50, 50)),
     dict(poly=4, rvmix=0.1)),
    ("Cowbell FM", "DRUM", "Two clanging inharmonic carriers, short. More of it.",
     voice("COWBELL", 5, 2, [op(1, 99, (99, 60, 40, 60, 99, 20, 0, 0), 2, 2), op(1.48, 78, (99, 65, 40, 60, 99, 10, 0, 0), 3, 2),
                             op(1.5, 95, (99, 60, 40, 60, 99, 20, 0, 0), 2, 2), op(2.2, 70, (99, 70, 40, 60, 99, 0, 0, 0), 3, 2)]),
     dict(poly=4, rvmix=0.15, oct=1)),
]
ENGINE["carts"] += [C(n, t, d, dx, **kw) for (n, t, d, dx, kw) in V2]
