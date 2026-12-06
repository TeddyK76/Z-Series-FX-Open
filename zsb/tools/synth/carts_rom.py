"""ROMPLER carts. Tone: t1 LAYER (B's level), t2 START (skip into the attack), t3 OCTAVE (centre = 0), t4 WIDTH.
Hidden: seta / setb (bank set names, setb optional), bint (B's interval, semitones), bdet (B's detune, cents), bvel
(B follows velocity, 0..1), aint (A's interval)."""
import json, os
from cartlib import *

X = ["seta", "setb", "bint", "bdet", "bvel", "aint"]
SETS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rom_sets.json")))
def S(name): return SETS.index(name)

def C(name, typ, desc, a, b=None, layer=0.0, width=0.0, e=(0.002, 1.0, 1.0, 0.5), cut=20000, res=0.0, env=0.0, m=(5.0, 0.0, 0.3, 0.0), **x):
    d = dict(poly=10, ftype=LP12, keytrk=0.0, vels=0.6, rvmix=0.2, fdec=0.6)
    d.update(x)
    d["seta"] = S(a)
    if b: d["setb"] = S(b) + 1
    return make(X, name, typ, desc, t=(layer, 0.0, 0.5, width), f=(cut, res, env, 0.0), e=e, m=m, **d)

ONE = (0.001, 15.0, 1.0, 0.4)        # a one-shot sample plays its own decay
SUS = lambda att, rel: (att, 1.0, 1.0, rel)

ENGINE = dict(
    key="ROM", name="ROMPLER", title="ROMPLER",
    info=["Multisampled instruments in two layers.",
          "Orchestra and keys from VSCO 2 Community",
          "Edition (CC0); pianos, guitars, choirs,",
          "mallets and pads rendered for Z-Synth.",
          "TONE: LAYER  START  OCTAVE  WIDTH",
          "WIDTH spreads layer A left and B right.",
          "Samples: ZSynthData/ROM. 10 voices.",
          "The ROM loads in the background at start."],
    carts=[
    C("Upright Piano", "KEYS", "A real upright piano, sampled every few keys. Honest and woody.", "Upright Piano", e=ONE, rvmix=0.2),
    C("Piano and Strings", "KEYS", "Piano with a violin section underneath that swells in.", "Upright Piano", "Violins", layer=0.45, width=0.3,
      e=(0.002, 15.0, 1.0, 0.8), rvmix=0.3),
    C("Piano Pad", "KEYS", "Piano strike with a soft additive pad holding the chord.", "Upright Piano", "Air Pad", layer=0.4, e=(0.002, 15.0, 1.0, 1.2), rvmix=0.35, chorus=0.3),
    C("Tine Keys", "KEYS", "A rendered tine electric piano with chorus.", "Tine Piano", e=ONE, chorus=0.5, rvmix=0.2),
    C("Reed Keys", "KEYS", "A rendered reed electric piano with a slow tremolo.", "Reed Piano", e=ONE, m=(4.0, 0.45, 0.3, 0.0), lfodest=AMP, rvmix=0.2),
    C("Pipe Organ", "ORGAN", "A church pipe organ, full stops.", "Pipe Organ", e=SUS(0.02, 0.6), rvmix=0.35, rvsize=0.85),
    C("Cathedral Organ", "ORGAN", "The pipe organ with an octave rank on top in a huge space.", "Pipe Organ", "Pipe Organ", layer=0.5, bint=12,
      e=SUS(0.03, 1.2), rvmix=0.5, rvsize=0.95),
    C("String Section", "STRINGS", "Violins with cellos an octave under: the whole section.", "Violins", "Cellos", layer=0.6, bint=-12,
      width=0.4, e=SUS(0.12, 0.6), rvmix=0.35),
    C("Violas", "STRINGS", "The viola section: warmer and darker than violins.", "Violas", e=SUS(0.12, 0.5), rvmix=0.3),
    C("Cellos", "STRINGS", "The cello section, rich and singing.", "Cellos", e=SUS(0.1, 0.5), rvmix=0.3),
    C("Tremolo Strings", "STRINGS", "Cellos bowing tremolo: tension for film cues.", "Cello Tremolo", e=SUS(0.05, 0.4), rvmix=0.35),
    C("Solo Violin", "STRINGS", "One violin with vibrato. Expressive leads.", "Solo Violin", e=SUS(0.08, 0.4), poly=4, rvmix=0.3),
    C("Pizzicato", "STRINGS", "Plucked violins, short and bouncy.", "Pizzicato", e=ONE, rvmix=0.3),
    C("Concert Harp", "PLUCK", "A concert harp across the range. Glissandos and arpeggios.", "Harp", e=ONE, rvmix=0.35),
    C("Upright Bass", "BASS", "Plucked double bass for jazz lines.", "Upright Bass", e=ONE, rvmix=0.1),
    C("French Horns", "BRASS", "Warm, noble horns for long notes.", "French Horn", e=SUS(0.06, 0.5), rvmix=0.35),
    C("Trumpet", "BRASS", "A bright open trumpet.", "Trumpet", e=SUS(0.02, 0.3), poly=4, rvmix=0.25),
    C("Muted Trumpet", "BRASS", "Straight-muted trumpet: thin and focused.", "Muted Trumpet", e=SUS(0.02, 0.3), poly=4, rvmix=0.25),
    C("Trombone", "BRASS", "A tenor trombone, round and broad.", "Trombone", e=SUS(0.03, 0.35), rvmix=0.25),
    C("Tuba", "BRASS", "The low brass foundation.", "Tuba", e=SUS(0.04, 0.35), rvmix=0.2),
    C("Brass Section", "BRASS", "Trumpets with trombones an octave down, played together.", "Trumpet", "Trombone", layer=0.6, bint=-12,
      width=0.35, e=SUS(0.03, 0.4), rvmix=0.3),
    C("Flute", "LEAD", "A concert flute with vibrato.", "Flute", e=SUS(0.05, 0.35), rvmix=0.3),
    C("Oboe", "LEAD", "Reedy, plaintive oboe.", "Oboe", e=SUS(0.04, 0.3), rvmix=0.3),
    C("Clarinet", "LEAD", "A woody clarinet, smooth in every register.", "Clarinet", e=SUS(0.04, 0.3), rvmix=0.3),
    C("Bassoon", "BASS", "The bassoon: comic or mournful, your call.", "Bassoon", e=SUS(0.04, 0.3), rvmix=0.25),
    C("Woodwinds", "STRINGS", "Flute over clarinet: a soft woodwind blend.", "Flute", "Clarinet", layer=0.6, bint=-12, width=0.3,
      e=SUS(0.06, 0.4), rvmix=0.35),
    C("Glockenspiel", "BELL", "Steel bars, bright and ringing.", "Glockenspiel", e=ONE, rvmix=0.3),
    C("Marimba", "PERC", "Rosewood bars with deep resonators.", "Marimba", e=ONE, rvmix=0.25),
    C("Xylophone", "PERC", "Hard, dry and bright.", "Xylophone", e=ONE, rvmix=0.25),
    C("Vibraphone", "PERC", "A rendered vibraphone with the motor's tremolo on the LFO.", "Vibraphone", e=ONE, m=(5.0, 0.4, 0.3, 0.0), lfodest=AMP, rvmix=0.3),
    C("Kalimba", "PERC", "A rendered thumb piano: plucked metal tines.", "Kalimba", e=ONE, rvmix=0.3),
    C("Music Box", "BELL", "A tiny comb of tuned steel teeth.", "Music Box", e=ONE, rvmix=0.4, oct=1),
    C("Steel Drum", "PERC", "A rendered steel pan.", "Steel Drum", e=ONE, rvmix=0.3),
    C("Nylon Guitar", "PLUCK", "A plucked nylon string with a little body.", "Nylon Guitar", e=ONE, rvmix=0.25),
    C("Steel Guitar", "PLUCK", "Bright steel strings for strummed chords.", "Steel Guitar", e=ONE, width=0.3, rvmix=0.25),
    C("Clean Guitar", "PLUCK", "A clean electric with a long sustain and chorus.", "Clean Guitar", e=ONE, chorus=0.4, rvmix=0.25, dlmix=0.12),
    C("Finger Bass", "BASS", "A plucked electric bass, round and solid.", "Finger Bass", e=ONE, rvmix=0.05),
    C("Choir Aah", "CHOIR", "A rendered choir singing 'aah'.", "Choir Aah", e=SUS(0.25, 0.8), rvmix=0.45, rvsize=0.8),
    C("Choir Ooh", "CHOIR", "Soft 'ooh' voices.", "Choir Ooh", e=SUS(0.3, 0.8), rvmix=0.45, rvsize=0.8),
    C("Analog Strings", "STRINGS", "A rendered string machine: seven saws and chorus.", "Analog Strings", e=SUS(0.2, 0.6), chorus=0.6, rvmix=0.3),
    C("Air Pad", "PAD", "Slowly beating additive partials.", "Air Pad", e=SUS(0.5, 1.2), rvmix=0.45),
    C("Glass Pad", "PAD", "Odd harmonics only: hollow and glassy.", "Glass Pad", "Air Pad", layer=0.3, bint=12, width=0.5,
      e=SUS(0.6, 1.4), rvmix=0.5),
    C("Breath Pad", "TEXTURE", "Pitched breath through resonant filters.", "Breath", e=SUS(0.4, 1.0), rvmix=0.5),
    C("Digital Wave", "KEYS", "A fixed digital wave with a filter envelope. Eighties hybrid keys.", "Digital Wave", cut=1500, res=0.2, env=0.45,
      e=(0.002, 1.0, 0.6, 0.5), fdec=0.5, rvmix=0.25, chorus=0.3),
    ])

# ---- 1.1: fourteen more
ENGINE["carts"] += [
    C("Octave Piano", "KEYS", "The upright doubled an octave up: bright honky-tonk sparkle.", "Upright Piano", "Upright Piano", layer=0.45, bint=12, bdet=6,
      width=0.3, e=ONE, rvmix=0.25),
    C("Piano Choir", "KEYS", "Piano with a soft choir behind every chord.", "Upright Piano", "Choir Ooh", layer=0.4, width=0.3, e=(0.002, 15.0, 1.0, 1.0), rvmix=0.4),
    C("Tine and Pad", "KEYS", "Tine piano over a glass pad: the ballad sound.", "Tine Piano", "Glass Pad", layer=0.35, width=0.4, e=(0.002, 15.0, 1.0, 1.2),
      chorus=0.4, rvmix=0.35),
    C("Full Orchestra", "STRINGS", "Strings with horns an octave down: the tutti chord.", "Violins", "French Horn", layer=0.55, bint=-12, width=0.5,
      e=SUS(0.1, 0.7), rvmix=0.45, rvsize=0.8),
    C("Low Strings", "STRINGS", "Cellos doubled an octave down. Dark and heavy.", "Cellos", "Cellos", layer=0.6, bint=-12, e=SUS(0.12, 0.6), rvmix=0.35),
    C("Octave Strings", "STRINGS", "Violins in octaves for soaring lines.", "Violins", "Violins", layer=0.5, bint=12, width=0.4, e=SUS(0.12, 0.6), rvmix=0.4),
    C("Slow Strings", "STRINGS", "Violins and violas with a one-second swell.", "Violins", "Violas", layer=0.6, width=0.5, e=SUS(1.0, 1.5), rvmix=0.45),
    C("Pizz and Harp", "PLUCK", "Pizzicato strings with a harp ringing after them.", "Pizzicato", "Harp", layer=0.6, width=0.4, e=ONE, rvmix=0.35),
    C("Low Brass", "BRASS", "Trombones over tuba an octave down: weight for the finale.", "Trombone", "Tuba", layer=0.6, bint=-12, e=SUS(0.04, 0.4), rvmix=0.3),
    C("Horn and Strings", "BRASS", "French horns with cellos: the warm film-score bed.", "French Horn", "Cellos", layer=0.5, width=0.4, e=SUS(0.1, 0.7), rvmix=0.4),
    C("Flute and Harp", "PLUCK", "A harp pluck with a flute holding the note.", "Harp", "Flute", layer=0.45, width=0.3, e=(0.002, 15.0, 1.0, 0.6), rvmix=0.4),
    C("Bell Mallets", "BELL", "Glockenspiel over vibraphone, an octave apart.", "Vibraphone", "Glockenspiel", layer=0.5, bint=12, width=0.4, e=ONE, rvmix=0.35),
    C("Wood Mallets", "PERC", "Marimba with a xylophone edge on the attack.", "Marimba", "Xylophone", layer=0.4, bvel=0.8, e=ONE, rvmix=0.25),
    C("Twelve String", "PLUCK", "Steel guitar doubled an octave up and detuned.", "Steel Guitar", "Steel Guitar", layer=0.6, bint=12, bdet=8, width=0.5,
      e=ONE, chorus=0.3, rvmix=0.3),
]
