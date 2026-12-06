#!/usr/bin/env python3
"""gen_extra_cabs.py <out> -- 2.3: cabinet types the IR library lacked, drawn the same way as Solid-Sun's own cabs
(../solidsun/tools/gen_cabs.py: measured-style magnitude curves, minimum phase, one cabinet reflection). Voicings in the
style of common cab families; not captures of anyone's cabinet."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "solidsun", "tools"))
import gen_cabs as G

G.CABS = [  # folder, name, (res, q, lp, order, peaks), mics, reflection (ms, dB)
    ("British 4x12", "Brit 1960 4x12 Greenback", (92, 1.25, 4800, 8, [(350, 1.5, 1), (1150, 3.5, 1.1), (2300, 2.5, 1.4), (3400, -2.5, 2), (6000, -6, 3)]), ("57", "121"), (0.9, -17)),
    ("British 4x12", "Brit Fane 4x12", (88, 1.1, 5600, 8, [(200, 1.0, 1), (900, 1.5, 1), (2600, 3.0, 1.4), (4200, 2.0, 2)]), ("57", "Blend"), (1.0, -18)),
    ("Fender Combos", "US 1x12 Open Back", (120, 0.75, 5600, 6, [(180, 1.5, 0.8), (700, -1.5, 1), (2400, 2.5, 1.3), (4200, 2.0, 1.8)]), ("57", "121"), (2.4, -11)),
    ("Fender Combos", "US Twin 2x12", (105, 0.8, 6200, 6, [(150, 1.0, 0.8), (500, -2.5, 0.9), (2600, 3.0, 1.3), (5000, 2.5, 2)]), ("57", "Blend"), (2.0, -12)),
    ("Fender Combos", "Tweed 4x10", (95, 0.9, 5200, 6, [(160, 1.5, 0.8), (800, 1.5, 1), (2200, 2.5, 1.3), (3800, 1.0, 2)]), ("57", "Blend"), (1.8, -12)),
    ("More Cabs", "Class-A Blue 2x12", (100, 0.85, 6000, 6, [(250, 0.5, 1), (1100, 2.5, 1.0), (2800, 4.0, 1.4), (4800, 3.0, 2)]), ("57", "121"), (2.1, -12)),
    ("More Cabs", "Boutique 2x12 Open", (108, 0.8, 5800, 6, [(220, 1.0, 1), (1000, 2.0, 1.1), (3000, 3.0, 1.5)]), ("57", "Blend"), (2.0, -12)),
    ("More Cabs", "Thiele 1x12 Closed", (82, 1.0, 5200, 8, [(110, 2.5, 0.8), (600, -1.0, 1), (2200, 2.5, 1.3), (3800, 1.5, 2)]), ("57", "121"), (0.6, -16)),
    ("Sunn 2x15 and 2x12", "Bass 1x15 Ported", (48, 0.9, 2600, 8, [(75, 3.0, 0.8), (300, -1.5, 0.7), (800, 1.0, 1), (1800, 1.5, 1.2)]), ("57", "Blend"), (1.4, -18)),
    ("Sunn 2x15 and 2x12", "Bass 2x10 Tweeter", (62, 1.0, 7500, 6, [(95, 2.0, 0.8), (400, -1.0, 0.8), (2000, 1.5, 1.2), (5500, 3.0, 2)]), ("57", "Blend"), (1.0, -16)),
]
if __name__ == "__main__":
    G.main(sys.argv[1])
