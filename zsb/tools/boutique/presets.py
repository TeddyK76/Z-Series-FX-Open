"""presets.py -- Z-Boutique's presets: seven or eight per pedal, picked with PRESET (the data wheel or < >).

Every pedal gets the presets of its kind (drive, fuzz, delay, reverb, modulation, filter, compressor, pitch/synth),
written as settings for the roles its controls play (gain, level, tone, mix, time...), found from the control
labels; a pedal with a voicing selector (MODE, VOICE, CLIP...) also gets one preset per voicing. HAND gives a pedal
its own list instead. A preset sets only what it names: everything else goes back to the pedal's default.
Values: knobs 0..1 (as the control's own travel), switches and selectors by position."""
import re

ROLES = [
    ("vol", r"^(VOLUME|VOL|LEVEL|OUTPUT|MASTER|LOUDNESS)\b"),
    ("gain", r"^(GAIN|DRIVE|FUZZ|DIST|SUSTAIN|ATTACK|INPUT|SATURATE|COMP|BOOST)\b"),
    ("tone", r"^(TONE|FILTER|FOCUS|EQ|COLOR|DAMPEN|LPF|LO-FI|AGE)\b"),
    ("bass", r"^(BASS|LOW)\b"),
    ("mid", r"^(MID|MIDS|MIDDLE)\b"),
    ("treble", r"^(TREBLE|HIGH|PRESENCE|HI DAMP)\b"),
    ("mix", r"^(MIX|BLEND|ECHO|D-C-V)\b"),
    ("time", r"^(TIME|DELAY|WINDOW|LAG TIME)\b"),
    ("fb", r"^(REPEATS|FEEDBACK|REGEN|FDBK|REFLECT|MAGIC|SHIFT)\b"),
    ("decay", r"^(DECAY|DWELL|LENGTH|SPACE|VERB)\b"),
    ("rate", r"^(RATE|SPEED|TRACKING)\b"),
    ("depth", r"^(DEPTH|INTENSITY|INTENS|WIDTH|WOBBLE)\b"),
    ("mod", r"^(MOD|MODULATE|WOW|WOW&FLUT|ENSEMBLE|MODIFY)\b"),
]
def role(label, kind):
    for r, pat in ROLES:
        if re.match(pat, label):
            if r == "gain" and label in ("SUSTAIN",) and kind in ("delay", "reverb"): return "fb"
            if r == "gain" and label == "BOOST" and kind == "drive": return "boost"
            if r == "gain" and label == "ATTACK" and kind not in ("fuzz",): return None
            if r == "gain" and label == "COMP" and kind not in ("comp", "fuzz"): return None
            return r
    return None

def kind_of(p):
    t = p["type"]
    for k, words in (("comp", ("COMPRESS",)), ("reverb", ("REVERB",)), ("delay", ("DELAY", "ECHO", "TAPE")), ("fuzz", ("FUZZ",)),
                     ("filter", ("FILTER", "EQ", "MID-SWEEP")), ("synth", ("SYNTH", "ORGAN", "OCTAVE", "PITCH", "SAMPLER", "SUSTAIN PEDAL", "CRUSH")),
                     ("mod", ("CHORUS", "VIBE", "VIBRATO", "PHASER", "TREMOLO", "ROTARY", "MODULAT", "RING")),
                     ("drive", ("DRIVE", "DISTORTION", "BOOST", "PREAMP", "OVERDRIVE", "PLEXI", "AMP", "STACK"))):
        if any(w in t for w in words): return k
    return "drive"

TEMPLATES = {
    "drive": [("Clean Boost", dict(gain=0.12, vol=0.72, tone=0.55)), ("Edge of Breakup", dict(gain=0.35, vol=0.55, tone=0.5)),
              ("Crunch", dict(gain=0.58, vol=0.5, tone=0.55)), ("Singing Lead", dict(gain=0.82, vol=0.5, tone=0.62, mid=0.65)),
              ("Doom Wall", dict(gain=1.0, vol=0.45, tone=0.3, bass=0.75, mid=0.4)), ("Tight Metal", dict(gain=0.75, vol=0.5, tone=0.62, bass=0.38, mid=0.42, treble=0.66)),
              ("Blues Bite", dict(gain=0.45, vol=0.55, tone=0.62)), ("Fat Rhythm", dict(gain=0.66, vol=0.5, tone=0.45, bass=0.66)),
              ("Dark Grit", dict(gain=0.5, vol=0.5, tone=0.2)), ("Max Gain", dict(gain=1.0, vol=0.45, tone=0.55))],
    "fuzz": [("Vintage Fuzz", dict(gain=0.55, vol=0.5, tone=0.5)), ("Wall of Fuzz", dict(gain=0.9, vol=0.48, tone=0.42)),
             ("Sludge", dict(gain=1.0, vol=0.45, tone=0.22, bass=0.85)), ("Bright Lead", dict(gain=0.75, vol=0.5, tone=0.78)),
             ("Cleaned Up", dict(gain=0.3, vol=0.6, tone=0.55)),
              ("Woolly Low", dict(gain=0.65, vol=0.5, tone=0.3)), ("Max Fuzz", dict(gain=1.0, vol=0.45, tone=0.5)),
             ("Sputter Doom", dict(gain=1.0, vol=0.5, tone=0.15)), ("Thin and Nasty", dict(gain=0.85, vol=0.5, tone=0.9, bass=0.3))],
    "delay": [("Slapback", dict(time=0.08, fb=0.1, mix=0.38)), ("Quarter Echo", dict(time=0.45, fb=0.35, mix=0.35)),
              ("Dub Space", dict(time=0.58, fb=0.7, mix=0.45, tone=0.3)), ("Ambient Wash", dict(time=0.72, fb=0.62, mix=0.55, mod=0.5, depth=0.5)),
              ("Runaway", dict(time=0.4, fb=0.95, mix=0.5)),
              ("Short Doubler", dict(time=0.03, fb=0.0, mix=0.45)), ("Eighth Bounce", dict(time=0.3, fb=0.4, mix=0.35)),
              ("Tape Haze", dict(time=0.5, fb=0.45, mix=0.4, tone=0.3, mod=0.6, depth=0.6)), ("Long Drone Echo", dict(time=0.9, fb=0.8, mix=0.55, tone=0.35))],
    "reverb": [("Small Room", dict(decay=0.22, mix=0.3)), ("Concert Hall", dict(decay=0.55, mix=0.42)),
               ("Ambient Bloom", dict(decay=0.85, mix=0.55, mod=0.5, depth=0.5)), ("Endless Drone", dict(decay=1.0, mix=0.7, tone=0.45)),
               ("Dark Cave", dict(decay=0.78, mix=0.5, tone=0.18)),
              ("Subtle Air", dict(decay=0.3, mix=0.18)), ("Plate Sheen", dict(decay=0.4, mix=0.35, tone=0.7)),
               ("Huge Shimmer", dict(decay=0.9, mix=0.6, mod=0.7, tone=0.7)), ("Washed Out", dict(decay=0.95, mix=0.9))],
    "mod": [("Subtle Shimmer", dict(depth=0.3, rate=0.25, mix=0.4)), ("Classic", dict(depth=0.55, rate=0.4, mix=0.5)),
            ("Slow Seasick", dict(depth=0.92, rate=0.12, mix=0.55)), ("Fast Warble", dict(depth=0.6, rate=0.82, mix=0.5)),
            ("Deep Throb", dict(depth=1.0, rate=0.45, fb=0.6, mix=0.6)),
              ("Gentle Wobble", dict(depth=0.2, rate=0.15, mix=0.35)), ("Underwater", dict(depth=0.8, rate=0.3, tone=0.3, mix=0.7)),
            ("Tremble", dict(depth=0.4, rate=0.95, mix=0.5)), ("Max Throb", dict(depth=1.0, rate=0.7, mix=0.65))],
    "filter": [("Gentle", dict(gain=0.35, depth=0.4)), ("Funky", dict(gain=0.6, depth=0.7)), ("Vocal Quack", dict(gain=0.85, depth=0.9)),
              ("Slow Sweep", dict(gain=0.4, depth=1.0, rate=0.1)), ("Bassy Wah", dict(gain=0.7, depth=0.6, tone=0.3)),
               ("Synth Squelch", dict(gain=0.9, depth=1.0, tone=0.8)), ("Subtle Funk", dict(gain=0.45, depth=0.5)), ("Wide Open", dict(gain=1.0, depth=1.0))],
    "comp": [("Light Touch", dict(gain=0.3, mix=0.6, vol=0.5)), ("Country Squash", dict(gain=0.7, mix=0.85, tone=0.62, vol=0.55)),
             ("Endless Sustain", dict(gain=0.92, mix=1.0, vol=0.5)), ("Parallel Punch", dict(gain=0.8, mix=0.45, vol=0.55)),
              ("Bass Glue", dict(gain=0.55, mix=0.8, tone=0.4, vol=0.55)), ("Clean Snap", dict(gain=0.4, mix=0.7, tone=0.6, vol=0.5)),
             ("Squishy Pop", dict(gain=0.85, mix=0.9, tone=0.7, vol=0.55))],
    "synth": [("Subtle", dict(mix=0.3, gain=0.3, depth=0.3)), ("Half and Half", dict(mix=0.5, gain=0.5, depth=0.5)),
              ("Full On", dict(mix=0.85, gain=0.8, depth=0.75)), ("Lo-Fi Drift", dict(mix=0.6, tone=0.3, mod=0.6)),
              ("Ghost Layer", dict(mix=0.2, gain=0.4, depth=0.4)), ("Deep Drone", dict(mix=0.9, gain=1.0, tone=0.3)),
              ("Bright Chaos", dict(mix=0.7, depth=1.0, tone=0.8)), ("Glitch Bed", dict(mix=0.6, mod=1.0, gain=0.6))],
}
MODE_LABELS = ("MODE", "VOICE", "TYPE", "CLIP", "WAVE", "ALGO", "HEAD", "AGGRESS", "CONTOUR")

# a few pedals get their own presets (by label: value, or a selector position by option text)
HAND = {
    "life": [("Monolith Drone", {"DIST": 0.85, "OCTAVE": 0.6, "TONE": 0.35, "LOWS": "OPEN"}), ("Octave Scream", {"DIST": 0.6, "OCTAVE": 1.0, "TONE": 0.6}),
             ("Thick Doom", {"DIST": 1.0, "OCTAVE": 0.2, "TONE": 0.25, "LOWS": "OPEN"}), ("Tight Sludge", {"DIST": 0.8, "OCTAVE": 0.3, "TONE": 0.45, "LOWS": "TIGHT"})],
    "precision": [("Metal Tighten", {"DRIVE": 0.2, "ATTACK": 0.6, "GATE": 0.3, "VOLUME": 0.6}), ("Djent Snap", {"DRIVE": 0.35, "ATTACK": 0.85, "GATE": 0.45, "BRIGHT": "ON"}),
                  ("Death Metal", {"DRIVE": 0.5, "ATTACK": 0.5, "GATE": 0.55, "VOLUME": 0.55}), ("Gentle Push", {"DRIVE": 0.1, "ATTACK": 0.3, "GATE": 0.0})],
    "hailsatan": [("Black Metal", {"GAIN": 0.85, "TONE": 0.7, "CONTOUR": "SCOOP"}), ("Death Grind", {"GAIN": 1.0, "TONE": 0.55, "CONTOUR": "MID"}),
                  ("Crust Punk", {"GAIN": 0.6, "TONE": 0.6, "CONTOUR": "FLAT"}), ("Doom Chug", {"GAIN": 0.9, "TONE": 0.3, "CONTOUR": "SCOOP"})],
    "plus": [("Pad Hold", {"SUSTAIN": 0.85, "TAIL": 0.5, "RISE": 0.35, "BLEND": 0.7}), ("Quick Swell", {"SUSTAIN": 0.6, "TAIL": 0.25, "RISE": 0.1, "BLEND": 0.6}),
             ("Endless Drone", {"SUSTAIN": 1.0, "TAIL": 0.8, "RISE": 0.6, "BLEND": 0.85})],
}

def build(p):
    k = kind_of(p)
    ctl = p["ctl"]
    roles = [role(c.get("qname", c["label"]).upper(), k) if c["t"] == "knob" else None for c in ctl]
    def apply(spec):
        out = {}
        for i, r in enumerate(roles):
            if r and r in spec: out[i] = float(spec[r])
            if r == "boost" and "gain" in spec: out[i] = 0.4
        return out
    pres = []
    if p["key"] in HAND:
        for name, spec in HAND[p["key"]]:
            out = {}
            for i, c in enumerate(ctl):
                v = spec.get(c.get("qname", c["label"]))
                if v is None: continue
                if isinstance(v, str): out[i] = c["opts"].index(v) / max(1, len(c["opts"]) - 1)
                else: out[i] = float(v)
            pres.append((name, out))
        for name, spec in TEMPLATES[k]:   # then the usual ones of its kind, up to eight
            vals = apply(spec)
            if vals and len(pres) < 8: pres.append((name, vals))
        return pres
    for name, spec in TEMPLATES[k]:
        vals = apply(spec)
        if vals: pres.append((name, vals))
    # a pedal with a voicing selector: one preset per voicing, at a middling setting
    sel = next((i for i, c in enumerate(ctl) if c["t"] in ("rot", "sw") and c["label"] in MODE_LABELS and len(c["opts"]) >= 3), None)
    if sel is not None and k in ("drive", "fuzz", "mod", "reverb", "delay"):
        c = ctl[sel]
        names = dict(re.findall(r"(\d+) ([^,]+)", c["help"]))
        base = dict(TEMPLATES[k][1 if k != "drive" else 2][1])
        modes = []
        for j, o in enumerate(c["opts"]):
            nm = names.get(o)
            if nm: nm = nm.strip(); nm = nm[0].upper() + nm[1:]
            else: nm = "%s %s" % (c["label"].title(), o)
            v = apply(base); v[sel] = j / (len(c["opts"]) - 1)
            pre = {"drive": "", "fuzz": "", "mod": "", "reverb": "", "delay": ""}[k]
            modes.append((("%s %s" % (pre, nm)).strip(), v))
        pres = modes if len(modes) >= 6 else pres[:max(3, 8 - len(modes))] + modes + pres[max(3, 8 - len(modes)):]
    seen = set(); out = []
    for name, v in pres:
        name = name[:18]
        if name in seen: continue
        seen.add(name); out.append((name, v))
    if len(out) < 7:   # too few roles matched: settings across the knobs' travel
        knobs = [i for i, c in enumerate(ctl) if c["t"] == "knob"]
        for name, x in (("Gentle", 0.3), ("Medium", 0.55), ("Extreme", 0.85), ("Low", 0.15), ("Mid High", 0.7), ("Strong", 0.78), ("Quarter", 0.25)):
            if len(out) >= 7 or name in seen: continue
            out.append((name, {i: x for i in knobs[:4]}))
    return out[:8]
