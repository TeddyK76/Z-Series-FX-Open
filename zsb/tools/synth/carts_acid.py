"""ACID carts (Open303). Tone: t1 WAVE (saw..square), t2 ACCENT, t3 SLIDE, t4 DECAY (the filter envelope's).
Cutoff, Resonance, Env (env mod) and Drive work as on the hardware's panel plus a drive stage; Attack is the filter
envelope's attack, Decay/Sustain/Release the amp's. Accent: velocity >= 100. Slide: overlap the notes.
Hidden: dtype (0 tanh, 1 hard clip, 2 fold, 3 fuzz), hpf (pre-filter high-pass Hz), fbhp (feedback high-pass Hz),
mode (0 = the 303 filter; 2 LP12, 3 LP18, 4 LP24, 1 LP6, 9 BP12/12), post (a tone low-pass Hz), tune (cents), accdec
(accent decay ms), sqph (square phase), sub (a square an octave under, following the 303's envelope)."""
from cartlib import *

X = ["dtype", "hpf", "fbhp", "mode", "post", "tune", "accdec", "sqph", "sub"]

def C(name, typ, desc, wave=0.0, accent=0.5, slide=60, decay=400, cut=500, res=0.7, env=0.5, drive=0.0,
      fatt=3.0, amp_dec=1200, sus=0.0, rel=8, rate=2.0, depth=0.0, space=0.3, vol=0.0, **x):
    d = dict(poly=1, lfodest=FILT, rvmix=0.08)
    d.update(x)
    c = make(X, name, typ, desc, m=(rate, depth, space, vol), **d)
    k = c.knobs
    k[0] = wave; k[1] = accent
    k[2] = round(math.sqrt(max(slide - 5, 0) / 400.0), 4)
    k[3] = round(math.sqrt(max(decay - 80, 0) / 2900.0), 4)
    k[4] = round(math.log(cut / 40.0) / math.log(150.0), 4)
    k[5] = res; k[6] = env; k[7] = drive
    k[8] = round(math.sqrt(max(fatt - 0.3, 0) / 60.0), 4)
    k[9] = round(math.sqrt(max(amp_dec - 30, 0) / 3000.0), 4)
    k[10] = sus
    k[11] = round(math.sqrt(max(rel - 1, 0) / 800.0), 4)
    return c

ENGINE = dict(
    key="ACID", name="ACID", title="ACID",
    info=["Robin Schmidt's Open303 (MIT): a model of",
          "the TB-303 bassline voice -- saw/square",
          "blend, its filter, accent and slide -- plus",
          "a Z-Synth drive stage and tone filter.",
          "Accent: velocity 100+. Slide: overlap notes.",
          "TONE: WAVE  ACCENT  SLIDE  DECAY",
          "ATTACK is the filter's; the rest the amp's.",
          "Monophonic, like the original."],
    carts=[
    C("Classic Squelch", "ACID", "Saw, high resonance, envelope up: the sound that started it all.", cut=420, res=0.85, env=0.6, decay=350),
    C("Square Acid", "ACID", "The square wave version: hollow and rubbery.", wave=1.0, cut=500, res=0.8, env=0.55, decay=400),
    C("Deep Acid", "BASS", "Low cutoff, gentle envelope and a sub underneath. Bass first, acid second.", cut=220, res=0.6, env=0.35, decay=500, sub=0.6),
    C("Screamer", "ACID", "Resonance near the edge into fuzz. Loud.", cut=600, res=0.92, env=0.7, decay=300, drive=0.7, dtype=3, vol=-4),
    C("Acid Fuzz", "ACID", "Asymmetric fuzz after the filter: thick and buzzing.", cut=450, res=0.75, env=0.55, drive=0.6, dtype=3, vol=-3),
    C("Folded Acid", "ACID", "A wave folder after the filter makes every peak sing.", cut=380, res=0.8, env=0.6, drive=0.5, dtype=2, vol=-3),
    C("Rubber Acid", "BASS", "Short decay, little resonance: a bouncy, plucked line.", cut=350, res=0.45, env=0.65, decay=180),
    C("Liquid Acid", "ACID", "Long slides, delay and reverb. Melts.", slide=180, cut=520, res=0.82, env=0.5, decay=600,
      space=0.3, dlmix=0.3, dldiv=D8D, dlfb=0.45, rvmix=0.2),
    C("Hard Clip Acid", "ACID", "A hard clipper squares off the squelch. Aggressive and bright.", cut=480, res=0.8, env=0.6, drive=0.55, dtype=1, vol=-5),
    C("Morning Acid", "ACID", "A 4-pole low-pass instead of the 303's: smooth, warm, mellow.", cut=600, res=0.6, env=0.45, decay=700, mode=4, rvmix=0.2),
    C("Warehouse", "ACID", "Driven, with a dotted-eighth echo bouncing off concrete.", cut=440, res=0.85, env=0.6, drive=0.35,
      dlmix=0.25, dldiv=D8D, dlfb=0.4, rvmix=0.15),
    C("Acid Rain", "ACID", "Long decay into a big hall. Every note blooms.", cut=380, res=0.8, env=0.55, decay=1500, rvmix=0.45, rvsize=0.85),
    C("Wobble Acid", "ACID", "The LFO sweeps the cutoff under the envelope.", cut=420, res=0.8, env=0.4, decay=500, rate=1.5, depth=0.5, lfoshape=1),
    C("Bubble", "ACID", "High resonance, small envelope, short decay: bubbling.", cut=700, res=0.9, env=0.3, decay=150),
    C("Chirp", "ACID", "Very short decay with a big envelope: each note chirps.", cut=300, res=0.85, env=0.85, decay=100),
    C("Sub Acid", "BASS", "A strong sub octave under a dark line. For big systems.", cut=280, res=0.7, env=0.45, decay=450, sub=0.8),
    C("Octave Acid", "ACID", "The whole line an octave up: a squealing top line.", cut=700, res=0.85, env=0.55, decay=300, oct=1, vol=-2),
    C("Low Acid", "BASS", "An octave down. Growling sub-acid.", cut=250, res=0.75, env=0.5, decay=500, oct=-1, vol=2),
    C("Acid Lead", "LEAD", "Square, an octave up, driven, with delay: play melodies with it.", wave=1.0, cut=900, res=0.7, env=0.45,
      decay=600, drive=0.3, oct=1, slide=90, dlmix=0.25, dldiv=D8D, rvmix=0.15, vol=-3),
    C("Tape Acid", "ACID", "Soft saturation and a tape-dark top end.", cut=480, res=0.8, env=0.55, drive=0.35, post=3200, vol=-1),
    C("Bright Acid", "ACID", "A high-passed, crisp line that cuts through a mix.", cut=650, res=0.8, env=0.6, hpf=180, post=16000),
    C("Thin Acid", "ACID", "All squelch, no bass: high-passed hard for layering.", cut=900, res=0.85, env=0.5, hpf=400, vol=2),
    C("Acid Bandpass", "ACID", "A band-pass filter: vocal, nasal, honky.", cut=700, res=0.7, env=0.55, mode=9, vol=4),
    C("Four Pole Acid", "ACID", "24 dB low-pass: rounder resonance, deeper cut.", cut=450, res=0.75, env=0.6, mode=4),
    C("Gentle Acid", "ACID", "A 6 dB filter: the envelope moves the brightness, not a peak.", cut=300, res=0.3, env=0.6, mode=1, vol=-4),
    C("Accent Hammer", "ACID", "Full accent with a snappy accent decay. Play hard to hit hard.", accent=1.0, cut=400, res=0.85, env=0.55, accdec=120),
    C("Slow Slide", "ACID", "Very long slides: overlapping notes glide like a theremin.", slide=320, cut=500, res=0.8, env=0.45, decay=600),
    C("Acid Perc", "DRUM", "A short amp decay: plucked, percussive acid hits.", cut=500, res=0.85, env=0.7, decay=200, amp_dec=160, rvmix=0.15),
    C("Acid Drone", "TEXTURE", "Amp held open and a slow LFO on the filter: a squelching drone.", cut=350, res=0.85, env=0.3, sus=1.0,
      rel=300, rate=0.2, depth=0.6, rvmix=0.3),
    C("Half Square", "ACID", "Saw and square half and half: between the two classics.", wave=0.5, cut=480, res=0.8, env=0.55),
    C("Psy Acid", "ACID", "Tight decay, screaming resonance and a sixteenth-dotted echo.", cut=600, res=0.92, env=0.65, decay=160,
      dlmix=0.3, dldiv=D16D, dlfb=0.4),
    C("Dub Acid", "ACID", "Dark and spacious: quarter-dotted delay with a long tail.", cut=320, res=0.75, env=0.4, decay=700,
      dlmix=0.35, dldiv=D4D, dlfb=0.55, rvmix=0.3, post=4000),
    C("Gritty Acid", "ACID", "Wave folding into a dark tone filter: grimy and thick.", cut=420, res=0.8, env=0.55, drive=0.6, dtype=2, post=5000, vol=-2),
    C("Acid Whistle", "LEAD", "Self-oscillating resonance with the amp held: whistles that follow the notes.", cut=900, res=0.98, env=0.15,
      sus=1.0, rel=120, oct=1, slide=120, rvmix=0.25, vol=-6),
    C("Midnight Acid", "ACID", "Dark cutoff, long decay and chorus. Late-night patience.", cut=260, res=0.8, env=0.45, decay=1800, chorus=0.4, rvmix=0.25),
    C("Acid Stab", "KEYS", "Short amp, high resonance, chorus and reverb: a squelchy stab.", wave=0.3, cut=700, res=0.85, env=0.5,
      amp_dec=250, chorus=0.5, rvmix=0.35),
    ])

# ---- 1.1: fourteen more
ENGINE["carts"] += [
    C("Soft Clip Acid", "ACID", "Gentle saturation: louder and rounder, the squelch intact.", cut=450, res=0.8, env=0.55, drive=0.25, vol=-1),
    C("Three Pole Acid", "ACID", "An 18 dB low-pass: between the 303 and a ladder.", cut=480, res=0.8, env=0.6, mode=3),
    C("Two Pole Acid", "ACID", "A 12 dB filter: brighter, buzzier, less squelch.", cut=420, res=0.7, env=0.6, mode=2, vol=-2),
    C("Fast Acid", "ACID", "Very short slide and decay for 150 BPM lines.", slide=20, cut=520, res=0.85, env=0.6, decay=120),
    C("Long Tail Acid", "ACID", "The filter takes three seconds to close. Slow lines only.", cut=300, res=0.85, env=0.7, decay=2900, rvmix=0.2),
    C("Closed Acid", "BASS", "Filter nearly shut, no envelope: a dark throb you open by hand.", cut=120, res=0.8, env=0.1, decay=400, vol=4),
    C("Open Acid", "ACID", "Filter wide open: raw oscillator with a resonant edge.", cut=3000, res=0.6, env=0.2, vol=-4),
    C("Square Sub Acid", "BASS", "Square wave with the sub under it: the fattest line here.", wave=1.0, cut=300, res=0.7, env=0.5, sub=0.7, vol=-1),
    C("Tremolo Acid", "ACID", "The LFO chops the volume in time with the squelch.", cut=480, res=0.8, env=0.55, rate=8.0, depth=0.7, lfodest=AMP, lfoshape=2),
    C("Random Acid", "ACID", "A sample-and-hold LFO throws the cutoff somewhere new each step.", cut=500, res=0.85, env=0.3, rate=8.0, depth=0.6, lfoshape=4),
    C("PWM Acid", "ACID", "The LFO sweeps between saw and square as the line plays.", wave=0.5, cut=500, res=0.75, env=0.5, rate=0.5, depth=0.5, lfodest=TONE),
    C("Chorus Acid", "ACID", "Wide chorus on a classic line: thick and swimming.", cut=440, res=0.82, env=0.55, chorus=0.8, rvmix=0.15),
    C("Cavern Acid", "ACID", "A huge reverb with the delay feeding it. Far away.", cut=420, res=0.85, env=0.55, decay=500, rvmix=0.6, rvsize=0.95,
      dlmix=0.2, dldiv=D4, dlfb=0.4, space=0.4),
    C("Detuned Acid", "ACID", "Tuned 30 cents flat: layer it with another line for a beating pair.", cut=460, res=0.8, env=0.55, tune=-30),
]
