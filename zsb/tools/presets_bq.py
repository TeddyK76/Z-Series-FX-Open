"""presets_bq.py -- the boutique pedals in factory patches (Z-Rack 4.5, Z-Stomp Boutique).

B(name, voicing=None, **knobs) -> (effect name, {knob: raw value}) for gen_factory:
  name     the pedal's name in the plugin ("Nine Pines", "Iron Spool"...)
  voicing  one of the pedal's own Z-Boutique presets ("Singing Lead", "Dub Space", "TS9"...): its settings are the start
  knobs    then any knob by its plugin name: 0..100 for a dial, an option's label (or index) for a switch, True/False for
           a footswitch ("FS Boos"=True)
Every name is checked here, so a typo fails the build."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import importlib.util
_spec = importlib.util.spec_from_file_location("zb_presets", os.path.join(HERE, "boutique", "presets.py"))
ZBP = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ZBP)
import bq_swap

PEDALS = {p["key"]: p for p in json.load(open(os.path.join(HERE, "boutique", "pedals.json")))}
_SWAP = json.load(open(os.path.join(ROOT, "vst", "build", "bq_swap.json")))
BYNAME = {_SWAP["rename"][old]: PEDALS[key] for key, old in _SWAP["pairs"].items()}
REPLACED = set(_SWAP["rename"])            # Z-Stomp effects the pedals took the place of: not to be used by name

def _knobs(p):
    """the plugin's knobs for pedal p, as bq_swap.apply builds them: (name, kind, n options, option labels, ctl index)"""
    out = []
    for i, c in enumerate(p["ctl"][:9]):
        q = c.get("qname", c["label"])
        if c["t"] in ("sw", "rot"):
            labels = bq_swap.OPTNAMES.get((p["key"], c["label"]), "|".join(c["opts"])).split("|")
            out.append((bq_swap.knob_name(q), "opt", len(labels), labels, i))
        else:
            out.append((bq_swap.knob_name(q), "dial", 100, None, i))
    for f in p["fs"]:
        if len(out) >= 9 or f["kind"] == "tap": continue
        out.append(("FS " + bq_swap.knob_name(f["label"])[:4], "fs", 2, ["Off", "On"], None))
    return out

def voicings(name):
    return [n for n, _ in ZBP.build(BYNAME[name])]

def B(name, voicing=None, **kw):
    if name not in BYNAME: sys.exit("presets_bq: no boutique pedal %r" % name)
    p = BYNAME[name]; ks = _knobs(p)
    vals = {}
    for kn, kind, n, labels, ci in ks:   # the pedal's own defaults
        if kind == "dial": vals[kn] = int(round(p["ctl"][ci]["d"] * 100))
        elif kind == "opt": vals[kn] = int(p["ctl"][ci]["d"])
        else: vals[kn] = int(next(f["on"] for f in p["fs"] if ("FS " + bq_swap.knob_name(f["label"])[:4]) == kn))
    if voicing:
        pre = dict(ZBP.build(p))
        if voicing not in pre: sys.exit("presets_bq: %s has no voicing %r (%s)" % (name, voicing, ", ".join(pre)))
        for ci, v in pre[voicing].items():
            for kn, kind, n, labels, cj in ks:
                if cj == ci:
                    vals[kn] = int(round(v * 100)) if kind == "dial" else int(round(v * (n - 1)))
    names = {k[0]: k for k in ks}
    for k, v in kw.items():
        k2 = k.replace("_", " ")
        if k2 not in names:
            k3 = next((x for x in names if x.replace(" ", "").replace("-", "").lower() == k.replace("_", "").lower()), None)
            if not k3: sys.exit("presets_bq: %s has no knob %r (%s)" % (name, k, ", ".join(names)))
            k2 = k3
        kn, kind, n, labels, _ = names[k2]
        if kind == "dial": vals[kn] = int(round(v))
        elif isinstance(v, bool): vals[kn] = int(v)
        elif isinstance(v, str):
            if v not in labels: sys.exit("presets_bq: %s %s has no option %r (%s)" % (name, kn, v, "|".join(labels)))
            vals[kn] = labels.index(v)
        else: vals[kn] = int(v)
        if not 0 <= vals[kn] <= (100 if kind == "dial" else n - 1): sys.exit("presets_bq: %s %s=%r out of range" % (name, kn, v))
    return (name, vals)

def level_knob(name):
    """the pedal's own output knob for level matching: (knob, max, 0 dB step, taper exponent) -- the pedals' output
    knobs are audio-taper, so level_presets.py moves them by a cube root of the error"""
    if name not in BYNAME: return None
    for kn, kind, n, labels, ci in _knobs(BYNAME[name]):
        if kind == "dial" and kn in ("Vol", "Level", "Mastr", "Loud"):
            return kn, 100, 0, 3
    return None
