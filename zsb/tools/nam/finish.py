#!/usr/bin/env python3
"""finish.py -- 4.0 beta 5: after distill_all.sh. Levels every model in data/NAM (its head_scale, so the synthetic DI
comes out at TARGET dBFS rms), and writes the folder's COPYING (GPL v3, as the source captures) and CREDITS.txt."""
import json, os, subprocess, shutil, numpy as np
Z = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.environ.get("NAM_SRC", "/home/claude/pelennor2170/nam_models")
OUT = os.path.join(Z, "data", "NAM"); DI = "/tmp/namwork/di.f32"; TARGET = -18.0
rows = [l.rstrip("\n").split("|") for l in open(os.path.join(Z, "tools", "nam", "models.txt")) if l.strip() and not l.startswith("#")]
cred = ["NAM models shipped with Z-Stomp and Z-Rack (4.0)", "",
        "Each model is a 'Feather'-size Neural Amp Modeler network trained by Z-Stomp's tools/nam/namdistill.c to match a",
        "community capture from https://github.com/pelennor2170/NAM_models (made by members of the Neural Amp Modeler",
        "Facebook group, licensed GNU GPL v3; see COPYING). The models here are distributed under the same licence.",
        "Names are the amps' model names only; the makers' brands are not used. Add your own .nam files to this folder",
        "and press RESCAN.", "", "File | source capture | captured by | ESR of the Feather copy"]
for nm, src, by in rows:
    f = os.path.join(OUT, nm + ".nam")
    if not os.path.exists(f): print("missing", nm); continue
    subprocess.run(["/tmp/namtest", f, DI, "/tmp/namwork/lv.f32"], check=True, stderr=subprocess.DEVNULL)
    y = np.fromfile("/tmp/namwork/lv.f32", "f4"); rms = 20 * np.log10(np.sqrt(np.mean(y.astype(np.float64) ** 2)) + 1e-12)
    d = json.load(open(f)); g = 10 ** ((TARGET - rms) / 20)
    if abs(20 * np.log10(g)) > 0.05:
        d["config"]["head_scale"] *= g; d["weights"][-1] *= g
        json.dump(d, open(f, "w"))
    esr = d.get("metadata", {}).get("training", {}).get("validation_esr", 0)
    full = next(x for x in sorted(os.listdir(SRC)) if src in x)
    cred.append("%s.nam | %s | %s | %.4f" % (nm, full, by, esr))
    print("%-24s %+5.1f dB  ESR %.4f" % (nm, 20 * np.log10(g), esr))
open(os.path.join(OUT, "CREDITS.txt"), "w").write("\n".join(cred) + "\n")
shutil.copy(os.path.join(SRC, "COPYING"), os.path.join(OUT, "COPYING"))
