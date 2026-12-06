/* bench.c <data dir> -- what the plugin costs: create() time and memory, audio time per 128-frame block for every
 * effect alone and for heavy chains, the spike when an effect is switched, and one UI poll (every parameter's
 * value and display text, as the wrapper reads them every 100 ms). Times are this machine's; compare builds. */
#define _GNU_SOURCE
#include "engine.h"
#include "fx_table.h"
#include "params.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static long rss_kb(void) { long a = 0, b = 0; FILE *f = fopen("/proc/self/statm", "r"); if (f) { if (fscanf(f, "%ld %ld", &a, &b) != 2) b = 0; fclose(f); } return b * (sysconf(_SC_PAGESIZE) / 1024); }
static const mpc_engine_t *E;
static void seti(void *in, const char *k, int v) { char b[16]; snprintf(b, 16, "%d", v); E->set_param(in, k, b); }
static int16_t I[256], O[256];
static void sig(long *t) { for (int j = 0; j < 128; j++, (*t)++) { double v = 0.25 * sin(*t * 0.0123) * exp(-fmod(*t / 44100.0, 0.4) * 5); I[2*j] = I[2*j+1] = (int16_t)(v * 32767); } }
int main(int argc, char **argv) {
    E = mpc_engine();
    const char *dd = argc > 1 ? argv[1] : NULL;
    long r0 = rss_kb();
    double t0 = now(); void *in = E->create(dd); double tc = now() - t0;
    long r1 = rss_kb();
    usleep(300000);   /* the worker's scan and first IR */
    long r2 = rss_kb();
    printf("create: %.2f ms, memory +%ld KB at create, +%ld KB after the scan\n", tc * 1e3, r1 - r0, r2 - r0);
    for (int s = 1; s <= 4; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); seti(in, k, 0); }
    long t = 0; double worst = 0, sum = 0, sw_worst = 0; int worst_i = 0, sw_i = 0;
    FILE *csv = fopen(argc > 2 ? argv[2] : "/dev/null", "w");
    for (int fx = 1; fx < FX_VISIBLE; fx++) {
        seti(in, "s1_sel", fx); seti(in, "s1_on", 1);
        sig(&t); double a = now(); E->process(in, I, O, 128); double sp = now() - a;   /* the switch block */
        for (int b = 0; b < 30; b++) { sig(&t); E->process(in, I, O, 128); }
        a = now(); for (int b = 0; b < 200; b++) { sig(&t); E->process(in, I, O, 128); } double us = (now() - a) / 200 * 1e6;
        sum += us; if (us > worst) { worst = us; worst_i = fx; } if (sp * 1e6 > sw_worst) { sw_worst = sp * 1e6; sw_i = fx; }
        if (csv) fprintf(csv, "%s,%.2f,%.1f\n", FX[fx].name, us, sp * 1e6);
    }
    if (csv) fclose(csv);
    printf("one effect: mean %.2f us/block, worst %.2f (%s); switch block worst %.0f us (%s)  [block = 2902 us]\n", sum / (FX_VISIBLE - 1), worst, FX[worst_i].name, sw_worst, FX[sw_i].name);
    const char *chain[4] = {"Black Sun", "Solo 100", "CabIR", "Nebula"};
    for (int s = 0; s < 4; s++) for (int fx = 1; fx < FX_VISIBLE; fx++) if (!strcmp(FX[fx].name, chain[s])) { char k[16]; snprintf(k, 16, "s%d_sel", s + 1); seti(in, k, fx); snprintf(k, 16, "s%d_on", s + 1); seti(in, k, 1); }
    usleep(200000);
    for (int b = 0; b < 50; b++) { sig(&t); E->process(in, I, O, 128); }
    double a = now(); for (int b = 0; b < 500; b++) { sig(&t); E->process(in, I, O, 128); }
    printf("chain fuzz > amp > cab IR > reverb: %.1f us/block (%.1f%% of real time here)\n", (now() - a) / 500 * 1e6, (now() - a) / 500 / 0.0029025 * 100);
    /* a UI poll */
    char buf[1024], key[96];
    a = now(); int reads = 0;
    for (int rep = 0; rep < 20; rep++)
        for (int p = 0; p < (int)(sizeof PARAMS / sizeof PARAMS[0]); p++) {
            E->get_param(in, PARAMS[p].key, buf, sizeof buf); reads++;
            snprintf(key, sizeof key, "%s_display", PARAMS[p].key); E->get_param(in, key, buf, sizeof buf); reads++;
        }
    printf("UI poll (all %d params, value + text): %.1f us\n", (int)(sizeof PARAMS / sizeof PARAMS[0]), (now() - a) / 20 * 1e6);
    a = now(); E->destroy(in); printf("destroy: %.2f ms\n", (now() - a) * 1e3);
    return 0;
}
