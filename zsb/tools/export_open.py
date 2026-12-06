#!/usr/bin/env python3
"""export_open.py <out folder> -- the public, open-source tree (Z-Series-FX-Open) that builds Z-Rack and Z-FX-Nano for the
Open MPC Catalog, from this private tree.

Left out: the third-party cab IR packs (data/ir_sources, and every IR the full builds ship that isn't this project's own),
build outputs (sdk/, tests binaries), the regular Z-Stomp tree. The data folders get the 33 own cab IRs (tools/open_irs.py),
and an OPEN_EDITION file at the root makes tools/presets.py point the factory chains at them."""
import os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ZSB = os.path.dirname(HERE)
REPO = os.path.dirname(ZSB)
OUT = os.path.abspath(sys.argv[1])

def tracked(prefix):
    return subprocess.check_output(["git", "-C", REPO, "ls-files", "-z", prefix]).decode().split("\0")

SKIP = ("zsb/data/ir_sources/", "zsb/sdk/", "zsb/vst/build/extras/ZStompData/IR/", "zsb/zfx/vst/build/extras/ZRackData/IR/",
        "zsb/nano/vst/build/extras/ZFXNanoData/IR/")
shutil.rmtree(OUT, ignore_errors=True)
n = 0
for top in ("zsb", "mpc-vst-plugins", "sunfamily", "resources", "third_party"):
    for f in tracked(top):
        if not f or f.startswith(SKIP) or "/.live/" in f or os.path.basename(f).startswith("hostlog"): continue
        if f.startswith("zsb/tests/") and not os.path.splitext(f)[1]: continue   # built test programs
        src = os.path.join(REPO, f)
        if not os.path.isfile(src): continue
        dst = os.path.join(OUT, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
# the own cab IRs where the builds look for them
shutil.copytree(os.path.join(ZSB, "data", "cab_ir_open"), os.path.join(OUT, "zsb", "vst", "build", "extras", "ZStompData", "IR"))
open(os.path.join(OUT, "zsb", "OPEN_EDITION"), "w").write(
    "This tree builds the open-source edition: own cab IRs only (tools/open_irs.py), factory chains pointed at them.\n")
print("export_open: %d files -> %s" % (n, OUT))
