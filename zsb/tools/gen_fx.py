#!/usr/bin/env python3
"""gen_fx.py -- build src/fx_table.h from the Patch Editor's effect database.

Input:  data/ref/effects_db.json  (themanro/ZoomMultistompZDL tools/effects_db.json, MIT)
        data/ref/patch_bits.js     (the Patch Editor's 146-byte patch bit map, MIT)
Output: src/fx_table.h

Every effect in the database keeps its name, its pedal id (so .syx / library patches map
onto it), and its knobs exactly as the pedal lists them (name, max, default). On top of that
each effect gets an algorithm FAMILY + FLAVOR (which DSP kernel runs it here) and each knob a
ROLE (what that knob does inside the kernel), worked out from the knob's name.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = json.load(open(os.path.join(ROOT, "data/ref/effects_db.json")))

# ---------------------------------------------------------------- families + flavours
# name -> (family, flavour). Anything not listed falls back on its category.
M = {}
def put(fam, flav, *names):
    for n in names: M[n] = (fam, flav)

# delays
put("DELAY", "D_DIGITAL", "Delay", "StereoDly", "DualDigiD", "StompDly", "SmoothDly", "Echo")
put("DELAY", "D_ANALOG", "AnalogDly", "CarbonDly")
put("DELAY", "D_TAPE", "TapeEcho", "TapeEcho3", "DriveEcho", "Spool", "Oxide")
put("DELAY", "D_MOD", "ModDelay", "ModDelay2", "A-Pan DLY")
put("DELAY", "D_REVERSE", "ReverseDL")
put("DELAY", "D_MULTITAP", "MultiTapD", "Hydra")
put("DELAY", "D_FILTER", "FilterDly", "FLTR PPD", "GridDly")
put("DELAY", "D_PITCH", "PitchDly", "ICE Delay", "DualShft", "Spiral", "Gyre")
put("DELAY", "D_LOFI", "LO-FI Dly", "Mangle")
put("DELAY", "D_DYNA", "DynaDelay")
put("DELAY", "D_SLAP", "SlapBackD", "SlapBack")
put("DELAY", "D_TREM", "TremDelay")
put("DELAY", "D_PHASE", "PhaseDly")
put("DELAY", "D_SWELL", "SlwAtkDly")
put("DELAY", "D_TRIG", "TrgHldDly")
# reverbs
put("REVERB", "V_ROOM", "Room", "TiledRoom", "Air", "Ambience", "Rooms")
put("REVERB", "V_HALL", "Hall", "HD Hall", "HD Reverb", "Chamber", "DualRev", "Galactic")
put("REVERB", "V_PLATE", "Plate")
put("REVERB", "V_SPRING", "Spring", "Spring63")
put("REVERB", "V_BIG", "Church", "Arena", "Cave", "SpaceHole", "MangledSp")
put("REVERB", "V_EARLY", "EarlyRef")
put("REVERB", "V_GATE", "GateRev")
put("REVERB", "V_REVERSE", "ReverseRv")
put("REVERB", "V_SHIMMER", "ShimmerRv", "ParticleR", "HolyFLERB")
put("REVERB", "V_MOD", "ModReverb", "TremoloRv")
put("REVERB", "V_LOFI", "LOFI Rev")
put("REVERB", "V_DYNA", "DynaRev")
put("REVERB", "V_FREEZE", "Stasis")
# chorus / flanger / vibrato (modulated delay)
put("CHORUS", "C_CHORUS", "Chorus", "StereoCho", "Ba Chorus", "CE-Cho5", "VintageCE", "ANA234Cho", "SuperCho",
    "CloneCho", "MirageCho", "CoronaCho", "BendCho")
put("CHORUS", "C_ENSEMBLE", "Ensemble", "Ba Ensmbl", "CoronaTri", "SilkyCho", "Choral")
put("CHORUS", "C_FLANGER", "Flanger", "VinFLNGR", "BaFlanger", "BF FLG 2", "DynaFLNGR")
put("CHORUS", "C_VIBRATO", "Vibrato")
put("CHORUS", "C_ROTARY", "Rt Closet")
# phasers
put("PHASER", "P_PHASER", "Phaser", "StonePha", "MojoRolle", "WarpPhase")
put("PHASER", "P_DUO", "DuoPhase")
put("PHASER", "P_VIBE", "TheVibe")
# amplitude
put("TREM", "T_TREM", "Tremolo", "DuoTrem", "Breather")
put("TREM", "T_PAN", "AutoPan")
put("TREM", "T_SLICER", "Slicer", "EuGate")
# pitch
put("PITCH", "PT_SHIFT", "PitchSHFT", "MonoPitch", "Ba Pitch", "HPS")
put("PITCH", "PT_OCTAVE", "Octave", "Ba Octave")
put("PITCH", "PT_DETUNE", "Detune", "Ba Detune")
put("PITCH", "PT_PEDAL", "PDL Pitch", "PDL MnPit", "BaPDLPit", "BaPDLMnP")
put("PITCH", "PT_SUB", "Arrakis")
put("PITCH", "PT_CLOUD", "Microlm")
put("RING", "RM_RING", "RingMod", "Klang")
# filters
put("FILTER", "FL_ENV", "AutoWah", "BaAutoWah", "Resonance", "Z Tron", "A-Filter", "Cry", "Ba Cry", "M-Filter")
put("FILTER", "FL_PEDAL", "PedalWah", "PedalCry", "PedalVx", "WAH100", "PDL Reso")
put("FILTER", "FL_LFO", "fCycle", "Sweep")
put("FILTER", "FL_RANDOM", "RndmFLTR", "Flower")
put("FILTER", "FL_STEP", "SeqFLTR", "Step")
put("FILTER", "FL_SLOW", "SlowFLTR")
put("FILTER", "FL_COMB", "CombFLTR", "Ring", "Howl")
# eq
put("EQ", "E_GEQ", "GraphicEQ", "Ba GEQ", "St Gt GEQ", "St Bs GEQ")
put("EQ", "E_PEQ", "ParaEQ", "Ba PEQ", "SyncEQ")
put("EQ", "E_EXCITER", "Exciter", "Aco.Sim")
put("EQ", "E_TILT", "Bottom B", "Spectrum", "Tonic", "Bass Pre", "AC Bs Pre", "DI5", "D.I Plus")
put("EQ", "E_LINESEL", "LineSel", "Splitter")
# drive
put("DRIVE", "DR_BOOST", "Booster", "Ba Boost", "Z Clean")
put("DRIVE", "DR_OD", "OverDrive", "T Scream", "TS+DRY", "Bass OD", "HotBox", "Z Dream", "Bass BB", "BassDrive")
put("DRIVE", "DR_DIST", "Dist 1", "Dist+", "Ba Dist 1", "Governor", "Lead", "Z Wild", "Z Scream", "Z Neos",
    "ExtremeDS", "DirtBox")
put("DRIVE", "DR_FUZZ", "FuzzSmile", "GreatMuff", "BaFzSmile", "Bass Muff", "Squeak", "Ba Squeak", "Z MP1",
    "Z Bottom", "Dustbox")
put("DRIVE", "DR_METAL", "MetalWRLD", "Ba Metal")
put("DRIVE", "DR_FOLD", "WaveFold")
# amps
put("AMP", "AM_FENDER", "FD COMBO", "FD VIBRO", "DELUXE-R", "TW ROCK", "US BLUES")
put("AMP", "AM_VOX", "VX COMBO", "VX JMI", "MATCH 30")
put("AMP", "AM_BRIT", "MS 1959", "MS CRUNCH", "MS DRIVE", "HW STACK", "CAR DRIVE", "TONE CITY")
put("AMP", "AM_HIGAIN", "BG CRUNCH", "BG DRIVE", "BGN DRIVE", "DZ DRIVE", "TANGERINE", "REVO-1", "ALIEN",
    "B-BREAKER", "Scorch")
put("AMP", "AM_BASS", "SVT", "B-Man", "Flip Top", "G-Krueger", "Mark B", "SuperB", "HRT3500", "SMR",
    "Monotone", "Heaven", "acoustic", "Ag Amp")
# dynamics
put("COMP", "CO_COMP", "Comp", "D Comp", "M Comp", "RackComp", "160 Comp", "OptComp", "GrayComp", "DualComp")
put("COMP", "CO_LIMIT", "Limiter", "OrangeLim")
put("EQ", "E_TILT", "Scope")
put("GATE", "G_GATE", "NoiseGate", "ZNR", "DirtyGate")
put("GATE", "G_SWELL", "SlowATTCK")
# synth / sfx
put("SYNTH", "SY_SYNTH", "StdSyn", "Ba Synth", "MonoSynth", "Z-Syn", "V-Syn", "SynTlk", "4VoiceSyn", "Corrupt")
put("SYNTH", "SY_ORGAN", "Z-Organ")
put("SYNTH", "SY_DEFRET", "Defret")
put("SYNTH", "SY_SIREN", "DubSiren")
put("LOFI", "LO_CRUSH", "BitCrush", "Rewire", "S.GN_L")
put("LOFI", "LO_TAPE", "GenLoss")
put("GLITCH", "GL_STUTTER", "Shatter", "Dissolve", "Scrub")
put("GLITCH", "GL_WARP", "Taffy")
put("GLITCH", "GL_BOOM", "Bomber", "Skull")
put("LOOPER", "LP_LOOP", "Loop")
put("CAB", "CB_IR", "CabIR")

FAMILIES = ["THRU", "DELAY", "REVERB", "CHORUS", "PHASER", "TREM", "PITCH", "RING", "FILTER", "EQ", "DRIVE",
            "AMP", "COMP", "GATE", "SYNTH", "LOFI", "GLITCH", "LOOPER", "NAM", "CAB",
            "STRIP", "DYN", "TAPE", "RETRO", "SCREAM", "IRVERB", "CHROMA", "COSMOS", "FILTER2", "RIG", "BQ"]   # 4.0
# screen icon / browser category
CATS = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK",
        "STUDIO", "ARTIST"]   # 4.0: studio tools, the artist series
FAM_CAT = {"THRU": 0, "COMP": 1, "GATE": 1, "FILTER": 2, "EQ": 2, "DRIVE": 3, "AMP": 4, "CHORUS": 5, "PHASER": 5,
           "TREM": 5, "PITCH": 5, "RING": 5, "SYNTH": 6, "LOFI": 6, "GLITCH": 6, "LOOPER": 6, "DELAY": 7,
           "REVERB": 8, "NAM": 9, "CAB": 10, "STRIP": 12, "DYN": 12, "TAPE": 6, "RETRO": 6, "SCREAM": 3, "IRVERB": 8,
           "CHROMA": 5, "COSMOS": 6, "FILTER2": 2, "RIG": 13}

# ---------------------------------------------------------------- knob roles
ROLES = ["NONE", "TIME", "TIME2", "FB", "FB2", "MIX", "LEVEL", "RATE", "RATE2", "DEPTH", "DEPTH2", "TONE",
         "HIDMP", "LODMP", "DECAY", "DECAY2", "PRED", "PRED2", "SIZE", "GAIN", "BASS", "MID", "TREB", "PRES",
         "MIDF", "RESO", "RESO2", "SENSE", "THRESH", "RATIO", "ATTACK", "RELEASE", "PITCH", "PITCH2", "FINE",
         "FREQ", "FREQ2", "Q", "Q2", "WIDTH", "BITS", "SRATE", "MODE", "WAVE", "WAVE2", "TAIL", "DRY", "PP",
         "SYNC", "TEMPO", "DIV", "BAL", "BAND", "PATTERN", "KNEE", "SWELL", "CHANCE", "TUBE", "OUT", "LINK",
         "LOCUT", "HICUT", "UPPER", "LOWER", "DRIVE", "LOW", "HIGH", "CHAR", "BLEND", "GAIN1", "GAIN2", "TONE2",
         "MIXAB", "LEVA", "LEVB", "TRIG", "SHAPE", "STEP", "RANGE", "SPREAD", "WOW", "HISS", "DIR", "CLIP",
         "XGATE", "XLOCUT", "XHICUT", "XBODY", "XAIR", "XWIDTH", "XDRY",   # 4.0: the engine's own extra controls
         # 4.0 modules (tools/modules40.py)
         "SAT", "HPF", "LPF", "EQLO", "EQLM", "EQHM", "EQHI", "FLO", "FLM", "FHM", "FHI", "QLM", "QHI", "HSB", "ATTLO",
         "ATTHI", "FAT", "CTHR", "CRAT", "CATK", "CREL", "CMAKE", "LTHR", "AMT", "SPEED", "BIAS", "FLUT", "BUMP", "AGE",
         "STYLE", "P1", "P2", "BRESO", "BSCALE", "ALGO", "IRSEL", "IRVOL", "MSEL1", "MSEL2", "MSEL3", "MSEL4", "ENVAMT",
         "OCT", "SUB", "SUST", "SQUASH", "ERA", "ADEPTH", "SAG"]
R = {r: i for i, r in enumerate(ROLES)}

def role_of(eff, idx, pname, pmax, fam):
    n = re.sub(r"[\s._\-]", "", pname).upper()
    def has(*k): return n in k
    if re.match(r"^\d+(\.\d+)?K?HZ$", n): return "BAND"
    if has("TIME", "DELAY", "TIMEA", "DLY1", "TIMEL", "LENGTH", "POS"): return "TIME"
    if has("TIMEB", "TIMER", "DLY2"): return "TIME2"
    if has("FB", "REGEN", "FDBKA", "FDBK", "LCHFB", "FEED", "FEEDBK", "REPEAT"): return "FB"
    if has("FDBKB", "RCHFB"): return "FB2"
    if has("MIX", "FXLVL", "ELVL", "EFXL", "MIXER", "SYNTH", "DLYMX", "CHMIX", "LOOP", "BLEND"):
        if n == "BLEND" and fam in ("DRIVE", "EQ"): return "BLEND"
        return "MIX"
    if has("LEVEL", "VOL", "OUTL", "LEVEL "): return "LEVEL"
    if has("OUT", "OUTPUT"): return "OUT" if fam == "AMP" else "LEVEL"
    if has("RATE", "SPEED", "RATEA", "PACE", "SPIN", "FLUTSPD", "MOTOR"): return "RATE"
    if has("RATEB"): return "RATE2"
    if has("DEPTH", "DPTA", "DEPTH", "MOD", "FLUTTER"): return "DEPTH"
    if has("DPTB"): return "DEPTH2"
    if has("TONE", "TONEA", "COLOR", "COLOUR", "TOP", "FILTER", "FLTR", "FILT", "FLT", "EQ", "TILT", "BRIGHT"):
        if fam in ("PHASER",) and n == "COLOR": return "MODE"
        return "TONE"
    if has("TONEB"): return "TONE2"
    if has("HIDMP", "DAMP", "HIGHDMP"): return "HIDMP"
    if has("LODMP"): return "LODMP"
    if has("DECAY", "DCYA", "DWELL", "SUSTN", "RVRB", "REPLACE"): return "DECAY"
    if has("DCYB"): return "DECAY2"
    if has("PRED", "PDLY", "PDLYA", "PREDLY"): return "PRED"
    if has("PDLYB"): return "PRED2"
    if has("SIZE", "BIGNESS", "SPAN", "REF", "SHAPE") and fam in ("REVERB", "DELAY"):
        return "SIZE" if n != "SHAPE" else "SHAPE"
    if has("SIZE"): return "SIZE"
    if has("GAIN", "DRIVE", "DIST", "ANNIHIL", "INPUT", "SUB", "OCT1", "UPPER"):
        if n == "SUB" and fam == "SYNTH": return "MIX"
        if n == "UPPER": return "UPPER"
        if n == "OCT1": return "MIX"
        return "GAIN" if n != "DRIVE" or fam in ("DRIVE", "AMP", "COMP", "DELAY", "CHORUS", "REVERB", "EQ", "LOFI") else "GAIN"
    if has("HI") : return "HIGH"
    if has("LO") : return "LOW"
    if has("SHAPE", "CURVE") and fam in ("FILTER", "TREM"): return "SHAPE"
    if has("BASS", "LOW") and fam not in ("REVERB",): return "BASS"
    if has("LOW") : return "LODMP"
    if has("HIGH") and fam == "REVERB": return "HIDMP"
    if has("MID", "MIDDL", "LMID", "HMID"): return "MID"
    if has("TREBL", "TREB", "HIGH", "TREBLE"): return "TREB"
    if has("PRESE", "PRES", "ENHNC"): return "PRES"
    if has("MIDF", "LMF", "FREQ") and fam == "AMP": return "MIDF"
    if has("RESO", "RES", "RESOA", "PEAK", "Q1"): return "RESO" if n != "Q1" else "Q"
    if has("RESOB", "Q2"): return "RESO2" if n == "RESOB" else "Q2"
    if has("SENSE", "SENS", "DETCT"): return "SENSE"
    if has("THRSH", "THRESH", "TARGT"): return "THRESH"
    if has("RATIO"): return "RATIO"
    if has("ATTCK", "ATTACK"): return "ATTACK"
    if has("REL", "RELEASE", "FALL"): return "RELEASE"
    if has("SHIFT", "PITCH", "PTCH1", "INTVL", "CENT", "DETUNE", "TUNE", "KEY", "OCT", "BEND"): return "PITCH"
    if has("PTCH2", "OCT2", "HIPIT"): return "PITCH2"
    if has("FINE", "LOPIT"): return "FINE"
    if has("FREQ", "FREQ1", "CNTR", "SPLITFRQ", "MIDF", "LMF", "RANGE"): return "FREQ" if n != "RANGE" else "RANGE"
    if has("FREQ2"): return "FREQ2"
    if has("GAIN1"): return "GAIN1"
    if has("GAIN2"): return "GAIN2"
    if has("WIDTH", "SPREAD", "STEREO"): return "WIDTH"
    if has("BIT", "BITS", "CRUSH", "CODEC"): return "BITS"
    if has("SMPL", "SAMPLE", "LOSS"): return "SRATE"
    if has("WAVE", "WAVEA"): return "WAVE"
    if has("WAVEB"): return "WAVE2"
    if has("TAIL"): return "TAIL"
    if has("LCHLV"): return "LEVA"
    if has("RCHLV"): return "LEVB"
    if has("GATE", "ZNR"): return "THRESH"
    if has("SWEEP", "TREMOLO", "RING"): return "DEPTH"
    if has("DUCK", "COMB", "SPRAY", "VERB", "FADE", "BEATS", "SPRING", "RECLV", "LOMIX", "HIMIX", "CAB"): return "DEPTH2"
    if has("DRY", "DRYMX"): return "DRY"
    if has("PP"): return "PP"
    if has("SYNC", "SUBDV"): return "SYNC"
    if has("TEMPO"): return "TEMPO"
    if has("DIV"): return "DIV"
    if has("BAL", "DRBAL", "ABMIX"): return "BAL"
    if has("PTTRN", "PATTERN", "NOTES", "STEPS"): return "PATTERN"
    if has("KNEE"): return "KNEE"
    if has("SWELL", "CURVE", "RISE"): return "SWELL"
    if has("CHANCE", "GLITCH", "BURST", "JUMP"): return "CHANCE"
    if has("TUBE"): return "TUBE"
    if has("LINK"): return "LINK"
    if has("LOCUT", "HPF"): return "LOCUT"
    if has("HICUT", "LPF"): return "HICUT"
    if has("LOWER"): return "LOWER"
    if has("CHAR", "CHARA", "TYPE", "MODE", "SOUND", "MODEL", "ROUTE", "LINE", "SCALE", "ULTRA", "DEEP", "CHAN",
           "VLCTY", "MONO", "SLICE", "PAMP", "TRIG", "CAPTURE", "REC", "UNDO", "LONG", "LFO", "COMP"):
        return "MODE"
    if has("STEP"): return "STEP"
    if has("WOW", "WEAR", "SMEAR", "SLUR", "BLUR", "GLIDE", "MANL", "MNL"): return "WOW" if n in ("WOW", "WEAR") else "DEPTH2"
    if has("HISS", "DUST", "VINYL", "GRIT", "FILL", "CLICK"): return "HISS"
    if has("DRCTN", "DIR"): return "DIR"
    if has("CLIP", "BIAS", "SYMM", "EDGE"): return "CLIP"
    if has("SING", "FEEL", "CHORD", "CHOIR", "GRAIN", "DUTY", "GAP", "SOFT", "SWING", "RESET", "SHAKE", "BOOM",
           "POWER", "HEADBMP", "AMOUNT", "PHASE", "ORDER", "STASIS", "FAST", "SLOW", "BODY", "STRENGTH", "LEVEL "):
        return "DEPTH2"
    return "NONE"

def band_freq(pname):
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(k?)hz", pname.strip(), re.I)
    if not m: return 0.0
    return float(m.group(1)) * (1000.0 if m.group(2) else 1.0)

def cname(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

effects = []
seen = set()
HIDE_PROBES = {"CtxWatch", "EdgeWatch", "NAMMem", "NAMTest", "NAMTime", "NAMProf", "NAMProf2", "NAMProf3",
               "NAM-t7knob", "NAM-tgate", "NAM-tsize"}
for group in ("stock", "custom", "probes", "legacy"):
    for e in DB.get(group, []):
        name = e["name"]
        fam, flav = M.get(name, (None, None))
        if fam is None:
            if name.startswith("NAM"): fam, flav = "NAM", "NM_NAM"
            elif name.startswith("CabIR"): fam, flav = "CAB", "CB_IR"
            elif "(old" in name:
                base = name.split(" (old")[0]
                fam, flav = M.get(base, ("THRU", "X_NONE"))
            else:
                print("unmapped:", group, name, e["category"], file=sys.stderr)
                fam, flav = "THRU", "X_NONE"
        hidden = 0
        disp = name
        if name.startswith("NAMLite — capture"):
            disp = "NAM " + name.split()[-1]
            hidden = int(name.split()[-1]) > 1
        elif name.startswith("CabIR — slot"):
            disp = "CabIR " + name.split()[-1]
            hidden = 1
        elif name == "CabIR":
            disp = "CabIR"
        if name in HIDE_PROBES or group == "legacy" or group == "probes" and name != "CabIR": hidden = 1
        if name in ("DubSiren",): hidden = 1   # 2.3: taken out of the browse list (old patches still load it)
        if name == "NAMLite" or name == "NAMLite — capture 1": disp = "NAM"
        key = disp
        if key in seen: hidden = 1
        seen.add(key)
        ps = []
        for k, p in enumerate(e["params"][:9]):
            mx = int(p["max"]); df = int(p["default"])
            if df > mx or df < 0: df = 0
            ps.append((p["name"].strip(), role_of(e, k, p["name"], mx, fam), mx, df, band_freq(p["name"]), 0, 0.0, 0.0, None))
        cat = FAM_CAT[fam]
        if fam == "NAM": hidden = 1   # NAM captures are out: too heavy for the MPC's CPU next to a full chain
        effects.append(dict(name=disp, id=e["id"] & 0xffffffff, fam=fam, flav=flav, cat=cat, hidden=hidden,
                            params=ps, group=group, cost=e.get("cost", 20.0),
                            cover=e.get("cover") if group == "custom" else None))

# 2.3: Z Stomp's own models (tools/rb_models.py): a stock model's knobs, its kernel family, their own voice
sys.path.insert(0, HERE)
from rb_models import MODELS, ID_BASE, model_id
byname = {e["name"]: e for e in effects}
for k, (name, base, flav, defs, voice) in enumerate(MODELS):
    if name in byname: sys.exit("rb model name clashes with a stock model: " + name)
    b = byname[base]
    ps = []
    for (pn_, role, mx, df, aux, *rest) in b["params"]:
        if pn_ in defs: df = max(0, min(mx, int(defs[pn_])))
        ps.append((pn_, role, mx, df, aux, *rest))
    missing = set(defs) - {p[0] for p in b["params"]}
    if missing: sys.exit("rb model %s: no knobs %s on %s" % (name, missing, base))
    v = (list(voice) + [0] * 32)[:32]
    effects.append(dict(name=name, id=model_id(k), fam=b["fam"], flav=flav or b["flav"], cat=b["cat"], hidden=0,
                        params=ps, group="rb", cost=b["cost"], cover=None, voice=v))
    byname[name] = effects[-1]

# 4.0: the modules with their own knob layouts (tools/modules40.py). Remade family pedals and amps take the old
# name; the 3.x model keeps its id (old patches load it) under a hidden "(3.x)" name.
from modules40 import MODS, HIDE40, AMP_KNOBS
import modules40
for x in effects:
    if x["name"] in HIDE40: x["hidden"] = 1
REMADE_AMPS = [m for m in MODELS if byname[m[0]]["fam"] == "AMP"]
for (name, base, flav, defs, voice) in REMADE_AMPS:
    modules40.M(name, "AMP", flav or byname[base]["flav"], "AMP", AMP_KNOBS(defs), voice,
                "", "amp")   # the description stays the 3.x one (fx_desc)
FMTS = ["int", "opts", "dbc", "hz", "ms", "pct", "db", "ratio", "x", "lvl", "ir", "rir", "nam"]
IDS_LOCK = os.path.join(HERE, "ids40.json")
ids40 = json.load(open(IDS_LOCK)) if os.path.exists(IDS_LOCK) else {}
def model_id40(k):
    """own module k's id: k < 200 inside 0x407E.... (200..213 are taken by the bass ids), k >= 200 inside 0x407C...."""
    if k < 200: return model_id(k)
    j = k - 200
    assert j < 256
    return 0x407C0000 | (j & 0x1F) | ((j >> 5) << 8)
nxt = max([len(MODELS) - 1] + list(ids40.values())) + 1
for m in MODS:
    nm = m["name"]
    if nm in byname:
        old = byname[nm]
        if old["group"] != "rb": sys.exit("4.0 module name clashes with a stock model: " + nm)
        old["name"] = nm + " (3.x)"; old["hidden"] = 1
        byname[old["name"]] = old
    if nm not in ids40:
        ids40[nm] = nxt; nxt += 1
    ps = []
    for (lab, role, mx, df, fmt, lo, hi, opts) in m["knobs"]:
        if role not in R: sys.exit("module %s: unknown role %s" % (nm, role))
        ps.append((lab, role, mx, max(0, min(mx, df)), 0.0, FMTS.index(fmt), lo, hi, opts))
    v = (list(m["voice"]) + [0] * 32)[:32]
    cat = CATS.index({"LOFI": "SFX"}.get(m["cat"], m["cat"]))
    effects.append(dict(name=nm, id=model_id40(ids40[nm]), fam=m["fam"], flav=m["flav"], cat=cat, hidden=0, params=ps,
                        group="m40", cost=20.0, cover=None, voice=v, desc=m["desc"], art=m["art"], artist=m["artist"]))
    byname[nm] = effects[-1]
json.dump(ids40, open(IDS_LOCK, "w"), indent=0, sort_keys=True)

# 4.0 (engine 2.0): more controls. Effects of the bigger kinds get the engine's own extra knobs after their own, up
# to nine: a noise gate and a tightening low cut before drives and amps; low cut, high cut, Body (low shelf boost),
# Air (high shelf boost), stereo Width and a parallel Dry blend after the effect. Each is neutral at 0, so patches and
# projects saved before 4.0 (0 in the unused knobs) sound exactly as they did. Order = priority per family.
X_KNOBS = dict(XGATE=("Gate", 30), XLOCUT=("LoCut", 30), XHICUT=("HiCut", 30), XBODY=("Body", 24), XAIR=("Air", 24),
               XWIDTH=("Width", 20), XDRY=("Dry", 100))
X_BY_FAM = {
    "DRIVE": ["XGATE", "XLOCUT", "XBODY", "XAIR", "XHICUT", "XDRY", "XWIDTH"],
    "AMP": ["XGATE", "XLOCUT", "XBODY", "XAIR", "XHICUT", "XWIDTH", "XDRY"],
    "DELAY": ["XLOCUT", "XHICUT", "XWIDTH", "XBODY", "XAIR", "XDRY"],
    "REVERB": ["XLOCUT", "XHICUT", "XWIDTH", "XBODY", "XAIR", "XDRY"],
    "CHORUS": ["XWIDTH", "XLOCUT", "XHICUT", "XBODY", "XAIR", "XDRY"],
    "PHASER": ["XWIDTH", "XLOCUT", "XHICUT", "XBODY", "XAIR", "XDRY"],
    "TREM": ["XWIDTH", "XLOCUT", "XHICUT", "XBODY", "XAIR", "XDRY"],
    "PITCH": ["XLOCUT", "XHICUT", "XWIDTH", "XBODY", "XAIR", "XDRY"],
    "RING": ["XLOCUT", "XHICUT", "XWIDTH", "XDRY", "XBODY", "XAIR"],
    "SYNTH": ["XLOCUT", "XHICUT", "XWIDTH", "XDRY", "XBODY", "XAIR"],
    "LOFI": ["XLOCUT", "XHICUT", "XWIDTH", "XBODY", "XAIR", "XDRY"],
    "GLITCH": ["XLOCUT", "XHICUT", "XWIDTH", "XDRY", "XBODY", "XAIR"],
    "FILTER": ["XLOCUT", "XHICUT", "XWIDTH", "XDRY", "XBODY", "XAIR"],
    "TAPE": ["XLOCUT", "XHICUT", "XWIDTH", "XDRY"], "RETRO": ["XLOCUT", "XHICUT", "XWIDTH", "XDRY"],
    "FILTER2": ["XWIDTH"], "CHROMA": ["XLOCUT", "XHICUT", "XWIDTH", "XDRY"], "IRVERB": ["XBODY", "XAIR"],
    "STRIP": ["XGATE", "XWIDTH"], "DYN": ["XLOCUT", "XHICUT"],
}
X_SAME = dict(XLOCUT={"LOCUT", "LODMP"}, XHICUT={"HICUT", "HIDMP"}, XWIDTH={"WIDTH", "SPREAD"}, XDRY={"DRY", "MIX", "BAL", "BLEND"},
              XBODY={"BASS", "LOW"}, XAIR={"TREB", "HIGH", "PRES"})
def extend(x):
    have = {p[1] for p in x["params"]}
    for r in X_BY_FAM.get(x["fam"], []):
        if len(x["params"]) >= 9: break
        if have & X_SAME.get(r, set()): continue
        nm, mx = X_KNOBS[r]
        x["params"].append((nm, r, mx, 0, 0.0, 0, 0.0, 0.0, None))
for x in effects: extend(x)

# 4.3: a gate knob the engine reads as 0..1 (gate_gain: drives, amps, rigs, NAM) must be a percent knob, not a raw number --
# DirtBox's ZNR (default 50) shut the sound off and the NAM Gate muted from its first step
FPCT = FMTS.index("pct")
for x in effects:
    if x["fam"] in ("DRIVE", "NAM", "AMP", "RIG", "SCREAM"):
        x["params"] = [(n, r, mx, df, aux, FPCT if (r == "THRESH" and fm == 0 and mx == 100) else fm, lo, hi, op)
                       for (n, r, mx, df, aux, fm, lo, hi, op) in x["params"]]

# the model -> base table the model test plays each model against
with open(os.path.join(ROOT, "tests", "rb_bases.h"), "w") as f:
    f.write("/* generated by tools/gen_fx.py from tools/rb_models.py: model -> base */\nstatic const char *const RB_BASE[][2] = {\n")
    for m in MODELS: f.write('  {%s, %s},\n' % (cname(m[0]), cname(m[1])))
    f.write("};\n#define N_RB_BASE %d\n" % len(MODELS))

# Z-Stomp Boutique: Z-Boutique's pedals take the places of 125 effects (tools/bq_swap.py)
import bq_swap
from PIL import ImageFont as _IF
_TF0 = "/root/mpc-vst-plugins/tools/html_art/fonts/TitilliumWeb-Bold.ttf"
_f0 = _IF.truetype(_TF0, 28)
def _wrap0(text, width):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if _f0.getlength(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = word
    if cur: lines.append(cur)
    return lines
os.makedirs(os.path.join(ROOT, "vst", "build"), exist_ok=True)
BQ_RENAME = bq_swap.apply(effects, _wrap0, FMTS, 368, 4)

# browser order: by category as on the pedal, custom pack after, hidden last
ORDER = {1: 0, 12: 1, 2: 2, 3: 3, 4: 4, 10: 5, 13: 6, 5: 7, 6: 8, 7: 9, 8: 10, 11: 11, 9: 12}   # the pedal's order, cab after amp; 4.0 studio after dynamics, artists after cab
vis = [x for x in effects if not x["hidden"]]
hid = [x for x in effects if x["hidden"]]
vis.sort(key=lambda x: (ORDER.get(x["cat"], 99), x["name"].lower()))
allfx = vis + hid

flavours = sorted({x["flav"] for x in allfx})
out = []
w = out.append
w("/* Generated by tools/gen_fx.py from the Patch Editor's effects_db.json -- do not edit. */")
w("#pragma once")
w("#include <stdint.h>")
w("enum { " + ", ".join("FAM_" + f for f in FAMILIES) + ", FAM_COUNT };")
w("enum { " + ", ".join(flavours) + " };")
w("enum { " + ", ".join("R_" + r for r in ROLES) + ", R_COUNT };")
w("#define FX_HAS_X 1   /* 4.0: the engine's extra controls (R_XGATE..R_XDRY) */")
w("#define HAVE_BQ 1     /* Z-Stomp Boutique: FAM_BQ effects run a Z-Boutique pedal (FXV[type][0] = its number + 1) */")
w("enum { " + ", ".join("CAT_" + c for c in CATS) + ", CAT_COUNT };")
w('static const char *const CAT_NAMES[] = {' + ", ".join(cname(c) for c in CATS) + "};")
w("enum { " + ", ".join("F_" + f.upper() for f in FMTS) + " };   /* 4.0: how a knob's raw value maps to its physical value */")
w("typedef struct { const char *name; uint8_t role; uint16_t max, def; float aux; uint8_t fmt; float lo, hi; const char *opts; } fxp_t;")
w("typedef struct { const char *name; uint32_t id; uint8_t fam, flav, cat, hidden, np; float cost; fxp_t p[9]; } fxdef_t;")
w("#define FX_COUNT %d   /* index 0 = THRU (empty slot) */" % (len(allfx) + 1))
w("#define FX_VISIBLE %d /* 1..FX_VISIBLE-1 are browsable; the rest only load from patches */" % (len(vis) + 1))
w("static const fxdef_t FX[FX_COUNT] = {")
w('  {"THRU", 0, FAM_THRU, X_NONE, CAT_THRU, 0, 0, 0.0f, {{0}}},')
for x in allfx:
    ps = ", ".join('{%s, R_%s, %d, %d, %.1ff, %d, %sf, %sf, %s}' % (cname(n), r, mx, df, aux, fm, repr(float(lo)), repr(float(hi)), cname(op) if op else "0")
                   for (n, r, mx, df, aux, fm, lo, hi, op) in x["params"])
    w('  {%s, 0x%08xu, FAM_%s, %s, %d, %d, %d, %.2ff, {%s}},' % (cname(x["name"]), x["id"], x["fam"], x["flav"],
                                                             x["cat"], x["hidden"], len(x["params"]), x["cost"], ps))
w("};")
# 2.3: per-model voicing (0 = the kernel's own constant); only Z Stomp's own models have one
w("static const float FXV[FX_COUNT][32] = {")
w("  {0},")
for x in allfx:
    v = x.get("voice")
    w("  {" + (", ".join("%sf" % repr(float(f)) for f in v) if v else "0") + "},")
w("};")

# 4.0: a level trim per effect (tools/trim40.json, from tools/cal40.py), linear; 1 = none
_T = os.path.join(HERE, "trim40.json")
TRIM = json.load(open(_T)) if os.path.exists(_T) else {}
# 4.3: level fixes on top, for any effect (tools/trim43.json, dB): the ones that clipped or sat far off their kind's level
_T43 = os.path.join(HERE, "trim43.json")
TRIM43 = json.load(open(_T43)) if os.path.exists(_T43) else {}
w("static const float FXT[FX_COUNT] = {1.0f, " + ", ".join("%.5ff" % ((10 ** (TRIM.get(x["name"], 0.0) / 20.0) if x["group"] == "m40" else 1.0)
                                                              * 10 ** (TRIM43.get(x["name"], 0.0) / 20.0)) for x in allfx) + "};")

# 2.4: each effect's short description, pre-wrapped with the screen font's metrics into the 2 lines of the PEDAL
# page's screen. A hidden variant uses its browsable twin's text.
from fx_desc import DESC
from PIL import ImageFont
_TF = "/root/mpc-vst-plugins/tools/html_art/fonts/TitilliumWeb-Bold.ttf"
if not os.path.exists(_TF): _TF = os.path.join(os.path.dirname(ROOT), "mpc-vst-plugins/tools/html_art/fonts/TitilliumWeb-Bold.ttf")
DESC_PX = 28
_font = ImageFont.truetype(_TF, DESC_PX)
EDIT_W, EDIT_N = 368, 4
def wrap(text, width):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if _font.getlength(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = word
    if cur: lines.append(cur)
    return lines
missing, toolong = [], []
def desc_of(x):
    nm = x["name"]
    if x.get("desc"): return x["desc"]
    if nm in DESC: return DESC[nm]
    base = nm.split(" (old")[0].split(" (3.x)")[0]
    if base.startswith("CabIR"): base = "CabIR"
    if base in DESC: return DESC[base]
    if not x["hidden"]: missing.append(nm)
    return ""
w("/* descriptions, wrapped for the PEDAL page's screen (3.0: up to 3 lines of 25 px) */")
w("static const char *const FXD[FX_COUNT][4] = {")
w('  {"Empty pedal: pick an effect", "with the arrows or the selector.", "", ""},')
for x in allfx:
    d = desc_of(x)
    b = wrap(d, EDIT_W)
    if len(b) > EDIT_N or any(_font.getlength(l) > EDIT_W for l in b): toolong.append((x["name"], d, b))
    b = (b + ["", "", "", ""])[:4]
    w("  {" + ", ".join(cname(t) for t in b) + "},")
w("};")
if missing: sys.exit("no description for: " + ", ".join(missing))
if toolong: sys.exit("description too long:\n" + "\n".join("  %s: %s -> %s" % t for t in toolong))

# patch bit map
js = open(os.path.join(ROOT, "data/ref/patch_bits.js")).read()
js = js[js.index("["):js.rindex("]") + 1].replace("0x", "0x")
js = re.sub(r"0x([0-9a-fA-F]+)", lambda m: str(int(m.group(1), 16)), js)
js = js.replace('"NZ"', "999")
js = re.sub(r",\s*\]", "]", js)
bits = json.loads(js)
flat = []
index = []
for s in range(6):
    for k in range(11):
        index.append(len(flat))
        for b in bits[s][k]:
            flat.append(b)
        flat.append([-1, 0, 0])
w("/* Patch Editor bit map: 6 slots x 11 fields (0 on, 1 effect id, 2..10 knobs). Each field is a list of")
w(" * {byte, mask, shift} terminated by byte -1; shift 999 marks a write-only flag bit. */")
w("typedef struct { int16_t byte; uint8_t mask; int16_t shift; } pbit_t;")
w("/* 3.4: the screen titles are 128 x 67 dot pictures, 256 x 134 px; a filmstrip may not pass 12288 px, so they come")
w(" * in groups of TITLE_PER (frame 0 = the empty pedal, frame i = browsable effect i) */")
w("#define TITLE_H 134")
w("#define TITLE_PER %d" % (12288 // 134))
w("static const pbit_t PBITS[] = {" + ",".join("{%d,%d,%d}" % tuple(b) for b in flat) + "};")
w("static const uint16_t PBIT_AT[66] = {" + ",".join(str(i) for i in index) + "};")
w("static const uint8_t PATCH_NAME_IDX[10] = {132,134,135,136,137,138,139,140,142,143};")

open(os.path.join(ROOT, "src/fx_table.h"), "w").write("\n".join(out) + "\n")
print("effects: %d visible, %d total (%d own models)" % (len(vis), len(allfx), sum(1 for x in vis if x["group"] == "rb")), file=sys.stderr)
from collections import Counter
print(Counter(x["fam"] for x in vis), file=sys.stderr)
# roles report for review
if "-v" in sys.argv:
    for x in vis:
        print("%-10s %-8s %-12s %s" % (x["fam"], x["flav"], x["name"], " ".join("%s=%s" % (p[0], p[1]) for p in x["params"])))

# the browse list for the skin generator: effect index 1..FX_VISIBLE-1 in order, with the community covers
import json as _json
os.makedirs(os.path.join(ROOT, "vst", "build"), exist_ok=True)
_json.dump([dict(name=x["name"], id=x["id"], fam=x["fam"], hidden=x["hidden"], params=[dict(name=p[0], role=p[1], max=p[2], default=p[3], fmt=FMTS[p[5]], lo=p[6]) for p in x["params"]])
            for x in allfx], open(os.path.join(ROOT, "vst", "build", "fxall.json"), "w"))   # 4.0: for gen_factory
_json.dump([dict(index=i + 1, name=x["name"], fam=x.get("pic_fam", x["fam"]), flav=x["flav"], cat=x["cat"], group=x["group"], cover=x["cover"],
                 params=[p[0] for p in x["params"]]) for i, x in enumerate(vis)],
           open(os.path.join(ROOT, "vst", "build", "browse.json"), "w"))
