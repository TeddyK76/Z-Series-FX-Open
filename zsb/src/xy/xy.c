/* xy.c -- Z-XY Pad 1.0: two effects played from an 8 x 8 pad, the pad's X and Y turning several knobs of both at once.
 *
 *  - Two slots, A and B. Each holds a module (tools/xy/modules.py): a Z-Stomp effect (src/fx.c) or one of the six
 *    built for the pad (src/xy/native.c). A module has two macros, each a few of its knobs moving together between two
 *    values. Macro 1 follows X, macro 2 follows Y (a slot's SWAP crosses them); a slot's DEPTH 1 / DEPTH 2 (-100..100 %)
 *    say how far each macro moves from the middle of its range.
 *  - The pad: tapping a square moves X and Y there (gliding) and plays the effects; tapping the lit square, or
 *    RELEASE, lets go: the effects fade out and delays and reverbs ring on. Turning X or Y (Q-Links) plays them too.
 *  - Routing: A > B, B > A, or A + B side by side. MIX blends the dry signal back in. OUTPUT is the level.
 *  - 256 presets (src/xy/xy_gen.h). Picking the preset that is picked changes nothing.
 *  - No log, nothing written to disk: the project keeps the state:
 *      "ZXY1|p=<preset>|o=<output>|x=<x>|y=<y>|mx=<mix>|g=<glide>|r=<route>|a=<module>,<swap>,<d1>,<d2>,<k0..k8>|b=..." */
#include "engine.h"
#include "fx.h"
#include "native.h"
#include "xy_gen.h"
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define NSLOT 2
#define TAIL_FRAMES (int)(8.0f * SR)
#define CLEAR_BUDGET (64u * 1024u)
#define NGROUP 6
#define NCELL 64
#define Q_HOLD_S 0.6f      /* MOMENTARY: a Q-Link turn of X or Y keeps the pad playing this long after the last turn */

typedef struct {
    slot_t ed, dsp;               /* the Z-Stomp effect, as edited and as heard */
    int mod;                      /* 0 off, 1..XY_NMOD (edited) */
    int sw, d1, d2;               /* swap, macro depths -100..100 */
    int nraw[9];                  /* a native module's knobs (edited) */
    float hnorm[9];
    /* audio side */
    int dmod;                     /* the module heard */
    float nv[9];                  /* a native module's knobs this block, after the macros */
    natst_t *ns;
    float cz[4];                  /* the speaker roll-off after an amp */
    int was_on;
    float gain;
    int swap;
    volatile uint8_t mem_want;
    volatile int mem_ready;
    float *mem_new[NGROUP], *mem_whole, *grp[NGROUP], *whole, *mem_gc[NGROUP];
} slotq_t;

typedef struct {
    slotq_t S[NSLOT];
    int preset, route, mix, glide, master;
    float x, y, xs, ys;           /* the pad as set, and as heard (gliding) */
    int engaged, cell;            /* playing; the lit square (0 none, 1..64) */
    int latch;                    /* 0 MOMENTARY: the pad plays while a finger is on it; 1 LATCH: it stays until RELEASE */
    int held;                     /* the square a finger is on (0 none) */
    uint64_t clock;               /* frames played */
    uint64_t q_until;             /* MOMENTARY: a Q-Link turn of X or Y plays the pad until this frame */
    float host_bpm, mg;
    unsigned rev;
    int kick_pending;
    pthread_t th; int th_ok;
    pthread_mutex_t fm; pthread_cond_t fc;
    int quit;
    char status[64];
    float dl[128], dr[128], al[128], ar[128];
} eng_t;

static int fx_index_of_id(uint32_t id) { for (int t = 1; t < FX_COUNT; t++) if (FX[t].id == id) return t; return 0; }
static int MODT[XY_NMOD + 1];     /* each module's effect table index (0 native) */
static pthread_once_t ONCE = PTHREAD_ONCE_INIT;
static void build_tables(void) { for (int m = 0; m < XY_NMOD; m++) MODT[m + 1] = XYM[m].native >= 0 ? 0 : fx_index_of_id(XYM[m].fxid); }
static inline void bump(eng_t *e) { __atomic_add_fetch(&e->rev, 1, __ATOMIC_RELAXED); }
static inline const xymod_t *modp(int m) { return m >= 1 && m <= XY_NMOD ? &XYM[m - 1] : NULL; }
static int knob_count(int m) { const xymod_t *d = modp(m); if (!d) return 0; return d->native >= 0 ? XYN[d->native].np : FX[MODT[m]].np; }
static int knob_max(int m, int k) { const xymod_t *d = modp(m); if (!d) return 1; return d->native >= 0 ? XYN[d->native].k[k].max : FX[MODT[m]].p[k].max; }
static const char *knob_name(int m, int k) { const xymod_t *d = modp(m); if (!d) return "-"; return d->native >= 0 ? XYN[d->native].k[k].name : FX[MODT[m]].p[k].name; }
static int knob_macro(int m, int k) {   /* which macro moves knob k: 0 none, 1, 2 */
    const xymod_t *d = modp(m);
    if (!d) return 0;
    for (int a = 0; a < 2; a++) for (int j = 0; j < d->nm[a]; j++) if (d->m[a][j].k == k) return a + 1;
    return 0;
}

/* ================================================================== modules and presets */
static void set_module(eng_t *e, int si, int m) {
    slotq_t *P = &e->S[si];
    m = m < 0 ? 0 : m > XY_NMOD ? XY_NMOD : m;
    P->mod = m;
    const xymod_t *d = modp(m);
    fx_set_type(&P->ed, d && d->native < 0 ? MODT[m] : 0);
    P->ed.on = 1;
    for (int k = 0; k < 9; k++) { P->hnorm[k] = -1.0f; P->nraw[k] = 0; }
    if (!d) return;
    if (d->native >= 0) for (int k = 0; k < XYN[d->native].np; k++) P->nraw[k] = XYN[d->native].k[k].def;
    for (int k = 0; k < 9; k++) if (d->base[k] >= 0) { if (d->native >= 0) P->nraw[k] = d->base[k]; else P->ed.raw[k] = d->base[k]; }
}
static void load_preset(eng_t *e, int p) {
    p = p < 0 ? 0 : p >= XY_NPRE ? XY_NPRE - 1 : p;
    const xypre_t *q = &XYP[p];
    e->preset = p;
    set_module(e, 0, q->a); set_module(e, 1, q->b);
    e->S[0].sw = q->asw; e->S[0].d1 = q->a1; e->S[0].d2 = q->a2;
    e->S[1].sw = q->bsw; e->S[1].d1 = q->b1; e->S[1].d2 = q->b2;
    e->route = q->route; e->mix = q->mix; e->glide = q->glide;
    e->x = q->x / 100.0f; e->y = q->y / 100.0f;
    e->engaged = 0; e->cell = 0; e->held = 0; e->q_until = 0;
    bump(e);
}
static int preset_edited(const eng_t *e) {
    const xypre_t *q = &XYP[e->preset];
    const slotq_t *A = &e->S[0], *B = &e->S[1];
    if (A->mod != q->a || B->mod != q->b || e->route != q->route || e->mix != q->mix || e->glide != q->glide) return 1;
    if (A->sw != q->asw || A->d1 != q->a1 || A->d2 != q->a2 || B->sw != q->bsw || B->d1 != q->b1 || B->d2 != q->b2) return 1;
    for (int s = 0; s < NSLOT; s++) {   /* a knob moved off its base */
        const slotq_t *P = &e->S[s]; const xymod_t *d = modp(P->mod);
        if (!d) continue;
        for (int k = 0; k < knob_count(P->mod); k++) {
            if (knob_macro(P->mod, k)) continue;
            int b = d->base[k] >= 0 ? d->base[k] : d->native >= 0 ? XYN[d->native].k[k].def : FX[MODT[P->mod]].p[k].def;
            if ((d->native >= 0 ? P->nraw[k] : P->ed.raw[k]) != b) return 1;
        }
    }
    return 0;
}
static int cell_of(float x, float y) {   /* 1..64, numbered like pads: 1 bottom left, 8 bottom right, 64 top right */
    int c = (int)(x * 8.0f), r = (int)(y * 8.0f);
    c = c < 0 ? 0 : c > 7 ? 7 : c; r = r < 0 ? 0 : r > 7 ? 7 : r;
    return r * 8 + c + 1;
}

/* ================================================================== worker: memory for the effects */
static float *alloc_floats(size_t n) {
    float *p = calloc(n, sizeof(float));
    if (p) for (size_t i = 0; i < n; i += 1024) ((volatile float *)p)[i] = 0.0f;
    return p;
}
static int slot_work(eng_t *e) {
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s];
        if (P->mem_want && !P->mem_ready) return 1;
        for (int g = 0; g < NGROUP; g++) if (P->mem_gc[g]) return 1;
    }
    return 0;
}
static void slot_do(eng_t *e) {
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s];
        float *gm[NGROUP];
        memcpy(gm, P->mem_gc, sizeof gm);
        memset(P->mem_gc, 0, sizeof P->mem_gc);
        pthread_mutex_unlock(&e->fm);
        for (int g = 0; g < NGROUP; g++) free(gm[g]);
        pthread_mutex_lock(&e->fm);
        uint8_t want = P->mem_want;
        if (want && !P->mem_ready) {
            pthread_mutex_unlock(&e->fm);
            float *nw[NGROUP] = {0}, *wh = NULL;
            int ok = 1;
            if (want & BUF_WHOLE) ok = (wh = alloc_floats(ARENA_FLOATS)) != NULL;
            else for (int g = 0; g < NGROUP; g++) if (want & (1 << g)) { nw[g] = alloc_floats(fx_group_floats(1 << g)); ok &= nw[g] != NULL; }
            pthread_mutex_lock(&e->fm);
            if (ok) { memcpy(P->mem_new, nw, sizeof nw); P->mem_whole = wh; P->mem_ready = 1; }
            else { for (int g = 0; g < NGROUP; g++) free(nw[g]); free(wh); snprintf(e->status, sizeof e->status, "Out of memory for this effect"); }
        }
    }
}
static void *worker(void *arg) {
    eng_t *e = arg;
    pthread_mutex_lock(&e->fm);
    while (!e->quit) {
        if (!slot_work(e)) {
            struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);
            ts.tv_nsec += 500000000L; if (ts.tv_nsec >= 1000000000L) { ts.tv_sec++; ts.tv_nsec -= 1000000000L; }
            pthread_cond_timedwait(&e->fc, &e->fm, &ts);
        }
        if (e->quit) break;
        slot_do(e);
    }
    pthread_mutex_unlock(&e->fm);
    return NULL;
}

/* ================================================================== create / destroy */
static void *eng_create(const char *data_dir) {
    (void)data_dir;
    pthread_once(&ONCE, build_tables);
    eng_t *e = calloc(1, sizeof *e);
    if (!e) return NULL;
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s];
        fx_slot_init(&P->dsp); P->dsp.index = s;
        fx_slot_init(&P->ed); P->ed.index = s;
        P->ns = calloc(1, sizeof(natst_t));
        if (!P->ns) { free(e->S[0].ns); free(e); return NULL; }
    }
    e->master = 100; e->host_bpm = 120.0f; e->mg = 1.0f;
    load_preset(e, 0);
    e->xs = e->x; e->ys = e->y;
    pthread_mutex_init(&e->fm, NULL);
    pthread_cond_init(&e->fc, NULL);
    e->th_ok = pthread_create(&e->th, NULL, worker, e) == 0;
    return e;
}
static void eng_destroy(void *inst) {
    eng_t *e = inst;
    if (!e) return;
    pthread_mutex_lock(&e->fm); e->quit = 1; pthread_cond_signal(&e->fc); pthread_mutex_unlock(&e->fm);
    if (e->th_ok) pthread_join(e->th, NULL);
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s];
        for (int g = 0; g < NGROUP; g++) { free(P->grp[g]); free(P->mem_new[g]); free(P->mem_gc[g]); }
        free(P->whole); free(P->mem_whole); free(P->ns);
    }
    pthread_mutex_destroy(&e->fm); pthread_cond_destroy(&e->fc);
    free(e);
}
static void eng_midi(void *inst, const uint8_t *msg, int len) { (void)inst; (void)msg; (void)len; }

/* ================================================================== keys */
enum { K_NONE, K_STATE, K_REV, K_LFOBPM, K_STATUS, K_MASTER, K_PRESET, K_PCAT, K_PNAME, K_PINFO, K_X, K_Y, K_MIX, K_GLIDE,
       K_ROUTE, K_TOUCH, K_RELEASE, K_CELL, K_XINFO, K_YINFO, K_MOD, K_SW, K_D1, K_D2, K_P, K_PN, K_MNAME, K_MCAT, K_MDESC,
       K_MAC, K_MSRC, K_KV, K_LATCH, K_PAD };
enum { SUF_NONE, SUF_DISPLAY, SUF_NAME, SUF_ON };
static int parse_key(const char *key, int *slot, int *arg, int *suf) {
    char k[40]; snprintf(k, sizeof k, "%s", key);
    size_t n = strlen(k);
    *slot = 0; *arg = 0; *suf = SUF_NONE;
    if (n > 8 && !strcmp(k + n - 8, "_display")) { *suf = SUF_DISPLAY; k[n - 8] = 0; }
    else if (n > 5 && !strcmp(k + n - 5, "_name")) { *suf = SUF_NAME; k[n - 5] = 0; }
    else if (n > 3 && !strcmp(k + n - 3, "_on")) { *suf = SUF_ON; k[n - 3] = 0; }
    static const struct { const char *k; int op; } G[] = {{"state", K_STATE}, {"display_rev", K_REV}, {"lfo_bpm", K_LFOBPM},
        {"status", K_STATUS}, {"master", K_MASTER}, {"preset", K_PRESET}, {"pcat", K_PCAT}, {"pname", K_PNAME}, {"pinfo", K_PINFO},
        {"x", K_X}, {"y", K_Y}, {"mix", K_MIX}, {"glide", K_GLIDE}, {"route", K_ROUTE}, {"touch", K_TOUCH}, {"release", K_RELEASE},
        {"xinfo", K_XINFO}, {"yinfo", K_YINFO}};
    for (unsigned i = 0; i < sizeof G / sizeof G[0]; i++) if (!strcmp(k, G[i].k)) return G[i].op;
    if (!strcmp(k, "latch")) return K_LATCH;
    if (!strncmp(k, "pad_", 4)) { int c = atoi(k + 4); if (c < 1 || c > NCELL) return K_NONE; *arg = c; return K_PAD; }
    if (!strncmp(k, "cell_", 5)) { int c = atoi(k + 5); if (c < 1 || c > NCELL) return K_NONE; *arg = c; return K_CELL; }
    if (k[0] == 'm' && (k[1] == 'a' || k[1] == 'b') && !k[2]) { *slot = k[1] - 'a'; return K_MOD; }
    if ((k[0] == 'a' || k[0] == 'b') && k[1] == '_') {   /* a_sw, a_d1, a_d2 */
        *slot = k[0] - 'a';
        if (!strcmp(k + 2, "sw")) return K_SW;
        if (!strcmp(k + 2, "d1")) return K_D1;
        if (!strcmp(k + 2, "d2")) return K_D2;
        return K_NONE;
    }
    if (k[0] == 's' && (k[1] == '1' || k[1] == '2') && k[2] == '_') {
        *slot = k[1] - '1';
        const char *r = k + 3;
        if (r[0] == 'p' && r[1] >= '1' && r[1] <= '9' && !r[2]) { *arg = r[1] - '1'; return K_P; }
        if (r[0] == 'p' && r[1] == 'n' && r[2] >= '1' && r[2] <= '9' && !r[3]) { *arg = r[2] - '1'; return K_PN; }
        if (r[0] == 'k' && r[1] == 'v' && r[2] >= '1' && r[2] <= '9' && !r[3]) { *arg = r[2] - '1'; return K_KV; }   /* knob in use */
        if (!strcmp(r, "mname")) return K_MNAME;
        if (!strcmp(r, "mcat")) return K_MCAT;
        if (!strcmp(r, "msrc")) return K_MSRC;
        if (!strcmp(r, "mac1")) { *arg = 0; return K_MAC; }
        if (!strcmp(r, "mac2")) { *arg = 1; return K_MAC; }
        if (r[0] == 'e' && r[1] >= '1' && r[1] <= '3' && !r[2]) { *arg = r[1] - '1'; return K_MDESC; }
    }
    return K_NONE;
}

/* ================================================================== state */
static void load_state(eng_t *e, const char *val) {
    if (strncmp(val, "ZXY1|", 5)) return;
    char *buf = strdup(val), *save = NULL;
    if (!buf) return;
    int pre = -1, eng = 0, held = 0;   /* 1.2: a latched (or held) pad comes back with the project */
    for (char *tok = strtok_r(buf + 5, "|", &save); tok; tok = strtok_r(NULL, "|", &save)) {
        char *eq = strchr(tok, '=');
        if (!eq) continue;
        *eq = 0;
        const char *k = tok, *v = eq + 1;
        if (!strcmp(k, "p")) pre = atoi(v);
        else if (!strcmp(k, "o")) e->master = (int)clampf((float)atoi(v), 0, 150);
        else if (!strcmp(k, "x")) e->x = clampf((float)atof(v), 0, 1);
        else if (!strcmp(k, "y")) e->y = clampf((float)atof(v), 0, 1);
        else if (!strcmp(k, "mx")) e->mix = (int)clampf((float)atoi(v), 0, 100);
        else if (!strcmp(k, "g")) e->glide = (int)clampf((float)atoi(v), 0, 100);
        else if (!strcmp(k, "r")) e->route = (int)clampf((float)atoi(v), 0, 2);
        else if (!strcmp(k, "l")) e->latch = atoi(v) ? 1 : 0;
        else if (!strcmp(k, "t")) { int en = 0, h = 0; sscanf(v, "%d,%d", &en, &h); eng = en ? 1 : 0; held = h >= 1 && h <= NCELL ? h : 0; }
        else if ((!strcmp(k, "a") || !strcmp(k, "b"))) {
            int s = k[0] - 'a', m = 0, sw = 0, d1 = 100, d2 = 100, x[9] = {0};
            int got = sscanf(v, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", &m, &sw, &d1, &d2, &x[0], &x[1], &x[2], &x[3], &x[4], &x[5], &x[6], &x[7], &x[8]);
            if (got < 4) continue;
            slotq_t *P = &e->S[s];
            if (m != P->mod) set_module(e, s, m);
            P->sw = sw ? 1 : 0; P->d1 = (int)clampf((float)d1, -100, 100); P->d2 = (int)clampf((float)d2, -100, 100);
            const xymod_t *d = modp(P->mod);
            for (int q = 0; d && q < knob_count(P->mod) && q < got - 4; q++) {
                int mx = knob_max(P->mod, q), xv = x[q] < 0 ? 0 : x[q] > mx ? mx : x[q];
                if (d->native >= 0) P->nraw[q] = xv; else { P->ed.raw[q] = xv; P->ed.fine[q] = -1.0f; }
            }
        }
    }
    if (pre >= 0) e->preset = pre >= XY_NPRE ? XY_NPRE - 1 : pre;
    e->engaged = eng; e->held = eng ? held : 0; e->q_until = 0;
    e->cell = e->engaged ? cell_of(e->x, e->y) : 0;
    free(buf);
    bump(e);
}
static int save_state(eng_t *e, char *buf, int len) {
    int n = snprintf(buf, len, "ZXY1|p=%d|o=%d|x=%.4f|y=%.4f|mx=%d|g=%d|r=%d|l=%d|t=%d,%d", e->preset, e->master, e->x, e->y, e->mix, e->glide, e->route, e->latch,
                 e->engaged, e->held);
    for (int s = 0; s < NSLOT && n < len; s++) {
        slotq_t *P = &e->S[s];
        const xymod_t *d = modp(P->mod);
        n += snprintf(buf + n, len - n, "|%c=%d,%d,%d,%d", 'a' + s, P->mod, P->sw, P->d1, P->d2);
        for (int q = 0; q < 9 && n < len; q++) n += snprintf(buf + n, len - n, ",%d", d && d->native >= 0 ? P->nraw[q] : P->ed.raw[q]);
    }
    return n < len ? n : 0;
}

/* ================================================================== set */
static void move_to(eng_t *e, float x, float y, int engage) {
    e->x = clampf(x, 0, 1); e->y = clampf(y, 0, 1);
    if (engage) e->engaged = 1;
    e->cell = e->engaged ? cell_of(e->x, e->y) : 0;
    bump(e);
}
static void eng_set(void *inst, const char *key, const char *val) {
    eng_t *e = inst;
    int s, a, suf;
    int op = parse_key(key, &s, &a, &suf);
    if (suf != SUF_NONE) return;
    float f = (float)atof(val);
    if (!(f == f)) f = 0;
    int iv = (int)lroundf(clampf(f, -1e6f, 1e6f));
    slotq_t *P = &e->S[s];
    switch (op) {
    case K_STATE: load_state(e, val); return;
    case K_LFOBPM: e->host_bpm = f; return;
    case K_MASTER: e->master = (int)clampf((float)iv, 0, 150); return;
    case K_PRESET: { int p = iv < 0 ? 0 : iv >= XY_NPRE ? XY_NPRE - 1 : iv; if (p != e->preset) load_preset(e, p); return; }
    case K_PCAT: {
        int c = iv < 0 ? 0 : iv >= XY_NCAT ? XY_NCAT - 1 : iv;
        if (c != XYP[e->preset].cat) for (int p = 0; p < XY_NPRE; p++) if (XYP[p].cat == c) { load_preset(e, p); break; }
        return;
    }
    case K_X: case K_Y:   /* a Q-Link turn plays the pad (MOMENTARY: for as long as it keeps turning) */
        if (fabsf(f - (op == K_X ? e->x : e->y)) <= 1e-4f) return;
        move_to(e, op == K_X ? f : e->x, op == K_Y ? f : e->y, 1);
        if (!e->latch && !e->held) e->q_until = e->clock + (uint64_t)(Q_HOLD_S * SR);
        return;
    case K_LATCH: {
        int l = iv ? 1 : 0;
        if (l == e->latch) return;
        e->latch = l;
        if (!l && !e->held && e->engaged) { e->engaged = 0; e->cell = 0; e->q_until = 0; }   /* MOMENTARY again: nothing touched */
        bump(e);
        return;
    }
    case K_PAD: {
        /* a pad square is a button whose skin handle is ResetOnGestureEnd/Parameter N (MPC Plugin SDK): the MPC sets it
         * to 1 when the finger goes down and back to 0 when it lifts */
        if (f > 0.5f) {
            if (e->held == a && e->engaged) return;   /* a repeat of the same touch */
            e->held = a; e->q_until = 0;
            int c = a - 1;
            move_to(e, ((c % 8) + 0.5f) / 8.0f, ((c / 8) + 0.5f) / 8.0f, 1);   /* LATCH: the lit square stays lit */
        } else if (e->held == a) {
            e->held = 0;
            if (!e->latch && e->engaged) { e->engaged = 0; e->cell = 0; bump(e); }   /* MOMENTARY: let go; delays and reverbs ring out */
            else bump(e);
        }
        return;
    }
    case K_MIX: e->mix = (int)clampf((float)iv, 0, 100); return;
    case K_GLIDE: e->glide = (int)clampf((float)iv, 0, 100); return;
    case K_ROUTE: e->route = (int)clampf((float)iv, 0, 2); return;
    case K_RELEASE: if (f > 0.5f && e->engaged) { e->engaged = 0; e->cell = 0; e->held = 0; e->q_until = 0; bump(e); } return;
    case K_CELL: return;   /* 1.1: the squares only show where the pad is; the pad_N buttons over them play it */
    case K_MOD: { int m = iv < 0 ? 0 : iv > XY_NMOD ? XY_NMOD : iv; if (m != P->mod) { set_module(e, s, m); bump(e); } return; }
    case K_SW: P->sw = iv ? 1 : 0; bump(e); return;
    case K_D1: P->d1 = (int)clampf((float)iv, -100, 100); return;
    case K_D2: P->d2 = (int)clampf((float)iv, -100, 100); return;
    case K_P: {
        if (a >= knob_count(P->mod) || knob_macro(P->mod, a)) return;   /* the pad moves that one */
        int mx = knob_max(P->mod, a);
        float nrm = clampf(f, 0, 1);
        if (modp(P->mod)->native >= 0) P->nraw[a] = (int)lroundf(nrm * mx);
        else { P->ed.raw[a] = (int)lroundf(nrm * mx); P->ed.fine[a] = nrm; }
        P->hnorm[a] = nrm;
        return;
    }
    default: return;
    }
}

/* ================================================================== get */
/* a pad-driven knob's value where the pad was put (not where the glide has got to): what the screen and the host read */
static float macro_at(const eng_t *e, const slotq_t *P, int k) {
    const xymod_t *d = modp(P->mod);
    for (int m = 0; m < 2; m++) for (int j = 0; j < d->nm[m]; j++) if (d->m[m][j].k == k) {
        float ax = (m ^ P->sw) ? e->y : e->x, dep = (m ? P->d2 : P->d1) / 100.0f;
        float t = clampf(0.5f + (ax - 0.5f) * dep, 0, 1);
        return d->m[m][j].lo + (d->m[m][j].hi - d->m[m][j].lo) * t;
    }
    return 0;
}
static int knob_text(eng_t *e, int s, int k, char *buf, int len) {
    slotq_t *P = &e->S[s];
    const xymod_t *d = modp(P->mod);
    if (!d || k >= knob_count(P->mod)) return snprintf(buf, len, " ");
    int mac = knob_macro(P->mod, k);
    if (d->native >= 0) {
        float v = mac ? macro_at(e, P, k) : (float)P->nraw[k];
        return nat_text(d->native, k, v, buf, len);
    }
    slot_t tmp = P->ed;
    if (mac) { float v = macro_at(e, P, k); int mx = knob_max(P->mod, k); tmp.raw[k] = (int)lroundf(v); tmp.fine[k] = mx ? v / mx : 0; }
    fx_knob_text(&tmp, k, e->host_bpm > 20 ? e->host_bpm : 120.0f, buf, len);
    return buf[0] ? (int)strlen(buf) : snprintf(buf, len, " ");
}
static int axis_text(eng_t *e, int ax, char *buf, int len) {   /* "CUTOFF  +  REPEATS": what this axis moves */
    char t[2][24]; int nt = 0;
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s]; const xymod_t *d = modp(P->mod);
        if (!d) continue;
        int mac = (ax ^ P->sw);   /* 0 macro 1, 1 macro 2 */
        if ((mac ? P->d2 : P->d1) == 0) continue;
        snprintf(t[nt++], sizeof t[0], "%s", mac ? d->yname : d->xname);
    }
    if (!nt) return snprintf(buf, len, "nothing");
    return nt == 1 ? snprintf(buf, len, "%s", t[0]) : snprintf(buf, len, "%s + %s", t[0], t[1]);
}
static int eng_get(void *inst, const char *key, char *buf, int len) {
    eng_t *e = inst;
    if (len > 0) buf[0] = 0;
    int s, a, suf;
    int op = parse_key(key, &s, &a, &suf);
    if (suf == SUF_ON && op != K_CELL) return 0;
    slotq_t *P = &e->S[s];
    const xymod_t *d = modp(P->mod);
    switch (op) {
    case K_REV: return suf ? 0 : snprintf(buf, len, "%u", e->rev);
    case K_STATE: return suf ? 0 : save_state(e, buf, len);
    case K_STATUS: return suf ? 0 : snprintf(buf, len, "%s", e->status[0] ? e->status : " ");
    case K_MASTER: return suf ? 0 : snprintf(buf, len, "%d", e->master);
    case K_PRESET:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", XYP[e->preset].name);
        return suf ? 0 : snprintf(buf, len, "%d", e->preset);
    case K_PCAT: return suf ? 0 : snprintf(buf, len, "%d", XYP[e->preset].cat);
    case K_PNAME: return suf ? 0 : snprintf(buf, len, "%s%s", XYP[e->preset].name, preset_edited(e) ? " *" : "");
    case K_PINFO: {
        if (suf) return 0;
        int c = XYP[e->preset].cat, first = 0, n = 0;
        for (int p = 0; p < XY_NPRE; p++) if (XYP[p].cat == c) { if (!n) first = p; n++; }
        return snprintf(buf, len, "%03d  %s %d/%d", e->preset + 1, XY_CAT[c], e->preset - first + 1, n);
    }
    case K_X: case K_Y: {
        float v = op == K_X ? e->x : e->y;
        if (suf == SUF_NAME) { char t[48]; axis_text(e, op == K_Y, t, sizeof t); return snprintf(buf, len, "%s %s", op == K_X ? "X" : "Y", t); }
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%d", (int)lroundf(v * 100.0f));
        return snprintf(buf, len, "%.5f", v);
    }
    case K_XINFO: case K_YINFO: return suf ? 0 : axis_text(e, op == K_YINFO, buf, len);
    case K_MIX: return suf ? 0 : snprintf(buf, len, "%d", e->mix);
    case K_GLIDE: return suf ? 0 : snprintf(buf, len, "%d", e->glide);
    case K_ROUTE: return suf ? 0 : snprintf(buf, len, "%d", e->route);
    case K_TOUCH: return suf ? 0 : snprintf(buf, len, "%d", e->engaged);
    case K_LATCH: return suf ? 0 : snprintf(buf, len, "%d", e->latch);
    case K_PAD: return suf ? 0 : snprintf(buf, len, "%d", e->held == a);
    case K_RELEASE: return suf ? 0 : snprintf(buf, len, "0");
    case K_CELL:
        if (suf == SUF_ON) return snprintf(buf, len, "%d", e->engaged && e->cell == a);
        return suf ? 0 : snprintf(buf, len, " ");
    case K_MOD:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", d ? d->name : "OFF");
        return suf ? 0 : snprintf(buf, len, "%d", P->mod);
    case K_SW: return suf ? 0 : snprintf(buf, len, "%d", P->sw);
    case K_KV: return suf ? 0 : snprintf(buf, len, "%d", a < knob_count(P->mod) ? 1 : 0);
    case K_D1: case K_D2: return suf ? 0 : snprintf(buf, len, "%d", op == K_D1 ? P->d1 : P->d2);
    case K_MNAME: return suf ? 0 : snprintf(buf, len, "%s", d ? d->name : "OFF");
    case K_MCAT: return suf ? 0 : snprintf(buf, len, "%s", d ? d->cat : " ");
    case K_MSRC:
        if (suf) return 0;
        if (!d) return snprintf(buf, len, "Pick a module");
        return d->native >= 0 ? snprintf(buf, len, "Built for Z-XY Pad") : snprintf(buf, len, "From Z-Stomp: %s", FX[MODT[P->mod]].name);
    case K_MAC: {
        if (suf) return 0;
        if (!d) return snprintf(buf, len, " ");
        int dep = a ? P->d2 : P->d1;
        (void)dep;
        return snprintf(buf, len, "%s on %s", a ? d->yname : d->xname, (a ^ P->sw) ? "Y" : "X");
    }
    case K_MDESC: {
        if (suf) return 0;
        if (!d) return snprintf(buf, len, " ");
        const char *t = d->desc; for (int i = 0; i < a && t; i++) { t = strchr(t, '\n'); if (t) t++; }
        if (!t) return snprintf(buf, len, " ");
        const char *nl = strchr(t, '\n'); int l = nl ? (int)(nl - t) : (int)strlen(t);
        return l ? snprintf(buf, len, "%.*s", l, t) : snprintf(buf, len, " ");
    }
    case K_PN: return suf ? 0 : a < knob_count(P->mod) ? snprintf(buf, len, "%s%s", knob_name(P->mod, a), knob_macro(P->mod, a) == 1 ? (P->sw ? " (Y)" : " (X)") : knob_macro(P->mod, a) == 2 ? (P->sw ? " (X)" : " (Y)") : "") : snprintf(buf, len, " ");
    case K_P: {
        int k = a < knob_count(P->mod) ? a : -1;
        if (suf == SUF_NAME) return snprintf(buf, len, "%s %s", s ? "B" : "A", k < 0 ? "-" : knob_name(P->mod, k));
        if (suf == SUF_DISPLAY) return knob_text(e, s, a, buf, len);
        if (k < 0) return snprintf(buf, len, "0");
        int mx = knob_max(P->mod, k), raw;
        if (knob_macro(P->mod, k)) {   /* the pad's value */
            float v = macro_at(e, P, k);
            if (d->native < 0) v = (float)lroundf(v);
            return snprintf(buf, len, "%.5f", mx ? clampf(v / mx, 0, 1) : 0.0f);
        }
        raw = d->native >= 0 ? P->nraw[k] : P->ed.raw[k];
        float h = P->hnorm[k];
        float v = h >= 0 && h <= 1 && mx && (int)lroundf(h * mx) == raw ? h : mx ? (float)raw / mx : 0.0f;
        return snprintf(buf, len, "%.5f", v);
    }
    default: return 0;
    }
}

/* ================================================================== audio */
static uint8_t missing_mem(const slotq_t *P) {
    uint8_t need = fx_need(P->ed.type), have = P->dsp.have;
    if (need & BUF_WHOLE) return have & BUF_WHOLE ? 0 : BUF_WHOLE;
    if (have & BUF_WHOLE) return 0;
    return (uint8_t)(need & ~have & 63);
}
static void take_type(slotq_t *P) {   /* the new module, after the old one faded out (fm held) */
    slot_t *u = &P->ed, *d = &P->dsp;
    if (P->mem_ready) {
        if (P->mem_whole) {
            for (int g = 0; g < NGROUP; g++) { P->mem_gc[g] = P->grp[g]; P->grp[g] = NULL; }
            P->whole = P->mem_whole; P->mem_whole = NULL;
            d->have = 0;
            fx_attach_whole(d, P->whole);
        } else for (int g = 0; g < NGROUP; g++) if (P->mem_new[g]) { P->grp[g] = P->mem_new[g]; P->mem_new[g] = NULL; fx_attach(d, 1 << g, P->grp[g]); }
        P->mem_want = 0; P->mem_ready = 0;
    }
    uint8_t miss = missing_mem(P);
    if (miss) { P->mem_want = miss; P->swap = 1; P->gain = 0.0f; return; }
    fx_set_type(d, u->type);
    memcpy(d->raw, u->raw, sizeof d->raw);
    memcpy(d->fine, u->fine, sizeof d->fine);
    d->on = u->on; d->tail_left = 0;
    P->dmod = P->mod;
    memset(P->ns->f, 0, sizeof P->ns->f); memset(P->ns->iso, 0, sizeof P->ns->iso);
    P->was_on = 0;
    P->gain = 0.0f; P->swap = 0;
}
static int take_type_locked(eng_t *e, slotq_t *P) {
    if (pthread_mutex_trylock(&e->fm)) return 0;
    take_type(P);
    pthread_mutex_unlock(&e->fm);
    return 1;
}
/* the macros: the pad's position into the knobs heard this block */
static void apply_macros(eng_t *e, slotq_t *P) {
    const xymod_t *d = modp(P->dmod);
    if (!d) return;
    if (d->native >= 0) for (int k = 0; k < 9; k++) P->nv[k] = (float)P->nraw[k];
    for (int m = 0; m < 2; m++) {
        float ax = (m ^ P->sw) ? e->ys : e->xs, dep = (m ? P->d2 : P->d1) / 100.0f;
        float t = clampf(0.5f + (ax - 0.5f) * dep, 0, 1);
        for (int j = 0; j < d->nm[m]; j++) {
            const xymap_t *mp = &d->m[m][j];
            float v = mp->lo + (mp->hi - mp->lo) * t;
            if (d->native >= 0) { P->nv[mp->k] = v; continue; }
            int mx = FX[P->dsp.type].p[mp->k].max;
            if (mx <= 0) continue;
            P->dsp.raw[mp->k] = (int)lroundf(v);
            P->dsp.fine[mp->k] = v / mx;
        }
    }
}
static void run_slot(eng_t *e, slotq_t *P, float *L, float *R, int n, fxctx_t *c) {
    slot_t *s = &P->dsp;
    const xymod_t *d = modp(P->dmod);
    int nat = d && d->native >= 0 ? d->native : -1;
    if (s->type && fx_settle(s, CLEAR_BUDGET)) { P->gain = 0; s->tail_left = 0; return; }
    if (!s->type && nat < 0) { P->gain = 0; s->tail_left = 0; return; }
    int on = e->engaged && !P->swap && P->mod != 0;
    float target = on ? 1.0f : 0.0f;
    int active = on || P->gain > 0.0f;
    float wl[128], wr[128];
    if (active) {
        int reset = on && !P->was_on;
        P->was_on = on;
        memcpy(wl, L, sizeof(float) * n); memcpy(wr, R, sizeof(float) * n);
        if (nat >= 0) nat_run(nat, P->ns, P->nv, wl, wr, n, c->bpm, reset);
        else { s->on = 1; fx_run(s, wl, wr, n, c); }
        if (d && d->trim != 1.0f) for (int j = 0; j < n; j++) { wl[j] *= d->trim; wr[j] *= d->trim; }
        if (d && d->cab) {   /* an amp: a speaker's roll-off after it */
            float *z = P->cz;
            for (int j = 0; j < n; j++) {
                z[0] += 0.45f * (wl[j] - z[0]); z[1] += 0.45f * (z[0] - z[1]); wl[j] = z[1];
                z[2] += 0.45f * (wr[j] - z[2]); z[3] += 0.45f * (z[2] - z[3]); wr[j] = z[3];
            }
        }
        float g = P->gain, step = 1.0f / (0.012f * SR);
        for (int j = 0; j < n; j++) {
            g += target > g ? step : -step; g = clampf(g, 0, 1);
            float gs = g * g * (3.0f - 2.0f * g);
            L[j] += (wl[j] - L[j]) * gs; R[j] += (wr[j] - R[j]) * gs;
        }
        P->gain = g;
        if (!on && g <= 0.0f) s->tail_left = s->type && fx_has_tail(s) ? TAIL_FRAMES : 0;
    } else {
        P->was_on = 0;
        if (s->type && s->tail_left > 0) {   /* let go: a delay or reverb rings out */
            memset(wl, 0, sizeof(float) * n); memset(wr, 0, sizeof(float) * n);
            fx_run(s, wl, wr, n, c);
            for (int j = 0; j < n; j++) { L[j] += wl[j]; R[j] += wr[j]; }
            s->tail_left -= n;
        }
    }
}
static void process_block(eng_t *e, float *L, float *R, int n) {
    int want_worker = 0;
    e->clock += (uint64_t)n;
    if (e->q_until && e->clock > e->q_until) {   /* MOMENTARY: the Q-Link stopped turning */
        e->q_until = 0;
        if (!e->latch && !e->held && e->engaged) { e->engaged = 0; e->cell = 0; bump(e); }
    }
    for (int i = 0; i < NSLOT; i++) {
        slotq_t *P = &e->S[i];
        slot_t *u = &P->ed, *d = &P->dsp;
        if (u->type != d->type || P->mod != P->dmod) {
            uint8_t miss = missing_mem(P);
            if (miss && !P->mem_ready) { if (P->mem_want != miss) { P->mem_want = miss; want_worker = 1; } }
            if ((d->type || modp(P->dmod)) && P->gain > 0.0f) P->swap = 1;
            else if (!(miss && !P->mem_ready) && !take_type_locked(e, P)) P->swap = 1;
        } else if (!P->swap) {
            memcpy(d->raw, u->raw, sizeof d->raw);
            memcpy(d->fine, u->fine, sizeof d->fine);
        }
    }
    if (want_worker) e->kick_pending = 1;
    if (e->kick_pending && pthread_mutex_trylock(&e->fm) == 0) { pthread_cond_signal(&e->fc); pthread_mutex_unlock(&e->fm); e->kick_pending = 0; }
    /* the pad glides to where it was set */
    float tau = 0.003f + (e->glide / 100.0f) * (e->glide / 100.0f) * 1.2f, a = 1.0f - expf(-(float)n / (tau * SR));
    e->xs += a * (e->x - e->xs); e->ys += a * (e->y - e->ys);
    for (int i = 0; i < NSLOT; i++) if (!e->S[i].swap) apply_macros(e, &e->S[i]);

    fxctx_t c = {e->host_bpm > 20 ? e->host_bpm : 120.0f, NULL, NULL, 0};
    memcpy(e->dl, L, sizeof(float) * n); memcpy(e->dr, R, sizeof(float) * n);
    if (e->route == 2) {   /* A + B side by side */
        memcpy(e->al, L, sizeof(float) * n); memcpy(e->ar, R, sizeof(float) * n);
        run_slot(e, &e->S[0], e->al, e->ar, n, &c);
        run_slot(e, &e->S[1], L, R, n, &c);
        for (int j = 0; j < n; j++) { L[j] = 0.5f * (L[j] + e->al[j]); R[j] = 0.5f * (R[j] + e->ar[j]); }   /* (released: dry + dry) */
    } else {
        int first = e->route == 1 ? 1 : 0;
        run_slot(e, &e->S[first], L, R, n, &c);
        run_slot(e, &e->S[1 - first], L, R, n, &c);
    }
    for (int i = 0; i < NSLOT; i++) {
        slotq_t *P = &e->S[i];
        if (P->swap && P->gain <= 0.0f && (!missing_mem(P) || P->mem_ready)) take_type_locked(e, P);
    }
    float wet = e->mix / 100.0f, mg0 = e->mg, mg1 = e->master / 100.0f, dmg = (mg1 - mg0) / n;
    for (int j = 0; j < n; j++) {
        float mg = mg0 + dmg * (j + 1);
        float l = (e->dl[j] + (L[j] - e->dl[j]) * wet) * mg, r = (e->dr[j] + (R[j] - e->dr[j]) * wet) * mg;
        union { float f; uint32_t u; } ul = {l}, ur = {r};
        if ((ul.u & 0x7f800000u) == 0x7f800000u) l = 0;
        if ((ur.u & 0x7f800000u) == 0x7f800000u) r = 0;
        if (fabsf(l) > 0.8f) l = (l > 0 ? 1.0f : -1.0f) * (0.8f + 0.2f * softclip((fabsf(l) - 0.8f) * 5.0f));
        if (fabsf(r) > 0.8f) r = (r > 0 ? 1.0f : -1.0f) * (0.8f + 0.2f * softclip((fabsf(r) - 0.8f) * 5.0f));
        L[j] = l; R[j] = r;
    }
    e->mg = mg1;
}
static inline int16_t to16(float f) { f *= 32767.0f; return f > 32767.0f ? 32767 : f < -32768.0f ? -32768 : (int16_t)lrintf(f); }
static void denormals_off(void) {
#if defined(__aarch64__)
    uint64_t r; __asm__ volatile("mrs %0, fpcr" : "=r"(r)); r |= 1u << 24; __asm__ volatile("msr fpcr, %0" ::"r"(r));
#elif defined(__arm__) && defined(__ARM_FP)
    uint32_t r; __asm__ volatile("vmrs %0, fpscr" : "=r"(r)); r |= 1u << 24; __asm__ volatile("vmsr fpscr, %0" ::"r"(r));
#elif defined(__SSE__) || defined(__x86_64__)
    uint32_t r; __asm__ volatile("stmxcsr %0" : "=m"(r)); r |= 0x8040; __asm__ volatile("ldmxcsr %0" ::"m"(r));
#endif
}
static void eng_process(void *inst, const int16_t *in, int16_t *out, int frames) {
    eng_t *e = inst;
    denormals_off();
    float L[128], R[128];
    for (int off = 0; off < frames; off += 128) {
        int n = frames - off > 128 ? 128 : frames - off;
        for (int j = 0; j < n; j++) { L[j] = in[2 * (off + j)] * (1.0f / 32768.0f); R[j] = in[2 * (off + j) + 1] * (1.0f / 32768.0f); }
        process_block(e, L, R, n);
        for (int j = 0; j < n; j++) { out[2 * (off + j)] = to16(L[j]); out[2 * (off + j) + 1] = to16(R[j]); }
    }
}
static void eng_render(void *inst, int16_t *out, int frames) { (void)inst; memset(out, 0, sizeof(int16_t) * 2 * frames); }
static const mpc_engine_t ENGINE = {eng_create, eng_destroy, eng_midi, eng_set, eng_get, eng_render, eng_process, NULL};
const mpc_engine_t *mpc_engine(void) { return &ENGINE; }
