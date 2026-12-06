/* fuzztest.c <data dir> [seconds] -- 4.1: hammer the engine the way a host and a user can: random parameter writes on
 * every key (in and out of range, text and numbers), effect changes on every pedal while audio runs, patch and preset
 * changes, garbage and truncated state strings, saves, rescans, reads of every readout, odd block sizes and loud or
 * non-finite input. Run under ASan/UBSan (and TSan for the worker): it passes when nothing trips and the output stays
 * finite. Exit status = failures. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#ifndef NSLOT
#define NSLOT 8
#endif
static uint32_t rs = 1;
static uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return rs; }
static double frnd(void) { return (rnd() >> 8) / 16777216.0; }
static const char *const PK[] = {"case", "sel", "on", "fsw", "page", "name", "pg", "info", "cat", "tnum", "num", "led", "tg", "tf", "ir",
    "k1", "k2", "k3", "n1", "n2", "n3", "v1", "v2", "v3", "p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9",
    "pn1", "pn9", "e1", "e4", "p1_display", "p5_name", "k2_display"};
static const char *const GK[] = {"master", "pedal", "patch", "patch_prev", "patch_next", "rescan", "status", "info_name", "display_rev", "lfo_bpm"};
int main(int argc, char **argv) {
    const mpc_engine_t *E = mpc_engine();
    void *in = E->create(argc > 1 ? argv[1] : NULL);
    double secs = argc > 2 ? atof(argv[2]) : 20;
    static int16_t I[2 * 1024], O[2 * 1024];
    char k[48], v[512], b[4096];
    long ops = 0, blocks = 0, bad = 0;
    struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
    for (;;) {
        clock_gettime(CLOCK_MONOTONIC, &t1);
        if (t1.tv_sec - t0.tv_sec + (t1.tv_nsec - t0.tv_nsec) * 1e-9 > secs) break;
        int nops = rnd() % 8;
        for (int q = 0; q < nops; q++, ops++) {
            int what = rnd() % 100, s = 1 + rnd() % (NSLOT + 1);   /* includes one pedal past the end */
            if (what < 45) {
                snprintf(k, sizeof k, "s%d_%s", s, PK[rnd() % (sizeof PK / sizeof PK[0])]);
                int f = rnd() % 6;
                if (f == 0) snprintf(v, sizeof v, "%.5f", frnd());
                else if (f == 1) snprintf(v, sizeof v, "%d", (int)(rnd() % 700) - 50);
                else if (f == 2) snprintf(v, sizeof v, "%g", (frnd() - 0.5) * 1e9);
                else if (f == 3) snprintf(v, sizeof v, "nan");
                else if (f == 4) snprintf(v, sizeof v, "%s", "");
                else snprintf(v, sizeof v, "%d", (int)(rnd() % FX_VISIBLE));
                E->set_param(in, k, v);
            } else if (what < 60) {
                snprintf(k, sizeof k, "s%d_sel", s); snprintf(v, sizeof v, "%d", (int)(rnd() % FX_VISIBLE)); E->set_param(in, k, v);
                snprintf(k, sizeof k, "s%d_on", s); E->set_param(in, k, rnd() % 4 ? "1" : "0");
            } else if (what < 70) {
                const char *g = GK[rnd() % (sizeof GK / sizeof GK[0])];
                snprintf(v, sizeof v, "%d", (int)(rnd() % 900) - 50); E->set_param(in, g, v);
            } else if (what < 76) {   /* state: a real one, cut short, or garbage */
                E->get_param(in, "state", b, sizeof b);
                int f = rnd() % 4;
                if (f == 1) b[rnd() % (strlen(b) + 1)] = 0;
                else if (f == 2) for (int i = 0; i < 40; i++) b[rnd() % (strlen(b) + 1)] = (char)(32 + rnd() % 90);
                else if (f == 3) snprintf(b, sizeof b, "SC%d|s=%d;%d;x;;|m=%d|pt=%d", (int)(rnd() % 6), (int)rnd(), (int)rnd(), (int)(rnd() % 300) - 20, (int)rnd());
                E->set_param(in, "state", b);
            } else if (what < 77) { E->set_param(in, "save", "1"); E->set_param(in, "save", "0"); }
            else if (what < 78) { E->set_param(in, "rescan", "1"); E->set_param(in, "rescan", "0"); }
            else {   /* reads */
                if (rnd() % 3) snprintf(k, sizeof k, "s%d_%s", s, PK[rnd() % (sizeof PK / sizeof PK[0])]);
                else if (rnd() % 2) snprintf(k, sizeof k, "%s", GK[rnd() % (sizeof GK / sizeof GK[0])]);
                else snprintf(k, sizeof k, "patch:%d", (int)(rnd() % 900) - 50);
                int len = 1 + rnd() % 80;
                E->get_param(in, k, b, len);
                if (memchr(b, 0, len) == NULL) { printf("FAIL  %s: reply not terminated within %d\n", k, len); bad++; }
            }
        }
        int n = (rnd() % 5 == 0) ? 1 + rnd() % 1024 : 128;
        int loud = rnd() % 10 == 0;
        for (int i = 0; i < 2 * n; i++) I[i] = loud ? (int16_t)(rnd() & 1 ? 32767 : -32768) : (int16_t)(8000 * sin((blocks * 128 + i / 2) * 0.03));
        E->process(in, I, O, n);
        blocks++;
        if (rnd() % 50 == 0) usleep(1000);   /* let the worker in */
    }
    E->destroy(in);
    printf("%ld ops, %ld blocks; %ld failed\n", ops, blocks, bad);
    return bad != 0;
}
