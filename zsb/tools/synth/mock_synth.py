#!/usr/bin/env python3
"""mock_synth.py <out dir> [engine cart ...] -- Z-Synth's two pages as they look with real engine values (the
mock_ui.py renderer over synth/vst): for each engine/cart pair, mock_synth_<e>_<c>.png and mock_info_<e>_<c>.png."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
os.environ["MOCK_VST"] = os.path.join(ROOT, "synth", "vst")
sys.path.insert(0, os.path.dirname(HERE))
import mock_ui as M

def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    pairs = sys.argv[2:] or ["0", "0"]
    eng = M.Engine(os.path.join(ROOT, "synth", "test", "zsshell"), os.path.join(ROOT, "synth", "data"))
    tabs = M.parse_layout()
    eng.p.stdin.write("wait\n"); eng.p.stdin.flush(); time.sleep(0.5)
    for e, c in zip(pairs[0::2], pairs[1::2]):
        eng.set("engine", e); eng.set("cart_in", c); eng.play(4)
        M.render(eng, tabs["SYNTH"]).save(os.path.join(out, "mock_synth_%s_%s.png" % (e, c)))
        M.render(eng, tabs["INFO"]).save(os.path.join(out, "mock_info_%s_%s.png" % (e, c)))
    print("wrote", out)

if __name__ == "__main__":
    main()
