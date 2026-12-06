"""presets.py -- Z-XY Pad's 256 presets: eight banks of 32, each a pairing of two modules played from the pad.

A preset sets module A and module B, how they are wired (A>B, B>A or A+B side by side), the wet mix, the glide,
and for each module how far its two macros move with the pad (depth -100..100 %, 0 = the macro rests in the middle of
its range) and whether its macros are crossed (SWAP: macro 1 on Y, macro 2 on X). Patterns:
  BOTH  every macro on the pad                    XAYB  A's macro 1 on X, B's macro 1 on Y (B swapped)
  XAYA  A on both axes, B parked                  XAY2  A's macro 1 on X, B's macro 2 on Y
  XBYA  B's macro 1 on X, A's macro 1 on Y        X12   A's macro 1 on X and B's macro 2 on Y, plus A's macro 2 on Y"""
from modules import MODULES, CATS
KEYS = {m["key"] for m in MODULES}
PAT = {   # a1, a2, b1, b2, a_swap, b_swap
    "BOTH": (100, 100, 100, 100, 0, 0), "XAYB": (100, 0, 100, 0, 0, 1), "XAYA": (100, 100, 0, 0, 0, 0),
    "XAY2": (100, 0, 0, 100, 0, 0), "XBYA": (100, 0, 100, 0, 1, 0), "X12": (100, 100, 0, 100, 0, 0),
    "XBYB": (0, 0, 100, 100, 0, 0), "INV": (100, 100, -100, -100, 0, 0)}
ROUTE = {"A>B": 0, "B>A": 1, "A+B": 2}

def P(name, a, b, pat="BOTH", route="A>B", mix=100, glide=20, x=0.5, y=0.5):
    assert a in KEYS and b in KEYS, (name, a, b)
    assert len(name) <= 14, name
    return dict(name=name, a=a, b=b, pat=pat, route=route, mix=mix, glide=glide, x=x, y=y)

BANKS = {
 "FILTER": [
  P("Lowpass Echo", "lpf", "dly", "XAYB"), P("Hipass Echo", "hpf", "dly", "XAYB"), P("Acid Delay", "acid", "tape", "XAY2"),
  P("Acid Verb", "acid", "plate", "XAY2"), P("Band Talk", "bpf", "ping" if False else "pp", "XAYB"), P("Vowel Pong", "vowel", "pp", "XAYB"),
  P("DJ Kill", "djf", "iso", "XAYB"), P("DJ Echo Out", "djf", "dly", "XAYB"), P("DJ Wash", "djf", "hall", "XAY2"),
  P("Iso Repeat", "iso", "brpt", "XAYB", "B>A"), P("Scream LP", "ota", "fuzz", "BOTH"), P("Comb Space", "comb", "shim", "XAY2"),
  P("Sweep Gate", "sweep", "gate", "BOTH"), P("Step Echo", "stepf", "dly", "XAY2"), P("Step Crush", "stepf", "deci", "XAYB"),
  P("Vowel Flange", "vowel", "flng", "BOTH"), P("Low Crush", "lpf", "deci", "XAYB"), P("High Crush", "hpf", "sp12", "XAYB"),
  P("Acid Fold", "acid", "fold", "BOTH", "B>A"), P("Band Phase", "bpf", "phas", "BOTH"), P("OTA Tape", "ota", "tape", "XAYB"),
  P("LPF Freeze", "lpf", "freeze", "XAY2", "B>A"), P("HPF Riser", "hpf", "shim", "BOTH"), P("Comb Ring", "comb", "ring", "BOTH"),
  P("Filter Stop", "lpf", "stop", "XAYB"), P("Vowel Gate", "vowel", "gate", "XAYB"), P("Isolate Pan", "iso", "pan", "BOTH"),
  P("DJ Drop", "djf", "rollp", "XAYB", "B>A"), P("Sweep Verb", "sweep", "hall", "XAY2"), P("Acid Repeat", "acid", "brpt", "XAYB", "B>A"),
  P("Talk Box", "vowel", "fuzz", "BOTH", "B>A"), P("Scream Space", "ota", "hole", "XAY2")],
 "DELAY": [
  P("Dub Siren", "tape", "hpf", "BOTH"), P("Dub Throw", "tape", "lpf", "XAYB", "A>B", 100, 35), P("Pong Filter", "pp", "djf", "XAYB"),
  P("Echo Freeze", "dly", "freeze", "XAY2"), P("Tape Crush", "tape", "deci", "XAYB"), P("Reverse Wash", "rdly", "hall", "XAY2"),
  P("Rev Shimmer", "rdly", "shim", "XAY2"), P("Pitch Climb", "pdly", "plate", "XAY2"), P("Pitch Spiral", "pdly", "spiral", "BOTH"),
  P("Filter Echo", "fdly", "ota", "XAYB"), P("Mangle Gate", "mangle", "gate", "XAYB"), P("Mangle Radio", "mangle", "radio", "BOTH"),
  P("Spiral Up", "spiral", "hpf", "XAY2"), P("Hydra Pong", "hydra", "pp", "BOTH", "A+B", 80), P("Drift Tape", "drift", "cass", "BOTH"),
  P("Drift Verb", "drift", "hall", "XAY2"), P("Echo Flange", "dly", "flng", "BOTH", "B>A"), P("Echo Phase", "pp", "phas", "BOTH", "B>A"),
  P("Delay Pitch", "dly", "pitch", "XAYB", "B>A"), P("Tape Stopper", "tape", "stop", "XAYB"), P("Echo Repeat", "dly", "brpt", "XAYB", "B>A"),
  P("Tape Octave", "tape", "oct", "XAYB", "B>A"), P("Pong Detune", "pp", "detune", "BOTH"), P("Echo Vinyl", "dly", "vinyl", "BOTH"),
  P("Space Echo", "tape", "hole", "XAY2"), P("Gated Echo", "dly", "gverb", "XAY2"), P("Grain Echo", "dly", "grain", "XAYB", "B>A"),
  P("Ring Echo", "dly", "ring", "XAYB"), P("Tape Fuzz", "tape", "fuzz", "XAYB", "B>A"), P("Galaxy Echo", "hydra", "galaxy", "XAY2"),
  P("Iso Echo", "dly", "iso", "XAYB"), P("Swirl Echo", "drift", "swirl", "BOTH")],
 "REPEAT": [
  P("Beat Roll", "brpt", "djf", "XAYB"), P("Roll Filter", "brpt", "lpf", "XAYB"), P("Roll Pitch", "rollp", "hpf", "XAY2"),
  P("Roll Echo", "brpt", "dly", "XAYB"), P("Roll Verb", "brpt", "hall", "XAY2"), P("Roll Crush", "brpt", "deci", "XAYB"),
  P("Stutter Gate", "brpt", "gate", "BOTH"), P("Tape Brake", "stop", "lpf", "XAYB"), P("Brake Echo", "stop", "tape", "XAY2"),
  P("Brake Verb", "stop", "plate", "XAY2"), P("Grain Cloud", "grain", "hall", "XAY2"), P("Grain Freeze", "grain", "freeze", "XAY2"),
  P("Grain Pitch", "grain", "pitch", "BOTH"), P("Grain Crush", "grain", "sp12", "XAYB"), P("Trance Gate", "gate", "djf", "XAYB"),
  P("Gate Echo", "gate", "pp", "XAYB"), P("Gate Pan", "gate", "pan", "BOTH"), P("Gate Acid", "gate", "acid", "XAYB"),
  P("Scrub Echo", "scrub", "dly", "XAYB"), P("Scrub Tape", "scrub", "tape", "XAY2"), P("Shatter Verb", "shatter", "hall", "XAY2"),
  P("Dissolve", "dissolve", "freeze", "XAY2"), P("Taffy Pitch", "taffy", "pitch", "XAYB"), P("Slice Filter", "slicer", "lpf", "XAYB"),
  P("Slice Echo", "slicer", "dly", "XAYB"), P("Roll Ring", "brpt", "ring", "XAYB"), P("Roll Brake", "brpt", "stop", "XAYB"),
  P("Falling Wash", "rollp", "shim", "XAY2"), P("Grain Gate", "grain", "gate", "XAYB"), P("Shatter Crsh", "shatter", "deci", "BOTH"),
  P("Smear Echo", "dissolve", "rdly", "XAY2"), P("Repeat Fuzz", "brpt", "fuzz", "XAYB", "B>A")],
 "SPACE": [
  P("Hall Filter", "hall", "lpf", "XAYB", "B>A"), P("Plate Hipass", "plate", "hpf", "XAYB", "B>A"), P("Shimmer Up", "shim", "pitch", "XAYB", "B>A"),
  P("Freeze Filter", "freeze", "lpf", "XAYB"), P("Freeze Grain", "freeze", "grain", "XAY2"), P("Reverse Swell", "rverb", "lpf", "XAYB"),
  P("Hole Siren", "hole", "hpf", "BOTH"), P("Gate Verb Dr", "gverb", "djf", "XAYB", "B>A"), P("Galaxy Freeze", "galaxy", "freeze", "BOTH"),
  P("Hall Flange", "hall", "flng", "BOTH"), P("Plate Phase", "plate", "phas", "BOTH"), P("Shimmer Swirl", "shim", "swirl", "BOTH"),
  P("Verb Gate", "hall", "gate", "XAYB"), P("Verb Crush", "plate", "deci", "XAYB"), P("Verb Vinyl", "hall", "vinyl", "BOTH"),
  P("Verb Octave", "hall", "oct", "XAYB", "B>A"), P("Verb Detune", "plate", "detune", "BOTH"), P("Verb Brake", "hall", "stop", "XAYB"),
  P("Verb Repeat", "hall", "brpt", "XAYB", "B>A"), P("Space Drive", "hole", "fuzz", "XAYB", "B>A"), P("Rev Verb Pong", "rverb", "pp", "XAY2"),
  P("Shimmer Echo", "shim", "tape", "XAY2"), P("Galaxy Gate", "galaxy", "gate", "XAYB"), P("Cathedral", "hall", "plate", "BOTH", "A+B", 90),
  P("Endless", "freeze", "shim", "BOTH", "A+B", 90), P("Spring Fuzz", "plate", "fuzz", "XAYB", "B>A"), P("Plate Ring", "plate", "ring", "XAYB", "B>A"),
  P("Iso Verb", "hall", "iso", "XAYB"), P("Verb Pan", "plate", "pan", "BOTH"), P("Wash Out", "hall", "djf", "XAYB"),
  P("Gate Pong", "gverb", "pp", "BOTH"), P("Cloud Crush", "galaxy", "sp12", "XAYB")],
 "MOD": [
  P("Jet Filter", "flng", "lpf", "XAYB"), P("Jet Echo", "flng", "dly", "XAYB"), P("Phase Filter", "phas", "bpf", "BOTH"),
  P("Phase Echo", "phas", "tape", "XAY2"), P("Trem Pan", "trem", "pan", "BOTH"), P("Trem Filter", "trem", "djf", "XAYB"),
  P("Ring Filter", "ring", "lpf", "XAYB"), P("Ring Verb", "ring", "hall", "XAY2"), P("Klang Echo", "klang", "pp", "XAY2"),
  P("Vibe Tape", "vib", "cass", "BOTH"), P("Chorus Wash", "chor", "hall", "XAY2"), P("Swirl Crush", "swirl", "deci", "XAYB"),
  P("Jet Crush", "flng", "sp12", "XAYB"), P("Phase Gate", "phas", "gate", "XAYB"), P("Pan Repeat", "pan", "brpt", "XAYB", "B>A"),
  P("Ring Gate", "ring", "gate", "BOTH"), P("Vibe Pitch", "vib", "pitch", "XAYB"), P("Chorus Detune", "chor", "detune", "BOTH"),
  P("Swirl Space", "swirl", "shim", "XAY2"), P("Klang Fold", "klang", "fold", "BOTH", "B>A"), P("Jet Fuzz", "flng", "fuzz", "XAYB", "B>A"),
  P("Phase Plexi", "phas", "plexi", "XAYB", "B>A"), P("Trem Verb", "trem", "plate", "XAY2"), P("Vibe Vinyl", "vib", "vinyl", "BOTH"),
  P("Ring Pitch", "ring", "pitch", "BOTH"), P("Pan Echo", "pan", "pp", "BOTH"), P("Chorus Echo", "chor", "tape", "XAY2"),
  P("Flange Stop", "flng", "stop", "XAYB"), P("Swirl Gate", "swirl", "gate", "XAYB"), P("Klang Iso", "klang", "iso", "XAYB"),
  P("Phase Freeze", "phas", "freeze", "XAY2"), P("Ring Radio", "ring", "radio", "BOTH")],
 "PITCH": [
  P("Pitch Filter", "pitch", "lpf", "XAYB"), P("Pitch Echo", "pitch", "dly", "XAY2"), P("Pitch Verb", "pitch", "hall", "XAY2"),
  P("Octave Down", "oct", "lpf", "XAYB"), P("Octave Fuzz", "oct", "fuzz", "XAYB"), P("Sub Drop", "oct", "stop", "XAYB"),
  P("Detune Wash", "detune", "plate", "XAY2"), P("Detune Echo", "detune", "pp", "BOTH"), P("Spread Shift", "dshift", "hall", "XAY2"),
  P("Shift Crush", "dshift", "deci", "XAYB"), P("Pitch Gate", "pitch", "gate", "XAYB"), P("Pitch Repeat", "pitch", "brpt", "XAYB", "B>A"),
  P("Pitch Grain", "pitch", "grain", "BOTH"), P("Pitch Shimmer", "pitch", "shim", "XAY2"), P("Pitch Ring", "pitch", "ring", "BOTH"),
  P("Octave Verb", "oct", "galaxy", "XAY2"), P("Pitch Radio", "pitch", "radio", "XAYB"), P("Pitch Tape", "pitch", "tape", "XAY2"),
  P("Pitch Flange", "pitch", "flng", "BOTH"), P("Pitch Vinyl", "pitch", "vinyl", "BOTH"), P("Octa Ring", "oct", "ring", "XAYB"),
  P("Detune Crush", "detune", "sp12", "XAYB"), P("Shift Echo", "dshift", "tape", "XAY2"), P("Shift Freeze", "dshift", "freeze", "XAY2"),
  P("Pitch Iso", "pitch", "iso", "XAYB"), P("Pitch DJ", "pitch", "djf", "XAYB"), P("Down Brake", "pitch", "stop", "XAYB"),
  P("Pitch Hole", "pitch", "hole", "XAY2"), P("Pitch Comb", "pitch", "comb", "BOTH"), P("Pitch Vowel", "pitch", "vowel", "BOTH"),
  P("Detune Gate", "detune", "gate", "XAYB"), P("Octave Pan", "oct", "pan", "BOTH")],
 "LO-FI": [
  P("Crush Filter", "deci", "lpf", "XAYB"), P("Crush Echo", "deci", "dly", "XAYB"), P("Crush Verb", "deci", "hall", "XAY2"),
  P("SP Filter", "sp12", "lpf", "XAYB"), P("SP Echo", "sp12", "tape", "XAY2"), P("SP Repeat", "sp12", "brpt", "XAYB", "B>A"),
  P("Radio Tune", "radio", "bpf", "BOTH"), P("Radio Echo", "radio", "tape", "XAY2"), P("Cassette Stop", "cass", "stop", "XAYB"),
  P("Cassette Vb", "cass", "plate", "XAY2"), P("Vinyl Filter", "vinyl", "lpf", "XAYB"), P("Vinyl Brake", "vinyl", "stop", "XAYB"),
  P("Rewire Gate", "rewire", "gate", "XAYB"), P("Rewire Echo", "rewire", "pp", "XAY2"), P("Bit Pitch", "deci", "pitch", "BOTH"),
  P("Bit Ring", "deci", "ring", "BOTH"), P("Bit Grain", "deci", "grain", "BOTH"), P("Bit Gate", "deci", "gate", "XAYB"),
  P("Lofi Wash", "sp12", "hall", "XAY2"), P("Lofi Freeze", "cass", "freeze", "XAY2"), P("Lofi Flange", "sp12", "flng", "BOTH"),
  P("Radio Phase", "radio", "phas", "BOTH"), P("Crush DJ", "deci", "djf", "XAYB"), P("Crush Iso", "deci", "iso", "XAYB"),
  P("Rewire Fold", "rewire", "fold", "BOTH"), P("Vinyl Verb", "vinyl", "hall", "XAY2"), P("Cassette Pch", "cass", "pitch", "XAYB"),
  P("Bit Fuzz", "deci", "fuzz", "BOTH", "B>A"), P("SP Gate", "sp12", "gate", "XAYB"), P("Radio Drop", "radio", "stop", "XAYB"),
  P("Rewire Comb", "rewire", "comb", "BOTH"), P("Lofi Roll", "vinyl", "brpt", "XAYB", "B>A")],
 "DRIVE": [
  P("Fuzz Filter", "fuzz", "lpf", "XAYB"), P("Fuzz Wah", "fuzz", "vowel", "XAYB"), P("Fuzz Echo", "fuzz", "tape", "XAY2"),
  P("Fold Filter", "fold", "ota", "BOTH"), P("Fold Echo", "fold", "dly", "XAY2"), P("Scream Wah", "scream", "bpf", "XAYB"),
  P("Scream Echo", "scream", "tape", "XAY2"), P("Tape Drive", "tsat", "tape", "XAY2"), P("Tape Sat Vb", "tsat", "plate", "XAY2"),
  P("Bit Drive LP", "bitdrv", "lpf", "XAYB"), P("Bit Drive Gt", "bitdrv", "gate", "XAYB"), P("Octa Echo", "octfz", "dly", "XAY2"),
  P("Octa Filter", "octfz", "acid", "XAYB"), P("Plexi Echo", "plexi", "tape", "XAY2"), P("Plexi Verb", "plexi", "hall", "XAY2"),
  P("Plexi Flange", "plexi", "flng", "XAYB"), P("Recto Gate", "recto", "gate", "XAYB"), P("Recto Echo", "recto", "dly", "XAY2"),
  P("Recto Filter", "recto", "lpf", "XAYB"), P("Twin Trem", "twin", "trem", "XAYB"), P("Twin Verb", "twin", "plate", "XAY2"),
  P("Twin Echo", "twin", "tape", "XAY2"), P("Fuzz Repeat", "fuzz", "brpt", "XAYB", "B>A"), P("Fuzz Stop", "fuzz", "stop", "XAYB"),
  P("Fold Ring", "fold", "ring", "BOTH"), P("Fuzz Octave", "fuzz", "oct", "BOTH", "B>A"), P("Scream Phase", "scream", "phas", "XAYB"),
  P("Fuzz Crush", "fuzz", "deci", "BOTH"), P("Drive Iso", "tsat", "iso", "XAYB"), P("Plexi DJ", "plexi", "djf", "XAYB"),
  P("Recto Space", "recto", "hole", "XAY2"), P("Fold Grain", "fold", "grain", "BOTH")],
}
PRESETS = []
for c in CATS:
    assert len(BANKS[c]) == 32, (c, len(BANKS[c]))
    for p in BANKS[c]: PRESETS.append(dict(p, cat=c))
assert len({p["name"] for p in PRESETS}) == len(PRESETS), [n for n in {p["name"] for p in PRESETS} if sum(q["name"] == n for q in PRESETS) > 1]
