/* fxtest.c -- offline checks for every effect: renders a plucked test phrase through each browsable effect alone,
 * then every factory patch, and reports NaN/blow-ups, silence, level and CPU time per second of audio.
 *   cc -O2 -Isrc -I<mpc-vst>/wrapper tests/fxtest.c src/*.c -lm -lpthread -o fxtest && ./fxtest [wavdir] */
#include "engine.h"
#include "fx_table.h"
#include "factory.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define SECS 4
#define N (44100 * SECS)

static void phrase(int16_t *io) {
    /* plucked notes (Karplus-ish decaying harmonics) with gaps, stereo */
    static const float notes[] = {82.4f, 110.0f, 146.8f, 196.0f, 246.9f, 329.6f, 196.0f, 110.0f};
    for (int i = 0; i < N; i++) {
        int seg = i / (44100 / 2), t0 = seg * (44100 / 2);
        float t = (i - t0) / 44100.0f, f = notes[seg % 8], v = 0;
        if (seg % 4 != 3)
            for (int h = 1; h <= 6; h++) v += sinf(6.2831853f * f * h * t) * expf(-t * (2.0f + h * 1.5f)) / h;
        v *= 0.35f;
        io[2 * i] = io[2 * i + 1] = (int16_t)(v * 32767.0f);
    }
}

static void write_wav(const char *path, const int16_t *d, int frames) {
    FILE *f = fopen(path, "wb");
    if (!f) return;
    int bytes = frames * 4;
    unsigned char h[44] = "RIFF____WAVEfmt \x10\0\0\0\x01\0\x02\0\x44\xac\0\0\x10\xb1\x02\0\x04\0\x10\0data____";
    h[4] = (bytes + 36) & 255; h[5] = ((bytes + 36) >> 8) & 255; h[6] = ((bytes + 36) >> 16) & 255; h[7] = (bytes + 36) >> 24;
    h[40] = bytes & 255; h[41] = (bytes >> 8) & 255; h[42] = (bytes >> 16) & 255; h[43] = bytes >> 24;
    fwrite(h, 1, 44, f);
    fwrite(d, 2, frames * 2, f);
    fclose(f);
}

static double now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }

static int run(const mpc_engine_t *E, void *inst, const int16_t *in, int16_t *out, double *cpu) {
    double t0 = now();
    for (int i = 0; i < N; i += 128) E->process(inst, in + 2 * i, out + 2 * i, N - i < 128 ? N - i : 128);
    *cpu = (now() - t0) / SECS;
    return 0;
}

static void stats(const int16_t *o, double *rms, int *peak, int *clips) {
    double s = 0; int p = 0, c = 0;
    for (int i = 0; i < 2 * N; i++) { int v = abs(o[i]); s += (double)o[i] * o[i]; if (v > p) p = v; if (v >= 32767) c++; }
    *rms = sqrt(s / (2.0 * N)) / 32768.0; *peak = p; *clips = c;
}

int main(int argc, char **argv) {
    const char *wavdir = argc > 1 ? argv[1] : NULL;
    const mpc_engine_t *E = mpc_engine();
    int16_t *in = malloc(N * 4), *out = malloc(N * 4);
    phrase(in);
    double rin, cpu; int pk, cl;
    stats(in, &rin, &pk, &cl);
    printf("input rms %.4f peak %d\n", rin, pk);
    int bad = 0;
    double worst = 0; const char *worst_name = "";
    char key[32], val[32];
    for (int t = 1; t < FX_VISIBLE; t++) {
        void *inst = E->create("/nonexistent");
        for (int s = 1; s <= 4; s++) { snprintf(key, sizeof key, "s%d_fx", s); E->set_param(inst, key, "0"); }
        snprintf(val, sizeof val, "%d", t);
        E->set_param(inst, "s1_fx", val);
        E->set_param(inst, "s1_on", "1");
        run(E, inst, in, out, &cpu);
        double r; stats(out, &r, &pk, &cl);
        const char *flag = "";
        if (r < 1e-4) flag = "  <-- SILENT";
        if (cl > 2000) flag = "  <-- CLIPPING";
        if (r > rin * 6) flag = "  <-- LOUD";
        if (*flag) bad++;
        if (cpu > worst) { worst = cpu; worst_name = FX[t].name; }
        printf("%-4d %-12s %-6s rms %.4f (%+5.1f dB) peak %5d clips %5d cpu %5.2f%%%s\n", t, FX[t].name, CAT_NAMES[FX[t].cat], r,
               20 * log10(r / rin + 1e-9), pk, cl, cpu * 100, flag);
        if (wavdir) { char p[512]; snprintf(p, sizeof p, "%s/fx_%03d_%s.wav", wavdir, t, FX[t].name); for (char *c = p + strlen(wavdir) + 1; *c; c++) if (*c == ' ' || *c == '/') *c = '_'; write_wav(p, out, N); }
        E->destroy(inst);
    }
    printf("\nworst cpu (x86, one effect): %s %.2f%% of real time\n\n", worst_name, worst * 100);
    for (int p = 0; p < N_FACTORY; p++) {
        void *inst = E->create("/nonexistent");
        snprintf(val, sizeof val, "%d", p);
        E->set_param(inst, "patch", val);
        run(E, inst, in, out, &cpu);
        double r; stats(out, &r, &pk, &cl);
        char name[64]; E->get_param(inst, "top_patch", name, sizeof name);
        printf("patch %-16s rms %.4f (%+5.1f dB) peak %5d clips %5d cpu %5.2f%%\n", name, r, 20 * log10(r / rin + 1e-9), pk, cl, cpu * 100);
        if (wavdir) { char pth[512]; snprintf(pth, sizeof pth, "%s/patch_%02d.wav", wavdir, p + 1); write_wav(pth, out, N); }
        E->destroy(inst);
    }
    write_wav(wavdir ? "/dev/null" : "/dev/null", in, N);
    printf("\n%d effect(s) flagged\n", bad);
    free(in); free(out);
    return 0;
}
