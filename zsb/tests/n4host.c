/* n4host.c -- Z-FX-Nano-4 as the MPC drives it (the real VST2 wrapper, the engine, the generated params.h):
 *  1 a project's state (chain number, edits) loads when the plugin starts
 *  2 the MPC bypassing the plugin (a restart, then the host putting back a program, an older chunk and the parameter
 *    values it holds) leaves the chain, the edited slots and the knobs exactly as they were
 *  3 the same with a stale chain number and stale effect selectors (the worst case): chain and effects stay
 *  4 a different project state set later still loads
 *  5 the PRESET / TYPE arrows step by one
 *  6 600 random steps -- chain picks, effect changes, knob moves, MPC bypasses -- the saved state after a bypass is
 *    the saved state before it
 * Build: tests/run_n4host.sh */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "params.h"
#define NSLOT 4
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


static char *chunk(void) { void *cp = NULL; intptr_t cn = A->d(A, effGetChunk, 0, 0, &cp, 0); char *c = malloc(cn + 1); memcpy(c, cp, cn); c[cn] = 0; return c; }
static void setchunk(const char *c) { A->d(A, effSetChunk, 0, (intptr_t)strlen(c) + 1, (void *)c, 0); }
static void tap(int i) { A->setP(A, i, 1.0f); run(2, 0); A->setP(A, i, 0.0f); run(2, 0); usleep(300000); }   /* past the 250 ms debounce */
int main(void) {
    A = VSTPluginMain(host);
    A->d(A, 0, 0, 0, NULL, 0);
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);
    A->d(A, effSetSampleRate, 0, 0, NULL, 44100.0f);
    A->d(A, effSetBlockSize, 0, 128, NULL, 0);
    A->d(A, effMainsChanged, 0, 1, NULL, 0);
    int pre = idx("preset"), pcat = idx("pcat"), sel = idx("s1_sel"), p1 = idx("s1_p1");
    int OD = find_exact("OverDrive"), DLY = find_exact("Delay"), CHO = find_exact("Chorus");
    CHECK(OD > 0 && DLY > 0 && CHO > 0 && geti(pre) == 0, "effects found (%d %d %d), no chain at start", OD, DLY, CHO);

    seti(pre, 150); run(50, 0); seti(pk(2, "sel"), DLY); run(50, 0);
    char *project = chunk();
    float stale[NPARAMS]; for (int i = 0; i < NPARAMS; i++) stale[i] = A->getP(A, i);
    seti(pre, 3); run(50, 0);
    setchunk(project); run(50, 0);
    CHECK(geti(pre) == 150 && geti(pk(2, "sel")) == DLY, "1 the project's state loads at start (chain %d, slot 2 %d)", geti(pre), geti(pk(2, "sel")));

    seti(pre, 40); run(50, 0); seti(sel, CHO); seti(p1, 80); A->setP(A, p1, 0.8f); cache[p1] = 0.8f; run(1200, 0);   /* > 3 s: 'playing' */
    char *before = chunk();
    host_restart(0, project, cache);
    char *after = chunk();
    CHECK(!strcmp(before, after), "2 the MPC's bypass (old project, the host's values put back): the state is unchanged");
    CHECK(geti(pre) == 40 && geti(sel) == CHO && fabsf(A->getP(A, p1) - 0.8f) < 1e-3f, "2 chain %d, slot 1 Chorus, its knob at %.2f", geti(pre), A->getP(A, p1));
    usleep(420000);
    host_restart(0, project, NULL); free(after); after = chunk();
    CHECK(!strcmp(before, after), "2 and a second one");
    usleep(420000); run(1200, 0);
    float st2[NPARAMS]; memcpy(st2, cache, sizeof st2);
    st2[pre] = stale[pre]; st2[pcat] = stale[pcat];
    for (int s = 1; s <= 4; s++) st2[pk(s, "sel")] = stale[pk(s, "sel")];
    host_restart(0, project, st2);
    CHECK(geti(pre) == 40 && geti(sel) == CHO, "3 a stale chain number and stale selectors put back: chain %d and Chorus stay", geti(pre));
    usleep(1700000); run(4, 0);

    seti(pre, 222); run(50, 0); seti(pk(3, "sel"), OD); run(50, 0);
    char *other = chunk();
    seti(pre, 5); run(50, 0);
    setchunk(other); run(50, 0);
    CHECK(geti(pre) == 222 && geti(pk(3, "sel")) == OD, "4 a different state set later loads (chain %d)", geti(pre));
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);

    seti(pre, 10); run(4, 0);
    tap(idx("preset_next")); CHECK(geti(pre) == 11, "5 PRESET > steps to chain %d", geti(pre));
    tap(idx("preset_prev")); tap(idx("preset_prev")); CHECK(geti(pre) == 9, "5 PRESET < twice: chain %d", geti(pre));
    tap(idx("pcat_next")); CHECK(geti(pcat) == 2 && geti(pre) == 51, "5 TYPE > : the next type's first chain (%d)", geti(pre));
    tap(idx("pcat_prev")); CHECK(geti(pcat) == 1 && geti(pre) == 1, "5 TYPE < : back (%d)", geti(pre));
    run(50, 0);

    int bad = 0; srand(7); verbose = 0;
    for (int step = 0; step < 600 && !bad; step++) {
        int r = rand() % 100;
        if (r < 30) { int v = rand() % 301, cur = geti(pre); if (abs(v - cur) < 40) v = (cur + 150) % 301; seti(pre, v); run(40, 0); if (geti(pre) != v) { printf("     step %d: chain %d, picked %d\n", step, geti(pre), v); bad = 1; } }
        else if (r < 50) { int k = pk(1 + rand() % 4, "sel"), mx = (int)span(k), v = mx / 8 + rand() % (mx * 3 / 4), cur = geti(k); if (abs(v - cur) < mx / 8) v = (cur + mx / 2) % mx; seti(k, v); run(40, 0); if (geti(k) != v) { printf("     step %d: sel %d, picked %d\n", step, geti(k), v); bad = 1; } }
        else if (r < 80) { char kk[8]; snprintf(kk, 8, "p%d", 1 + rand() % 9); int k = pk(1 + rand() % 4, kk); float v = (rand() % 101) / 100.0f; A->setP(A, k, v); cache[k] = v; run(2, 0); }
        else {
            run(1200, 0);
            char *b4 = chunk();
            host_restart(0, project, rand() % 3 ? cache : NULL);
            char *af = chunk();
            if (strcmp(b4, af)) { printf("     step %d: a bypass changed the state\n      %s\n      %s\n", step, b4, af); bad = 1; }
            free(b4); free(af); usleep(450000);
        }
    }
    verbose = 1;
    CHECK(!bad, "6 600 random steps with MPC bypasses: the state after a bypass is the state before it");
    A->d(A, 1, 0, 0, NULL, 0);
    printf("%d of %d checks passed\n", checks - fails, checks);
    return fails;
}
