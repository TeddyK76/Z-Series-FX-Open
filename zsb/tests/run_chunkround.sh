#!/usr/bin/env bash
# run_chunkround.sh [chains] -- 4.4.3: Z-Rack chains through MPC SAVE / LOAD (getChunk / setChunk), as the SDK build compiles it
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE"
MV="${MPC_VST:-/root/mpc-vst-plugins}"
python3 "$MV/tools/gen_vst.py" zfx/vst/vst.json --params-h >/dev/null
SRCS="src/engine.c src/fx.c src/ir.c src/json.c src/patch.c src/u_chroma.c src/u_terra.c src/ext/chroma.c src/ext/terra.c src/nam.c"
mkdir -p zfx/vst/build/crtest && ln -sfn ../extras/ZRackData zfx/vst/build/crtest/ZRackData   # the data folder sits beside the binary, as beside the .so
gcc ${CR_CFLAGS:--O2 -DZS_NO_FILES -DRESTART_AFTER_S=10 -DSDK_STEPS} -std=gnu11 -w -DZFX -DNSLOT=4 -Isrc -Izfx/vst/build -I"$MV/wrapper" \
    $SRCS "$MV/wrapper/vst2_wrap.c" tests/chunkround.c -lm -lpthread -ldl -o zfx/vst/build/crtest/chunkround
zfx/vst/build/crtest/chunkround "${1:-40}"
