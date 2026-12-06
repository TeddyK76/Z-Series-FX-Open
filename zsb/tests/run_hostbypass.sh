#!/usr/bin/env bash
# run_hostbypass.sh [rack] -- 4.1.1: build tests/hostbypass.c with the real VST2 wrapper (as tools/test_port.sh does) and run it
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE"
MV="${MPC_VST:-/root/mpc-vst-plugins}"
CFG=vst/vst.json; FL=""; B=vst/build
[ "${1:-}" = rack ] && { CFG=zfx/vst/vst.json; FL="-DZFX -DNSLOT=4"; B=zfx/vst/build; }
[ "${1:-}" = quad ] && { CFG=quad/vst/vst.json; FL="-DQUAD -DNSLOT=4"; B=quad/vst/build; }
python3 "$MV/tools/gen_vst.py" $CFG --params-h >/dev/null
SRCS="src/engine.c src/fx.c src/ir.c src/json.c src/patch.c src/u_chroma.c src/u_terra.c src/ext/chroma.c src/ext/terra.c src/nam.c $(ls src/boutique/*.c | tr "\n" " ") -DZB_LIB -ffast-math"
[ "${1:-}" = quad ] && SRCS="src/quad.c src/fx.c src/ir.c src/json.c src/u_chroma.c src/u_terra.c src/ext/chroma.c src/ext/terra.c src/nam.c"
gcc ${HB_CFLAGS:--O2} -std=gnu11 -Wno-format-truncation $FL -Isrc -I$B -I"$MV/wrapper" $SRCS "$MV/wrapper/vst2_wrap.c" tests/hostbypass.c -lm -lpthread -ldl -o /tmp/hostbypass_${1:-stomp}
/tmp/hostbypass_${1:-stomp}
