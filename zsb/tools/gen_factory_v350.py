#!/usr/bin/env python3
"""gen_factory.py -- the plugin's built-in patches -> src/factory.h.

Each patch is up to 6 effects, in chain order, each with the pedal's knob values (by knob name;
knobs not named keep the effect's default). Validated against effects_db.json so a typo fails the build.
These chains are this plugin's own; the effects and knob ranges are the pedal's."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = json.load(open(os.path.join(ROOT, "data/ref/effects_db.json")))
BYNAME = {}
for g in ("stock", "custom"):
    for e in DB[g]:
        BYNAME.setdefault(e["name"], e)
BYNAME["NAM"] = next(e for e in DB["custom"] if e["name"] == "NAMLite — capture 1")
BYNAME["CabIR"] = next(e for e in DB["probes"] if e["name"] == "CabIR")

def sync(knobmax, idx):  # a tempo division on a Time knob (cap + division index)
    r = knobmax % 100
    cap = knobmax - r if r < 30 else knobmax
    return cap + idx

P = [
 ("Brit Stack", [("T Scream", {"Gain": 20, "Level": 120}), ("HW STACK", {}), ("CabIR", {}), ("Delay", {"Time": 320, "F.B": 25, "Mix": 20})]),
 ("Hall Pad", [("Comp", {"Sense": 5}), ("StereoCho", {"Depth": 60, "Rate": 14, "Mix": 40}), ("Hall", {"Decay": 18, "Mix": 45, "PreD": 40})]),
 ("TapeSpace", [("TapeEcho", {"Time": 420, "F.B": 45, "Mix": 45}), ("Spring", {"Decay": 15, "Mix": 30})]),
 ("Shimmer", [("Delay", {"Time": 600, "F.B": 40, "Mix": 30}), ("ShimmerRv", {"DECAY": 92, "MIX": 55})]),
 ("Dotted 8th", [("Delay", {"Time": sync(4022, 8), "F.B": 35, "Mix": 45}), ("Room", {"Decay": 10, "Mix": 30})]),
 ("AnalogDub", [("AnalogDly", {"Time": 380, "F.B": 70, "Mix": 50, "HiDMP": 5}), ("Plate", {"Decay": 60, "Mix": 35})]),
 ("LoFi Radio", [("BitCrush", {"Bit": 4, "SMPL": 8}), ("Exciter", {"Trebl": 30}), ("LO-FI Dly", {"TIME": 300, "F.B": 30})]),
 ("Swell Pad", [("SlowATTCK", {"Time": 30}), ("ModReverb", {"Decay": 24, "Mix": 60}), ("SlwAtkDly", {"TIME": 500})]),
 ("Oct Fuzz", [("Octave", {"Oct1": 70, "Oct2": 0}), ("FuzzSmile", {"Gain": 75, "Tone": 55, "Level": 80})]),
 ("Crunch", [("T Scream", {"Gain": 30, "Level": 110}), ("MS CRUNCH", {}), ("Room", {"Decay": 8, "Mix": 25})]),
 ("Hi-Gain", [("NoiseGate", {"THRSH": 10}), ("BGN DRIVE", {}), ("Delay", {"Time": 350, "F.B": 20, "Mix": 20}), ("Hall", {"Decay": 10, "Mix": 20})]),
 ("Blues Lead", [("OverDrive", {"Gain": 45}), ("US BLUES", {}), ("AnalogDly", {"Time": 330, "F.B": 30, "Mix": 30}), ("Room", {"Mix": 30})]),
 ("Funk Wah", [("Comp", {"Sense": 7}), ("AutoWah", {"Sense": 15, "Reso": 8}), ("Phaser", {"Rate": 8})]),
 ("Vibe Trem", [("TheVibe", {"Speed": 20}), ("Tremolo", {"Depth": 50, "Rate": 30}), ("Spring", {"Mix": 35})]),
 ("80s Chorus", [("CE-Cho5", {}), ("Delay", {"Time": 450, "F.B": 30, "Mix": 35}), ("Hall", {"Decay": 14, "Mix": 35})]),
 ("Jet Flange", [("Flanger", {"Depth": 80, "Rate": 6, "Reso": 17, "Mix": 70})]),
 ("Reverse", [("ReverseDL", {"Time": 900, "F.B": 30, "Bal": 60}), ("Hall", {"Decay": 20, "Mix": 40})]),
 ("Glitchy", [("Shatter", {"Chance": 60, "Mix": 70}), ("Dissolve", {"Chance": 50}), ("Plate", {"Mix": 35})]),
 ("Sub Drone", [("Arrakis", {"Detune": 70, "Mix": 60}), ("Galactic", {"Mix": 55})]),
 ("Synth Lead", [("NoiseGate", {"THRSH": 6}), ("StdSyn", {"Synth": 90, "Dry": 20}), ("ModDelay", {"Time": 380, "Mix": 35})]),
 ("Fifth Up", [("PitchSHFT", {"Shift": 19, "Bal": 40}), ("Hall", {"Decay": 16, "Mix": 40})]),
 ("Freeze", [("Stasis", {"Mix": 60}), ("Plate", {"Mix": 25})]),
 ("Slapback", [("SlapBackD", {"TIME": 98}), ("Spring", {"Decay": 12, "Mix": 35})]),
 ("Looper", [("Loop", {}), ("Room", {"Mix": 20})]),
 ("Plexi IR", [("NoiseGate", {"THRSH": 8}), ("MS 1959", {}), ("CabIR", {}), ("Room", {"Decay": 8, "Mix": 25})]),
 ("Space Hole", [("SpaceHole", {})]),
 ("Particles", [("ModDelay2", {"Time": 520, "Mix": 35}), ("ParticleR", {"MIX": 55})]),
 ("Ducker", [("DynaDelay", {"Time": 420, "Sense": 8, "F.B": 40}), ("DynaRev", {})]),
 ("Trem Verb", [("TremoloRv", {})]),
 ("Clean DI", [("Comp", {"Sense": 4}), ("GraphicEQ", {"160Hz": 13, "800Hz": 11, "6.4kHz": 14}), ("Room", {"Mix": 25})]),
 ("Rotary", [("Rt Closet", {"Mode": 0, "Drive": 30}), ("Room", {"Mix": 20})]),
 # amp + cab rigs (the CabIR pedal plays the IR picked on the LIBRARY page)
 ("Recto Rig", [("NoiseGate", {"THRSH": 10}), ("DZ DRIVE", {}), ("CabIR", {}), ("Hall", {"Decay": 8, "Mix": 15})]),
 ("Clean Amp", [("Comp", {"Sense": 5}), ("FD COMBO", {}), ("CabIR", {}), ("Spring", {"Mix": 30})]),
 ("Chime 30", [("MATCH 30", {}), ("CabIR", {}), ("ModDelay", {"Time": 380, "Mix": 25}), ("Room", {"Mix": 25})]),
 ("Doom Fuzz", [("GreatMuff", {"Gain": 85}), ("BG DRIVE", {}), ("CabIR", {}), ("Plate", {"Mix": 35})]),
 ("Metal IR", [("NoiseGate", {"THRSH": 12}), ("MetalWRLD", {}), ("REVO-1", {}), ("CabIR", {})]),
 ("Wah Crunch", [("AutoWah", {"Sense": 14}), ("MS CRUNCH", {}), ("CabIR", {}), ("Room", {"Mix": 25})]),
 ("Bass Rig", [("Comp", {"Sense": 6}), ("SuperB", {}), ("CabIR", {})]),
 # grab bag
 ("Glitch Bag", [("Taffy", {}), ("Scrub", {}), ("Sweep", {}), ("ParticleR", {})]),
 ("Organ Ride", [("Z-Organ", {}), ("Rt Closet", {"Mode": 0}), ("Room", {"Mix": 25})]),
 ("Wavefolder", [("WaveFold", {}), ("Sweep", {}), ("Delay", {"Time": 300, "F.B": 30, "Mix": 30})]),
 ("Seq Filter", [("SeqFLTR", {}), ("Delay", {"Time": 450, "F.B": 35, "Mix": 30}), ("Hall", {"Mix": 30})]),
 ("Octa Synth", [("Octave", {"Oct1": 60}), ("MonoSynth", {}), ("ModDelay", {"Time": 400, "Mix": 30})]),
 ("Tape Ghost", [("GenLoss", {}), ("TapeEcho", {"Time": 500, "F.B": 50, "Mix": 40}), ("ModReverb", {"Mix": 45})]),
 ("Ring Wreck", [("RingMod", {}), ("BitCrush", {"Bit": 6}), ("Delay", {"Time": 250, "F.B": 40, "Mix": 35})]),
]

def resolve(name, knobs):
    e = BYNAME.get(name)
    if not e: sys.exit("factory: unknown effect %r" % name)
    vals = [min(int(p["default"]), int(p["max"])) if 0 <= int(p["default"]) <= int(p["max"]) else 0 for p in e["params"][:9]]
    names = [p["name"].strip() for p in e["params"][:9]]
    for k, v in knobs.items():
        if k not in names: sys.exit("factory: %s has no knob %r (%s)" % (name, k, names))
        i = names.index(k)
        mx = int(e["params"][i]["max"])
        if not 0 <= v <= mx: sys.exit("factory: %s %s=%d outside 0..%d" % (name, k, v, mx))
        vals[i] = v
    return e["id"] & 0xffffffff, vals + [0] * (9 - len(vals))

out = ["/* Generated by tools/gen_factory.py -- do not edit. */", "#pragma once",
       "typedef struct { const char *name; int n; struct { uint32_t id; int on; int v[9]; } fx[6]; } factory_t;",
       "#define N_FACTORY %d" % len(P), "static const factory_t FACTORY[N_FACTORY] = {"]
for name, chain in P:
    if len(name) > 10: sys.exit("factory: name %r longer than 10" % name)
    if len(chain) > 6: sys.exit("factory: %r has more than 6 effects" % name)
    items = []
    for fx, knobs in chain:
        fid, v = resolve(fx, knobs)
        items.append("{0x%08xu, 1, {%s}}" % (fid, ",".join(map(str, v))))
    out.append('  {"%s", %d, {%s}},' % (name, len(chain), ", ".join(items)))
out.append("};")
open(os.path.join(ROOT, "src/factory.h"), "w").write("\n".join(out) + "\n")
print("factory patches:", len(P), file=sys.stderr)
