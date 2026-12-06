"""presets_n4.py -- Z-FX-Nano-4's 301 built-in chains (read only, compiled in): 50 each for guitar, bass, drums, synths
and vocals, 51 for studio FX, of up to four effects. Most are Z-Rack's levelled studio chains (tools/presets_rack.py), picked
and regrouped by what is being recorded; the rest are written here. No chain uses the Loop module."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from presets40 import P
from presets import gate, cab, dly, rev, od, amp
from presets_rack import GR

BY = {name: chain for _, name, chain in GR}
RG = {}
for g, name, chain in GR: RG.setdefault(g, []).append(name)
G4 = []
def take(group, names):
    for n in names: G4.append((group, n, BY[n]))
def add(group, name, chain):
    assert len(chain) <= 4 and len(name) <= 10, name
    G4.append((group, name, chain))

# ---------------------------------------------------------------- number 0: no chain (a new instance passes audio untouched)
G4.append(("EMPTY", "Empty", []))

# ---------------------------------------------------------------- GUITAR: ten rigs, five finishes each
take("GUITAR", RG["GUITAR"])

# ---------------------------------------------------------------- BASS: eight channels x five finishes, and ten more
take("BASS", RG["BASS"])
SLAP = [P("FET 76", Input=50, Attck="3", Ratio="8"), P("Punch 550", Low=3, LoFrq="100", Mid=-4, MidFq="800", High=4)]
for fn, fch in (("Dry", []), ("Tap", [P("Reel 15", Drive=55)]), ("Gl", [P("Glue 4K", Thresh=35)]), ("Dns", [P("Density", Dense=45)]),
                ("Amp", [("SVT", {"Gain": 40})])):
    add("BASS", "Slap B " + fn, SLAP + fch)
take("BASS", ["Funk Bass", "DnB Bass", "Trap 808"])
add("BASS", "Acid Bass", [P("Diode 303", Cutoff=350, Reso=70, Env=60), P("Density", Dense=45), P("Glue 4K", Thresh=35)])
add("BASS", "Reese Bas", [P("ChromaMov", Mode="Doubler", Amount=55), P("Korg 35", Cutoff=900, Reso=30, Drive=40), P("Glue 4K", Thresh=40)])

# ---------------------------------------------------------------- DRUMS: ten channels x five finishes
take("DRUMS", RG["DRUMS"])

# ---------------------------------------------------------------- SYNTHS: eight channels x six finishes, and two more
take("SYNTHS", RG["SYNTH+KEYS"] + ["House Pad", "Synthwave"])

# ---------------------------------------------------------------- VOCALS: ten channels x four finishes, ten effect voices
take("VOCALS", [n for n in RG["VOCALS"] if n.split()[-1] in ("Dry", "Rm", "Plt", "Eko")])
take("VOCALS", [n for n in RG["VOX DIST"] if n.endswith(" Dry")])

# ---------------------------------------------------------------- STUDIO FX: the mix bus, spaces, echoes, filters, lo-fi, design
take("STUDIO FX", ["Glue", "Vari", "609", "Tape", "Dense", "Air", "Wide", "Punch", "Warm", "Exciter", "Glue Tp", "Punch Lim"])
take("STUDIO FX", ["StudioA", "DrumRoom", "LiveRoom", "EchoChmb", "Concert", "Church", "Cathedrl", "Plate140", "GoldPlat", "Spring2",
                   "GatedRev", "Reverse", "Bloom", "Shimmer"])
take("STUDIO FX", ["Dub Echo", "Ping Hall", "Bloom Dly", "Rev Swell", "Cosmos", "Reels Dly"])
take("STUDIO FX", ["Ladder Swp", "303 Env", "MS20 Dst", "Vowel Slw", "Step Swp", "Comb Res"])
take("STUDIO FX", ["SP Dry", "MPC60 Dry", "S950 Dry", "Vinyl Dry", "Cass Dry", "VHS Dry", "Dusty Tap", "8Bit Dry"])
take("STUDIO FX", ["Glitch Dry", "Grains Hal", "Under Dry", "Ring Dry"])
# one more, so the list is not a multiple of 100 long: a data wheel click is 1/100 of the range, and must not land on a whole step
add("STUDIO FX", "Master Bus", [P("Glue 4K", Thresh=30, Ratio="2", Attck="10", Relse="Auto"), P("Air Band", Air=30, AirFq="20k"),
                                P("M/S Width", Width=120, MonoBs=120), P("FET 76", Input=35, Ratio="20", Attck="7")])

# a few chains Z-Rack's level pass could not bring up: more output where there is a knob for it
def tweak(name, fx, **kw):
    for i, (g, n, ch) in enumerate(G4):
        if n == name:
            ch = [(f, dict(k, **P(fx, **kw)[1]) if f == fx else dict(k)) for f, k in ch]
            assert any(f == fx for f, _ in ch), (name, fx)
            G4[i] = (g, n, ch)
for fn in ("Dry", "Rm", "Plt", "Eko"): tweak("Adlib " + fn, "Console E", Out=150)   # (its 150 Hz high-pass: quiet on the test riff, not on a voice)
for n in ("Phone Dry", "Walkie Dry"):
    i = next(i for i, x in enumerate(G4) if x[1] == n)
    G4[i] = (G4[i][0], n, list(G4[i][2]) + [P("FET 76", Input=35, Ratio="4")])

CATS = ["EMPTY", "GUITAR", "BASS", "DRUMS", "SYNTHS", "VOCALS", "STUDIO FX"]
if __name__ == "__main__":
    from collections import Counter
    print(Counter(g for g, _, _ in G4), len(G4))
