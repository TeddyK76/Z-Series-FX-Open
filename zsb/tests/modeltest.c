/* modeltest.c -- Z Stomp's own 100 models (2.3 + 2.4): each one, alone on pedal 1 with a played riff, at three knob settings
 * (min, default, max): finite, no runaway, audible, not clipped hard; and its voicing really changes the sound against
 * the stock model whose knobs it borrows (same knob settings). Prints a level table. Exit status = failures. */
#include "engine.h"
#include "fx_table.h"
#include "rb_bases.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static const mpc_engine_t *E;
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static void seti(void *in, const char *k, int v) { char b[16]; snprintf(b, sizeof b, "%d", v); E->set_param(in, k, b); }
static void setf(void *in, const char *k, double v) { char b[32]; snprintf(b, sizeof b, "%.6g", v); E->set_param(in, k, b); }
static long tpos;
static double play(void *in, int blocks, double *out, int *clip) {
    int16_t i[256], o[256]; double s = 0;
    for (int b = 0; b < blocks; b++) {
        for (int j = 0; j < 128; j++, tpos++) {
            double t = tpos / 44100.0, ph = fmod(t, 0.375); static const double f[4] = {82.4, 110, 146.8, 196};
            double fr = f[(int)(t / 0.375) % 4];
            double v = 0.3 * exp(-ph * 4) * ((2 * fmod(t * fr, 1.0) - 1) * 0.6 + 0.4 * sin(2 * M_PI * 3 * fr * t));
            i[2 * j] = i[2 * j + 1] = (int16_t)(v * 32767);
        }
        E->process(in, i, o, 128);
        for (int j = 0; j < 128; j++) {
            double a = o[2 * j] / 32768.0; s += a * a;
            if (out) out[b * 128 + j] = a;
            if (clip && abs(o[2 * j]) >= 32700) (*clip)++;
        }
    }
    return sqrt(s / (blocks * 128.0));
}
static int find(const char *nm) { for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, nm)) return i; return -1; }
int main(int argc, char **argv) {
    E = mpc_engine();
    void *in = E->create(argc > 1 ? argv[1] : NULL);
    for (int s = 2; s <= 4; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); seti(in, k, 0); }
    static double a[700 * 128], b[700 * 128];
    int n = 0;
    for (int t = 1; t < FX_VISIBLE; t++) {
        if ((FX[t].id & 0xFFFF0000u) != 0x407E0000u) continue;   /* 3.6: own models (tools/rb_models.py model_id) */
        n++;
        seti(in, "s1_sel", t); seti(in, "s1_on", 1);
        double worst = 0, least = 1; int clipped = 0;
        for (int st = 0; st < 3; st++) {
            for (int k = 0; k < FX[t].np; k++) {
                char key[16]; snprintf(key, 16, "s1_p%d", k + 1);
                if (FX[t].p[k].max < 10) continue;   /* leave switches alone */
                int ro = FX[t].p[k].role;
                if (ro == R_LEVEL || ro == R_MIX || ro == R_OUT || ro == R_DRY || ro == R_BAL) { setf(in, key, (double)FX[t].p[k].def / FX[t].p[k].max); continue; }   /* the sweep is about the sound, not the volume */
                setf(in, key, st == 1 ? (double)FX[t].p[k].def / FX[t].p[k].max : st == 0 ? 0.05 : 0.95);
            }
            play(in, 60, NULL, NULL);
            int c = 0; double r = play(in, 520, NULL, &c);
            CHECK(r == r && r < 0.75, "%s setting %d rms %.3f", FX[t].name, st, r);
            if (st == 1) clipped = c;
            if (r > worst) worst = r;
            if (r < least) least = r;
        }
        /* defaults: the model against its stock base, same knob values */
        seti(in, "s1_sel", t);
        play(in, 100, NULL, NULL); play(in, 600, a, NULL);
        /* the base: same family + knob layout, found by matching the first knob names and family among stock models */
        int base = -1;
        for (int q = 0; q < N_RB_BASE; q++) if (!strcmp(RB_BASE[q][0], FX[t].name)) base = find(RB_BASE[q][1]);
        double diff = 0, e = 0;
        if (base > 0) {
            seti(in, "s1_sel", base);
            for (int k = 0; k < FX[t].np; k++) { char key[16]; snprintf(key, 16, "s1_p%d", k + 1); if (FX[t].p[k].max) setf(in, key, (double)FX[t].p[k].def / FX[t].p[k].max); }
            tpos -= 600 * 128;   /* replay the same riff */
            play(in, 100, NULL, NULL); tpos -= 100 * 128; play(in, 600, b, NULL);
            for (int i = 0; i < 600 * 128; i++) { diff += (a[i] - b[i]) * (a[i] - b[i]); e += a[i] * a[i]; }
        }
        double rel = e > 0 ? sqrt(diff / e) : 0;
        CHECK(least > 0.005, "%s audible (%.4f)", FX[t].name, least);
        CHECK(clipped < 200, "%s clips at its defaults (%d)", FX[t].name, clipped);
        CHECK(base < 0 || rel > 0.08, "%s sounds like its base %s (difference %.3f)", FX[t].name, FX[base].name, rel);
        printf("%-10s %-7s  rms %5.1f .. %5.1f dBFS  clipped %3d  vs %-10s differs %.2f\n", FX[t].name, (const char *[]){"THRU","DELAY","REVERB","CHORUS","PHASER","TREM","PITCH","RING","FILTER","EQ","DRIVE","AMP","COMP","GATE","SYNTH","LOFI","GLITCH","LOOPER","NAM","CAB"}[FX[t].fam],
               20 * log10(least + 1e-9), 20 * log10(worst + 1e-9), clipped, base > 0 ? FX[base].name : "-", rel);
    }
    printf("\n%d models, %d checks, %d failed\n", n, checks, fails);
    return fails;
}
