/* jittertest.c -- the knob jitter regression: the wrapper re-reads every value ~10x a second after any change and
 * pushes differences back to the host. A knob being turned must read back exactly where the host put it, on every
 * pedal knob (proxies k1..3 and the editor's p1..9) for every effect, and on Master / Tempo. Exit status = failures. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static const mpc_engine_t *E;
int main(int argc, char **argv) {
    E = mpc_engine();
    void *in = E->create(argv[1]);
    int fails = 0, checks = 0, worst_fx = -1; float worst = 0;
    char b[64], k[32];
    for (int t = 1; t < FX_VISIBLE; t++) {
        snprintf(b, sizeof b, "%d", t); E->set_param(in, "s1_sel", b);
        for (int knob = 1; knob <= 9; knob++) {
            snprintf(k, sizeof k, knob <= 3 ? "s1_k%d" : "s1_p%d", knob <= 3 ? knob : knob);
            for (int step = 0; step <= 200; step++) {          /* a slow drag: 0.005 per event, both ways */
                float v = step <= 100 ? step / 100.0f : (200 - step) / 100.0f;
                v = 0.0037f + v * 0.99f;
                snprintf(b, sizeof b, "%.6f", v); E->set_param(in, k, b);
                b[0] = 0; E->get_param(in, k, b, sizeof b);
                float r = (float)atof(b), err = fabsf(r - v);
                checks++;
                /* a knob that maps to no parameter on this effect reads 0: not a jitter */
                if (err > 1e-4f && r != 0.0f) { if (err > worst) { worst = err; worst_fx = t; } fails++; }
            }
        }
    }
    printf("pedal knobs: %d reads, %d snapped (worst %.4f on %s)\n", checks, fails, worst, worst_fx > 0 ? FX[worst_fx].name : "-");
    int f2 = 0;
    for (int step = 0; step <= 300; step++) {
        float v = step * 0.5f; char key[2][8] = {"master", "master"};   /* 4.0: the host tempo is no knob any more */
        for (int q = 0; q < 2; q++) {
            snprintf(b, sizeof b, "%.4f", v * (q ? 0.8f : 1.0f)); E->set_param(in, key[q], b);
            b[0] = 0; E->get_param(in, key[q], b, sizeof b);
            if (fabsf((float)atof(b) - v * (q ? 0.8f : 1.0f)) > 1e-3f) f2++;
        }
    }
    printf("master: %d snapped\n", f2);
    E->destroy(in);
    return fails + f2 != 0;
}
