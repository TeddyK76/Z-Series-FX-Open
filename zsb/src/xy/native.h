/* native.h -- Z-XY Pad's own modules, built for playing from a pad: BEAT RPT, TAPE STOP, GRAIN SHFT, TR GATE,
 * DJ FILTER, ISOLATOR (tools/xy/modules.py NATIVE, in this order). Knob values arrive in the knobs' own units. */
#pragma once
#include <stdint.h>
#define NAT_LEN (1 << 18)   /* 5.9 s per channel */
enum { NAT_BRPT, NAT_STOP, NAT_GRAIN, NAT_GATE, NAT_DJF, NAT_ISO };
typedef struct { float pos, len, age, rate, gain; int on; } ngrain_t;
typedef struct {
    float bl[NAT_LEN], br[NAT_LEN];
    uint32_t w;
    /* beat repeat */
    uint32_t cap; double ph; int rep; float lpl, lpr, rgain;
    /* tape stop */
    double rp; float speed;
    /* grains */
    ngrain_t g[4]; float spawn; uint32_t seed;
    /* gate */
    double beat; float genv;
    /* filters: two state-variable stages per channel, and the isolator's splits */
    float f[4][2], iso[4][2];
} natst_t;
/* reset: the pad was just touched (start a capture, a stop, a gate cycle). v: the knobs. bpm: the tempo. */
void nat_run(int kind, natst_t *s, const float *v, float *L, float *R, int n, float bpm, int reset);
int nat_text(int kind, int k, float v, char *buf, int len);
