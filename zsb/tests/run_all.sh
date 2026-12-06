#!/usr/bin/env bash
# run_all.sh -- 4.0 rebuild: every engine test for both plugins (x86, -O2), after ./build.sh and ./build_zfx.sh.
# Exit status = number of failing tests.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "$HERE"
MV="${MPC_VST:-/root/mpc-vst-plugins}"
SRCS="src/engine.c src/fx.c src/ir.c src/json.c src/patch.c src/u_chroma.c src/u_terra.c src/ext/chroma.c src/ext/terra.c src/nam.c src/boutique/zb.c src/boutique/p_space.c src/boutique/p_drive.c src/boutique/p_jhs.c src/boutique/p_dirt.c src/boutique/p_mod.c src/boutique/p_time.c src/boutique/p_odd.c -DZB_LIB -ffast-math"
OUT="${TEST_OUT:-/tmp/zs_tests}"; mkdir -p "$OUT"
DS=vst/build/extras/ZStompData; DR=zfx/vst/build/extras/ZRackData
bad=0
run() {   # name, rack(0/1), args...
    local n=$1 r=$2; shift 2
    local fl="-Ivst/build"; [ "$r" = 1 ] && fl="-DZFX -DNSLOT=4 -Izfx/vst/build -Ivst/build"
    if ! gcc ${TEST_CFLAGS:--O2} -Isrc $fl -I"$MV/wrapper" $SRCS tests/$n.c -lm -lpthread -o "$OUT/$n$r" 2>"$OUT/$n$r.cc"; then
        echo "BUILD FAIL $n"; bad=$((bad+1)); return; fi
    if "$OUT/$n$r" "$@" > "$OUT/$n$r.log" 2>&1; then echo "ok    $n ($([ "$r" = 1 ] && echo Z-Rack || echo Z-Stomp)): $(tail -1 "$OUT/$n$r.log")"
    else echo "FAIL  $n ($([ "$r" = 1 ] && echo Z-Rack || echo Z-Stomp)): $(grep -m3 FAIL "$OUT/$n$r.log" | tr '\n' ' ')"; bad=$((bad+1)); fi
}
T=$(mktemp -d); cp -r $DS/IR $DS/ReverbIR $DS/NAM "$T/"
run eng40test 0 "$T"
run m40test 0 $DS
run presettest 0 $DS
run presettest 1 $DR
run zfxtest 1 $DR
run xtest 0 $DS
run bqtest 0 $DS
run bqtest 1 $DR
run changedtest 0 $DS
run clicktest 0 $DS
run infotest 0 $DS
run irvtest 0 $DS 40
run jittertest 0 $DS
run fuzztest 0 "$T" 30
run fuzztest 1 "$T" 30
rm -rf "$T"
echo "$bad failing"
exit $bad
