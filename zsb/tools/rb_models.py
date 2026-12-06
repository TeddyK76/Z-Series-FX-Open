"""rb_models.py -- Z Stomp's own 60 models (2.3): black metal, British / Class-A / American amp voicings, boutique-style
pedals, ambient / shoegaze / dream reverbs and a few everyday pedals. Original names; no maker's names or marks.

Each model reuses a stock model's knob layout (BASE) and DSP kernel family, and adds a VOICE: up to 8 numbers the
kernel reads in place of its built-in constants (0 = keep the kernel's own value). Meanings by family:
  DRIVE  [max gain dB, input high-pass Hz, pre low-pass Hz, asymmetry+1, mid EQ Hz, mid EQ dB, clean-low blend+1, clipper,
          level trim dB, top-end low-pass Hz]
         clipper: 1 boost, 2 diode overdrive, 3 hard distortion, 4 fuzz, 5 metal, 6 rectified octave fuzz,
                  7 starved / gated fuzz, 8 buzzsaw (pre-emphasised hard clip), 9 two-stage (muff-style),
                  10 germanium (lopsided), 11 op-amp into silicon diodes,
                  (2.4) 12 tape, 13 silicon diodes to ground, 14 LEDs, 15 half-wave rectifier, 16 germanium diodes,
                  17 doom fuzz (two stages + octave), 18 triode (soft top, hard cutoff)
  GATE   [release ms, close speed x]
  AMP    [max gain dB, mid Hz, mid dB (with mid Hz), cab low-pass Hz, 2nd gain stage x, input high-pass Hz,
          cab resonance Hz, bright-cap dB, spring reverb mix, solid-state (1), supply sag, level trim dB]
  LOFI   [wow rate x, vinyl crackle, squash, low cut Hz, top cut Hz, tape drive x, flutter, hiss x, squash makeup dB,
          wow depth x]
  COMP   [threshold offset dB, ratio, attack ms, release ms, makeup offset dB, saturation drive]
  REVERB [size x, decay x, diffusion, modulation, brightness x, early reflections+1, shimmer+1, shimmer ratio]
  CHORUS [base delay ms, sweep ms, voices, feedback+1]
  DELAY  [brightness x, tape saturation, wow x]
  TREM   [1 = harmonic tremolo (lows and highs pulse against each other)]
"""
# name (<= 9 chars), base model, flavour override (None = the base's), knob defaults, voice
MODELS = [
    # ---- black metal
    ("Frostbite", "MetalWRLD", "DR_METAL", {"Gain": 86, "Tone": 72}, [66, 420, 9000, 1.05, 900, -7, 1, 8]),
    ("Chainsaw",  "Dist 1",    "DR_DIST",  {"Gain": 92, "Tone": 80}, [56, 150, 8500, 1.1, 1100, 9, 1, 3]),
    ("NecroFuzz", "FuzzSmile", "DR_FUZZ",  {"Gain": 80, "Tone": 66}, [60, 300, 6000, 1.5, 0, 0, 1, 7]),
    ("Blizzard",  "BG DRIVE",  "AM_HIGAIN", {"Gain": 78, "Trebl": 66, "Middl": 38, "Bass": 44, "Prese": 70}, [62, 900, -6, 7500, 1.5, 160, 140, 4]),
    ("Kvlt SS",   "BG DRIVE",  "AM_HIGAIN", {"Gain": 82, "Trebl": 62, "Middl": 46, "Bass": 40, "Prese": 64}, [60, 1000, -2, 8000, 2.0, 200, 120, 6]),
    ("CorpseGT",  "NoiseGate", None,       {"THRSH": 14}, [3, 60]),   # snaps shut between picked notes
    ("BlackHall", "Church",    "V_BIG",    {"DECAY": 70, "MIX": 42, "TONE": 34}, [1.9, 3.2, 0.7, 6, 0.55, 0, 0, 0]),
    ("WinterVrb", "Hall",      "V_HALL",   {"Decay": 18, "Mix": 40}, [1.3, 2.4, 0.66, 3, 1.35, 0, 0, 0]),
    # ---- British stacks
    ("Plexi 100", "MS 1959",   "AM_BRIT",  {"Gain": 62}, [44, 720, 0, 4800, 0, 90, 110, 2]),
    ("Brit 800",  "HW STACK",  "AM_BRIT",  {"Gain": 58, "Middl": 58}, [50, 780, 1, 4600, 3.0, 100, 110, 1]),
    ("Brit 900",  "BG DRIVE",  "AM_HIGAIN", {"Gain": 60}, [56, 750, -2, 4500, 4.0, 110, 105, 1]),
    ("BritSilvr", "MS 1959",   "AM_BRIT",  {"Gain": 66, "Trebl": 56}, [52, 900, 0, 5200, 3.5, 140, 115, 4]),
    ("Brit 18W",  "MS 1959",   "AM_BRIT",  {"Gain": 55}, [40, 1000, 0, 5800, 0, 80, 140, 3]),
    ("Brit Box",  "Dist 1",    "DR_DIST",  {"Gain": 62, "Tone": 58}, [46, 200, 7500, 1.2, 800, 5, 1, 3]),
    # ---- Class-A chime
    ("Chime 30",  "VX COMBO",  "AM_VOX",   {"Gain": 38, "Trebl": 60}, [38, 1200, 0, 5600, 0, 80, 130, 5]),
    ("Chime 15",  "VX COMBO",  "AM_VOX",   {"Gain": 42, "Trebl": 46}, [34, 1000, -1, 4800, 0, 80, 130, 0]),
    ("Chime Hot", "VX COMBO",  "AM_VOX",   {"Gain": 62}, [44, 1150, 0, 5400, 1.8, 90, 130, 4]),
    ("RangeBst",  "Booster",   "DR_BOOST", {"Gain": 70, "Tone": 70}, [36, 1200, 9000, 1.3, 3000, 4, 1, 10]),
    # ---- American combos
    ("Tweed Dlx", "FD COMBO",  "AM_FENDER", {"Gain": 52}, [40, 700, 0, 4600, 0, 90, 120, 1]),
    ("Tweed 410", "FD COMBO",  "AM_FENDER", {"Gain": 46, "Bass": 56}, [38, 600, 0, 5000, 0, 70, 150, 2]),
    ("TwinClean", "FD COMBO",  "AM_FENDER", {"Gain": 18, "Trebl": 58}, [26, 450, -6, 6200, 0, 70, 120, 3]),
    ("Brown 6G",  "FD COMBO",  "AM_FENDER", {"Gain": 36}, [32, 550, -2, 5200, 0, 80, 125, 2]),
    ("Small Blu", "FD COMBO",  "AM_FENDER", {"Gain": 40}, [36, 500, -1, 5400, 0, 90, 130, 2]),
    ("TinyTweed", "FD COMBO",  "AM_FENDER", {"Gain": 58}, [42, 800, 1, 4200, 0, 120, 160, 0]),
    # ---- boutique-style pedals
    ("GoldHorse", "T Scream",  "DR_OD",    {"Gain": 45, "Tone": 55}, [34, 160, 9000, 1.02, 1000, 3, 1.9, 2]),
    ("ClearDrv",  "T Scream",  "DR_OD",    {"Gain": 40, "Tone": 52}, [30, 150, 9000, 1.02, 0, 0, 1.4, 2]),
    ("BritBlues", "OverDrive", "DR_OD",    {"Gain": 50}, [30, 120, 7500, 1.05, 0, 0, 1.2, 1]),
    ("Rodent",    "Dist 1",    "DR_DIST",  {"Gain": 66, "Tone": 40}, [60, 60, 5000, 1.001, 0, 0, 1, 11]),
    ("Tundra",    "GreatMuff", "DR_FUZZ",  {"Gain": 72, "Tone": 45}, [50, 40, 4000, 1.02, 1000, -7, 1, 9]),
    ("BentTone",  "FuzzSmile", "DR_FUZZ",  {"Gain": 70}, [54, 120, 5000, 1.7, 900, 2, 1, 10]),
    ("OctoFuzz",  "FuzzSmile", "DR_FUZZ",  {"Gain": 75, "Tone": 62}, [48, 200, 6000, 1.2, 0, 0, 1, 6]),
    ("Starved",   "FuzzSmile", "DR_FUZZ",  {"Gain": 85}, [58, 80, 5000, 1.9, 0, 0, 1, 7]),
    ("FeatherOD", "T Scream",  "DR_OD",    {"Gain": 50}, [36, 400, 8500, 1.15, 900, 1, 1.5, 2]),
    ("OC Drive",  "Dist 1",    "DR_DIST",  {"Gain": 50}, [42, 120, 8000, 1.25, 0, 0, 1, 2]),
    ("Blue Drv",  "OverDrive", "DR_OD",    {"Gain": 48}, [40, 100, 7000, 1.05, 0, 0, 1, 1]),
    ("OrangeDS",  "Dist 1",    "DR_DIST",  {"Gain": 60}, [52, 90, 7000, 1.001, 500, -6, 1, 3]),
    ("Super OD",  "T Scream",  "DR_OD",    {"Gain": 55}, [40, 720, 6500, 1.45, 720, 2, 1.8, 2]),
    ("808 Drive", "T Scream",  "DR_OD",    {"Gain": 50}, [40, 720, 6000, 1.001, 720, 3, 2.0, 2]),
    ("RoyalTone", "OverDrive", "DR_OD",    {"Gain": 46}, [34, 250, 8500, 1.1, 0, 0, 1.3, 2]),
    ("MorningDw", "OverDrive", "DR_OD",    {"Gain": 42, "Tone": 60}, [34, 150, 9000, 1.05, 2500, 2, 1.2, 2]),
    ("PeakBrit",  "Dist 1",    "DR_DIST",  {"Gain": 64}, [52, 140, 7500, 1.2, 750, 4, 1, 3]),
    ("EP Boost",  "Booster",   "DR_BOOST", {"Gain": 55, "Tone": 58}, [22, 30, 12000, 1.15, 3500, 2.5, 1, 1]),
    ("SkyHall",   "Hall",      "V_HALL",   {"Decay": 20, "Mix": 42}, [1.4, 2.2, 0.7, 9, 1.15, 0, 0, 0]),
    ("CapstanEc", "TapeEcho",  "D_TAPE",   {"Mix": 45}, [0.9, 1.8, 2.0]),
    ("MemoryMan", "AnalogDly", "D_ANALOG", {"F.B": 40, "Mix": 45}, [0.7, 1.4, 1.5]),
    ("ScriptPha", "Phaser",    None,       {"Rate": 18, "Color": 0}, []),
    ("LittleCln", "Chorus",    None,       {"Depth": 70, "Rate": 14}, [12, 9, 1, 0]),
    ("Julie Cho", "Chorus",    None,       {"Depth": 55, "Rate": 18, "Mix": 60}, [6, 6, 1, 1.2]),
    ("StudioCmp", "Comp",      None,       {"Sense": 5, "Tone": 7}, []),
    # ---- ambient, shoegaze, dream reverbs, everyday extras
    ("DreamHall", "ShimmerRv", "V_SHIMMER", {"DECAY": 85, "MIX": 50}, [1.6, 3.0, 0.7, 14, 0.9, 0, 1.45, 1.5]),
    ("UnderShim", "ShimmerRv", "V_SHIMMER", {"DECAY": 80, "MIX": 45}, [1.5, 2.8, 0.7, 10, 0.7, 0, 1.4, 0.5]),
    ("CloudPlt",  "Plate",     "V_PLATE",  {"Decay": 75, "Mix": 48}, [1.0, 2.4, 0.78, 14, 1.0, 0, 0, 0]),
    ("SwirlVerb", "ModReverb", "V_MOD",    {"Depth": 70, "Decay": 22, "Mix": 50}, [1.3, 2.2, 0.7, 40, 0.9, 0, 0, 0]),
    ("Cathedral", "Church",    "V_BIG",    {"DECAY": 80, "MIX": 50}, [2.4, 3.6, 0.72, 10, 0.75, 0, 0, 0]),
    ("Snowfall",  "Plate",     "V_PLATE",  {"Decay": 60, "Mix": 40}, [0.8, 1.8, 0.75, 6, 1.45, 0, 0, 0]),
    ("WallMuff",  "GreatMuff", "DR_FUZZ",  {"Gain": 90, "Tone": 35}, [56, 35, 3200, 1.02, 900, -10, 1, 9]),
    ("TapeDream", "TapeEcho",  "D_TAPE",   {"Mix": 50, "F.B": 55}, [0.45, 2.2, 3.0]),
    ("HazeCho",   "Ensemble",  None,       {"Depth": 70, "Rate": 10, "Mix": 65}, [18, 9, 3, 0]),
    ("RevDream",  "ReverseDL", None,       {"F.B": 45, "Bal": 60}, [0.6, 0, 0]),
    ("HarmTrem",  "Tremolo",   None,       {"Depth": 75, "Rate": 30, "Level": 100, "Wave": 14}, [1]),   # 3.6.3: unity level, a triangle wave
    # ---- 2.4: lo-fi, vinyl and tape
    ("VinylDust", "GenLoss",   None,       {"Wow": 25, "Tone": 72, "Hiss": 6, "Mix": 100}, [0.55, 0.5, 0.12, 40, 14000, 1.2, 0.05, 0.4, 0, 0.25]),   # 3.6.3: a modern record
    ("Cassette",  "GenLoss",   None,       {"Wow": 40, "Tone": 42, "Hiss": 30, "Mix": 100}, [1.5, 0, 0.6, 50, 9500, 2.0, 0.6, 1.2, 0, 0.8]),
    ("WarbleBox", "GenLoss",   None,       {"Wow": 80, "Tone": 62, "Hiss": 4, "Mix": 100}, [0.7, 0, 0, 0, 0, 1.2, 0.2, 0.3, 0, 2.0]),
    ("Dictaphon", "GenLoss",   None,       {"Wow": 35, "Tone": 35, "Hiss": 40, "Mix": 100}, [2.2, 0, 0.85, 420, 3300, 3.0, 0.9, 1.5, 0, 0.7]),
    ("AM Radio",  "BitCrush",  None,       {"Bit": 12, "SMPL": 0, "Bal": 100, "Tone": 5}, [0, 0.3, 0.5, 420, 3800, 2.2, 0, 0.25, 0, 0]),   # 3.6.3: clean band-limited radio, valve warmth, faint static
    ("Sampler12", "BitCrush",  None,       {"Bit": 8, "SMPL": 1, "Bal": 100, "Tone": 9}, [0, 0, 0.3, 35, 12000, 0, 0, 0, 0, 0]),
    ("SquashCmp", "M Comp",    None,       {"THRSH": 40, "Ratio": 7}, [-8, 20, 0.5, 80, 6, 1.6]),
    # ---- 2.4: tape and diode drives
    ("TapeSat",   "OverDrive", "DR_OD",    {"Gain": 50, "Tone": 55}, [24, 30, 12000, 1.02, 100, 3, 1, 12, 0, 9000]),
    ("TapeCrush", "OverDrive", "DR_OD",    {"Gain": 70, "Tone": 50}, [36, 40, 10000, 1.05, 110, 4, 1, 12, -1, 7000]),
    ("DiodeClip", "Dist 1",    "DR_DIST",  {"Gain": 60}, [44, 80, 7000, 1.001, 0, 0, 1, 13, 0, 0]),
    ("GermDiode", "OverDrive", "DR_OD",    {"Gain": 55}, [34, 70, 6500, 1.15, 0, 0, 1, 16, 0, 0]),
    ("LED Drive", "Dist 1",    "DR_DIST",  {"Gain": 58}, [42, 90, 8000, 1.001, 900, 2, 1, 14, 0, 0]),
    ("HalfWave",  "FuzzSmile", "DR_FUZZ",  {"Gain": 65}, [46, 80, 6000, 1.001, 0, 0, 1, 15, 2, 0]),
    # ---- 2.4: ambient delays and reverbs
    ("CassEcho",  "TapeEcho",  "D_TAPE",   {"Mix": 45, "F.B": 50}, [0.5, 2.6, 2.5]),
    ("DustDelay", "LO-FI Dly", None,       {"VINYL": 8, "MIX": 45}, [0.7, 1.6, 1.5]),
    ("DriftDly",  "ModDelay2", None,       {"Time": 700, "F.B": 55, "Depth": 65, "Rate": 8}, [0.6, 1.3, 0]),
    ("BloomDly",  "SlwAtkDly", None,       {"F.B": 65, "MIX": 55}, [0.75, 1.2, 0]),
    ("LofiPlate", "LOFI Rev",  None,       {"DECAY": 60, "FxLVL": 50}, [0.7, 1.6, 0.75, 6, 0.6, 0, 0, 0]),
    ("Nebula",    "ModReverb", "V_MOD",    {"Decay": 26, "Mix": 50, "Depth": 60}, [2.2, 3.4, 0.72, 30, 0.8, 0, 0, 0]),
    ("FogVerb",   "Hall",      "V_HALL",   {"Decay": 24, "Mix": 48}, [1.8, 3.0, 0.75, 8, 0.35, 0, 0, 0]),
    ("GlowShim",  "ShimmerRv", "V_SHIMMER", {"DECAY": 80, "MIX": 45}, [1.4, 2.6, 0.7, 12, 0.8, 0, 1.6, 2.0]),
    ("SpringBox", "Spring",    "V_SPRING", {"Decay": 20, "Mix": 40}, [0.6, 1.9, 0, 2, 0.75, 0, 0, 0]),
    # ---- 2.4: the family's own units, as pedals
    ("Beheader",  "OverDrive", "DR_OD",    {"Gain": 55, "Tone": 55}, [40, 40, 14000, 1.2, 1000, 1.5, 1, 18, 0, 11000]),
    ("Noir Sunn", "GreatMuff", "DR_FUZZ",  {"Gain": 80, "Tone": 40}, [58, 50, 3800, 1.02, 800, -6, 1, 17, 0, 6000]),
    ("Solid Sun", "BG DRIVE",  "AM_HIGAIN", {"Gain": 70, "Middl": 46, "Prese": 56}, [62, 650, -3, 5200, 5.0, 110, 95, 2, 0, 0, 0.3, 0]),
    # ---- 2.4: amps as pedals
    ("Solo 100",  "BG DRIVE",  "AM_HIGAIN", {"Gain": 65}, [60, 700, -1, 5000, 4.5, 120, 105, 3, 0, 0, 0.2, 0]),
    ("SoloCrnch", "MS 1959",   "AM_BRIT",  {"Gain": 55}, [46, 750, 1, 5200, 2.0, 100, 110, 4, 0, 0, 0.2, 0]),
    ("Euro Lead", "BG DRIVE",  "AM_HIGAIN", {"Gain": 68, "Middl": 44}, [64, 900, -5, 5400, 6.0, 190, 105, 2, 0, 0, 0.1, 0]),
    ("TwinVerb",  "FD COMBO",  "AM_FENDER", {"Gain": 22, "Trebl": 56, "Middl": 40}, [22, 450, -7, 6500, 0, 70, 120, 4, 0.35, 0, 0.1, 0]),
    ("Colossus",  "MS 1959",   "AM_BRIT",  {"Gain": 60, "Bass": 62}, [48, 500, -6, 5600, 2.5, 50, 80, 3, 0, 1, 0, -1]),
    ("CalLead",   "BG DRIVE",  "AM_HIGAIN", {"Gain": 66}, [62, 750, -6, 4800, 5.5, 140, 100, 3, 0, 0, 0.15, 0]),
    ("Rectify",   "BG DRIVE",  "AM_HIGAIN", {"Gain": 70, "Bass": 58}, [64, 600, -4, 4400, 5.0, 75, 85, 1, 0, 0, 0.5, 0]),
    ("CalRhythm", "BG DRIVE",  "AM_HIGAIN", {"Gain": 50}, [52, 800, 2, 5000, 3.0, 110, 100, 2, 0, 0, 0.1, 0]),
    ("BritJTM",   "MS 1959",   "AM_BRIT",  {"Gain": 55}, [38, 650, 1, 4600, 0, 70, 120, 1, 0, 0, 0.45, 0]),
    ("BritMajor", "MS 1959",   "AM_BRIT",  {"Gain": 60, "Bass": 60}, [42, 750, 2, 5000, 1.5, 60, 95, 3, 0, 0, 0.05, 0]),
    ("Brit 2000", "BG DRIVE",  "AM_BRIT",  {"Gain": 62}, [56, 800, 0, 4800, 4.0, 100, 110, 2, 0, 0, 0.15, 0]),
    ("ChimeNorm", "VX COMBO",  "AM_VOX",   {"Gain": 45, "Trebl": 40}, [32, 900, -1, 4500, 0, 60, 130, 0.001, 0, 0, 0.3, 0]),
    ("Chime 4",   "VX COMBO",  "AM_VOX",   {"Gain": 55}, [36, 1000, 1, 4200, 0, 120, 160, 2, 0, 0, 0.4, 0]),
    ("Citrus120", "MS 1959",   "AM_BRIT",  {"Gain": 65, "Middl": 58}, [50, 500, 3, 4400, 2.5, 50, 85, 0.001, 0, 0, 0.25, 0]),
    ("Verdant",   "MS 1959",   "AM_BRIT",  {"Gain": 70, "Bass": 60}, [48, 550, 2, 4600, 1.8, 45, 75, 1, 0, 0, 0.35, 0]),
]
ID_BASE = 0x7E000000   # 2.3..3.5 ids (still read: the engine maps them to model_id)
def model_id(k):
    """3.6: own model k's id, inside the bits a .syx patch's effect-id field keeps (mask 0x407E071F) and clear of every
    stock id (none has 0x407E....), so a saved patch with own models loads back as the same models"""
    assert 0 <= k < 256
    return 0x407E0000 | (k & 0x1F) | ((k >> 5) << 8)
