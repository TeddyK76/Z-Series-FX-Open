#!/usr/bin/env bash
# build.sh -- Z-Stomp for MPC OS (armv7 VST2, glibc <= 2.31).
#   MPC_VST=/path/to/mpc-vst-plugins XTOOLS=/path/to/x-tools/armv7-neon-linux-gnueabihf ./build.sh
# 1. regenerate the effect table, factory patches, parameter list, layout and artwork
# 2. build the skin (TUI.json + PNGs) with mpc-vst-plugins' gen_vst.py and its browser renderer (Playwright Chromium)
# 3. cross-compile the .so with any armhf GCC whose sysroot glibc is <= 2.31 (tttapa/toolchains armv7-neon-linux-gnueabihf
#    ships glibc 2.27; mpc-vst-plugins' own build_port.sh does the same in the arm32v7/gcc:11-bullseye Docker image)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MV="${MPC_VST:-$HERE/../mpc-vst-plugins}"
XT="${XTOOLS:-/opt/xt/x-tools/armv7-neon-linux-gnueabihf}"
CC="$XT/bin/armv7-neon-linux-gnueabihf-gcc"
STRIP="$XT/bin/armv7-neon-linux-gnueabihf-strip"
READELF="$XT/bin/armv7-neon-linux-gnueabihf-readelf"
cd "$HERE"
# Z-Stomp Boutique 1.1: the MPC Plugin SDK's knobs and buttons (tools/sdk_look.py). ZS_LOOK= (empty) builds the 1.0 look,
# which Z-Rack and Z-FX-Nano use: run ZS_LOOK= ./build.sh before build_zfx.sh / build_nano.sh.
export ZS_LOOK="${ZS_LOOK-sdk}"

python3 tools/gen_fx.py
mkdir -p vst/build/extras/ZStompData
rm -rf vst/build/extras/ZStompData/RevIR vst/build/extras/ZStompData/ReverbIR && cp -r data/ReverbIR vst/build/extras/ZStompData/ReverbIR   # 4.0: the IR Verb's spaces
rm -rf vst/build/extras/ZStompData/NAM && cp -r data/NAM vst/build/extras/ZStompData/NAM   # 4.0 beta 5: the NAM Amp's models
python3 tools/gen_factory.py
python3 tools/gen_params.py
python3 tools/gen_ui.py
SHADOW_ART="$MV/tools/html_art.py" python3 "$MV/tools/gen_vst.py" vst/vst.json
[ -f tools/skin_post.py ] && python3 tools/skin_post.py "vst/build/skin/RB - VST - Z-Stomp Boutique"

eval "$(python3 "$MV/tools/gen_vst.py" vst/vst.json --shell)"
mkdir -p vst/build
"$CC" -O2 -Wall -Wextra -Wno-unused-parameter -fPIC -shared -fvisibility=hidden -std=gnu11 $CFLAGS $CFLAGS_ARM \
    -Ivst/build -I"$MV/wrapper" $SOURCES "$MV/wrapper/vst2_wrap.c" $LIBS -lpthread -Wl,--no-undefined \
    -static-libgcc -o "vst/build/$SO"
"$STRIP" "vst/build/$SO"
echo "exported: $("$READELF" --dyn-syms -W "vst/build/$SO" | grep -E ' GLOBAL .* [0-9]+ [A-Za-z]' | grep -v UND | awk '{print $8}' | tr '\n' ' ')"
echo "highest glibc: $("$READELF" -V "vst/build/$SO" | grep -o 'GLIBC_[0-9.]*' | sort -uV | tail -1) (MPC OS 2.x has 2.32, 3.x 2.39)"
md5sum "vst/build/$SO"
