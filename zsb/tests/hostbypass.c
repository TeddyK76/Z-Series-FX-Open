/* hostbypass.c -- 4.1.1: the plugin as the MPC drives it (the real VST2 wrapper, the engine, the generated params.h):
 * picking effects, pressing bypass and changing effects again must never put back an effect the user moved away from.
 *
 *  1 a project's state loads when the plugin starts
 *  2 the footswitch (bypass) flips only that pedal's on/off: its effect, the other pedals and the patch stay
 *  3 bypass really bypasses: the pedal's output equals the dry signal while it is off, and the effect returns when on
 *  4 the MPC bypassing the plugin (a restart: effMainsChanged off/on, then the host putting back a program, a saved chunk
 *    and its cached parameter values) leaves every pedal on the effect the user chose
 *  5 a program picked from the PRESET menu afterwards still loads
 *  6 5000 random steps -- effect changes, footswitch presses, on/off writes, host restarts with stale re-asserts --
 *    against a model of what the user did: every pedal always shows the user's last effect and on/off
 *
 * Build (tests/run_hostbypass.sh): gcc -DPLUG_EFFECT ... -Ivst/build wrapper/vst2_wrap.c src/... tests/hostbypass.c */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "params.h"
#ifndef NSLOT
#define NSLOT 8
#endif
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
    A->d(A, 0 /* effOpen */, 0, 0, NULL, 0);
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);
    A->d(A, effSetSampleRate, 0, 0, NULL, 44100.0f);
    A->d(A, effSetBlockSize, 0, 128, NULL, 0);
    A->d(A, effMainsChanged, 0, 1, NULL, 0);
#ifdef QUAD   /* Z-Quad: no presets -- "patch" checks read the master instead, program sets reach nothing */
    int patch = idx("master"), master = patch;
#else
    int patch = idx("patch"), master = idx("master");
#endif
    (void)master;
    int nfx = (int)span(pk(1, "sel"));
    int LOOP = find_exact("Loop");
    int OD = find_fx("Z Scream"), DLY = find_fx("Delay"), CHO = find_fx("StereoCho"), FUZ = find_fx("Bon-Fire");
    printf("     effects: %d (OverDrive %d, Delay %d, Chorus %d, Noir Sunn %d)\n", nfx, OD, DLY, CHO, FUZ);

    /* ---- 1 a project's state at start */
#ifdef QUAD
    { int s4[4] = {OD, DLY, CHO, FUZ}; for (int s = 1; s <= 4; s++) seti(pk(s, "sel"), s4[s - 1]); }
#else
    A->d(A, effSetProgram, 0, 5, NULL, 0);
#endif
    run(4, 0);
    char *proj; intptr_t pl = A->d(A, effGetChunk, 0, 0, &proj, 0);
    char project[8192]; snprintf(project, sizeof project, "%s", pl > 0 ? proj : "");
    int sel0[NSLOT + 1], on0[NSLOT + 1];
    for (int s = 1; s <= NSLOT; s++) { sel0[s] = geti(pk(s, "sel")); on0[s] = geti(pk(s, "on")); }
    /* a fresh instance takes the project */
    for (int s = 1; s <= NSLOT; s++) seti(pk(s, "sel"), 0);
    run(4, 0);
    A->d(A, effMainsChanged, 0, 0, NULL, 0); A->d(A, effMainsChanged, 0, 1, NULL, 0);
    A->d(A, effSetChunk, 0, (intptr_t)strlen(project) + 1, project, 0);
    run(4, 0);
    int same = 1; for (int s = 1; s <= NSLOT; s++) if (geti(pk(s, "sel")) != sel0[s]) same = 0;
    CHECK(same, "a project's state loads when the plugin starts");
    run(1100, 0);   /* play a while (> 3 s): from here a host restart is a bypass */
    for (int i = 0; i < NPARAMS; i++) cache[i] = A->getP(A, i);
    float stale[NPARAMS]; memcpy(stale, cache, sizeof stale);
#ifdef QUAD
    int prog_before = geti(patch);
#else
    int prog_before = (int)A->d(A, effGetProgram, 0, 0, NULL, 0);
#endif

    /* ---- 2 the footswitch */
    seti(pk(2, "sel"), OD); seti(pk(2, "on"), 1); seti(pk(3, "sel"), DLY); seti(pk(3, "on"), 1);
    run(40, 0);
    press(2);
    CHECK(geti(pk(2, "sel")) == OD && geti(pk(2, "on")) == 0, "bypass turns pedal 2 off and keeps OverDrive on it (sel %d on %d)", geti(pk(2, "sel")), geti(pk(2, "on")));
    CHECK(geti(pk(3, "sel")) == DLY && geti(pk(3, "on")) == 1 && geti(patch) == prog_before, "the other pedals and the patch stay");
    seti(pk(2, "sel"), CHO);   /* change the effect while it is bypassed */
    run(40, 0);
    press(2);
    CHECK(geti(pk(2, "sel")) == CHO && geti(pk(2, "on")) == 1, "changed while bypassed, then on: Chorus stays (sel %d on %d)", geti(pk(2, "sel")), geti(pk(2, "on")));

    /* ---- 3 bypass bypasses: one loud pedal, the rest empty */
    for (int s = 1; s <= NSLOT; s++) seti(pk(s, "sel"), 0);
    run(200, 0);
    double thru = run(689, 0);   /* every pedal empty: the plugin's own path (output level) */
    seti(pk(4, "sel"), FUZ); seti(pk(4, "on"), 1);
    run(200, 0);
    double wet = run(689, 0);
    press(4);
    run(100, 0);
    double dry_ref = thru, off = run(689, 0);
    CHECK(fabs(10 * log10((off + 1e-12) / (dry_ref + 1e-12))) < 0.3 && fabs(10 * log10((wet + 1e-12) / (dry_ref + 1e-12))) > 1.0,
          "pedal off = the signal with no effect (%.2f dB from it; on was %.1f dB)", 10 * log10((off + 1e-12) / (dry_ref + 1e-12)), 10 * log10((wet + 1e-12) / (dry_ref + 1e-12)));
    press(4);
    run(100, 0);
    double back = run(689, 0);
    CHECK(fabs(10 * log10((back + 1e-12) / (wet + 1e-12))) < 1.0 && geti(pk(4, "sel")) == FUZ, "and on again: the same effect, the same sound");

    /* ---- 4 the MPC bypassing the plugin, with everything it might put back */
    int p5 = NSLOT >= 5 ? 5 : 3, p6 = NSLOT >= 6 ? 6 : 4;
    seti(pk(1, "sel"), DLY); seti(pk(p5, "sel"), OD); seti(pk(p5, "on"), 1); seti(pk(p6, "sel"), CHO); seti(pk(p6, "on"), 0);
    run(50, 0);
    int want[NSLOT + 1], won[NSLOT + 1];
    for (int s = 1; s <= NSLOT; s++) { want[s] = geti(pk(s, "sel")); won[s] = geti(pk(s, "on")); }
    host_restart(0, project, stale);
    usleep(420000);
    host_restart(prog_before, project, NULL);
    same = 1;
    for (int s = 1; s <= NSLOT; s++) if (geti(pk(s, "sel")) != want[s] || geti(pk(s, "on")) != won[s]) { same = 0; printf("     pedal %d: sel %d (want %d) on %d (want %d)\n", s, geti(pk(s, "sel")), want[s], geti(pk(s, "on")), won[s]); }
    CHECK(same, "two plugin bypasses (host restarts re-asserting a program, the project chunk and stale values) change no pedal");
    usleep(1700000); run(4, 0);

    /* ---- 5 a program picked from the PRESET menu still loads */
#ifndef QUAD
    A->d(A, effSetProgram, 0, 12, NULL, 0);
    run(10, 0);
    CHECK(geti(patch) == 12, "a preset picked from the menu loads (patch %d)", geti(patch));
#endif

    /* ---- 6 random sequences against a model */
    verbose = 0;
    srand(4100);
    for (int s = 1; s <= NSLOT; s++) { want[s] = geti(pk(s, "sel")); won[s] = geti(pk(s, "on")); }
    int bad = 0, restarts = 0;
    for (int step = 0; step < NSTEPS && !bad; step++) {
        int s = 1 + rand() % NSLOT, r = rand() % 100;
        if (r < 35) {   /* a new effect keeps the pedal's on/off; an empty pedal comes on with its first effect */
            int v = rand() % (nfx + 1);
#ifdef QUAD   /* Z-Quad: a slot's on/off is its own, empty or not */
            want[s] = v;
#else
            if (v != want[s]) { won[s] = v && (want[s] ? won[s] : 1); want[s] = v; }
#endif
            seti(pk(s, "sel"), v);
        }
#ifdef QUAD
        else if (r < 70) { if (1) {
#else
        else if (r < 70) { if (want[s]) {   /* a real press: the wrapper ignores a second one within 250 ms (one tap, two events) */
#endif
            double w8 = 0.26 - (now_s() - last_press[s]); if (w8 > 0) usleep((useconds_t)(w8 * 1e6));
            int f = pk(s, "fsw"); A->setP(A, f, 1.0f); run(1, 0); A->setP(A, f, 0.0f); last_press[s] = now_s();
            if (!(want[s] == LOOP && won[s])) won[s] = !won[s]; } }   /* (an engaged looper's footswitch records / plays) */
#ifdef QUAD
        else if (r < 85) { int v = rand() % 2; seti(pk(s, "on"), v); won[s] = v; }
#else
        else if (r < 85) { int v = rand() % 2; seti(pk(s, "on"), v); won[s] = want[s] ? v : 0; }
#endif
        else if (r < 90) { float st[NPARAMS]; for (int i = 0; i < NPARAMS; i++) st[i] = (rand() % 3) ? cache[i] : stale[i]; host_restart(rand() % 40, rand() % 2 ? project : NULL, st); restarts++; usleep(420000); }
        run(1 + rand() % 3, 0);
        for (int q = 1; q <= NSLOT; q++)
            if (geti(pk(q, "sel")) != want[q] || geti(pk(q, "on")) != won[q]) {
                printf("FAIL  step %d (action %d on pedal %d): pedal %d sel %d (want %d) on %d (want %d)\n", step, r, s, q, geti(pk(q, "sel")), want[q], geti(pk(q, "on")), won[q]);
                bad = 1; break;
            }
    }
    verbose = 1;
    CHECK(!bad, "%d random steps (%d host restarts): every pedal keeps the user's effect and on/off", NSTEPS, restarts);

#ifndef QUAD
    /* ---- 7 the host asking again for the program it remembers, long after any restart (4.1.4) */
    usleep(1600000); run(600, 0);
    A->d(A, effSetProgram, 0, 50, NULL, 0); run(10, 0);   /* the user picks 51 from the PRESET menu */
    int pn = idx("patch_next");
    A->setP(A, pn, 1.0f); run(2, 0); A->setP(A, pn, 0.0f); run(2, 0);   /* then steps on with the plugin's > button */
    seti(pk(2, "sel"), FUZ); seti(pk(2, "on"), 1); run(20, 0);
    for (int s = 1; s <= NSLOT; s++) { want[s] = geti(pk(s, "sel")); won[s] = geti(pk(s, "on")); }
    int pat = geti(patch);
    A->d(A, effSetProgram, 0, 50, NULL, 0); run(10, 0);   /* the host re-asserts 51 */
    same = geti(patch) == pat;
    for (int s = 1; s <= NSLOT; s++) if (geti(pk(s, "sel")) != want[s] || geti(pk(s, "on")) != won[s]) same = 0;
    CHECK(same, "the host asking again for the program it remembers changes nothing (patch %d, was %d)", geti(patch), pat);

#endif
#ifndef QUAD
    /* ---- 10 (4.4.2) a chain saved with MPC's SAVE and loaded again with its LOAD: the loaded chain plays, with or without a
     * restart around the load, whatever program and cached values the host re-asserts after it */
    {
        usleep(1600000); run(600, 0);
        int kp = pk(1, "p1");
        seti(pk(1, "sel"), FUZ); seti(pk(1, "on"), 1); seti(pk(2, "sel"), DLY); seti(pk(2, "on"), 0);
        seti(pk(3, "sel"), CHO); seti(pk(3, "on"), 1); seti(pk(4, "sel"), OD); seti(pk(4, "on"), 1);
        run(20, 0); A->setP(A, kp, 0.8f); cache[kp] = 0.8f; run(20, 0);
        int xs[NSLOT + 1], xo[NSLOT + 1]; float xk = A->getP(A, kp);
        for (int q = 1; q <= NSLOT; q++) { xs[q] = geti(pk(q, "sel")); xo[q] = geti(pk(q, "on")); }
        char *sv; intptr_t sl = A->d(A, effGetChunk, 0, 0, &sv, 0);
        char preset[8192]; snprintf(preset, sizeof preset, "%s", sl > 0 ? sv : "");
        /* a second chain, saved too: loading a different saved chain is what a restart must not block */
        seti(pk(1, "sel"), CHO); seti(pk(4, "sel"), FUZ); run(20, 0); A->setP(A, kp, 0.6f); cache[kp] = 0.6f; run(20, 0);
        int ys[NSLOT + 1], yo[NSLOT + 1]; float yk = A->getP(A, kp);
        for (int q = 1; q <= NSLOT; q++) { ys[q] = geti(pk(q, "sel")); yo[q] = geti(pk(q, "on")); }
        sl = A->d(A, effGetChunk, 0, 0, &sv, 0);
        char preset2[8192]; snprintf(preset2, sizeof preset2, "%s", sl > 0 ? sv : "");
        for (int pass = 0; pass < 2; pass++) {
            if (pass) { memcpy(xs, ys, sizeof xs); memcpy(xo, yo, sizeof xo); xk = yk; snprintf(preset, sizeof preset, "%s", preset2); }
            A->d(A, effSetProgram, 0, 20 + pass * 10, NULL, 0); run(10, 0);   /* the user moves to another chain */
            seti(pk(2, "sel"), FUZ); run(20, 0);
            usleep(1600000); run(600, 0);
            int prog_now = (int)A->d(A, effGetProgram, 0, 0, NULL, 0);
            float before[NPARAMS]; for (int i = 0; i < NPARAMS; i++) before[i] = A->getP(A, i);
            if (pass) { A->d(A, effMainsChanged, 0, 0, NULL, 0); A->d(A, effSetSampleRate, 0, 0, NULL, 44100.0f); A->d(A, effMainsChanged, 0, 1, NULL, 0); }
            A->d(A, effSetChunk, 0, (intptr_t)strlen(preset) + 1, preset, 0);    /* LOAD */
            if (getenv("HB_DEBUG")) printf("     [load] s1 %d (want %d) prog %d\n", geti(pk(1, "sel")), xs[1], prog_now);
            A->d(A, effSetProgram, 0, prog_now, NULL, 0);                            /* the host re-asserts its program */
            if (getenv("HB_DEBUG")) printf("     [prog] s1 %d\n", geti(pk(1, "sel")));
            for (int i = 1; i < NPARAMS; i++) if (!PARAMS[i].momentary && !PARAMS[i].string_display) A->setP(A, i, before[i]);   /* and its cached values */
            run(40, 0);
            int ok = fabsf(A->getP(A, kp) - xk) < 1e-3f;
            for (int q = 1; q <= NSLOT; q++) if (geti(pk(q, "sel")) != xs[q] || geti(pk(q, "on")) != xo[q]) { ok = 0; printf("     unit %d: sel %d (want %d) on %d (want %d)\n", q, geti(pk(q, "sel")), xs[q], geti(pk(q, "on")), xo[q]); }
            CHECK(ok, "a saved chain loads with MPC's LOAD%s and stays (knob 1 %.2f, want %.2f)", pass ? " during a restart" : "", A->getP(A, kp), xk);
        }
        /* then the user edits the loaded chain and the MPC bypasses the plugin, putting back the preset it loaded: the edit stays */
        usleep(1600000); run(600, 0);
        seti(pk(2, "sel"), CHO); run(20, 0);
        float st[NPARAMS]; memcpy(st, cache, sizeof st);
        host_restart((int)A->d(A, effGetProgram, 0, 0, NULL, 0), preset, st);
        CHECK(geti(pk(2, "sel")) == CHO && geti(pk(1, "sel")) == xs[1], "an edit after the load survives a bypass that re-sends the loaded preset (unit 2 %d)", geti(pk(2, "sel")));
        usleep(1600000); run(10, 0);
        A->d(A, effSetProgram, 0, 40, NULL, 0); run(10, 0);
        CHECK(geti(patch) == 40, "the PRESET menu still loads a program afterwards (patch %d)", geti(patch));
    }
#endif
    /* ---- 8 the host making the plugin again and giving it the old state (a bypass that re-creates the plugin) */
    char *cur_st; pl = A->d(A, effGetChunk, 0, 0, &cur_st, 0);
    seti(pk(1, "sel"), CHO); seti(pk(1, "on"), 1); seti(pk(3, "sel"), OD); seti(pk(3, "on"), 0); run(60, 0);
    usleep(1300000); run(4, 0);   /* the live state is written within a second */
    for (int s = 1; s <= NSLOT; s++) { want[s] = geti(pk(s, "sel")); won[s] = geti(pk(s, "on")); }
    char old_st[8192]; snprintf(old_st, sizeof old_st, "%s", pl > 0 ? cur_st : "");   /* (captured before the last edits) */
    A->d(A, 1 /* effClose */, 0, 0, NULL, 0);
    A = VSTPluginMain(host);
    A->d(A, effSetSampleRate, 0, 0, NULL, 44100.0f); A->d(A, effSetBlockSize, 0, 128, NULL, 0); A->d(A, effMainsChanged, 0, 1, NULL, 0);
    A->d(A, effSetChunk, 0, (intptr_t)strlen(old_st) + 1, old_st, 0);
    run(20, 0);
    same = 1;
    for (int s = 1; s <= NSLOT; s++) if (geti(pk(s, "sel")) != want[s] || geti(pk(s, "on")) != won[s]) { same = 0; printf("     pedal %d: sel %d (want %d) on %d (want %d)\n", s, geti(pk(s, "sel")), want[s], geti(pk(s, "on")), won[s]); }
    CHECK(same, "made again with the older state: it comes back with the user's latest effects");

    /* ---- 9 a copy (a duplicated track) while the first plays: its own state, its own id */
    char *st9; pl = A->d(A, effGetChunk, 0, 0, &st9, 0);
    char s9[8192]; snprintf(s9, sizeof s9, "%s", st9);
    AEffect *A1 = A;
    AEffect *B = VSTPluginMain(host);
    B->d(B, effSetSampleRate, 0, 0, NULL, 44100.0f); B->d(B, effMainsChanged, 0, 1, NULL, 0);
    seti(pk(1, "sel"), DLY); run(20, 0); usleep(1100000); run(4, 0);   /* the first one changes and keeps playing */
    B->d(B, effSetChunk, 0, (intptr_t)strlen(s9) + 1, s9, 0);
    A = B; run(4, 0);
    int bsel = geti(pk(1, "sel"));
    A = A1; run(4, 0);
    CHECK(bsel == CHO && geti(pk(1, "sel")) == DLY, "a copy made from the first one's state keeps that state (pedal 1: copy %d, first %d)", bsel, geti(pk(1, "sel")));
    A = B; A->d(A, 1, 0, 0, NULL, 0);
    A = A1;
    A->d(A, 1 /* effClose */, 0, 0, NULL, 0);
    printf("%d of %d checks passed\n", checks - fails, checks);
    return fails;
}
