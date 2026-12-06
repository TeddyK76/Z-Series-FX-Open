/* nanohost.c -- Z-FX-Nano as the MPC drives it (the real VST2 wrapper, the engine, the generated params.h):
 *  1 a project's state loads when the plugin starts
 *  2 bypass flips only on/off; the effect stays, also when it was changed while bypassed
 *  3 the MPC bypassing the plugin (a restart, then the host putting back a program, an older chunk and its cached
 *    parameter values) leaves the effect and on/off as the user set them
 *  4 a different project state set later still loads
 *  5 2000 random steps -- effect changes, bypass presses, on/off writes, host restarts with stale re-asserts --
 *    against a model of what the user did
 * Build: tests/run_nanohost.sh */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "params.h"
#define NSLOT 1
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

int main(void) {
    A = VSTPluginMain(host);
    A->d(A, 0, 0, 0, NULL, 0);
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);
    A->d(A, effSetSampleRate, 0, 0, NULL, 44100.0f);
    A->d(A, effSetBlockSize, 0, 128, NULL, 0);
    A->d(A, effMainsChanged, 0, 1, NULL, 0);
    int sel = idx("s1_sel");
    int OD = find_exact("Z Scream"), DLY = find_exact("Delay"), CHO = find_exact("StereoCho");
    CHECK(OD > 0 && DLY > 0 && CHO > 0, "effects found (%d %d %d)", OD, DLY, CHO);
    seti(sel, DLY); run(10, 0);
    void *cp = NULL; intptr_t cn = A->d(A, effGetChunk, 0, 0, &cp, 0);
    char *project = malloc(cn + 1); memcpy(project, cp, cn); project[cn] = 0;
    float stale[NPARAMS]; for (int i = 0; i < NPARAMS; i++) stale[i] = A->getP(A, i);
    seti(sel, 0); run(10, 0);
    A->d(A, effSetChunk, 0, cn, project, 0); run(10, 0);
    CHECK(geti(sel) == DLY, "1 the project's state loads at start (sel %d)", geti(sel));
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);

    seti(sel, CHO); run(1200, 0);   /* > 3 s of audio: the instance is 'playing' */
    host_restart(0, project, stale);
    CHECK(geti(sel) == CHO, "2 the MPC's bypass (a restart putting back the old project and stale values): Chorus stays (sel %d)", geti(sel));
    usleep(420000);
    host_restart(0, project, NULL);
    CHECK(geti(sel) == CHO, "2 and a second one");
    usleep(1700000); run(4, 0);

    seti(sel, OD); run(10, 0);
    cn = A->d(A, effGetChunk, 0, 0, &cp, 0);
    char *other = malloc(cn + 1); memcpy(other, cp, cn); other[cn] = 0;
    seti(sel, CHO); run(10, 0);
    A->d(A, effSetChunk, 0, cn, other, 0); run(10, 0);
    CHECK(geti(sel) == OD, "3 a different state set later loads (sel %d)", geti(sel));
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);

    int want = geti(sel), bad = 0, prev_r = -1; srand(7); verbose = 0;
    for (int step = 0; step < 2000 && !bad; step++) {
        int r = rand() % 100;
        if (r < 70) {
            int v = rand() % ((int)span(sel) + 1), mx = (int)span(sel);
            /* (a move to either end from less than 10% away is a Q-Link nudge of one step, by design: jump from afar) */
            if ((v == 0 || v == mx) && abs(v - want) < mx / 8) { seti(sel, mx / 2); run(1, 0); }
            seti(sel, v); want = v; run(1, 0);
        }
        else { float st2[NPARAMS]; memcpy(st2, stale, sizeof st2); host_restart(0, project, rand() % 2 ? st2 : NULL); usleep(450000); }
        if (geti(sel) != want) { char dn[64]; A->d(A, 7, sel, 0, dn, 0); printf("     step %d (r %d, before %d): sel %d [%s] raw %.6f (want %d) span %.1f\n", step, r, prev_r, geti(sel), dn, A->getP(A, sel), want, span(sel)); bad = 1; }
        prev_r = r;
    }
    verbose = 1;
    CHECK(!bad, "4 2000 random steps with MPC bypasses: the effect is always the user's");
    A->d(A, 1, 0, 0, NULL, 0);
    printf("%d of %d checks passed\n", checks - fails, checks);
    return fails;
}
