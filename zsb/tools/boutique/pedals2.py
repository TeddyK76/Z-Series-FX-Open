"""pedals2.py -- Z-Boutique 2.0's new pedals (21 onward): twenty-eight after JHS pedals and seventy-seven after other
boutique pedals. Same rules as pedals.py: every pedal is an original design (its own name, colours, artwork and
lettering); "model" names the real pedal whose controls, switches and sound it follows, for the card and INFO only.

Controls are given in rows (top to bottom) as on the real pedal; place() lays them out on the enclosure (row by row,
spread evenly) and works out where the name, the footswitches and their LEDs go. Each control keeps its index (the
order the engine reads it in, src/boutique/p_*.c) whatever row it sits in: rows hold (index, control) pairs made by
the R() helper from a flat list."""
from pedals import K, SW, ROT, FS

# enclosures: portrait (a 125B-style box), mini, wide portrait, landscape (two sizes), big landscape
P, M, T, L, W = (330, 520), (230, 470), (400, 520), (560, 400), (660, 410)

def k(label, d=0.5, kind="dial", lo=0.0, hi=1.0, log=False, help="", r=None, q=None):
    c = K(label, 0, 0, r or 0, d, kind, lo, hi, log, help); c["auto_r"] = r is None
    if q: c["q"] = q
    return c
def sw(label, opts, d=0, help="", q=None):
    c = SW(label, opts, 0, 0, d, help)
    if q: c["q"] = q
    return c
def rot(label, opts, d=0, help="", r=None, q=None):
    c = ROT(label, opts, 0, 0, r or 0, d, help); c["auto_r"] = r is None
    if q: c["q"] = q
    return c
def fs(label, kind="latch", on=0, help=""):
    return FS(label, 0, 0, (0, 0), kind, on, help)

def place(p):
    """lay the pedal out: p["rows"] is a list of rows, each a list of control indices into p["ctl"]"""
    w, h = p["size"]; rows = p["rows"]; nfs = len(p["fs"])
    portrait = h > w
    if portrait:
        y0 = 46
        y1 = h - (262 if nfs else 212)
    else:
        y0 = 44
        y1 = h - (150 if nfs else 112)
    nr = len(rows); sp = (y1 - y0) / nr
    for ri, row in enumerate(rows):
        n = len(row); y = y0 + sp * (ri + 0.5)
        mx = 34 if n > 1 else w / 2
        colw = (w - 2 * mx) / n if n > 1 else w
        for j, ci in enumerate(row):
            c = p["ctl"][ci]
            x = mx + colw * (j + 0.5) if n > 1 else w / 2
            c["x"], c["y"] = int(round(x)), int(round(y))
            if c["t"] != "sw" and c.get("auto_r"):
                big = min(sp * 0.33, colw * 0.33, 42 if nr == 1 else 38)
                c["r"] = int(max(17, big if c["t"] == "knob" else big * 0.92))
    # name and kind
    if portrait:
        ny = h - (182 if nfs else 92)
    else:
        ny = h - (118 if nfs else 72)
    nsz = 40 if w >= 330 else 34
    if len(p["name"]) > 12: nsz = int(nsz * 0.8)
    if len(p["name"]) > 17: nsz = int(nsz * 0.85)
    wide = 0.66 if p["font"] == "mono" else 0.56   # roughly how wide a letter is, per pixel of size
    nsz = int(min(nsz, (w - 34) / (len(p["name"]) * wide)))
    p["name_at"] = (w // 2, ny, nsz)
    p["type_at"] = (w // 2, ny + int(nsz * 0.78))
    top, bot = y1 + 4, ny - nsz * 0.62
    p["emb"] = (w // 2, int((top + bot) / 2), int(max(16, (bot - top) / 2 * 0.92)))   # where the motif's centrepiece sits
    # footswitches along the bottom; their LEDs above (portrait) or beside them (landscape)
    if nfs:
        fy = h - 58 if portrait else h - 46
        xs = [w / 2] if nfs == 1 else [w * (k + 0.5) / nfs for k in range(nfs)]
        if portrait and nfs == 2: xs = [w * 0.27, w * 0.73]
        for f, x in zip(p["fs"], xs):
            f["x"], f["y"] = int(x), int(fy)
            f["led"] = (int(x), int(fy - 50)) if portrait else (int(x + 58), int(fy))
    p["mark_at"] = (w - 44, h - 12) if nfs else (w // 2, h - 12)
    # a toggle below the first row loses its title (it would sit on the labels of the row above); the right-hand
    # list still names it
    for ri, row in enumerate(rows):
        for ci in row:
            if ri > 0 and sp < 95 and p["ctl"][ci]["t"] == "sw": p["ctl"][ci]["nolabel"] = True
    return p

def ped(key, name, type, model, size, col, ink, acc, knob, font, motif, finish, scene, desc, ctl, rows, fsw=()):
    p = dict(key=key, name=name, type=type, model=model, size=size, col=col, ink=ink, acc=acc, knob=knob, font=font,
             motif=motif, finish=finish, scene=scene, desc=desc, ctl=list(ctl), rows=rows, fs=list(fsw))
    return place(p)

# ------------------------------------------------------------------------------------------------ the JHS set
DRV = lambda d=0.5: k("DRIVE", d, help="Gain")
VOL = lambda d=0.5, l="VOLUME": k(l, d, help="Output level")
TONE = lambda d=0.5, l="TONE": k(l, d, help="Treble, darker to brighter")
MIX = lambda d=0.4, l="MIX": k(l, d, help="Dry to wet")

JHS = [
 ped("bonsai", "Nine Pines", "9-WAY SCREAMER OVERDRIVE", "JHS Bonsai", P, (46, 96, 74), (240, 236, 214), (255, 206, 92),
     "cream", "lora_b", "pines", "powder", "wood",
     "Nine green-box overdrives in one: pick the circuit with MODE and the gain, tone and level follow that pedal's "
     "voicing, from the soft 70s original to the hot rodded, LED-clipped and bigger-bass versions.",
     [VOL(), DRV(0.4), TONE(),
      rot("MODE", ["1", "2", "3", "4", "5", "6", "7", "8", "9"], 1, help="1 OD-1, 2 808, 3 TS9, 4 metal TS, 5 TS10, 6 Keeley, 7 TS7, 8 Exar, 9 JHS")],
     [[0, 3, 1], [2]]),
 ped("angrycharlie", "Stack Fury", "BRITISH STACK DISTORTION", "JHS Angry Charlie", P, (150, 30, 34), (255, 236, 220), (255, 200, 120),
     "black", "inter_x", "bolt", "hammer", "carpet",
     "A cranked British stack in a box: crunchy at nine o'clock, a full lead roar at the top, with a three-band EQ "
     "that works like the amp's.",
     [VOL(), DRV(0.55), k("BASS", 0.5, help="Bass"), k("MIDDLE", 0.55, help="Middle"), k("TREBLE", 0.55, help="Treble")],
     [[0, 1], [2, 3, 4]]),
 ped("superbolt", "Thunderhead", "SMALL-AMP OVERDRIVE", "JHS SuperBolt", P, (226, 200, 150), (60, 36, 24), (200, 60, 40),
     "chicken", "poppins_bi", "bolt", "gloss", "tolex",
     "A cranked fifties-style small combo: fat, loose and saggy, with a LOW and a HIGH gain range.",
     [VOL(), DRV(0.5), TONE(), sw("RANGE", ["LOW", "HIGH"], 0, help="Gain range: low (edge of breakup) or high (cranked)")],
     [[0, 3, 1], [2]]),
 ped("muffuletta", "Six Sisters", "6-WAY MUFF FUZZ", "JHS Muffuletta", P, (90, 70, 120), (246, 236, 255), (255, 160, 220),
     "white", "poppins_b", "rings", "sparkle", "velvet",
     "Six versions of the famous wall-of-fuzz in one box: the early triangle, the ram's head, the op-amp, the "
     "smooth Russian, the dark Civil War, and a tighter modern voice.",
     [VOL(), k("SUSTAIN", 0.6, help="Fuzz"), TONE(),
      rot("MODE", ["1", "2", "3", "4", "5", "6"], 1, help="1 triangle '71, 2 ram's head '73, 3 op-amp '78, 4 Russian, 5 Civil War, 6 modern")],
     [[0, 3, 1], [2]]),
 ped("packrat", "Nine Lives", "9-WAY RODENT DISTORTION", "JHS PackRat", P, (34, 34, 38), (236, 236, 236), (255, 92, 92),
     "black", "inter_x", "chevron", "matte", "concrete",
     "Nine takes on the classic op-amp distortion with the reverse-acting FILTER: from the original and its 80s "
     "reissues to the LED, germanium, open and bigger-bottom mods.",
     [VOL(), k("FILTER", 0.35, help="Turns DOWN the treble as you turn it up"), k("DIST", 0.55, help="Distortion"),
      rot("MODE", ["1", "2", "3", "4", "5", "6", "7", "8", "9"], 0, help="1 '78, 2 '85, 3 reissue, 4 turbo LED, 5 Ge, 6 open, 7 fat, 8 white, 9 JHS")],
     [[0, 3, 2], [1]]),
 ped("kilt", "Tartan", "OVERDRIVE + FUZZ", "JHS Kilt", P, (32, 70, 60), (255, 238, 200), (220, 60, 60),
     "black_red", "lora_b", "plaid", "powder", "wood",
     "An overdrive that leans into fuzz: three gain structures from a smooth OD to a woolly fuzz, with a tone and a "
     "boost range on the gain.",
     [VOL(), k("GAIN", 0.5, help="Gain"), TONE(), sw("VOICE", ["OD", "OD+FZ", "FUZZ"], 1, help="Overdrive, the two together, or fuzz")],
     [[0, 3, 1], [2]]),
 ped("charliebrown", "Brown Study", "PLEXI-STYLE OVERDRIVE", "JHS Charlie Brown", P, (110, 70, 40), (250, 230, 200), (255, 190, 90),
     "cream", "lora_i", "stripes", "hammer", "tolex",
     "A sixties forty-five-watt plexi in a box: chewy, bright, a lot of midrange and touch-sensitive. VOICE adds the "
     "bright channel's sparkle.",
     [VOL(), k("GAIN", 0.55, help="Gain"), TONE(), sw("VOICE", ["NORM", "BRITE"], 0, help="Normal or bright channel")],
     [[0, 3, 1], [2]]),
 ped("atplus", "Timberline", "SIGNATURE DRIVE + BOOST", "JHS AT+", P, (196, 196, 204), (30, 30, 40), (240, 80, 70),
     "black", "inter_x", "peaks", "brushed", "stone",
     "A smooth, singing amp-like drive with a three-way gain range, and a separate clean boost after it on its own "
     "footswitch.",
     [VOL(), DRV(0.5), TONE(), sw("GAIN", ["LOW", "MID", "HIGH"], 1, help="Gain range"),
      k("BOOST", 0.5, help="Clean boost level (with the BOOST footswitch)")],
     [[0, 3, 1], [2, 4]], [fs("BOOST", help="Latching: the clean boost on/off")]),
 ped("notaklon", "Halfhorse", "TRANSPARENT OVERDRIVE", "JHS Notaklon", P, (180, 150, 70), (40, 30, 20), (255, 236, 170),
     "black", "lora_i", "halfhorse", "gold", "velvet",
     "The famous transparent overdrive: a clean path blended with a soft germanium-diode drive, more drive as the "
     "clean fades, an active treble and a strong output.",
     [k("GAIN", 0.35, help="Drive (and how much of the clean path it replaces)"), k("TREBLE", 0.5, help="Active treble, cut to boost"),
      k("OUTPUT", 0.5, help="Output level")],
     [[0, 1, 2]]),
 ped("moonshine", "Still House", "HOT OVERDRIVE", "JHS Moonshine", P, (40, 50, 80), (240, 236, 220), (255, 214, 120),
     "cream", "lora_b", "crescent", "powder", "wood",
     "A hotter, fuller green-box overdrive with more gain and bass on tap; HOT adds the bigger gain range.",
     [VOL(), k("GAIN", 0.5, help="Gain"), TONE(), sw("RANGE", ["CLASSIC", "HOT"], 0, help="Classic or hotter gain")],
     [[0, 3, 1], [2]]),
 ped("doublebarrel", "Twin Bore", "DUAL OVERDRIVE", "JHS Double Barrel", T, (60, 60, 64), (240, 236, 226), (255, 170, 60),
     "cream", "inter_x", "split", "hammer", "stone",
     "Two overdrives in one: a hot green-box drive (A) and an open, transparent drive (B), each on its own "
     "footswitch, in either order.",
     [k("VOL A", 0.5, help="Drive A level"), k("GAIN A", 0.45, help="Drive A gain"), k("TONE A", 0.5, help="Drive A tone"),
      k("VOL B", 0.5, help="Drive B level"), k("GAIN B", 0.4, help="Drive B gain"), k("TONE B", 0.55, help="Drive B tone"),
      sw("ORDER", ["A>B", "B>A"], 0, help="Which drive comes first")],
     [[0, 1, 6, 3, 4], [2, 5]], [fs("A", on=1, help="Drive A on/off"), fs("B", on=1, help="Drive B on/off")]),
 ped("colourbox", "Paintbox Console", "CONSOLE PREAMP", "JHS Colour Box", W, (210, 200, 180), (40, 40, 44), (220, 80, 60),
     "chicken", "inter_x", "stripes", "gloss", "steel",
     "A classic British recording-console channel: a stepped preamp gain, a master, three-band EQ with a mid "
     "frequency switch, a high-pass and a bright AIR switch. Clean warmth to full transformer fuzz.",
     [k("MASTER", 0.45, help="Output level"), rot("STEP", ["1", "2", "3", "4", "5"], 1, help="Preamp gain in steps"),
      k("PRE VOL", 0.5, help="Preamp level into the master"), k("TREBLE", 0.5, help="Treble (12 kHz)"),
      k("MIDDLE", 0.5, help="Middle at MID FREQ"), k("BASS", 0.5, help="Bass (100 Hz)"),
      sw("MID FREQ", ["360", "700", "1.6K"], 1, help="Middle frequency, Hz"), sw("HIGH PASS", ["OFF", "ON"], 0, help="High-pass at 150 Hz"),
      sw("AIR", ["OFF", "ON"], 0, help="Bright lift on the top")],
     [[0, 1, 2, 7, 8], [3, 4, 6, 5]]),
 ped("gainstage424", "Cassette Four", "PORTASTUDIO PREAMP", "JHS 424 Gain Stage", P, (40, 40, 44), (230, 230, 230), (255, 120, 60),
     "mini", "mono", "reels", "matte", "rug",
     "The preamp of a famous four-track cassette recorder: a gain with three steps, high and low EQ. Clean boost, "
     "a gritty warm fuzz at the top.",
     [VOL(), k("GAIN", 0.4, help="Gain"), k("HIGH", 0.5, help="High EQ"), k("LOW", 0.5, help="Low EQ"),
      sw("STEP", ["1", "2", "3"], 1, help="Gain step")],
     [[0, 4, 1], [2, 3]]),
 ped("pulpnpeel", "Juicer", "COMPRESSOR + PREAMP", "JHS Pulp 'N' Peel", P, (240, 140, 40), (50, 26, 10), (255, 240, 200),
     "white", "poppins_b", "citrus", "gloss", "wood",
     "A smooth studio-style compressor with a blend for parallel compression, a tone (EQ) control and a DIRT switch "
     "that adds a little preamp grit.",
     [VOL(), k("COMP", 0.5, help="Compression"), k("BLEND", 0.8, kind="pct", help="Dry to compressed"), k("EQ", 0.5, help="Tone"),
      sw("DIRT", ["OFF", "ON"], 0, help="Preamp grit")],
     [[0, 4, 1], [2, 3]]),
 ped("panthercub", "Bobcat", "ANALOG-STYLE DELAY", "JHS Panther Cub", P, (60, 40, 70), (240, 226, 255), (255, 120, 180),
     "white", "poppins_bi", "spots", "sparkle", "carpet",
     "A warm, dark bucket-brigade delay up to 1.5 seconds with modulation, an EQ on the repeats, tap tempo and a "
     "ratio switch.",
     [MIX(0.35), k("REPEATS", 0.35, help="Feedback"), k("TIME", 0.35, kind="ms", lo=40, hi=1500, log=True, help="Delay time"),
      k("RATE", 0.35, help="Modulation speed"), k("DEPTH", 0.2, help="Modulation depth"), k("EQ", 0.45, help="Repeats, dark to bright"),
      sw("RATIO", ["1/4", "1/8.", "1/8"], 0, help="Tap ratio")],
     [[0, 1, 2], [3, 6, 4], [5]], [fs("TAP", kind="tap", help="Tap the delay time")]),
 ped("luckycat", "Waving Cat", "TAPE-STYLE DELAY", "JHS Lucky Cat", P, (220, 60, 60), (255, 244, 230), (255, 214, 90),
     "cream", "poppins_b", "rays", "gloss", "tolex",
     "A tape-echo-style delay with tape wobble and saturation, a tone on the repeats, tap tempo and ratios.",
     [MIX(0.35), k("REPEATS", 0.35, help="Feedback"), k("TIME", 0.35, kind="ms", lo=40, hi=1200, log=True, help="Delay time"),
      k("RATE", 0.3, help="Wobble speed"), k("DEPTH", 0.3, help="Wobble depth"), k("TONE", 0.5, help="Repeats, dark to bright"),
      sw("RATIO", ["1/4", "1/8.", "1/8"], 0, help="Tap ratio")],
     [[0, 1, 2], [3, 6, 4], [5]], [fs("TAP", kind="tap", help="Tap the delay time")]),
 ped("milkman", "Dairy Run", "SLAPBACK + BOOST", "JHS Milkman", P, (236, 232, 220), (40, 60, 110), (90, 150, 230),
     "chicken", "poppins_bi", "stripes", "gloss", "wood",
     "A rockabilly slapback echo (40-400 ms) with a clean boost in front; LO-FI ages the repeats like an old tape.",
     [MIX(0.35), k("TIME", 0.3, kind="ms", lo=40, hi=400, log=True, help="Slap time"), k("REPEATS", 0.15, help="Feedback"),
      k("BOOST", 0.3, help="Clean boost before the echo"), sw("VOICE", ["CLEAN", "LO-FI"], 0, help="Clean or aged repeats")],
     [[0, 4, 1], [2, 3]]),
 ped("unicorn", "Narwhal", "PHOTOCELL VIBE", "JHS Unicorn", P, (80, 160, 190), (20, 30, 50), (255, 255, 255),
     "white", "lora_i", "waves", "anodized", "velvet",
     "The swirling four-stage photocell vibe of the late sixties: a lopsided lamp throb, CHORUS mixing the dry in, "
     "VIBRATO all wet.",
     [k("INTENSITY", 0.6, help="Depth"), k("SPEED", 0.35, kind="hz", lo=0.3, hi=10, log=True, help="Speed"), VOL(),
      sw("MODE", ["CHORUS", "VIBRATO"], 0, help="Chorus (with dry) or vibrato (wet only)")],
     [[0, 3, 1], [2]]),
 ped("emperor", "Regent", "ANALOG-STYLE CHORUS", "JHS Emperor", P, (110, 30, 60), (255, 230, 200), (255, 200, 100),
     "cream", "lora_b", "crown", "sparkle", "velvet",
     "A lush bucket-brigade chorus and vibrato with an EQ on the wet signal, a depth that goes from subtle to seasick, "
     "and tap tempo.",
     [VOL(), k("EQ", 0.5, help="Wet signal, dark to bright"), k("DEPTH", 0.5, help="Depth"),
      k("SPEED", 0.35, kind="hz", lo=0.1, hi=8, log=True, help="Speed"), sw("TYPE", ["CHORUS", "VIBRATO"], 0, help="Chorus or vibrato")],
     [[0, 4, 1], [2, 3]], [fs("TAP", kind="tap", help="Tap the speed")]),
 ped("tidewater", "Ebbtide", "TREMOLO", "JHS Tidewater", P, (30, 90, 110), (230, 250, 250), (120, 255, 230),
     "white", "poppins_b", "waves", "anodized", "stone",
     "A tremolo from smooth to choppy: the SHAPE morphs from sine to square, with tap tempo.",
     [VOL(), k("DEPTH", 0.6, help="Depth"), k("SPEED", 0.4, kind="hz", lo=0.5, hi=14, log=True, help="Speed"),
      k("SHAPE", 0.2, help="Sine to square")],
     [[0, 1], [2, 3]], [fs("TAP", kind="tap", help="Tap the speed")]),
 ped("springtank", "Coil Tank", "SPRING REVERB", "JHS Spring Tank", P, (36, 44, 40), (240, 230, 200), (255, 170, 80),
     "chicken", "poppins_bi", "coil", "hammer", "tolex",
     "A drippy, surfy three-spring tank like the old outboard reverb units: dwell into the springs, tone and mix.",
     [MIX(0.4), k("DWELL", 0.5, help="How hard the springs are hit (and how long they ring)"), TONE()],
     [[0, 1, 2]]),
 ped("lizardqueen", "Gila Queen", "OCTAVE FUZZ", "JHS Lizard Queen", P, (40, 110, 60), (250, 240, 200), (255, 120, 40),
     "black", "lora_b", "scales", "sparkle", "stone",
     "A ring-modulated-sounding octave-up fuzz: the OCTAVE knob blends in the upper octave, best on the neck pickup "
     "above the twelfth fret.",
     [VOL(), k("FUZZ", 0.6, help="Fuzz"), TONE(), k("OCTAVE", 0.6, help="Octave-up blend")],
     [[0, 1], [2, 3]]),
 ped("smiley", "Grin", "TWO-TRANSISTOR FUZZ", "JHS Smiley (Legends of Fuzz)", M, (220, 220, 210), (30, 30, 34), (220, 60, 60),
     "black", "poppins_b", "grin", "gloss", "carpet",
     "The round, two-knob sixties fuzz: cleans up with your guitar's volume, germanium (warm) or silicon (bright).",
     [VOL(), k("FUZZ", 0.7, help="Fuzz"), sw("TYPE", ["GE", "SI"], 0, help="Germanium or silicon transistors")],
     [[0, 1], [2]]),
 ped("bender", "Bentback", "THREE-TRANSISTOR FUZZ", "JHS Bender (Legends of Fuzz)", M, (60, 60, 66), (240, 220, 160), (255, 190, 60),
     "cream", "inter_x", "chevron", "hammer", "concrete",
     "The searing British three-transistor fuzz of the mid sixties: more gain and midrange bite than the two-knob "
     "fuzzes, with a tone control.",
     [k("LEVEL", 0.5, help="Output level"), k("ATTACK", 0.7, help="Fuzz"), TONE()],
     [[0, 1], [2]]),
 ped("hauntingmids", "Midnight Hollow", "MID-SWEEP EQ", "JHS Haunting Mids", P, (30, 26, 44), (230, 220, 255), (170, 120, 255),
     "white", "lora_i", "ghost", "matte", "velvet",
     "A sweepable midrange boost or cut with a level control: scoop it out, push it forward, or find a fixed-wah "
     "sweet spot.",
     [VOL(), k("MIDS", 0.6, help="Middle, cut to boost (15 dB)"), k("FREQ", 0.5, kind="hz", lo=200, hi=3000, log=True, help="Middle frequency"),
      sw("Q", ["WIDE", "NARROW"], 0, help="Width of the bump")],
     [[0, 3, 1], [2]]),
 ped("artificialblonde", "Peroxide", "VIBRATO", "JHS Artificial Blonde", P, (250, 220, 150), (60, 40, 40), (230, 80, 120),
     "white", "script", "petals", "gloss", "rug",
     "A true pitch vibrato from a gentle warble to a seasick bend, with a tone control on the wet signal.",
     [VOL(), k("RATE", 0.35, kind="hz", lo=0.2, hi=10, log=True, help="Speed"), k("DEPTH", 0.4, help="Depth"), TONE()],
     [[0, 1], [2, 3]]),
 ped("ringmod", "Halo Ring", "RING MODULATOR", "JHS 3 Series Ring Modulator", P, (210, 214, 220), (24, 24, 30), (60, 200, 255),
     "black", "inter_x", "rings", "brushed", "steel",
     "A ring modulator: your signal times a carrier, for bells, robots, dissonant sidebands and tremolo at low "
     "frequencies. Sine or square carrier.",
     [VOL(), k("FREQ", 0.45, kind="hz", lo=2, hi=2400, log=True, help="Carrier frequency"), MIX(0.6),
      sw("WAVE", ["SINE", "SQR"], 0, help="Carrier shape")],
     [[0, 3, 1], [2]]),
 ped("prestige", "Laurel", "CLEAN BOOST", "JHS Prestige", M, (24, 60, 120), (240, 236, 220), (255, 210, 110),
     "cream", "lora_i", "laurel", "anodized", "wood",
     "A clean, full boost with up to 20 dB of gain and a bright switch, voiced to push a tube amp.",
     [k("VOLUME", 0.45, help="Boost level"), sw("BRIGHT", ["OFF", "ON"], 0, help="A treble lift")],
     [[0], [1]]),
]

# ------------------------------------------------------------------------------------------------ the boutique set
B = [
 # ---- drives and boosts
 ped("kot", "Monarch", "DUAL TRANSPARENT OVERDRIVE", "Analogman King of Tone", T, (230, 226, 210), (40, 30, 24), (240, 190, 40),
     "chicken", "lora_b", "crown", "gloss", "wood",
     "Two of the famous blues-breaker style drives in one box, each with its own volume, drive and tone, and a "
     "switch for boost, overdrive or distortion clipping. The second side feeds the first.",
     [k("VOL 1", 0.5, help="Side 1 level"), k("DRIVE 1", 0.4, help="Side 1 gain"), k("TONE 1", 0.5, help="Side 1 tone"),
      sw("MODE 1", ["BOOST", "OD", "DIST"], 1, help="Side 1 clipping"),
      k("VOL 2", 0.5, help="Side 2 level"), k("DRIVE 2", 0.55, help="Side 2 gain"), k("TONE 2", 0.5, help="Side 2 tone"),
      sw("MODE 2", ["BOOST", "OD", "DIST"], 1, help="Side 2 clipping")],
     [[0, 1, 4, 5], [2, 3, 7, 6]], [fs("SIDE 1", on=1, help="Side 1 on/off"), fs("SIDE 2", on=0, help="Side 2 on/off")]),
 ped("timmy", "Timbre", "TRANSPARENT OVERDRIVE", "Paul Cochrane Timmy", M, (150, 196, 220), (20, 40, 60), (255, 255, 255),
     "white", "poppins_b", "dots", "anodized", "rug",
     "The famously transparent overdrive: GAIN and VOLUME with BASS and TREBLE cut controls (turn up to cut), and a "
     "clipping switch.",
     [k("GAIN", 0.4, help="Gain"), k("VOLUME", 0.5, help="Output level"), k("BASS", 0.3, help="Bass CUT before the drive"),
      k("TREBLE", 0.3, help="Treble CUT after it"), sw("CLIP", ["SYM", "ASYM", "MORE"], 0, help="Clipping: symmetric, asymmetric, more")],
     [[1, 0], [2, 4, 3]]),
 ped("zendrive", "Zenith", "DUMBLE-STYLE OVERDRIVE", "Hermida Zendrive", P, (230, 210, 160), (60, 40, 30), (180, 60, 40),
     "chicken", "lora_i", "enso", "gloss", "tolex",
     "Smooth, vocal, fat overdrive after the famous California boutique amp: VOICE sets the mid-hump and "
     "compression, TONE the top.",
     [VOL(), k("GAIN", 0.5, help="Gain"), TONE(), k("VOICE", 0.5, help="Character: tighter to fatter and more compressed")],
     [[0, 1], [2, 3]]),
 ped("sweethoney", "Clover Honey", "OVERDRIVE", "Mad Professor Sweet Honey Overdrive", P, (230, 170, 40), (60, 30, 10), (255, 246, 210),
     "cream", "lora_b", "hex", "gloss", "wood",
     "A touch-sensitive, low-to-medium gain overdrive that keeps chords clear; FOCUS sets where the midrange sits.",
     [VOL(), DRV(0.5), k("FOCUS", 0.5, help="Tone and mid focus")],
     [[0, 1], [2]]),
 ped("ocd", "Fixation", "OVERDRIVE / DISTORTION", "Fulltone OCD", P, (240, 236, 226), (30, 30, 30), (220, 40, 40),
     "black", "inter_x", "brush", "gloss", "concrete",
     "An amp-like overdrive with an obsessive amount of gain: MOSFET clipping, a tone, and HP (more open and loud) "
     "or LP (warmer, compressed).",
     [VOL(), DRV(0.5), TONE(), sw("MODE", ["LP", "HP"], 1, help="Low-peak or high-peak voicing")],
     [[0, 3, 1], [2]]),
 ped("epbooster", "Pocket Echo", "TAPE-PREAMP BOOST", "Xotic EP Booster", M, (200, 200, 206), (30, 30, 36), (255, 90, 60),
     "black", "inter_x", "reels", "brushed", "wood",
     "The preamp of a famous 1960s tape echo as a boost: up to 20 dB with a sweet, fat, slightly compressed top.",
     [k("BOOST", 0.4, help="Boost level"), sw("EQ", ["FLAT", "BRIGHT"], 0, help="Voicing (+3 dB, bright)")],
     [[0], [1]]),
 ped("bbpreamp", "Bluebird", "PREAMP OVERDRIVE", "Xotic BB Preamp", P, (40, 80, 160), (240, 240, 250), (255, 210, 80),
     "cream", "poppins_b", "bird", "anodized", "carpet",
     "A smooth, warm overdrive with a lot of headroom and an active two-band EQ (15 dB each way).",
     [VOL(), k("GAIN", 0.45, help="Gain"), k("TREBLE", 0.5, help="Treble +-15 dB"), k("BASS", 0.5, help="Bass +-15 dB")],
     [[0, 1], [2, 3]]),
 ped("benson", "Bento", "TUBE-AMP PREAMP", "Benson Preamp", P, (40, 46, 56), (236, 230, 220), (255, 160, 60),
     "black", "inter_x", "stripes", "powder", "tolex",
     "A pedal take on a small-shop tube amp's preamp: a clean boost, an edge-of-breakup drive and a fuzz voice, "
     "with bass and treble.",
     [VOL(), k("GAIN", 0.45, help="Gain"), k("TREBLE", 0.5, help="Treble"), k("BASS", 0.5, help="Bass"),
      sw("VOICE", ["CLEAN", "DRIVE", "FUZZ"], 1, help="Clean, drive or fuzz")],
     [[0, 4, 1], [2, 3]]),
 ped("janray", "Saturn Ray", "TRANSPARENT OVERDRIVE", "Vemuram Jan Ray", P, (190, 150, 90), (50, 30, 20), (255, 240, 210),
     "chicken", "lora_i", "orbit", "brass", "wood",
     "The sweet, low-gain drive that sounds like a cranked blackface combo: open, sparkly and dynamic.",
     [VOL(), k("GAIN", 0.4, help="Gain"), k("TREBLE", 0.5, help="Treble"), k("BASS", 0.5, help="Bass (inside the original)")],
     [[0, 1], [2, 3]]),
 ped("protein", "Amino", "DUAL OVERDRIVE", "Browne Amplification Protein", T, (60, 120, 90), (240, 240, 230), (110, 200, 255),
     "white", "poppins_bi", "split", "powder", "stone",
     "Two drives in one: a smooth, mid-forward green-box style drive and a more open, dumble-ish one, each on its "
     "own footswitch, the green into the blue.",
     [k("VOL G", 0.5, help="Green level"), k("DRIVE G", 0.4, help="Green gain"), k("TONE G", 0.5, help="Green tone"),
      k("VOL B", 0.5, help="Blue level"), k("DRIVE B", 0.45, help="Blue gain"), k("TONE B", 0.5, help="Blue tone"),
      sw("BITE", ["OFF", "ON"], 0, help="Blue side's treble bite")],
     [[0, 1, 6, 3, 4], [2, 5]], [fs("GREEN", on=1, help="Green on/off"), fs("BLUE", on=0, help="Blue on/off")]),
 ped("beod", "B-Engine", "BROWN-SOUND DISTORTION", "Friedman BE-OD", P, (30, 30, 34), (236, 236, 236), (240, 200, 90),
     "black", "inter_x", "grille", "matte", "carpet",
     "The high-gain hot-rodded British amp sound: tight and aggressive, with bass, treble, presence and a TIGHT "
     "control that trims the low end before the gain.",
     [VOL(), k("GAIN", 0.55, help="Gain"), k("BASS", 0.5, help="Bass"), k("TREBLE", 0.55, help="Treble"),
      k("PRESENCE", 0.5, help="Presence"), k("TIGHT", 0.5, help="Bass cut before the gain")],
     [[0, 1, 5], [2, 3, 4]]),
 ped("precision", "Bullseye", "PRECISION METAL DRIVE", "Horizon Devices Precision Drive", P, (24, 24, 26), (240, 240, 240), (200, 30, 30),
     "black_red", "inter_x", "target", "matte", "concrete",
     "The modern metal tightener: in front of a high-gain amp it cuts flub, adds attack and gain, with a built-in "
     "noise gate and a BRIGHT switch.",
     [VOL(), DRV(0.3), k("ATTACK", 0.5, help="Pick attack and low cut"), k("GATE", 0.3, help="Noise gate threshold (off at 0)"),
      sw("BRIGHT", ["OFF", "ON"], 0, help="Treble lift")],
     [[0, 4, 1], [2, 3]]),
 ped("revvg3", "Third Gear", "AMP DISTORTION", "Revv G3", P, (110, 60, 150), (240, 230, 255), (255, 255, 255),
     "white", "poppins_bi", "chevron", "anodized", "carpet",
     "The purple channel of a modern high-gain amp: thick, tight and saturated, with three levels of aggression.",
     [VOL(), k("GAIN", 0.6, help="Gain"), TONE(), sw("AGGRESS", ["LOW", "MID", "HIGH"], 1, help="Aggression: low end and gain structure")],
     [[0, 3, 1], [2]]),
 ped("fortin33", "Thirty-Three", "TIGHT BOOST + GATE", "Fortin 33 (and Zuul)", M, (20, 20, 22), (220, 220, 220), (255, 50, 50),
     "black_red", "mono", "target", "matte", "concrete",
     "A metal boost: a mid-forward, low-cut push for the front of a high-gain amp, with a TIGHT switch and a gate.",
     [k("GAIN", 0.5, help="Boost"), k("GATE", 0.3, help="Gate threshold (off at 0)"), sw("TIGHT", ["OFF", "ON"], 1, help="Extra low cut")],
     [[0, 1], [2]]),
 ped("b7k", "Hydrabass", "BASS PREAMP + DRIVE", "Darkglass Microtubes B7K Ultra", T, (36, 36, 40), (230, 230, 230), (90, 200, 255),
     "mini", "inter_x", "grille", "brushed", "stone",
     "The modern metal bass preamp: a drive blended with the clean low end, GRUNT (low drive) and ATTACK (top), and "
     "a four-band EQ.",
     [k("LEVEL", 0.5, help="Output level"), k("BLEND", 0.5, kind="pct", help="Clean to driven"), k("DRIVE", 0.5, help="Drive"),
      k("LOW", 0.5, help="Bass +-12 dB"), k("LO MIDS", 0.5, help="Low mids +-12 dB (500 Hz)"), k("HI MIDS", 0.5, help="High mids +-12 dB (1.5 kHz)"),
      k("TREBLE", 0.5, help="Treble +-12 dB"), sw("GRUNT", ["LO", "MID", "HI"], 1, help="Low end into the drive"),
      sw("ATTACK", ["CUT", "FLAT", "BOOST"], 1, help="Top end of the drive")],
     [[0, 1, 2], [7, 8], [3, 4, 5, 6]]),
 ped("alphaomega", "First and Last", "DUAL-MODE BASS DRIVE", "Darkglass Alpha Omega", T, (200, 200, 204), (24, 24, 28), (255, 70, 60),
     "black", "inter_x", "split", "brushed", "concrete",
     "A bass drive with two engines: ALPHA (aggressive, mid-forward) or OMEGA (smooth, thick), blended with the "
     "clean, and a three-band EQ.",
     [k("MASTER", 0.5, help="Output level"), k("BLEND", 0.5, kind="pct", help="Clean to driven"), k("DRIVE", 0.5, help="Drive"),
      k("BASS", 0.5, help="Bass"), k("MIDS", 0.5, help="Mids"), k("TREBLE", 0.5, help="Treble"),
      sw("MODE", ["ALPHA", "OMEGA"], 0, help="Drive engine")],
     [[0, 1, 2], [6], [3, 4, 5]]),
 ped("boxofrock", "Rock Crate", "BOOST + STACK DISTORTION", "ZVEX Box of Rock", T, (120, 80, 50), (255, 240, 220), (255, 210, 60),
     "black", "poppins_bi", "brush", "hammer", "wood",
     "Two pedals: a British-stack distortion (left) and a clean boost (right) after it on its own footswitch.",
     [VOL(), TONE(), DRV(0.55), k("BOOST", 0.45, help="Boost level")],
     [[0, 1, 2, 3]], [fs("DIST", on=1, help="Distortion on/off"), fs("BOOST", on=0, help="Boost on/off")]),
 ped("plumes", "Feathers", "SMALL-SIGNAL OVERDRIVE", "EarthQuaker Devices Plumes", P, (250, 214, 60), (40, 30, 10), (240, 90, 60),
     "black", "poppins_b", "feather", "gloss", "rug",
     "A green-box style overdrive with three clipping modes: 1 symmetrical LEDs (open), 2 op-amp only (clean "
     "headroom), 3 asymmetrical silicon (classic).",
     [k("LEVEL", 0.5, help="Output level"), TONE(), k("GAIN", 0.5, help="Gain"), sw("MODE", ["1", "2", "3"], 0, help="Clipping mode")],
     [[0, 3, 2], [1]]),
 ped("riverside", "Delta Drive", "MULTISTAGE DRIVE", "Strymon Riverside", L, (40, 70, 90), (230, 240, 245), (255, 200, 120),
     "skirt", "inter_x", "waves", "anodized", "wood",
     "A tube-amp-like drive from clean boost to high gain, with a three-band EQ, a PUSH mid boost and a gain range "
     "switch.",
     [k("DRIVE", 0.5, help="Gain"), k("BASS", 0.5, help="Bass"), k("MIDDLE", 0.5, help="Middle"), k("TREBLE", 0.5, help="Treble"),
      k("LEVEL", 0.5, help="Output level"), sw("PUSH", ["OFF", "ON"], 0, help="Mid boost"), sw("GAIN", ["LOW", "HIGH"], 0, help="Gain range")],
     [[0, 5, 1, 2, 3, 6, 4]]),
 ped("dls", "Little Lie", "HOT-RODDED PLEXI", "Catalinbread Dirty Little Secret", P, (150, 20, 30), (255, 230, 200), (255, 220, 140),
     "chicken", "lora_b", "stripes", "hammer", "tolex",
     "A modded plexi head in a box: super lead or super bass voicing, presence, bass and treble, gain and volume.",
     [VOL(), k("GAIN", 0.55, help="Gain"), k("PRESENCE", 0.5, help="Presence"), k("BASS", 0.5, help="Bass"), k("TREBLE", 0.5, help="Treble"),
      sw("MODE", ["LEAD", "BASS"], 0, help="Super lead or super bass voicing")],
     [[0, 5, 1], [2, 3, 4]]),
 ped("eras", "Epochs", "FIVE-STATE DISTORTION", "Walrus Audio Eras", P, (60, 40, 30), (240, 220, 190), (230, 140, 60),
     "cream", "lora_i", "strata", "sparkle", "stone",
     "A distortion with five clipping states (from tight to saggy to fuzzy) and a blend between the two most "
     "different, plus bass, treble and gain.",
     [VOL(), k("BLEND", 0.5, help="Mix between the two clipping paths"), k("GAIN", 0.5, help="Gain"),
      k("BASS", 0.5, help="Bass"), k("TREBLE", 0.5, help="Treble"),
      rot("MODE", ["1", "2", "3", "4", "5"], 2, help="1 Si, 2 Ge, 3 LED, 4 Si/Ge, 5 open")],
     [[0, 1, 2], [3, 5, 4]]),
 # ---- fuzzes
 ped("fuzzfactory", "Fuzz Foundry", "UNSTABLE FUZZ", "ZVEX Fuzz Factory", P, (200, 60, 30), (255, 240, 220), (255, 230, 80),
     "black", "mono", "gears", "hammer", "concrete",
     "The wild germanium fuzz with interacting controls: GATE and COMP starve it into sputters, velcro rips and "
     "squealing oscillation, STAB tames or unleashes it.",
     [VOL(), k("GATE", 0.7, help="Gate (and oscillation at low settings)"), k("COMP", 0.6, help="Compression / bias"),
      k("DRIVE", 0.8, help="Gain"), k("STAB", 0.9, help="Stability: low settings let it squeal")],
     [[0, 1, 2], [3, 4]]),
 ped("sunface", "Sunflower", "GERMANIUM FUZZ", "Analogman Sun Face", P, (250, 200, 40), (60, 30, 10), (220, 60, 30),
     "black", "poppins_b", "sun", "gloss", "carpet",
     "A hand-built two-transistor fuzz with a bias knob: smooth and creamy at the right bias, spitty and gated as "
     "you starve it. Cleans up with your guitar volume.",
     [VOL(), k("FUZZ", 0.7, help="Fuzz"), k("BIAS", 0.5, help="Transistor bias: low starves it"), sw("TYPE", ["GE", "SI"], 0, help="Germanium or silicon")],
     [[0, 1], [2, 3]]),
 ped("hoof", "Hoofbeat", "HYBRID FUZZ", "EarthQuaker Devices Hoof", P, (40, 90, 50), (240, 240, 220), (255, 210, 80),
     "black", "lora_b", "hoof", "powder", "wood",
     "A germanium-and-silicon muff-style fuzz with a SHIFT control that moves the mid scoop, and a smooth or fuzz "
     "switch.",
     [k("LEVEL", 0.5, help="Output level"), k("FUZZ", 0.6, help="Fuzz"), k("SHIFT", 0.5, help="Moves the mid frequency"), TONE(),
      sw("MODE", ["SMOOTH", "FUZZ"], 1, help="Smoother or fuzzier")],
     [[0, 4, 1], [2, 3]]),
 ped("hizumitas", "Ashen Wall", "WALL-OF-SOUND FUZZ", "EarthQuaker Devices Hizumitas", P, (60, 60, 70), (230, 230, 240), (220, 60, 160),
     "white", "script", "petals", "matte", "velvet",
     "A huge, doomy, sustaining fuzz after a famous drone guitarist's modified seventies muff: thick, mid-heavy "
     "and endless.",
     [VOL(), k("SUSTAIN", 0.7, help="Fuzz"), TONE(0.4)],
     [[0, 1], [2]]),
 ped("life", "Monolith", "OCTAVE DOOM DISTORTION", "EarthQuaker Devices Sunn O))) Life Pedal", P, (20, 20, 20), (220, 220, 220), (255, 255, 255),
     "black", "inter_x", "monolith", "matte", "concrete",
     "A distortion and an octave-up fuzz for huge drone and doom: the octave blends in, the distortion stacks on, a "
     "tone and a tight/open switch.",
     [k("LEVEL", 0.5, help="Output level"), k("DIST", 0.7, help="Distortion"), k("OCTAVE", 0.5, help="Octave-up fuzz blend"), TONE(0.45),
      sw("LOWS", ["TIGHT", "OPEN"], 1, help="Low end")],
     [[0, 4, 1], [2, 3]]),
 ped("fuzzwar", "Warfront", "HIGH-GAIN FUZZ", "Death By Audio Fuzz War", P, (220, 220, 210), (20, 20, 20), (220, 30, 30),
     "black_red", "mono", "bolt", "gloss", "concrete",
     "A vicious, loud and saturated fuzz with a huge tone sweep from bass-heavy to piercing.",
     [VOL(), TONE(), k("FUZZ", 0.7, help="Fuzz")],
     [[0, 1, 2]]),
 ped("interstellar", "Starbound", "SPACE OVERDRIVER", "Death By Audio Interstellar Overdriver", P, (30, 30, 60), (230, 230, 255), (255, 120, 200),
     "white", "mono", "stars", "sparkle", "velvet",
     "A thick, rich overdrive that goes to fuzz, with bass and treble controls and a lot of headroom.",
     [VOL(), DRV(0.5), k("BASS", 0.5, help="Bass"), k("TREBLE", 0.5, help="Treble")],
     [[0, 1], [2, 3]]),
 ped("swollenpickle", "Pickle Jar", "SCOOPED FUZZ", "Way Huge Swollen Pickle", P, (100, 140, 40), (250, 250, 220), (255, 230, 120),
     "cream", "poppins_bi", "drip", "gloss", "rug",
     "A huge, modern muff-style fuzz with a SCOOP (mid depth) and CRUNCH (clipping) beside the usual three knobs.",
     [k("LOUDNESS", 0.5, help="Output level"), k("SUSTAIN", 0.65, help="Fuzz"), k("FILTER", 0.5, help="Tone"),
      k("SCOOP", 0.5, help="Mid scoop depth"), k("CRUNCH", 0.5, help="Clipping: smooth to crunchy")],
     [[0, 1, 2], [3, 4]]),
 ped("pharaoh", "Sphinx", "DOOM FUZZ", "Black Arts Toneworks Pharaoh", P, (150, 120, 60), (30, 20, 10), (240, 210, 120),
     "black", "lora_b", "eye", "brass", "stone",
     "A massive, dark muff-style fuzz for doom and stoner rock with a separate bass control.",
     [VOL(), TONE(0.45), k("FUZZ", 0.7, help="Fuzz"), k("BASS", 0.6, help="Bass")],
     [[0, 1], [2, 3]]),
 ped("hailsatan", "Hellgate", "METAL FUZZ / DISTORTION", "Abominable Electronics Hail Satan", P, (20, 20, 20), (230, 30, 30), (230, 30, 30),
     "black_red", "script", "pentacle", "matte", "concrete",
     "A filthy, high-gain fuzz-distortion for death and black metal: gain, tone, volume and a contour switch.",
     [VOL(), k("GAIN", 0.7, help="Gain"), TONE(), sw("CONTOUR", ["SCOOP", "FLAT", "MID"], 0, help="Mid contour")],
     [[0, 3, 1], [2]]),
 ped("unpleasant", "Rude Awakening", "GATED BIAS FUZZ", "Fairfield Circuitry The Unpleasant Surprise", P, (220, 210, 190), (40, 30, 24), (220, 90, 50),
     "chicken", "lora_i", "drip", "gloss", "wood",
     "A broken-sounding fuzz: a bias that starves it into sputters and an envelope that opens it with your picking, "
     "a filter and a range switch.",
     [VOL(), k("FILTER", 0.5, help="Tone"), k("GAIN", 0.6, help="Gain"), k("BIAS", 0.5, help="Starves the transistors"),
      sw("RANGE", ["LO", "HI"], 0, help="Gain range")],
     [[0, 4, 1], [2, 3]]),
 ped("stonk", "Gobstopper", "MUFF-TONE BENDER", "Benson Stonk Box", P, (230, 120, 160), (40, 20, 30), (255, 240, 200),
     "white", "poppins_b", "dots", "gloss", "rug",
     "A three-transistor British fuzz with a big-muff style tone stack: biting and gnarly, with a wide tone range.",
     [VOL(), k("FUZZ", 0.65, help="Fuzz"), TONE()],
     [[0, 1], [2]]),
 ped("octahive", "Swarm Octave", "HIGH-GAIN OCTAVE FUZZ", "Beetronics Octahive", P, (60, 40, 20), (255, 220, 120), (255, 180, 40),
     "cream", "poppins_bi", "hex", "brass", "wood",
     "A high-gain fuzz with an analog octave up you can switch in, and treble and bass controls.",
     [VOL(), k("GAIN", 0.6, help="Gain"), k("TREBLE", 0.5, help="Treble"), k("BASS", 0.5, help="Bass"), sw("OCTAVE", ["OFF", "ON"], 1, help="Octave up")],
     [[0, 4, 1], [2, 3]]),
 # ---- modulation
 ped("julia", "Juniper", "ANALOG-STYLE CHORUS / VIBRATO", "Walrus Audio Julia", P, (190, 210, 230), (30, 40, 60), (255, 120, 140),
     "white", "lora_i", "petals", "gloss", "velvet",
     "A lush chorus and vibrato with LAG (the base delay) and a D-C-V knob that blends from dry to chorus to vibrato, "
     "with sine, triangle or random LFOs.",
     [k("RATE", 0.3, kind="hz", lo=0.05, hi=8, log=True, help="LFO speed"), k("DEPTH", 0.5, help="LFO depth"),
      k("LAG", 0.4, help="Base delay: chorus to slapback-ish doubling"), k("D-C-V", 0.5, help="Dry, chorus, vibrato blend"),
      sw("WAVE", ["TRI", "SINE", "RND"], 1, help="LFO shape")],
     [[0, 4, 1], [2, 3]]),
 ped("monument", "Obelisk", "HARMONIC TAP TREMOLO", "Walrus Audio Monument", P, (40, 50, 60), (230, 230, 220), (255, 190, 80),
     "cream", "inter_x", "monolith", "powder", "stone",
     "A tremolo with five waveforms (sine, square, triangle, ramp and harmonic) and tap tempo with divisions.",
     [VOL(), k("DEPTH", 0.6, help="Depth"), k("RATE", 0.4, kind="hz", lo=0.5, hi=12, log=True, help="Speed"),
      rot("WAVE", ["SINE", "SQR", "TRI", "RAMP", "HARM"], 0, help="Shape: sine, square, triangle, ramp, harmonic"),
      sw("DIV", ["1/4", "1/8", "1/8T"], 0, help="Tap division")],
     [[0, 1, 2], [3, 4]], [fs("TAP", kind="tap", help="Tap the speed")]),
 ped("seamachine", "Undertow", "SUPER CHORUS", "EarthQuaker Devices Sea Machine", P, (20, 70, 90), (220, 250, 255), (120, 255, 220),
     "white", "poppins_b", "waves", "anodized", "velvet",
     "A thick, wobbly chorus with a DIMENSION delay, WARP to bend the shape and SHIFT for the regen pitch.",
     [k("DEPTH", 0.5, help="Depth"), k("RATE", 0.35, kind="hz", lo=0.05, hi=8, log=True, help="Speed"), k("DIMEN", 0.4, help="Base delay"),
      k("WARP", 0.3, help="Bends the LFO shape"), k("SHIFT", 0.3, help="Feedback regeneration"), MIX(0.5)],
     [[0, 1, 2], [3, 4, 5]]),
 ped("rainbow", "Prismatic", "POLYPHONIC PITCH MODULATOR", "EarthQuaker Devices Rainbow Machine", P, (60, 30, 110), (255, 240, 255), (255, 220, 60),
     "white", "poppins_bi", "prism", "sparkle", "velvet",
     "Warbly, melting pitch: a pitch shifter (PITCH) with a second, modulated voice and regenerating feedback "
     "(MAGIC). Hold the footswitch to flood it.",
     [k("TRACKING", 0.4, help="Speed of the pitch modulation"), k("PITCH", 0.5, help="Pitch of the main voice: -1 oct to +1 oct"),
      k("PRIMARY", 0.6, help="Main voice level"), k("SECOND", 0.4, help="Second voice level"), k("TONE", 0.6, help="Brightness"),
      k("MAGIC", 0.3, help="Regeneration")],
     [[0, 1, 2], [3, 4, 5]], [fs("MAGIC", help="Latching: regeneration to the edge")]),
 ped("grandorbiter", "Gravity Well", "PHASER", "EarthQuaker Devices Grand Orbiter", P, (200, 60, 30), (255, 240, 220), (255, 220, 120),
     "cream", "lora_b", "orbit", "sparkle", "carpet",
     "A big, deep phaser with four, six or eight stages, feedback for the vowel and a width that goes from a slow "
     "swirl to a full throb.",
     [k("RATE", 0.3, kind="hz", lo=0.05, hi=8, log=True, help="Speed"), k("WIDTH", 0.6, help="Sweep width"), k("FDBK", 0.4, help="Feedback"),
      MIX(0.5), sw("STAGES", ["4", "6", "8"], 1, help="Phase stages")],
     [[0, 4, 1], [2, 3]]),
 ped("shallowwater", "Shoreline", "K-FIELD MODULATOR", "Fairfield Circuitry Shallow Water", P, (40, 100, 120), (240, 250, 250), (255, 200, 120),
     "chicken", "lora_i", "ripples2", "gloss", "wood",
     "Random, seasick pitch wobble like a warped record, followed by a low-pass gate that your picking opens and "
     "closes.",
     [k("RATE", 0.3, help="Speed of the random wobble"), k("WIDTH", 0.4, help="Depth"), k("LPF", 0.6, help="Low-pass cutoff"),
      k("DAMP", 0.3, help="Low-pass resonance"), k("SENS", 0.4, help="How much picking opens the low-pass gate"),
      sw("MODE", ["WOB", "LPG"], 0, help="Wobble only, or with the gate")],
     [[0, 1, 2], [3, 5, 4]]),
 ped("lex", "Rotunda", "ROTARY SPEAKER", "Strymon Lex", L, (90, 50, 30), (250, 236, 210), (255, 190, 90),
     "skirt", "lora_b", "wood_grille", "gloss", "carpet",
     "A rotating horn and drum: a tube preamp drive, the horn level, how far the mics are, the fast speed and the "
     "speed-up time. The footswitch flips slow and fast.",
     [k("DRIVE", 0.3, help="Preamp drive"), k("HORN", 0.5, help="Horn vs drum level"), k("MIC DIST", 0.4, help="Mic distance: close and wide to far"),
      k("SPEED", 0.5, help="Fast speed"), k("ACCEL", 0.5, help="Speed-up and slow-down time")],
     [[0, 1, 2, 3, 4]], [fs("FAST", help="Latching: slow or fast")]),
 ped("flint", "Tinder", "TREMOLO + REVERB", "Strymon Flint", L, (140, 30, 30), (255, 236, 220), (255, 200, 120),
     "skirt", "lora_b", "flame2", "powder", "tolex",
     "Three vintage tremolos (harmonic, power tube, bias) and three reverbs (spring, plate, hall), each on its own "
     "footswitch.",
     [k("SPEED", 0.4, kind="hz", lo=0.5, hi=12, log=True, help="Trem speed"), k("INTENS", 0.5, help="Trem depth"),
      sw("TREM", ["HARM", "TUBE", "BIAS"], 0, help="Tremolo: harmonic, power tube or bias"),
      sw("REVERB", ["SPRING", "PLATE", "HALL"], 0, help="Reverb: spring, plate or hall"), k("COLOR", 0.5, help="Reverb tone"),
      k("DECAY", 0.5, help="Reverb decay"), MIX(0.35, "MIX")],
     [[0, 1, 2, 3, 5, 4, 6]], [fs("TREM", on=1, help="Tremolo on/off"), fs("REVERB", on=1, help="Reverb on/off")]),
 ped("larva", "Chrysalis", "MORPHING PHASER", "Beetronics Larva", P, (80, 150, 60), (250, 250, 230), (255, 230, 120),
     "cream", "lora_i", "larva", "gloss", "wood",
     "A phaser that morphs from vintage four-stage swoosh to a deep twelve-stage throb; RESO for the vowel.",
     [k("RATE", 0.3, kind="hz", lo=0.05, hi=8, log=True, help="Speed"), k("DEPTH", 0.6, help="Sweep depth"), k("MORPH", 0.4, help="4 to 12 stages"),
      k("RESO", 0.4, help="Feedback"), MIX(0.5)],
     [[0, 1, 2], [3, 4]]),
 ped("mutron", "Bloomfilter", "ENVELOPE FILTER", "Musitronics Mu-Tron III", T, (40, 40, 44), (240, 230, 210), (255, 140, 60),
     "skirt", "inter_x", "lanes2", "brushed", "carpet",
     "The classic funk auto-wah: your picking sweeps a resonant filter up (or down), low, band or high pass, in a "
     "low or high range.",
     [k("GAIN", 0.5, help="How hard picking drives the sweep"), k("PEAK", 0.6, help="Resonance"),
      sw("MODE", ["LP", "BP", "HP"], 1, help="Filter type"), sw("RANGE", ["LO", "HI"], 0, help="Sweep range"),
      sw("DRIVE", ["UP", "DOWN"], 0, help="Sweep direction")],
     [[0, 1], [2, 3, 4]]),
 ped("supatrem", "Slicer", "OPTICAL TREMOLO", "Fulltone Supa-Trem", P, (240, 236, 226), (30, 30, 30), (240, 60, 60),
     "black", "inter_x", "stripes", "gloss", "tolex",
     "A smooth optical tremolo like a fifties amp, or a hard on/off chop with the SOFT/HARD switch.",
     [VOL(), k("SPEED", 0.4, kind="hz", lo=0.5, hi=12, log=True, help="Speed"), k("DEPTH", 0.7, help="Depth"),
      sw("SHAPE", ["SOFT", "HARD"], 0, help="Smooth or chopped")],
     [[0, 3, 1], [2]]),
 ped("somersault", "Cartwheel", "LO-FI MODULATOR", "Caroline Guitar Company Somersault", P, (236, 210, 120), (40, 30, 20), (230, 80, 60),
     "chicken", "poppins_b", "spiral", "gloss", "rug",
     "A dirty, wobbly bucket-brigade chorus and vibrato with GRIT that ages and saturates it like a worn tape.",
     [k("RATE", 0.3, kind="hz", lo=0.05, hi=8, log=True, help="Speed"), k("DEPTH", 0.5, help="Depth"), k("GRIT", 0.4, help="Lo-fi saturation and noise"),
      MIX(0.5), sw("MODE", ["CHO", "VIB"], 0, help="Chorus or vibrato")],
     [[0, 4, 1], [2, 3]]),
 ped("count5", "Five Count", "PLAYBACK SAMPLER", "Montreal Assembly Count to 5", L, (230, 230, 230), (20, 20, 20), (255, 60, 120),
     "black", "mono", "grid", "matte", "concrete",
     "A live sampler that keeps re-playing what you played: forward, reverse, double speed, half speed or glitched, "
     "with a window length and a feedback that stacks layers.",
     [rot("MODE", ["FWD", "REV", "DOUBLE", "HALF", "GLITCH"], 1, help="Playback"), k("WINDOW", 0.5, kind="ms", lo=80, hi=2000, log=True, help="Sample length"),
      k("SPEED", 0.5, kind="x", lo=0.5, hi=2.0, log=True, help="Playback speed fine tune"), k("FEEDBACK", 0.3, help="Layers"), MIX(0.5, "BLEND")],
     [[0, 1, 2, 3, 4]], [fs("HOLD", help="Latching: freezes the window")]),
 # ---- delays
 ped("elcap", "Iron Spool", "TAPE ECHO", "Strymon El Capistan", L, (60, 70, 60), (240, 236, 210), (255, 190, 90),
     "skirt", "lora_b", "reels", "hammer", "wood",
     "A fixed, multi or sound-on-sound head tape echo, with wow and flutter, tape age, and tap tempo.",
     [k("TIME", 0.35, kind="ms", lo=40, hi=1500, log=True, help="Delay time"), MIX(0.35), k("REPEATS", 0.4, help="Feedback"),
      k("WOW&FLUT", 0.3, help="Tape wobble"), k("AGE", 0.35, help="Tape age: darker and dirtier"),
      sw("HEAD", ["FIXED", "MULTI", "SOS"], 0, help="Fixed head, multi-head, or sound-on-sound (long, endless)")],
     [[0, 1, 2, 5, 3, 4]], [fs("TAP", kind="tap", help="Tap the delay time")]),
 ped("belle", "Belle Echo", "TAPE-ECHO PREAMP + ECHO", "Catalinbread Belle Epoch", P, (40, 60, 70), (236, 232, 210), (255, 140, 90),
     "cream", "lora_i", "reels", "hammer", "tolex",
     "The famous transistor tape echo: its preamp warmth on everything, a dark, wobbly, saturating echo; REC LEVEL "
     "drives the tape.",
     [k("DELAY", 0.4, kind="ms", lo=80, hi=750, log=True, help="Delay time"), MIX(0.35, "ECHO"), k("SUSTAIN", 0.4, help="Repeats"),
      k("REC LEVEL", 0.4, help="Tape drive"), k("MOD", 0.3, help="Wow and flutter")],
     [[0, 1, 2], [3, 4]]),
 ped("meetmaude", "Matron", "ANALOG DELAY", "Fairfield Circuitry Meet Maude", P, (190, 180, 160), (40, 40, 40), (200, 50, 40),
     "chicken", "lora_b", "lace", "gloss", "rug",
     "A dark, characterful bucket-brigade delay with a filter in the loop and a slow modulation; feedback past noon "
     "runs away.",
     [k("DELAY", 0.4, kind="ms", lo=30, hi=600, log=True, help="Delay time"), k("FEEDBACK", 0.45, help="Repeats (oscillates past 3/4)"),
      MIX(0.4), k("MOD", 0.3, help="Modulation depth"), k("FILTER", 0.5, help="Repeat tone")],
     [[0, 1, 2], [3, 4]]),
 ped("blackfountain", "Oil Well", "OIL-CAN DELAY", "Old Blood Noise Endeavors Black Fountain", P, (24, 24, 30), (230, 230, 230), (255, 170, 40),
     "white", "poppins_bi", "drip", "matte", "concrete",
     "An oil-can style delay: smeared, wobbling, liquid repeats from a slow throb to a fast chorus, with a "
     "vibrato or pitch-bending alternate mode.",
     [k("TIME", 0.4, kind="ms", lo=40, hi=1000, log=True, help="Delay time"), k("FEEDBACK", 0.45, help="Repeats"), MIX(0.4),
      k("RATE", 0.4, help="Oil wobble speed"), k("DEPTH", 0.4, help="Oil wobble depth"), sw("VOICE", ["OIL", "VIB", "BEND"], 0, help="Oil can, vibrato or bend")],
     [[0, 1, 2], [3, 5, 4]]),
 ped("echodream", "Daydream Echo", "DELAY + FUZZ", "Death By Audio Echo Dream 2", P, (30, 30, 30), (240, 240, 240), (120, 255, 120),
     "white", "mono", "grid", "matte", "concrete",
     "A delay with a dirty side: modulated, filtered repeats with a fuzz you can push in front for broken, "
     "shoegaze echoes.",
     [k("TIME", 0.4, kind="ms", lo=40, hi=1000, log=True, help="Delay time"), k("REGEN", 0.45, help="Repeats"), MIX(0.45),
      k("MOD", 0.3, help="Modulation"), k("FILTER", 0.5, help="Repeat tone"), k("FUZZ", 0.3, help="Fuzz before the delay")],
     [[0, 1, 2], [3, 4, 5]]),
 ped("avalanche", "Snowslide", "STEREO DELAY + REVERB", "EarthQuaker Devices Avalanche Run", L, (230, 236, 246), (20, 30, 60), (90, 140, 255),
     "white", "poppins_b", "peaks", "gloss", "stone",
     "A big stereo delay with a reverb after it: normal, reverse or swell, a tone, repeats into oscillation, and "
     "tap tempo.",
     [k("TIME", 0.4, kind="ms", lo=40, hi=2000, log=True, help="Delay time"), k("REPEATS", 0.4, help="Feedback"), MIX(0.35),
      k("TONE", 0.5, help="Delay tone"), k("REVERB", 0.3, help="Reverb amount"), sw("MODE", ["NORM", "REV", "SWELL"], 0, help="Delay mode")],
     [[0, 1, 2, 5, 3, 4]], [fs("TAP", kind="tap", help="Tap the delay time")]),
 ped("thermae", "Hot Spring", "ANALOG DELAY + PITCH", "Chase Bliss Thermae", W, (230, 120, 60), (40, 20, 10), (255, 240, 200),
     "black", "inter_x", "spiral", "gloss", "wood",
     "A delay whose repeats step through two pitch intervals with a glide between them: melodies, octave "
     "cascades and slides out of every note.",
     [MIX(0.4), k("LAG", 0.3, help="Glide time between intervals"), k("REGEN", 0.4, help="Repeats"),
      k("TIME", 0.4, kind="ms", lo=40, hi=1500, log=True, help="Delay time"),
      rot("INT 1", ["-12", "-7", "-5", "0", "+5", "+7", "+12"], 6, help="First interval, semitones"),
      rot("INT 2", ["-12", "-7", "-5", "0", "+5", "+7", "+12"], 3, help="Second interval, semitones"),
      sw("DIV", ["1/1", "1/2", "1/4"], 0, help="How often it steps")],
     [[0, 1, 2, 3], [4, 6, 5]]),
 ped("polymoon", "Many Moons", "SUPER-MODULATED DELAY", "Meris Polymoon", L, (30, 30, 50), (220, 220, 255), (200, 160, 255),
     "mini", "inter_x", "moons2", "anodized", "velvet",
     "A cascade of modulated delays: DIMENSION spreads them into a dense, swirling cloud, the phaser and flanger "
     "colour the repeats, and tap tempo.",
     [k("TIME", 0.4, kind="ms", lo=40, hi=1500, log=True, help="Delay time"), k("FEEDBACK", 0.4, help="Repeats"), MIX(0.45),
      k("DIMEN", 0.5, help="Spreads the cascade"), k("MOD", 0.4, help="Phaser / flanger depth"), k("TONE", 0.55, help="Repeat tone")],
     [[0, 1, 2, 3, 4, 5]], [fs("TAP", kind="tap", help="Tap the delay time")]),
 ped("tensor", "Tensile", "TAPE MANIPULATOR", "Red Panda Tensor", P, (220, 220, 220), (20, 20, 20), (255, 80, 60),
     "black", "mono", "tape", "brushed", "concrete",
     "Live tape tricks: speed and pitch changes, a stuttering time, reverse, and HOLD to freeze a loop and warp it.",
     [k("SPEED", 0.5, kind="x", lo=0.5, hi=2.0, log=True, help="Playback speed (and pitch)"), k("TIME", 0.4, kind="ms", lo=50, hi=1500, log=True, help="Buffer length"),
      MIX(0.5, "BLEND"), k("CHOP", 0.0, help="Random stutter")],
     [[0, 1], [2, 3]], [fs("HOLD", help="Latching: freeze the loop"), fs("REVERSE", help="Latching: play it backwards")]),
 ped("genloss", "Tracking Error", "VHS TAPE DEGRADER", "Chase Bliss Generation Loss", W, (50, 50, 56), (230, 230, 230), (255, 90, 80),
     "black", "mono", "tape", "matte", "rug",
     "Your signal as a worn videotape: slow wow, fast flutter, saturation, dropouts and a bandwidth loss with each "
     "generation, with the dry blended back in.",
     [k("WOW", 0.4, help="Slow pitch drift"), k("FLUTTER", 0.3, help="Fast wobble"), k("SATURATE", 0.4, help="Tape saturation"),
      k("FAILURE", 0.2, help="Dropouts and crinkle"), k("GEN", 0.4, help="Generation loss (bandwidth, hiss)"), k("DRY", 0.0, help="Dry signal")],
     [[0, 1, 2], [3, 4, 5]]),
 ped("ghostecho", "Phantom Room", "VINTAGE REVERB", "EarthQuaker Devices Ghost Echo", P, (220, 220, 230), (30, 30, 50), (120, 160, 255),
     "black", "lora_i", "ghost", "gloss", "velvet",
     "A vintage-voiced reverb with a slapback in its bloom: DWELL for length and density, BLEND for mix.",
     [VOL(), k("DWELL", 0.5, help="Length and density"), k("BLEND", 0.4, help="Dry to wet")],
     [[0, 1, 2]]),
 # ---- reverbs
 ped("bluesky", "Open Sky", "STUDIO REVERB", "Strymon blueSky", L, (40, 80, 140), (230, 240, 255), (180, 220, 255),
     "skirt", "inter_x", "clouds", "anodized", "stone",
     "Room, spring or plate in normal, modulated or shimmer, with pre-delay and low and high damping.",
     [k("DECAY", 0.5, help="Decay"), k("PRE-DLY", 0.2, kind="ms", lo=0, hi=300, help="Pre-delay"), MIX(0.35),
      k("LOW DAMP", 0.5, help="Low end of the tail"), k("HI DAMP", 0.5, help="Top end of the tail"),
      sw("TYPE", ["ROOM", "SPRING", "PLATE"], 2, help="Reverb type"), sw("MOD", ["NORM", "MOD", "SHIM"], 0, help="Normal, modulated or shimmer")],
     [[0, 1, 5, 2, 6, 3, 4]]),
 ped("cloudburst", "Cumulus", "AMBIENT REVERB", "Strymon Cloudburst", L, (210, 220, 230), (40, 50, 70), (100, 160, 230),
     "skirt", "lora_i", "clouds", "gloss", "wood",
     "A huge, smooth ambient reverb with an ENSEMBLE that sings with your notes, and a slow modulation.",
     [MIX(0.4), k("DECAY", 0.6, help="Decay"), TONE(), k("PRE-DLY", 0.2, kind="ms", lo=0, hi=300, help="Pre-delay"),
      k("ENSEMBLE", 0.3, help="Harmonic ensemble"), k("MOD", 0.3, help="Modulation")],
     [[0, 1, 2, 3, 4, 5]]),
 ped("mercury7", "Quicksilver", "SPACE REVERB", "Meris Mercury7", L, (160, 170, 180), (20, 24, 30), (255, 140, 40),
     "mini", "inter_x", "planet", "brushed", "concrete",
     "A vast, cinematic reverb with a pitch vector (octaves and fifths in the tail), modulation and hi/lo filters. "
     "SWELL fades in the attack.",
     [k("SPACE", 0.6, help="Decay"), k("MODULATE", 0.3, help="Modulation"), MIX(0.45), k("LO FREQ", 0.5, help="Low end of the tail"),
      k("PITCH", 0.5, help="Pitch vector: down (an octave), off at noon, up (octave and fifth)"), k("HI FREQ", 0.6, help="Top end of the tail"),
      sw("ALGO", ["PLATE", "CATHED"], 1, help="Ultraplate or cathedra")],
     [[0, 1, 2, 6], [3, 4, 5]], [fs("SWELL", help="Latching: a slow swell on every note")]),
 ped("afterneath", "Netherwing", "OTHERWORLDLY REVERB", "EarthQuaker Devices Afterneath", P, (30, 60, 50), (230, 255, 240), (120, 255, 200),
     "white", "poppins_bi", "wing", "anodized", "velvet",
     "A cavernous reverb made of a swarm of short delays: DRAG spreads them in time (and pitch-bends when moved), "
     "REFLECT feeds it back.",
     [k("LENGTH", 0.5, help="Decay"), k("DIFFUSE", 0.5, help="How smeared"), k("DAMPEN", 0.5, help="Tone"),
      k("DRAG", 0.4, help="Spread of the delays"), k("REFLECT", 0.4, help="Feedback"), MIX(0.45)],
     [[0, 1, 2], [3, 4, 5]]),
 ped("slo", "Slow Bloom", "MULTI-TEXTURE REVERB", "Walrus Audio Slo", P, (80, 140, 120), (240, 250, 240), (255, 220, 180),
     "cream", "lora_i", "petals", "gloss", "wood",
     "A slow, ambient reverb in three modes: DARK (an octave down in the tail), RISE (swelling) and DREAM (a low-"
     "pass sweep). SUSTAIN holds it.",
     [k("DECAY", 0.6, help="Decay"), k("FILTER", 0.5, help="Tone"), MIX(0.45), k("DEPTH", 0.4, help="Modulation (dark, dream) or rise time"),
      sw("MODE", ["DARK", "RISE", "DREAM"], 0, help="Reverb mode")],
     [[0, 4, 1], [2, 3]], [fs("SUSTAIN", help="Latching: endless tails")]),
 ped("darkworld", "Umbra Duo", "DUAL REVERB", "Chase Bliss Dark World", W, (30, 30, 40), (230, 230, 240), (200, 120, 255),
     "black", "lora_i", "moons2", "matte", "velvet",
     "Two reverbs in one: DARK (modulated, shimmer or black hole) and WORLD (hall, plate or spring), in series or "
     "parallel.",
     [k("DECAY", 0.55, help="Decay"), MIX(0.45), k("DWELL", 0.5, help="Input to the reverbs"), k("MODIFY", 0.4, help="Mod or shimmer depth"),
      TONE(), k("PRE-DLY", 0.1, kind="ms", lo=0, hi=300, help="Pre-delay"),
      sw("DARK", ["MOD", "SHIM", "BLACK"], 0, help="Dark reverb"), sw("WORLD", ["HALL", "PLATE", "SPRING"], 0, help="World reverb"),
      sw("ROUTE", ["D>W", "PAR", "W>D"], 0, help="Series or parallel")],
     [[0, 1, 2, 3, 4, 5], [6, 8, 7]]),
 ped("darkstar", "Event Horizon", "PAD REVERB", "Old Blood Noise Endeavors Dark Star", P, (16, 16, 24), (220, 220, 255), (255, 200, 120),
     "white", "lora_i", "planet", "sparkle", "velvet",
     "A pad reverb with two pitch-shifted voices in its tail (octaves, fifths, detune) and a filter: dark, swelling, "
     "synthy. HOLD freezes it.",
     [MIX(0.45), k("DECAY", 0.6, help="Decay"), k("FILTER", 0.5, help="Low-pass on the tail"),
      k("PITCH 1", 0.5, help="Voice 1: -1 octave, off at noon, +1 octave"), k("PITCH 2", 0.5, help="Voice 2: -1 octave .. +1 octave")],
     [[0, 1, 2], [3, 4]], [fs("HOLD", help="Latching: freeze")]),
 ped("immerse", "Submerge", "STEREO REVERB", "Neunaber Immerse", P, (30, 80, 120), (230, 245, 255), (255, 230, 150),
     "white", "poppins_b", "ripples2", "anodized", "stone",
     "A clean, dense studio reverb in eight flavours: wet, sustain, echo, spring, plate, hall, detune and shimmer.",
     [MIX(0.4), k("DEPTH", 0.5, help="Decay"), TONE(), rot("MODE", ["WET", "SUST", "ECHO", "SPRING", "PLATE", "HALL", "DETUNE", "SHIM"], 5, help="Reverb type")],
     [[0, 3, 1], [2]]),
 ped("supermoon", "Perigee", "MODULATED REVERB", "Mr. Black SuperMoon", P, (240, 230, 200), (40, 40, 60), (120, 120, 200),
     "black", "lora_b", "crescent", "gloss", "wood",
     "A big, warm, modulated reverb with a speed and depth of its own, a tone, and a SUSTAIN footswitch.",
     [MIX(0.45), k("DECAY", 0.6, help="Decay"), TONE(), k("SPEED", 0.3, help="Modulation speed"), k("DEPTH", 0.4, help="Modulation depth")],
     [[0, 1, 2], [3, 4]], [fs("SUSTAIN", help="Latching: endless tail")]),
 ped("lightpedal", "Lightwire", "OPTICAL SPRING REVERB", "Gamechanger Audio Light Pedal", P, (24, 24, 28), (240, 240, 240), (255, 40, 40),
     "black", "inter_x", "coil", "matte", "concrete",
     "A real spring read by light: drip, splash and a modulated or pulsing flutter on the springs.",
     [MIX(0.4), k("DECAY", 0.5, help="Decay"), TONE(), k("MOD", 0.3, help="Spring modulation"), sw("MODE", ["SPRING", "MOD", "PULSE"], 0, help="Plain, modulated or pulsing")],
     [[0, 4, 1], [2, 3]]),
 # ---- pitch, synth and odd
 ped("datacorrupter", "Bitrot", "MODULATED MONOPHONIC SYNTH", "EarthQuaker Devices Data Corrupter", T, (40, 40, 44), (230, 230, 220), (120, 255, 140),
     "mini", "mono", "grid", "matte", "concrete",
     "A phase-locked-loop guitar synth: a square-wave copy of your note, a subharmonic below it, a master oscillator "
     "at an interval above, with glide or vibrato.",
     [k("SUB", 0.5, help="Subharmonic level"), k("ROOT", 0.4, help="Root square level"), k("OSC", 0.5, help="Master oscillator level"),
      rot("SUB DIV", ["/2", "/3", "/4", "/5", "/6", "/7", "/8"], 0, help="Subharmonic divider"),
      rot("INTERVAL", ["U", "+3", "+4", "+5", "+8", "+12", "+19", "+24"], 5, help="Master oscillator interval"),
      k("GLIDE", 0.3, help="Glide (or vibrato rate with VIB)"), sw("MOD", ["GLIDE", "VIB"], 0, help="Glide or vibrato"), k("DRY", 0.0, help="Dry signal")],
     [[0, 1, 2, 7], [3, 4], [5, 6]]),
 ped("organizer", "Pipeworks", "POLYPHONIC ORGAN", "EarthQuaker Devices Organizer", P, (120, 60, 30), (250, 240, 220), (255, 210, 120),
     "cream", "lora_b", "pipes", "gloss", "carpet",
     "Your guitar as a church organ: an octave down and an octave up blended with the original, a chorus and a "
     "tone.",
     [k("DRY", 0.4, help="Original level"), k("LOW", 0.5, help="Octave down level"), k("HIGH", 0.4, help="Octave up level"),
      TONE(), k("CHORUS", 0.3, help="Chorus")],
     [[0, 1, 2], [3, 4]]),
 ped("ottobit", "Nibble", "BIT CRUSHER + SEQUENCER", "Meris Ottobit Jr.", L, (40, 160, 120), (10, 30, 20), (255, 255, 255),
     "mini", "mono", "pixels", "anodized", "rug",
     "A sample-rate and bit crusher with a filter, a stutter, and a step sequencer that moves the sample rate in "
     "time with the tap.",
     [k("RATE", 0.6, help="Sample rate"), k("FILTER", 0.6, help="Low-pass"), k("BITS", 0.6, help="Bit depth"), k("STUTTER", 0.0, help="Stutter amount"),
      k("SEQ", 0.0, help="Sequencer depth on the sample rate"), MIX(0.8)],
     [[0, 1, 2, 3, 4, 5]], [fs("TAP", kind="tap", help="Tap the sequencer tempo")]),
 ped("lofijunky", "Dusty Junk", "LO-FI VIBE + COMP", "ZVEX Lo-Fi Junky", P, (200, 180, 150), (40, 30, 20), (200, 60, 40),
     "chicken", "lora_i", "record", "hammer", "rug",
     "An old record player: a band-limited, compressed, warbling sound with vibrato or chorus, LO-FI for the "
     "bandwidth.",
     [k("LO-FI", 0.5, help="Bandwidth"), k("DEPTH", 0.4, help="Wobble depth"), k("SPEED", 0.3, help="Wobble speed"), k("COMP", 0.5, help="Compression"),
      MIX(0.7, "BLEND"), sw("MODE", ["VIB", "CHO"], 0, help="Vibrato or chorus")],
     [[0, 1, 2], [3, 5, 4]]),
 ped("particle", "Grain Field", "GRANULAR DELAY", "Red Panda Particle", P, (230, 230, 236), (20, 20, 30), (255, 110, 80),
     "black", "mono", "particles", "brushed", "concrete",
     "A granular delay: your playing chopped into grains and replayed forward, reversed, pitched up or down, or as "
     "dense clouds. FREEZE holds the buffer.",
     [k("DELAY", 0.4, kind="ms", lo=50, hi=1500, log=True, help="Delay time"), k("FEEDBACK", 0.3, help="Repeats"), MIX(0.5, "BLEND"),
      k("GRAIN", 0.5, help="Grain size"), k("CHANCE", 0.6, help="Density / randomness"),
      rot("MODE", ["DLY", "REV", "OCT UP", "OCT DN", "DENSE", "STUTTER"], 0, help="Grain mode")],
     [[0, 1, 2], [3, 5, 4]], [fs("FREEZE", help="Latching: freeze the buffer")]),
 ped("plus", "Pedal Point", "SUSTAIN PEDAL", "Gamechanger Audio Plus Pedal", T, (20, 20, 20), (240, 240, 240), (255, 220, 60),
     "black", "inter_x", "keys", "gloss", "wood",
     "A piano sustain pedal for guitar: stomp to catch what you are playing and hold it as a smooth, endless "
     "texture; stomp again to layer the next.",
     [k("SUSTAIN", 0.7, help="How long the held sound lasts"), k("TAIL", 0.4, help="Fade-out time when released"),
      k("RISE", 0.2, help="Fade-in time"), MIX(0.6, "BLEND")],
     [[0, 1, 2, 3]], [fs("PLUS", help="Latching: hold (press again to let go)")]),
 ped("robot", "Automaton", "8-BIT OCTAVE", "Death By Audio Robot", P, (200, 200, 210), (20, 20, 30), (60, 220, 255),
     "black", "mono", "pixels", "brushed", "concrete",
     "A lo-fi, glitchy digital octave: your note an octave or two down or up, crushed and steppy like an old "
     "video game.",
     [VOL(), MIX(0.6), rot("OCTAVE", ["-2", "-1", "+1", "+2"], 1, help="Octave"), k("CRUSH", 0.5, help="Bit and rate crush")],
     [[0, 2, 1], [3]]),
 # ---- dynamics
 ped("cali76", "Westcoast 76", "FET COMPRESSOR", "Origin Effects Cali76", P, (200, 200, 204), (20, 20, 24), (220, 60, 40),
     "chicken", "inter_x", "vu2", "brushed", "steel",
     "The classic studio FET compressor: input drives it harder, ratio 4 to 20, fast attack and release, and a dry "
     "blend.",
     [k("INPUT", 0.5, help="Drive into the compressor"), k("OUTPUT", 0.5, help="Output level"), k("ATTACK", 0.5, help="Attack (fast at the top)"),
      k("RELEASE", 0.5, help="Release"), k("DRY", 0.0, help="Dry blend"), rot("RATIO", ["4", "8", "12", "20"], 0, help="Ratio")],
     [[0, 5, 1], [2, 3, 4]]),
 ped("compplus", "Squeezebox", "OTA COMPRESSOR", "Keeley Compressor Plus", P, (20, 40, 80), (230, 240, 255), (255, 200, 80),
     "white", "inter_x", "chevron", "anodized", "wood",
     "A squishy, country-sparkle OTA compressor with a blend, a tone and a single-coil/humbucker switch.",
     [k("LEVEL", 0.5, help="Output level"), k("SUSTAIN", 0.5, help="Compression"), k("BLEND", 0.7, kind="pct", help="Dry to compressed"),
      TONE(), sw("PICKUP", ["SINGLE", "HUMBUCK"], 0, help="Input voicing")],
     [[0, 4, 1], [2, 3]]),
]

NEW = JHS + B
for p in NEW:
    assert all(len(c["label"]) <= 12 for c in p["ctl"]), p["key"]

# output trims (dB) after the engine, so every pedal sits near unity at its defaults (measured with zbtest --levels)
TRIM = {"bonsai": 3, "angrycharlie": -5, "kilt": -4, "charliebrown": -4, "colourbox": 3.5, "regent": 0, "unicorn": 2, "emperor": 2,
        "tidewater": 2, "lizardqueen": -9, "smiley": -7, "bender": -7.5, "laurel": 0, "prestige": -3, "kot": 3, "amino": 0,
        "protein": 3, "beod": -5, "precision": 9, "revvg3": -4, "rockcrate": 0, "boxofrock": -6, "plumes": 5, "dls": -6,
        "fuzzfactory": -7, "sunface": -7, "hizumitas": -2, "life": -7, "fuzzwar": -3, "interstellar": -5, "hailsatan": -5,
        "unpleasant": -4.5, "octahive": -7.5, "monument": 3, "mutron": 11, "supatrem": 2, "cartwheel": 0, "somersault": -2,
        "afterneath": -8, "darkworld": -4, "organizer": 2.5, "lofijunky": 5, "plus": 2, "cali76": 6, "compplus": -3, "starbound": 0,
        "sweethoney": 2, "pocket": 0, "epbooster": -4, "tartan": 0, "milkman": -2, "pulpnpeel": -2, "slo": -3, "echodream": -3,
        "ottobit": 0, "ghostecho": 0, "obelisk": 0, "stonk": -2, "ocd": -2, "benson": -2, "swollenpickle": -1, "pharaoh": -2,
        "hoof": -1, "riverside": -1, "eras": -1, "zendrive": -1, "atplus": 1.5, "doublebarrel": 0, "rainbow": 1, "julia": 1,
        "squeezebox": 0, "seamachine": -1, "lex": -2, "flint": 2, "datacorrupter": -1, "robot": -2, "bluesky": -2}
for p in NEW: p["trim"] = TRIM.get(p["key"], 0.0)
