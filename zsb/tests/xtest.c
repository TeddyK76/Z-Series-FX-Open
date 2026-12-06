/* xtest.c <data dir> -- 4.0: the engine's extra controls do what they say. Through Delay (mix 0 wet so the dry path
 * dominates is not needed: the controls act on the whole output) a 100 Hz and an 8 kHz sine, each control at 0 and at
 * its maximum: low cut takes the 100 Hz down, high cut the 8 kHz, body raises 100 Hz, air raises 8 kHz, width widens
 * a part-stereo input, the gate closes on quiet input, dry adds the clean signal. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
static const mpc_engine_t *E; static void *I; static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static int knob_of(int t, int role) { for (int k = 0; k < FX[t].np; k++) if (FX[t].p[k].role == role) return k; return -1; }
static double run(double hz, double amp, double side, double *sidedb) {
    int16_t in[256], out[256]; double s = 0, sd = 0; long t = 0;
    for (int b = 0; b < 700; b++) {
        for (int j = 0; j < 128; j++, t++) { double v = amp * sin(2 * M_PI * hz * t / 44100.0), w = side * sin(2 * M_PI * 333 * t / 44100.0); in[2 * j] = (int16_t)((v + w) * 32767); in[2 * j + 1] = (int16_t)((v - w) * 32767); }
        E->process(I, in, out, 128);
        if (b >= 300) for (int j = 0; j < 128; j++) { double l = out[2 * j] / 32768.0, r = out[2 * j + 1] / 32768.0; s += 0.5 * (l * l + r * r); sd += 0.25 * (l - r) * (l - r); }
    }
    if (sidedb) *sidedb = 10 * log10(sd / (400 * 128) + 1e-20);
    return 10 * log10(s / (400 * 128) + 1e-20);
}
static int find(const char *name) { for (int t = 1; t < FX_VISIBLE; t++) if (!strcmp(FX[t].name, name)) return t; return -1; }
static void setk(int k, int v, int max) { char key[16], val[32]; snprintf(key, 16, "s1_p%d", k + 1); snprintf(val, 32, "%.6f", (double)v / max); E->set_param(I, key, val); }
int main(int argc, char **argv) {
    E = mpc_engine(); I = E->create(argc > 1 ? argv[1] : NULL);
    for (int s = 2; s <= 8; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); E->set_param(I, k, "0"); }
    int t = find("Chorus"); char b[16]; snprintf(b, 16, "%d", t); E->set_param(I, "s1_sel", b); E->set_param(I, "s1_on", "1");
    struct { int role; const char *nm; double hz, amp, side; int dir; } T[] = {
        {R_XLOCUT, "LoCut", 80, 0.3, 0, -1}, {R_XHICUT, "HiCut", 8000, 0.3, 0, -1}, {R_XBODY, "Body", 100, 0.1, 0, 1},
        {R_XAIR, "Air", 9000, 0.1, 0, 1}, {R_XWIDTH, "Width", 500, 0.1, 0.05, 2}, {R_XDRY, "Dry", 500, 0.2, 0, 1}};
    for (unsigned i = 0; i < sizeof T / sizeof *T; i++) {
        int k = knob_of(t, T[i].role); if (k < 0) { printf("Chorus has no %s\n", T[i].nm); continue; }
        int mx = FX[t].p[k].max; double s0, s1;
        setk(k, 0, mx); double a = run(T[i].hz, T[i].amp, T[i].side, &s0);
        setk(k, mx, mx); double z = run(T[i].hz, T[i].amp, T[i].side, &s1);
        setk(k, 0, mx);
        if (T[i].dir == 2) { printf("%-6s side %6.1f -> %6.1f dB\n", T[i].nm, s0, s1); CHECK(s1 > s0 + 4, "%s widens", T[i].nm); }
        else { printf("%-6s %6.0f Hz %6.1f -> %6.1f dB\n", T[i].nm, T[i].hz, a, z); CHECK(T[i].dir < 0 ? z < a - 12 : z > a + 3, "%s moves the level", T[i].nm); }
    }
    t = find("Chainsaw"); snprintf(b, 16, "%d", t); E->set_param(I, "s1_sel", b);
    int k = knob_of(t, R_XGATE); int mx = FX[t].p[k].max;
    setk(k, 0, mx); double a = run(200, 0.0005, 0, NULL); setk(k, mx, mx); double z = run(200, 0.0005, 0, NULL); double loud = run(200, 0.3, 0, NULL);
    printf("Gate   quiet %6.1f -> %6.1f dB, loud with the gate %6.1f dB\n", a, z, loud);
    CHECK(z < a - 30, "the gate closes on a quiet input"); CHECK(loud > -20, "the gate opens on a loud one");
    printf("%d checks, %d failed\n", checks, fails);
    E->destroy(I); return fails != 0;
}
