"""cases.py -- 2.3: the pedal case finishes on the SETTINGS page: the MPC channel colours (approximated) plus black,
gunmetal grey, white and silver steel. (name, finish, colour, print ink). finish: enamel | steel.
gen_params.py writes src/cases.h from this; gen_ui.py draws every case and swatch from it."""
DARK, LIGHT = (24, 16, 10), (246, 238, 226)
CASES = [
    ("RED",        "enamel", (190, 34, 30),   LIGHT),
    ("ORANGE",     "enamel", (226, 112, 28),  DARK),
    ("AMBER",      "enamel", (236, 160, 36),  DARK),
    ("YELLOW",     "enamel", (232, 206, 48),  DARK),
    ("LIME",       "enamel", (150, 200, 56),  DARK),
    ("GREEN",      "enamel", (64, 150, 78),   LIGHT),
    ("TEAL",       "enamel", (30, 146, 136),  LIGHT),
    ("CYAN",       "enamel", (44, 178, 208),  DARK),
    ("BLUE",       "enamel", (138, 196, 232), DARK),
    ("COBALT",     "enamel", (48, 96, 196),   LIGHT),
    ("INDIGO",     "enamel", (88, 78, 186),   LIGHT),
    ("PURPLE",     "enamel", (138, 70, 178),  LIGHT),
    ("MAGENTA",    "enamel", (198, 58, 166),  LIGHT),
    ("PINK",       "enamel", (236, 120, 168), DARK),
    ("ROSE",       "enamel", (196, 78, 98),   LIGHT),
    ("BROWN",      "enamel", (124, 78, 48),   LIGHT),
    ("BLACK",      "enamel", (30, 30, 32),    LIGHT),
    ("GUNMETAL",   "enamel", (60, 64, 70),    LIGHT),   # 3.6.5: dark industrial grey (was RUSTED; same slot, so saved projects keep it)
    ("WHITE",      "enamel", (234, 232, 224), DARK),
    ("SILVER",     "steel",  (178, 182, 188), DARK),
]
DEFAULT = [1, 0, 8, 5]   # pedal 1..4: orange, red, blue, green (the 2.2 look)
