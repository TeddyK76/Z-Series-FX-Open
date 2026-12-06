#!/usr/bin/env bash
# build_zfx.sh -- Z-Rack (four rack units, formerly Z-FX) from Z Stomp's engine: run ./build.sh first (it makes the effect
# table, the art and Z Stomp's layout that Z-FX reuses), then this.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MV="${MPC_VST:-$HERE/../mpc-vst-plugins}"
XT="${XTOOLS:-/opt/xt/x-tools/armv7-neon-linux-gnueabihf}"
CC="$XT/bin/armv7-neon-linux-gnueabihf-gcc"
STRIP="$XT/bin/armv7-neon-linux-gnueabihf-strip"
cd "$HERE"
export ZS_LOOK="${ZS_LOOK-sdk}"   # 4.6: the MPC Plugin SDK knobs and buttons, as Z-Stomp Boutique 1.1 (tools/sdk_look.py)
export ZS_KIT="${ZS_KIT-z-purple}"   # 4.7: purple knobs and buttons (tools/sdk_look.py); run ./build.sh with the same ZS_KIT first
python3 tools/gen_zfx.py
SHADOW_ART="$MV/tools/html_art.py" python3 "$MV/tools/gen_vst.py" zfx/vst/vst.json
python3 tools/skin_post.py "zfx/vst/build/skin/RB - VST - Z-Rack" zfx/vst/build/qlink_rects.json
eval "$(python3 "$MV/tools/gen_vst.py" zfx/vst/vst.json --shell)"
"$CC" -O2 -Wall -Wextra -Wno-unused-parameter -fPIC -shared -fvisibility=hidden -std=gnu11 $CFLAGS $CFLAGS_ARM \
    -Izfx/vst/build -I"$MV/wrapper" $SOURCES "$MV/wrapper/vst2_wrap.c" $LIBS -lpthread -Wl,--no-undefined \
    -static-libgcc -o "zfx/vst/build/$SO"
"$STRIP" "zfx/vst/build/$SO"
mkdir -p zfx/vst/build/extras/ZRackData
rm -rf zfx/vst/build/extras/ZRackData/IR && cp -r vst/build/extras/ZStompData/IR zfx/vst/build/extras/ZRackData/IR
rm -rf zfx/vst/build/extras/ZRackData/RevIR zfx/vst/build/extras/ZRackData/ReverbIR && cp -r data/ReverbIR zfx/vst/build/extras/ZRackData/ReverbIR
rm -rf zfx/vst/build/extras/ZRackData/NAM && cp -r data/NAM zfx/vst/build/extras/ZRackData/NAM
md5sum "zfx/vst/build/$SO"
