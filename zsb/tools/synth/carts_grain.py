"""GRANULAR carts. Tone: t1 POSITION (where in the sample grains start), t2 SIZE (10-600 ms), t3 DENSITY (2-80
grains/s), t4 SPRAY (random position and timing). Hidden: set / set2 (bank sets; set2 optional, mix2 = its share),
scan (how fast the position drifts), pjit (pitch jitter, cents), upoct / octdn / fifth (chance a grain jumps up an octave,
down an octave, up a fifth), rev (chance a grain plays backwards), spread (stereo), shape (0 smooth .. 1 percussive)."""
import json, os
from cartlib import *

X = ["set", "scan", "pjit", "upoct", "rev", "spread", "shape", "octdn", "fifth", "set2", "mix2"]
SETS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rom_sets.json")))
def S(name): return SETS.index(name)
def SZ(ms): return clamp(math.log(ms / 10.0) / math.log(60.0))
def DN(per_s): return clamp(math.log(per_s / 2.0) / math.log(40.0))

def C(name, typ, desc, src, pos=0.3, size=120, dens=20, spray=0.2, src2=None, e=(0.3, 1.0, 1.0, 1.2), cut=20000, res=0.0,
      m=(0.2, 0.0, 0.4, 0.0), **x):
    d = dict(poly=6, ftype=LP12, keytrk=0.0, vels=0.4, rvmix=0.35, rvsize=0.75, spread=0.6, lfodest=TONE)
    d.update(x)
    d["set"] = S(src)
    if src2: d["set2"] = S(src2) + 1
    return make(X, name, typ, desc, t=(pos, SZ(size), DN(dens), spray), f=(cut, res, 0.0, 0.0), e=e, m=m, **d)

ENGINE = dict(
    key="GRAIN", name="GRANULAR", title="GRANULAR",
    info=["Every note is a cloud of up to 16 grains",
          "cut from a sample in the ROM, pitched to",
          "the key: windowed, scattered, scanned,",
          "reversed, thrown up an octave or a fifth,",
          "spread across the stereo field.",
          "TONE: POSITION  SIZE  DENSITY  SPRAY",
          "LFO>Ton: the LFO sweeps POSITION.",
          "Written for Z-Synth. 6 voices."],
    carts=[
    C("String Clouds", "TEXTURE", "Violin grains drifting over each other. A soft, living pad.", "Violins", pos=0.4, size=180, dens=25, spray=0.3,
      scan=0.4, pjit=6, m=(0.15, 0.3, 0.45, 0)),
    C("Choir Mist", "CHOIR", "Long overlapping grains of the choir: a breathing vocal haze.", "Choir Aah", pos=0.5, size=250, dens=18, spray=0.35, scan=0.3, pjit=8),
    C("Shimmer", "TEXTURE", "A third of the grains jump an octave up: bright, heavenly shimmer.", "Air Pad", pos=0.4, size=200, dens=30, spray=0.3,
      upoct=0.35, pjit=4, rvmix=0.55, rvsize=0.95),
    C("Frozen Piano", "KEYS", "The piano's sustain stretched into a frozen chord.", "Upright Piano", pos=0.35, size=160, dens=28, spray=0.15,
      pjit=3, e=(0.15, 1.0, 1.0, 1.5)),
    C("Glass Particles", "TEXTURE", "Tiny, sharp grains of glockenspiel scattered everywhere.", "Glockenspiel", pos=0.1, size=25, dens=40, spray=0.8,
      shape=0.8, pjit=10, upoct=0.2, e=(0.05, 1.0, 1.0, 1.0)),
    C("Harp Glitter", "PLUCK", "Harp grains raining down: a sparkling plucked cloud.", "Harp", pos=0.05, size=60, dens=22, spray=0.6, shape=0.6,
      upoct=0.25, e=(0.01, 1.0, 1.0, 1.5)),
    C("Reverse Swells", "TEXTURE", "Most grains play backwards: everything breathes in.", "Cellos", pos=0.45, size=300, dens=12, spray=0.3, rev=0.8,
      e=(0.8, 1.0, 1.0, 1.5)),
    C("Breath Texture", "TEXTURE", "Pitched breath grains, airy and close.", "Breath", pos=0.5, size=140, dens=24, spray=0.5, pjit=12),
    C("Tuba Drone", "TEXTURE", "Low brass stretched into a bed of rumble.", "Tuba", pos=0.5, size=280, dens=14, spray=0.2, octdn=0.2, oct=-1,
      e=(0.6, 1.0, 1.0, 2.0)),
    C("Brass Cloud", "BRASS", "Horn grains layered into a warm, moving section.", "French Horn", pos=0.45, size=170, dens=20, spray=0.25, pjit=8, scan=0.3),
    C("Flute Mist", "TEXTURE", "Flute grains with a fifth above: airy and modal.", "Flute", pos=0.4, size=150, dens=22, spray=0.35, fifth=0.2),
    C("Bell Rain", "BELL", "Tubular grains falling slowly through reverb.", "Glockenspiel", pos=0.05, size=180, dens=6, spray=0.7, shape=0.5,
      upoct=0.15, octdn=0.15, rvmix=0.6, rvsize=0.9, e=(0.01, 1.0, 1.0, 2.0)),
    C("Marimba Rain", "PERC", "Short wooden grains pattering like rain.", "Marimba", pos=0.02, size=45, dens=14, spray=0.9, shape=0.9,
      pjit=5, e=(0.01, 1.0, 1.0, 1.0)),
    C("Music Box Dust", "BELL", "A music box ground into twinkling dust.", "Music Box", pos=0.1, size=40, dens=30, spray=0.7, shape=0.7, upoct=0.2,
      rvmix=0.5),
    C("Organ Cloud", "ORGAN", "Organ pipes smeared into a slow cloud.", "Pipe Organ", pos=0.5, size=220, dens=20, spray=0.25, scan=0.5, rvmix=0.5, rvsize=0.9),
    C("Pizz Scatter", "PLUCK", "Pizzicato grains scattered in time.", "Pizzicato", pos=0.02, size=70, dens=10, spray=0.8, shape=0.8, e=(0.01, 1.0, 1.0, 0.8)),
    C("Guitar Haze", "TEXTURE", "Clean guitar grains blurred into a hazy chord.", "Clean Guitar", pos=0.3, size=200, dens=24, spray=0.4, scan=0.3, pjit=6),
    C("Kalimba Drops", "PERC", "Single tine grains dripping into reverb.", "Kalimba", pos=0.02, size=90, dens=5, spray=0.9, shape=0.7, fifth=0.2,
      upoct=0.2, rvmix=0.55, e=(0.01, 1.0, 1.0, 1.5)),
    C("Vox Shards", "CHOIR", "Short choir grains: stuttering, glitchy voices.", "Choir Ooh", pos=0.5, size=35, dens=26, spray=0.6, rev=0.3, shape=0.3),
    C("Digital Grit", "TEXTURE", "Tiny grains of a digital wave: a buzzing swarm.", "Digital Wave", pos=0.3, size=15, dens=70, spray=0.5, pjit=30, rvmix=0.3),
    C("Steel Swarm", "TEXTURE", "Steel guitar grains swarming with pitch jitter.", "Steel Guitar", pos=0.15, size=50, dens=45, spray=0.6, pjit=25),
    C("Cello Fog", "STRINGS", "Cellos dissolved into slow fog.", "Cellos", pos=0.5, size=350, dens=10, spray=0.2, scan=0.2, e=(0.8, 1.0, 1.0, 2.0)),
    C("Horn Mist", "BRASS", "Horn grains reversed and forward, soft as a memory.", "French Horn", pos=0.5, size=260, dens=12, spray=0.3, rev=0.5),
    C("Oboe Ghost", "TEXTURE", "A ghostly oboe with octave-down shadows.", "Oboe", pos=0.4, size=200, dens=14, spray=0.3, octdn=0.3),
    C("Clarinet Cloud", "TEXTURE", "Clarinet grains with slow scanning.", "Clarinet", pos=0.4, size=180, dens=18, spray=0.3, scan=0.5),
    C("Tremolo Storm", "STRINGS", "Tremolo cello grains, dense and agitated.", "Cello Tremolo", pos=0.4, size=90, dens=50, spray=0.5, pjit=15),
    C("Piano Smear", "KEYS", "Piano grains smeared with octave throws.", "Upright Piano", pos=0.15, size=120, dens=22, spray=0.5, upoct=0.2, octdn=0.1),
    C("Air Swarm", "PAD", "Pad grains in a dense, shifting swarm.", "Air Pad", pos=0.5, size=80, dens=60, spray=0.6, pjit=20),
    C("Glass Stars", "PAD", "Glass pad grains, sparse and high.", "Glass Pad", pos=0.4, size=120, dens=10, spray=0.6, upoct=0.4, rvmix=0.6, rvsize=0.95),
    C("Bass Grains", "BASS", "Finger bass grains: a grainy, purring low end.", "Finger Bass", pos=0.1, size=70, dens=30, spray=0.25, rvmix=0.05,
      e=(0.01, 1.0, 1.0, 0.3), spread=0.2),
    C("Octave Drone", "TEXTURE", "Half the grains an octave down: a dark, heavy drone.", "Analog Strings", pos=0.4, size=300, dens=16, spray=0.2,
      octdn=0.5, e=(0.6, 1.0, 1.0, 2.0)),
    C("Fifth Cloud", "TEXTURE", "Grains a fifth and an octave up: an open, modal chord on one key.", "Violas", pos=0.4, size=200, dens=22, spray=0.3,
      fifth=0.3, upoct=0.2),
    C("Scanning Organ", "ORGAN", "The position sweeps through the organ note continuously.", "Pipe Organ", pos=0.0, size=100, dens=30, spray=0.1, scan=2.0),
    C("Scanning Choir", "CHOIR", "A choir scanned slowly, start to end, forever.", "Choir Aah", pos=0.0, size=150, dens=24, spray=0.15, scan=1.5),
    C("Stutter Keys", "KEYS", "Big, sparse grains of the tine piano: a stuttering echo.", "Tine Piano", pos=0.02, size=250, dens=5, spray=0.1,
      shape=0.6, e=(0.01, 1.0, 1.0, 1.0), dlmix=0.25, dldiv=D8D),
    C("Two Worlds", "TEXTURE", "Grains from strings and choir together.", "Violins", src2="Choir Aah", mix2=0.5, pos=0.45, size=200, dens=24, spray=0.35),
    ])

# ---- 1.1: fifteen more
ENGINE["carts"] += [
    C("Violin Stream", "STRINGS", "A dense, even stream of solo violin grains: nearly a bowed note.", "Solo Violin", pos=0.5, size=90, dens=50, spray=0.1, pjit=3),
    C("Trumpet Sparks", "BRASS", "Short trumpet grains firing like sparks.", "Trumpet", pos=0.2, size=30, dens=24, spray=0.7, shape=0.6, upoct=0.2),
    C("Bassoon Rumble", "TEXTURE", "Bassoon grains an octave down: a reedy rumble.", "Bassoon", pos=0.5, size=220, dens=14, spray=0.3, octdn=0.6, oct=-1),
    C("Trombone Fog", "BRASS", "Slow trombone grains, half reversed.", "Trombone", pos=0.5, size=300, dens=10, spray=0.3, rev=0.5, e=(0.6, 1.0, 1.0, 1.8)),
    C("Xylo Hail", "PERC", "Hard xylophone grains like hail on a roof.", "Xylophone", pos=0.02, size=25, dens=30, spray=0.9, shape=1.0, pjit=8,
      e=(0.01, 1.0, 1.0, 0.8)),
    C("Vibes Halo", "BELL", "Vibraphone grains with fifths and octaves: a ringing halo.", "Vibraphone", pos=0.15, size=200, dens=14, spray=0.5, fifth=0.25,
      upoct=0.25, rvmix=0.55),
    C("Steel Drum Dream", "PERC", "Steel pan grains drifting backwards and forwards.", "Steel Drum", pos=0.1, size=160, dens=12, spray=0.6, rev=0.4, rvmix=0.5),
    C("Reed Piano Ice", "KEYS", "Reed piano frozen at its brightest moment.", "Reed Piano", pos=0.03, size=70, dens=40, spray=0.08, pjit=2, e=(0.02, 1.0, 1.0, 1.0)),
    C("Nylon Rain", "PLUCK", "Nylon guitar grains falling one by one.", "Nylon Guitar", pos=0.02, size=110, dens=7, spray=0.8, shape=0.7, upoct=0.15,
      rvmix=0.5, e=(0.01, 1.0, 1.0, 1.5)),
    C("Viola Shimmer", "STRINGS", "Violas below, their octave shimmering above.", "Violas", pos=0.45, size=180, dens=28, spray=0.3, upoct=0.45, rvmix=0.5, rvsize=0.9),
    C("Ooh Clouds", "CHOIR", "Soft choir grains in a slow, wide cloud.", "Choir Ooh", pos=0.5, size=320, dens=12, spray=0.4, pjit=10, spread=0.9,
      e=(0.8, 1.0, 1.0, 2.0)),
    C("Muted Whispers", "TEXTURE", "Muted trumpet grains, tiny and jittery: metallic whispers.", "Muted Trumpet", pos=0.4, size=20, dens=60, spray=0.6, pjit=40),
    C("Bass Cloud", "BASS", "Upright bass grains stretched into a sustained low note.", "Upright Bass", pos=0.08, size=120, dens=30, spray=0.15, rvmix=0.1,
      spread=0.2, e=(0.02, 1.0, 1.0, 0.5)),
    C("Reverse Piano", "KEYS", "Every piano grain plays backwards: swells instead of strikes.", "Upright Piano", pos=0.3, size=350, dens=8, spray=0.2, rev=1.0,
      e=(0.05, 1.0, 1.0, 1.5)),
    C("Wood and Glass", "TEXTURE", "Marimba and glockenspiel grains mixed in one cloud.", "Marimba", src2="Glockenspiel", mix2=0.4, pos=0.05, size=60, dens=20,
      spray=0.8, shape=0.7, upoct=0.15),
]
