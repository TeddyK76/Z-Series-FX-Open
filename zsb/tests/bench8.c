/* bench8.c <data dir> -- CPU of whole chains (us per 128-frame block, mean and worst after warm-up) and the process's
 * memory, for the before/after of the 4.0 rebuild. Chains by effect name; the plugin's slot count (NSLOT) is filled
 * from the front. */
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
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static long rss_kb(void) { FILE *f = fopen("/proc/self/status", "r"); char l[256]; long v = 0; while (f && fgets(l, sizeof l, f)) if (!strncmp(l, "VmRSS:", 6)) v = atol(l + 6); if (f) fclose(f); return v; }
static int find(const char *n) { for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, n)) return i; return 0; }
int main(int argc, char **argv) {
    const mpc_engine_t *E = mpc_engine();
    long r0 = rss_kb();
    void *in = E->create(argv[1]);
    usleep(300000);
    printf("memory: +%ld KB after create (rss %ld KB)\n", rss_kb() - r0, rss_kb());
    static const char *CH[][8] = {
        {"T Scream", "Solo 100", "CabIR", "NoiseGate", "Chorus", "AnalogDly", "Hall", "Comp"},
        {"King Buzz", "ChromaMov", "Delay", "IR Verb", "Glue 4K", "THRU", "THRU", "THRU"},
        {"Desk 73", "FET 76", "Reel 15", "RV-7K", "Ladder 24", "MicroCosm", "ChromaCon", "M/S Width"},
        {"IR Verb", "IR Verb", "IR Verb", "IR Verb", "IR Verb", "IR Verb", "IR Verb", "IR Verb"},
        {"DreamHvn", "Sunbather", "Glide Wal", "Koi Ohms", "MTV Clean", "JesuHeart", "Purple Hz", "Lateral"},
        {"THRU", "THRU", "THRU", "THRU", "THRU", "THRU", "THRU", "THRU"},
    };
    static const char *NM[] = {"guitar rig 8", "artist + space", "studio + units", "8 x IR Verb", "8 artist rigs", "empty"};
    static int16_t I[256], O[256];
    for (int c = 0; c < 6; c++) {
        for (int s = 0; s < NSLOT; s++) {
            char k[16], v[16]; snprintf(k, 16, "s%d_sel", s + 1); snprintf(v, 16, "%d", find(CH[c][s])); E->set_param(in, k, v);
            snprintf(k, 16, "s%d_on", s + 1); E->set_param(in, k, "1");
        }
        for (int b = 0; b < 300; b++) { for (int j = 0; j < 256; j++) I[j] = (int16_t)(3000 * sin(j * 0.05 + b)); E->process(in, I, O, 128); if (b % 20 == 0) usleep(3000); }
        double sum = 0, worst = 0; int nb = 2000;
        for (int b = 0; b < nb; b++) {
            for (int j = 0; j < 256; j++) I[j] = (int16_t)(3000 * sin((b * 128 + j / 2) * 0.03));
            double t0 = now(); E->process(in, I, O, 128); double d = now() - t0;
            sum += d; if (d > worst) worst = d;
        }
        printf("%-16s mean %6.1f us  worst %6.1f us  (%.1f%% of a block)  rss %ld KB\n", NM[c], sum / nb * 1e6, worst * 1e6, sum / nb / 0.0029025 * 100, rss_kb());
    }
    E->destroy(in);
    return 0;
}
