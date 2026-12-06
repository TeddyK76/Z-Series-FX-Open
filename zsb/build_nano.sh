#!/usr/bin/env bash
# build_nano.sh -- Z-FX-Nano (one effect per instance, every Z-Stomp module, no presets, no log, no files written): run ./build.sh first (it makes the effect
# table and the art Z-FX-Nano reuses), then this. Engine: src/nano.c.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MV="${MPC_VST:-$HERE/../mpc-vst-plugins}"
XT="${XTOOLS:-/opt/xt/x-tools/armv7-neon-linux-gnueabihf}"
CC="$XT/bin/armv7-neon-linux-gnueabihf-gcc"
STRIP="$XT/bin/armv7-neon-linux-gnueabihf-strip"
cd "$HERE"
export ZS_LOOK="${ZS_LOOK-sdk}" ZS_KIT="${ZS_KIT-z-purple}"   # 1.5: the SDK controls in purple, as Z-Rack 4.7 (run ./build.sh with the same ZS_KIT first)
python3 tools/gen_nano.py
SHADOW_ART="$MV/tools/html_art.py" python3 "$MV/tools/gen_vst.py" nano/vst/vst.json
python3 tools/skin_post.py "nano/vst/build/skin/RB - VST - Z-FX-Nano" nano/vst/build/qlink_rects.json
eval "$(python3 "$MV/tools/gen_vst.py" nano/vst/vst.json --shell)"
"$CC" -O2 -Wall -Wextra -Wno-unused-parameter -Wno-format-truncation -fPIC -shared -fvisibility=hidden -std=gnu11 $CFLAGS $CFLAGS_ARM \
    -Inano/vst/build -I"$MV/wrapper" $SOURCES "$MV/wrapper/vst2_wrap.c" $LIBS -lpthread -Wl,--no-undefined \
    -static-libgcc -o "nano/vst/build/$SO"
"$STRIP" "nano/vst/build/$SO"
D=nano/vst/build/extras/ZFXNanoData
rm -rf "$D" && mkdir -p "$D"
cp -r vst/build/extras/ZStompData/IR "$D/IR"
cp -r data/ReverbIR "$D/ReverbIR"
cp -r data/NAM "$D/NAM"
md5sum "nano/vst/build/$SO"
