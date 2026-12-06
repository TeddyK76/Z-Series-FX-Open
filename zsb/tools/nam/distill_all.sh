#!/usr/bin/env bash
# distill_all.sh <worker 0|1> <workers> -- 4.0: the 50 NAM models: each Standard capture in models.txt is run over the
# synthetic DI (make_di.py) and a Feather model is trained to match it (namdistill.c) -> data/NAM/NN Name.nam
set -u
Z=/home/claude/zstomp; SRC=${NAM_SRC:-/home/claude/pelennor2170/nam_models}; W=$1; NW=$2
OUT=$Z/data/NAM; WK=/tmp/namwork; mkdir -p $OUT $WK
INIT="$SRC/Peter N HM-2_SWEDE_Feather_ESR-0.0097.nam"
[ -f $WK/di.f32 ] || python3 $Z/tools/nam/make_di.py $WK/di.f32 90
i=0
grep -v "^#" $Z/tools/nam/models.txt | while IFS='|' read nm src by; do
  i=$((i+1)); [ $(( (i-1) % NW )) -ne $W ] && continue
  [ -f "$OUT/$nm.nam" ] && continue
  f="$SRC/$(ls "$SRC" | grep -F -- "$src" | head -1)"
  /tmp/namtest "$f" $WK/di.f32 $WK/t$W.f32 2>/dev/null
  /tmp/namdistill $WK/di.f32 $WK/t$W.f32 "$INIT" "$OUT/$nm.nam" ${STEPS:-2400} "${nm:3}" 2>>$WK/log$W.txt
done
echo "worker $W done"
