#!/usr/bin/env bash
# run_n4host.sh -- build tests/n4host.c with the real VST2 wrapper and Z-FX-Nano-4's engine, and run it
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE"
MV="${MPC_VST:-/root/mpc-vst-plugins}"
python3 "$MV/tools/gen_vst.py" nano4/vst/vst.json --params-h >/dev/null
eval "$(python3 "$MV/tools/gen_vst.py" nano4/vst/vst.json --shell)"
gcc -O2 -std=gnu11 -Wno-format-truncation $CFLAGS -Isrc -Inano4/vst/build -I"$MV/wrapper" $SOURCES "$MV/wrapper/vst2_wrap.c" tests/n4host.c -lm -lpthread -ldl -o /tmp/claude-0/n4host
/tmp/claude-0/n4host
