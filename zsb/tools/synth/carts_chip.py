"""CHIP TUNES carts. Tone: t1 DUTY / TABLE / WIDTH (by wave), t2 ARP speed (0 off), t3 SWEEP, t4 CRUSH.
Hidden: wave (0 pulse, 1 stepped triangle, 2 noise, 3 wave-RAM table, 4 SID saw, 5 SID triangle, 6 combined
pulse+saw), arp pattern (0 none, 1 maj, 2 min, 3 oct, 4 5th+oct, 5 two oct, 6 sus4, 7 power, 8 maj7, 9 min7), table
(0 sine, 1 saw, 2 organ, 3 25% square, 4 bass, 5 bell, 6 hollow, 7 round), noise (1 = short metallic loop), step
(16-step volume), dutyseq (1 attack sweep, 2 cycling), vibdly (s), swdir (-1 down, +1 up), dbl (second channel
level), dbldet (its offset, semitones), w2 (its wave + 1), arploop (1 = play the arp once)."""
from cartlib import *

X = ["wave", "arp", "table", "noise", "step", "dutyseq", "vibdly", "swdir", "dbl", "dbldet", "w2", "arploop"]
def C(name, typ, desc, **k):
    d = dict(step=1, swdir=-1, poly=6, ftype=LP12, keytrk=0.0, vels=0.3, rvmix=0.08, f=(20000, 0.0, 0.0, 0.0))
    d.update(k)
    return make(X, name, typ, desc, **d)
PULSE, TRI, NOISE, WAVE, SAW, STRI, COMB = range(7)
D125, D25, D50, D75 = 0.1, 0.35, 0.6, 0.9
ARP = lambda hz: 0 if hz <= 0 else clamp(1 - (60.0 / hz - 1) / 7.0 + 1e-3)

ENGINE = dict(
    key="CHIP", name="CHIP TUNES", title="CHIP TUNES",
    info=["The sound chips of 8-bit consoles and home",
          "computers, rebuilt: four-duty pulses, the",
          "4-bit stepped triangle, LFSR noise, 4-bit",
          "wave-RAM tables, SID-style saw and combined",
          "waves, 16-step volume and 60 Hz macros.",
          "TONE: DUTY  ARP  SWEEP  CRUSH",
          "ARP plays the cart's chord on one key.",
          "Written for Z-Synth. 6 voices."],
    carts=[
    # ---- leads
    C("Hero Pulse", "LEAD", "A 25% pulse with delayed vibrato: the overworld melody voice.",
      t=(D25, 0, 0, 0), e=(0.002, 0.6, 0.65, 0.12), m=(5, 0, 0.2, -2), poly=1, vibdly=0.25, rvmix=0.1),
    C("Thin Pulse", "LEAD", "The 12.5% duty: nasal, cutting, unmistakably 8-bit.",
      t=(D125, 0, 0, 0), e=(0.002, 0.5, 0.7, 0.1), m=(5, 0, 0.25, -2), poly=1, vibdly=0.3, dlmix=0.15, dldiv=D8D, dlfb=0.25),
    C("Square Lead", "LEAD", "Plain 50% square. Round and loud.",
      t=(D50, 0, 0, 0), e=(0.002, 0.8, 0.7, 0.12), m=(5, 0, 0.2, -4), poly=1, vibdly=0.4),
    C("Duty Sweep Lead", "LEAD", "Every note starts thin and opens to square over three frames.",
      t=(D50, 0, 0, 0), e=(0.002, 0.6, 0.6, 0.12), m=(5, 0, 0.2, -3), poly=1, dutyseq=1, vibdly=0.3),
    C("Echo Lead", "LEAD", "A second pulse channel a few cents off, plus the classic echo.",
      t=(D25, 0, 0, 0), e=(0.002, 0.5, 0.6, 0.15), m=(5, 0, 0.35, -4), poly=1, dbl=0.6, dbldet=0.12, dlmix=0.3, dldiv=D8D, dlfb=0.35),
    C("Crunch Lead", "LEAD", "Square through a bit crusher and a low sample rate. Gritty.",
      t=(D50, 0, 0, 0.55), e=(0.002, 0.6, 0.7, 0.1), m=(5, 0, 0.2, -3), poly=1, vibdly=0.2),
    C("Flute Wave", "LEAD", "A sine table in 4-bit wave RAM with gentle vibrato: a chip flute.",
      t=(0.0, 0, 0, 0), e=(0.04, 0.6, 0.85, 0.2), m=(5, 0, 0.3, 0), poly=1, wave=WAVE, table=0, vibdly=0.15, rvmix=0.15),
    C("SID Lead", "LEAD", "Saw plus a detuned pulse, through a resonant 12 dB filter. Home-computer solo.",
      t=(0.4, 0, 0, 0), f=(3000, 0.45, 0.3, 0.0), e=(0.003, 0.4, 0.7, 0.2), m=(5.5, 0, 0.25, -3),
      poly=1, wave=SAW, dbl=0.5, dbldet=0.1, w2=PULSE + 1, step=0, fdec=0.3, vibdly=0.3),
    # ---- basses
    C("Tri Bass", "BASS", "The 4-bit stepped triangle: the bass channel of every console score.",
      t=(0.5, 0, 0, 0), e=(0.002, 0.3, 0.9, 0.05), m=(5, 0, 0.0, 2), poly=1, wave=TRI, rvmix=0.0),
    C("Pulse Bass", "BASS", "A short 50% pulse bass with a quick decay.",
      t=(D50, 0, 0, 0), f=(4000, 0.0, 0.0, 0.0), e=(0.002, 0.25, 0.3, 0.05), m=(5, 0, 0.0, -2), poly=1, rvmix=0.0),
    C("Wave Bass", "BASS", "A bass table in wave RAM: round with a buzzy edge.",
      t=(0.0, 0, 0, 0), e=(0.002, 0.4, 0.6, 0.06), m=(5, 0, 0.0, -1), poly=1, wave=WAVE, table=4, rvmix=0.0),
    C("SID Bass", "BASS", "Saw through a resonant filter with a fast envelope. Squelchy 8-bit bass.",
      t=(0.5, 0, 0, 0), f=(400, 0.55, 0.55, 0.1), e=(0.002, 0.3, 0.4, 0.06), m=(5, 0, 0.05, -3),
      poly=1, wave=SAW, step=0, fdec=0.18, keytrk=0.5),
    C("Octave Bass", "BASS", "The bass jumps an octave every frame: the driving chip bass trick.",
      t=(D50, ARP(60), 0, 0), e=(0.002, 0.3, 0.7, 0.05), m=(5, 0, 0.0, -3), poly=1, arp=3, rvmix=0.0),
    # ---- arps
    C("Major Arp", "ARP", "Hold one key, hear a major chord as a 30 Hz arpeggio.",
      t=(D25, ARP(30), 0, 0), e=(0.002, 0.6, 0.6, 0.15), m=(5, 0, 0.25, -3), arp=1, rvmix=0.12),
    C("Minor Arp", "ARP", "A minor chord arpeggio, fast and fizzy.",
      t=(D25, ARP(30), 0, 0), e=(0.002, 0.6, 0.6, 0.15), m=(5, 0, 0.25, -3), arp=2, rvmix=0.12),
    C("Seventh Arp", "ARP", "Major seventh, four notes cycling: lush for a chip.",
      t=(D50, ARP(20), 0, 0), e=(0.002, 0.7, 0.6, 0.2), m=(5, 0, 0.3, -4), arp=8, rvmix=0.15),
    C("Minor 7 Arp", "ARP", "Minor seventh cycling at 20 Hz. Moody.",
      t=(D125, ARP(20), 0, 0), e=(0.002, 0.7, 0.6, 0.2), m=(5, 0, 0.3, -3), arp=9, rvmix=0.15),
    C("Power Arp", "ARP", "Root and fifth trilling: instant chip power chord.",
      t=(D25, ARP(60), 0, 0), e=(0.002, 0.5, 0.7, 0.12), m=(5, 0, 0.2, -3), arp=7),
    C("Sus Arp", "ARP", "Root, fourth and fifth: open and bright.",
      t=(D50, ARP(30), 0, 0), e=(0.002, 0.6, 0.6, 0.15), m=(5, 0, 0.25, -4), arp=6),
    C("Octave Climb", "ARP", "Root, octave and two octaves, round and round.",
      t=(D125, ARP(30), 0, 0), e=(0.002, 0.6, 0.6, 0.2), m=(5, 0, 0.3, -3), arp=5),
    # ---- drums and effects
    C("Noise Snare", "DRUM", "Long-loop noise with a short decay: the chip snare.",
      t=(0.5, 0, 0.5, 0), e=(0.001, 0.15, 0.0, 0.08), m=(5, 0, 0.1, -2), poly=4, wave=NOISE, rvmix=0.05),
    C("Noise Hat", "DRUM", "Short-loop metallic noise, very short: closed hat.",
      t=(0.5, 0, 0, 0), e=(0.001, 0.05, 0.0, 0.03), m=(5, 0, 0.05, -4), poly=4, wave=NOISE, noise=1, oct=2),
    C("Chip Kick", "DRUM", "A triangle dropping two octaves in a blink.",
      t=(0.5, 0, 0.95, 0), e=(0.001, 0.18, 0.0, 0.05), m=(5, 0, 0.0, 2), poly=2, wave=TRI, rvmix=0.0),
    C("Laser Shot", "FX", "A pulse that falls fast: shots and zaps.",
      t=(D25, 0, 0.9, 0), e=(0.001, 0.25, 0.0, 0.08), m=(5, 0, 0.25, -4), poly=4, dlmix=0.2, dldiv=D16),
    C("Coin Get", "FX", "Two quick notes up and a ring-out. Play it high.",
      t=(D50, ARP(8), 0, 0), e=(0.001, 0.5, 0.0, 0.3), m=(5, 0, 0.2, -4), poly=4, arp=4, arploop=1),
    C("Power Up", "FX", "A rising arpeggio with an upward sweep.",
      t=(D25, ARP(30), 0.6, 0), e=(0.001, 0.8, 0.3, 0.3), m=(5, 0, 0.25, -4), poly=2, arp=5, swdir=1),
    C("Jump", "FX", "A short pulse swooping up. Boing.",
      t=(D50, 0, 0.55, 0), e=(0.001, 0.22, 0.0, 0.06), m=(5, 0, 0.1, -4), poly=2, swdir=1),
    C("Explosion", "FX", "Noise falling into a crushed rumble.",
      t=(0.5, 0, 0.8, 0.5), e=(0.001, 1.2, 0.0, 0.6), m=(5, 0, 0.25, -2), poly=2, wave=NOISE, oct=-1, rvmix=0.2),
    # ---- organs, pads, tones
    C("Wave Organ", "ORGAN", "An organ table in wave RAM: hold chords.",
      t=(0.0, 0, 0, 0), e=(0.004, 1.0, 0.9, 0.08), m=(5, 0, 0.3, -3), wave=WAVE, table=2, rvmix=0.2),
    C("Hollow Wave", "PAD", "A hollow table with slow attack and vibrato.",
      t=(0.0, 0, 0, 0), e=(0.25, 1.0, 0.85, 0.6), m=(5, 0, 0.4, -2), wave=WAVE, table=6, vibdly=0.2, rvmix=0.3),
    C("Dungeon Pad", "PAD", "Wave RAM plus a second channel a fifth up, lost in reverb.",
      t=(0.0, 0, 0, 0.15), e=(0.4, 1.5, 0.8, 1.2), m=(5, 0, 0.55, -4), wave=WAVE, table=7, dbl=0.5, dbldet=7, rvmix=0.45, rvsize=0.85),
    C("Title Screen", "LEAD", "A pulse with an octave sparkle on top: the start-screen fanfare.",
      t=(D25, 0, 0, 0), e=(0.002, 0.8, 0.5, 0.3), m=(5, 0, 0.35, -4), poly=4, dbl=0.4, dbldet=12, w2=PULSE + 1, dlmix=0.2, dldiv=D8D),
    C("Bell Wave", "BELL", "An FM-bell table that rings and fades.",
      t=(0.0, 0, 0, 0), e=(0.001, 1.2, 0.0, 0.8), m=(5, 0, 0.4, -2), wave=WAVE, table=5, rvmix=0.3),
    C("Combined Wave", "LEAD", "The pulse-and-saw AND wave: hollow, raspy, very SID.",
      t=(0.5, 0, 0, 0), e=(0.002, 0.6, 0.7, 0.15), m=(5, 0, 0.25, -3), poly=1, wave=COMB, step=0, vibdly=0.25),
    C("SID Tri Pad", "PAD", "Fine-grained triangles with chorus and a slow swell.",
      t=(0.5, 0, 0, 0), e=(0.5, 1.2, 0.85, 1.0), m=(5, 0, 0.45, -1), wave=STRI, step=0, chorus=0.6, dbl=0.4, dbldet=0.1, rvmix=0.3),
    C("Boss Fight", "LEAD", "Driven square with fast vibrato and an octave under it. Final level.",
      t=(D50, 0, 0, 0.25), f=(20000, 0.0, 0.0, 0.3), e=(0.002, 0.6, 0.8, 0.12), m=(5, 0, 0.25, -6),
      poly=1, dbl=0.6, dbldet=-12, vibdly=0.08),
    ])

# ---- 1.1: fourteen more
ENGINE["carts"] += [
    C("Wide Pulse", "LEAD", "The 75% duty: the same tone as 25% but it sits differently against it.",
      t=(D75, 0, 0, 0), e=(0.002, 0.6, 0.65, 0.12), m=(5, 0, 0.2, -2), poly=1, vibdly=0.3),
    C("Cycle Lead", "LEAD", "The duty keeps cycling through all four widths: a phasing chip lead.",
      t=(D25, 0, 0, 0), e=(0.002, 0.8, 0.7, 0.15), m=(5, 0, 0.25, -3), poly=1, dutyseq=2, vibdly=0.35),
    C("Octave Lead", "LEAD", "Two pulse channels an octave apart, played as one.",
      t=(D50, 0, 0, 0), e=(0.002, 0.6, 0.7, 0.12), m=(5, 0, 0.25, -5), poly=1, dbl=0.7, dbldet=12, w2=PULSE + 1, vibdly=0.25),
    C("Saw Wave Lead", "LEAD", "A sawtooth in wave RAM: buzzier than any pulse.",
      t=(0.0, 0, 0, 0), e=(0.002, 0.6, 0.7, 0.12), m=(5, 0, 0.25, -3), poly=1, wave=WAVE, table=1, vibdly=0.25),
    C("Quarter Wave", "LEAD", "A lopsided 25% wave table with a soft edge. Reedy.",
      t=(0.0, 0, 0, 0), e=(0.01, 0.6, 0.75, 0.15), m=(5, 0, 0.25, -2), poly=1, wave=WAVE, table=3, vibdly=0.2),
    C("Fifth Lead", "LEAD", "A second channel a fifth up: medieval, heroic.",
      t=(D25, 0, 0, 0), e=(0.002, 0.6, 0.7, 0.15), m=(5, 0, 0.3, -5), poly=1, dbl=0.6, dbldet=7, w2=PULSE + 1, dlmix=0.15, dldiv=D8),
    C("Sine Bass", "BASS", "A sine in wave RAM: the cleanest low end a chip can make.",
      t=(0.0, 0, 0, 0), e=(0.002, 0.5, 0.8, 0.06), m=(5, 0, 0.0, 2), poly=1, wave=WAVE, table=0, rvmix=0.0),
    C("Gritty Bass", "BASS", "A crushed square bass. Dirty.",
      t=(D50, 0, 0, 0.6), e=(0.002, 0.3, 0.5, 0.05), m=(5, 0, 0.0, -3), poly=1, rvmix=0.0, oct=-1),
    C("Trill Arp", "ARP", "A fast two-octave trill for sparkling runs.",
      t=(D125, ARP(60), 0, 0), e=(0.002, 0.5, 0.6, 0.15), m=(5, 0, 0.3, -3), arp=3, dlmix=0.15, dldiv=D16D),
    C("Slow Arp", "ARP", "A major chord at 10 notes a second: you hear every note.",
      t=(D50, ARP(10), 0, 0), e=(0.002, 0.8, 0.6, 0.2), m=(5, 0, 0.3, -4), arp=1, rvmix=0.15),
    C("Chord Organ", "ORGAN", "Organ wave with a slow major arpeggio: a wheezing chip chord.",
      t=(0.0, ARP(15), 0, 0), e=(0.004, 1.0, 0.9, 0.1), m=(5, 0, 0.3, -3), wave=WAVE, table=2, arp=1, rvmix=0.2),
    C("Tom Drum", "DRUM", "A triangle with a short downward sweep: toms across the keys.",
      t=(0.5, 0, 0.6, 0), e=(0.001, 0.25, 0.0, 0.08), m=(5, 0, 0.1, 1), poly=3, wave=TRI, rvmix=0.08),
    C("Crash", "DRUM", "Metallic short-loop noise with a long fade: the chip cymbal.",
      t=(0.5, 0, 0, 0), e=(0.001, 1.5, 0.0, 0.8), m=(5, 0, 0.2, -4), poly=2, wave=NOISE, noise=1, oct=1, rvmix=0.15),
    C("Game Over", "FX", "A minor arpeggio sliding down as it fades.",
      t=(D25, ARP(12), 0.7, 0), e=(0.001, 1.5, 0.0, 0.5), m=(5, 0, 0.3, -4), poly=2, arp=2, rvmix=0.2),
]
