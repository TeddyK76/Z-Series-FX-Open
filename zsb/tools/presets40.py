"""presets40.py -- Z-Stomp 4.0's new factory patches (after the 3.6 list in presets.py): the artist series (every rig
as a rhythm patch and a lead / textured chain), the remade and new drive pedals, studio and re-amp chains, tape and
sampler colour, synth filters, and ambient textures using all eight pedals.

P(effect, **knobs) takes the 4.0 modules' knobs in their own units -- dB for EQ, Hz, ms, %, option labels, 100 =
unity level -- and stock effects' knobs as the pedal's raw numbers (gen_factory checks every one)."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modules40 import MODS, ART, AMP_KNOBS
from presets import IRS, gate, cab, dly, rev, od, amp
from gen_revir import SPACES
REVIR = [x[0] for x in SPACES]

SPEC = {m["name"]: {k[0]: k for k in m["knobs"]} for m in MODS}
for _n in ("Solo 100", "Rectify", "Plexi 100", "Euro Lead", "CalLead", "Brit 800", "TwinVerb", "Chime 30", "Colossus", "Solid Sun",
           "Verdant", "Citrus120", "Tweed Dlx", "TwinClean", "Kvlt SS", "Blizzard", "Brit 900", "BritJTM"):
    SPEC[_n] = {k[0]: k for k in AMP_KNOBS({})}

def raw(spec, v):
    label, role, mx, df, fmt, lo, hi, opts = spec
    if fmt == "opts":
        ch = opts.split("|")
        return ch.index(v) if isinstance(v, str) else int(v)
    if fmt == "rir": return REVIR.index(v) if isinstance(v, str) else int(v)
    if fmt == "dbc": return int(round((v / lo + 1.0) / 2.0 * mx))
    if fmt in ("hz", "ms"): return int(round(math.log(v / lo) / math.log(hi / lo) * mx))
    if fmt == "x": return int(round((v - lo) / (hi - lo) * mx))
    return int(round(v))   # pct (%), lvl (100 = unity), ir, int

def P(name, d=None, **kw):
    kw = dict(d or {}, **kw)
    sp = SPEC.get(name)
    out = {}
    for k, v in kw.items():
        k2 = k.replace("_", " ") if sp and k not in sp and k.replace("_", " ") in sp else k
        out[k2] = raw(sp[k2], v) if sp and k2 in sp else v
    return (name, out)

G40 = []
def grp(group, *items):
    for name, chain in items: G40.append((group, name, chain))

def short(n, suf):
    n = n.replace(" ", "")
    return (n[:10 - len(suf) - 1] + " " + suf) if len(n) + len(suf) + 1 > 10 else n + " " + suf

# ================================================================ ARTISTS: a rhythm patch and a second chain each
LEAD = {   # the second chain: what goes around the rig for that artist's other sound
    "King Buzz": ("Sludge", [], [rev("Room", 8, 25)]), "Lysol": ("Drone", [], [dly("TapeEcho", 700, 55, 25), rev("Hall", 16, 30)]),
    "Pike Fire": ("Lead", [od("T Scream", 20, 60, 130)], [dly("AnalogDly", 420, 30, 25)]),
    "Dopesmoke": ("Haze", [], [P("ChromaMov", Mode="Phaser", Rate=20, Amount=45), rev("Plate", 55, 25)]),
    "HolyMount": ("Lead", [od("RangeBst", 60, 70, 120)], [dly("TapeEcho", 480, 40, 25)]),
    "HullGrind": ("Lead", [], [dly("Delay", 300, 20, 18)]), "SevenMick": ("Lead", [od("T Scream", 0, 70, 140)], [dly("Delay", 380, 28, 20)]),
    "Root Four": ("Lead", [od("808 Drive", 10, 65, 135)], [dly("Delay", 420, 30, 22), rev("Hall", 10, 20)]),
    "Page Drop": ("Stab", [], [rev("Room", 6, 18)]), "Betty": ("Jazz", [], [P("ChromaMov", Mode="Doubler", Amount=40), rev("Spring", 14, 30)]),
    "Max Roots": ("Tribe", [], [P("Max Roots", Era="Chaos")]), "NapalmEra": ("Scum", [], [P("NapalmEra", Era="Scum")]),
    "Kin Maine": ("Wall", [], [dly("ModDelay2", 520, 45, 30), rev("HD Hall", 70, 35)]),
    "Purple Hz": ("Vibe", [], [P("Purple Hz", Vibe=70), rev("Spring", 12, 22)]), "VoodooOct": ("Wah", [("PedalWah", {"Freq": 30})], [dly("AnalogDly", 380, 25, 20)]),
    "Flesh God": ("Machine", [], [P("Shriek 4", Type="Digital", Damage=30, P1=40), dly("Delay", 240, 35, 20)]),
    "JesuHeart": ("Bloom", [], [dly("BloomDly", 600, 60, 45), P("IR Verb", Space="Cathedrl", Mix=45)]),
    "Cause Rot": ("Lead", [], [dly("AnalogDly", 450, 30, 22)]), "Frost Ugh": ("Ugh", [], [rev("Room", 9, 22)]),
    "Monothst": ("Doom", [], [rev("Cathedral", 85, 35)]), "Symbolic": ("Lead", [od("T Scream", 10, 60, 130)], [dly("Delay", 420, 30, 24), rev("Hall", 10, 18)]),
    "ScrmGore": ("Raw", [], [rev("Room", 7, 16)]), "Heartwrk": ("Lead", [od("RangeBst", 50, 65, 120)], [dly("Delay", 380, 30, 22)]),
    "Dystopian": ("Misery", [], [dly("TapeEcho", 600, 60, 30)]), "Sunbather": ("Trem", [P("ChromaMov", Mode="Tremolo", Rate=70, Amount=60)], [dly("Delay", 450, 35, 25), P("IR Verb", Space="Concert", Mix=40)]),
    "DreamHvn": ("Shimr", [], [dly("ModDelay2", 520, 45, 35), rev("ShimmerRv", 85, 45)]),
    "Drone O))": ("Abyss", [], [P("IR Verb", Space="Abyss", Mix=30)]), "BlackOne": ("Void", [], [P("IR Verb", Space="Crypt", Mix=30)]),
    "AJ Silver": ("Lead", [], [("PitchSHFT", {"Shift": 24, "Bal": 30}), dly("Delay", 420, 30, 20)]),
    "Lateral": ("Phase", [], [P("Lateral", Phase=60), dly("Delay", 380, 35, 20)]), "Undertow": ("Sober", [], [rev("Room", 8, 18)]),
    "Bleach Mk": ("Grunge", [], [rev("Room", 8, 18)]), "Nevermnd": ("Clean", [P("Nevermnd", Dist=12)], [("Chorus", {"Depth": 60, "Rate": 20, "Mix": 50})]),
    "In Utero": ("Scentls", [], [("Chorus", {"Depth": 70, "Rate": 18, "Mix": 50})]), "MTV Clean": ("Lake", [], [rev("Room", 9, 20)]),
    "Glide Wal": ("Loveless", [], [("ReverseDL", {"Time": 700, "F.B": 30, "Bal": 45}), rev("HD Hall", 70, 40)]),
    "OnlyShllw": ("Bend", [], [dly("ModDelay2", 400, 35, 30), rev("Hall", 14, 30)]),
    "Adrenaln": ("Lead", [], [dly("Delay", 380, 30, 20)]), "WhitePny": ("Swell", [], [P("ChromaDif", Mode="Space", Amount=50, Mix=35)]),
    "DiamondEy": ("Chug", [gate(12)], []), "Koi Ohms": ("Space", [], [P("ChromaDif", Mode="Reels", Amount=45, Mix=35), rev("Plate", 60, 30)]),
    "Finck NIN": ("Broken", [], [P("Finck NIN", Crush="8"), dly("Delay", 200, 40, 25)]),
    "Hey Man": ("Short", [], [dly("SlapBack", 120, 9, 25)]), "Cowboys": ("Lead", [], [("PitchSHFT", {"Shift": 24, "Bal": 25}), dly("Delay", 360, 25, 20)]),
    "FarBeyond": ("Squeal", [], [P("FarBeyond", Whammy=70)]),
}
from presets import G as _G3
_TAKEN = {n.lower() for _, n, _ in _G3}
arts = []
for a in ART:
    tag, pre, post = LEAD[a]
    arts.append((a if a.lower() not in _TAKEN else short(a, "Rig"), [P(a)]))
    rig = [x for x in post if x[0] == a]
    second = pre + (rig if rig else [P(a)]) + [x for x in post if x[0] != a]
    arts.append((short(a, tag), second))
grp("ARTISTS", *arts)

# ================================================================ the remade and new drive pedals
grp("DIST PEDALS",
 ("Noir Sunn+", [P("Noir Sunn", Fuzz=85, Octave=50, Sustn=60), amp("Colossus", 60), cab("SUNNG57")]),
 ("Sun Doom", [P("Noir Sunn", Fuzz=95, Tone=30, Octave=70, Gate=30), amp("Solid Sun", 65), cab("DOOMSUN"), rev("Cathedral", 80, 25)]),
 ("Bon-Fire", [P("Bon-Fire"), amp("Solid Sun", 55), cab("DOOMSUN")]),
 ("Bon Death", [P("Bon-Fire", Voice="Dist", Fire=85, Sub=30, Gate=40), amp("Rectify", 60), cab("BRUTAL")]),
 ("Bon Octave", [P("Bon-Fire", Voice="Octave", Octave=80), amp("Plexi 100", 55), cab("GB57")]),
 ("Bon Fuzz", [P("Bon-Fire", Voice="Fuzz", Fire=70, Sub=50), amp("TwinVerb", 30), cab("TWIN212")]),
 ("Behead A", [P("Beheader", Style="A", Drive=60), amp("Plexi 100", 50), cab("GB121")]),
 ("Behead N", [P("Beheader", Style="N", Drive=70, Punish=40), amp("Solo 100", 55), cab("OVRBL")]),
 ("Behead T", [P("Beheader", Style="T", Drive=55, Thump=50), amp("Tweed Dlx", 50), cab("TWD410")]),
 ("Behead P", [P("Beheader", Style="P", Drive=80, Punish=60, LoCut=120), amp("Euro Lead", 55), cab("ENGL121")]),
 ("Hyper Fuzz", [P("HyperFuzz"), amp("TwinVerb", 25), cab("TWIN212"), rev("Spring", 14, 25)]),
 ("Synth Fuzz", [P("HyperFuzz", Fuzz=90, Octave=80, Gate=50), P("Ladder 24", Cutoff=900, Reso=50, Env=40), amp("TwinClean", 20), cab("US112_57")]),
 ("Pixel Drv", [P("PixelDrv"), amp("TwinClean", 30), cab("US112_121")]),
 ("8-Bit Lead", [P("PixelDrv", Bits="6", Rate=11000, Gain=70), dly("Delay", 300, 30, 25)]),
 ("Scream OD", [P("Shriek 4", Type="Overdrv", Damage=40), amp("Plexi 100", 45), cab("GB57")]),
 ("Scream Dst", [P("Shriek 4", Type="Distort", Damage=60), amp("Brit 800", 50), cab("JCM57")]),
 ("Scream Fz", [P("Shriek 4", Type="Fuzz", Damage=70, Body=30), amp("Tweed Dlx", 45), cab("TWD410")]),
 ("Scream Tub", [P("Shriek 4", Type="Tube", Damage=60, P1=60), amp("TwinVerb", 30), cab("TWIN212")]),
 ("Scream Tap", [P("Shriek 4", Type="Tape", Damage=50, P2=60), rev("Plate", 40, 20)]),
 ("Feedback", [P("Shriek 4", Type="Feedbk", Damage=70, P1=40, P2=60), amp("Solo 100", 45), cab("OVR57")]),
 ("Ring Scrm", [P("Shriek 4", Type="Modulat", Damage=50, P1=60, P2=40), dly("Delay", 300, 30, 20)]),
 ("Warp Scrm", [P("Shriek 4", Type="Warp", Damage=60, P1=60), rev("Room", 8, 20)]),
 ("Digi Scrm", [P("Shriek 4", Type="Digital", Damage=50, P1=70, P2=40)]),
 ("Scream Bod", [P("Shriek 4", Type="Scream", Damage=70, P1=60, P2=50, Body=60, Scale=40), amp("Brit 900", 40), cab("JCM_BL")]),
 ("Chroma OD", [P("ChromaChr", Mode="Drive", Amount=55), amp("TwinVerb", 30), cab("TWIN212")]),
 ("Chroma Fz", [P("ChromaChr", Mode="Fuzz", Amount=70, Tilt=40), amp("Tweed Dlx", 40), cab("TWD410")]),
 ("ChromaHowl", [P("ChromaChr", Mode="Howl", Amount=60), dly("TapeEcho", 450, 45, 25)]),
 ("ChromaSwel", [P("ChromaChr", Mode="Swell", Amount=60), P("ChromaDif", Mode="Space", Amount=60, Mix=50)]),
)

# ================================================================ studio and re-amp chains (eight pedals where it helps)
grp("STUDIO GTR",
 ("DI Re-Amp", [P("Pre 1272", Gain=40), amp("Solo 100", 66), cab("OVRBL"), P("Desk 73", Drive=20, Low=2, Mid=2, MidFq="1.6k"), P("Glue 4K", Thresh=30)]),
 ("Rhythm L", [gate(10), od("T Scream", 0, 65, 135), amp("Rectify", 72), cab("RECTO"), P("Console E", HPF=90, LoMid=-3, HiMid=2), P("Opto 2A", PeakR=30)]),
 ("Clean Desk", [P("Opto 2A", PeakR=35), amp("TwinClean", 25), cab("TWIN212"), P("Desk 84", High=3), rev("Plate", 40, 18)]),
 ("Lead Desk", [od("RangeBst", 50, 70, 120), amp("Plexi 100", 62), cab("GB57"), P("Punch 550", Mid=3, MidFq="1.5k"), dly("AnalogDly", 420, 30, 20), P("IR Verb", Space="StudioA", Mix=20)]),
 ("Tape Track", [amp("Brit 800", 58), cab("JCM_BL"), P("Reel 15", Drive=55), P("Glue 4K", Thresh=25)]),
 ("Fat 610", [P("Tube 610", Gain=60), amp("Tweed Dlx", 45), cab("TWD410")]),
 ("V76 Grit", [P("V76 Pre", Gain=75), cab("GB121"), P("Density", Dense=40)]),
 ("Air Lift", [amp("Chime 30", 45), cab("CLASSA121"), P("Air Band", Air=50, AirFq="20k"), P("Prog EQ1A", LoBst=30, LoAtt=20)]),
 ("Bass Desk", [P("Opto 2A", PeakR=45), ("D.I Plus", {"Gain": 60, "Blend": 70}), P("Desk 73", Low=3, LoFrq="110", Mid=2), P("Bus 609", Thresh=40)]),
 ("Bass Glue", [P("FET 76", Input=55, Ratio="4"), ("SVT", {"Gain": 50}), P("Prog EQ1A", LoBst=50, LoAtt=30, LoFrq="60"), P("Glue 4K", Thresh=35)]),
 ("Snap 312", [P("Pre 312", Gain=60), P("FET 76", Input=50, Attck="3"), P("Punch 550", Mid=3, MidFq="3k")]),
 ("Dense Wall", [gate(12), amp("Solo 100", 74), cab("OVRBL"), P("Density", Dense=60, Weight=50), P("M/S Width", Width=140)]),
 ("Excite Cln", [amp("TwinClean", 25), cab("US112_121"), P("Aural Ex", Harmn=40, Mix=40), rev("Room", 8, 18)]),
 ("Max Clean", [amp("TwinClean", 25), cab("US112_57"), P("Sonic Max", LoCnt=50, Procs=60)]),
 ("Trans Pick", [P("Trans Shp", Attck=6, Sustn=-3), amp("Tweed Dlx", 40), cab("DLX_BIG")]),
 ("Vari Bus", [amp("Plexi 100", 60), cab("GB57"), P("Vari-Mu", Thresh=40, Time="2")]),
)

# ================================================================ tape, sampler and vintage colour on guitar
grp("TAPE+LOFI",
 ("Porta Demo", [amp("Brit 800", 55), cab("JCM_BL"), P("Porta 4", Drive=60, Wow=30, Hiss=30)]),
 ("VHS Chord", [amp("TwinClean", 25), cab("TWIN212"), P("VHS HiFi", Wow=50, Age=30), rev("Plate", 50, 30)]),
 ("Dusty Clns", [amp("Tweed Dlx", 35), cab("DLX_LEAN"), P("DustyReel", Age=50, Wow=30)]),
 ("456 Crunch", [amp("Plexi 100", 55), cab("GB57"), P("Tape 456", Drive=70)]),
 ("Reel 30 Ln", [od("RangeBst", 40, 60, 120), amp("Euro Lead", 60), cab("ENGL121"), P("Reel 30", Drive=50)]),
 ("SP Guitar", [amp("TwinClean", 25), cab("US112_57"), P("SP Twelve"), P("Desk 73", Drive=40)]),
 ("MPC Flip", [amp("Chime 30", 40), cab("CLASSA57"), P("Sixty MPC"), P("Glue 4K", Thresh=35)]),
 ("S9 Dust", [amp("Tweed Dlx", 40), cab("DLX_LEAN"), P("S9 Smplr", Filter=6000, Age=40)]),
 ("Mirage Gtr", [amp("TwinClean", 30), cab("TWIN212"), P("Mirage 8"), rev("Room", 9, 20)]),
 ("Radio Lead", [od("T Scream", 40, 55, 120), P("RetroMatc", Style="Radio", Amount=70)]),
 ("Phone Gtr", [P("RetroMatc", Style="Phone", Amount=80), dly("SlapBack", 120, 9, 25)]),
 ("Vinyl Loop", [amp("TwinClean", 25), cab("US112_121"), P("RetroMatc", Style="Vinyl", Amount=60), P("ChromaMov", Mode="Vibrato", Rate=15, Amount=25)]),
 ("Ghost Gtr", [amp("TwinClean", 25), cab("TWIN212"), P("RetroMatc", Style="Ghost", Amount=70), rev("HD Hall", 70, 35)]),
 ("78 rpm", [amp("Tweed Dlx", 35), cab("DLX_LEAN"), P("Gramo", Style="78rpm")]),
 ("Wax Horn", [P("Gramo", Style="Horn", Amount=80), dly("TapeEcho", 400, 30, 20)]),
 ("Under Gtr", [P("RetroMatc", Style="Underwtr", Amount=70), dly("ModDelay2", 450, 40, 30)]),
)

# ================================================================ synth and envelope filters on guitar and bass
grp("FILTERS",
 ("Env Funk", [P("Env Q"), amp("TwinClean", 25), cab("TWIN212")]),
 ("Env Down", [P("Env Q", Env=-60, Cutoff=1500), amp("TwinClean", 25), cab("US112_57")]),
 ("Ladder Swp", [P("Ladder 24", Cutoff=600, Reso=60, LFO=0.3, Depth=60), amp("TwinClean", 25), cab("TWIN212")]),
 ("Acid Gtr", [P("Diode 303", Cutoff=500, Reso=75, Env=70, Type="Squelch"), od("RangeBst", 40, 60, 110), dly("Delay", 375, 35, 25)]),
 ("SEM Notch", [P("SEM State", Type="Notch", Cutoff=1200, LFO=0.4, Depth=50), amp("Chime 30", 40), cab("CLASSA121")]),
 ("MS Scream", [P("Korg 35", Cutoff=900, Reso=70, Drive=50, Env=40), amp("Brit 800", 50), cab("JCM57")]),
 ("Talk Filt", [P("Formant", Env=60, Cutoff=600, Reso=60), od("T Scream", 40, 60, 120), amp("Plexi 100", 50), cab("GB57")]),
 ("Comb Robot", [P("CombZone", Cutoff=220, Reso=70), dly("Delay", 250, 30, 20)]),
 ("Flange Cmb", [P("CombZone", Type="Flang", Cutoff=300, LFO=0.2, Depth=70, Reso=60), rev("Plate", 50, 25)]),
 ("Step Gate", [P("Step Filt", LFO=2.0, Depth=70, Reso=60), amp("TwinClean", 25), cab("TWIN212")]),
 ("Bass Env", [P("Env Q", Type="LP", Cutoff=300, Env=70), ("SVT", {"Gain": 45})]),
 ("Bass Acid", [P("Diode 303", Cutoff=300, Reso=70, Env=60), ("Bass BB", {"Gain": 50, "Blend": 60})]),
 ("Bass Lddr", [P("Ladder 24", Cutoff=400, Reso=40, Env=40, Drive=40), ("D.I Plus", {"Gain": 50})]),
)

# ================================================================ ambient textures: Tetrachrome, Terrarium, the IR Verb, eight pedals
grp("TEXTURES",
 ("Chroma Wsh", [P("ChromaCon"), amp("TwinClean", 25), cab("TWIN212")]),
 ("ChromaFuzz", [P("ChromaCon", Char="Fuzz", Move="Phaser", Diff="Reels", Tex="Cassette", Amount=60)]),
 ("Chroma Rev", [P("ChromaCon", Char="Sweeten", Move="Doubler", Diff="Reverse", Tex="Filter", Amount=50, Mix=60)]),
 ("Cosmos", [P("MicroCosm"), P("IR Verb", Space="Concert", Mix=35)]),
 ("Mosaic B", [P("MicroCosm", Mode="Mosaic B", Activ=60), rev("ShimmerRv", 80, 40)]),
 ("Haze A", [amp("TwinClean", 25), cab("TWIN212"), P("MicroCosm", Mode="Haze A", Space=60, Mix=60)]),
 ("Tunnel C", [P("MicroCosm", Mode="Tunnel C", Repts=60, Mix=55), P("Reel 15", Wow=30)]),
 ("Strum D", [P("MicroCosm", Mode="Strum D", Activ=70), rev("Plate", 60, 30)]),
 ("Arp Glow", [P("MicroCosm", Mode="Arp A", Activ=55, Time="1/16"), P("IR Verb", Space="Plate140", Mix=40)]),
 ("Glide Sky", [P("MicroCosm", Mode="Glide B"), P("ChromaDif", Mode="Space", Amount=60, Mix=50)]),
 ("Blocks", [P("MicroCosm", Mode="Blocks C", Activ=60), dly("Delay", 375, 30, 25)]),
 ("Cathedrl8", [P("Opto 2A", PeakR=30), amp("TwinClean", 25), cab("TWIN212"), P("ChromaMov", Mode="Vibrato", Rate=20, Amount=30),
                dly("BloomDly", 500, 55, 40), P("MicroCosm", Mode="Haze B", Mix=40), P("IR Verb", Space="Cathedrl", Mix=45), P("Air Band", Air=40)]),
 ("Tape Drift", [amp("TwinClean", 25), cab("US112_121"), P("VHS HiFi", Wow=60), dly("DriftDly", 600, 50, 35), P("IR Verb", Space="Chamber2", Mix=40)]),
 ("Infinite8", [P("Noir Sunn", Fuzz=60, Octave=0, Gate=0), P("ChromaMov", Mode="Tremolo", Rate=50, Amount=40), dly("ModDelay2", 700, 60, 35),
                ("ReverseDL", {"Time": 900, "F.B": 40, "Bal": 40}), P("IR Verb", Space="Infinite", Mix=50), P("M/S Width", Width=160)]),
 ("Spring Sur", [amp("TwinVerb", 25), cab("TWIN212"), P("IR Verb", Space="Surf", Mix=45)]),
 ("Stairwell", [amp("Tweed Dlx", 40), cab("DLX_BIG"), P("IR Verb", Space="Stairwel", Mix=40)]),
 ("Canyon", [P("IR Verb", Space="Canyon", Mix=40), dly("Delay", 600, 25, 20)]),
 ("Glacier8", [P("Opto 2A", PeakR=30), amp("Chime 30", 35), cab("CLASSA121"), P("ChromaDif", Mode="Cascade", Amount=50, Mix=40),
               P("MicroCosm", Mode="Glide C", Mix=35), P("IR Verb", Space="Glacier", Mix=45), P("Air Band", Air=50), P("M/S Width", Width=150)]),
 ("RV-7K Hall", [amp("TwinClean", 25), cab("TWIN212"), P("RV-7K", Algo="Hall")]),
 ("RV-7K Plt", [amp("Chime 30", 35), cab("CLASSA57"), P("RV-7K", Algo="Plate", Decay=55)]),
 ("RV-7K Rev", [P("RV-7K", Algo="Reverse", Decay=60, Mix=50), dly("Delay", 450, 30, 20)]),
 ("RV-7K Spr", [amp("TwinVerb", 25), cab("TWIN212"), P("RV-7K", Algo="Spring", Mix=40)]),
)
