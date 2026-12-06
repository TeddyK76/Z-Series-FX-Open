/* clicktest.c <data dir> -- 3.6.3: tremolo clicks and level, vinyl / radio noise floor. A 220 Hz sine through one pedal:
 * the largest sample-to-sample step above the sine's own (a click shows as a jump), the peak, and the output with no
 * input (the noise floor). */
#include "engine.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static const mpc_engine_t *E;
static void run(void *in, const char *name, double amp) {
    char k[16]; int idx = -1;
    for (int i = 0; i < 400; i++) { char v[16], b[64]; snprintf(v, sizeof v, "%d", i); E->set_param(in, "s1_sel", v); E->get_param(in, "s1_name", b, sizeof b); if (!strcmp(b, name)) { idx = i; break; } }
    if (idx < 0) { printf("%s: not found\n", name); return; }
    for (int s = 2; s <= 4; s++) { snprintf(k, sizeof k, "s%d_sel", s); E->set_param(in, k, "0"); }
    E->set_param(in, "s1_on", "1");
    int16_t i_[256], o[256]; double maxstep = 0, peak = 0, prev = 0, sq = 0; long t = 0;
    for (int b = 0; b < 3000; b++) {
        for (int j = 0; j < 128; j++, t++) { double v = amp * sin(2 * M_PI * 220 * t / 44100.0); i_[2 * j] = i_[2 * j + 1] = (int16_t)(v * 32767); }
        E->process(in, i_, o, 128);
        if (b < 200) { prev = o[254] / 32768.0; continue; }
        for (int j = 0; j < 128; j++) { double a = o[2 * j] / 32768.0; double d = fabs(a - prev); if (d > maxstep) maxstep = d; if (fabs(a) > peak) peak = fabs(a); prev = a; }
    }
    double sine_step = amp * 2 * M_PI * 220 / 44100.0;
    memset(i_, 0, sizeof i_);
    for (int b = 0; b < 1500; b++) { E->process(in, i_, o, 128); if (b > 300) for (int j = 0; j < 256; j++) { double a = o[j] / 32768.0; sq += a * a; } }
    printf("%-10s step %.3f (sine %.3f, x%.1f)  peak %.3f (in %.2f)  silence %.1f dBFS\n", name, maxstep, sine_step, maxstep / sine_step, peak, amp, 10 * log10(sq / (1199.0 * 256) + 1e-20));
}
int main(int argc, char **argv) {
    E = mpc_engine(); void *in = E->create(argc > 1 ? argv[1] : NULL);
    const char *names[] = {"Tremolo", "HarmTrem", "DuoTrem", "Breather", "VinylDust", "AM Radio", "Cassette"};
    for (unsigned i = 0; i < sizeof names / sizeof *names; i++) run(in, names[i], 0.7);
    E->destroy(in); return 0;
}
