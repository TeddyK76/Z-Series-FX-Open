/* presettest.c <data dir> -- 3.6: every factory patch, loaded by number and fed a played riff: finite, audible, not
 * clipping hard, its name and group shown, its IR picked. Prints one line per patch (level dB, peak, clipped samples).
 * Exit status = failures. */
#include "engine.h"
#ifndef NSLOT
#define NSLOT 8
#endif
#include "fx_table.h"
#include "factory.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static const mpc_engine_t *E;
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static long tpos;
static double play(void *in, int blocks, double *peak, int *clip, int *bad) {
    int16_t i[256], o[256]; double s = 0;
    for (int b = 0; b < blocks; b++) {
        for (int j = 0; j < 128; j++, tpos++) {
            double t = tpos / 44100.0, ph = fmod(t, 0.375); static const double f[4] = {82.4, 110, 146.8, 196};
            double fr = f[(int)(t / 0.375) % 4];
            double v = 0.3 * exp(-ph * 4) * ((2 * fmod(t * fr, 1.0) - 1) * 0.6 + 0.4 * sin(2 * M_PI * 3 * fr * t));
            i[2 * j] = i[2 * j + 1] = (int16_t)(v * 32767);
        }
        E->process(in, i, o, 128);
        for (int j = 0; j < 256; j++) {
            double a = o[j] / 32768.0; s += a * a;
            if (fabs(a) > *peak) *peak = fabs(a);
            if (abs(o[j]) >= 32700) (*clip)++;
            if (!isfinite(a)) (*bad)++;
        }
    }
    return 10 * log10(s / (blocks * 256.0) + 1e-20);
}
int main(int argc, char **argv) {
    E = mpc_engine(); void *in = E->create(argc > 1 ? argv[1] : NULL);
    char b[128];
    for (int w = 0; w < 100; w++) { E->get_param(in, "status", b, sizeof b); if (strstr(b, "IR(s)")) break; usleep(20000); }
    printf("%s\n", b);
    double lo = 1e9, hi = -1e9;
    for (int p = 0; p < N_FACTORY; p++) {
        char v[16]; snprintf(v, sizeof v, "%d", p); E->set_param(in, "patch", v);
        char nm[64], ir[96];
        E->get_param(in, "info_name", nm, sizeof nm);
        CHECK(!strcmp(nm, FACTORY[p].name), "patch %d shows %s, not %s", p, nm, FACTORY[p].name);
        usleep(30000);   /* the worker attaches memory and loads the patch's IRs (4.0 rebuild: per pedal) */
        for (int k = 0; k < 8; k++) { usleep(10000); double z0 = 0; int z1 = 0, z2 = 0; play(in, 2, &z0, &z1, &z2); }
        double pk = 0; int clip = 0, bad = 0;
        play(in, 80, &pk, &clip, &bad);              /* settle */
        pk = 0; clip = 0;
        double db = play(in, 400, &pk, &clip, &bad);
        int has_cab = 0; ir[0] = 0;
        for (int s = 1; s <= NSLOT && !has_cab; s++) { char k[16]; snprintf(k, sizeof k, "s%d_ir", s); E->get_param(in, k, ir, sizeof ir); if (ir[0] > ' ') has_cab = 1; }
        printf("%3d %-10s %-11s %6.1f dB  peak %.2f  clip %5d%s%s\n", p + 1, nm, FACTORY[p].cat, db, pk, clip, has_cab ? "  IR " : "", has_cab ? ir : "");
        CHECK(!bad, "%s: %d non-finite samples", nm, bad);
        if (FACTORY[p].n) CHECK(db > -45, "%s: too quiet (%.1f dB)", nm, db);
        CHECK(clip < 2000, "%s: clips %d samples", nm, clip);
        if (FACTORY[p].n && db < lo) lo = db;
        if (db > hi) hi = db;
    }
    printf("levels %.1f .. %.1f dB\n%d checks, %d failed\n", lo, hi, checks, fails);
    E->destroy(in);
    return fails != 0;
}
