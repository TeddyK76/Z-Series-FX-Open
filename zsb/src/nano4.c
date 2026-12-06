/* nano4.c -- Z-FX-Nano-4 1.0: FOUR effects in a row and 300 built-in chains, every Z-Stomp module. Z-FX-Nano's engine
 * (src/nano.c) with four slots: no patch files, no log, no bypass of its own, no Loop, and nothing is ever written to
 * disk -- what the plugin holds lives in the host's project (the state string) and nowhere else.
 *
 *  - The chains (src/factory_n4.h, from tools/presets_n4.py) are compiled in and read only; number 0 is "Empty" (a new
 *    instance passes audio untouched). Picking one sets the four
 *    slots; after that the slots are the user's. Picking the chain that is already picked changes nothing, so a host
 *    that re-asserts the number it remembers never undoes an edit.
 *  - Each slot: the effect as edited (screen side) and as heard (audio side), its nine knobs, its fade, its memory, its
 *    IR / NAM model. Memory, IRs and models come from the worker thread (read only), as in Z-FX-Nano.
 *  - An amp straight into a CabIR slot runs at line level (as in Z-Quad).
 *  - The state a project saves: "ZN4|p=<chain>|m=<output>|s=<effect id>,<on>,<v0..v8>;" x 4. */
#include "engine.h"
#include "fx.h"
#include "ir.h"
#include "nam.h"
#include "factory_n4.h"
#include <dirent.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define NSLOT 4
#define MAXFILES 199
#define TAIL_FRAMES (int)(8.0f * SR)
#define NV (FX_VISIBLE - 2)            /* the modules on the selector: FX[1..] without Loop (1.0.2: the MPC loops itself) */
#define CLEAR_BUDGET (64u * 1024u)
#define NGROUP 6

typedef struct { char path[320]; char name[48]; } fent_t;

typedef struct {
    slot_t ed;                     /* as edited */
    float hnorm[9];                /* the host's exact knob positions */
    slot_t dsp;                    /* as heard */
    float gain;
    int swap;
    volatile uint8_t mem_want;
    volatile int mem_ready;
    float *mem_new[NGROUP], *mem_whole, *grp[NGROUP], *whole, *mem_gc[NGROUP];
    volatile int ir_want;          /* 1000 + cab, 2000 + space, 3000 + NAM model, 0 none */
    int ir_load;
    ir_kernel_t *ir_pk[2], *ir_gk[2];
    nam_model_t *nm_pk, *nm_gk;
    float ir_pinfo[3];
    int ir_pcode;
    char ir_pname[48], ir_name[48];
    volatile int ir_pready;
} slotq_t;

typedef struct {
    slotq_t S[NSLOT];
    int master, preset;
    float master_f, host_bpm, mg;
    unsigned rev;
    int kick_pending;
    pthread_t th; int th_ok;
    pthread_mutex_t fm; pthread_cond_t fc;
    int quit, req_scan;
    char data_dir[400];
    fent_t *ir_list, *rv_list, *nm_list;
    volatile int n_ir, n_rv, n_nam;
    char status[64];
} eng_t;

/* ================================================================== tables */
static int LOOP_T = FX_COUNT;
static int8_t TNUM_K[FX_COUNT];
static int16_t TNUM_N[CAT_COUNT], TWIN[FX_COUNT];
typedef struct { uint32_t id; int16_t t; } idx_t;
static idx_t BYID[FX_COUNT];
static int cmp_id(const void *a, const void *b) { uint32_t x = ((const idx_t *)a)->id, y = ((const idx_t *)b)->id; return x < y ? -1 : x > y; }
static int twin_slow(int t) {   /* a hidden variant plays as its browsable module */
    if (t <= 0 || t >= FX_COUNT) return 0;
    if (t < FX_VISIBLE) return t;
    for (int i = 1; i < FX_VISIBLE; i++)
        if (FX[i].fam == FX[t].fam && FX[i].flav == FX[t].flav && !strncmp(FX[i].name, FX[t].name, 6)) return i;
    return t;
}

enum { K_NONE, K_STATE, K_REV, K_MASTER, K_LFOBPM, K_RESCAN, K_STATUS,
       K_PRESET, K_PCAT, K_PRNAME, K_PRINFO, K_SEL, K_PARAM, K_NAME, K_INFO, K_CAT, K_NUM, K_TNUM, K_LED, K_TG, K_TF, K_DESC, K_PNAME, K_IR };
enum { SUF_NONE, SUF_DISPLAY, SUF_NAME };
typedef struct { char key[24]; uint8_t op, slot, arg; } kent_t;
#define KH 1024
static kent_t KTAB[KH];
static uint32_t khash(const char *s, int n) { uint32_t h = 2166136261u; for (int i = 0; i < n; i++) h = (h ^ (uint8_t)s[i]) * 16777619u; return h; }
static void kadd(const char *k, int op, int slot, int arg) {
    uint32_t i = khash(k, (int)strlen(k)) & (KH - 1);
    while (KTAB[i].key[0]) i = (i + 1) & (KH - 1);
    snprintf(KTAB[i].key, sizeof KTAB[i].key, "%s", k);
    KTAB[i].op = (uint8_t)op; KTAB[i].slot = (uint8_t)slot; KTAB[i].arg = (uint8_t)arg;
}
static const kent_t *klook(const char *k, int n) {
    if (n <= 0 || n >= 24) return NULL;
    for (uint32_t i = khash(k, n) & (KH - 1); KTAB[i].key[0]; i = (i + 1) & (KH - 1))
        if (!strncmp(KTAB[i].key, k, n) && !KTAB[i].key[n]) return &KTAB[i];
    return NULL;
}
static const kent_t *key_of(const char *key, int *suf) {
    int n = (int)strlen(key);
    *suf = SUF_NONE;
    const kent_t *x = klook(key, n);
    if (x) return x;
    if (n > 8 && !strcmp(key + n - 8, "_display")) { *suf = SUF_DISPLAY; n -= 8; }
    else if (n > 5 && !strcmp(key + n - 5, "_name")) { *suf = SUF_NAME; n -= 5; }
    return klook(key, n);
}
static pthread_once_t ONCE = PTHREAD_ONCE_INIT;
static void build_tables(void) {
    for (int t = 1; t < FX_VISIBLE; t++) if (FX[t].fam == FAM_LOOPER) LOOP_T = t;
    for (int t = 1; t < FX_VISIBLE; t++) if (t != LOOP_T) TNUM_K[t] = (int8_t)(++TNUM_N[FX[t].cat] > 127 ? 127 : TNUM_N[FX[t].cat]);
    for (int t = 0; t < FX_COUNT; t++) { TWIN[t] = (int16_t)twin_slow(t); BYID[t].id = FX[t].id; BYID[t].t = (int16_t)t; }
    qsort(BYID, FX_COUNT, sizeof BYID[0], cmp_id);
    static const struct { const char *k; int op; } G[] = {{"state", K_STATE}, {"display_rev", K_REV}, {"master", K_MASTER},
        {"lfo_bpm", K_LFOBPM}, {"rescan", K_RESCAN}, {"status", K_STATUS},
        {"preset", K_PRESET}, {"pcat", K_PCAT}, {"pname", K_PRNAME}, {"pinfo", K_PRINFO}};
    for (unsigned i = 0; i < sizeof G / sizeof G[0]; i++) kadd(G[i].k, G[i].op, 0, 0);
    static const struct { const char *k; int op; } P[] = {{"sel", K_SEL}, {"name", K_NAME},
        {"info", K_INFO}, {"cat", K_CAT}, {"tnum", K_TNUM}, {"num", K_NUM}, {"led", K_LED}, {"tg", K_TG}, {"tf", K_TF}, {"ir", K_IR}};
    char k[24];
    for (int s = 0; s < NSLOT; s++) {
        for (unsigned i = 0; i < sizeof P / sizeof P[0]; i++) { snprintf(k, sizeof k, "s%d_%s", s + 1, P[i].k); kadd(k, P[i].op, s, 0); }
        for (int j = 0; j < 9; j++) {
            snprintf(k, sizeof k, "s%d_p%d", s + 1, j + 1); kadd(k, K_PARAM, s, j);
            snprintf(k, sizeof k, "s%d_pn%d", s + 1, j + 1); kadd(k, K_PNAME, s, j);
        }
        for (int j = 0; j < 4; j++) { snprintf(k, sizeof k, "s%d_e%d", s + 1, j + 1); kadd(k, K_DESC, s, j); }
    }
}
static int fx_index_of_id(uint32_t id) {
    if (!id) return 0;
    int lo = 0, hi = FX_COUNT - 1;
    while (lo <= hi) { int m = (lo + hi) >> 1; if (BYID[m].id == id) return BYID[m].t; if (BYID[m].id < id) lo = m + 1; else hi = m - 1; }
    return -1;
}

/* ================================================================== helpers */
static inline void bump(eng_t *e) { __atomic_add_fetch(&e->rev, 1, __ATOMIC_RELAXED); }
/* the selector counts the modules without Loop: option <-> effect table index */
static inline int opt_of_type(int t) { return t > 0 && t < FX_VISIBLE && t != LOOP_T ? (t > LOOP_T ? t - 1 : t) : 0; }
static inline int type_of_opt(int o) { return o >= LOOP_T ? o + 1 : o; }
static const char *root_dir(const eng_t *e) { return e->data_dir[0] ? e->data_dir : "/sdcard/ZFXNano4"; }
static int ir_code(const slot_t *s) {   /* the IR / model a slot's effect asks for */
    int fam = FX[s->type].fam;
    if (fam == FAM_CAB) { int k = s->ri[R_DEPTH2]; return k >= 0 ? 1001 + s->raw[k] : 1001; }
    if (fam == FAM_RIG) { int k = s->ri[R_IRSEL]; return k >= 0 && s->raw[k] > 0 ? 1000 + s->raw[k] : 0; }
    if (fam == FAM_IRVERB) { int k = s->ri[R_IRSEL]; return k >= 0 ? 2001 + s->raw[k] : 2001; }
    if (fam == FAM_NAM) { int k = s->ri[R_IRSEL]; return k >= 0 ? 3001 + s->raw[k] : 3001; }
    return 0;
}
static void set_type(eng_t *e, int i, int t) {
    if (t < 0 || t >= FX_COUNT || (FX[t].fam == FAM_NAM && t >= FX_VISIBLE) || FX[t].fam == FAM_LOOPER) t = 0;
    t = t > 0 ? TWIN[t] : 0;
    fx_set_type(&e->S[i].ed, t);
    e->S[i].ed.on = t != 0;
    for (int k = 0; k < 9; k++) e->S[i].hnorm[k] = -1.0f;
}
/* ---- the built-in chains */
static int preset_cat(int p) { int c = 0; while (c < N4_NCAT - 1 && p >= N4_FIRST[c + 1]) c++; return c; }
static int preset_type(int p, int s) {   /* the effect a chain puts in slot s (table index), as set_type would take it */
    if (s >= N4P[p].n) return 0;
    int t = fx_index_of_id(N4P[p].fx[s].id);
    if (t <= 0 || (FX[t].fam == FAM_NAM && t >= FX_VISIBLE) || FX[t].fam == FAM_LOOPER) return 0;
    return TWIN[t];
}
static inline int preset_val(int p, int s, int t, int q) { int x = N4P[p].fx[s].v[q]; return x < 0 ? 0 : x > FX[t].p[q].max ? FX[t].p[q].max : x; }
static void load_preset(eng_t *e, int p) {
    p = p < 0 ? 0 : p >= N4_PRESETS ? N4_PRESETS - 1 : p;
    e->preset = p;
    for (int s = 0; s < NSLOT; s++) {
        int t = preset_type(p, s);
        set_type(e, s, t);
        e->S[s].ed.on = 1;
        for (int q = 0; q < FX[t].np; q++) { e->S[s].ed.raw[q] = preset_val(p, s, t, q); e->S[s].ed.fine[q] = -1.0f; }
    }
    bump(e);
}
static int preset_edited(const eng_t *e) {   /* the slots no longer hold the chain as built */
    for (int s = 0; s < NSLOT; s++) {
        int t = preset_type(e->preset, s);
        if (e->S[s].ed.type != t) return 1;
        for (int q = 0; q < FX[t].np; q++) if (e->S[s].ed.raw[q] != preset_val(e->preset, s, t, q)) return 1;
    }
    return 0;
}

/* ================================================================== files (worker) */
static int has_ext(const char *n, const char *x) { size_t a = strlen(n), b = strlen(x); return a > b && !strcasecmp(n + a - b, x); }
static int cmp_fent(const void *a, const void *b) { return strcasecmp(((const fent_t *)a)->path, ((const fent_t *)b)->path); }
typedef struct { fent_t *ir, *rv, *nm; int ni, nr, nn; } scan_t;
static void add_file(fent_t *l, int *n, const char *path, const char *fname) {
    if (*n >= MAXFILES) return;
    fent_t *f = &l[(*n)++];
    snprintf(f->path, sizeof f->path, "%s", path);
    snprintf(f->name, sizeof f->name, "%.47s", fname);
    char *dot = strrchr(f->name, '.'); if (dot) *dot = 0;
}
static void scan_dir(scan_t *sc, const char *dir, int depth, int rev) {
    if (depth > 3) return;
    DIR *d = opendir(dir);
    if (!d) return;
    struct dirent *de;
    while ((de = readdir(d))) {
        if (de->d_name[0] == '.') continue;
        char p[320];
        if (snprintf(p, sizeof p, "%s/%s", dir, de->d_name) >= (int)sizeof p) continue;
        struct stat st;
        if (lstat(p, &st) || S_ISLNK(st.st_mode)) continue;
        if (S_ISDIR(st.st_mode)) { scan_dir(sc, p, depth + 1, rev || !strcasecmp(de->d_name, "ReverbIR")); continue; }
        if (!S_ISREG(st.st_mode)) continue;
        if (has_ext(de->d_name, ".nam")) add_file(sc->nm, &sc->nn, p, de->d_name);
        else if (has_ext(de->d_name, ".wav")) { if (rev) add_file(sc->rv, &sc->nr, p, de->d_name); else add_file(sc->ir, &sc->ni, p, de->d_name); }
    }
    closedir(d);
}
static void do_scan(eng_t *e) {
    scan_t sc = {calloc(MAXFILES, sizeof(fent_t)), calloc(MAXFILES, sizeof(fent_t)), calloc(MAXFILES, sizeof(fent_t)), 0, 0, 0};
    if (!sc.ir || !sc.rv || !sc.nm) { free(sc.ir); free(sc.rv); free(sc.nm); return; }
    scan_dir(&sc, root_dir(e), 0, 0);
    qsort(sc.ir, sc.ni, sizeof(fent_t), cmp_fent);
    qsort(sc.rv, sc.nr, sizeof(fent_t), cmp_fent);
    qsort(sc.nm, sc.nn, sizeof(fent_t), cmp_fent);
    pthread_mutex_lock(&e->fm);
    free(e->ir_list); free(e->rv_list); free(e->nm_list);
    e->ir_list = sc.ir; e->n_ir = sc.ni; e->rv_list = sc.rv; e->n_rv = sc.nr; e->nm_list = sc.nm; e->n_nam = sc.nn;
    for (int s = 0; s < NSLOT; s++) e->S[s].ir_load = -1;
    snprintf(e->status, sizeof e->status, "%d IRs, %d spaces, %d NAM models", e->n_ir, e->n_rv, e->n_nam);
    pthread_mutex_unlock(&e->fm);
    bump(e);
}
static float *alloc_floats(size_t n) {
    float *p = calloc(n, sizeof(float));
    if (p) for (size_t i = 0; i < n; i += 1024) ((volatile float *)p)[i] = 0.0f;
    return p;
}
static int slot_work(eng_t *e) {
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s];
        if (P->ir_gk[0] || P->ir_gk[1] || P->nm_gk || (P->mem_want && !P->mem_ready)) return 1;
        for (int g = 0; g < NGROUP; g++) if (P->mem_gc[g]) return 1;
        if (!P->ir_pready && P->ir_want != P->ir_load) return 1;
    }
    return 0;
}
static void slot_do(eng_t *e) {   /* fm held; dropped while loading or allocating */
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s];
        ir_kernel_t *g0 = P->ir_gk[0], *g1 = P->ir_gk[1];
        nam_model_t *gn = P->nm_gk;
        float *gm[NGROUP];
        memcpy(gm, P->mem_gc, sizeof gm);
        P->ir_gk[0] = P->ir_gk[1] = NULL; P->nm_gk = NULL;
        memset(P->mem_gc, 0, sizeof P->mem_gc);
        pthread_mutex_unlock(&e->fm);
        ir_free(g0); if (g1 != g0) ir_free(g1);
        nam_free(gn);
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
        int code = P->ir_want;
        if (P->ir_pready || code == P->ir_load) continue;
        int isnam = code >= 3000, rev = code >= 2000 && !isnam, idx = code - (isnam ? 3001 : rev ? 2001 : 1001);
        char path[320] = "";
        fent_t *l = isnam ? e->nm_list : rev ? e->rv_list : e->ir_list;
        int n = isnam ? e->n_nam : rev ? e->n_rv : e->n_ir;
        if (code && l && idx >= 0 && idx < n) snprintf(path, sizeof path, "%s", l[idx].path);
        pthread_mutex_unlock(&e->fm);
        ir_kernel_t *k0 = NULL, *k1 = NULL;
        nam_model_t *nmod = NULL;
        float info[3] = {0, 0, 0}, info1[3] = {0, 0, 0};
        char err[96] = "", nm[48] = "";
        if (path[0] && isnam) nmod = nam_load(path, err, sizeof err);
        else if (path[0] && rev) {
            k0 = ir_load_rev(path, 0, 8192, info, err, sizeof err);
            k1 = k0 ? ir_load_rev(path, 1, 8192, info1, err, sizeof err) : NULL;
            info[1] = 0.5f * (info[1] + info1[1]);
        } else if (path[0]) k0 = ir_load(path, err, sizeof err);
        if (k0 || nmod) {   /* "029 Concert.wav" -> "Concert" */
            const char *b = strrchr(path, '/'); b = b ? b + 1 : path;
            while (*b >= '0' && *b <= '9') b++;
            while (*b == ' ' || *b == '_' || *b == '-') b++;
            snprintf(nm, sizeof nm, "%s", b);
            char *dot = strrchr(nm, '.'); if (dot) *dot = 0;
        } else if (code) snprintf(nm, sizeof nm, path[0] ? "unreadable" : "none");
        pthread_mutex_lock(&e->fm);
        P->ir_pk[0] = k0; P->ir_pk[1] = k1; P->nm_pk = nmod;
        memcpy(P->ir_pinfo, info, sizeof info);
        snprintf(P->ir_pname, sizeof P->ir_pname, "%s", nm);
        P->ir_pcode = code; P->ir_load = code; P->ir_pready = 1;
        if (err[0] && path[0]) snprintf(e->status, sizeof e->status, "%s: %.56s", isnam ? "NAM" : "IR", err);
    }
}
static void *worker(void *arg) {
    eng_t *e = arg;
    pthread_mutex_lock(&e->fm);
    while (!e->quit) {
        if (!e->req_scan && !slot_work(e)) {
            struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);
            ts.tv_nsec += 500000000L; if (ts.tv_nsec >= 1000000000L) { ts.tv_sec++; ts.tv_nsec -= 1000000000L; }
            pthread_cond_timedwait(&e->fc, &e->fm, &ts);
        }
        if (e->quit) break;
        int scan = e->req_scan; e->req_scan = 0;
        pthread_mutex_unlock(&e->fm);
        if (scan) do_scan(e);
        pthread_mutex_lock(&e->fm);
        slot_do(e);
    }
    pthread_mutex_unlock(&e->fm);
    return NULL;
}

/* ================================================================== create / destroy */
static void *eng_create(const char *data_dir) {
    pthread_once(&ONCE, build_tables);
    eng_t *e = calloc(1, sizeof *e);
    if (!e) return NULL;
    for (int s = 0; s < NSLOT; s++) {
        slotq_t *P = &e->S[s];
        fx_slot_init(&P->dsp); P->dsp.index = s;
        fx_slot_init(&P->ed); P->ed.index = s;
        P->ed.on = 1;   /* an empty slot is on: picking an effect plays it */
        for (int k = 0; k < 9; k++) P->hnorm[k] = -1.0f;
    }
    e->master = 100; e->master_f = 100.0f; e->host_bpm = 120.0f; e->mg = 1.0f;
    load_preset(e, 0);
    e->req_scan = 1;
    if (data_dir) snprintf(e->data_dir, sizeof e->data_dir, "%s", data_dir);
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
        const ir_kernel_t *k[6] = {P->dsp.irk[0], P->dsp.irk[1], P->ir_pk[0], P->ir_pk[1], P->ir_gk[0], P->ir_gk[1]};
        for (int i = 0; i < 6; i++) { int dup = 0; for (int j = 0; j < i; j++) if (k[j] == k[i]) dup = 1; if (!dup) ir_free((ir_kernel_t *)k[i]); }
        nam_free((nam_model_t *)P->dsp.nam); nam_free(P->nm_pk); nam_free(P->nm_gk);
        for (int g = 0; g < NGROUP; g++) { free(P->grp[g]); free(P->mem_new[g]); free(P->mem_gc[g]); }
        free(P->whole); free(P->mem_whole);
    }
    free(e->ir_list); free(e->rv_list); free(e->nm_list);
    pthread_mutex_destroy(&e->fm); pthread_cond_destroy(&e->fc);
    free(e);
}
static void eng_midi(void *inst, const uint8_t *msg, int len) { (void)inst; (void)msg; (void)len; }

/* ================================================================== state */
static void load_state(eng_t *e, const char *val) {
    if (strncmp(val, "ZN4|", 4)) return;
    char *buf = strdup(val), *save = NULL;
    if (!buf) return;
    for (char *tok = strtok_r(buf + 4, "|", &save); tok; tok = strtok_r(NULL, "|", &save)) {
        char *eq = strchr(tok, '=');
        if (!eq) continue;
        *eq = 0;
        const char *k = tok, *v = eq + 1;
        if (!strcmp(k, "p")) { int p = atoi(v); e->preset = p < 0 ? 0 : p >= N4_PRESETS ? N4_PRESETS - 1 : p; }   /* (the slots follow in s=) */
        else if (!strcmp(k, "m")) { e->master = atoi(v); e->master_f = (float)e->master; }
        else if (!strcmp(k, "s")) {
            char *ss = NULL; int si = 0;
            for (char *it = strtok_r((char *)v, ";", &ss); it && si < NSLOT; it = strtok_r(NULL, ";", &ss), si++) {
                unsigned id = 0; int on = 0, x[9] = {0};
                sscanf(it, "%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", &id, &on, &x[0], &x[1], &x[2], &x[3], &x[4], &x[5], &x[6], &x[7], &x[8]);
                int t = fx_index_of_id(id);
                set_type(e, si, t < 0 ? 0 : t);
                t = e->S[si].ed.type;
                e->S[si].ed.on = 1; (void)on;   /* 1.0.1: no bypass: an effect is always on */
                for (int q = 0; q < FX[t].np; q++) { e->S[si].ed.raw[q] = x[q] < 0 ? 0 : x[q] > FX[t].p[q].max ? FX[t].p[q].max : x[q]; e->S[si].ed.fine[q] = -1.0f; }
            }
            for (; si < NSLOT; si++) { set_type(e, si, 0); e->S[si].ed.on = 1; }
        }
    }
    free(buf);
    bump(e);
}
/* ================================================================== set */
static void set_knob(eng_t *e, int si, int k, float norm) {
    slot_t *s = &e->S[si].ed;
    if (k < 0 || k >= FX[s->type].np) return;
    int mx = FX[s->type].p[k].max, old = s->raw[k];
    norm = clampf(norm, 0, 1);
    s->raw[k] = (int)lroundf(norm * mx);
    e->S[si].hnorm[k] = norm;
    s->fine[k] = norm;
    int r = FX[s->type].p[k].role;
    if (s->raw[k] != old && (r == R_IRSEL || (FX[s->type].fam == FAM_CAB && r == R_DEPTH2))) bump(e);
}
static void eng_set(void *inst, const char *key, const char *val) {
    eng_t *e = inst;
    int suf;
    const kent_t *ke = key_of(key, &suf);
    if (!ke || suf != SUF_NONE) return;
    float f = (float)atof(val);
    if (!(f == f)) f = 0;
    int iv = (int)lroundf(clampf(f, -1e6f, 1e6f)), s = ke->slot;
    slotq_t *P = &e->S[s];
    slot_t *sl = &P->ed;
    switch (ke->op) {
    case K_STATE: load_state(e, val); return;
    case K_MASTER: e->master_f = clampf(f, 0, 150); e->master = (int)lroundf(e->master_f); return;
    case K_LFOBPM: e->host_bpm = f; return;
    case K_RESCAN:
        if (f > 0.5f) { pthread_mutex_lock(&e->fm); e->req_scan = 1; snprintf(e->status, sizeof e->status, "Scanning..."); pthread_cond_signal(&e->fc); pthread_mutex_unlock(&e->fm); bump(e); }
        return;
    case K_PRESET: { int p = iv < 0 ? 0 : iv >= N4_PRESETS ? N4_PRESETS - 1 : iv; if (p != e->preset) load_preset(e, p); return; }
    case K_PCAT: { int c = iv < 0 ? 0 : iv >= N4_NCAT ? N4_NCAT - 1 : iv; if (c != preset_cat(e->preset)) load_preset(e, N4_FIRST[c]); return; }
    case K_SEL: {
        int o = iv < 0 ? 0 : iv > NV ? NV : iv;
        if (o != opt_of_type(sl->type)) { set_type(e, s, type_of_opt(o)); sl->on = 1; bump(e); }
        return;
    }
    case K_PARAM: set_knob(e, s, ke->arg, f); return;
    default: return;
    }
}

/* ================================================================== get */
static const char *fam_word(int fam) {
    static const char *const W[FAM_COUNT] = {"Empty", "Delay", "Reverb", "Chorus / mod", "Phaser", "Tremolo / pan", "Pitch",
                                             "Ring mod", "Filter", "EQ", "Drive", "Amp", "Compressor", "Gate", "Synth",
                                             "Lo-fi", "Glitch", "Looper", "NAM", "Cab IR", "Channel strip", "Dynamics", "Tape",
                                             "Retro colour", "Scream", "IR reverb", "Synth filter", "Tetrachrome", "Terrarium",
                                             "Artist rig"};
    return fam >= 0 && fam < FAM_COUNT ? W[fam] : "";
}
static int put_int(char *buf, int len, int v) { return snprintf(buf, len, "%d", v); }
static int knob_text(eng_t *e, int s, int k, char *buf, int len) {
    slot_t *sl = &e->S[s].ed;
    if (k < 0 || k >= FX[sl->type].np) return snprintf(buf, len, " ");
    if (FX[sl->type].fam == FAM_CAB && FX[sl->type].p[k].role == R_DEPTH2) return snprintf(buf, len, "IR %d", sl->raw[k] + 1);
    fx_knob_text(sl, k, e->host_bpm > 20 ? e->host_bpm : 120.0f, buf, len);
    return buf[0] ? (int)strlen(buf) : snprintf(buf, len, " ");
}
static int ir_text(eng_t *e, int s, char *buf, int len) {
    slotq_t *P = &e->S[s];
    int code = ir_code(&P->ed);
    if (!code) return FX[P->ed.type].fam == FAM_RIG ? snprintf(buf, len, "CAB  built-in voicing") : snprintf(buf, len, " ");
    int isnam = code >= 3000, rev = code >= 2000 && !isnam;
    int idx = code - (isnam ? 3000 : rev ? 2000 : 1000), n = isnam ? e->n_nam : rev ? e->n_rv : e->n_ir;
    const char *w = isnam ? "AMP" : rev ? "SPACE" : "CAB";
    if (!n) return snprintf(buf, len, "%s  none: add files to %s/", w, isnam ? "NAM" : rev ? "ReverbIR" : "IR");
    if (idx > n) return snprintf(buf, len, "%s %d  empty: %d in the folder", w, idx, n);
    if (P->dsp.ir_have == code && P->ir_name[0]) return snprintf(buf, len, "%s %d/%d  %s", w, idx, n, P->ir_name);
    return snprintf(buf, len, "%s %d/%d  loading...", w, idx, n);
}
static int eng_get(void *inst, const char *key, char *buf, int len) {
    eng_t *e = inst;
    if (len > 0) buf[0] = 0;
    int suf;
    const kent_t *ke = key_of(key, &suf);
    if (!ke) return 0;
    int s = ke->slot;
    slotq_t *P = &e->S[s];
    slot_t *sl = &P->ed;
    const fxdef_t *d = &FX[sl->type];
    int o = opt_of_type(sl->type);
    switch (ke->op) {
    case K_REV: return suf ? 0 : put_int(buf, len, (int)e->rev);
    case K_STATE: {
        if (suf) return 0;
        int n = snprintf(buf, len, "ZN4|p=%d|m=%d|s=", e->preset, e->master);
        for (int i = 0; i < NSLOT && n < len; i++) {
            const slot_t *c = &e->S[i].ed;
            n += snprintf(buf + n, len - n, "%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d;", (unsigned)FX[c->type].id, c->on,
                          c->raw[0], c->raw[1], c->raw[2], c->raw[3], c->raw[4], c->raw[5], c->raw[6], c->raw[7], c->raw[8]);
        }
        return n < len ? n : len - 1;
    }
    case K_MASTER: return suf ? 0 : snprintf(buf, len, "%.4f", e->master_f);
    case K_RESCAN: return suf ? 0 : put_int(buf, len, 0);
    case K_STATUS: { if (suf) return 0; pthread_mutex_lock(&e->fm); int n = snprintf(buf, len, "%s", e->status[0] ? e->status : " "); pthread_mutex_unlock(&e->fm); return n; }
    case K_PRESET:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", N4P[e->preset].name);
        return suf ? 0 : put_int(buf, len, e->preset);
    case K_PCAT: return suf ? 0 : put_int(buf, len, preset_cat(e->preset));
    case K_PRNAME: return suf ? 0 : snprintf(buf, len, "%s%s", N4P[e->preset].name, preset_edited(e) ? " *" : "");
    case K_PRINFO: { if (suf) return 0; int c = preset_cat(e->preset);
        if (!e->preset) return snprintf(buf, len, "NO CHAIN  -  %d TO PICK", N4_PRESETS - 1);
        return snprintf(buf, len, "%s  %d/%d", N4_CAT[c], e->preset - N4_FIRST[c] + 1, N4_FIRST[c + 1] - N4_FIRST[c]); }
    case K_SEL:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", sl->type ? d->name : "EMPTY");
        return suf ? 0 : put_int(buf, len, o);
    case K_TG: case K_TF: return suf ? 0 : put_int(buf, len, ke->op == K_TG ? (sl->type < FX_VISIBLE ? sl->type : 0) / TITLE_PER : (sl->type < FX_VISIBLE ? sl->type : 0) % TITLE_PER);   /* (the pictures follow the table) */
    case K_LED: return suf ? 0 : put_int(buf, len, sl->on && sl->type ? 1 : 0);
    case K_CAT: return suf ? 0 : put_int(buf, len, d->cat);
    case K_NAME: return suf ? 0 : snprintf(buf, len, "%s", sl->type ? d->name : "EMPTY");
    case K_NUM: return suf ? 0 : o ? snprintf(buf, len, "%d/%d", o, NV) : snprintf(buf, len, " ");
    case K_TNUM: return suf ? 0 : o ? snprintf(buf, len, "%d/%d", TNUM_K[o], TNUM_N[d->cat]) : snprintf(buf, len, " ");
    case K_INFO:
        if (suf) return 0;
        if (!sl->type) return snprintf(buf, len, "Empty - pick an effect");
        return snprintf(buf, len, "%s  -  %d knob%s", fam_word(d->fam), d->np, d->np == 1 ? "" : "s");
    case K_DESC: return suf ? 0 : snprintf(buf, len, "%s", FXD[sl->type][ke->arg][0] ? FXD[sl->type][ke->arg] : " ");
    case K_IR: return suf ? 0 : ir_text(e, s, buf, len);
    case K_PNAME: return suf ? 0 : snprintf(buf, len, "%s", ke->arg < d->np ? d->p[ke->arg].name : " ");
    case K_PARAM: {
        int k = ke->arg < d->np ? ke->arg : -1;
        if (suf == SUF_NAME) return snprintf(buf, len, "%s", k < 0 ? "-" : d->p[k].name);
        if (suf == SUF_DISPLAY) return knob_text(e, s, k, buf, len);
        if (k < 0) return snprintf(buf, len, "0");
        int mx = d->p[k].max; float h = P->hnorm[k];
        float v = h >= 0.0f && h <= 1.0f && mx && (int)lroundf(h * mx) == sl->raw[k] ? h : mx ? (float)sl->raw[k] / mx : 0.0f;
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
static void take_type(slotq_t *P) {   /* the new effect, after the old one faded out (fm held) */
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
    P->gain = 0.0f; P->swap = 0;
}
static int take_type_locked(eng_t *e, slotq_t *P) {
    if (pthread_mutex_trylock(&e->fm)) return 0;
    take_type(P);
    pthread_mutex_unlock(&e->fm);
    return 1;
}
static void process_block(eng_t *e, float *L, float *R, int n) {
    int want_worker = 0;
    for (int i = 0; i < NSLOT; i++) {
        slotq_t *P = &e->S[i];
        slot_t *u = &P->ed, *d = &P->dsp;
        if (u->type != d->type) {
            uint8_t miss = missing_mem(P);
            if (miss && !P->mem_ready) { if (P->mem_want != miss) { P->mem_want = miss; want_worker = 1; } }
            else if (d->type && P->gain > 0.0f) P->swap = 1;
            else if (!take_type_locked(e, P)) P->swap = 1;
        } else if (!P->swap) {
            memcpy(d->raw, u->raw, sizeof d->raw);
            memcpy(d->fine, u->fine, sizeof d->fine);
            d->on = u->on;
        }
        int code = ir_code(d);
        if (code != P->ir_want) { P->ir_want = code; want_worker = 1; }
        d->ir_want = code;
        if (P->ir_pready && !P->ir_gk[0] && !P->ir_gk[1] && !P->nm_gk && pthread_mutex_trylock(&e->fm) == 0) {
            P->ir_gk[0] = (ir_kernel_t *)d->irk[0]; P->ir_gk[1] = (ir_kernel_t *)d->irk[1];
            d->irk[0] = P->ir_pk[0]; d->irk[1] = P->ir_pk[1];
            P->ir_pk[0] = P->ir_pk[1] = NULL;
            P->nm_gk = (nam_model_t *)d->nam; d->nam = P->nm_pk; P->nm_pk = NULL;
            d->ir_have = P->ir_pcode;
            d->ir_rt60 = P->ir_pinfo[0]; d->ir_tail_g = P->ir_pinfo[1]; d->ir_bright = P->ir_pinfo[2];
            memcpy(P->ir_name, P->ir_pname, sizeof P->ir_name);
            P->ir_pready = 0;
            pthread_cond_signal(&e->fc);
            pthread_mutex_unlock(&e->fm);
            bump(e);
        }
    }
    for (int i = 0; i < NSLOT; i++) {   /* an amp straight into a CabIR slot runs at line level */
        int j = i + 1;
        while (j < NSLOT && (!e->S[j].dsp.type || !e->S[j].dsp.on)) j++;
        e->S[i].dsp.line_out = j < NSLOT && FX[e->S[j].dsp.type].fam == FAM_CAB;
    }
    if (want_worker) e->kick_pending = 1;
    if (e->kick_pending && pthread_mutex_trylock(&e->fm) == 0) { pthread_cond_signal(&e->fc); pthread_mutex_unlock(&e->fm); e->kick_pending = 0; }

    fxctx_t c = {e->host_bpm > 20 ? e->host_bpm : 120.0f, NULL, NULL, 0};
    float wl[128], wr[128];
    for (int i = 0; i < NSLOT; i++) {
        slotq_t *P = &e->S[i];
        slot_t *s = &P->dsp;
        if (fx_settle(s, CLEAR_BUDGET)) { P->gain = 0; s->tail_left = 0; continue; }
        if (!s->type) { P->gain = 0; s->tail_left = 0; continue; }
        float target = s->on && !P->swap ? 1.0f : 0.0f;
        int active = s->on || P->gain > 0.0f;
        if (!active && s->tail_left <= 0) continue;
        if (active) {
            memcpy(wl, L, sizeof(float) * n);
            memcpy(wr, R, sizeof(float) * n);
            fx_run(s, wl, wr, n, &c);
            float g = P->gain;
            if (g >= 1.0f && target >= 1.0f) { memcpy(L, wl, sizeof(float) * n); memcpy(R, wr, sizeof(float) * n); }
            else {
                float step = 1.0f / (0.01f * SR);
                for (int j = 0; j < n; j++) {
                    g += target > g ? step : -step;
                    g = clampf(g, 0, 1);
                    float gs = g * g * (3.0f - 2.0f * g);
                    L[j] += (wl[j] - L[j]) * gs;
                    R[j] += (wr[j] - R[j]) * gs;
                }
                P->gain = g;
            }
            if (!s->on && P->gain <= 0.0f) s->tail_left = fx_has_tail(s) ? TAIL_FRAMES : 0;
        } else {   /* bypassed: a delay or reverb rings out */
            memset(wl, 0, sizeof(float) * n);
            memset(wr, 0, sizeof(float) * n);
            fx_run(s, wl, wr, n, &c);
            for (int j = 0; j < n; j++) { L[j] += wl[j]; R[j] += wr[j]; }
            s->tail_left -= n;
        }
    }
    for (int i = 0; i < NSLOT; i++) {
        slotq_t *P = &e->S[i];
        if (P->swap && P->gain <= 0.0f && (!missing_mem(P) || P->mem_ready)) take_type_locked(e, P);
    }
    float mg0 = e->mg, mg1 = e->master / 100.0f, dmg = (mg1 - mg0) / n;
    for (int j = 0; j < n; j++) {
        float mg = mg0 + dmg * (j + 1);
        float l = L[j] * mg, r = R[j] * mg;
        if (!(l == l)) l = 0;
        if (!(r == r)) r = 0;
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
