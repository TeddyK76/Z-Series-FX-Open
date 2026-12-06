#!/usr/bin/env python3
"""open_irs.py -- the cab IR set of the public (open-source, Open MPC Catalog) builds of Z-Rack and Z-FX-Nano.

The MPC builds ship 100 cab IRs. About 60 of them are third-party captures that can't be redistributed in public, so the
open builds (ZS_OPEN=1) ship only the 33 that are this project's own voicings, under brand-neutral names, and the factory
chains that used a third-party cab use the nearest own one instead (REPLACE). Users can still add any .wav to IR/.

  python3 tools/open_irs.py <full IR folder> <out IR folder>     write the open set
  import open_irs; open_irs.irs()                                  {preset key: LIBRARY number} for tools/presets.py
"""
import os, shutil, sys

# preset key -> (the file in the full set, the open set's folder and name)
OWN = {
    "BRIT57":    ("01 British 4x12/Brit Fane 4x12 57.wav",                       "01 British 4x12/Brit Classic 4x12 57.wav"),
    "OVR121":    ("02 Mesa and Recto/Mesa-Style Oversize 4x12 V30 121.wav",      "02 US Hi-Gain/US Oversize 4x12 V30 121.wav"),
    "OVR57":     ("02 Mesa and Recto/Mesa-Style Oversize 4x12 V30 57.wav",       "02 US Hi-Gain/US Oversize 4x12 V30 57.wav"),
    "OVRBL":     ("02 Mesa and Recto/Mesa-Style Oversize 4x12 V30 Blend.wav",    "02 US Hi-Gain/US Oversize 4x12 V30 Blend.wav"),
    "R212":      ("02 Mesa and Recto/Mesa-Style Recto 2x12 V30 57.wav",          "02 US Hi-Gain/US Hi-Gain 2x12 V30 57.wav"),
    "ENGL121":   ("03 Engl Style/Engl-Style Pro 4x12 V30 121.wav",               "03 German Hi-Gain/German Pro 4x12 V30 121.wav"),
    "ENGLBL":    ("03 Engl Style/Engl-Style Pro 4x12 V30 Blend.wav",             "03 German Hi-Gain/German Pro 4x12 V30 Blend.wav"),
    "ENGLV60":   ("03 Engl Style/Engl-Style Slanted 4x12 V60 Blend.wav",         "03 German Hi-Gain/German Slant 4x12 V60 Blend.wav"),
    "OR212":     ("04 Orange Style/Orange-Style 2x12 Open Back Blend.wav",       "04 UK Boutique/UK Open 2x12 Blend.wav"),
    "OR121":     ("04 Orange Style/Orange-Style PPC 4x12 V30 121.wav",           "04 UK Boutique/UK Slab 4x12 V30 121.wav"),
    "ORBL":      ("04 Orange Style/Orange-Style PPC 4x12 V30 Blend.wav",         "04 UK Boutique/UK Slab 4x12 V30 Blend.wav"),
    "DOOM57":    ("05 Green Style/Green-Style 2x15 Doom 57.wav",                 "05 Green Speaker/Green 2x15 Doom 57.wav"),
    "DOOMBL":    ("05 Green Style/Green-Style 2x15 Doom Blend.wav",              "05 Green Speaker/Green 2x15 Doom Blend.wav"),
    "GB121":     ("05 Green Style/Green-Style 4x12 Greenback 121.wav",           "05 Green Speaker/Green 4x12 25W 121.wav"),
    "GB57":      ("05 Green Style/Green-Style 4x12 Greenback 57.wav",            "05 Green Speaker/Green 4x12 25W 57.wav"),
    "GBBL":      ("05 Green Style/Green-Style 4x12 Greenback Blend.wav",         "05 Green Speaker/Green 4x12 25W Blend.wav"),
    "B115":      ("06 Sunn 2x15 and 2x12/Bass 1x15 Ported 57.wav",               "06 Doom and Bass/Bass 1x15 Ported 57.wav"),
    "B115BL":    ("06 Sunn 2x15 and 2x12/Bass 1x15 Ported Blend.wav",            "06 Doom and Bass/Bass 1x15 Ported Blend.wav"),
    "B210":      ("06 Sunn 2x15 and 2x12/Bass 2x10 Tweeter Blend.wav",           "06 Doom and Bass/Bass 2x10 Tweeter Blend.wav"),
    "SUB18":     ("06 Sunn 2x15 and 2x12/Sunn-Style 1x18 Sub Blend.wav",         "06 Doom and Bass/Doom 1x18 Sub Blend.wav"),
    "SUNNB57":   ("06 Sunn 2x15 and 2x12/Sunn-Style 2x15 Bass 57.wav",           "06 Doom and Bass/Doom 2x15 Bass 57.wav"),
    "SUNNG121":  ("06 Sunn 2x15 and 2x12/Sunn-Style 2x15 Guitar 121.wav",        "06 Doom and Bass/Doom 2x15 Guitar 121.wav"),
    "SUNNG57":   ("06 Sunn 2x15 and 2x12/Sunn-Style 2x15 Guitar 57.wav",         "06 Doom and Bass/Doom 2x15 Guitar 57.wav"),
    "SUNN412":   ("06 Sunn 2x15 and 2x12/Sunn-Style 4x12 Model Blend.wav",       "06 Doom and Bass/Doom 4x12 Blend.wav"),
    "FRIDGE57":  ("06 Sunn 2x15 and 2x12/Sunn-Style 8x10 Fridge 57.wav",         "06 Doom and Bass/Doom 8x10 Fridge 57.wav"),
    "FRIDGEBL":  ("06 Sunn 2x15 and 2x12/Sunn-Style 8x10 Fridge Blend.wav",      "06 Doom and Bass/Doom 8x10 Fridge Blend.wav"),
    "TWD410":    ("07 Fender Combos/Tweed 4x10 57.wav",                          "07 US Combos/Tweed 4x10 57.wav"),
    "US112_121": ("07 Fender Combos/US 1x12 Open Back 121.wav",                  "07 US Combos/US 1x12 Open Back 121.wav"),
    "US112_57":  ("07 Fender Combos/US 1x12 Open Back 57.wav",                   "07 US Combos/US 1x12 Open Back 57.wav"),
    "TWIN212":   ("07 Fender Combos/US Twin 2x12 Blend.wav",                     "07 US Combos/US Dual 2x12 Blend.wav"),
    "CLASSA121": ("11 More Cabs/Class-A Blue 2x12 121.wav",                      "08 More Cabs/Class-A Blue 2x12 121.wav"),
    "CLASSA57":  ("11 More Cabs/Class-A Blue 2x12 57.wav",                       "08 More Cabs/Class-A Blue 2x12 57.wav"),
    "THIELE":    ("11 More Cabs/Thiele 1x12 Closed 121.wav",                     "08 More Cabs/Thiele 1x12 Closed 121.wav"),
}

# third-party cabs -> the own cab a factory chain uses in their place (closest in size and voice)
_HI = ["OVR121", "OVR57", "OVRBL", "ENGL121", "ENGLBL", "ENGLV60", "OR121", "ORBL", "GB121", "GB57", "R212", "SUNN412"]
_PUT = ["PUT_HAIL", "PUT_BLUE", "PUT_DROWN", "PUT_ASC", "PUT_CALL", "PUT_COLD", "PUT_DESOL", "PUT_DELIV", "PUT_DESTR", "PUT_DIG",
        "PUT_EMPTY", "PUT_EQUI", "PUT_ERR", "PUT_EVER", "PUT_SOUND", "PUT_EXT", "PUT_FIGHT", "PUT_GALL", "PUT_GRAVE", "PUT_HATE",
        "PUT_HELL", "PUT_HOLY", "PUT_HUMAN", "PUT_ATOM", "PUT_LAUGH", "PUT_WINDOW", "PUT_TEENS", "PUT_NEW", "PUT_NOLOVE", "PUT_NODE",
        "PUT_NOMAD", "PUT_RIT", "PUT_RULES", "PUT_STILL", "PUT_CLEAR", "PUT_COLLAPSE", "PUT_YOUTH", "PUT_HEART", "PUT_STARE",
        "PUT_TOTAL", "PUT_TRAG", "PUT_TYPES", "PUT_VXV", "PUT_END", "PUT_NOT", "PUT_YOU"]
REPLACE = dict(JCM_BL="BRIT57", JCM609="BRIT57", JCM57="BRIT57", RECTO="OVRBL", SUNN_PG="SUNNG121", SUNN57="SUNNG57",
               DLX_BIG="US112_121", DLX_LEAN="US112_57", DOOMSUN="DOOM57", CHUG="OVR57", BRUTAL="ENGLBL",
               M212A="OR212", M212B="OR212", M212C="OR212", M212D="OR212", M212E="OR212", M212F="OR212", M212G="OR212",
               M212RBN="OR212", M212US="OR212", M212US2="OR212",
               **{k: _HI[i % len(_HI)] for i, k in enumerate(_PUT)})

def order():
    """the open set's LIBRARY order: the engine sorts IR paths without case (engine.c cmp_fent)"""
    return sorted(OWN, key=lambda k: OWN[k][1].lower())

def irs():
    n = {k: i + 1 for i, k in enumerate(order())}
    out = dict(n)
    out.update({k: n[v] for k, v in REPLACE.items()})
    return out

README = """Cab impulse responses: the CabIR effect plays the IR picked with its CAB knob.
These 33 are this project's own cab voicings (Z-Series, GPL-3.0-or-later), mono 44.1 kHz 24-bit, 93 ms. The names describe a
cabinet type; they are not captures of anyone's cabinet.
Add your own .wav files here (any rate, 16/24/32-bit PCM or 32-bit float), then press RESCAN.
"""

def write(src, dst):
    shutil.rmtree(dst, ignore_errors=True)
    for k in order():
        a, b = OWN[k]
        os.makedirs(os.path.dirname(os.path.join(dst, b)), exist_ok=True)
        shutil.copyfile(os.path.join(src, a), os.path.join(dst, b))
    open(os.path.join(dst, "README.txt"), "w").write(README)
    print("open_irs: %d own cab IRs -> %s" % (len(OWN), dst))

if __name__ == "__main__":
    write(sys.argv[1], sys.argv[2])
