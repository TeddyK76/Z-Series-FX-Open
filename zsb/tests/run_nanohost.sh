#!/usr/bin/env bash
# run_nanohost.sh -- build tests/nanohost.c with the real VST2 wrapper and Z-FX-Nano's engine, and run it
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE"
MV="${MPC_VST:-/root/mpc-vst-plugins}"
python3 "$MV/tools/gen_vst.py" nano/vst/vst.json --params-h >/dev/null
eval "$(python3 "$MV/tools/gen_vst.py" nano/vst/vst.json --shell)"
gcc -O2 -std=gnu11 -Wno-format-truncation $CFLAGS -Isrc -Inano/vst/build -I"$MV/wrapper" $SOURCES "$MV/wrapper/vst2_wrap.c" tests/nanohost.c -lm -lpthread -ldl -o /tmp/claude-0/nanohost
/tmp/claude-0/nanohost
