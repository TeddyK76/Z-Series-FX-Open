#!/usr/bin/env python3
"""gen_params.py -- vst/params.json for Z Stomp MPC 2 (four pedals). Version 2 started a fresh parameter list;
from here on it is append only (vst/params.lock)."""
import json, os, sys, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
hdr = open(os.path.join(ROOT, "src/fx_table.h")).read()
FX_VISIBLE = int(re.search(r"#define FX_VISIBLE (\d+)", hdr).group(1))
names = re.findall(r'^  \{"([^"]*)", 0x', hdr, re.M)            # FX[0..], table order
FX_OPTIONS = ["THRU"] + names[1:FX_VISIBLE]                     # selector option i = effect index i
for i, n in enumerate(FX_OPTIONS):                                 # two effects can share a name: number the later one
    if n in FX_OPTIONS[:i]: FX_OPTIONS[i] = n + " 2"
assert len(set(FX_OPTIONS)) == len(FX_OPTIONS), "effect names must be unique for the selector"
# the boot patch (factory patch 1): each pedal's selector default is the effect it starts on
_ids = [int(x, 16) for x in re.findall(r'\{"[^"]*", (0x[0-9a-f]+)u, FAM_', hdr)]
_fac = open(os.path.join(ROOT, "src/factory.h")).read()
_boot = re.search(r'static const factory_t FACTORY_STOMP\[\] = \{\s*\{"[^"]*", (?:"[^"]*", )?(\d+), \{(.*?)\}\},\n', _fac, re.S)
BOOT = [0, 0, 0, 0]
for j, fid in enumerate(re.findall(r'\{(0x[0-9a-f]+)u, 1', _boot.group(2))[:4]):
    t = _ids.index(int(fid, 16))
    BOOT[j] = t if t < FX_VISIBLE else 0
CATS = ["THRU", "DYNAMICS", "FILTER", "DRIVE", "AMP", "MODULATION", "SFX", "DELAY", "REVERB", "NAM", "CAB", "PACK", "STUDIO", "ARTIST"]
STYLES = ["ALL", "CLEAN", "DIRT", "AMBIENT", "WEIRD"]
NSLOT, LIBROWS = 4, 8

P = []
def add(**kw): P.append(kw)
def ro(key, name):
    add(key=key, name=name, type="readout", display="string")

add(key="master", name="Out Level", min=0, max=150, default=100)
add(key="pedal", name="All FX", options=["BYPASS", "ON"], default=1)
add(key="tempo", name="Tempo", min=0, max=250, default=0, dynamic_display=True, legacy=True)   # 3.6: no knob (host tempo)
add(key="patch", name="Patch", min=0, max=767, default=0, display="int", dynamic_display=True, refresh_display=True, nudge_pct=3)   # 3.6: 417 factory patches -- a click or Q-Link event steps one
add(key="patch_prev", name="Patch <", min=0, max=1, momentary=True, step_of="patch", step_delta=-1)
add(key="patch_next", name="Patch >", min=0, max=1, momentary=True, step_of="patch", step_delta=1)
add(key="style", name="Random Style", options=STYLES, default=0)
ro("top_patch", "Patch Name")
P[-1]["legacy"] = True   # 3.6: no patch bar on STOMP
ro("status", "Status")
for s in range(1, NSLOT + 1):
    # the effect: s<n>_sel is the one you turn (one effect per wheel click / Q-Link event); s<n>_fx mirrors it as an
    # option list, only so the screen's title picture can follow it
    add(key="s%d_sel" % s, name="FX%d Effect" % s, min=0, max=len(FX_OPTIONS) - 1, default=BOOT[s - 1], display="int",
        dynamic_display=True, nudge_pct=10)
    # 2.5: a plain number now (no 364-name option list per pedal for MPC to carry); same values, same positions
    add(key="s%d_fx" % s, name="FX%d Title" % s, min=0, max=len(FX_OPTIONS) - 1, default=BOOT[s - 1], display="int", live=True, legacy=True)
    add(key="s%d_fx_prev" % s, name="FX%d <" % s, min=0, max=1, momentary=True, step_of="s%d_sel" % s, step_delta=-1, legacy=True)
    add(key="s%d_fx_next" % s, name="FX%d >" % s, min=0, max=1, momentary=True, step_of="s%d_sel" % s, step_delta=1, legacy=True)
    add(key="s%d_on" % s, name="FX%d On" % s, options=["OFF", "ON"], default=0)
    add(key="s%d_led" % s, name="FX%d LED" % s, options=["OFF", "ON"], default=0, live=True)
    add(key="s%d_fsw" % s, name="FX%d Switch" % s, min=0, max=1, momentary=True)
    add(key="s%d_page" % s, name="FX%d Page" % s, min=0, max=1, momentary=True)
    add(key="s%d_lock" % s, name="FX%d Lock" % s, options=["FREE", "LOCK"], default=0)
    add(key="s%d_cat" % s, name="FX%d Category" % s, options=CATS, default=0, live=True)
    for j in (1, 2, 3):
        add(key="s%d_k%d" % (s, j), name="FX%d Knob %d" % (s, j), min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True)
    for k in range(1, 10):
        add(key="s%d_p%d" % (s, k), name="FX%d Param %d" % (s, k), min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True)
    ro("s%d_name" % s, "FX%d Name" % s)
    ro("s%d_pg" % s, "FX%d Page" % s)
    ro("s%d_info" % s, "FX%d Info" % s)
    for j in (1, 2, 3):
        ro("s%d_n%d" % (s, j), "FX%d Screen Name %d" % (s, j))
        ro("s%d_v%d" % (s, j), "FX%d Screen Value %d" % (s, j))
for r in range(1, LIBROWS + 1):
    add(key="lib_%d" % r, name="Library %d" % r, min=0, max=1, type="slot", display="string")
ro("info_name", "Info Name")
ro("info_src", "Info Source")
for s in range(1, NSLOT + 1):
    ro("info_fx%d" % s, "Info FX%d" % s)
ro("info_meta", "Info Meta")
add(key="randomize", name="Randomize", min=0, max=1, momentary=True)
add(key="morph", name="Morph", min=0, max=1, momentary=True)
add(key="undo", name="Undo", min=0, max=1, momentary=True)
add(key="save", name="Save Patch", min=0, max=1, momentary=True)
add(key="rescan", name="Rescan", min=0, max=1, momentary=True)
add(key="morph_amt", name="Morph Amount", min=0, max=100, default=30, display="int", dynamic_display=True)
add(key="ir_file", name="Cab IR", min=0, max=128, default=0, display="int", dynamic_display=True, nudge_pct=4)   # 2.3: 100 IRs + room for 28 of your own; small turns step one IR
add(key="ir_prev", name="IR <", min=0, max=1, momentary=True, step_of="ir_file", step_delta=-1)
add(key="ir_next", name="IR >", min=0, max=1, momentary=True, step_of="ir_file", step_delta=1)

# 2.1: the screen titles are two shared filmstrips (meters) per pedal instead of 265 pictures each: s<n>_half picks
# the strip, s<n>_ta / s<n>_tb are the frame in it (appended: the parameter list is append only)
NA = (len(FX_OPTIONS) + 1) // 2
for s in range(1, NSLOT + 1):
    add(key="s%d_half" % s, name="FX%d Title Half" % s, options=["A", "B"], default=1 if BOOT[s - 1] >= NA else 0, live=True, legacy=True)
    add(key="s%d_ta" % s, name="FX%d Title A" % s, min=0, max=NA - 1, default=BOOT[s - 1] if BOOT[s - 1] < NA else 0, display="int", live=True, legacy=True)
    add(key="s%d_tb" % s, name="FX%d Title B" % s, min=0, max=len(FX_OPTIONS) - NA - 1, default=BOOT[s - 1] - NA if BOOT[s - 1] >= NA else 0, display="int", live=True, legacy=True)

# 2.2.3: the screen's top row -- the effect's number within its type, and out of all of them (appended)
for s in range(1, NSLOT + 1):
    ro("s%d_tnum" % s, "FX%d Type Number" % s)
    ro("s%d_num" % s, "FX%d Number" % s)

# 2.3: the SETTINGS page -- each pedal's case finish, and its 20 swatches (appended)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from cases import CASES, DEFAULT
for s in range(1, 5):
    add(key="s%d_case" % s, name="FX%d Case" % s, options=[c[0] for c in CASES], default=DEFAULT[s - 1], refresh_display=True)
    for c in range(1, len(CASES) + 1):
        add(key="s%d_cs_%d" % (s, c), name="FX%d Swatch %d" % (s, c), options=["", "ON"], default=1 if c - 1 == DEFAULT[s - 1] else 0, refresh_display=True, legacy=True)   # (4.0: no SETTINGS page)

# 2.4: each effect's description, two lines on its PEDAL page (appended)
for s in range(1, NSLOT + 1):
    for j in (1, 2):
        ro("s%d_e%d" % (s, j), "FX%d About %d" % (s, j))
# 3.0: a third description line (appended)
for s in range(1, NSLOT + 1):
    ro("s%d_e3" % s, "FX%d About 3" % s)
# 3.2: the screen title as a group of filmstrips (G1..Gn) and the frame in it (appended; replaces half/ta/tb)
TITLE_PER = 12288 // 134
NG = (len(FX_OPTIONS) + TITLE_PER - 1) // TITLE_PER
for s in range(1, NSLOT + 1):
    b = BOOT[s - 1]
    add(key="s%d_tg" % s, name="FX%d Title Group" % s, options=["G%d" % (g + 1) for g in range(NG)], default=b // TITLE_PER, live=True)
    add(key="s%d_tf" % s, name="FX%d Title Frame" % s, min=0, max=TITLE_PER - 1, default=b % TITLE_PER, display="int", live=True)
# 3.6: jump the LIBRARY list to the previous / next group of patches (appended)
add(key="grp_prev", name="Group <", min=0, max=1, momentary=True, legacy=True)   # (3.6.1: off the page)
add(key="grp_next", name="Group >", min=0, max=1, momentary=True, legacy=True)
# 4.0: pedals 5..8 (appended: every per-pedal parameter a page shows, in the same order as pedals 1..4 have them)
for s in range(5, 9):
    add(key="s%d_sel" % s, name="FX%d Effect" % s, min=0, max=len(FX_OPTIONS) - 1, default=0, display="int", dynamic_display=True, nudge_pct=10)
    add(key="s%d_on" % s, name="FX%d On" % s, options=["OFF", "ON"], default=0)
    add(key="s%d_led" % s, name="FX%d LED" % s, options=["OFF", "ON"], default=0, live=True)
    add(key="s%d_fsw" % s, name="FX%d Switch" % s, min=0, max=1, momentary=True)
    add(key="s%d_page" % s, name="FX%d Page" % s, min=0, max=1, momentary=True)
    add(key="s%d_lock" % s, name="FX%d Lock" % s, options=["FREE", "LOCK"], default=0)
    add(key="s%d_cat" % s, name="FX%d Category" % s, options=CATS, default=0, live=True)
    for j in (1, 2, 3):
        add(key="s%d_k%d" % (s, j), name="FX%d Knob %d" % (s, j), min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True)
    for k in range(1, 10):
        add(key="s%d_p%d" % (s, k), name="FX%d Param %d" % (s, k), min=0.0, max=1.0, default=0.5, dynamic_name=True, dynamic_display=True)
    ro("s%d_name" % s, "FX%d Name" % s)
    ro("s%d_pg" % s, "FX%d Page" % s)
    ro("s%d_info" % s, "FX%d Info" % s)
    for j in (1, 2, 3):
        ro("s%d_n%d" % (s, j), "FX%d Screen Name %d" % (s, j))
        ro("s%d_v%d" % (s, j), "FX%d Screen Value %d" % (s, j))
    ro("s%d_tnum" % s, "FX%d Type Number" % s)
    ro("s%d_num" % s, "FX%d Number" % s)
    add(key="s%d_case" % s, name="FX%d Case" % s, options=[c[0] for c in CASES], default=DEFAULT[(s - 1) % 4], refresh_display=True)
    for j in (1, 2, 3):
        ro("s%d_e%d" % (s, j), "FX%d About %d" % (s, j))
    add(key="s%d_tg" % s, name="FX%d Title Group" % s, options=["G%d" % (g + 1) for g in range(NG)], default=0, live=True)
    add(key="s%d_tf" % s, name="FX%d Title Frame" % s, min=0, max=TITLE_PER - 1, default=0, display="int", live=True)
for s in range(5, 9):
    ro("info_fx%d" % s, "Info FX%d" % s)
# 4.0 beta 2: a fourth description line (appended)
for s in range(1, 9):
    ro("s%d_e4" % s, "FX%d About 4" % s)
open(os.path.join(ROOT, "src", "cases.h"), "w").write(
    "/* generated by tools/gen_params.py from tools/cases.py */\n#pragma once\n#define N_CASES %d\n" % len(CASES) +
    "static const char *const CASE_NAMES[N_CASES] = {" + ", ".join('"%s"' % c[0] for c in CASES) + "};\n" +
    "static const int CASE_DEFAULT[4] = {" + ", ".join(str(d) for d in DEFAULT) + "};\n")

os.makedirs(os.path.join(ROOT, "vst"), exist_ok=True)
json.dump({"name": "Z-Stomp", "params": P}, open(os.path.join(ROOT, "vst/params.json"), "w"), indent=1)
print("params:", len(P), " FX options:", len(FX_OPTIONS), " boot:", [FX_OPTIONS[b] for b in BOOT])
