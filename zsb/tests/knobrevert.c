#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "params.h"

typedef struct AEffect AEffect;
typedef intptr_t (*cb)(AEffect *, int32_t, int32_t, intptr_t, void *, float);
struct AEffect { int32_t magic; intptr_t (*d)(AEffect *, int32_t, int32_t, intptr_t, void *, float);
 void *p; void (*setP)(AEffect *, int32_t, float); float (*getP)(AEffect *, int32_t);
 int32_t np, npar, ni, no, flags; intptr_t r1, r2; int32_t a, b, c; float io; void *obj, *user; int32_t uid, ver;
 void (*pr)(AEffect *, float **, float **, int32_t); void *pdr; char f[56]; };
extern AEffect *VSTPluginMain(cb);
enum { effSetProgram = 2, effGetProgram = 3, effSetSampleRate = 10, effSetBlockSize = 11, effMainsChanged = 12, effGetChunk = 23, effSetChunk = 24 };
static float cache[NPARAMS];   /* what the host believes each parameter is (audioMasterAutomate keeps it current) */
static intptr_t host(AEffect *e, int32_t op, int32_t i, intptr_t v, void *p, float o) {
    (void)e; (void)v; (void)p;
    if (op == 0 && i >= 0 && i < NPARAMS) cache[i] = o;
    return 0;
}
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); printf(__VA_ARGS__); printf("\n"); } else if (verbose) { printf("ok    "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static int verbose = 1;
#ifndef NSTEPS
#define NSTEPS 3000
#endif
static AEffect *A;
static int idx(const char *k) { for (int i = 0; i < NPARAMS; i++) if (!strcmp(PARAMS[i].key, k)) return i; fprintf(stderr, "no param %s\n", k); exit(2); }
static int pk(int s, const char *what) { char k[32]; snprintf(k, sizeof k, "s%d_%s", s, what); return idx(k); }
static float span(int i) { return PARAMS[i].nopts > 1 ? PARAMS[i].nopts - 1 : PARAMS[i].max - PARAMS[i].min; }
static int geti(int i) { return (int)lroundf(A->getP(A, i) * span(i)); }
static void seti(int i, int v) { A->setP(A, i, v / span(i)); cache[i] = v / span(i); }   /* a user action: the host knows it */
static float L[128], R[128], IL[128], IR_[128];
static long tpos;
static double run(int blocks, int s_meter) {   /* returns the output energy */
    double e = 0;
    float *in[2] = {IL, IR_}, *out[2] = {L, R};
    for (int b = 0; b < blocks; b++) {
        for (int j = 0; j < 128; j++, tpos++) IL[j] = IR_[j] = 0.25f * sinf(tpos * 0.031f) * expf(-fmodf(tpos / 44100.0f, 0.5f) * 6);
        A->pr(A, in, out, 128);
        for (int j = 0; j < 128; j++) e += (double)L[j] * L[j];
    }
    (void)s_meter;
    return e;
}
static double __attribute__((unused)) run_dry(int blocks) {   /* the same input's energy, for comparison */
    double e = 0; long t = tpos;
    for (int b = 0; b < blocks; b++) for (int j = 0; j < 128; j++, t++) { float x = 0.25f * sinf(t * 0.031f) * expf(-fmodf(t / 44100.0f, 0.5f) * 6); e += (double)x * x; }
    return e;
}
static void press(int s) { int f = pk(s, "fsw"); A->setP(A, f, 1.0f); run(2, 0); A->setP(A, f, 0.0f); run(2, 0); usleep(300000); }   /* past the 250 ms debounce */
static void host_restart(int stale_program, const char *stale_chunk, const float *stale) {
    A->d(A, effMainsChanged, 0, 0, NULL, 0);
    A->d(A, effSetSampleRate, 0, 0, NULL, 44100.0f);
    A->d(A, effSetBlockSize, 0, 128, NULL, 0);
    A->d(A, effMainsChanged, 0, 1, NULL, 0);
    if (getenv("HB_DEBUG")) printf("     [restart] s1 %d\n", geti(pk(1, "sel")));
    A->d(A, effSetProgram, 0, stale_program, NULL, 0);
    if (getenv("HB_DEBUG")) printf("     [program] s1 %d\n", geti(pk(1, "sel")));
    if (stale_chunk) A->d(A, effSetChunk, 0, (intptr_t)strlen(stale_chunk) + 1, (void *)stale_chunk, 0);
    if (getenv("HB_DEBUG")) printf("     [chunk] s1 %d\n", geti(pk(1, "sel")));
    if (stale) for (int i = 1; i < NPARAMS; i++) if (!PARAMS[i].momentary && !PARAMS[i].string_display) {
        int b4 = getenv("HB_DEBUG") ? geti(pk(1, "sel")) : 0;
        A->setP(A, i, stale[i]);
        if (getenv("HB_DEBUG") && geti(pk(1, "sel")) != b4) printf("     [param %s] s1 %d -> %d\n", PARAMS[i].key, b4, geti(pk(1, "sel")));
    }
    A->setP(A, 0, 1.0f); A->setP(A, 0, cache[0]);   /* JUCE's parameter-0 toggle */
    run(20, 0);
}
static double now_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
#ifndef NSLOT
#define NSLOT 8
#endif
static double last_press[NSLOT + 1];
static int find_exact(const char *name) {
    int s1 = pk(1, "sel"); char buf[64]; int keep = geti(s1), r = -1;
    for (int v = 1; v <= (int)span(s1) && r < 0; v++) { A->setP(A, s1, v / span(s1)); A->d(A, 7, s1, 0, buf, 0); if (!strcmp(buf, name)) r = v; }
    A->setP(A, s1, keep / span(s1));
    return r;
}
static int find_fx(const char *name) {   /* the effect selector's option index, from its display text */
    int s1 = pk(1, "sel"); char buf[64];
    for (int v = 1; v <= (int)span(s1); v++) {
        A->setP(A, s1, v / span(s1));
        A->d(A, 7 /* effGetParamDisplay */, s1, 0, buf, 0);
        if (strstr(buf, name)) return v;
    }
    return -1;
}


/* knobrevert.c -- 4.1.6: the knob the MPC put back on bypass. The user turns a knob (the host holds A), then changes the
 * effect or patch (the engine puts the knob at the new effect's own value); the MPC's bypass restarts the plugin and
 * re-asserts every value it holds. The knob must stay where the new effect has it. */
int main(void) {
    A = VSTPluginMain(host);
    A->d(A, 0, 0, 0, NULL, 0);
    A->d(A, effSetSampleRate, 0, 0, NULL, 44100.0f);
    A->d(A, effSetBlockSize, 0, 128, NULL, 0);
    A->d(A, effMainsChanged, 0, 1, NULL, 0);
    run(100, 0);
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);
    int sel = idx("s1_sel"), bad = 0, tried = 0;
    int OD = find_exact("OverDrive"), DLY = find_exact("Delay"), CHO = find_exact("Chorus");
    int fx[3] = {OD, DLY, CHO};
    srand(3);
    for (int round = 0; round < 12; round++) {
        seti(sel, fx[round % 3]); run(60, 0);
        float own[10];
        for (int k = 1; k <= 9; k++) { char n[8]; snprintf(n, 8, "p%d", k); own[k] = A->getP(A, pk(1, n)); }
        for (int k = 1; k <= 9; k++) { char n[8]; snprintf(n, 8, "p%d", k); int p = pk(1, n); float v = own[k] > 0.5f ? 0.1f : 0.9f; A->setP(A, p, v); cache[p] = v; }
        run(60, 0);
        seti(sel, fx[(round + 1) % 3]); run(60, 0);          /* the new effect: its own knob values */
        seti(sel, fx[round % 3]); run(1200, 0);              /* back: the knobs are at the effect's own values again */
        for (int k = 1; k <= 9; k++) { char n[8]; snprintf(n, 8, "p%d", k); own[k] = A->getP(A, pk(1, n)); }
        host_restart(0, NULL, cache);
        for (int k = 1; k <= 9; k++) { char n[8]; snprintf(n, 8, "p%d", k); tried++; if (fabsf(A->getP(A, pk(1, n)) - own[k]) > 1e-3f) { if (bad < 4) printf("     round %d knob %d: %.3f, was %.3f before the bypass\n", round, k, A->getP(A, pk(1, n)), own[k]); bad++; } }
        usleep(450000);
    }
    CHECK(!bad, "knobs keep the effect's values through an MPC bypass (%d of %d put back)", bad, tried);
    A->d(A, 1, 0, 0, NULL, 0);
    return fails;
}
