/* render_all.c <out.raw> -- every browsable effect alone on pedal 1, a played riff through it at its default knobs,
 * then at a fixed pseudo-random knob setting; int16 stereo to <out.raw>, one fixed-length record per effect. Built
 * against two source trees, the records are compared (tools/compare_renders.py): the 2.5 rewrite must sound the same. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BLK 500
int main(int argc, char **argv) {
    const mpc_engine_t *E = mpc_engine(); void *in = E->create(NULL);
    FILE *f = fopen(argv[1], "wb");
    for (int s = 2; s <= 4; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); E->set_param(in, k, "0"); }
    static int16_t I[256], O[256];
    uint32_t rng = 12345;
    for (int t = 1; t < FX_VISIBLE; t++) {
        char b[32]; snprintf(b, 32, "%d", t); E->set_param(in, "s1_sel", "0");
        for (int k = 0; k < 40; k++) { memset(I, 0, sizeof I); E->process(in, I, O, 128); }   /* fade out, settle */
        E->set_param(in, "s1_sel", b); E->set_param(in, "s1_on", "1");
        rng = 12345u ^ FX[t].id;   /* 4.0: each effect its own knob setting (lists can differ between builds) */
        fprintf(stderr, "%s\n", FX[t].name);
        long tt = 0;
        for (int blk = 0; blk < BLK; blk++) {
            if (blk == BLK / 2)
                for (int k = 0; k < FX[t].np; k++) {
#ifdef FX_HAS_X
                    if (FX[t].p[k].role >= R_XGATE) continue;   /* 4.0's extra controls stay at 0 (neutral): same sound */
#endif
                    rng = rng * 1664525u + 1013904223u;
                    char key[16], v[32]; snprintf(key, 16, "s1_p%d", k + 1);
                    if (FX[t].p[k].role == R_LEVEL || FX[t].p[k].role == R_OUT) continue;

                    snprintf(v, 32, "%.4f", (rng >> 8) / 16777216.0); E->set_param(in, key, v);
                }
            for (int j = 0; j < 128; j++, tt++) {
                double ti = tt / 44100.0, ph = fmod(ti, 0.375); static const double fr[4] = {82.4, 110, 146.8, 196};
                double q = fr[(int)(ti / 0.375) % 4];
                double v = 0.3 * exp(-ph * 4) * ((2 * fmod(ti * q, 1.0) - 1) * 0.6 + 0.4 * sin(2 * M_PI * 3 * q * ti));
                I[2 * j] = (int16_t)(v * 32767); I[2 * j + 1] = (int16_t)(v * 30000);
            }
            E->process(in, I, O, 128);
            fwrite(O, 2, 256, f);
        }
    }
    fclose(f);
    E->destroy(in);
    return 0;
}
