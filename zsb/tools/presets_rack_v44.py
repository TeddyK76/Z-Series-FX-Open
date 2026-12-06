"""presets_rack.py -- Z-Rack's own factory list (4.0): 500+ studio chains of up to four rack units, by source --
vocals, distorted vocals, drums, bass, synths, keys, guitar, samples, sound design, retro and modern filters, space,
the mix bus -- and genre chains (rock to boom bap). Each source has a handful of channel styles, each finished a few
ways (dry, a room, a plate, a hall, an echo...), so a patch name reads as "style finish" (e.g. "PopVox Plt").
Knobs are given in the modules' own units through presets40.P."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from presets40 import P
from presets import gate, cab, dly, rev, od, amp

GR = []
def add(group, name, chain):
    assert len(chain) <= 4, name
    GR.append((group, name, chain))

def matrix(group, styles, finishes):
    for sn, sch in styles:
        for fn, fch in finishes:
            ch = sch + fch
            if len(ch) > 4: ch = sch[:4 - len(fch)] + fch
            nm = (sn + " " + fn).strip() if fn else sn
            if len(nm) > 10: nm = sn.replace(" ", "")[:10 - len(fn) - 1] + " " + fn
            add(group, nm, ch)

# ---------------------------------------------------------------- finishes (the last unit or two)
SPACE6 = [("Dry", []), ("Rm", [P("IR Verb", Space="StudioA", Mix=18)]), ("Plt", [P("IR Verb", Space="Plate140", Mix=22)]),
          ("Hal", [P("IR Verb", Space="Concert", Mix=22)]), ("Slp", [dly("SlapBack", 110, 9, 22)]), ("Eko", [dly("AnalogDly", 375, 30, 18)])]
SPACE5 = SPACE6[:4] + [SPACE6[5]]
SPACE4 = [SPACE6[0], SPACE6[2], SPACE6[3], SPACE6[5]]

# ================================================================ VOCALS
VOX = [
    ("PopVox", [P("Pure 737", Gain=35, Comp=35, Treb=3), P("De-Esser", Range=40), P("Air Band", Air=40)]),
    ("RapVox", [P("Pre 1272", Gain=40), P("FET 76", Input=55, Ratio="4", Attck="5"), P("Console E", HPF=90, HiMid=2, HMFrq=3500)]),
    ("RockVx", [P("V76 Pre", Gain=55), P("FET 76", Input=60, Ratio="8"), P("Punch 550", Mid=3, MidFq="3k")]),
    ("R&BVox", [P("Tube 610", Gain=40, High=3), P("Opto 2A", PeakR=40), P("De-Esser", Range=45)]),
    ("IndieV", [P("Desk 73", Drive=40, HPF="80", Mid=2, MidFq="3.2k"), P("Opto 2A", PeakR=35), P("Reel 15", Drive=40)]),
    ("SoftVx", [P("Opto 2A", PeakR=30), P("Prog EQ1A", HiBst=40, HiFrq="12k"), P("De-Esser", Range=30)]),
    ("Belter", [P("FET 76", Input=50, Ratio="12"), P("Opto 2A", PeakR=30), P("Console G", HiMid=-2, HMFrq=2500, High=3)]),
    ("Podcst", [P("Pre 312", Gain=40, LoCut="80"), P("Opto 2A", PeakR=40), P("De-Esser", Range=40)]),
    ("Choir", [P("Opto 2A", PeakR=30), P("Desk 84", Low=-2, High=2), ("Detune", {"Cent": 30, "Mix": 35})]),
    ("Adlib", [P("Console E", HPF=150, LoMid=-3, HiMid=3), P("FET 76", Input=60), ("PitchSHFT", {"Shift": 24, "Bal": 20})]),
]
matrix("VOCALS", VOX, SPACE6)

VDIST = [
    ("Megaph", [P("RetroMatc", Style="Radio", Amount=80), P("FET 76", Input=55)]),
    ("Phone", [P("RetroMatc", Style="Phone", Amount=90)]),
    ("Walkie", [P("RetroMatc", Style="Walkie", Amount=80)]),
    ("Shriek", [P("Shriek 4", Type="Distort", Damage=40), P("Console E", HPF=150, High=-3)]),
    ("Grit", [P("V76 Pre", Gain=90), P("FET 76", Input=60, Ratio="All")]),
    ("Tube Sc", [P("Shriek 4", Type="Tube", Damage=60), P("Opto 2A", PeakR=40)]),
    ("Bitcrsh", [P("SP Twelve", Bits="8", Rate=12000), P("FET 76", Input=50)]),
    ("Robot", [P("CombZone", Cutoff=160, Reso=70), P("Shriek 4", Type="Digital", Damage=30)]),
    ("Demon", [("PitchSHFT", {"Shift": 0, "Bal": 60}), P("Shriek 4", Type="Fuzz", Damage=50)]),
    ("Blown", [P("Shriek 4", Type="Feedbk", Damage=60, P1=30), P("FET 76", Input=55)]),
]
matrix("VOX DIST", VDIST, [("Dry", []), ("Slp", [dly("SlapBack", 120, 9, 25)]), ("Plt", [P("IR Verb", Space="BrtPlate", Mix=25)]), ("Eko", [dly("TapeEcho", 400, 40, 22)])])

# ================================================================ DRUMS
DR = [
    ("Kick", [P("Pre 312", Gain=45), P("Punch 550", Low=4, LoFrq="50", Mid=-3, MidFq="400", High=2), P("Trans Shp", Attck=5)]),
    ("Snare", [P("Pre 312", Gain=50), P("FET 76", Input=55, Attck="3"), P("Punch 550", Mid=3, MidFq="1.5k", High=3)]),
    ("Kit", [P("Console E", HPF=30, Low=2, HiMid=2), P("Glue 4K", Thresh=40, Ratio="4")]),
    ("Smash", [P("FET 76", Input=80, Ratio="All", Mix=45), P("Console G", Low=3, High=3)]),
    ("Room", [P("Vari-Mu", Thresh=50, Time="1"), P("Tape 456", Drive=60)]),
    ("BoomBp", [P("SP Twelve"), P("Desk 73", Drive=50, Low=3, LoFrq="60"), P("Glue 4K", Thresh=35)]),
    ("Lo-Fi", [P("S9 Smplr", Filter=7000), P("Porta 4", Wow=20), P("Glue 4K", Thresh=30)]),
    ("808", [P("Pre 1272", Gain=55), P("Prog EQ1A", LoBst=50, LoAtt=20, LoFrq="60"), P("Density", Dense=40)]),
    ("Break", [P("Sixty MPC"), P("Trans Shp", Attck=6, Sustn=-4), P("Bus 609", Thresh=40)]),
    ("Trash", [P("Shriek 4", Type="Distort", Damage=45), P("Glue 4K", Thresh=45, Ratio="10")]),
]
matrix("DRUMS", DR, [("Dry", []), ("Rm", [P("IR Verb", Space="DrumRoom", Mix=22)]), ("Plt", [P("IR Verb", Space="DrumPlat", Mix=20)]),
                     ("Gat", [P("IR Verb", Space="GatedRev", Mix=25)]), ("Tap", [P("Reel 15", Drive=50)])])

# ================================================================ BASS
BS = [
    ("DI Bas", [P("Opto 2A", PeakR=40), P("Desk 73", Low=2, LoFrq="110", Mid=2, MidFq="700"), P("Bus 609", Thresh=30)]),
    ("Pick B", [P("FET 76", Input=55, Attck="4"), P("Console E", HPF=30, LoMid=-2, HiMid=3, HMFrq=2000)]),
    ("Dub B", [P("Opto 2A", PeakR=50), P("Prog EQ1A", LoBst=60, LoAtt=20, LoFrq="60", HiAtt=40)]),
    ("Grind", [P("Pre 1272", Gain=70), P("Shriek 4", Type="Tube", Damage=50), P("Glue 4K", Thresh=35)]),
    ("Synth B", [P("Ladder 24", Cutoff=500, Reso=30, Env=30), P("Density", Dense=40)]),
    ("Motown", [P("Opto 2A", PeakR=50), P("Tube 610", Gain=45, High=-3), P("Reel 15", Drive=45)]),
    ("Fuzz B", [P("Noir Sunn", Fuzz=70, Octave=0, Gate=20), P("Console G", Low=3, HiMid=2)]),
    ("Sub B", [P("Prog EQ1A", LoBst=50, LoFrq="30"), P("M/S Width", MonoBs=150), P("FET 76", Input=50)]),
]
matrix("BASS", BS, [("Dry", []), ("Tap", [P("Reel 15", Drive=55)]), ("Gl", [P("Glue 4K", Thresh=35)]), ("Dns", [P("Density", Dense=45)]),
                    ("Amp", [("SVT", {"Gain": 40})])])

# ================================================================ SYNTHS and KEYS
SY = [
    ("Pad", [P("ChromaMov", Mode="Doubler", Amount=40), P("M/S Width", Width=150)]),
    ("Lead", [P("Desk 73", Drive=40, Mid=2), dly("Delay", 375, 30, 20)]),
    ("Pluck", [P("Trans Shp", Attck=4), P("Console E", HiMid=2)]),
    ("Acid", [P("Diode 303", Cutoff=500, Reso=70, Env=60), P("Shriek 4", Type="Overdrv", Damage=30)]),
    ("Retro", [P("Reel 30", Drive=45), P("ChromaMov", Mode="Vibrato", Amount=20, Rate=20)]),
    ("Arp", [P("Step Filt", LFO=2.0, Depth=60), dly("Delay", 375, 35, 25)]),
    ("Brass", [P("Korg 35", Cutoff=1600, Reso=40, Env=40), P("FET 76", Input=45)]),
    ("Keys", [P("Opto 2A", PeakR=35), P("Tube 610", Gain=40), ("Chorus", {"Depth": 40, "Rate": 18, "Mix": 35})]),
]
matrix("SYNTH+KEYS", SY, [("Dry", []), ("Plt", [P("IR Verb", Space="GoldPlat", Mix=25)]), ("Hal", [P("IR Verb", Space="BigHall", Mix=25)]),
                          ("Vhs", [P("VHS HiFi", Wow=40)]), ("Wid", [P("M/S Width", Width=170)]), ("Shm", [rev("ShimmerRv", 80, 35)])])

# ================================================================ GUITAR (amp or rig, cab, finish)
GT = [
    ("Clean", [P("Opto 2A", PeakR=30), amp("TwinClean", 25), cab("TWIN212")]),
    ("Crunch", [amp("Plexi 100", 55), cab("GB57")]),
    ("HiGain", [gate(12), amp("Solo 100", 72), cab("OVRBL")]),
    ("Doom", [P("Noir Sunn", Fuzz=85, Octave=40), amp("Solid Sun", 60), cab("DOOMSUN")]),
    ("Grunge", [P("Nevermnd")]),
    ("Gaze", [P("Glide Wal")]),
    ("Djent", [gate(14), amp("Rectify", 70), cab("PUT_ERR")]),
    ("Blues", [od("T Scream", 40, 55, 120), amp("Tweed Dlx", 45), cab("TWD410")]),
    ("Funk", [P("Env Q"), amp("TwinClean", 25), cab("US112_57")]),
    ("Surf", [amp("TwinVerb", 30), cab("TWIN212")]),
]
matrix("GUITAR", GT, [("Dry", []), ("Rm", [P("IR Verb", Space="LiveRoom", Mix=18)]), ("Spr", [P("IR Verb", Space="Spring2", Mix=30)]),
                      ("Eko", [dly("AnalogDly", 420, 30, 22)]), ("Tap", [P("Reel 15", Drive=45)])])

# ================================================================ SAMPLES and LO-FI
SM = [
    ("SP", [P("SP Twelve")]), ("MPC60", [P("Sixty MPC")]), ("S950", [P("S9 Smplr")]), ("Mirage", [P("Mirage 8")]),
    ("Dusty", [P("RetroMatc", Style="Dusty")]), ("Vinyl", [P("RetroMatc", Style="Vinyl")]), ("Cass", [P("Porta 4")]),
    ("VHS", [P("VHS HiFi")]), ("8Bit", [P("RetroMatc", Style="8-Bit")]), ("OldPC", [P("RetroMatc", Style="Old PC")]),
]
matrix("SAMPLES", SM, [("Dry", []), ("Gl", [P("Glue 4K", Thresh=35)]), ("Tap", [P("Reel 15", Drive=55)]),
                       ("Flt", [P("Ladder 24", Cutoff=2500, Reso=20)]), ("Rm", [P("IR Verb", Space="Basement", Mix=20)])])

# ================================================================ FILTERS (retro and modern)
FL = [("Ladder", "Ladder 24"), ("303", "Diode 303"), ("SEM", "SEM State"), ("MS20", "Korg 35"), ("Vowel", "Formant"),
      ("Comb", "CombZone"), ("Step", "Step Filt"), ("EnvQ", "Env Q")]
for sn, fx in FL:
    for fn, kw in (("Swp", dict(LFO=0.25, Depth=70, Reso=55)), ("Env", dict(Env=70, Reso=60)), ("Res", dict(Reso=85, Cutoff=700)),
                   ("Dst", dict(Drive=70, Reso=45)), ("Slw", dict(LFO=0.08, Depth=90, Reso=40))):
        add("FILTERS", (sn + " " + fn)[:10], [P(fx, **kw), dly("Delay", 375, 25, 15)] if fn == "Swp" else [P(fx, **kw)])

# ================================================================ SPACE (the IR Verb's spaces, the RV-7K, delays)
SP = ["Booth", "DrumRoom", "StudioA", "LiveRoom", "StoneRm", "Bathroom", "EchoChmb", "TileChmb", "Stairwel", "Recital", "Concert",
      "Church", "Cathedrl", "Arena", "Plate140", "GoldPlat", "VintPlat", "Steel", "Spring2", "TankWet", "DubSprng", "Cave",
      "Tunnel", "Pipe", "Silo", "Dome", "Parking", "Forest", "Canyon", "Hangar", "Pool", "Shower", "Vault", "GatedRev",
      "Reverse", "NonLin", "Bloom", "Infinite", "Glacier", "Abyss"]
for sp in SP: add("SPACE", sp[:10], [P("IR Verb", Space=sp, Mix=35)])
for al in ("SmallSp", "Room", "Hall", "Arena", "Plate", "Spring", "Echo", "MultiTp", "Reverse"):
    add("SPACE", "RV " + al, [P("RV-7K", Algo=al)])
for nm, ch in (("Dub Echo", [dly("TapeEcho", 450, 65, 40), P("IR Verb", Space="DubSprng", Mix=30)]),
               ("Ping Hall", [("StereoDly", {"TimeL": 250, "TimeR": 375, "Mix": 40}), P("IR Verb", Space="Concert", Mix=30)]),
               ("Shimmer", [rev("ShimmerRv", 85, 45), P("M/S Width", Width=160)]),
               ("Bloom Dly", [dly("BloomDly", 500, 60, 45), P("IR Verb", Space="Bloom", Mix=35)]),
               ("Rev Swell", [("ReverseDL", {"Time": 800, "F.B": 35, "Bal": 50}), P("IR Verb", Space="Cathedrl", Mix=40)]),
               ("Cosmos", [P("MicroCosm", Mix=50), P("IR Verb", Space="Glacier", Mix=35)]),
               ("Chroma Sp", [P("ChromaDif", Mode="Space", Amount=60, Mix=45)]),
               ("Reels Dly", [P("ChromaDif", Mode="Reels", Amount=55, Mix=40)]),
               ("Collage", [P("ChromaDif", Mode="Collage", Amount=60, Mix=45)]),
               ("Cascade", [P("ChromaDif", Mode="Cascade", Amount=60, Mix=45)])):
    add("SPACE", nm, ch)

# ================================================================ SOUND DESIGN
SD = [
    ("Glitch", [P("MicroCosm", Mode="Intrupt A", Mix=70)]), ("Grains", [P("MicroCosm", Mode="Mosaic A", Mix=70)]),
    ("Seq", [P("MicroCosm", Mode="Seq B", Mix=60)]), ("Warp", [P("MicroCosm", Mode="Warp C", Mix=60)]),
    ("Broken", [P("ChromaTex", Mode="Broken", Amount=70)]), ("Interf", [P("ChromaTex", Mode="Interfer", Amount=70)]),
    ("Ring", [P("Shriek 4", Type="Modulat", Damage=40, P1=80)]), ("Fold", [P("Shriek 4", Type="Warp", Damage=60, P1=70)]),
    ("Under", [P("RetroMatc", Style="Underwtr")]), ("TinCan", [P("RetroMatc", Style="TinCan")]),
]
matrix("SOUND DSGN", SD, [("Dry", []), ("Hal", [P("IR Verb", Space="Hangar", Mix=30)]), ("Rev", [("ReverseDL", {"Time": 700, "F.B": 30, "Bal": 40})]),
                          ("Wid", [P("M/S Width", Width=180)])])

# ================================================================ MIX BUS / MASTER
MB = [
    ("Glue", [P("Glue 4K", Thresh=30, Ratio="2", Attck="10", Relse="Auto")]),
    ("Vari", [P("Vari-Mu", Thresh=30, Time="5")]),
    ("609", [P("Bus 609", Thresh=30, Ratio="2", Recov="A1")]),
    ("Tape", [P("Reel 30", Drive=40, Wow=5, Fluttr=5, Hiss=5)]),
    ("Dense", [P("Density", Dense=40, Mix=40)]),
    ("Air", [P("Air Band", Air=40, AirFq="20k"), P("Prog EQ1A", LoBst=25, LoAtt=15)]),
    ("Wide", [P("M/S Width", Width=130, MonoBs=120)]),
    ("Punch", [P("Trans Shp", Attck=3), P("Glue 4K", Thresh=30)]),
    ("Warm", [P("Desk 73", Drive=40, Low=1, High=1), P("Opto 2A", PeakR=20, Mix=60)]),
    ("Exciter", [P("Aural Ex", Harmn=30, Mix=30), P("Sonic Max", LoCnt=30, Procs=30)]),
]
matrix("MIX BUS", MB, [("", []), ("Tp", [P("Reel 30", Drive=35)]), ("Ws", [P("M/S Width", Width=125, MonoBs=100)]), ("Lim", [P("FET 76", Input=35, Ratio="20", Attck="7")])])

# ================================================================ GENRES (a channel for each, rock to boom bap)
GEN = [
    ("Rock Gtr", [amp("Plexi 100", 60), cab("GB57"), P("Console E", HiMid=2), P("IR Verb", Space="LiveRoom", Mix=15)]),
    ("Metal Gtr", [gate(12), amp("Solo 100", 74), cab("OVRBL"), P("Console E", HPF=90, LoMid=-3)]),
    ("Punk Gtr", [amp("Brit 800", 65), cab("JCM57"), P("FET 76", Input=45)]),
    ("Shoegaze", [P("Glide Wal"), P("IR Verb", Space="Bloom", Mix=40)]),
    ("Doom Bus", [P("Drone O))"), P("IR Verb", Space="Crypt", Mix=25)]),
    ("Blackgaze", [P("Sunbather"), dly("Delay", 450, 35, 25), P("IR Verb", Space="Concert", Mix=35)]),
    ("Grunge 91", [P("Nevermnd"), P("Console G", HiMid=2)]),
    ("Indie Vox", [P("Desk 73", Drive=40, HPF="80"), P("Opto 2A", PeakR=35), P("IR Verb", Space="VintPlat", Mix=20)]),
    ("Pop Vocal", [P("Pure 737", Comp=35), P("De-Esser"), P("Air Band", Air=40), P("IR Verb", Space="Plate140", Mix=18)]),
    ("Soul Keys", [P("Tube 610", Gain=40), ("Chorus", {"Depth": 35, "Mix": 30}), P("IR Verb", Space="Chamber1", Mix=20)]),
    ("Funk Bass", [P("Env Q", Cutoff=400, Env=60), P("FET 76", Input=50)]),
    ("Jazz Gtr", [amp("TwinClean", 20), cab("US112_121"), P("IR Verb", Space="Recital", Mix=18)]),
    ("Reggae Sk", [P("Console E", HPF=200, HiMid=3), dly("TapeEcho", 375, 40, 25), P("IR Verb", Space="DubSprng", Mix=25)]),
    ("Dub Siren", [P("Korg 35", Reso=80, LFO=0.5, Depth=70), dly("TapeEcho", 450, 70, 45), P("IR Verb", Space="TankWet", Mix=30)]),
    ("House Pad", [P("SEM State", Cutoff=2000, LFO=0.1, Depth=50), P("M/S Width", Width=150), P("IR Verb", Space="Concert", Mix=25)]),
    ("Techno Rm", [P("Shriek 4", Type="Tube", Damage=40), P("Glue 4K", Thresh=40), P("IR Verb", Space="Warehse", Mix=20)]),
    ("Acid Line", [P("Diode 303", Cutoff=400, Reso=80, Env=70, Type="Squelch"), P("Shriek 4", Type="Overdrv", Damage=35), dly("Delay", 375, 30, 20)]),
    ("DnB Bass", [P("Korg 35", Cutoff=700, Reso=50, Drive=60), P("Density", Dense=50), P("Glue 4K", Thresh=40)]),
    ("Synthwave", [P("Reel 30", Drive=40), ("Chorus", {"Depth": 60, "Mix": 40}), P("IR Verb", Space="GatedRev", Mix=25)]),
    ("Industrl", [P("Finck NIN"), P("Shriek 4", Type="Digital", Damage=30)]),
    ("Trap Vox", [P("FET 76", Input=60), P("De-Esser"), dly("Delay", 300, 25, 15), P("IR Verb", Space="Plate140", Mix=15)]),
    ("Trap 808", [P("Pre 1272", Gain=60), P("Shriek 4", Type="Tube", Damage=35), P("Density", Dense=40)]),
    ("R&B Vocal", [P("Tube 610", Gain=40), P("Opto 2A", PeakR=40), P("De-Esser"), P("IR Verb", Space="GoldPlat", Mix=20)]),
    ("Lo-Fi Beat", [P("S9 Smplr"), P("Porta 4", Wow=25), P("Glue 4K", Thresh=35), P("IR Verb", Space="Bedroom", Mix=15)]),
    ("Boom Bap", [P("SP Twelve"), P("Desk 73", Drive=50, Low=3, LoFrq="60"), P("Bus 609", Thresh=35)]),
    ("BoomBap Vx", [P("Pre 1272", Gain=50), P("FET 76", Input=55), P("RetroMatc", Style="Dusty", Amount=30)]),
    ("Chillhop", [P("Sixty MPC"), P("RetroMatc", Style="Vinyl", Amount=40), P("Ladder 24", Cutoff=5000)]),
    ("Ambient", [P("MicroCosm", Mode="Haze A", Mix=50), P("IR Verb", Space="Glacier", Mix=45)]),
    ("Cinematic", [P("ChromaDif", Mode="Space", Amount=60, Mix=40), P("IR Verb", Space="Cathedrl", Mix=40), P("M/S Width", Width=160)]),
    ("Gospel Org", [P("Tube 610", Gain=50), ("Vibrato", {"Depth": 40}), P("IR Verb", Space="Church", Mix=25)]),
]
for nm, ch in GEN: add("GENRES", nm, ch)
