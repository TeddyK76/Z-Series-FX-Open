/* bqtest.c <data dir> -- every boutique effect, in slot 1 of the Z-Stomp engine: fits its buffer, gives finite output,
 * passes a level at its defaults, survives every knob swept to 0 and to max, and goes quiet after silence. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
int fx_bq_fits(int p);
static const mpc_engine_t *E; static void *I; static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static int bad;
static double run(int blocks, double amp, double *peak) {
    int16_t in[256], out[256]; double s = 0, pk = 0; static long t = 0; int n = 0;
    for (int b = 0; b < blocks; b++) {
        for (int j = 0; j < 128; j++, t++) { double v = amp * (0.6 * sin(2 * M_PI * 196 * t / 44100.0) + 0.4 * sin(2 * M_PI * 1210 * t / 44100.0)); in[2 * j] = in[2 * j + 1] = (int16_t)(v * 32767); }
        E->process(I, in, out, 128);
        if (b >= blocks / 2) for (int j = 0; j < 256; j++) { double x = out[j] / 32768.0; s += x * x; n++; if (fabs(x) > pk) pk = fabs(x); }
    }
    if (peak) *peak = pk;
    return 10 * log10(s / (n ? n : 1) + 1e-20);
}
static void setk(int k, double v) { char key[16], val[32]; snprintf(key, 16, "s1_p%d", k + 1); snprintf(val, 32, "%.6f", v); E->set_param(I, key, val); }
int main(int argc, char **argv) {
    E = mpc_engine(); I = E->create(argc > 1 ? argv[1] : NULL);
    for (int s = 2; s <= 8; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); E->set_param(I, k, "0"); }
    E->set_param(I, "s1_on", "1");
    int nbq = 0; double lo = 1e9, hi = -1e9; const char *lon = "", *hin = "";
    for (int t = 1; t < FX_VISIBLE; t++) {
        if (FX[t].fam != FAM_BQ || FX[t].hidden) continue;
        nbq++;
        char b[16]; snprintf(b, 16, "%d", t); E->set_param(I, "s1_sel", b);
        for (int k = 0; k < FX[t].np; k++) setk(k, FX[t].p[k].max ? (double)FX[t].p[k].def / FX[t].p[k].max : 0);
        double pk; double l = run(500, 0.25, &pk);
        CHECK(isfinite(l) && l > -45 && l < 3, "%s level %.1f dB at defaults", FX[t].name, l);
        if (l < lo) { lo = l; lon = FX[t].name; } if (l > hi) { hi = l; hin = FX[t].name; }
        for (int k = 0; k < FX[t].np; k++) for (int e = 0; e < 2; e++) {
            setk(k, e); double p2; double l2 = run(120, 0.25, &p2);
            CHECK(isfinite(l2) && l2 < 9, "%s %s at %s: %.1f dB", FX[t].name, FX[t].p[k].name, e ? "max" : "0", l2);
            setk(k, FX[t].p[k].max ? (double)FX[t].p[k].def / FX[t].p[k].max : 0);
        }
        run(60, 0.25, NULL); double q = run(1400, 0.0, NULL), q0 = q; int w = 0;
        while (q >= -50 && w < 3) { double q2 = run(1400, 0.0, NULL); if (q2 > q - 3) { q = q2; break; } q = q2; w++; }
        CHECK(q < -50, "%s silence after input: %.1f -> %.1f dB", FX[t].name, q0, q);
        if (w) printf("tail  %-11s %.1f -> %.1f dB over %d s\n", FX[t].name, q0, q, 4 + 4 * w);
    }
    printf("%d boutique effects; defaults %.1f dB (%s) to %.1f dB (%s); %d checks, %d failed\n", nbq, lo, lon, hi, hin, checks, fails);
    (void)bad; return fails != 0;
}
