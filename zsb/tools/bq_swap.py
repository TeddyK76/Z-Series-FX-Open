"""bq_swap.py -- Z-Stomp Boutique: Z-Boutique's 125 pedals take the places of 125 of Z-Stomp's effects.

Each boutique pedal replaces the Z-Stomp effect closest to it (its own clone where Z-Stomp has one: the Bonsai takes
808 Drive, the Notaklon GoldHorse, the Sunn Life Noir Sunn...), then the rest go to effects of the same family. The
replaced effect keeps its id (so a patch that used it loads the boutique pedal there), its category and its place in
the browser; its name, knobs, description and sound become the boutique pedal's. Z-Stomp's own designs (the Z
effects, Bon-Fire, Beheader, Solid Sun, the rigs, NAM, cab, IR reverb, looper, Tetrachrome, Terrarium, the studio
strips and dynamics) are never replaced.

apply(effects) edits gen_fx.py's effect list in place and returns {old name: new name} for gen_factory.py."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

KEEP = re.compile(r"^(Z[ -]|Z$|Bon-Fire|Beheader|Solid Sun|Scorch|Chainsaw|Shriek|CabIR|NAM|IR Verb|Loop$|Chroma|MicroCosm|Kvlt)")
NO_FAM = {"RIG", "NAM", "CAB", "IRVERB", "LOOPER", "CHROMA", "COSMOS", "STRIP", "DYN", "SCREAM", "FILTER2"}

# boutique key -> the Z-Stomp effect it replaces (its counterpart where Z-Stomp has one)
PAIRS = {
    "bonsai": "808 Drive", "moonshine": "T Scream", "notaklon": "GoldHorse", "daybreak": "MorningDw", "plumes": "FeatherOD",
    "packrat": "Rodent", "ocd": "OC Drive", "epbooster": "EP Boost", "life": "Noir Sunn", "smiley": "FuzzSmile",
    "bender": "BentTone", "muffuletta": "GreatMuff", "hizumitas": "WallMuff", "elcap": "CapstanEc", "datacorrupter": "Corrupt",
    "julia": "Julie Cho", "unicorn": "TheVibe", "lex": "Rt Closet", "monument": "HarmTrem", "tidewater": "Tremolo",
    "supatrem": "Slicer", "ringmod": "RingMod", "mutron": "A-Filter", "ottobit": "BitCrush", "genloss": "GenLoss",
    "meetmaude": "MemoryMan", "luckycat": "TapeEcho", "panthercub": "AnalogDly", "milkman": "SlapBack", "springtank": "Spring",
    "lightpedal": "Spring63", "ghostecho": "SpringBox", "mercury7": "Cathedral", "bluesky": "ShimmerRv", "cloudburst": "CloudPlt",
    "supermoon": "ModReverb", "slo": "DreamHall", "darkstar": "BlackHall", "afterneath": "SpaceHole", "immerse": "Hall",
    "robot": "Octave", "rainbow": "Detune", "octahive": "OctoFuzz", "unpleasant": "Starved", "fuzzfactory": "HyperFuzz",
    "angrycharlie": "Brit Box", "dls": "PeakBrit", "beod": "Lead", "precision": "MetalWRLD", "hailsatan": "Frostbite",
    "b7k": "BassDrive", "alphaomega": "Bass OD", "bbpreamp": "Blue Drv", "kot": "RoyalTone", "timmy": "OverDrive",
    "compplus": "Comp", "cali76": "RackComp", "pulpnpeel": "D Comp", "varimu": "OptComp", "emperor": "CE-Cho5",
    "seamachine": "SuperCho", "grandorbiter": "Phaser", "larva": "WarpPhase", "artificialblonde": "Vibrato",
    "twinreel": "TapeEcho3", "tensor": "ReverseDL", "particle": "Microlm", "avalanche": "RevDream", "thermae": "PitchDly",
    "polymoon": "ModDelay2", "blackfountain": "DriftDly", "belle": "Oxide", "echodream": "DustDelay", "voltaic": "MonoSynth",
    "organizer": "HPS", "plus": "Stasis", "count5": "Scrub", "lofijunky": "VinylDust", "somersault": "WarbleBox",
    "hauntingmids": "ParaEQ", "twintide": "M-Filter", "prestige": "Booster", "boxofrock": "Dist+", "colourbox": "TapeSat",
    "gainstage424": "TapeCrush",
}
# where the rest may go, by kind, in order of preference
POOLS = {
    "drive": ["DR_OD", "DR_DIST", "DR_BOOST", "DR_METAL", "AM_BRIT", "AM_FENDER", "AM_HIGAIN"],
    "fuzz": ["DR_FUZZ", "DR_DIST", "DR_FOLD"],
    "delay": ["D_ANALOG", "D_TAPE", "D_DIGITAL", "D_MOD", "D_LOFI", "D_FILTER", "D_MULTITAP", "D_SLAP", "D_SWELL", "D_PITCH", "D_PHASE", "D_TREM", "D_DYNA"],
    "reverb": ["V_SPRING", "V_PLATE", "V_HALL", "V_ROOM", "V_MOD", "V_SHIMMER", "V_BIG", "V_LOFI", "V_EARLY", "V_DYNA", "V_GATE"],
    "mod": ["C_CHORUS", "C_ENSEMBLE", "C_VIBRATO", "C_FLANGER", "P_PHASER", "P_VIBE", "T_TREM", "T_SLICER", "T_PAN", "P_DUO", "RM_RING"],
    "filter": ["FL_ENV", "E_PEQ", "FL_LFO", "FL_RANDOM", "FL_STEP", "LO_CRUSH"],
    "comp": ["CO_COMP", "CO_LIMIT"],
    "synth": ["SY_SYNTH", "PT_SHIFT", "PT_OCTAVE", "PT_DETUNE", "GL_STUTTER", "LO_TAPE", "PT_CLOUD"],
}
SHORT = {"Undertow": "Undertide", "Paintbox Console": "Paintbox", "Midnight Hollow": "MidHollow", "Rude Awakening": "RudeAwake", "Daydream Echo": "DaydrmEcho",
         "Tracking Error": "TrackError", "Event Horizon": "EventHrzn", "First and Last": "First+Last", "Westcoast 76": "Westcst 76",
         "Cassette Four": "Cassette 4", "Fuzz Foundry": "FuzzFoundry", "Swarm Octave": "SwarmOct", "Gravity Well": "GravWell",
         "Clover Honey": "CloverHony", "Phantom Room": "PhantomRm", "Thirty-Three": "Thirty-3", "Many Moons": "ManyMoons",
         "Quicksilver": "QuikSilver", "Timberline": "Timberline", "Mothlight": "Mothlight", "Netherwing": "Netherwing",
         "Squeezebox": "Squeezebox", "Bloomfilter": "Bloomfiltr", "Tempest Wall": "TempstWall", "Velvet Echo": "VelvetEcho",
         "Aurora Field": "AuroraFld", "Snowslide": "Snowslide", "Hot Spring": "HotSpring", "Thunderhead": "Thunderhd",
         "Brown Study": "BrownStudy", "Still House": "StillHouse", "Six Sisters": "SixSisters", "Nine Pines": "Nine Pines",
         "Nine Lives": "Nine Lives", "Gila Queen": "Gila Queen", "Pocket Echo": "PocketEcho", "Saturn Ray": "Saturn Ray",
         "Little Lie": "Little Lie", "Ashen Wall": "Ashen Wall", "Pickle Jar": "Pickle Jar", "Delta Drive": "DeltaDrive",
         "Third Gear": "Third Gear", "Grain Field": "GrainField", "Pedal Point": "PedalPoint", "Dusty Junk": "Dusty Junk",
         "Iron Spool": "Iron Spool", "Belle Echo": "Belle Echo", "Waving Cat": "Waving Cat", "Twin Bore": "Twin Bore",
         "Twin Reel": "Twin Reel", "Twin Tide": "Twin Tide", "Voltaic IV": "Voltaic IV", "Halo Ring": "Halo Ring",
         "Open Sky": "Open Sky", "Slow Bloom": "Slow Bloom", "Umbra Duo": "Umbra Duo", "Coil Tank": "Coil Tank",
         "Rock Crate": "Rock Crate", "Dairy Run": "Dairy Run"}
ABBR = {"VOLUME": "Vol", "LEVEL": "Level", "OUTPUT": "Out", "MASTER": "Mastr", "DRIVE": "Drive", "GAIN": "Gain", "TONE": "Tone",
        "FILTER": "Filtr", "SUSTAIN": "Sustn", "REPEATS": "Rpts", "FEEDBACK": "Fdbk", "DEPTH": "Depth", "SPEED": "Speed",
        "RATE": "Rate", "MIX": "Mix", "DECAY": "Decay", "TREBLE": "Treb", "MIDDLE": "Mid", "MIDS": "Mids", "BASS": "Bass",
        "PRESENCE": "Pres", "INTENSITY": "Inten", "INTENS": "Inten", "BLEND": "Blend", "TIME": "Time", "DELAY": "Delay",
        "SHAPE": "Shape", "MODE": "Mode", "VOICE": "Voice", "RANGE": "Range", "TYPE": "Type", "OCTAVE": "Octav", "FUZZ": "Fuzz",
        "DWELL": "Dwell", "ATTACK": "Attck", "RELEASE": "Relse", "RATIO": "Ratio", "INPUT": "Input", "BOOST": "Boost",
        "WIDTH": "Width", "REGEN": "Regen", "LENGTH": "Lngth", "DIFFUSE": "Diffs", "DAMPEN": "Damp", "REFLECT": "Reflc",
        "TRACKING": "Track", "PRIMARY": "Prim", "SECOND": "Secnd", "MAGIC": "Magic", "STAGES": "Stage", "WAVE": "Wave",
        "INTERVAL": "Intvl", "ENSEMBLE": "Ensmb", "MODULATE": "Mod", "WINDOW": "Windw", "CHANCE": "Chnce", "GRAIN": "Grain",
        "STUTTER": "Stutr", "SATURATE": "Sat", "FAILURE": "Fail", "FLUTTER": "Flutr", "BITS": "Bits", "CRUSH": "Crush",
        "CHORUS": "Chor", "PICKUP": "Pkup", "SENS": "Sens", "PEAK": "Peak", "SHIFT": "Shift", "SCOOP": "Scoop", "CRUNCH": "Crnch",
        "CONTOUR": "Contr", "AGGRESS": "Aggr", "TIGHT": "Tight", "BRIGHT": "Brite", "GATE": "Gate", "LOUDNESS": "Loud",
        "FOCUS": "Focus", "BIAS": "Bias", "COMP": "Comp", "STAB": "Stab", "WARP": "Warp", "DIMEN": "Dimen", "LAG": "Lag",
        "ACCEL": "Accel", "HORN": "Horn", "COLOR": "Color", "MORPH": "Morph", "RESO": "Reso", "FDBK": "Fdbk", "GRIT": "Grit",
        "AGE": "Age", "HEAD": "Head", "SPACE": "Space", "ALGO": "Algo", "DIV": "Div", "ROUTE": "Route", "MODIFY": "Modfy",
        "PUSH": "Push", "LOWS": "Lows", "STEP": "Step", "BITE": "Bite", "AIR": "Air", "TREM": "Trem", "REVERB": "Verb",
        "DRY": "Dry", "ROOT": "Root", "SUB": "Sub", "OSC": "Osc", "GLIDE": "Glide", "TAIL": "Tail", "RISE": "Rise",
        "ORDER": "Order", "DIST": "Dist", "WOW": "Wow", "GEN": "Gen", "FREQ": "Freq", "Q": "Q", "LOW": "Low", "HIGH": "High"}
def knob_name(q):
    words = q.replace("&", " ").split()
    head = words[0].upper() if words else q
    base = ABBR.get(head, head.title()[:5])
    rest = "".join(w[:2] if not w.isdigit() and len(w) > 1 else w for w in words[1:])
    nm = (base + (" " + rest if rest else ""))
    return nm[:7]

def fit_desc(text, wrap, maxlines, width):
    words = text.split()
    for n in range(len(words), 3, -1):
        t = " ".join(words[:n]) + ("" if n == len(words) else "...")
        if len(wrap(t, width)) <= maxlines: return t
    return " ".join(words[:4])

# the numbered selectors, named on the Z-Stomp screen (the pedal's own help says what each number is)
OPTNAMES = {
    ("aurora", "VOICE"): "Room|Hall|Plate|Cathedrl|DarkTank|ChorHall|Bloom|Cloud",
    ("moth", "MODE"): "Filt Fwd|Filt F8va|Filt Rev|Filt R8va|Trem R8va|Trem Rev|Trem F8va|Trem Fwd",
    ("bonsai", "MODE"): "OD-1|808|TS9|Metal TS|TS10|Keeley|TS7|Exar|JHS",
    ("muffuletta", "MODE"): "Triangle|Ram Head|Op-Amp|Russian|CivilWar|Modern",
    ("packrat", "MODE"): "'78|'85|Reissue|TurboLED|German|Open|Fat|White|JHS",
    ("eras", "MODE"): "Silicon|German|LED|Si/Ge|Open",
}

def apply(effects, wrap, FMTS, width, maxlines):
    P = json.load(open(os.path.join(HERE, "boutique", "pedals.json")))
    import importlib.util   # the Z-Boutique presets module by its path (Z-Stomp has its own "presets")
    _sp = importlib.util.spec_from_file_location("zb_presets", os.path.join(HERE, "boutique", "presets.py"))
    PR = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(PR)
    by_name = {x["name"]: x for x in effects if not x["hidden"]}
    taken, plan = set(), {}
    for i, p in enumerate(P):
        t = PAIRS.get(p["key"])
        if t:
            assert t in by_name, ("no Z-Stomp effect", t)
            assert t not in taken, ("used twice", t)
            plan[i] = t; taken.add(t)
    for i, p in enumerate(P):
        if i in plan: continue
        k = PR.kind_of(p)
        free = [x for fl in POOLS[k] for x in sorted(by_name.values(), key=lambda x: x["name"].lower())
                if x["flav"] == fl and x["name"] not in taken and not KEEP.match(x["name"]) and x["fam"] not in NO_FAM]
        bass = lambda x: x["name"].startswith(("Ba ", "Ba", "Bass", "St "))
        cand = [x for x in free if not bass(x)] + [x for x in free if bass(x)]   # the bass versions only when nothing else is left
        assert cand, ("no place for", p["key"], k)
        plan[i] = cand[0]["name"]; taken.add(cand[0]["name"])
    FPCT, FOPTS, FINT = FMTS.index("pct"), FMTS.index("opts"), 0
    rename = {}
    for i, old in plan.items():
        p = P[i]; x = by_name[old]
        nm = SHORT.get(p["name"], p["name"])[:10]
        params = []
        for c in p["ctl"][:9]:
            q = c.get("qname", c["label"])
            if c["t"] in ("sw", "rot"):
                n = len(c["opts"]); on = OPTNAMES.get((p["key"], c["label"]), "|".join(c["opts"]))
                assert len(on.split("|")) == n, (p["key"], c["label"])
                params.append((knob_name(q), "NONE", n - 1, int(c["d"]), 0.0, FOPTS, 0.0, 0.0, on))
            else:
                params.append((knob_name(q), "NONE", 100, int(round(c["d"] * 100)), 0.0, FINT, 0.0, 0.0, None))
        for f in p["fs"]:   # the latching footswitches as on/off knobs, while there is room
            if len(params) >= 9 or f["kind"] == "tap": continue
            params.append(("FS " + knob_name(f["label"])[:4], "NONE", 1, int(f["on"]), 0.0, FOPTS, 0.0, 0.0, "Off|On"))
        x.update(name=nm, fam="BQ", pic_fam=x["fam"], params=params, group="bq", cover=None, voice=[float(i + 1)] + [0.0] * 31,
                 cost={"drive": 18, "fuzz": 15, "comp": 15, "filter": 18, "mod": 25, "delay": 32, "synth": 40, "reverb": 48}[PR.kind_of(p)],
                 desc=fit_desc("After the %s. %s" % (p["model"], p["desc"]), wrap, maxlines, width), bq=i)
        rename[old] = nm
    names = [x["name"] for x in effects if not x["hidden"]]
    dup = {n for n in names if names.count(n) > 1}
    assert not dup, ("names clash", dup)
    json.dump({"pairs": {P[i]["key"]: plan[i] for i in plan}, "rename": rename}, open(os.path.join(ROOT, "vst", "build", "bq_swap.json"), "w"), indent=1)
    print("boutique: %d Z-Stomp effects replaced" % len(plan), file=sys.stderr)
    return rename
