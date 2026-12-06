"""modules40.py -- Z-Stomp / Z-Rack 4.0 modules: studio channel strips and preamps, bus glue and dynamics, dusty tapes,
retro sampler colour, original clones of classic studio software and pedals (scream, retro transformer, a reverb
rack with 100 impulse responses, the user's Tetrachrome and Terrarium units), modern and classic synth filters,
remakes of the family's own pedals and amps with more knobs, and the ARTIST series.

Every module here has its own knob layout (unlike rb_models.py, which borrows a stock model's knobs). A knob is
  (label, role, max, default, fmt, lo, hi, opts)
fmt says how the raw 0..max value maps to the physical value (the kernels and the screen text share the mapping):
  int   the raw number            opts  a list of choices ("A|B|C"; numeric labels are read as numbers, 4.8k = 4800)
  dbc   centred dB, +-lo          hz    log lo..hi Hz           ms   log lo..hi ms
  pct   0..100 %                  db    lo..hi dB (linear)      ratio lo..hi ":1"
  x     lo..hi (one decimal)      lvl   output level (100 = unity, shown in dB)
  ir    0 = the built-in voicing, n = IR n of the IR folder
Names are original; descriptions may name the gear or the artists that inspired a module (descriptions only).
"""

def K(label, role, mx=100, df=50, fmt="int", lo=0.0, hi=0.0, opts=None):
    return (label, role, mx, df, fmt, float(lo), float(hi), opts)
def dbc(label, role, rng=15.0, df=0.0, steps=30): return K(label, role, steps, int(round(steps / 2 + df / rng * steps / 2)), "dbc", rng)
def hz(label, role, lo, hi, df_hz):
    import math
    return K(label, role, 100, int(round(100 * math.log(df_hz / lo) / math.log(hi / lo))), "hz", lo, hi)
def ms(label, role, lo, hi, df_ms):
    import math
    return K(label, role, 100, int(round(100 * math.log(df_ms / lo) / math.log(hi / lo))), "ms", lo, hi)
def pct(label, role, df=50): return K(label, role, 100, df, "pct")
def opt(label, role, choices, df=0):
    c = choices.split("|")
    return K(label, role, len(c) - 1, df, "opts", opts="|".join(c))
def lvl(label="Level", df=100): return K(label, "LEVEL", 150, df, "lvl")
def irk(label="Cab", df=0): return K(label, "IRSEL", 100, df, "ir")
def irv(label="CabVl", df=0.0): return dbc(label, "IRVOL", 12.0, df, 24)

MODS = []
def M(name, fam, flav, cat, knobs, voice=(), desc="", art=None, artist=False):
    assert len(name) <= 9, name
    assert 1 <= len(knobs) <= 9, name
    MODS.append(dict(name=name, fam=fam, flav=flav, cat=cat, knobs=list(knobs), voice=list(voice), desc=desc, art=art or fam.lower(), artist=artist))

# =============================================================================================== STUDIO: channel strips
# STRIP voice: [0 sat type (1 transformer, 2 VCA/IC, 3 discrete op-amp, 4 tube, 5 class-A FET), 1 max drive dB,
#               2 LMF Q, 3 HMF Q, 4 comp type (0 none, 1 VCA, 2 opto), 5 output trim dB, 6 transformer low thickness dB,
#               7 proportional Q (1 = narrower as the band is pushed), 8 hiss floor dB (0 = none), 9 HS bell (1)]
LF73 = "35|60|110|220"; MF73 = "360|700|1.6k|3.2k|4.8k|7.2k"
M("Desk 73", "STRIP", "ST_CHAN", "STUDIO", [
    K("Drive", "SAT", 100, 30, "pct"), opt("HPF", "HPF", "Off|50|80|160|300", 0),
    dbc("Low", "EQLO", 16), opt("LoFrq", "FLO", LF73, 1), dbc("Mid", "EQLM", 18), opt("MidFq", "FLM", MF73, 3),
    dbc("High", "EQHI", 16), opt("HiFrq", "FHI", "12k|10k|8k|6k", 0), lvl("Out")],
    [1, 30, 0.7, 0, 0, 0, 1.2, 0, 0, 0],
    "Class-A transformer channel after the 1073: thick lows, a forward mid band and that silky shelf", "console")
M("Desk 84", "STRIP", "ST_CHAN", "STUDIO", [
    K("Drive", "SAT", 100, 30, "pct"), opt("HPF", "HPF", "Off|45|70|160|360", 0),
    dbc("Low", "EQLO", 16), opt("LoFrq", "FLO", "35|60|110|220", 1), dbc("Mid", "EQLM", 18), opt("MidFq", "FLM", "360|700|1.6k|3.2k|4.8k|7.2k", 2),
    opt("MidQ", "QLM", "Low|High", 0), dbc("High", "EQHI", 16), lvl("Out")],
    [1, 30, 0.7, 0, 0, 0, 1.0, 0, 0, 0],
    "The 1084's sweeter cousin: hi-Q mid switch for surgical boosts, same fat iron on the way out", "console")
M("Console E", "STRIP", "ST_CHAN", "STUDIO", [
    hz("HPF", "HPF", 16, 350, 16), dbc("Low", "EQLO", 15), dbc("LoMid", "EQLM", 15), hz("LMFrq", "FLM", 200, 2500, 600),
    dbc("HiMid", "EQHM", 15), hz("HMFrq", "FHM", 600, 7000, 3000), dbc("High", "EQHI", 15), K("Comp", "CTHR", 100, 0, "pct"), lvl("Out")],
    [2, 18, 1.2, 1.4, 1, 0, 0, 1, 0, 0],
    "The SSL E-series channel: punchy proportional-Q EQ, clean VCA path and a one-knob channel compressor", "console")
M("Console G", "STRIP", "ST_CHAN", "STUDIO", [
    hz("HPF", "HPF", 16, 350, 16), dbc("Low", "EQLO", 15), dbc("LoMid", "EQLM", 15), hz("LMFrq", "FLM", 200, 2500, 500),
    dbc("HiMid", "EQHM", 15), hz("HMFrq", "FHM", 600, 7000, 2500), dbc("High", "EQHI", 15), K("Comp", "CTHR", 100, 0, "pct"), lvl("Out")],
    [2, 18, 0.9, 1.0, 1, 0, 0, 0, 0, 0],
    "The G-series channel: gentler, broader curves than the E for mixes that glue instead of bite", "console")
M("Punch 550", "STRIP", "ST_CHAN", "STUDIO", [
    K("Drive", "SAT", 100, 25, "pct"), dbc("Low", "EQLO", 12), opt("LoFrq", "FLO", "50|100|200|300|400", 1),
    dbc("Mid", "EQLM", 12), opt("MidFq", "FLM", "400|800|1.5k|3k|5k", 2), dbc("High", "EQHI", 12),
    opt("HiFrq", "FHI", "5k|7k|10k|12.5k|15k", 2), opt("Shape", "HSB", "Shelf|Bell", 0), lvl("Out")],
    [3, 26, 1.0, 0, 0, 0, 0.5, 1, 0, 0],
    "Discrete op-amp punch after the 312 pre and 550 EQ: snappy transients, forward kick and snare", "rack")
M("Tube 610", "STRIP", "ST_CHAN", "STUDIO", [
    K("Gain", "SAT", 100, 40, "pct"), dbc("Low", "EQLO", 9), opt("LoFrq", "FLO", "70|100|200", 1),
    dbc("High", "EQHI", 9), opt("HiFrq", "FHI", "4.5k|7k|10k", 1), hz("HPF", "HPF", 20, 250, 20), lvl("Level")],
    [4, 34, 0.7, 0, 0, 0, 0.8, 0, -84, 0],
    "The 610 tube console channel: round, glowing second-harmonic gain with simple broad shelves", "tube")
M("Prog EQ1A", "STRIP", "ST_PULTEC", "STUDIO", [
    K("LoBst", "EQLO", 100, 0, "pct"), K("LoAtt", "ATTLO", 100, 0, "pct"), opt("LoFrq", "FLO", "20|30|60|100", 2),
    K("HiBst", "EQHI", 100, 0, "pct"), K("BandW", "QHI", 100, 50, "pct"), opt("HiFrq", "FHI", "3k|4k|5k|8k|10k|12k|16k", 4),
    K("HiAtt", "ATTHI", 100, 0, "pct"), opt("AttFq", "FAT", "5k|10k|20k", 1), lvl("Out")],
    [4, 12, 0.7, 0, 0, 0, 0.6, 0, 0, 0],
    "Passive program EQ after the EQP-1A: boost and cut the same low band for a tight, huge bottom", "tube")
M("Air Band", "STRIP", "ST_AIR", "STUDIO", [
    dbc("Sub", "EQLO", 10), dbc("40Hz", "EQLM", 10), dbc("160", "EQHM", 10), dbc("650", "EQHI", 10),
    dbc("2.5k", "ATTLO", 10), K("Air", "ATTHI", 100, 0, "pct"), opt("AirFq", "FHI", "2.5k|5k|10k|20k|40k", 3), lvl("Out")],
    [2, 6, 0.6, 0.6, 0, 0, 0, 0, 0, 0],
    "Open, breathy top end after the Maag EQ4: an air band that lifts vocals and cymbals without harshness", "rack")
M("Pure 737", "STRIP", "ST_CHAN", "STUDIO", [
    K("Gain", "SAT", 100, 35, "pct"), K("Comp", "CTHR", 100, 30, "pct"), opt("Speed", "CATK", "Slow|Fast", 0),
    dbc("Bass", "EQLO", 12), dbc("Mid", "EQLM", 12), hz("MidFq", "FLM", 200, 6000, 1500), dbc("Treb", "EQHI", 12), hz("HPF", "HPF", 20, 250, 20), lvl("Out")],
    [4, 30, 0.8, 0, 2, 0, 0.3, 0, 0, 0],
    "All-tube vocal channel after the 737: preamp, opto compressor and sweet EQ for the up-front, expensive vocal", "tube")
M("V76 Pre", "STRIP", "ST_PRE", "STUDIO", [
    K("Gain", "SAT", 100, 50, "pct"), opt("LoCut", "HPF", "Off|40|80|120", 0), opt("Treb", "FHI", "Flat|Lift", 0), lvl("Out")],
    [4, 44, 0, 0, 0, -2, 1.5, 0, -80, 0],
    "German broadcast tube preamp after the V76: huge gain, dense lows, gorgeous when pushed into grit", "tube")
M("Pre 1272", "STRIP", "ST_PRE", "STUDIO", [
    K("Gain", "SAT", 100, 50, "pct"), opt("LoCut", "HPF", "Off|50|80|160|300", 0), opt("Treb", "FHI", "Flat|Lift", 0), lvl("Out")],
    [1, 40, 0, 0, 0, -2, 1.8, 0, 0, 0],
    "Class-A transformer preamp after the 1272: drive it for thick, saturated guitars, bass and drum busses", "console")
M("Pre 312", "STRIP", "ST_PRE", "STUDIO", [
    K("Gain", "SAT", 100, 45, "pct"), opt("LoCut", "HPF", "Off|50|80|160|300", 0), opt("Treb", "FHI", "Flat|Lift", 1), lvl("Out")],
    [3, 40, 0, 0, 0, -1, 0.6, 0, 0, 0],
    "Discrete op-amp preamp after the 312: aggressive mids and fast transients, perfect on snare and DI bass", "rack")
M("Aural Ex", "STRIP", "ST_EXCITE", "STUDIO", [
    K("Drive", "SAT", 100, 40, "pct"), hz("Tune", "FHI", 700, 8000, 3000), K("Harmn", "AMT", 100, 30, "pct"),
    K("Bottm", "EQLO", 100, 0, "pct"), K("Mix", "MIX", 100, 30, "pct"), lvl("Out")],
    [2, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    "Psychoacoustic exciter after the Aphex: adds synthesized upper harmonics and big bottom for presence that cuts", "rack")
M("Sonic Max", "STRIP", "ST_BBE", "STUDIO", [
    K("LoCnt", "EQLO", 100, 40, "pct"), K("Procs", "EQHI", 100, 40, "pct"), lvl("Out")],
    [2, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    "Phase-aligning maximizer after the BBE 482: tightens lows and puts the highs back in step for clarity", "rack")
M("M/S Width", "DYN", "DY_MS", "STUDIO", [
    K("Width", "WIDTH", 200, 100, "pct"), dbc("Mid", "EQLM", 12), dbc("Side", "EQHM", 12), hz("SideHP", "HPF", 20, 600, 120),
    K("SideAir", "EQHI", 100, 0, "pct"), hz("MonoBs", "FLO", 20, 300, 20), lvl("Out")],
    [], "Mid-side matrix: widen the sides, keep the bass mono and add air only where the stereo lives", "rack")

# =============================================================================================== STUDIO: dynamics / glue
# DYN voice: [0 character drive, 1 extra]
M("FET 76", "DYN", "DY_FET", "STUDIO", [
    K("Input", "CTHR", 100, 40, "pct"), dbc("Output", "CMAKE", 18, 0, 36), opt("Attck", "CATK", "1|2|3|4|5|6|7", 3), opt("Relse", "CREL", "1|2|3|4|5|6|7", 4),
    opt("Ratio", "CRAT", "4|8|12|20|All", 0), K("Mix", "MIX", 100, 100, "pct")],
    [1.0], "Class-A FET limiter after the 1176: lightning attack, the all-buttons-in smash and that bright aggression", "rack")
M("Opto 2A", "DYN", "DY_OPTO", "STUDIO", [
    K("PeakR", "CTHR", 100, 40, "pct"), dbc("Gain", "CMAKE", 20, 0, 40), opt("Mode", "CRAT", "Comp|Limit", 0),
    K("Emphs", "AMT", 100, 0, "pct"), K("Mix", "MIX", 100, 100, "pct")],
    [0.6], "Tube optical leveller after the LA-2A: slow, smooth levelling that makes vocals and bass sit", "tube")
M("Vari-Mu", "DYN", "DY_VARIMU", "STUDIO", [
    K("Input", "SAT", 100, 30, "pct"), K("Thresh", "CTHR", 100, 30, "pct"), opt("Time", "CREL", "1|2|3|4|5|6", 1),
    opt("Ratio", "CRAT", "Soft|Firm|Hard", 0), dbc("Output", "CMAKE", 15, 0, 30), K("Mix", "MIX", 100, 100, "pct")],
    [1.0], "Variable-mu tube compressor after the 670: the gentle, thick master-bus squeeze of classic records", "tube")
M("Glue 4K", "DYN", "DY_BUS", "STUDIO", [
    K("Thresh", "CTHR", 100, 40, "pct"), opt("Ratio", "CRAT", "2|4|10", 0), opt("Attck", "CATK", "0.1|0.3|1|3|10|30", 4),
    opt("Relse", "CREL", "0.1|0.3|0.6|1.2|Auto", 4), dbc("Makeup", "CMAKE", 15, 0, 30), opt("SC HPF", "HPF", "Off|60|90|150", 0), K("Mix", "MIX", 100, 100, "pct")],
    [0.2], "The console bus compressor that glues mixes: auto release, quick attack and that pumping cohesion", "console")
M("Bus 609", "DYN", "DY_609", "STUDIO", [
    K("Thresh", "CTHR", 100, 40, "pct"), opt("Ratio", "CRAT", "1.5|2|3|4|6", 1), opt("Recov", "CREL", "100|400|800|1500|A1|A2", 4),
    K("Limit", "LTHR", 100, 0, "pct"), dbc("Gain", "CMAKE", 15, 0, 30), K("Mix", "MIX", 100, 100, "pct")],
    [0.6], "Diode-bridge stereo compressor limiter after the 33609: dense, warm control for drums and the mix bus", "console")
M("Density", "DYN", "DY_DENSITY", "STUDIO", [
    K("Dense", "CTHR", 100, 50, "pct"), K("Weight", "EQLO", 100, 40, "pct"), K("Color", "SAT", 100, 40, "pct"),
    opt("Speed", "CATK", "Slow|Med|Fast", 1), K("Glue", "CRAT", 100, 50, "pct"), K("Mix", "MIX", 100, 60, "pct"), lvl("Out")],
    [1.0], "Thickening pedal: parallel saturation and slow compression make a part fuller, not louder", "pedal")
M("Trans Shp", "DYN", "DY_TRANS", "STUDIO", [
    dbc("Attck", "CATK", 15), dbc("Sustn", "CREL", 15), opt("Speed", "SPEED", "Fast|Med|Slow", 0), K("Clip", "SAT", 100, 0, "pct"), lvl("Out")],
    [], "Transient designer: push the attack forward or pull the room back, independent of level", "rack")
M("De-Esser", "DYN", "DY_DEESS", "STUDIO", [
    hz("Freq", "FHI", 2500, 12000, 6500), K("Range", "CTHR", 100, 40, "pct"), opt("Mode", "MODE", "Wide|Split", 1), lvl("Out")],
    [], "Sibilance tamer: a fast band compressor that only listens to the harsh S range", "rack")

# =============================================================================================== TAPE
# TAPE voice: [0 hiss dB at Hiss 50, 1 top end Hz at 15 ips, 2 head bump Hz at 15 ips, 3 saturation hardness,
#              4 wow Hz, 5 flutter Hz, 6 dropout scale, 7 crosstalk/azimuth, 8 low end loss Hz]
TK = lambda sp, spd: [K("Drive", "SAT", 100, 45, "pct"), dbc("Bias", "BIAS", 10), opt("Speed", "SPEED", sp, spd),
                      K("Wow", "WOW", 100, 10, "pct"), K("Fluttr", "FLUT", 100, 10, "pct"), K("Hiss", "HISS", 100, 15, "pct"),
                      K("Bump", "BUMP", 100, 50, "pct"), K("Age", "AGE", 100, 0, "pct"), lvl("Out")]
M("Reel 15", "TAPE", "TP_REEL", "LOFI", TK("7.5|15|30", 1), [-72, 18000, 70, 0.8, 0.5, 9, 0.2, 0.1, 25],
  "2-inch 24-track at 15 ips after the A800: fat head bump, soft compression on the transients, studio-clean hiss", "reel")
M("Reel 30", "TAPE", "TP_REEL", "LOFI", TK("15|30", 1), [-76, 22000, 45, 0.6, 0.4, 11, 0.1, 0.05, 20],
  "Half-inch mastering deck at 30 ips after the ATR-102: wide, open top with a tight low bump", "reel")
M("Tape 456", "TAPE", "TP_REEL", "LOFI", TK("7.5|15|30", 1), [-68, 16000, 80, 1.4, 0.6, 8, 0.3, 0.1, 30],
  "Hot-biased high-output tape pushed into the red: dense saturation and squash for drums and busses", "reel")
M("Porta 4", "TAPE", "TP_CASS", "LOFI", TK("1.875|3.75", 1), [-54, 11000, 110, 1.2, 0.8, 6, 0.6, 0.3, 50],
  "Four-track cassette portastudio: thick, crunchy, a little wobbly -- the bedroom demo sound", "cassette")
M("VHS HiFi", "TAPE", "TP_VHS", "LOFI", TK("SP|LP|EP", 0), [-58, 13000, 90, 1.0, 0.35, 12, 0.8, 0.4, 40],
  "Videotape audio: soft top, chorusy wow and the occasional tracking glitch", "vhs")
M("DustyReel", "TAPE", "TP_REEL", "LOFI", TK("3.75|7.5|15", 1), [-56, 9000, 90, 1.1, 0.9, 7, 1.5, 0.3, 60],
  "A worn quarter-inch reel found in a basement: dropouts, sagging pitch and faded highs", "reel")

# =============================================================================================== RETRO sampler colour
# RETRO voice: [0 bits default, 1 rate Hz default, 2 filter (0 none, 1 SSM 4-pole, 2 anti-alias, 3 8-bit mu-law),
#               3 drive, 4 noise floor dB, 5 jitter, 6 output trim dB]
RK = lambda bits, rate: [opt("Bits", "BITS", "4|6|8|10|12|14|16", bits), hz("Rate", "SRATE", 4000, 48000, rate),
                         K("Drive", "SAT", 100, 25, "pct"), hz("Filter", "LPF", 500, 20000, 20000), K("Age", "AGE", 100, 20, "pct"),
                         K("Mix", "MIX", 100, 100, "pct"), lvl("Out")]
M("SP Twelve", "RETRO", "RT_SAMP", "LOFI", RK(4, 26040), [12, 26040, 1, 0.6, -70, 0.2, 0],
  "12-bit drum sampler crunch after the SP-1200: 26 kHz aliasing, gritty transients, the boom-bap backbone", "sampler")
M("Sixty MPC", "RETRO", "RT_SAMP", "LOFI", RK(6, 40000), [16, 40000, 2, 0.4, -84, 0.05, 0],
  "The MPC60's warm converters: subtle 40 kHz grit and fat punch that defined the golden era", "sampler")
M("S9 Smplr", "RETRO", "RT_SAMP", "LOFI", RK(4, 32000), [12, 32000, 2, 0.3, -76, 0.1, 0],
  "12-bit rack sampler after the S950: soft, dusty resampling with its smooth anti-alias filter", "sampler")
M("Mirage 8", "RETRO", "RT_SAMP", "LOFI", RK(2, 30000), [8, 30000, 3, 0.5, -60, 0.3, 0],
  "8-bit companded keyboard sampler after the Mirage: gritty, noisy and alive", "sampler")
M("RetroMatc", "RETRO", "RT_MATIC", "LOFI", [
    opt("Style", "STYLE", "Dusty|Vinyl|Tape|Radio|Phone|Walkie|LoFi|8-Bit|Old PC|VHS|Ghost|Underwtr|TinCan|Fade|Crush|Wide", 0),
    K("Amount", "AMT", 100, 60, "pct"), K("Tone", "TONE", 100, 50, "pct"), K("Gain", "SAT", 100, 30, "pct"),
    K("Wet", "MIX", 100, 100, "pct"), lvl("Out")],
  [], "Sixteen ready-made vintage treatments in one knob, after Audiomatic's Retro Transformer", "retro")
M("Gramo", "RETRO", "RT_MATIC", "LOFI", [
    opt("Style", "STYLE", "78rpm|Horn|Wax|Shellac", 0), K("Amount", "AMT", 100, 70, "pct"), K("Tone", "TONE", 100, 40, "pct"),
    K("Gain", "SAT", 100, 20, "pct"), K("Wet", "MIX", 100, 100, "pct"), lvl("Out")],
  [16], "Wind-up gramophone: horn resonance, shellac crackle and a narrow, nasal band", "gramophone")

# =============================================================================================== SCREAM / clones
M("Shriek 4", "SCREAM", "SC_MULTI", "DRIVE", [
    opt("Type", "STYLE", "Overdrv|Distort|Fuzz|Tube|Tape|Feedbk|Modulat|Warp|Digital|Scream", 0),
    K("Damage", "SAT", 100, 50, "pct"), K("P1", "P1", 100, 50, "pct"), K("P2", "P2", 100, 50, "pct"),
    dbc("Low", "EQLO", 18), dbc("Mid", "EQLM", 18), dbc("High", "EQHI", 18), K("Body", "BRESO", 100, 0, "pct"), K("Scale", "BSCALE", 100, 50, "pct")],
  [], "Ten-mode destruction after Reason's Scream 4: damage, a cut EQ and a resonant body", "skull")
M("RV-7K", "REVERB", "V_ALGO", "REVERB", [
    opt("Algo", "ALGO", "SmallSp|Room|Hall|Arena|Plate|Spring|Echo|MultiTp|Reverse", 2),
    K("Size", "SIZE", 100, 50, "pct"), K("Decay", "DECAY", 100, 45, "pct"), K("HiDmp", "HIDMP", 100, 40, "pct"),
    ms("PreDly", "PRED", 1, 300, 10), K("Mod", "DEPTH", 100, 20, "pct"), K("Width", "WIDTH", 100, 100, "pct"),
    K("Mix", "MIX", 100, 35, "pct"), lvl("Out")],
  [], "Nine-algorithm reverb rack after Reason's RV7000: small spaces to arenas, plate, spring, echo and reverse", "cathedral")
M("IR Verb", "IRVERB", "IV_CONV", "REVERB", [
    K("Space", "IRSEL", 99, 0, "rir"), ms("PreDly", "PRED", 1, 250, 1), K("Length", "SIZE", 100, 50, "x", 0.3, 2.0),
    hz("LoCut", "HPF", 20, 800, 20), hz("HiCut", "LPF", 1500, 20000, 20000), K("Width", "WIDTH", 100, 100, "pct"),
    K("Mix", "MIX", 100, 35, "pct"), lvl("Out")],
  [], "Convolution reverb with 100 original impulse responses: rooms, halls, plates, chambers and springs", "space")

# 4.0 beta 5: neural amp captures -- the Model knob picks a .nam file from NAM/ (50 shipped, converted to the light
# Feather size); the engine loads it for this pedal off the audio thread
M("NAM Amp", "NAM", "NM_NAM", "NAM", [
    K("Model", "IRSEL", 99, 0, "nam"), K("Input", "GAIN", 100, 50, "pct"), dbc("Bass", "BASS", 12), dbc("Mid", "MID", 12),
    dbc("Treb", "TREB", 12), K("Gate", "THRESH", 100, 0, "pct"), K("Mix", "MIX", 100, 100, "pct"), lvl("Out")],
  [], "Neural amp captures: 50 amps in the light Feather size, picked by the Model knob; add your own .nam files to NAM/", "amp")

# Tetrachrome (Chroma Console-style) and Terrarium (Microcosm-style): the user's own units, as pedals
CH = "Drive|Sweeten|Fuzz|Howl|Swell"; MV = "Doubler|Vibrato|Phaser|Tremolo|Pitch"
DF = "Cascade|Reels|Space|Collage|Reverse"; TX = "Filter|Squash|Cassette|Broken|Interfer"
M("ChromaCon", "CHROMA", "CR_FULL", "MODULATION", [
    opt("Char", "MSEL1", "Off|" + CH, 2), opt("Move", "MSEL2", "Off|" + MV, 1), opt("Diff", "MSEL3", "Off|" + DF, 3), opt("Tex", "MSEL4", "Off|" + TX, 3),
    K("Amount", "AMT", 100, 45, "pct"), K("Tilt", "TONE", 100, 50, "pct"), K("Rate", "RATE", 100, 35, "pct"), K("Time", "TIME", 100, 40, "pct"), K("Mix", "MIX", 100, 50, "pct")],
  [], "Four colour modules in series -- character, movement, diffusion, texture -- after the Chroma Console", "chroma")
M("ChromaChr", "CHROMA", "CR_CHAR", "DRIVE", [opt("Mode", "MSEL1", CH, 0), K("Tilt", "TONE", 100, 50, "pct"), K("Amount", "AMT", 100, 50, "pct"), K("Sense", "DEPTH", 100, 50, "pct"), lvl("Vol")],
  [], "Tetrachrome's CHARACTER module: drive, sweeten, fuzz, howl and swell with a tilt EQ", "chroma")
M("ChromaMov", "CHROMA", "CR_MOVE", "MODULATION", [opt("Mode", "MSEL2", MV, 0), K("Rate", "RATE", 100, 40, "pct"), K("Amount", "AMT", 100, 50, "pct"), K("Drift", "DEPTH", 100, 20, "pct"), lvl("Vol")],
  [], "Tetrachrome's MOVEMENT module: doubler, vibrato, phaser, tremolo and pitch with drift", "chroma")
M("ChromaDif", "CHROMA", "CR_DIFF", "DELAY", [opt("Mode", "MSEL3", DF, 0), K("Time", "TIME", 100, 45, "pct"), K("Amount", "AMT", 100, 50, "pct"), K("Drift", "DEPTH", 100, 20, "pct"), K("Mix", "MIX", 100, 45, "pct"), lvl("Vol")],
  [], "Tetrachrome's DIFFUSION module: cascade, reels, space, collage and reverse", "chroma")
M("ChromaTex", "CHROMA", "CR_TEX", "SFX", [opt("Mode", "MSEL4", TX, 0), K("Amount", "AMT", 100, 50, "pct"), lvl("Vol")],
  [], "Tetrachrome's TEXTURE module: filter, squash, cassette, broken and interference", "chroma")
CM = "|".join("%s %s" % (m, v) for m in ["Mosaic", "Seq", "Glide", "Haze", "Tunnel", "Strum", "Blocks", "Intrupt", "Arp", "Pattern", "Warp"] for v in "ABCD")
M("MicroCosm", "COSMOS", "CM_TERRA", "SFX", [
    opt("Mode", "MODE", CM, 0), K("Activ", "AMT", 100, 50, "pct"), K("Repts", "FB", 100, 35, "pct"), K("Shape", "SHAPE", 100, 50, "pct"),
    opt("Time", "DIV", "1/32|1/16T|1/16|1/8T|1/8|1/4T|1/8D|1/4|1/4D|1/2|1 bar|2 bar", 7), K("Filter", "TONE", 100, 50, "pct"),
    K("Space", "DEPTH", 100, 30, "pct"), K("Mix", "MIX", 100, 50, "pct"), opt("Hold", "TRIG", "Off|On", 0)],
  [], "Terrarium granular looper: 44 grain, slice, glide and arpeggio algorithms locked to the tempo, after the Microcosm", "cosmos")

# =============================================================================================== FILTERS
# FILTER2 voice: [0 model (1 ladder, 2 diode, 3 state-variable, 4 Sallen-Key 35, 5 formant, 6 comb, 7 step), 1 env attack ms, 2 env release ms]
FK = lambda types, t, cut, res: [opt("Type", "STYLE", types, t), hz("Cutoff", "FREQ", 40, 16000, cut), K("Reso", "RESO", 100, res, "pct"),
                                 K("Drive", "SAT", 100, 20, "pct"), dbc("Env", "ENVAMT", 100, 0, 40), hz("LFO", "RATE", 0.05, 20, 0.5),
                                 K("Depth", "DEPTH", 100, 0, "pct"), K("Mix", "MIX", 100, 100, "pct"), lvl("Out")]
M("Ladder 24", "FILTER2", "F2_SYN", "FILTER", FK("LP24|LP12|BP|HP", 0, 1200, 30), [1, 4, 200], "Transistor ladder filter after the classic Moog: creamy 24 dB low-pass with self-oscillating resonance", "synth")
M("Diode 303", "FILTER2", "F2_SYN", "FILTER", FK("LP18|LP|Squelch", 0, 700, 60), [2, 2, 180], "Acid diode-ladder filter after the TB-303: rubbery, squelching resonance that loves an envelope", "synth")
M("SEM State", "FILTER2", "F2_SYN", "FILTER", FK("LP|Notch|HP|BP", 0, 1500, 30), [3, 6, 250], "12 dB state-variable filter after the SEM: sweep low-pass through notch to high-pass", "synth")
M("Korg 35", "FILTER2", "F2_SYN", "FILTER", FK("LP|HP|LP+HP", 0, 1200, 50), [4, 3, 200], "Screaming Sallen-Key filter after the MS-20: aggressive resonance that bites and growls", "synth")
M("Formant", "FILTER2", "F2_SYN", "FILTER", FK("A-E-I|O-U|Talk", 0, 800, 50), [5, 10, 300], "Vowel filter: the cutoff morphs through vowels for talking synths and guitars", "mouth")
M("CombZone", "FILTER2", "F2_SYN", "FILTER", FK("Comb+|Comb-|Flang", 0, 400, 60), [6, 3, 200], "Tuned comb filter: metallic resonances, flanged pitches and robot tones", "synth")
M("Step Filt", "FILTER2", "F2_SYN", "FILTER", FK("LP|BP|HP", 0, 900, 55), [7, 1, 60], "Tempo step filter: the LFO knob picks a beat division and the cutoff jumps in a random pattern", "synth")
M("Env Q", "FILTER2", "F2_SYN", "FILTER", FK("LP|BP|HP", 1, 500, 55), [3, 4, 120], "Modern envelope filter after the Mu-Tron: funky quack from your pick attack, up or down", "synth")

# =============================================================================================== FUTURE retro pedals
M("HyperFuzz", "DRIVE", "DR_FUZZ", "DRIVE", [
    K("Fuzz", "GAIN", 100, 70, "pct"), K("Tone", "TONE", 100, 55, "pct"), lvl(), K("Gate", "THRESH", 100, 30, "pct"),
    K("Octave", "OCT", 100, 40, "pct"), dbc("Bass", "BASS", 12), dbc("Mid", "MID", 12), dbc("Treb", "TREB", 12), K("Blend", "BLEND", 100, 100, "pct")],
  [62, 80, 7000, 1.0, 0, 0, 1, 19, 0, 0], "Gated synth fuzz: a square-wave oscillator that tracks your note, with an octave and a hard gate", "pedal")
M("PixelDrv", "DRIVE", "DR_DIST", "DRIVE", [
    K("Gain", "GAIN", 100, 55, "pct"), K("Tone", "TONE", 100, 55, "pct"), lvl(), opt("Bits", "BITS", "16|12|10|8|6|4", 2),
    hz("Rate", "SRATE", 4000, 44100, 44100), dbc("Bass", "BASS", 12), dbc("Mid", "MID", 12), dbc("Treb", "TREB", 12), K("Blend", "BLEND", 100, 100, "pct")],
  [48, 90, 9000, 1.0, 0, 0, 1, 20, 0, 0], "Drive into a bit crusher: chiptune grit from 8-bit to full resolution", "pixel")

# =============================================================================================== REMAKES: family pedals
M("Beheader", "DRIVE", "DR_OD", "DRIVE", [
    K("Drive", "GAIN", 100, 55, "pct"), opt("Style", "STYLE", "A|E|N|T|P", 3), K("Tone", "TONE", 100, 55, "pct"),
    K("Punish", "SAT", 100, 0, "pct"), hz("LoCut", "HPF", 20, 600, 20), hz("HiCut", "LPF", 2000, 20000, 20000),
    K("Thump", "BUMP", 100, 0, "pct"), K("Mix", "BLEND", 100, 100, "pct"), lvl("Out")],
  [40, 40, 14000, 1.2, 1000, 1.5, 1, 18, 0, 11000, 0, 0, 12, 2, 13, 18, 16],
  "Our Beheader saturator, now with its five styles, punish, filters and thump on the pedal", "beheader")
M("Noir Sunn", "DRIVE", "DR_FUZZ", "DRIVE", [
    K("Fuzz", "GAIN", 100, 80, "pct"), K("Tone", "TONE", 100, 40, "pct"), lvl(), K("Octave", "OCT", 100, 45, "pct"),
    K("Sustn", "SAT", 100, 50, "pct"), dbc("Bass", "BASS", 12, 3), dbc("Mid", "MID", 12, -3), dbc("Treb", "TREB", 12), K("Gate", "THRESH", 100, 20, "pct")],
  [58, 50, 3800, 1.02, 800, -6, 1, 17, 0, 6000], "Our Noir Sunn doom fuzz remade: two stages plus octave, with sustain and a 3-band EQ", "sun")
M("Bon-Fire", "DRIVE", "DR_FUZZ", "DRIVE", [
    K("Fire", "GAIN", 100, 75, "pct"), K("Tone", "TONE", 100, 45, "pct"), lvl(), K("Octave", "OCT", 100, 30, "pct"),
    K("Sub", "SUB", 100, 0, "pct"), opt("Voice", "STYLE", "Fuzz|Dist|Octave|Doom", 3), dbc("Bass", "BASS", 12, 2), dbc("Mid", "MID", 12, -2), K("Gate", "THRESH", 100, 10, "pct")],
  [60, 45, 4200, 1.05, 800, -5, 1, 17, 0, 6500, 0, 0, 4, 3, 6, 17],
  "Our Bon-Fire distortion unit as a pedal: fuzz, distortion, octave and doom voices plus a sub octave", "flame")

# =============================================================================================== REMAKES: the own amps, 9 knobs each
# (built in gen_fx from rb_models.py: Gain, Bass, Mid, Treble, Presence, Depth, Sag, Gate, Master)
AMP_KNOBS = lambda d: [K("Gain", "GAIN", 100, d.get("Gain", 60), "pct"), dbc("Bass", "BASS", 10, (d.get("Bass", 50) - 50) / 5.0, 20),
                       dbc("Mid", "MID", 10, (d.get("Middl", 50) - 50) / 5.0, 20), dbc("Treb", "TREB", 10, (d.get("Trebl", 50) - 50) / 5.0, 20),
                       dbc("Pres", "PRES", 6, (d.get("Prese", 50) - 50) / 8.33, 20), K("Depth", "ADEPTH", 100, 40, "pct"),
                       K("Sag", "SAG", 100, 20, "pct"), K("Gate", "THRESH", 100, 0, "pct"), lvl("Master")]

# =============================================================================================== ARTIST series
# RIG voice (24 numbers): [0 clipper (drive kinds), 1 max gain dB, 2 input high-pass Hz, 3 pre low-pass Hz,
#   4 pre mid Hz, 5 pre mid dB, 6 amp (0 pedal into clean, 1 Brit, 2 high-gain two-stage, 3 American clean, 4 solid state),
#   7 cab low-pass Hz (built-in cab), 8 octave up, 9 octave down, 10 trim dB, 11 tone-stack mid Hz, 12 presence dB,
#   13 comp (0 none, 1 smooth, 2 squash), 14 chorus/vibe depth, 15 reverb, 16 pedal-in-front kind, 17 low resonance Hz,
#   18 gate floor (0 = normal), 19 spare, 20..31 the Era knob's eras 1-3: [clipper, max gain dB, pre mid Hz, pre mid dB] each]
ART = []
def A(name, ref, knobs, voice, desc, eras=None, ir=0, art="artist"):
    v = (list(voice) + [0] * 20)[:20]
    for e in (eras or [])[:3]: v += list(e)
    v = (v + [0] * 32)[:32]
    ART.append(name)
    M(name, "RIG", "RG_RIG", "ARTIST", knobs, v, desc, art, True)

def rig(gain="Gain", bass="Low", mid="Mid", treb="High", gate="Gate", comp="Squash", ir=7, irvol=0.0, g=65, extra=None):
    ks = [K(gain, "GAIN", 100, g, "pct"), dbc(bass, "BASS", 10, 0, 20), dbc(mid, "MID", 10, 0, 20), dbc(treb, "TREB", 10, 0, 20),
          K(gate, "THRESH", 100, 30, "pct")]
    ks.append(extra if extra else K(comp, "SQUASH", 100, 20, "pct"))
    ks += [irk("Cab", ir), irv("CabVl", irvol), lvl()]
    return ks

A("King Buzz", "Melvins", rig("Sludge", "Mud", "Grind", "Fizz", "Choke", "Squash", ir=29, g=70),
  [3, 46, 70, 6500, 650, 4, 4, 4800, 0, 0, 0, 600, 2, 1, 0, 0, 0, 100],
  "King Buzzo of the Melvins: solid-state stack crunch, thick and slow, with the mids left in to grind")
A("Lysol", "Melvins", rig("Sludge", "Mud", "Grind", "Fizz", "Choke", extra=K("Feedbk", "SUST", 100, 30, "pct"), ir=24, g=80),
  [9, 52, 50, 5000, 500, 3, 4, 4200, 0, 0.2, 0, 500, 1, 2, 0, 0, 0, 90],
  "Melvins at their heaviest, Lysol-era: a down-tuned fuzz wall that feeds back and sustains forever")
A("Pike Fire", "High on Fire", rig("Blaze", "Thunder", "Snakes", "Edge", "Gate", "Squash", ir=14, g=72),
  [3, 52, 90, 7000, 800, 5, 1, 5000, 0, 0, 0, 750, 3, 1, 0, 0, 1, 100],
  "Matt Pike in High on Fire: a cranked Brit-style head on its edge, 9-string thunder and mids that slash")
A("Dopesmoke", "Sleep", rig("Smoke", "Weed", "Haze", "Sky", "Gate", extra=K("Sustn", "SUST", 100, 60, "pct"), ir=15, g=78),
  [9, 50, 45, 4200, 600, 2, 1, 4200, 0, 0.15, 0, 550, 0, 1, 0, 0, 4, 85],
  "Matt Pike in Sleep: wall-of-amps doom, warm and woolly, a riff that lasts an hour")
A("HolyMount", "Sleep", rig("Smoke", "Weed", "Haze", "Sky", "Gate", "Squash", ir=13, g=66),
  [4, 48, 60, 5000, 700, 3, 1, 4600, 0, 0, 0, 650, 1, 1, 0, 0, 0, 95],
  "Sleep's Holy Mountain era: vintage fuzz into a roaring stack, rounder than Dopesmoke")
A("HullGrind", "Pig Destroyer", rig("Grind", "Gut", "Meat", "Saw", "Gate", "Squash", ir=6, g=78),
  [5, 60, 110, 8500, 750, -6, 2, 5200, 0, 0.25, 0, 700, 2, 2, 0, 0, 0, 120],
  "Scott Hull of Pig Destroyer: grindcore with no bass player -- huge low end, scooped and razor fast")
A("SevenMick", "Slipknot", rig("Rage", "Low", "Mid", "High", "Gate", "Squash", ir=8, g=74),
  [5, 60, 120, 8000, 800, 3, 2, 5000, 0, 0, 0, 750, 3, 2, 0, 0, 4, 110],
  "Mick Thomson of Slipknot: a tight, mid-forward high-gain monster for drop-B riffing")
A("Root Four", "Slipknot", rig("Rage", "Low", "Mid", "High", "Gate", "Squash", ir=15, g=70),
  [5, 58, 110, 7500, 700, 1, 2, 4800, 0, 0, 0, 650, 2, 2, 0, 0, 0, 110],
  "Jim Root of Slipknot: thick British-style high gain with a darker, chunkier low end")
A("Page Drop", "Helmet", rig("Crunch", "Low", "Mid", "High", "Gate", "Squash", ir=3, g=58),
  [3, 46, 130, 7500, 900, 4, 1, 5000, 0, 0, 0, 800, 3, 2, 0, 0, 0, 120],
  "Page Hamilton of Helmet: drop-D staccato crunch, tight as a drum, mids up front, no fizz")
A("Betty", "Helmet", rig("Crunch", "Low", "Mid", "High", "Gate", extra=K("Chime", "PRES", 100, 50, "pct"), ir=37, g=40),
  [2, 38, 100, 9000, 1000, 2, 3, 5600, 0, 0, 0, 800, 2, 1, 0, 0, 0, 130],
  "Helmet's cleaner, jazzier side: bright edge-of-breakup chords with snap")
A("Max Roots", "Sepultura", rig("Tribe", "Low", "Mid", "High", "Gate", extra=opt("Era", "ERA", "Roots|Chaos|Arise|Beneath", 0), ir=5, g=76),
  [5, 60, 70, 6000, 500, -2, 2, 4500, 0, 0.3, 0, 500, 1, 2, 0, 0, 0, 110],
  "Max Cavalera of Sepultura: four-string tribal crush; the Era knob goes back to Beneath the Remains",
  eras=[[5, 56, 750, -4], [3, 54, 800, -6], [9, 50, 900, -5]])
A("NapalmEra", "Napalm Death", rig("Blast", "Low", "Mid", "High", "Gate", extra=opt("Era", "ERA", "Scum|Harmony|Utopia|Modern", 3), ir=2, g=78),
  [5, 60, 110, 8000, 800, -4, 2, 5000, 0, 0.15, 0, 700, 2, 2, 0, 0, 0, 115],
  "Napalm Death by Era: raw Scum punk, Harmony Corruption death, Utopia grind, modern assault",
  eras=[[4, 44, 1100, 4], [5, 58, 700, -6], [3, 56, 850, -2]])
A("Kin Maine", "Kin", rig("Weight", "Low", "Mid", "High", "Gate", "Squash", ir=17, g=70),
  [9, 54, 60, 5200, 600, 0, 1, 4500, 0, 0.1, 0, 600, 1, 1, 0, 0, 0, 100],
  "Kin Maine: a heavy, noisy wall voiced for crushing riffs and feedback (kinmaine.bandcamp.com)")
A("Purple Hz", "Jimi Hendrix", rig("Fuzz", "Bass", "Middl", "Trebl", "Gate", extra=K("Vibe", "DEPTH", 100, 0, "pct"), ir=19, g=60),
  [10, 40, 50, 7000, 1000, 2, 1, 5000, 0, 0, 0, 700, 2, 0, 0, 0, 10, 0, 0.6],
  "Jimi Hendrix: germanium fuzz into a cranked 100-watt Plexi stack, with a Uni-Vibe-style swirl on the Vibe knob")
A("VoodooOct", "Jimi Hendrix", rig("Fuzz", "Bass", "Middl", "Trebl", "Gate", extra=K("Octave", "OCT", 100, 70, "pct"), ir=20, g=70),
  [6, 46, 80, 7500, 1200, 3, 1, 5200, 0.7, 0, 0, 700, 2, 0, 0, 0, 0, 0, 0.6],
  "Hendrix's octave-up fuzz: the ring-modulated upper octave that screams above the note, into a Plexi")
A("Flesh God", "Godflesh", rig("Grind", "Low", "Mid", "High", "Gate", "Squash", ir=4, g=74),
  [3, 52, 80, 6000, 1500, 4, 4, 4500, 0, 0, 0, 1200, 1, 2, 0, 0, 0, 100],
  "Justin Broadrick in Godflesh: cold, industrial, metallic distortion that grinds like machinery")
A("JesuHeart", "Jesu", rig("Wall", "Low", "Mid", "High", "Gate", extra=K("Shine", "MIX", 100, 30, "pct"), ir=13, g=72),
  [9, 50, 50, 4500, 500, -2, 1, 4500, 0, 0, 0, 500, 0, 1, 0, 0.3, 0, 0],
  "Justin Broadrick in Jesu: a huge, warm, fuzzed-out wall with a shimmer of space -- heavy and beautiful")
A("Cause Rot", "Obituary", rig("Rot", "Low", "Mid", "High", "Gate", "Squash", ir=40, g=74),
  [5, 56, 60, 6000, 600, 0, 2, 4400, 0, 0.2, 0, 550, 0, 1, 0, 0, 0, 100],
  "Obituary: slow, swampy Florida death metal, low and thick with a loose, rotten groove")
A("Frost Ugh", "Celtic Frost", rig("Warrior", "Low", "Mid", "High", "Gate", "Squash", ir=2, g=66),
  [3, 50, 120, 6500, 1100, 4, 4, 4800, 0, 0, 0, 900, 2, 0, 0, 0, 0, 0],
  "Tom G. Warrior of Celtic Frost, Morbid Tales era: raw, buzzing, mid-heavy proto-black metal. Ugh!")
A("Monothst", "Celtic Frost", rig("Warrior", "Low", "Mid", "High", "Gate", "Squash", ir=39, g=72),
  [9, 54, 50, 4500, 500, -3, 2, 4200, 0, 0.3, 0, 500, 0, 1, 0, 0, 0, 100],
  "Celtic Frost's Monotheist: a monolithic, doom-laden modern take on the Frost sound")
A("Symbolic", "Death", rig("Gain", "Low", "Mid", "High", "Gate", "Squash", ir=11, g=70),
  [5, 56, 110, 8000, 800, 2, 2, 5000, 0, 0, 0, 750, 3, 1, 0, 0, 0, 110],
  "Chuck Schuldiner of Death, Symbolic era: articulate, singing lead and rhythm tone with clear note definition")
A("ScrmGore", "Death", rig("Gore", "Low", "Mid", "High", "Gate", "Squash", ir=1, g=74),
  [4, 54, 90, 6500, 900, 3, 4, 4600, 0, 0, 0, 800, 2, 0, 0, 0, 0, 0],
  "Death's Scream Bloody Gore: raw, filthy early death metal straight from the rehearsal room")
A("Heartwrk", "Carcass", rig("Gore", "Low", "Mid", "High", "Gate", "Squash", ir=3, g=70),
  [3, 54, 100, 7500, 900, 3, 1, 5000, 0, 0, 0, 800, 2, 1, 0, 0, 0, 110],
  "Bill Steer and Michael Amott on Carcass' Heartwork: melodic death metal with classic British gain and bite")
A("Dystopian", "Dystopia", rig("Crust", "Low", "Mid", "High", "Gate", extra=K("Feedbk", "SUST", 100, 50, "pct"), ir=16, g=80),
  [9, 56, 40, 4200, 500, 0, 4, 4000, 0, 0.3, 0, 500, 0, 1, 0, 0, 0, 80],
  "Dystopia: Oakland crust and sludge -- an ugly, feeding-back wall of misery")
A("Sunbather", "Deafheaven", rig("Wall", "Low", "Mid", "High", "Gate", extra=K("Bloom", "MIX", 100, 35, "pct"), ir=38, g=68),
  [9, 50, 80, 7500, 1200, 3, 1, 5600, 0, 0, 0, 1000, 2, 1, 0, 0.35, 0, 0],
  "Kerry McCoy of Deafheaven, distorted: blackgaze tremolo-picked walls, bright and blooming with reverb")
A("DreamHvn", "Deafheaven", rig("Clean", "Low", "Mid", "High", "Gate", extra=K("Bloom", "MIX", 100, 45, "pct"), ir=36, g=25),
  [1, 20, 80, 12000, 1200, 2, 3, 6200, 0, 0, 0, 900, 2, 1, 0.3, 0.45, 0, 0],
  "Deafheaven clean: glassy, shimmering chords with chorus and a long bloom of reverb")
A("Drone O))", "Sunn O)))", [
    K("Fuzz", "GAIN", 100, 80, "pct"), K("Tone", "TONE", 100, 35, "pct"), K("Sustn", "SUST", 100, 70, "pct"), K("Octave", "OCT", 100, 40, "pct"),
    dbc("Low", "BASS", 10, 4, 20), K("Gate", "THRESH", 100, 0, "pct"), irk("Cab", 24), irv("CabVl", 0), lvl()],
  [17, 56, 30, 3500, 400, 2, 4, 3800, 0, 0.4, 0, 400, 0, 1, 0, 0, 0, 0],
  "Sunn O))): glacial doom drone -- solid-state stack fuzz with endless sustain and a sub octave below")
A("BlackOne", "Sunn O)))", [
    K("Fuzz", "GAIN", 100, 85, "pct"), K("Tone", "TONE", 100, 30, "pct"), K("Sustn", "SUST", 100, 85, "pct"), K("Octave", "OCT", 100, 60, "pct"),
    dbc("Low", "BASS", 10, 5, 20), K("Gate", "THRESH", 100, 0, "pct"), irk("Cab", 26), irv("CabVl", 0), lvl()],
  [9, 60, 25, 3000, 350, 3, 4, 3400, 0, 0.6, 0, 350, 0, 2, 0, 0, 0, 0],
  "Sunn O))) at its blackest: a subsonic wall, two octaves of fuzz and total sustain")
A("AJ Silver", "Tool", rig("Gain", "Low", "Mid", "High", "Gate", "Squash", ir=1, g=60),
  [3, 50, 100, 8000, 1000, 3, 1, 5200, 0, 0, 0, 800, 3, 1, 0, 0, 0, 120],
  "Adam Jones of Tool: Silver Jubilee and Diezel-style stacks blended -- articulate, heavy and huge")
A("Lateral", "Tool", rig("Gain", "Low", "Mid", "High", "Gate", extra=K("Phase", "DEPTH", 100, 0, "pct"), ir=10, g=64),
  [5, 54, 100, 7500, 900, 2, 2, 5000, 0, 0, 0, 800, 3, 1, 0.5, 0, 0, 120],
  "Adam Jones on Lateralus: thick, modern high gain with a phaser swirl on tap")
A("Undertow", "Tool", rig("Gain", "Low", "Mid", "High", "Gate", "Squash", ir=4, g=58),
  [3, 48, 90, 7000, 900, 4, 1, 5000, 0, 0, 0, 750, 2, 1, 0, 0, 0, 120],
  "Early Tool, Undertow era: rawer, crunchier and more aggressive")
A("Bleach Mk", "Nirvana", rig("Dist", "Low", "Mid", "High", "Gate", "Squash", ir=35, g=66),
  [3, 46, 80, 6500, 900, 4, 4, 4800, 0, 0, 0, 800, 2, 0, 0, 0, 0, 0],
  "Kurt Cobain on Bleach: sludgy, solid-state Seattle grunge, cheap and loud")
A("Nevermnd", "Nirvana", rig("Dist", "Low", "Mid", "High", "Gate", "Squash", ir=9, g=62),
  [3, 44, 90, 7500, 1000, -3, 3, 5200, 0, 0, 0, 700, 2, 1, 0, 0, 3, 0],
  "Kurt Cobain on Nevermind: an orange distortion pedal into a boutique preamp, scooped and explosive")
A("In Utero", "Nirvana", rig("Fuzz", "Low", "Mid", "High", "Gate", "Squash", ir=35, g=72),
  [9, 50, 70, 6000, 700, 2, 3, 4800, 0, 0, 0, 600, 1, 0, 0, 0, 9, 0],
  "Kurt Cobain on In Utero: abrasive Big Muff-style fuzz into a tweed bass amp, raw and brutal")
A("MTV Clean", "Nirvana", rig("Clean", "Low", "Mid", "High", "Gate", extra=K("Chorus", "DEPTH", 100, 60, "pct"), ir=38, g=22),
  [1, 18, 80, 12000, 1000, 0, 3, 6400, 0, 0, 0, 900, 1, 1, 0.6, 0.1, 0, 0],
  "Kurt Cobain, Unplugged and clean: warm chorus-soaked chords through a big clean combo")
A("Glide Wal", "My Bloody Valentine", rig("Fuzz", "Low", "Mid", "High", "Gate", extra=K("Glide", "DEPTH", 100, 50, "pct"), ir=37, g=75),
  [9, 50, 60, 6000, 1000, 2, 3, 5000, 0, 0, 0, 900, 0, 1, 0.8, 0.5, 0, 0],
  "Kevin Shields of My Bloody Valentine: a pitch-bending wall of fuzz, tremolo-arm glide and reverse-reverb haze")
A("OnlyShllw", "My Bloody Valentine", rig("Fuzz", "Low", "Mid", "High", "Gate", extra=K("Glide", "DEPTH", 100, 30, "pct"), ir=36, g=80),
  [6, 54, 60, 6500, 1200, 4, 3, 5000, 0.3, 0, 0, 1000, 2, 0, 0.4, 0.2, 0, 0],
  "MBV's Only Shallow: a screaming, bending, octave-tinged fuzz lead that slices through")
A("Adrenaln", "Deftones", rig("Gain", "Low", "Mid", "High", "Gate", "Squash", ir=2, g=64),
  [3, 50, 80, 7000, 800, 0, 1, 5000, 0, 0, 0, 700, 2, 1, 0, 0, 0, 110],
  "Stephen Carpenter on Adrenaline: raw, punchy Brit-style crunch with an early nu-metal edge")
A("WhitePny", "Deftones", rig("Gain", "Low", "Mid", "High", "Gate", "Squash", ir=5, g=70),
  [5, 58, 90, 7500, 700, -3, 2, 4800, 0, 0, 0, 650, 2, 1, 0, 0, 0, 110],
  "Stephen Carpenter on White Pony: a dark, heavy rectified tone for 7-string riffs")
A("DiamondEy", "Deftones", rig("Gain", "Low", "Mid", "High", "Gate", "Squash", ir=11, g=72),
  [5, 60, 70, 7000, 600, -2, 2, 4600, 0, 0.1, 0, 600, 3, 2, 0, 0, 0, 110],
  "Stephen Carpenter on Diamond Eyes: tight, crushing modern gain for extended-range guitars")
A("Koi Ohms", "Deftones", rig("Gain", "Low", "Mid", "High", "Gate", extra=K("Space", "MIX", 100, 25, "pct"), ir=8, g=68),
  [5, 58, 70, 7000, 800, 0, 2, 4800, 0, 0.1, 0, 700, 2, 1, 0.2, 0.25, 0, 110],
  "Deftones' later dreamy heaviness: big, saturated chords with a wash of space")
A("Finck NIN", "Nine Inch Nails", rig("Ruin", "Low", "Mid", "High", "Gate", extra=opt("Crush", "BITS", "Off|12|8|6", 0), ir=6, g=72),
  [5, 56, 90, 8000, 1200, 3, 4, 5000, 0, 0, 0, 1000, 3, 2, 0, 0, 0, 100],
  "Robin Finck in Nine Inch Nails: industrial destruction -- harsh, digital and broken on demand")
A("Hey Man", "Filter", rig("Crush", "Low", "Mid", "High", "Gate", "Squash", ir=7, g=70),
  [5, 56, 100, 7500, 900, 2, 4, 5000, 0, 0, 0, 800, 3, 2, 0, 0, 0, 110],
  "Richard Patrick of Filter: Short Bus industrial crunch, loud and compressed")
A("Cowboys", "Pantera", rig("Gain", "Low", "Mid", "High", "Gate", "Squash", ir=1, g=72),
  [5, 58, 90, 9000, 750, -8, 4, 5200, 0, 0, 0, 700, 4, 2, 0, 0, 0, 130],
  "Dimebag Darrell of Pantera: solid-state crunch, mids scooped deep, highs sizzling, gated tight")
A("FarBeyond", "Pantera", rig("Gain", "Low", "Mid", "High", "Gate", extra=K("Whammy", "OCT", 100, 0, "pct"), ir=5, g=76),
  [5, 60, 90, 9000, 700, -9, 4, 5000, 0.8, 0, 0, 700, 4, 2, 0, 0, 0, 130],
  "Dimebag on Far Beyond Driven: even more gain and scoop, with an octave-up squeal on the Whammy knob")

def own_amp_names():
    from rb_models import MODELS
    return [m[0] for m in MODELS if m[2] and m[2].startswith("AM_")] + [m[0] for m in MODELS if m[1] in ("BG DRIVE", "MS 1959", "FD COMBO", "VX COMBO", "HW STACK") and not (m[2] or "").startswith("DR")]

# 4.0: redundant models taken out of the browse list (old patches and projects still load them)
HIDE40 = ["TS+DRY", "ClearDrv", "Ag Amp", "StompDly", "ModDelay", "Rooms", "DualRev", "LineSel", "Scope", "Spectrum"]
