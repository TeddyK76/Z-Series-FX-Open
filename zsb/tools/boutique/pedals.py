"""pedals.py -- Z-Boutique's twenty pedals: the one source for the engine's control table (gen_pedals.py ->
src/boutique/pedals_gen.h), the faces (gen_boutique.py) and the INFO screens.

Each pedal is an original design: its own name, colours, illustration and lettering. "model" names the pedal whose
controls and behaviour it follows (for the INFO screen and the manual only; nothing of that maker's artwork, logo or
lettering is used). Controls keep the order the engine reads them in (src/boutique/p_*.c): the first sixteen are the
Q-Links' PEDAL page, the rest the MORE page. Positions are in pixels from the enclosure's top-left corner."""

def K(label, x, y, r=24, d=0.5, kind="dial", lo=0.0, hi=1.0, log=False, help=""):
    """a knob. kind: dial (0-10), pct (0-100%), ms, hz, db, bpm, x (a multiplier)"""
    return dict(t="knob", label=label, x=x, y=y, r=r, d=d, kind=kind, lo=lo, hi=hi, log=log, help=help)
def SW(label, opts, x, y, d=0, help=""):
    """a 2- or 3-way toggle switch (drawn as a bat toggle; position 0 at the top)"""
    return dict(t="sw", label=label, opts=opts, x=x, y=y, d=d, help=help)
def ROT(label, opts, x, y, r=24, d=0, help=""):
    """a rotary selector (a knob with marked stops)"""
    return dict(t="rot", label=label, opts=opts, x=x, y=y, r=r, d=d, help=help)
def FS(label, x, y, led, kind="latch", on=0, help=""):
    """a footswitch: latch (press on / press off, LED shows it) or tap (tap tempo)"""
    return dict(label=label, x=x, y=y, led=led, kind=kind, on=on, help=help)

P, W_, M, T = (330, 520), (660, 410), (230, 470), (400, 520)

PEDALS = [
 dict(key="aurora", name="Aurora Field", type="SOUNDSCAPE REVERB", model="EarthQuaker Devices Towers", size=T,
      col=(22, 30, 66), ink=(226, 236, 255), acc=(120, 255, 196), knob="skirt", font="lora_i", motif="aurora",
      desc="A deep stereo reverb with a resonant filter in its tails. Eight reverb voices, the filter moved by hand, by your "
           "picking or by a slow LFO that also pans the tails. Stretch doubles the tails, slows them down and bends them low.",
      ctl=[K("LENGTH", 95, 105, 34, 0.55, help="Reverb length, short room to huge wash; sets the bend speed while Stretch is on"),
           K("FREQUENCY", 305, 105, 34, 0.45, help="Filter frequency (MAN), picking sensitivity (ENV) or LFO rate (LFO)"),
           SW("MODE", ["MAN", "ENV", "LFO"], 200, 78, 2, help="What moves the filter: your hand, your picking, or a slow LFO with stereo pan"),
           K("MIX", 85, 232, 26, 0.45, help="Dry to wet; full dry until noon, full wet at the end"),
           ROT("VOICE", ["1", "2", "3", "4", "5", "6", "7", "8"], 200, 232, 30, 1,
               help="Reverb voice: 1 room, 2 hall, 3 plate, 4 cathedral, 5 dark tank, 6 chorused hall, 7 bloom, 8 cloud"),
           K("FILTER", 315, 232, 26, 0.35, help="How much of the resonant low-pass is blended into the tails")],
      fs=[FS("STRETCH", 290, 462, (290, 412), help="Latching: doubles the tails, slows them and bends them down; again to come back")]),

 dict(key="moth", name="Mothlight", type="MODULATED TEXTURE DELAY", model="Beetronics Pollinator Hazee Delay", size=P,
      col=(64, 36, 78), ink=(255, 226, 190), acc=(255, 176, 92), knob="cream", font="poppins_b", motif="moth",
      desc="A hazy delay with eight modes: forward or reverse repeats, plain or an octave up, swept by a filter (1-4) or by "
           "a tremolo (5-8). MOD sets the depth and speed of the sweep.",
      ctl=[K("TIME", 70, 78, 26, 0.4, kind="ms", lo=40, hi=1200, log=True, help="Delay time"),
           K("FDBK", 260, 78, 26, 0.4, help="Repeats, one to near endless"),
           ROT("MODE", ["1", "2", "3", "4", "5", "6", "7", "8"], 165, 165, 40, 0,
               help="1 filter fwd, 2 filter fwd 8va, 3 filter rev, 4 filter rev 8va, 5 trem rev 8va, 6 trem rev, 7 trem fwd 8va, 8 trem fwd"),
           K("MIX", 70, 250, 24, 0.4, help="Dry to wet"),
           K("MOD", 260, 250, 24, 0.4, help="Depth and speed of the filter or tremolo sweep on the repeats")],
      fs=[]),

 dict(key="skip", name="Skipframe", type="GLITCH STUTTER DELAY", model="Catalinbread CSIDMAN Ghost", size=P,
      col=(34, 36, 40), ink=(232, 236, 240), acc=(196, 255, 72), knob="white", font="mono", motif="disc",
      desc="A skipping-disc delay. The repeats stutter and cut like a scratched CD; turn CUTS/LATCH up and the skips get "
           "faster, then longer, then latch into a held loop. GHOST crushes the sample rate of the repeats.",
      ctl=[K("FEED", 65, 75, 24, 0.3, help="Repeats"),
           K("GHOST", 165, 75, 24, 0.2, help="Sample-rate reduction on the repeats"),
           K("CUTS", 265, 75, 24, 0.45, help="Stutter: slow cuts, fast cuts, long skips; latched loop at the top"),
           K("MIX", 85, 170, 28, 0.5, help="Dry to wet"),
           K("TIME", 245, 170, 28, 0.45, kind="ms", lo=20, hi=700, log=True, help="Delay time, up to 700 ms")],
      fs=[]),

 dict(key="voltaic", name="Voltaic IV", type="ANALOG-STYLE GUITAR SYNTH", model="Red Witch Synthotron III", size=(660, 410),
      col=(16, 58, 64), ink=(222, 246, 240), acc=(255, 214, 102), knob="mini", font="inter_x", motif="voltaic",
      desc="A four-voice monophonic guitar synth: it follows your notes and plays four oscillators at the intervals you "
           "pick, each with its own decay and level, into an envelope or sample-and-hold filter and a two-voice chorus.",
      ctl=[K("GAIN", 55, 88, 20, 0.5, help="Input level into the tracker; raise it for low-output guitars"),
           K("FLUX", 55, 168, 20, 0.15, help="Glide between notes"),
           K("DRY", 55, 248, 20, 0.0, help="Your dry guitar in the mix"),
           ROT("PITCH 1", ["U", "+1", "+2"], 147, 88, 20, 0, help="Voice 1: unison, one or two octaves up"),
           K("DECAY", 147, 168, 20, 0.0, help="Voice 1 decay; at 0 it sustains with your playing"),
           K("LEVEL", 147, 248, 20, 0.7, help="Voice 1 level"),
           ROT("8VE DN", ["-1", "-2", "-3"], 239, 88, 20, 0, help="Voice 2: one, two or three octaves below voice 1"),
           K("DECAY", 239, 168, 20, 0.0, help="Voice 2 decay"),
           K("LEVEL", 239, 248, 20, 0.5, help="Voice 2 level"),
           ROT("PITCH 2", ["-1", "5TH", "M6"], 331, 88, 20, 1, help="Voice 3: an octave down, a fifth or a minor sixth from voice 1"),
           K("DECAY", 331, 168, 20, 0.0, help="Voice 3 decay"),
           K("LEVEL", 331, 248, 20, 0.0, help="Voice 3 level"),
           ROT("8VE DN", ["-1", "-2", "-3"], 423, 88, 20, 0, help="Voice 4: one, two or three octaves below voice 3"),
           K("DECAY", 423, 168, 20, 0.0, help="Voice 4 decay"),
           K("LEVEL", 423, 248, 20, 0.0, help="Voice 4 level"),
           SW("MODE", ["S&H", "ENV"], 515, 88, 1, help="Filter moved by your picking (ENV) or by random steps (S&H)"),
           K("FREQ", 515, 168, 20, 0.35, help="Filter frequency"),
           K("VELOCITY", 515, 248, 20, 0.55, help="How far your picking (or the steps) open the filter"),
           SW("VOICE", ["CLASSIC", "BRIGHT"], 607, 88, 0, help="Chorus voice: a classic warble or bright and shimmery"),
           K("DEPTH", 607, 168, 20, 0.5, help="Chorus depth"),
           K("MIX", 607, 248, 20, 0.5, help="Chorus wet/dry")],
      fs=[FS("SYNTH", 160, 362, (212, 362), on=1, help="Synth voices on/off (off: your dry guitar)"),
          FS("FILTER", 330, 362, (382, 362), on=1, help="Filter on/off"),
          FS("CHORUS", 500, 362, (552, 362), on=1, help="Chorus on/off")]),

 dict(key="tempest", name="Tempest Wall", type="DISTORTION + REVERB", model="Walrus Audio Melee: Wall of Noise", size=T,
      col=(44, 24, 72), ink=(240, 228, 255), acc=(255, 120, 200), knob="black", font="poppins_bi", motif="storm",
      desc="A wall of distortion and reverb in one box. Set the distortion and the reverb mix, put the reverb before or "
           "after the drive, pick ambient, octave-down or reverse tails, and hold them forever with Sustain.",
      ctl=[K("DIST", 110, 172, 34, 0.55, help="Distortion, clean to fully saturated"),
           K("MIX", 290, 172, 34, 0.45, help="Reverb dry to wet"),
           K("VOL", 60, 70, 24, 0.5, help="Output level"),
           SW("TONE", ["NORM", "DARK", "BRIGHT"], 140, 70, 0, help="Tone of both drive and reverb"),
           SW("DECAY", ["SHORT", "MED", "LONG"], 200, 70, 1, help="Reverb decay (feedback in reverse)"),
           SW("ORDER", ["D>R", "R>D"], 260, 70, 0, help="Drive into reverb (clear) or reverb into drive (a wall)"),
           SW("PROGRAM", ["AMBIENT", "OCT DN", "REVERSE"], 330, 70, 0, help="Reverb program"),
           SW("MOD", ["OFF", "33", "45"], 200, 172, 0, help="Modulation on the tails: none, slow, fast")],
      fs=[FS("SUSTAIN", 290, 462, (290, 412), help="Latching: ramps the tails to endless; again to let them fall")]),

 dict(key="tidepool", name="Tidepool", type="HARMONIC CHORUS", model="Beetronics Seabee Lite", size=P,
      col=(150, 214, 200), ink=(18, 52, 58), acc=(255, 120, 150), knob="white", font="lora_b", motif="jelly",
      desc="A thick multi-voice chorus with a classic, a flanger-like and a wobbly unstable mode, a wet-only vibrato "
           "voice and a filter on the wet signal. Ramp speeds the sweep up; Deep sends the depth to the top.",
      ctl=[K("FDBK", 70, 70, 24, 0.2, help="Feedback: more metallic, flanger-like"),
           K("RATE", 165, 70, 24, 0.35, kind="hz", lo=0.05, hi=8.0, log=True, help="Sweep speed"),
           K("DEPTH", 260, 70, 24, 0.5, help="Sweep depth"),
           SW("FILTER", ["FLAT", "BP", "HP"], 80, 170, 0, help="Filter on the wet signal: flat, band-pass or high-pass"),
           SW("MODE", ["FLANGEY", "CLASSIC", "WOBBLY"], 165, 170, 1, help="Classic chorus, flanger-like, or an erratic wobble"),
           SW("VOICE", ["CHORUS", "VIBE"], 250, 170, 0, help="Chorus (half wet) or vibrato (all wet)")],
      fs=[FS("RAMP", 90, 465, (90, 420), help="Latching: the rate ramps up; again to ramp back"),
          FS("DEEP", 240, 465, (240, 420), help="Latching: depth to maximum")]),

 dict(key="halation", name="Halation", type="SHOEGAZE REVERB", model="Catalinbread Soft Focus", size=P,
      col=(236, 160, 120), ink=(60, 24, 40), acc=(255, 244, 214), knob="white", font="lora_i", motif="bokeh",
      desc="A soft, endless plate reverb fed by three paths: a multi-voice chorus, an octave up and the clean signal. "
           "SYMPH brings in the octave shimmer, MOD the chorus, VERB the length.",
      ctl=[K("SYMPH", 70, 70, 26, 0.35, help="Octave-up level inside the reverb"),
           K("MOD", 165, 70, 26, 0.4, help="Chorus rate and reverb movement"),
           K("VERB", 260, 70, 26, 0.6, help="Reverb decay"),
           K("MIX", 100, 165, 26, 0.5, help="Dry to wet"),
           K("VOL", 230, 165, 26, 0.5, help="Level before the effect (a clean boost)")],
      fs=[]),

 dict(key="hearth", name="Hearth", type="FUZZ DRIVER", model="EarthQuaker Devices Bellows", size=M,
      col=(176, 96, 52), ink=(255, 238, 214), acc=(255, 200, 80), knob="black", font="lora_b", motif="flame",
      desc="A fuzz driver: an overdrive that turns to a thick, mid-heavy fuzz as you turn it up.",
      ctl=[K("LEVEL", 65, 82, 30, 0.5, help="Output level"),
           K("DRIVE", 165, 82, 30, 0.5, help="Drive, from crunch to full fuzz")],
      fs=[]),

 dict(key="granite", name="Granite", type="HIGH-GAIN DISTORTION", model="JHS Hard Drive (MixWave)", size=P,
      col=(52, 56, 62), ink=(236, 232, 226), acc=(232, 88, 50), knob="black_red", font="inter_x", motif="strata",
      desc="A tight high-gain distortion with an active three-band EQ and a sweepable middle, plus a dry/wet blend.",
      ctl=[K("DRIVE", 260, 70, 24, 0.55, help="Gain"),
           K("VOLUME", 70, 70, 24, 0.5, help="Output level"),
           K("MID FREQ", 165, 70, 24, 0.45, kind="hz", lo=200, hi=3000, log=True, help="Frequency of the MIDDLE control"),
           K("BASS", 70, 160, 24, 0.5, kind="db", lo=-15, hi=15, help="Bass, cut or boost"),
           K("MIDDLE", 165, 160, 24, 0.5, kind="db", lo=-15, hi=15, help="Middle, cut or boost"),
           K("TREBLE", 260, 160, 24, 0.5, kind="db", lo=-15, hi=15, help="Treble, cut or boost"),
           K("DRY/WET", 165, 242, 18, 1.0, kind="pct", help="Blend of dry and distorted")],
      fs=[]),

 dict(key="lantern", name="Lantern", type="GRANULAR TEXTURE REVERB", model="Walrus Audio Lum", size=P,
      col=(30, 30, 76), ink=(255, 230, 186), acc=(255, 170, 70), knob="cream", font="poppins_b", motif="lanterns",
      desc="A texture engine: a grain cloud from a feedback delay (I), grains floating in a reverb (II), or a forward "
           "reverb into a reverse one (III). STRETCH sets the playback speed, X the grain size. Moment swells it.",
      ctl=[K("DECAY", 70, 70, 26, 0.55, help="Feedback / reverb decay"),
           K("FILTER", 165, 70, 26, 0.6, help="Tone of the texture, dark to bright"),
           K("MIX", 260, 70, 26, 0.5, help="Dry to wet"),
           K("X", 95, 165, 26, 0.45, help="Grain size (I, II); reverse decay (III)"),
           K("STRETCH", 235, 165, 26, 0.5, kind="x", lo=0.5, hi=2.0, log=True, help="Playback speed 0.5x to 2x (I, II); forward/reverse speed (III)"),
           SW("MODE", ["I", "II", "III"], 165, 165, 0, help="I grain cloud, II grain verb, III forward/reverse verb")],
      fs=[FS("MOMENT", 165, 465, (226, 465), help="Latching: glides into a slow, long swell; again to glide back")]),

 dict(key="parlor", name="Parlor", type="AMP + CAB SIMULATOR", model="EarthQuaker Devices Easy Listening", size=M,
      col=(226, 210, 176), ink=(64, 42, 28), acc=(200, 60, 50), knob="chicken", font="lora_i", motif="tweed",
      desc="A clean blackface-style combo amp and speaker in a box: big lows, scooped mids and a chimey top. "
           "One knob: level. It can get loud.",
      ctl=[K("LEVEL", 115, 88, 36, 0.4, help="Output level (the amp's volume)")],
      fs=[]),

 dict(key="roadhouse", name="Roadhouse", type="OVERDRIVE / DELAY / REVERB", model="Analog Alien Rumble Seat", size=(640, 400),
      col=(24, 64, 48), ink=(246, 236, 214), acc=(255, 92, 72), knob="red_dome", font="poppins_bi", motif="neon",
      desc="Three pedals in one: a plexi-style overdrive into a warm, dark delay (25-650 ms) into a lush reverb, each "
           "with its own footswitch.",
      ctl=[K("GAIN", 100, 160, 28, 0.45, help="Overdrive gain"),
           K("TONE", 140, 78, 22, 0.5, help="Overdrive tone"),
           K("OUTPUT", 60, 78, 22, 0.5, help="Overdrive level"),
           K("DELAY", 330, 160, 28, 0.45, kind="ms", lo=25, hi=650, log=True, help="Delay time"),
           K("REPEATS", 290, 78, 22, 0.35, help="Delay repeats, to self-oscillation"),
           K("MIX", 370, 78, 22, 0.35, help="Delay mix"),
           K("REVERB", 540, 118, 30, 0.35, help="Reverb amount (dwell and mix together)")],
      fs=[FS("DRIVE", 110, 345, (110, 296), on=1, help="Overdrive on/off"),
          FS("DELAY", 330, 345, (330, 296), on=1, help="Delay on/off"),
          FS("REVERB", 540, 345, (540, 296), on=1, help="Reverb on/off")]),

 dict(key="twinreel", name="Twin Reel", type="TAPE SATURATION + DOUBLETRACKER", model="Strymon Deco", size=(560, 400),
      col=(104, 104, 74), ink=(244, 238, 220), acc=(255, 186, 72), knob="black", font="poppins_b", motif="reels",
      desc="Two tape machines: one saturates (open reel or cassette), the other runs behind it for doubling, flanging "
           "(INVERT), or bouncing echoes. LAG TIME sets how far behind, WOBBLE its wow and flutter.",
      ctl=[K("SATURATION", 70, 85, 26, 0.45, help="Tape drive"),
           K("VOLUME", 70, 178, 26, 0.5, help="Output level"),
           K("TONE", 160, 132, 22, 0.5, help="Tone, dark to bright"),
           K("LAG TIME", 490, 85, 26, 0.3, kind="ms", lo=0.5, hi=500, log=True, help="How far the second deck runs behind"),
           K("WOBBLE", 490, 178, 26, 0.3, help="Wow and flutter on the second deck"),
           K("BLEND", 400, 132, 22, 0.5, help="Dry deck to lag deck"),
           SW("VOICE", ["CLASSIC", "CASSETTE"], 245, 82, 0, help="Open reel or cassette"),
           SW("TYPE", ["SUM", "INVERT", "BOUNCE"], 315, 82, 0, help="Lag deck summed, polarity inverted (through-zero flange) or bounced back (echoes, stereo)")],
      fs=[FS("TAPE", 110, 345, (164, 345), on=1, help="Tape saturation on/off"),
          FS("DOUBLE", 450, 345, (396, 345), on=1, help="Doubletracker on/off")]),

 dict(key="daybreak", name="Daybreak", type="TRANSPARENT OVERDRIVE", model="JHS Morning Glory", size=P,
      col=(120, 180, 226), ink=(20, 40, 70), acc=(255, 214, 110), knob="cream", font="lora_b", motif="sunrise",
      desc="An open, amp-like overdrive with a treble-cut tone and a clean blend that keeps your pick attack.",
      ctl=[K("DRIVE", 235, 75, 28, 0.45, help="Gain"),
           K("VOLUME", 95, 75, 28, 0.5, help="Output level"),
           K("TONE", 95, 172, 28, 0.55, help="Treble"),
           K("CLEAN", 235, 172, 28, 0.2, help="Clean signal blended in")],
      fs=[]),

 dict(key="twohead", name="Two-Head", type="DUAL VINTAGE FUZZ", model="Reuss bob hund Fzzxkrrrxzt!", size=(600, 380),
      col=(214, 176, 64), ink=(46, 34, 20), acc=(200, 50, 40), knob="black", font="mono", motif="mask",
      desc="Two sixties fuzzes in a row. Head B (first): a splattering fuzz that sputters and dies at low settings. "
           "Head A: a buzzy, gated fuzz with a thin or full mood and a blend with a coloured clean signal.",
      ctl=[K("FUZZ B", 520, 78, 24, 0.6, help="Head B fuzz; low settings starve it into a dying sputter"),
           K("LEVEL B", 440, 78, 24, 0.5, help="Head B level"),
           K("FUZZ A", 270, 78, 24, 0.6, help="Head A fuzz (strongly gated at low settings)"),
           K("BLEND A", 195, 78, 24, 0.75, help="Head A: coloured clean to full fuzz"),
           SW("MOOD", ["THIN", "FULL"], 125, 78, 1, help="Head A: thin or full"),
           K("LEVEL A", 55, 78, 24, 0.5, help="Head A level")],
      fs=[FS("A", 110, 318, (110, 262), on=1, help="Head A on/off"),
          FS("B", 490, 318, (490, 262), on=1, help="Head B on/off")]),

 dict(key="twintide", name="Twin Tide", type="DUAL MOVING FILTER", model="Old Blood Noise Endeavors Float", size=(660, 420),
      col=(120, 34, 46), ink=(250, 238, 222), acc=(120, 230, 214), knob="cream", font="inter_x", motif="moons",
      desc="Two analog-style filters, each with its own cutoff, resonance, picking sensitivity and LFO (six shapes). "
           "Run them in parallel for stereo or in series; SYNC locks filter 2's LFO to filter 1's.",
      ctl=[K("CUTOFF 1", 430, 150, 30, 0.45, kind="hz", lo=60, hi=8000, log=True, help="Filter 1 cutoff"),
           K("RES 1", 600, 150, 22, 0.4, help="Filter 1 resonance"),
           K("RATE 1", 520, 150, 22, 0.35, help="Filter 1 LFO rate (off at 0)"),
           K("SENS 1", 520, 70, 22, 0.3, help="Filter 1 picking sensitivity"),
           K("VOLUME 1", 600, 70, 22, 0.6, help="Filter 1 level"),
           ROT("SHAPE 1", ["TRI", "SINE", "SQR", "RMP DN", "RMP UP", "RND"], 600, 235, 22, 1, help="Filter 1 LFO shape"),
           SW("TYPE 1", ["LP", "BP", "HP"], 520, 235, 0, help="Filter 1 type"),
           K("CUTOFF 2", 230, 150, 30, 0.6, kind="hz", lo=60, hi=8000, log=True, help="Filter 2 cutoff"),
           K("RES 2", 60, 150, 22, 0.4, help="Filter 2 resonance"),
           K("RATE 2", 140, 150, 22, 0.25, help="Filter 2 LFO rate (off at 0); with SYNC its multiple of filter 1's"),
           K("SENS 2", 140, 70, 22, 0.3, help="Filter 2 picking sensitivity"),
           K("VOLUME 2", 60, 70, 22, 0.6, help="Filter 2 level"),
           ROT("SHAPE 2", ["TRI", "SINE", "SQR", "RMP DN", "RMP UP", "RND"], 60, 235, 22, 0, help="Filter 2 LFO shape"),
           SW("TYPE 2", ["LP", "BP", "HP"], 140, 235, 1, help="Filter 2 type"),
           SW("SYNC", ["OFF", "ON"], 330, 80, 0, help="Lock filter 2's LFO to filter 1's (1x, 2x, 3x by RATE 2)"),
           SW("TRIGGER", ["MIN", "MAX"], 330, 160, 0, help="Picking moves the cutoff (MIN) or speeds up the LFO (MAX)"),
           SW("ROUTE", ["PAR", "SER"], 330, 240, 0, help="Parallel (filter 1 left, filter 2 right) or series")],
      fs=[FS("FILTER 2", 100, 370, (166, 370), on=1, help="Filter 2 on/off"),
          FS("FILTER 1", 560, 370, (494, 370), on=1, help="Filter 1 on/off")]),

 dict(key="pulsar", name="Pulsar", type="PWM FUZZ + OVERDRIVE", model="EarthQuaker Devices Gary", size=P,
      col=(18, 20, 26), ink=(226, 240, 255), acc=(80, 170, 255), knob="white", font="poppins_bi", motif="pulsar",
      desc="Two pedals in one: a square-wave fuzz whose pulse width moves with your playing, into a natural overdrive. "
           "SENS sets how much the pulse width (and the gate) follows you, WIDTH where it rests.",
      ctl=[K("FUZZ LVL", 85, 85, 32, 0.5, help="Fuzz level"),
           K("SENS", 85, 185, 22, 0.4, help="Fuzz envelope: thick sustain at 0, nasal and biting, then dropping out at the top"),
           K("WIDTH", 165, 140, 18, 0.5, help="Resting pulse width"),
           K("DRIVE LVL", 245, 85, 32, 0.5, help="Overdrive level"),
           K("GAIN", 245, 185, 22, 0.4, help="Overdrive gain")],
      fs=[FS("FUZZ", 85, 465, (85, 420), on=1, help="Fuzz on/off"),
          FS("DRIVE", 245, 465, (245, 420), on=1, help="Overdrive on/off")]),

 dict(key="velvet", name="Velvet Echo", type="MODULATED ANALOG-STYLE DELAY", model="Red Witch Cynosium", size=P,
      col=(110, 18, 30), ink=(255, 222, 170), acc=(255, 196, 96), knob="red_dome", font="lora_i", motif="ripples",
      desc="A warm, tape-voiced delay with wow and flutter: a slow, lopsided tape wobble or a fast shimmer. Short "
           "range for slapback, long for over two seconds of echo.",
      ctl=[K("DELAY", 85, 85, 30, 0.45, help="Delay time within the TIME range"),
           K("REGEN", 245, 85, 30, 0.4, help="Repeats, one to infinite"),
           K("DEPTH", 85, 190, 30, 0.3, help="Modulation depth"),
           K("BLEND", 245, 190, 30, 0.4, help="Dry to wet"),
           SW("TIME", ["SHORT", "LONG"], 165, 75, 1, help="Short (slapback) or long (to 2.2 s) range"),
           SW("W/F", ["SLOW", "FAST"], 165, 195, 0, help="Slow, lopsided wobble or fast shimmer")],
      fs=[]),

 dict(key="varimu", name="Varimu", type="VARIABLE-MU COMPRESSOR", model="J. Rockett Airchild Six Sixty", size=P,
      col=(70, 86, 100), ink=(236, 232, 220), acc=(255, 200, 120), knob="cream", font="inter_x", motif="vu",
      desc="A tube-style variable-mu compressor: soft knee, a ratio that rises the harder you hit it, smooth "
           "program-dependent release, with a tone control and a parallel blend.",
      ctl=[K("THRESHOLD", 245, 195, 28, 0.5, help="Compression: more as you turn it up"),
           K("OUTPUT", 85, 85, 30, 0.62, kind="db", lo=-6, hi=20, help="Make-up gain"),
           K("TONE", 245, 85, 30, 0.5, help="Treble, darker to brighter"),
           K("BLEND", 85, 195, 28, 1.0, kind="pct", help="Dry to compressed (parallel compression)")],
      fs=[]),

 dict(key="poly", name="Polymeter", type="POLYRHYTHMIC MODULATOR", model="Electro-Harmonix Mod Rex", size=(700, 410),
      col=(14, 16, 22), ink=(230, 234, 242), acc=(255, 208, 64), knob="mini", font="mono", motif="lanes",
      desc="Four modulators locked to one tempo, each at its own division: MOD (flanger, chorus, vibrato or phaser), "
           "TREM, PAN and a FILTER. Set a division to OFF to drop that section. Tap the tempo or follow the MPC's.",
      ctl=[K("VOL", 38, 72, 22, 0.5, help="Output level"),
           K("TEMPO", 105, 72, 22, 0.33, kind="bpm", lo=40, hi=300, help="Tempo (tap it with the footswitch)"),
           SW("SYNC", ["FREE", "MPC"], 168, 72, 0, help="Free tempo or the MPC's tempo"),
           ROT("MOD", ["FLNG", "CHOR", "VIB", "PHAS"], 264, 72, 20, 1, help="Mod type"),
           ROT("MOD DIV", ["OFF", "1/1", "1/2", "1/4.", "1/4", "1/4T", "1/8.", "1/8", "1/8T", "1/16"], 344, 72, 20, 4, help="Mod division (OFF drops it)"),
           K("DEPTH", 264, 152, 20, 0.5, help="Mod depth"),
           K("FEEDBACK", 344, 152, 20, 0.3, help="Mod feedback (flanger, phaser)"),
           ROT("SHAPE", ["SINE", "TRI", "SQR", "RAMP"], 304, 230, 20, 0, help="Mod LFO shape"),
           ROT("TREM DIV", ["OFF", "1/1", "1/2", "1/4.", "1/4", "1/4T", "1/8.", "1/8", "1/8T", "1/16"], 421, 72, 20, 7, help="Tremolo division"),
           K("DEPTH", 421, 152, 20, 0.5, help="Tremolo depth"),
           ROT("SHAPE", ["SINE", "TRI", "SQR", "RAMP"], 421, 230, 20, 0, help="Tremolo LFO shape"),
           ROT("PAN DIV", ["OFF", "1/1", "1/2", "1/4.", "1/4", "1/4T", "1/8.", "1/8", "1/8T", "1/16"], 507, 72, 20, 3, help="Pan division"),
           K("DEPTH", 507, 152, 20, 0.5, help="Pan depth"),
           ROT("SHAPE", ["SINE", "TRI", "SQR", "RAMP"], 507, 230, 20, 0, help="Pan LFO shape"),
           ROT("FILT DIV", ["OFF", "1/1", "1/2", "1/4.", "1/4", "1/4T", "1/8.", "1/8", "1/8T", "1/16"], 594, 72, 20, 0, help="Filter division"),
           K("RES", 594, 152, 20, 0.4, help="Filter resonance"),
           ROT("TYPE", ["LPF", "HPF", "BPF"], 652, 152, 16, 0, help="Filter type"),
           ROT("SHAPE", ["SINE", "TRI", "SQR", "RAMP"], 594, 230, 20, 0, help="Filter LFO shape")],
      fs=[FS("TAP", 110, 350, (110, 300), kind="tap", help="Tap the tempo (two taps or more)")]),
]

NCTL = 24
NFS = 3
assert len(PEDALS) == 20
for p in PEDALS: p.setdefault("finish", None); p.setdefault("scene", None)
from pedals2 import NEW   # 2.0: the new pedals, appended (a pedal's number never changes)
PEDALS += NEW
for p in PEDALS:
    assert len(p["ctl"]) <= NCTL and len(p["fs"]) <= NFS, p["key"]
