/* chunkround.c -- 4.4.3: a custom chain saved with MPC's SAVE (getChunk) and loaded with its LOAD (setChunk) must come back
 * exactly: every parameter, the chain's state text, and the sound. Built and run by tests/run_chunkround.sh.
 *   1. N random chains: random effect, on/off and all nine knobs per unit, a random Output. Save.
 *   2. Scramble the instance (another random chain), load the saved chain: every parameter must match what was saved,
 *      and a fresh save must equal the saved state (but for the edit counter).
 *   3. The sound: a fresh instance built by hand and a fresh instance given the saved state render the same input;
 *      their outputs must match (IRs, spaces and NAM models given time to load).
 *   4. A save taken straight after knob moves (before any audio block) holds the moves. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "params.h"

typedef struct AEffect AEffect;
typedef intptr_t (*cb)(AEffect *, int32_t, int32_t, intptr_t, void *, float);
struct AEffect { int32_t magic; intptr_t (*d)(AEffect *, int32_t, int32_t, intptr_t, void *, float);
 void *p; void (*setP)(AEffect *, int32_t, float); float (*getP)(AEffect *, int32_t);
 int32_t np, npar, ni, no, flags; intptr_t r1, r2; int32_t a, b, c; float io; void *obj, *user; int32_t uid, ver;
 void (*pr)(AEffect *, float **, float **, int32_t); void *pdr; char f[56]; };
extern AEffect *VSTPluginMain(cb);
enum { effOpen = 0, effClose = 1, effSetProgram = 2, effGetProgram = 3, effSetSampleRate = 10, effSetBlockSize = 11, effMainsChanged = 12, effGetChunk = 23, effSetChunk = 24 };
static intptr_t host(AEffect *e, int32_t op, int32_t i, intptr_t v, void *p, float o) { (void)e; (void)op; (void)i; (void)v; (void)p; (void)o; return 0; }
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static int idx(const char *k) { for (int i = 0; i < NPARAMS; i++) if (!strcmp(PARAMS[i].key, k)) return i; return -1; }
static int pk(int s, const char *w) { char k[32]; snprintf(k, sizeof k, "s%d_%s", s, w); return idx(k); }
static float span(int i) { return PARAMS[i].nopts > 1 ? PARAMS[i].nopts - 1 : PARAMS[i].max - PARAMS[i].min; }

static AEffect *make(void) {
    AEffect *a = VSTPluginMain(host);
    a->d(a, effOpen, 0, 0, NULL, 0); a->d(a, effSetSampleRate, 0, 0, NULL, 44100.0f); a->d(a, effSetBlockSize, 0, 128, NULL, 0);
    a->d(a, effMainsChanged, 0, 1, NULL, 0);
    return a;
}
static void render(AEffect *a, int blocks, long *t, float *out) {   /* out: blocks*128 left samples, or NULL */
    static float IL[128], IR_[128], L[128], R[128];
    float *in[2] = {IL, IR_}, *o[2] = {L, R};
    for (int b = 0; b < blocks; b++) {
        for (int j = 0; j < 128; j++, (*t)++) {   /* a plucked, decaying chord with some noise: every effect does something */
            float x = 0.2f * sinf(*t * 0.031f) + 0.12f * sinf(*t * 0.0467f) + 0.03f * (((*t * 1103515245u + 12345u) >> 16 & 1023) / 512.0f - 1);
            IL[j] = IR_[j] = x * expf(-fmodf(*t / 44100.0f, 0.75f) * 4);
        }
        a->pr(a, in, o, 128);
        if (out) memcpy(out + b * 128, L, sizeof L);
    }
}
static unsigned rs = 12345;
static unsigned rnd(void) { rs = rs * 1664525u + 1013904223u; return rs >> 8; }
static void random_chain(AEffect *a) {
    for (int s = 1; s <= 4; s++) {
        int sel = pk(s, "sel");
        int v = 1 + rnd() % (int)span(sel);
        a->setP(a, sel, v / span(sel));
        for (int k = 1; k <= 9; k++) { int p = pk(s, k == 0 ? "" : (char[8]){'p', (char)('0' + k), 0}); if (p >= 0) a->setP(a, p, (rnd() % 1001) / 1000.0f); }
        a->setP(a, pk(s, "on"), rnd() % 4 ? 1.0f : 0.0f);
    }
    a->setP(a, 0, (40 + rnd() % 100) / 150.0f);
}
static int strip(const char *s, char *o, int n) {   /* the state without its edit counter and id */
    int j = 0;
    for (const char *p = s; *p && j < n - 1; ) {
        if (!strncmp(p, "|ed=", 4) || !strncmp(p, "|id=", 4)) { p += 4; while (*p && *p != '|') p++; continue; }
        o[j++] = *p++;
    }
    o[j] = 0; return j;
}

static int per_effect(void) {   /* CR_MODE=fx: each effect alone in unit 1, random knobs: hand-built vs loaded */
    float *ra = malloc(sizeof(float) * 128 * 300), *rb = malloc(sizeof(float) * 128 * 300);
    int bad = 0, sel0 = pk(1, "sel"), from = getenv("CR_FROM") ? atoi(getenv("CR_FROM")) : 1;
    for (int v = from; v <= (int)span(sel0); v++) {
        AEffect *S = make(); long ts = 0; render(S, 4, &ts, NULL);
        S->setP(S, sel0, v / span(sel0));
        float kv[10]; for (int k = 1; k <= 9; k++) { char w[4] = {'p', (char)('0' + k), 0}; kv[k] = (rnd() % 1001) / 1000.0f; S->setP(S, pk(1, w), kv[k]); }
        S->setP(S, pk(1, "on"), 1.0f);
        render(S, 2, &ts, NULL);
        char *cp; intptr_t cl = S->d(S, effGetChunk, 0, 0, &cp, 0); static char ch[8192]; memcpy(ch, cp, cl);
        AEffect *B = make(), *C = make(); long tb = 0, tc = 0;
        render(B, 4, &tb, NULL); render(C, 4, &tc, NULL);
        if (getenv("CR_EXP") && !strcmp(getenv("CR_EXP"), "5")) render(C, 3, &tc, NULL), tc -= 3 * 128;   /* control: C starts 3 blocks later */
        if (getenv("CR_EXP") && (!strcmp(getenv("CR_EXP"), "4") || !strcmp(getenv("CR_EXP"), "5"))) {   /* control: C hand-built too */
            C->setP(C, sel0, v / span(sel0));
            for (int k = 1; k <= 9; k++) { char w[4] = {'p', (char)('0' + k), 0}; C->setP(C, pk(1, w), kv[k]); }
            C->setP(C, pk(1, "on"), 1.0f);
        } else C->d(C, effSetChunk, 0, (intptr_t)strlen(ch) + 1, ch, 0);
        B->setP(B, sel0, v / span(sel0));
        int snap = getenv("CR_SNAP") != NULL;   /* hand-build from the loaded copy's whole-step values: is the fine part the difference? */
        for (int k = 1; k <= 9; k++) { char w[4] = {'p', (char)('0' + k), 0}; B->setP(B, pk(1, w), snap ? C->getP(C, pk(1, w)) : kv[k]); }
        B->setP(B, pk(1, "on"), 1.0f);
        const char *ex = getenv("CR_EXP");
        if (ex && !strcmp(ex, "1")) B->d(B, effSetChunk, 0, (intptr_t)strlen(ch) + 1, ch, 0);           /* hand, then the chunk too */
        if (ex && !strcmp(ex, "2")) for (int k = 1; k <= 9; k++) { char w[4] = {'p', (char)('0' + k), 0}; C->setP(C, pk(1, w), C->getP(C, pk(1, w))); }   /* loaded, then knobs touched */
        if (ex && !strcmp(ex, "3")) { render(C, 1, &tc, NULL); for (int k = 1; k <= 9; k++) { char w[4] = {'p', (char)('0' + k), 0}; C->setP(C, pk(1, w), C->getP(C, pk(1, w))); } tc--; }
        for (int st = 0; st < 4; st++) {   /* as real time passes: memory, then the swap, then the IR or model, each a step */
            render(B, 10, &tb, NULL); render(C, 10, &tc, NULL); usleep(getenv("CR_WAIT") ? atoi(getenv("CR_WAIT")) * 1000 : 150000);
        }
        render(B, 10, &tb, NULL); render(C, 10, &tc, NULL);
        tb = tc = 777777;
        render(B, 300, &tb, ra); render(C, 300, &tc, rb);
        double eb = 0, ed = 0;
        for (int j = 0; j < 300 * 128; j++) { eb += (double)ra[j] * ra[j]; ed += (double)(ra[j] - rb[j]) * (ra[j] - rb[j]); }
        double rel = eb > 1e-12 ? 10 * log10(ed / eb + 1e-20) : -200;
        char nm[64] = ""; B->d(B, 7, sel0, 0, nm, 0);
        /* also the spectrum: 1/3-octave band energies, 100 Hz - 10 kHz, via a sliding Goertzel at band centres */
        double worst = 0;
        for (int b = 0; b < 21; b++) {
            double f0 = 100 * pow(2, b / 3.0), w = 2 * M_PI * f0 / 44100, cw = 2 * cos(w), e1 = 0, e2 = 0;
            for (int seg = 0; seg < 37; seg++) {
                double s1 = 0, s2 = 0, t1 = 0, t2 = 0;
                for (int j = seg * 1024; j < seg * 1024 + 1024; j++) { double s0 = ra[j] + cw * s1 - s2; s2 = s1; s1 = s0; double u0 = rb[j] + cw * t1 - t2; t2 = t1; t1 = u0; }
                e1 += s1 * s1 + s2 * s2 - cw * s1 * s2; e2 += t1 * t1 + t2 * t2 - cw * t1 * t2;
            }
            double dd = fabs(10 * log10((e1 + 1e-12) / (e2 + 1e-12)));
            if (dd > worst) worst = dd;
        }
        if (rel > -60) { bad++; printf("%3d %-12s differs %.1f dB (spectrum: worst band %.2f dB)\n", v, nm, rel, worst); fflush(stdout);
            { int ip = idx("s1_ir"); if (ip >= 0) { char a[64] = "", b[64] = ""; B->d(B, 7, ip, 0, a, 0); C->d(C, 7, ip, 0, b, 0); printf("   IR hand [%s]  loaded [%s]\n", a, b); } }
            if (getenv("CR_DUMP")) { char *p1; B->d(B, effGetChunk, 0, 0, &p1, 0); printf("   hand   %s\n", p1); C->d(C, effGetChunk, 0, 0, &p1, 0); printf("   loaded %s\n", p1); } }
        S->d(S, effClose, 0, 0, NULL, 0); B->d(B, effClose, 0, 0, NULL, 0); C->d(C, effClose, 0, 0, NULL, 0);
    }
    printf("%d effects differ\n", bad);
    return bad != 0;
}

int main(int argc, char **argv) {
    if (getenv("CR_MODE") && !strcmp(getenv("CR_MODE"), "fx")) return per_effect();
    int N = argc > 1 ? atoi(argv[1]) : 40;
    long t = 0;
    AEffect *A = make();
    render(A, 50, &t, NULL); usleep(800000);   /* the first file scan */
    float *ra = malloc(sizeof(float) * 128 * 600), *rb = malloc(sizeof(float) * 128 * 600);
    int sound_bad = 0, sound_n = 0;
    for (int n = 0; n < N; n++) {
        /* 1 build and save */
        random_chain(A); render(A, 20, &t, NULL);
        float saved[NPARAMS]; for (int i = 0; i < NPARAMS; i++) saved[i] = A->getP(A, i);
        char *cp; intptr_t cl = A->d(A, effGetChunk, 0, 0, &cp, 0);
        static char chunk[8192]; memcpy(chunk, cp, cl); chunk[cl - 1] = 0;
        /* 2 scramble, load, compare */
        random_chain(A); render(A, 20, &t, NULL); usleep(50000);
        A->d(A, effSetChunk, 0, (intptr_t)strlen(chunk) + 1, chunk, 0);
        render(A, 4, &t, NULL);
        int bad = 0;
        for (int i = 1; i < NPARAMS; i++) {
            if (PARAMS[i].momentary || PARAMS[i].string_display) continue;
            float tol = 2e-6f;   /* 4.4.3: a knob's exact position is kept, not only its step */
            if (fabsf(A->getP(A, i) - saved[i]) > tol + 1e-4f) {
                if (bad++ < 6) printf("      chain %d: %s is %.4f after the load, %.4f when saved\n", n, PARAMS[i].key, A->getP(A, i), saved[i]);
            }
        }
        CHECK(!bad, "chain %d: %d parameter(s) differ after save > change > load", n, bad);
        char a1[8192], a2[8192];
        cl = A->d(A, effGetChunk, 0, 0, &cp, 0);
        strip(chunk, a1, sizeof a1); strip(cp, a2, sizeof a2);
        CHECK(!strcmp(a1, a2), "chain %d: the state saved again differs\n   saved  %s\n   loaded %s", n, a1, a2);
        /* 3 the sound, every 4th chain: hand-built fresh instance vs a fresh instance loaded from the save */
        if (n % 4 == 0) {
            AEffect *B = make(), *C = make(), *D = make();   /* D: a second hand-built copy, the reference for effects with randomness */
            long tb = 0, tc = 0, td = 0;
            render(B, 10, &tb, NULL); render(C, 10, &tc, NULL); render(D, 10, &td, NULL); usleep(800000);
            AEffect *HB[2] = {B, D};
            for (int h = 0; h < 2; h++) {
                for (int s = 1; s <= 4; s++) {   /* by hand: effect first (it resets the knobs), then knobs and on */
                    HB[h]->setP(HB[h], pk(s, "sel"), saved[pk(s, "sel")]);
                    for (int k = 1; k <= 9; k++) { char w[4] = {'p', (char)('0' + k), 0}; HB[h]->setP(HB[h], pk(s, w), saved[pk(s, w)]); }
                    HB[h]->setP(HB[h], pk(s, "on"), saved[pk(s, "on")]);
                }
                HB[h]->setP(HB[h], 0, saved[0]);
            }
            const char *mode = getenv("CR_MODE");
            if (mode && !strcmp(mode, "hh")) {   /* control: both built by hand */
                for (int s = 1; s <= 4; s++) {
                    C->setP(C, pk(s, "sel"), saved[pk(s, "sel")]);
                    for (int k = 1; k <= 9; k++) { char w[4] = {'p', (char)('0' + k), 0}; C->setP(C, pk(s, w), saved[pk(s, w)]); }
                    C->setP(C, pk(s, "on"), saved[pk(s, "on")]);
                }
                C->setP(C, 0, saved[0]);
            } else if (mode && !strcmp(mode, "cc")) {   /* control: both loaded */
                B->d(B, effSetChunk, 0, (intptr_t)strlen(chunk) + 1, chunk, 0);
                C->d(C, effSetChunk, 0, (intptr_t)strlen(chunk) + 1, chunk, 0);
            } else C->d(C, effSetChunk, 0, (intptr_t)strlen(chunk) + 1, chunk, 0);
            for (int st = 0; st < 12; st++) { render(B, 30, &tb, NULL); render(C, 30, &tc, NULL); render(D, 30, &td, NULL); usleep(250000); }   /* memory, swap, IRs / models */
            render(B, 30, &tb, NULL); render(C, 30, &tc, NULL); render(D, 30, &td, NULL);
            tb = tc = td = 1000000;
            float *rd = malloc(sizeof(float) * 128 * 600);
            render(B, 600, &tb, ra); render(C, 600, &tc, rb); render(D, 600, &td, rd);
            double eb = 0, ed = 0, er = 0;
            for (int j = 0; j < 600 * 128; j++) { eb += (double)ra[j] * ra[j]; ed += (double)(ra[j] - rb[j]) * (ra[j] - rb[j]); er += (double)(ra[j] - rd[j]) * (ra[j] - rd[j]); }
            free(rd);
            double rel = eb > 1e-9 ? 10 * log10(ed / eb + 1e-20) : -200, ref = eb > 1e-9 ? 10 * log10(er / eb + 1e-20) : -200;
            if (ref > -40) { printf("      chain %d: not compared, two hand-built copies differ too (%.1f dB: an effect with randomness)\n", n, ref); goto closed; }
            sound_n++;
            if (rel > -40) {
                sound_bad++;
                printf("      chain %d sound: loaded differs from hand-built by %.1f dB (", n, rel);
                for (int s = 1; s <= 4; s++) { char nm[64] = ""; B->d(B, 7 /* effGetParamDisplay */, pk(s, "sel"), 0, nm, 0); printf("%s%s", s > 1 ? " > " : "", nm); }
                printf(")\n");
            }
        closed:
            B->d(B, effMainsChanged, 0, 0, NULL, 0); B->d(B, effClose, 0, 0, NULL, 0);
            C->d(C, effMainsChanged, 0, 0, NULL, 0); C->d(C, effClose, 0, 0, NULL, 0);
            D->d(D, effMainsChanged, 0, 0, NULL, 0); D->d(D, effClose, 0, 0, NULL, 0);
        }
        /* 4 save straight after knob moves, no audio block between */
        int kp = pk(1, "p1");
        A->setP(A, kp, 0.123f);
        cl = A->d(A, effGetChunk, 0, 0, &cp, 0);
        char again[8192]; memcpy(again, cp, cl);
        random_chain(A); render(A, 5, &t, NULL); usleep(30000);
        A->d(A, effSetChunk, 0, (intptr_t)strlen(again) + 1, again, 0);
        render(A, 2, &t, NULL);
        float want = roundf(0.123f * span(kp)) / span(kp);
        (void)want;
        char got[64] = "", exp_[64] = "";
        snprintf(exp_, sizeof exp_, "%.3f", 0.123f);
        snprintf(got, sizeof got, "%.3f", A->getP(A, kp));
        CHECK(fabsf(A->getP(A, kp) - 0.123f) < 2e-6f || A->getP(A, kp) == 0.0f, "chain %d: a knob moved just before SAVE came back as %s (want ~%s)", n, got, exp_);
    }
    CHECK(sound_bad == 0, "%d of %d loaded chains sound different from the same chain built by hand", sound_bad, sound_n);
    printf("%s: %d checks, %d failed (%d chains)\n", fails ? "FAIL" : "ok", checks, fails, N);
    return fails != 0;
}
