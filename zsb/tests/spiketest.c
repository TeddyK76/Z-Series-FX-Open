/* spiketest.c <data dir> -- 4.1: the audio thread's worst blocks (thread CPU time, so other load does not count) when effects change: every effect is switched in on
 * pedal 1 while audio runs (the worker attaches its memory), and the slowest block around each change is reported.
 * Prints the ten worst effects; exit 0. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
typedef struct { double us; int t; } w_t;
static int cmpw(const void *a, const void *b) { double d = ((const w_t *)b)->us - ((const w_t *)a)->us; return d > 0 ? 1 : d < 0 ? -1 : 0; }
int main(int argc, char **argv) {
    const mpc_engine_t *E = mpc_engine();
    void *in = E->create(argv[1]);
    usleep(300000);
    for (int s = 2; s <= 8; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); E->set_param(in, k, "0"); }
    static int16_t I[256], O[256];
    w_t *W = calloc(FX_VISIBLE, sizeof(w_t));
    long tt = 0;
    for (int t = 1; t < FX_VISIBLE; t++) {
        char b[16]; snprintf(b, 16, "%d", t); E->set_param(in, "s1_sel", b); E->set_param(in, "s1_on", "1");
        double worst = 0;
        for (int k = 0; k < 60; k++) {
            for (int j = 0; j < 256; j++, tt++) I[j] = (int16_t)(6000 * sin(tt * 0.02));
            double t0 = now(); E->process(in, I, O, 128); double d = now() - t0;
            if (d > worst) worst = d;
            usleep(k < 10 ? 2000 : 200);
        }
        W[t].us = worst * 1e6; W[t].t = t;
    }
    qsort(W + 1, FX_VISIBLE - 1, sizeof(w_t), cmpw);
    for (int i = 1; i <= 10; i++) printf("%-10s worst block %7.1f us\n", FX[W[i].t].name, W[i].us);
    E->destroy(in);
    return 0;
}
