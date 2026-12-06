/* m40test.c <data dir> [name] -- every browsable effect alone on pedal 1, a played riff in: the output must stay finite
 * and below clipping at the default knobs and at three random settings; prints each effect's level against the input
 * (dB, default knobs), its peak, and its audio time per 128-frame block. With a name, only that effect (and a WAV of
 * it at /tmp/m40_<name>.wav). Exit status = effects that failed. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static void riff(float *L, float *R, long t0, int n) {
    for (int j = 0; j < n; j++) {
        double ti = (t0 + j) / 44100.0, ph = fmod(ti, 0.375); static const double fr[4] = {82.4, 110, 146.8, 196};
        double q = fr[(int)(ti / 0.375) % 4];
        double v = 0.3 * exp(-ph * 4) * ((2 * fmod(ti * q, 1.0) - 1) * 0.6 + 0.4 * sin(2 * M_PI * 3 * q * ti));
        L[j] = (float)v; R[j] = (float)(v * 0.92);
    }
}
static void wav(const char *path, const float *x, long n) {
    FILE *f = fopen(path, "wb"); if (!f) return;
    int32_t sr = 44100, br = 44100 * 4, sz = (int32_t)(n * 4), riffsz = 36 + sz; int16_t ch = 2, ba = 4, bits = 16, one = 1; int32_t sixteen = 16;
    fwrite("RIFF", 1, 4, f); fwrite(&riffsz, 4, 1, f); fwrite("WAVEfmt ", 1, 8, f); fwrite(&sixteen, 4, 1, f);
    fwrite(&one, 2, 1, f); fwrite(&ch, 2, 1, f); fwrite(&sr, 4, 1, f); fwrite(&br, 4, 1, f); fwrite(&ba, 2, 1, f); fwrite(&bits, 2, 1, f);
    fwrite("data", 1, 4, f); fwrite(&sz, 4, 1, f);
    for (long i = 0; i < n * 2; i++) { float v = x[i] * 32767.0f; int16_t s = (int16_t)(v > 32767 ? 32767 : v < -32768 ? -32768 : v); fwrite(&s, 2, 1, f); }
    fclose(f);
}
int main(int argc, char **argv) {
    const mpc_engine_t *E = mpc_engine();
    void *in = E->create(argc > 1 ? argv[1] : NULL);
    usleep(300000);
    for (int s = 2; s <= 8; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); E->set_param(in, k, "0"); }
    const char *only = argc > 2 ? argv[2] : NULL;
    int fails = 0;
    static float buf[2 * 128];
    static int16_t ib[256], ob[256];
#define PROC() do { for (int q_ = 0; q_ < 256; q_++) { float v_ = buf[q_] * 32767.0f; ib[q_] = (int16_t)(v_ > 32767 ? 32767 : v_ < -32768 ? -32768 : v_); } E->process(in, ib, ob, 128); for (int q_ = 0; q_ < 256; q_++) buf[q_] = ob[q_] / 32768.0f; } while (0)
    float *rec = only ? malloc(sizeof(float) * 2 * 44100 * 8) : NULL;
    uint32_t rng = 777;
    for (int t = 1; t < FX_VISIBLE; t++) {
        if (only && strcmp(FX[t].name, only)) continue;
        char b[32]; snprintf(b, 32, "%d", t);
        E->set_param(in, "s1_sel", "0");
        for (int k = 0; k < 40; k++) { memset(buf, 0, sizeof buf); PROC(); }
        E->set_param(in, "s1_sel", b); E->set_param(in, "s1_on", "1");
        for (int k = 0; k < 30; k++) { memset(buf, 0, sizeof buf); PROC(); }
        usleep(only ? 200000 : 15000);   /* 4.0 rebuild: the worker attaches memory and IRs */
        for (int k = 0; k < 4; k++) { memset(buf, 0, sizeof buf); PROC(); }
        if (FX[t].fam == FAM_RIG || FX[t].fam == FAM_IRVERB || FX[t].fam == FAM_CAB || FX[t].fam == FAM_NAM) { for (int k = 0; k < 40; k++) { usleep(5000); memset(buf, 0, sizeof buf); PROC(); } }
        double ein = 0, eout = 0, peak = 0, tsum = 0; int nblk = 0, bad = 0; long tt = 0, rn = 0;
        for (int phase = 0; phase < 4; phase++) {
            if (phase > 0)
                for (int k = 0; k < FX[t].np; k++) {
                    if (FX[t].p[k].role == R_LEVEL || FX[t].p[k].role == R_OUT) continue;
                    rng = rng * 1664525u + 1013904223u;
                    char key[16], v[32]; snprintf(key, 16, "s1_p%d", k + 1); snprintf(v, 32, "%.4f", (rng >> 8) / 16777216.0); E->set_param(in, key, v);
                }
            for (int blk = 0; blk < 350; blk++) {
                float L[128], R[128];
                riff(L, R, tt, 128); tt += 128;
                for (int j = 0; j < 128; j++) { buf[2 * j] = L[j]; buf[2 * j + 1] = R[j]; if (phase == 0 && blk >= 50) ein += L[j] * L[j] + R[j] * R[j]; }
                double t0 = now();
                PROC();
                tsum += now() - t0; nblk++;
                for (int j = 0; j < 256; j++) {
                    float v = buf[j];
                    if (!isfinite(v)) bad = 1;
                    if (fabs(v) > peak) peak = fabs(v);
                    if (phase == 0 && blk >= 50) eout += (double)v * v;
                }
                if (rec && rn < 44100L * 8 - 128) { memcpy(rec + rn * 2, buf, sizeof buf); rn += 128; }
            }
        }
        double db = 10 * log10((eout + 1e-12) / (ein + 1e-12));
        int fail = bad || peak > 8.0;
        fails += fail;
        printf("%-10s %-8s %+6.1f dB  peak %6.2f  %6.1f us/blk%s\n", FX[t].name, FX[t].fam == FAM_RIG ? "RIG" : "", db, peak, tsum / nblk * 1e6, fail ? "  FAIL" : "");
        if (rec) { char p[96]; snprintf(p, sizeof p, "/tmp/m40_%s.wav", only); for (char *c = p + 9; *c; c++) if (*c == ' ' || *c == '/') *c = '_'; wav(p, rec, rn); printf("wrote %s\n", p); }
        E->set_param(in, "s1_sel", "0");
    }
    E->destroy(in);
    printf("%d failed\n", fails);
    return fails;
}
