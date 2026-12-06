/* engine.c -- the Z-Stomp / Z-Rack 4.0 engine (mpc_engine(), wrapper/engine.h), rebuilt from the start.
 * Z-Stomp: eight pedals (NSLOT 8). Z-Rack: four rack units (built with -DZFX -DNSLOT=4).
 *
 * Every pedal is self-contained (pedal_t): the effect as edited and the effect as heard, its knobs, its bypass fade,
 * its memory, its impulse response and its colour. Nothing is shared between pedals except the input signal, the
 * tempo and the file lists, so one pedal can never change, fade, starve or reload another.
 *
 *  - Memory on demand: a pedal gets the delay-line groups its effect needs (fx_need) when that effect is picked,
 *    allocated, zeroed and faulted in on the worker thread; meanwhile the old effect keeps playing. An empty or
 *    simple pedal costs nothing (3.x gave every pedal 3 MB up front).
 *  - Its own IR: the CabIR pedal's Cab knob, an artist rig's Cab knob and the IR Verb's Space knob each load an
 *    impulse response for that pedal only (IR/ folder: cabs; ReverbIR/ folder: the IR Verb's 100 spaces), loaded on
 *    the worker, swapped in at a block boundary, the old one freed on the worker. The pedal's IR readout names it.
 *  - Bypass is only a bypass: the footswitch / BYPASS button flips that pedal's on, with a 10 ms smoothstep fade
 *    (effects with tails ring out); nothing else is touched, no patch, no other pedal.
 *  - An effect change fades the old one out, clears only the memory it wrote a slice per block (fx_settle), then
 *    fades the new one in.
 *  - Every parameter key is looked up once in a hash table; the wrapper's 100 ms reads are a hash and a switch.
 * Files (scanned on the worker, never on the audio thread) live in the plugin's data folder (ZStompData / ZRackData)
 * and in ZStomp/ folders on /sdcard and /media/<card>:
 *   IR/<name>.wav        cab impulse responses        ReverbIR/<name>.wav   the IR Verb's spaces
 *   Patches/ (.syx .json .txt)  pedal patch dumps      User/NNN <name>.zch   chains saved with SAVE
 * Saved state: "SC4|m=..|pd=..|pt=..|pn=..|cs=..|s=id,on,v0..v8;..." (SC1/SC2 from 3.x load too). */
#include "engine.h"
#include "fx.h"
#include "cases.h"
#include "ir.h"
#include "nam.h"
#include "patch.h"
#include "factory.h"
#include <dirent.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#ifndef NSLOT
#define NSLOT 8
#endif
#define MAXFILES 199
#define MAXPATCH 768
#define TAIL_FRAMES (int)(8.0f * SR)
#define NV (FX_VISIBLE - 1)            /* browsable effects: FX[1..NV] */
#define CLEAR_BUDGET (64u * 1024u)     /* floats of an old effect's memory cleared per pedal per block */
#define NGROUP 6                       /* buffer groups: BUF_DL0 .. BUF_AUX1 */

typedef struct { char path[320]; char name[48]; } fent_t;

/* ================================================================== one pedal, all of it */
typedef struct {
    /* as edited (screen side, set_param thread) */
    slot_t ed;
    int page, cse;
    float hnorm[9];          /* the host's exact knob positions (no snap on the 100 ms read-back) */
    /* as heard (audio thread) */
    slot_t dsp;
    float gain;              /* the on/off and effect-change fade, 0..1 */
    int swap;                /* an effect change is fading the old one out */
    int fsw_event;           /* a footswitch press for a looper */
    /* memory (asked by the audio thread, made by the worker, attached at an effect change) */
    volatile uint8_t mem_want;    /* groups (or BUF_WHOLE) the next effect is missing */
    volatile int mem_ready;       /* the worker has made them: mem_new[] / mem_whole */
    float *mem_new[NGROUP], *mem_whole;
    float *grp[NGROUP], *whole;   /* attached (owned) */
    float *mem_gc[NGROUP];        /* separate groups replaced by a whole arena: the worker frees them */
    /* its impulse response (code: 1000 + cab IR number, 2000 + space number, 0 none) */
    volatile int ir_want;         /* audio thread: what the effect asks for */
    int ir_load;                  /* worker: what it loaded last (-1 = reload) */
    ir_kernel_t *ir_pk[2], *ir_gk[2];
    nam_model_t *nm_pk, *nm_gk;   /* 4.0 beta 5: a NAM model (code 3000 + number) the same way */
    float ir_pinfo[3];
    int ir_pcode;
    char ir_pname[48], ir_name[48];
    volatile int ir_pready;
} pedal_t;

typedef struct {
    pedal_t P[NSLOT];
    int master, pedal, patch;
    float master_f, host_bpm, byp_gain, mg;
    char pname[11], psrc[48];
    unsigned rev;
    uint8_t chq[32];
    int chn;
    int kick_pending;
    /* files (worker thread; shared under fm; the counters are also read without it) */
    pthread_t th;
    int th_ok;
    pthread_mutex_t fm;
    pthread_cond_t fc;
    int quit, req_scan, req_save;
    char data_dir[400];
    fent_t *ir_list, *rv_list, *nm_list;
    volatile int n_ir, n_rv, n_nam, n_user;
    zpatch_t *user;
    char (*user_src)[48];
    zpatch_t save_patch;
    char status[64];
    /* 4.1.4: the live state -- every instance keeps its current state in <data>/.live/<id>.st, so a host that puts back an
     * older state (MPC re-creating or restarting the plugin around a bypass) gets the user's latest instead (load_live) */
    unsigned long long iid;
    volatile unsigned edits;          /* user-side changes (any thread) */
    unsigned edits_saved;             /* what the live file holds (worker) */
    double edit_t;                    /* when the last change came */
    /* 4.1.4: a host-call log for diagnosis, <data>/hostlog.txt (worker writes it; the wrapper and the engine add lines) */
    char tlog[128][112];
    int tlog_n;
    double t0;
    volatile double proc_t;           /* when audio last ran (a host tearing an instance down has stopped it) */
} eng_t;

/* ================================================================== tables built once */
static int8_t TNUM_K[FX_COUNT];
static int16_t TNUM_N[CAT_COUNT];
static int16_t TWIN[FX_COUNT];
static int8_t NPAGES[FX_COUNT];
typedef struct { uint32_t id; int16_t t; } idx_t;
static idx_t BYID[FX_COUNT];

static int twin_slow(int t) {   /* the browsable effect a patch-only variant plays as */
    if (t <= 0 || t >= FX_COUNT) return 0;
    if (t < FX_VISIBLE) return t;
    for (int i = 1; i < FX_VISIBLE; i++)
        if (FX[i].fam == FX[t].fam && FX[i].flav == FX[t].flav && !strncmp(FX[i].name, FX[t].name, 6)) return i;
    return t;   /* hidden ones (old versions) still load and play as themselves */
}
static int cmp_id(const void *a, const void *b) {
    uint32_t x = ((const idx_t *)a)->id, y = ((const idx_t *)b)->id;
    return x < y ? -1 : x > y;
}

enum {
    K_NONE, K_STATE, K_REV, K_MASTER, K_LFOBPM, K_PEDAL, K_PATCH, K_RESCAN, K_SAVE, K_STATUS, K_PNAME_G, K_TRACE,
    K_CASE, K_SEL, K_ON, K_FSW, K_PAGE, K_KNOB, K_PARAM, K_NAME, K_PG, K_INFO, K_SNAME, K_SVAL, K_CAT, K_NUM, K_TNUM,
    K_LED, K_TG, K_TF, K_DESC, K_PNAME, K_IR
};
enum { SUF_NONE, SUF_DISPLAY, SUF_NAME };
typedef struct { char key[24]; uint8_t op, slot, arg; } kent_t;
#define KH 2048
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
    uint32_t i = khash(k, n) & (KH - 1);
    while (KTAB[i].key[0]) {
        if (!strncmp(KTAB[i].key, k, n) && !KTAB[i].key[n]) return &KTAB[i];
        i = (i + 1) & (KH - 1);
    }
    return NULL;
}
static const kent_t *key_of(const char *key, int *suf) {
    int n = (int)strlen(key);
    *suf = SUF_NONE;
    const kent_t *x = klook(key, n);   /* a key that ends in _name itself (info_name, s1_name) */
    if (x) return x;
    if (n > 8 && !strcmp(key + n - 8, "_display")) { *suf = SUF_DISPLAY; n -= 8; }
    else if (n > 5 && !strcmp(key + n - 5, "_name")) { *suf = SUF_NAME; n -= 5; }
    return klook(key, n);
}

static pthread_once_t TABLES_ONCE = PTHREAD_ONCE_INIT;
static void build_tables(void) {
    for (int t = 1; t < FX_VISIBLE; t++) TNUM_K[t] = (int8_t)(++TNUM_N[FX[t].cat] > 127 ? 127 : TNUM_N[FX[t].cat]);
    for (int t = 0; t < FX_COUNT; t++) {
        TWIN[t] = (int16_t)twin_slow(t);
        int np = FX[t].np;
        NPAGES[t] = (int8_t)(np <= 3 ? 1 : (np + 2) / 3);
        BYID[t].id = FX[t].id; BYID[t].t = (int16_t)t;
    }
    qsort(BYID, FX_COUNT, sizeof BYID[0], cmp_id);
    static const struct { const char *k; int op; } G[] = {
        {"state", K_STATE}, {"display_rev", K_REV}, {"master", K_MASTER}, {"lfo_bpm", K_LFOBPM}, {"pedal", K_PEDAL},
        {"patch", K_PATCH}, {"rescan", K_RESCAN}, {"save", K_SAVE}, {"status", K_STATUS}, {"info_name", K_PNAME_G}, {"trace", K_TRACE}};
    for (unsigned i = 0; i < sizeof G / sizeof G[0]; i++) kadd(G[i].k, G[i].op, 0, 0);
    static const struct { const char *k; int op; } P[] = {
        {"case", K_CASE}, {"sel", K_SEL}, {"on", K_ON}, {"fsw", K_FSW}, {"page", K_PAGE}, {"name", K_NAME}, {"pg", K_PG},
        {"info", K_INFO}, {"cat", K_CAT}, {"tnum", K_TNUM}, {"num", K_NUM}, {"led", K_LED}, {"tg", K_TG}, {"tf", K_TF},
        {"ir", K_IR}};
    char k[24];
    for (int s = 0; s < NSLOT; s++) {
        for (unsigned i = 0; i < sizeof P / sizeof P[0]; i++) { snprintf(k, sizeof k, "s%d_%s", s + 1, P[i].k); kadd(k, P[i].op, s, 0); }
        for (int j = 0; j < 3; j++) {
            snprintf(k, sizeof k, "s%d_k%d", s + 1, j + 1); kadd(k, K_KNOB, s, j);
            snprintf(k, sizeof k, "s%d_n%d", s + 1, j + 1); kadd(k, K_SNAME, s, j);
            snprintf(k, sizeof k, "s%d_v%d", s + 1, j + 1); kadd(k, K_SVAL, s, j);
        }
        for (int j = 0; j < 9; j++) {
            snprintf(k, sizeof k, "s%d_p%d", s + 1, j + 1); kadd(k, K_PARAM, s, j);
            snprintf(k, sizeof k, "s%d_pn%d", s + 1, j + 1); kadd(k, K_PNAME, s, j);
        }
        for (int j = 0; j < 4; j++) { snprintf(k, sizeof k, "s%d_e%d", s + 1, j + 1); kadd(k, K_DESC, s, j); }
    }
}

/* ================================================================== helpers */
static int fx_index_of_id(uint32_t id) {
    if (!id) return 0;
    if ((id & 0xFFFF0000u) == 0x7E000000u) {   /* 3.6: an own model saved by 2.3..3.5 -> its .syx-safe id */
        uint32_t k = id & 0xFFFFu;
        id = 0x407E0000u | (k & 0x1Fu) | ((k >> 5) << 8);
    }
    int lo = 0, hi = FX_COUNT - 1;
    while (lo <= hi) {
        int m = (lo + hi) >> 1;
        if (BYID[m].id == id) return BYID[m].t;
        if (BYID[m].id < id) lo = m + 1; else hi = m - 1;
    }
    return -1;
}
static inline void bump(eng_t *e) { __atomic_add_fetch(&e->rev, 1, __ATOMIC_RELAXED); }   /* 4.1: from any thread */
static void changed(eng_t *e, int s, int knob, int j) {   /* queue "s<s>_k<j>" or "s<s>_p<j>" for the host */
    uint8_t c = (uint8_t)(s << 5 | knob << 4 | j);
    for (int i = 0; i < e->chn; i++) if (e->chq[i] == c) return;
    if (e->chn < (int)sizeof e->chq) e->chq[e->chn++] = c; else bump(e);
}
static float bpm_now(const eng_t *e) { return e->host_bpm > 20 ? e->host_bpm : 120.0f; }
static inline int npages(const slot_t *s) { return NPAGES[s->type]; }
static inline int opt_of_type(int t) { return t > 0 && t < FX_VISIBLE ? t : 0; }
static inline int visible_twin(int t) { return t > 0 && t < FX_COUNT ? TWIN[t] : 0; }
static void set_status(eng_t *e, const char *msg) {
    pthread_mutex_lock(&e->fm);
    snprintf(e->status, sizeof e->status, "%.63s", msg);
    pthread_mutex_unlock(&e->fm);
}
static void kick(eng_t *e) { pthread_cond_signal(&e->fc); }
static double mono_s(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }
/* 4.1.4: one line into the host-call log (never on the audio thread: the wrapper's dispatcher and parameter calls, the engine's
 * own patch and state loads). Kept in memory, written by the worker. */
static void tlogf(eng_t *e, const char *fmt, ...) {
    char line[112];
    int n = snprintf(line, sizeof line, "%9.3f ", mono_s() - e->t0);
    va_list ap; va_start(ap, fmt); vsnprintf(line + n, sizeof line - n, fmt, ap); va_end(ap);
    if (pthread_mutex_trylock(&e->fm)) return;   /* never wait for the worker (a patch step can come on the audio thread) */
    if (e->tlog_n < 128) memcpy(e->tlog[e->tlog_n++], line, sizeof line);
    pthread_mutex_unlock(&e->fm);
}
/* the instances alive in this process and their ids: a state carrying an id another live instance holds is a copy (a
 * duplicated track), which gets its own id and never the other's live state */
static pthread_mutex_t REG_M = PTHREAD_MUTEX_INITIALIZER;
static struct { void *e; unsigned long long id; } REG[64];
static double proc_time(void *e);
static int id_taken(void *self, unsigned long long id) {   /* by another instance that is still playing */
    int t = 0;
    pthread_mutex_lock(&REG_M);
    for (int i = 0; i < 64; i++) if (REG[i].e && REG[i].e != self && REG[i].id == id && mono_s() - proc_time(REG[i].e) < 0.5) t = 1;
    pthread_mutex_unlock(&REG_M);
    return t;
}
static void reg_set(void *self, unsigned long long id) {
    pthread_mutex_lock(&REG_M);
    int f = -1;
    for (int i = 0; i < 64; i++) { if (REG[i].e == self) { f = i; break; } if (f < 0 && !REG[i].e) f = i; }
    if (f >= 0) { REG[f].e = id ? self : NULL; REG[f].id = id; }
    pthread_mutex_unlock(&REG_M);
}
static unsigned long long new_id(void *self) {
    unsigned long long x = (unsigned long long)(mono_s() * 1e9) ^ ((unsigned long long)(uintptr_t)self << 17) ^ (unsigned long long)time(NULL) * 2654435761ull;
    x ^= x >> 33; x *= 0xff51afd7ed558ccdull; x ^= x >> 33;
    return x ? x : 1;
}
static double proc_time(void *e) { return ((eng_t *)e)->proc_t; }
static void live_path(const eng_t *e, unsigned long long id, char *out, int len) {
    snprintf(out, len, "%s/.live/%016llx.st", e->data_dir[0] ? e->data_dir : "/sdcard/ZStomp", id);
}

/* the IR a pedal's effect asks for (0 = none): CabIR's Cab knob and a rig's Cab knob pick a cab, the IR Verb's Space
 * knob a space */
static int ir_code(const slot_t *s) {
    int fam = FX[s->type].fam;
    if (fam == FAM_CAB) { int k = s->ri[R_DEPTH2]; return k >= 0 ? 1001 + s->raw[k] : 1001; }
    if (fam == FAM_RIG) { int k = s->ri[R_IRSEL]; return k >= 0 && s->raw[k] > 0 ? 1000 + s->raw[k] : 0; }
    if (fam == FAM_IRVERB) { int k = s->ri[R_IRSEL]; return k >= 0 ? 2001 + s->raw[k] : 2001; }
    if (fam == FAM_NAM) { int k = s->ri[R_IRSEL]; return k >= 0 ? 3001 + s->raw[k] : 3001; }
    return 0;
}

/* ------------------------------------------------------------------ the edited chain */
static void set_type(eng_t *e, int i, int t) {
    if (t < 0 || t >= FX_COUNT || (FX[t].fam == FAM_NAM && t >= FX_VISIBLE)) t = 0;
    t = visible_twin(t);
    fx_set_type(&e->P[i].ed, t);
    e->P[i].ed.on = t != 0;
    e->P[i].page = 1;
    for (int k = 0; k < 9; k++) e->P[i].hnorm[k] = -1.0f;
}
static void load_zpatch(eng_t *e, const zpatch_t *p) {
    /* positions keep (an empty slot stays empty); effects past the last pedal are left out */
    int unknown = 0, dropped = 0, last = -1;
    for (int s = 0; s < ZP_SLOTS; s++) if (p->id[s]) last = s;
    for (int s = 0; s < NSLOT; s++) {
        if (s > last) { set_type(e, s, 0); continue; }
        int t = p->id[s] ? fx_index_of_id(p->id[s]) : 0;
        if (t < 0 || (t && (FX[t].fam == FAM_NAM && t >= FX_VISIBLE))) { unknown++; set_type(e, s, 0); continue; }
        set_type(e, s, t);
        if (!t) continue;
        t = e->P[s].ed.type;
        e->P[s].ed.on = p->on[s] != 0;
        for (int k = 0; k < FX[t].np; k++) {
            int v = p->v[s][k], mx = FX[t].p[k].max;
            e->P[s].ed.raw[k] = v < 0 ? 0 : v > mx ? mx : v;
            e->P[s].ed.fine[k] = -1.0f;
        }
    }
    for (int s = NSLOT; s <= last && s < ZP_SLOTS; s++) if (p->id[s]) dropped++;
    snprintf(e->pname, sizeof e->pname, "%s", p->name);
    char m[96] = "";
    if (unknown) snprintf(m, sizeof m, "%d effect(s) not available here", unknown);
    else if (dropped) snprintf(m, sizeof m, "Chain has %d more effect(s) than this plugin's %d", dropped, NSLOT);
    set_status(e, m);
    bump(e);
}
static void factory_patch(int i, zpatch_t *p) {
    memset(p, 0, sizeof *p);
    snprintf(p->name, sizeof p->name, "%s", FACTORY[i].name);
    for (int s = 0; s < FACTORY[i].n && s < ZP_SLOTS; s++) {
        p->id[s] = FACTORY[i].fx[s].id;
        p->on[s] = FACTORY[i].fx[s].on;
        memcpy(p->v[s], FACTORY[i].fx[s].v, sizeof p->v[s]);
    }
}
static int patch_count(const eng_t *e) { int n = N_FACTORY + e->n_user; return n > MAXPATCH ? MAXPATCH : n; }
static int get_patch(eng_t *e, int i, zpatch_t *p, char *src, int srclen) {
    if (i < 0) return 0;   /* 4.1: fuzzing found negative indices reached the tables */
    if (i < N_FACTORY) { factory_patch(i, p); if (src) snprintf(src, srclen, "FACTORY  -  %s", FACTORY[i].cat); return 1; }
    int ok = 0;
    pthread_mutex_lock(&e->fm);
    if (i - N_FACTORY < e->n_user) { *p = e->user[i - N_FACTORY]; if (src) snprintf(src, srclen, "%s", e->user_src[i - N_FACTORY]); ok = 1; }
    pthread_mutex_unlock(&e->fm);
    return ok;
}
static int patch_name(eng_t *e, int i, char *out, int len) {
    if (i < 0) return 0;
    if (i < N_FACTORY) return snprintf(out, len, "%s", FACTORY[i].name);
    int ok = 0;
    pthread_mutex_lock(&e->fm);
    if (i - N_FACTORY < e->n_user) { snprintf(out, len, "%s", e->user[i - N_FACTORY].name); ok = 1; }
    pthread_mutex_unlock(&e->fm);
    return ok;
}
static void current_as_zpatch(eng_t *e, zpatch_t *p) {
    memset(p, 0, sizeof *p);
    snprintf(p->name, sizeof p->name, "%s", e->pname[0] ? e->pname : "User");
    for (int s = 0; s < NSLOT && s < ZP_SLOTS; s++) {
        const slot_t *c = &e->P[s].ed;
        p->id[s] = FX[c->type].id;
        p->on[s] = c->on;
        memcpy(p->v[s], c->raw, sizeof p->v[s]);
    }
}
static void select_patch(eng_t *e, int i) {
    if (i < 0) i = 0;
    if (i >= MAXPATCH) i = MAXPATCH - 1;
    zpatch_t p;
    char src[48];
    if (i >= patch_count(e) || !get_patch(e, i, &p, src, sizeof src)) {
        memset(&p, 0, sizeof p);
        snprintf(p.name, sizeof p.name, "Empty");
        snprintf(src, sizeof src, "EMPTY - build a chain, then SAVE");
    }
    tlogf(e, "patch %d -> %d loaded", e->patch, i);
    e->patch = i;
    snprintf(e->psrc, sizeof e->psrc, "%s", src);
    load_zpatch(e, &p);
}

/* ================================================================== files and memory (worker thread) */
static int has_ext(const char *n, const char *ext) { size_t a = strlen(n), b = strlen(ext); return a > b && !strcasecmp(n + a - b, ext); }
static int cmp_fent(const void *a, const void *b) { return strcasecmp(((const fent_t *)a)->path, ((const fent_t *)b)->path); }
typedef struct { fent_t *ir; int ni; fent_t *rv; int nr; fent_t *nm; int nn; char (*pat)[320]; int np; } scan_t;
static void add_file(fent_t *list, int *n, const char *path, const char *fname) {
    if (*n >= MAXFILES) return;
    fent_t *f = &list[(*n)++];
    snprintf(f->path, sizeof f->path, "%s", path);
    snprintf(f->name, sizeof f->name, "%.47s", fname);
    char *dot = strrchr(f->name, '.');
    if (dot) *dot = 0;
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
        int isdir, isreg;
        if (de->d_type != DT_UNKNOWN && de->d_type != DT_LNK) { isdir = de->d_type == DT_DIR; isreg = de->d_type == DT_REG; }
        else { struct stat st; if (lstat(p, &st) || S_ISLNK(st.st_mode)) continue; isdir = S_ISDIR(st.st_mode); isreg = S_ISREG(st.st_mode); }
        if (isdir) { scan_dir(sc, p, depth + 1, rev || !strcasecmp(de->d_name, "ReverbIR") || !strcasecmp(de->d_name, "RevIR")); continue; }
        if (!isreg) continue;
        if (has_ext(de->d_name, ".nam")) add_file(sc->nm, &sc->nn, p, de->d_name);   /* 4.0 beta 5: NAM captures */
        else if (has_ext(de->d_name, ".wav")) {
            if (rev) add_file(sc->rv, &sc->nr, p, de->d_name);
            else add_file(sc->ir, &sc->ni, p, de->d_name);
        } else if ((has_ext(de->d_name, ".syx") || has_ext(de->d_name, ".zch") || has_ext(de->d_name, ".json") || has_ext(de->d_name, ".hex") ||
                    (has_ext(de->d_name, ".txt") && strstr(dir, "atch"))) && sc->np < 64) {
            snprintf(sc->pat[sc->np++], 320, "%s", p);
        }
    }
    closedir(d);
}
typedef struct { zpatch_t *v; char (*src)[48]; int n; const char *file; } plist_t;
static void add_patch(void *ctx, const zpatch_t *p) {
    plist_t *l = ctx;
    if (l->n >= MAXPATCH - N_FACTORY) return;
    l->v[l->n] = *p;
    const char *b = strrchr(l->file, '/');
    snprintf(l->src[l->n], 48, "FILE %.42s", b ? b + 1 : l->file);
    l->n++;
}
static void do_scan(eng_t *e) {
    scan_t sc;
    memset(&sc, 0, sizeof sc);
    sc.ir = calloc(MAXFILES, sizeof(fent_t));
    sc.rv = calloc(MAXFILES, sizeof(fent_t));
    sc.nm = calloc(MAXFILES, sizeof(fent_t));
    sc.pat = calloc(64, 320);
    if (!sc.ir || !sc.rv || !sc.nm || !sc.pat) { free(sc.ir); free(sc.rv); free(sc.nm); free(sc.pat); return; }
    if (e->data_dir[0]) scan_dir(&sc, e->data_dir, 0, 0);
    scan_dir(&sc, "/sdcard/ZStomp", 0, 0);
    DIR *m = opendir("/media");
    if (m) {
        struct dirent *de;
        while ((de = readdir(m))) {
            if (de->d_name[0] == '.') continue;
            char p[320];
            snprintf(p, sizeof p, "/media/%s/ZStomp", de->d_name);
            scan_dir(&sc, p, 0, 0);
        }
        closedir(m);
    }
    qsort(sc.ir, sc.ni, sizeof(fent_t), cmp_fent);
    qsort(sc.rv, sc.nr, sizeof(fent_t), cmp_fent);
    qsort(sc.nm, sc.nn, sizeof(fent_t), cmp_fent);
    qsort(sc.pat, sc.np, 320, (int (*)(const void *, const void *))strcmp);
    plist_t pl = {calloc(MAXPATCH, sizeof(zpatch_t)), calloc(MAXPATCH, 48), 0, ""};
    for (int i = 0; pl.v && pl.src && i < sc.np; i++) { pl.file = sc.pat[i]; patch_read_file(sc.pat[i], add_patch, &pl); }
    free(sc.pat);
    pthread_mutex_lock(&e->fm);
    free(e->ir_list); free(e->rv_list); free(e->nm_list); free(e->user); free(e->user_src);
    e->ir_list = sc.ir; e->n_ir = sc.ni;
    e->nm_list = sc.nm; e->n_nam = sc.nn;
    e->rv_list = sc.rv; e->n_rv = sc.nr;
    e->user = pl.v; e->user_src = pl.src; e->n_user = pl.v && pl.src ? pl.n : 0;
    for (int s = 0; s < NSLOT; s++) e->P[s].ir_load = -1;   /* the lists may have changed: reload what the pedals use */
#ifdef ZFX
    snprintf(e->status, sizeof e->status, "%d IRs, %d spaces, %d NAM, %d chains in ZRackData", e->n_ir, e->n_rv, e->n_nam, e->n_user);
#else
    snprintf(e->status, sizeof e->status, "%d IRs, %d spaces, %d NAM, %d patches from files", e->n_ir, e->n_rv, e->n_nam, e->n_user);
#endif
    pthread_mutex_unlock(&e->fm);
    bump(e);
}

static float *alloc_floats(size_t n) {   /* zeroed and every page touched now, never on the audio thread */
    float *p = calloc(n, sizeof(float));
    if (p) for (size_t i = 0; i < n; i += 1024) ((volatile float *)p)[i] = 0.0f;
    return p;
}
/* is there anything for the worker to do for the pedals (under fm)? */
static int pedal_work(eng_t *e) {
    for (int s = 0; s < NSLOT; s++) {
        pedal_t *P = &e->P[s];
        if (P->ir_gk[0] || P->ir_gk[1] || P->nm_gk || (P->mem_want && !P->mem_ready)) return 1;
        for (int g = 0; g < NGROUP; g++) if (P->mem_gc[g]) return 1;
        if (!P->ir_pready && P->ir_want != P->ir_load) return 1;
    }
    return 0;
}
static void pedal_do(eng_t *e) {   /* with fm held; drops it while loading or allocating */
    for (int s = 0; s < NSLOT; s++) {
        pedal_t *P = &e->P[s];
        /* garbage: old kernels, replaced memory */
        ir_kernel_t *g0 = P->ir_gk[0], *g1 = P->ir_gk[1];
        nam_model_t *gn = P->nm_gk;
        float *gm[NGROUP];
        memcpy(gm, P->mem_gc, sizeof gm);
        P->ir_gk[0] = P->ir_gk[1] = NULL; P->nm_gk = NULL;
        memset(P->mem_gc, 0, sizeof P->mem_gc);
        if (g0 || g1 || gn || gm[0] || gm[1] || gm[2] || gm[3] || gm[4] || gm[5]) {
            pthread_mutex_unlock(&e->fm);
            ir_free(g0); if (g1 != g0) ir_free(g1);
            nam_free(gn);
            for (int g = 0; g < NGROUP; g++) free(gm[g]);
            pthread_mutex_lock(&e->fm);
        }
        /* memory the next effect needs */
        uint8_t want = P->mem_want;
        if (want && !P->mem_ready) {
            pthread_mutex_unlock(&e->fm);
            float *nw[NGROUP] = {0}, *wh = NULL;
            int ok = 1;
            if (want & BUF_WHOLE) ok = (wh = alloc_floats(ARENA_FLOATS)) != NULL;
            else for (int g = 0; g < NGROUP; g++) if (want & (1 << g)) { nw[g] = alloc_floats(fx_group_floats(1 << g)); ok &= nw[g] != NULL; }
            pthread_mutex_lock(&e->fm);
            if (ok) { memcpy(P->mem_new, nw, sizeof nw); P->mem_whole = wh; P->mem_ready = 1; }
            else { for (int g = 0; g < NGROUP; g++) free(nw[g]); free(wh); snprintf(e->status, sizeof e->status, "Out of memory for pedal %d", s + 1); }
        }
        /* its impulse response */
        int code = P->ir_want;
        if (P->ir_pready || code == P->ir_load) continue;
        char path[320] = "";
        int isnam = code >= 3000, rev = code >= 2000 && !isnam, idx = isnam ? code - 3001 : rev ? code - 2001 : code - 1001;
        if (code && isnam && idx >= 0 && idx < e->n_nam) snprintf(path, sizeof path, "%s", e->nm_list[idx].path);
        if (code && rev && idx >= 0 && idx < e->n_rv) snprintf(path, sizeof path, "%s", e->rv_list[idx].path);
        if (code && !rev && !isnam && idx >= 0 && idx < e->n_ir) snprintf(path, sizeof path, "%s", e->ir_list[idx].path);
        pthread_mutex_unlock(&e->fm);
        ir_kernel_t *k0 = NULL, *k1 = NULL;
        nam_model_t *nmod = NULL;
        float info[3] = {0, 0, 0}, info1[3] = {0, 0, 0};
        char err[96] = "", nm[48] = "";
        if (isnam) {
            if (path[0]) nmod = nam_load(path, err, sizeof err);
            if (nmod) {
                const char *b = strrchr(path, '/'); b = b ? b + 1 : path;
                while (*b >= '0' && *b <= '9') b++;
                while (*b == ' ' || *b == '_' || *b == '-') b++;
                snprintf(nm, sizeof nm, "%s", b);
                char *dot = strrchr(nm, '.'); if (dot) *dot = 0;
            } else if (code) snprintf(nm, sizeof nm, path[0] ? "unreadable" : "none: add NAM/");
        } else if (path[0] && rev) {
            k0 = ir_load_rev(path, 0, 8192, info, err, sizeof err);
            k1 = k0 ? ir_load_rev(path, 1, 8192, info1, err, sizeof err) : NULL;
            info[1] = 0.5f * (info[1] + info1[1]);
        } else if (path[0]) k0 = ir_load(path, err, sizeof err);
        if (isnam) {} else if (k0) {
            const char *n = ir_name(k0);
            while (*n >= '0' && *n <= '9') n++;   /* "029 Concert" -> "Concert" */
            while (*n == ' ' || *n == '_' || *n == '-') n++;
            snprintf(nm, sizeof nm, "%s", *n ? n : ir_name(k0));
        } else if (code) snprintf(nm, sizeof nm, path[0] ? "unreadable" : (rev ? "none: add ReverbIR/" : "none: add IR/"));
        pthread_mutex_lock(&e->fm);
        P->ir_pk[0] = k0; P->ir_pk[1] = k1; P->nm_pk = nmod;
        memcpy(P->ir_pinfo, info, sizeof info);
        snprintf(P->ir_pname, sizeof P->ir_pname, "%s", nm);
        P->ir_pcode = code; P->ir_load = code;
        P->ir_pready = 1;
        if (err[0] && path[0]) snprintf(e->status, sizeof e->status, "%s: %.56s", isnam ? "NAM" : "IR", err);
    }
}

static void live_write(eng_t *e);
static void tlog_flush(eng_t *e);
static void *worker(void *arg) {
    eng_t *e = arg;
    pthread_mutex_lock(&e->fm);
    while (!e->quit) {
        if (!e->req_scan && !e->req_save && !pedal_work(e)) {   /* 4.1.4: wakes twice a second for the live state and the log */
            struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);
            ts.tv_nsec += 500000000L; if (ts.tv_nsec >= 1000000000L) { ts.tv_sec++; ts.tv_nsec -= 1000000000L; }
            pthread_cond_timedwait(&e->fc, &e->fm, &ts);
        }
        if (e->quit) break;
        int scan = e->req_scan, save = e->req_save;
        e->req_scan = 0; e->req_save = 0;
        zpatch_t sp = e->save_patch;
        pthread_mutex_unlock(&e->fm);
        live_write(e);
        tlog_flush(e);
        if (save) {
            char dir[440], file[480];
            const char *root = e->data_dir[0] ? e->data_dir : "/sdcard/ZStomp";
            snprintf(dir, sizeof dir, "%s/User", root);
            mkdir(root, 0755);
            mkdir(dir, 0755);
            char nm[11], fn[40];
            snprintf(nm, sizeof nm, "%s", sp.name[0] ? sp.name : "User");
            for (char *c = nm; *c; c++) if (*c == '/' || *c == '\\' || *c == '~' || *c == '.') *c = '_';
            int num = 1;
            for (; num < 1000; num++) { snprintf(file, sizeof file, "%s/%03d %s.zch", dir, num, nm); if (access(file, F_OK) != 0) break; }
            snprintf(fn, sizeof fn, "%03d %s.zch", num, nm);
            int ok = patch_write_zch(file, &sp, NSLOT);
            if (ok) do_scan(e);
            char m[64];
            snprintf(m, sizeof m, ok ? "Saved User/%.40s" : "Could not save %.40s", ok ? fn : nm);
            set_status(e, m);
            scan = 0;
        }
        if (scan) do_scan(e);
        pthread_mutex_lock(&e->fm);
        pedal_do(e);
    }
    pthread_mutex_unlock(&e->fm);
    return NULL;
}

/* ================================================================== create / destroy */
static void attach_now(pedal_t *P, int t) {   /* at create (not the audio thread): the boot chain's memory */
    uint8_t need = fx_need(t);
    if (need & BUF_WHOLE) { P->whole = alloc_floats(ARENA_FLOATS); if (P->whole) fx_attach_whole(&P->dsp, P->whole); return; }
    for (int g = 0; g < NGROUP; g++) if (need & (1 << g)) { P->grp[g] = alloc_floats(fx_group_floats(1 << g)); if (P->grp[g]) fx_attach(&P->dsp, 1 << g, P->grp[g]); }
}
static void *eng_create(const char *data_dir) {
    pthread_once(&TABLES_ONCE, build_tables);
    eng_t *e = calloc(1, sizeof *e);
    if (!e) return NULL;
    for (int s = 0; s < NSLOT; s++) {
        pedal_t *P = &e->P[s];
        fx_slot_init(&P->dsp); P->dsp.index = s;
        fx_slot_init(&P->ed); P->ed.index = s;
        P->cse = CASE_DEFAULT[s % 4];
        P->page = 1;
        P->ir_load = 0;
        for (int k = 0; k < 9; k++) P->hnorm[k] = -1.0f;
    }
    e->master = 100; e->master_f = 100.0f; e->pedal = 1; e->host_bpm = 120.0f; e->byp_gain = 1.0f; e->mg = 1.0f;
    e->req_scan = 1;
    if (data_dir) snprintf(e->data_dir, sizeof e->data_dir, "%s", data_dir);
    pthread_mutex_init(&e->fm, NULL);
    pthread_cond_init(&e->fc, NULL);
    e->t0 = mono_s();
    e->iid = new_id(e);
    reg_set(e, e->iid);
#ifdef ZFX
    for (int s = 0; s < NSLOT; s++) e->P[s].ed.on = 1;   /* Z-Rack: four units on THRU until an effect or a preset */
    snprintf(e->pname, sizeof e->pname, "Init");
    e->patch = -1;   /* no chain loaded yet: picking program 1 loads it */
#else
    zpatch_t p;
    factory_patch(0, &p);
    load_zpatch(e, &p);
    snprintf(e->psrc, sizeof e->psrc, "FACTORY  -  %s", FACTORY[0].cat);
#endif
    e->status[0] = 0;
    for (int s = 0; s < NSLOT; s++) {
        pedal_t *P = &e->P[s];
        attach_now(P, P->ed.type);
        fx_set_type(&P->dsp, P->ed.type);
        memcpy(P->dsp.raw, P->ed.raw, sizeof P->dsp.raw);
        P->dsp.on = P->ed.on;
        P->gain = P->ed.on && P->ed.type ? 1.0f : 0.0f;
    }
    e->th_ok = pthread_create(&e->th, NULL, worker, e) == 0;
    return e;
}
static void eng_destroy(void *inst) {
    eng_t *e = inst;
    if (!e) return;
    pthread_mutex_lock(&e->fm);
    e->quit = 1;
    pthread_cond_signal(&e->fc);
    pthread_mutex_unlock(&e->fm);
    if (e->th_ok) pthread_join(e->th, NULL);
    tlogf(e, "destroy");
    e->edit_t = 0; live_write(e);   /* the last word: what the user had, for a host that makes us again */
    tlog_flush(e);
    reg_set(e, 0);
    for (int s = 0; s < NSLOT; s++) {
        pedal_t *P = &e->P[s];
        const ir_kernel_t *k[6] = {P->dsp.irk[0], P->dsp.irk[1], P->ir_pk[0], P->ir_pk[1], P->ir_gk[0], P->ir_gk[1]};
        for (int i = 0; i < 6; i++) { int dup = 0; for (int j = 0; j < i; j++) if (k[j] == k[i]) dup = 1; if (!dup) ir_free((ir_kernel_t *)k[i]); }
        nam_free((nam_model_t *)P->dsp.nam); nam_free(P->nm_pk); nam_free(P->nm_gk);
        for (int g = 0; g < NGROUP; g++) { free(P->grp[g]); free(P->mem_new[g]); free(P->mem_gc[g]); }
        free(P->whole); free(P->mem_whole);
    }
    free(e->ir_list); free(e->rv_list); free(e->nm_list); free(e->user); free(e->user_src);
    pthread_mutex_destroy(&e->fm);
    pthread_cond_destroy(&e->fc);
    free(e);
}
static void eng_midi(void *inst, const uint8_t *msg, int len) { (void)inst; (void)msg; (void)len; }

/* ================================================================== knobs */
static int proxy_knob(eng_t *e, int s, int j) {   /* a pedal's knob j (0..2) -> the parameter on its page, or -1 */
    int k = (e->P[s].page - 1) * 3 + j;
    return k < FX[e->P[s].ed.type].np ? k : -1;
}
static void set_knob(eng_t *e, int si, int k, float norm) {
    slot_t *s = &e->P[si].ed;
    if (k < 0 || k >= FX[s->type].np) return;
    int mx = FX[s->type].p[k].max;
    norm = clampf(norm, 0, 1);
    int old = s->raw[k];
    s->raw[k] = (int)lroundf(norm * mx);
    e->P[si].hnorm[k] = norm;
    s->fine[k] = norm;
    int r = FX[s->type].p[k].role;
    if (s->raw[k] != old && (r == R_IRSEL || (FX[s->type].fam == FAM_CAB && r == R_DEPTH2))) bump(e);   /* the IR readout */
}
static float knob_norm(const eng_t *e, int si, int k) {
    const slot_t *s = &e->P[si].ed;
    if (k < 0 || k >= FX[s->type].np) return 0.0f;
    int mx = FX[s->type].p[k].max;
    if (!mx) return 0.0f;
    float h = e->P[si].hnorm[k];
    if (h >= 0.0f && h <= 1.0f && (int)lroundf(h * mx) == s->raw[k]) return h;
    return (float)s->raw[k] / mx;
}

/* ================================================================== set */
static void load_state(eng_t *e, const char *val) {
    if (strncmp(val, "SC4|", 4) && strncmp(val, "SC2|", 4) && strncmp(val, "SC1|", 4)) return;
    char *buf = strdup(val), *save = NULL;
    if (!buf) return;
    for (char *tok = strtok_r(buf + 4, "|", &save); tok; tok = strtok_r(NULL, "|", &save)) {
        char *eq = strchr(tok, '=');
        if (!eq) continue;
        *eq = 0;
        const char *k = tok, *v = eq + 1;
        if (!strcmp(k, "m")) { e->master = atoi(v); e->master_f = (float)e->master; }
        else if (!strcmp(k, "pd")) e->pedal = atoi(v) != 0;
        else if (!strcmp(k, "pt")) e->patch = atoi(v) < -1 ? -1 : atoi(v) >= MAXPATCH ? MAXPATCH - 1 : atoi(v);
        else if (!strcmp(k, "cs")) {
            const char *q = v;
            for (int i = 0; i < NSLOT && *q; i++) { int c = atoi(q); e->P[i].cse = c < 0 ? 0 : c >= N_CASES ? N_CASES - 1 : c; while (*q && *q != ',') q++; if (*q) q++; }
        } else if (!strcmp(k, "pn")) snprintf(e->pname, sizeof e->pname, "%s", v);
        else if (!strcmp(k, "pg")) {
            const char *q = v;
            for (int i = 0; i < NSLOT && *q; i++) {
                int g = atoi(q), np = npages(&e->P[i].ed);
                e->P[i].page = g < 1 ? 1 : g > np ? np : g;
                while (*q && *q != ',') q++;
                if (*q) q++;
            }
        }
        else if (!strcmp(k, "s")) {
            char *ss = NULL;
            int si = 0;
            for (char *it = strtok_r((char *)v, ";", &ss); it && si < NSLOT; it = strtok_r(NULL, ";", &ss), si++) {
                unsigned id = 0; int on = 0, x[9] = {0};
                sscanf(it, "%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", &id, &on, &x[0], &x[1], &x[2], &x[3], &x[4], &x[5], &x[6], &x[7], &x[8]);
                int t = fx_index_of_id(id);
                if (t <= 0 || (FX[t].fam == FAM_NAM && t >= FX_VISIBLE)) { set_type(e, si, 0); e->P[si].ed.on = on; continue; }
                set_type(e, si, t);
                t = e->P[si].ed.type;
                e->P[si].ed.on = on;
                for (int q = 0; q < FX[t].np; q++) { e->P[si].ed.raw[q] = x[q] < 0 ? 0 : x[q] > FX[t].p[q].max ? FX[t].p[q].max : x[q]; e->P[si].ed.fine[q] = -1.0f; }
            }
            for (; si < NSLOT; si++) set_type(e, si, 0);
        }
        else if (!strcmp(k, "fn")) {   /* 4.4.3: exact knob positions, after |s= (a knob keeps one only where it agrees with its step) */
            const char *q = v;
            for (int i = 0; i < NSLOT && *q; i++) {
                slot_t *c = &e->P[i].ed;
                for (int kk = 0; kk < 9 && *q && *q != ';'; kk++) {
                    int fv = atoi(q);
                    if (kk < FX[c->type].np && fv >= 0 && fv <= 1000000) {
                        float f = (float)(fv / 1000000.0); int mx = FX[c->type].p[kk].max;
                        if (mx > 0 && (int)lroundf(f * mx) == c->raw[kk]) { c->fine[kk] = f; e->P[i].hnorm[kk] = f; }
                    }
                    while (*q && *q != ',' && *q != ';') q++;
                    if (*q == ',') q++;
                }
                while (*q && *q != ';') q++;
                if (*q == ';') q++;
            }
        }
    }
    free(buf);
    bump(e);
}

static int eng_get(void *inst, const char *key, char *buf, int len);
/* 4.1.4: a state from the host. If it carries this plugin's id and the live file for that id is newer than it (the host put
 * back an older copy: MPC around a bypass), the live state loads instead -- unless another live instance holds the id (a
 * duplicated track: that one gets a new id) or the live file is older than LIVE_MAX_S (an old project opened again). */
#define LIVE_MAX_S 180
static void state_in(eng_t *e, const char *val) {
    unsigned long long cid = 0; unsigned ced = 0;
    const char *p = strstr(val, "|id="); if (p) cid = strtoull(p + 4, NULL, 16);
    p = strstr(val, "|ed="); if (p) ced = (unsigned)strtoul(p + 4, NULL, 10);
    char *live = NULL;
    const char *use = val, *why = "applied";
    if (cid && id_taken(e, cid)) { why = "applied (copy of a live instance: new id)"; cid = 0; }
#ifndef ZS_NO_FILES
    else if (cid) {
        char path[480]; struct stat st;
        live_path(e, cid, path, sizeof path);
        if (!stat(path, &st) && time(NULL) - st.st_mtime <= LIVE_MAX_S) {
            size_t ln; FILE *f = fopen(path, "rb");
            if (f) { live = calloc(1, 8192); ln = live ? fread(live, 1, 8191, f) : 0; fclose(f); if (live) live[ln] = 0; }
            const char *q = live ? strstr(live, "|ed=") : NULL;
            unsigned led = q ? (unsigned)strtoul(q + 4, NULL, 10) : 0;
            if (live && !strncmp(live, "SC4|", 4) && led > ced) { use = live; why = "REPLACED by the newer live state"; }
        }
    }
#endif
    tlogf(e, "state in (id %016llx ed %u, %d chars): %s", cid, ced, (int)strlen(val), why);
    load_state(e, use);
    if (use == live) { const char *q = strstr(live, "|ed="); e->edits = q ? (unsigned)strtoul(q + 4, NULL, 10) : e->edits; }
    else e->edits = ced;
    e->edits_saved = e->edits;
    if (cid) e->iid = cid; else if (!e->iid) e->iid = new_id(e);
    reg_set(e, e->iid);
    free(live);
}
/* the worker: keep the live file current (at most ~3 writes a second, after changes settle for 0.3 s) */
static void live_write(eng_t *e) {
#ifdef ZS_NO_FILES   /* 4.2 (MPC Plugin SDK build): nothing written behind the user's back; the host's state is the only state */
    (void)e; return;
#endif
    unsigned ed = e->edits;
    if (ed == e->edits_saved || mono_s() - e->edit_t < 0.3) return;
    char st[8192];   /* 4.1.5: per call -- two instances (two workers) shared it */
    char dir[440], path[480], tmp[490];
    snprintf(dir, sizeof dir, "%s/.live", e->data_dir[0] ? e->data_dir : "/sdcard/ZStomp");
    mkdir(e->data_dir[0] ? e->data_dir : "/sdcard/ZStomp", 0755); mkdir(dir, 0755);
    live_path(e, e->iid, path, sizeof path);
    snprintf(tmp, sizeof tmp, "%s.tmp", path);
    if (eng_get(e, "state", st, sizeof st) <= 0) return;
    FILE *f = fopen(tmp, "wb");
    if (!f) return;
    int ok = fputs(st, f) >= 0;
    ok &= fclose(f) == 0;
    if (ok) rename(tmp, path); else unlink(tmp);
    e->edits_saved = ed;
}
static void tlog_flush(eng_t *e) {   /* worker, without fm */
#ifdef ZS_NO_FILES   /* 4.2: no log file */
    pthread_mutex_lock(&e->fm); e->tlog_n = 0; pthread_mutex_unlock(&e->fm); return;
#endif
    char (*lines)[112] = NULL; int n = 0;
    pthread_mutex_lock(&e->fm);
    if (e->tlog_n) { lines = malloc(sizeof e->tlog); if (lines) { memcpy(lines, e->tlog, sizeof e->tlog); n = e->tlog_n; } e->tlog_n = 0; }
    pthread_mutex_unlock(&e->fm);
    if (!n) return;
    char path[480], old[490];
    snprintf(path, sizeof path, "%s/hostlog.txt", e->data_dir[0] ? e->data_dir : "/sdcard/ZStomp");
    struct stat st;
    if (!stat(path, &st) && st.st_size > 400000) { snprintf(old, sizeof old, "%s.1", path); rename(path, old); }
    FILE *f = fopen(path, "a");
    if (f) { for (int i = 0; i < n; i++) fprintf(f, "%016llx %s\n", e->iid, lines[i]); fclose(f); }
    free(lines);
}

static void eng_set(void *inst, const char *key, const char *val) {
    eng_t *e = inst;
    int suf;
    const kent_t *ke = key_of(key, &suf);
    if (!ke || suf != SUF_NONE) return;
    float f = (float)atof(val);
    int iv = (int)lroundf(f), s = ke->slot;
    pedal_t *P = &e->P[s];
    slot_t *sl = &P->ed;
    switch (ke->op) {   /* 4.1.4: what the live state follows */
    case K_SEL: case K_ON: case K_FSW: case K_CASE: case K_KNOB: case K_PARAM: case K_PATCH: case K_MASTER: case K_PEDAL:
        if (ke->op != K_FSW || f > 0.5f) { e->edits++; e->edit_t = mono_s(); }
        break;
    default: break;
    }
    switch (ke->op) {
    case K_STATE: state_in(e, val); return;
    case K_TRACE: tlogf(e, "%s", val); return;
    case K_MASTER: e->master_f = clampf(f, 0, 150); e->master = (int)lroundf(e->master_f); return;
    case K_LFOBPM: e->host_bpm = f; return;
    case K_PEDAL: e->pedal = iv != 0; bump(e); return;
    case K_PATCH:   /* 4.1.1: the host writing back the patch that is already loaded (MPC does on bypass, restart and screen
                     * rebuilds) must not reload it over the user's edits; a different patch loads */
        if (iv != e->patch && !(e->patch < 0 && iv == MAXPATCH - 1)) select_patch(e, iv);   /* (-1 reads as the last slot) */
        return;
    case K_RESCAN:
        if (f > 0.5f) { pthread_mutex_lock(&e->fm); e->req_scan = 1; snprintf(e->status, sizeof e->status, "Scanning..."); kick(e); pthread_mutex_unlock(&e->fm); bump(e); }
        return;
    case K_SAVE:
#ifdef ZS_NO_FILES   /* 4.3 (SDK build): nothing is written to the drive; the project keeps the chain */
        return;
#endif
        if (f > 0.5f) {
            zpatch_t p;
            current_as_zpatch(e, &p);
            pthread_mutex_lock(&e->fm);
            e->save_patch = p; e->req_save = 1; kick(e);
            pthread_mutex_unlock(&e->fm);
            bump(e);
        }
        return;
    case K_CASE: { int c = iv < 0 ? 0 : iv >= N_CASES ? N_CASES - 1 : iv; if (c != P->cse) { P->cse = c; bump(e); } return; }
    case K_SEL: {
        int o = iv < 0 ? 0 : iv > NV ? NV : iv;
        if (o != opt_of_type(sl->type)) { int on = sl->type ? sl->on : 1; tlogf(e, "pedal %d effect %d -> %d", s + 1, opt_of_type(sl->type), o); set_type(e, s, o); sl->on = o && on; bump(e); }
        return;
    }
    case K_ON: sl->on = sl->type && iv; bump(e); return;
    case K_FSW:   /* only this pedal's on/off (or a looper's record / play) */
        if (f > 0.5f) {
            if (FX[sl->type].fam == FAM_LOOPER && sl->on) P->fsw_event = 1;
            else if (sl->type) sl->on = !sl->on;
            bump(e);
        }
        return;
    case K_PAGE: if (f > 0.5f) { P->page = P->page % npages(sl) + 1; bump(e); } return;
    case K_KNOB: { int k = proxy_knob(e, s, ke->arg); set_knob(e, s, k, f); if (k >= 0) changed(e, s, 0, k); return; }
    case K_PARAM: { set_knob(e, s, ke->arg, f); int j = ke->arg - (P->page - 1) * 3; if (j >= 0 && j < 3) changed(e, s, 1, j); return; }
    default: return;
    }
}

/* ================================================================== get */
static const char *fam_word(int fam) {
    static const char *const W[FAM_COUNT] = {"Empty", "Delay", "Reverb", "Chorus / mod", "Phaser", "Tremolo / pan", "Pitch",
                                             "Ring mod", "Filter", "EQ", "Drive", "Amp", "Compressor", "Gate", "Synth",
                                             "Lo-fi", "Glitch", "Looper", "NAM", "Cab IR", "Channel strip", "Dynamics", "Tape",
                                             "Retro colour", "Scream", "IR reverb", "Synth filter", "Tetrachrome", "Terrarium",
                                             "Artist rig"
#ifdef HAVE_BQ
                                             , "Boutique"
#endif
                                             };
    return fam >= 0 && fam < FAM_COUNT ? W[fam] : "";
}
static int put_str(char *buf, int len, const char *s) { return snprintf(buf, len, "%s", s[0] ? s : " "); }
static int put_int(char *buf, int len, int v) {
    char t[12]; int n = 0; unsigned u = v < 0 ? (unsigned)-v : (unsigned)v;
    do { t[n++] = (char)('0' + u % 10); u /= 10; } while (u && n < 11);
    if (v < 0) t[n++] = '-';
    if (len <= n) return snprintf(buf, len, "%d", v);
    for (int i = 0; i < n; i++) buf[i] = t[n - 1 - i];
    buf[n] = 0;
    return n;
}
static int knob_text(eng_t *e, int s, int k, char *buf, int len) {
    slot_t *sl = &e->P[s].ed;
    if (k < 0) return snprintf(buf, len, " ");
    if (FX[sl->type].fam == FAM_CAB && FX[sl->type].p[k].role == R_DEPTH2) return snprintf(buf, len, "IR %d", sl->raw[k] + 1);
    fx_knob_text(sl, k, bpm_now(e), buf, len);
    return buf[0] ? (int)strlen(buf) : snprintf(buf, len, " ");
}
static int ir_text(eng_t *e, int s, char *buf, int len) {   /* the pedal's IR readout */
    pedal_t *P = &e->P[s];
    int code = ir_code(&P->ed);
    if (!code) return FX[P->ed.type].fam == FAM_RIG ? snprintf(buf, len, "CAB  built-in voicing") : snprintf(buf, len, " ");
    int isnam = code >= 3000, rev = code >= 2000 && !isnam;
    int idx = code - (isnam ? 3000 : rev ? 2000 : 1000), n = isnam ? e->n_nam : rev ? e->n_rv : e->n_ir;
    const char *w = isnam ? "AMP" : rev ? "SPACE" : "CAB";
    if (isnam && n && idx > n) return snprintf(buf, len, "AMP %d  empty: %d models in NAM/", idx, n);
    if (P->dsp.ir_have == code && P->ir_name[0]) return snprintf(buf, len, "%s %d/%d  %s", w, idx, n, P->ir_name);
    if (!n) return snprintf(buf, len, isnam ? "AMP  none: add .nam to NAM/" : rev ? "SPACE  none: add .wav to ReverbIR/" : "CAB  none: add .wav to IR/");
    return snprintf(buf, len, "%s %d/%d  loading...", w, idx, n);
}

static int eng_get(void *inst, const char *key, char *buf, int len) {
    eng_t *e = inst;
    if (len > 0) buf[0] = 0;   /* 4.1: an unknown or write-only key reads as empty, never as stale text */
    if (key[0] == 'p' && !strncmp(key, "patch:", 6)) {   /* the wrapper's program names */
        int i = atoi(key + 6);
        char nm[16];
        if (i >= 0 && i < patch_count(e) && patch_name(e, i, nm, sizeof nm)) return snprintf(buf, len, "%03d %s", i + 1, nm);
        return snprintf(buf, len, "%03d ---", i + 1);
    }
    int suf;
    const kent_t *ke = key_of(key, &suf);
    if (!ke) return 0;
    int s = ke->slot;
    pedal_t *P = &e->P[s];
    slot_t *sl = &P->ed;
    const fxdef_t *d = &FX[sl->type];
    switch (ke->op) {
    case K_REV: return suf ? 0 : put_int(buf, len, (int)e->rev);
    case K_STATE: {
        if (suf) return 0;
        int n = snprintf(buf, len, "SC4|id=%016llx|ed=%u|m=%d|pd=%d|pt=%d|pn=%s|cs=", e->iid, e->edits, e->master, e->pedal, e->patch, e->pname);
        for (int i = 0; i < NSLOT && n < len; i++) n += snprintf(buf + n, len - n, i ? ",%d" : "%d", e->P[i].cse);
        n += snprintf(buf + n, len - n > 0 ? len - n : 0, "|s=");
        for (int i = 0; i < NSLOT && n < len; i++) {
            const slot_t *c = &e->P[i].ed;
            n += snprintf(buf + n, len - n, "%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d;", (unsigned)FX[c->type].id, c->on,
                          c->raw[0], c->raw[1], c->raw[2], c->raw[3], c->raw[4], c->raw[5], c->raw[6], c->raw[7], c->raw[8]);
        }
        /* 4.2: each pedal's knob page (which three knobs its screen knobs turn), after |s= since a new type resets it */
        n += snprintf(buf + n, len - n > 0 ? len - n : 0, "|pg=");
        for (int i = 0; i < NSLOT && n < len; i++) n += snprintf(buf + n, len - n, i ? ",%d" : "%d", e->P[i].page);
        /* 4.4.3: each knob's exact position (0..1000000), not only its step: a knob turned between steps came back on the
         * nearest step, so a loaded chain sounded and looked a little different from the one saved. -1 = on its step.
         * Older versions skip the unknown key. */
        n += snprintf(buf + n, len - n > 0 ? len - n : 0, "|fn=");
        for (int i = 0; i < NSLOT && n < len; i++) {
            const slot_t *c = &e->P[i].ed;
            for (int k = 0; k < 9 && n < len; k++) {
                float f = c->fine[k];
                int mx = k < FX[c->type].np ? FX[c->type].p[k].max : 0;
                int v = mx > 0 && f >= 0.0f && f <= 1.0f && (int)lroundf(f * mx) == c->raw[k] ? (int)lround(f * 1000000.0) : -1;   /* only where it agrees with its step */
                n += snprintf(buf + n, len - n, k ? ",%d" : "%d", v);
            }
            if (n < len) n += snprintf(buf + n, len - n, ";");
        }
        return n < len ? n : len - 1;
    }
    case K_MASTER: if (suf == SUF_DISPLAY) return snprintf(buf, len, "%d", (int)lroundf(e->master_f));
        return suf ? 0 : lroundf(e->master_f) == e->master ? snprintf(buf, len, "%.4f", e->master_f) : put_int(buf, len, e->master);
    case K_PEDAL: return suf ? 0 : put_int(buf, len, e->pedal);
    case K_PATCH:
        if (suf == SUF_DISPLAY) return e->patch < 0 ? snprintf(buf, len, "--- %s", e->pname) : snprintf(buf, len, "%03d %s", e->patch + 1, e->pname);
        return suf ? 0 : put_int(buf, len, e->patch < 0 ? MAXPATCH - 1 : e->patch);   /* no chain yet: the empty last slot, so any program picks */
    case K_RESCAN: case K_SAVE: return suf ? 0 : put_int(buf, len, 0);
    case K_STATUS: {
        if (suf) return 0;
        pthread_mutex_lock(&e->fm);
        int n = put_str(buf, len, e->status);
        pthread_mutex_unlock(&e->fm);
        return n;
    }
    case K_PNAME_G: return suf ? 0 : snprintf(buf, len, "%s", e->pname[0] ? e->pname : "(unnamed)");
    /* ---- per pedal */
    case K_CASE:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", CASE_NAMES[P->cse]);
        return suf ? 0 : put_int(buf, len, P->cse);
    case K_SEL:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", sl->type ? d->name : "THRU");
        return suf ? 0 : put_int(buf, len, opt_of_type(sl->type));
    case K_TG: case K_TF: { if (suf) return 0; int o = opt_of_type(sl->type); return put_int(buf, len, ke->op == K_TG ? o / TITLE_PER : o % TITLE_PER); }
    case K_ON: return suf ? 0 : put_int(buf, len, sl->on);
#ifdef ZFX
    case K_LED: return suf ? 0 : put_int(buf, len, sl->on && sl->type ? 1 : 0);
#else
    case K_LED: return suf ? 0 : put_int(buf, len, e->pedal && sl->on && sl->type ? 1 : 0);
#endif
    case K_CAT: return suf ? 0 : put_int(buf, len, d->cat);
    case K_FSW: case K_PAGE: return suf ? 0 : put_int(buf, len, 0);
    case K_NAME: return suf ? 0 : snprintf(buf, len, "%s", sl->type ? d->name : "EMPTY");
    case K_PG: return suf ? 0 : sl->type ? snprintf(buf, len, "PG %d/%d", P->page, npages(sl)) : snprintf(buf, len, " ");
    case K_NUM: { if (suf) return 0; int o = opt_of_type(sl->type); return o ? snprintf(buf, len, "%d/%d", o, NV) : snprintf(buf, len, " "); }
    case K_TNUM: { if (suf) return 0; int o = opt_of_type(sl->type); return o ? snprintf(buf, len, "%d/%d", TNUM_K[o], TNUM_N[d->cat]) : snprintf(buf, len, " "); }
    case K_INFO:
        if (suf) return 0;
#ifdef ZFX
        if (!sl->type) return snprintf(buf, len, "Pick an effect: the arrows or a tap");   /* 4.4: arrows on the screen */
#else
        if (!sl->type) return snprintf(buf, len, "Empty - pick an effect");
#endif
#ifdef HAVE_BQ
        { extern const char *zbl_type(int p); if (d->fam == FAM_BQ) return snprintf(buf, len, "%s", zbl_type((int)FXV[sl->type][0] - 1)); }
#endif
        return snprintf(buf, len, "%s", fam_word(d->fam));   /* 4.2: the knob count is on screen already */
#ifdef ZFX
    case K_DESC: return suf ? 0 : put_str(buf, len, sl->type ? FXD[sl->type][ke->arg] : " ");   /* 4.3: no "pick an effect" twice */
#else
    case K_DESC: return suf ? 0 : put_str(buf, len, FXD[sl->type][ke->arg]);
#endif
    case K_IR: return suf ? 0 : ir_text(e, s, buf, len);
    case K_PNAME: return suf ? 0 : snprintf(buf, len, "%s", ke->arg < d->np ? d->p[ke->arg].name : " ");
    case K_SNAME: { if (suf) return 0; int k = proxy_knob(e, s, ke->arg); return snprintf(buf, len, "%s", k < 0 ? " " : d->p[k].name); }
    case K_SVAL: return suf ? 0 : knob_text(e, s, proxy_knob(e, s, ke->arg), buf, len);
    case K_KNOB: case K_PARAM: {
        int k = ke->op == K_KNOB ? proxy_knob(e, s, ke->arg) : ke->arg;
        if (k >= d->np) k = -1;
        if (suf == SUF_NONE) return snprintf(buf, len, "%.5f", knob_norm(e, s, k));
        if (suf == SUF_NAME) return snprintf(buf, len, "%s", k < 0 ? "-" : d->p[k].name);
        if (suf == SUF_DISPLAY) return knob_text(e, s, k, buf, len);
        return 0;
    }
    default: return 0;
    }
}

/* ================================================================== audio */
/* an effect change, after the old one faded out: the new effect, with the memory it needs attached */
static uint8_t missing_mem(const pedal_t *P);
static void take_type(pedal_t *P) {
    slot_t *u = &P->ed, *d = &P->dsp;
    if (P->mem_ready) {
        if (P->mem_whole) {   /* separate groups give way to one arena (the old ones are freed on the worker) */
            for (int g = 0; g < NGROUP; g++) { P->mem_gc[g] = P->grp[g]; P->grp[g] = NULL; }
            P->whole = P->mem_whole; P->mem_whole = NULL;
            d->have = 0;
            fx_attach_whole(d, P->whole);
        } else for (int g = 0; g < NGROUP; g++) if (P->mem_new[g]) { P->grp[g] = P->mem_new[g]; P->mem_new[g] = NULL; fx_attach(d, 1 << g, P->grp[g]); }
        P->mem_want = 0;
        P->mem_ready = 0;
    }
    uint8_t miss = missing_mem(P);
    if (miss) { P->mem_want = miss; P->swap = 1; P->gain = 0.0f; return; }   /* still short (the effect changed again): wait, silent */
    fx_set_type(d, u->type);
    memcpy(d->raw, u->raw, sizeof d->raw);
    memcpy(d->fine, u->fine, sizeof d->fine);
    d->on = u->on;
    d->tail_left = 0;
    P->gain = 0.0f;
    P->swap = 0;
}
/* 4.1: take the new effect with the worker's lock held (trylock: never waits on the audio thread). On ARM the worker's
 * writes of the new memory are only guaranteed visible after the lock; without it a fast effect change could attach
 * memory the worker had not finished publishing. Returns 0 if the worker holds the lock: the swap waits a block. */
static int take_type_locked(eng_t *e, pedal_t *P) {
    if (pthread_mutex_trylock(&e->fm)) return 0;
    take_type(P);
    pthread_mutex_unlock(&e->fm);
    return 1;
}
/* the memory the edited effect needs that the pedal doesn't have yet (BUF_WHOLE: one arena) */
static uint8_t missing_mem(const pedal_t *P) {
    uint8_t need = fx_need(P->ed.type), have = P->dsp.have;
    if (need & BUF_WHOLE) return have & BUF_WHOLE ? 0 : BUF_WHOLE;
    if (have & BUF_WHOLE) return 0;
    return (uint8_t)(need & ~have & 63);
}

static void process_block(eng_t *e, float *L, float *R, int n) {
    int want_worker = 0;
    /* follow the edited chain: knobs and on/off directly (smoothed in fx), effect types through a fade */
    for (int i = 0; i < NSLOT; i++) {
        pedal_t *P = &e->P[i];
        slot_t *u = &P->ed, *d = &P->dsp;
        if (u->type != d->type) {
            uint8_t miss = missing_mem(P);
            if (miss && !P->mem_ready) { if (P->mem_want != miss) { P->mem_want = miss; want_worker = 1; } }   /* keep playing the old one */
            else if (d->type && P->gain > 0.0f) P->swap = 1;
            else if (!take_type_locked(e, P)) P->swap = 1;
        } else if (!P->swap) {
            memcpy(d->raw, u->raw, sizeof d->raw);
            memcpy(d->fine, u->fine, sizeof d->fine);
            d->on = u->on;
        }
        /* its IR: say what it needs, take a loaded one in */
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
    /* an amp straight into the CabIR pedal runs at line level (the IR is its only cab) */
    for (int i = 0; i < NSLOT; i++) {
        int j = i + 1;
        while (j < NSLOT && (!e->P[j].dsp.type || !e->P[j].dsp.on)) j++;
        e->P[i].dsp.line_out = j < NSLOT && FX[e->P[j].dsp.type].fam == FAM_CAB;
    }
    if (want_worker) e->kick_pending = 1;
    if (e->kick_pending && pthread_mutex_trylock(&e->fm) == 0) { pthread_cond_signal(&e->fc); pthread_mutex_unlock(&e->fm); e->kick_pending = 0; }

    fxctx_t c = {bpm_now(e), NULL, NULL, 0};
    float dryL[128], dryR[128], wl[128], wr[128];
    memcpy(dryL, L, sizeof(float) * n);
    memcpy(dryR, R, sizeof(float) * n);
    for (int i = 0; i < NSLOT; i++) {
        pedal_t *P = &e->P[i];
        slot_t *s = &P->dsp;
        if (fx_settle(s, CLEAR_BUDGET)) { P->gain = 0; s->tail_left = 0; continue; }   /* the old effect's memory clearing */
        if (!s->type) { P->gain = 0; s->tail_left = 0; continue; }
        float target = s->on && !P->swap ? 1.0f : 0.0f;
        int active = s->on || P->gain > 0.0f;
        if (!active && s->tail_left <= 0) continue;
        c.fsw_event = P->fsw_event;
        if (active) {
            memcpy(wl, L, sizeof(float) * n);
            memcpy(wr, R, sizeof(float) * n);
            fx_run(s, wl, wr, n, &c);
            float g = P->gain;
            if (g >= 1.0f && target >= 1.0f) {
                memcpy(L, wl, sizeof(float) * n);
                memcpy(R, wr, sizeof(float) * n);
            } else {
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
        } else {   /* switched off: a delay or reverb rings out on its own */
            memset(wl, 0, sizeof(float) * n);
            memset(wr, 0, sizeof(float) * n);
            fx_run(s, wl, wr, n, &c);
            for (int j = 0; j < n; j++) { L[j] += wl[j]; R[j] += wr[j]; }
            s->tail_left -= n;
        }
        P->fsw_event = 0;
    }
    for (int i = 0; i < NSLOT; i++) {   /* faded out: the new effect comes in when its memory is there */
        pedal_t *P = &e->P[i];
        if (P->swap && P->gain <= 0.0f && (!missing_mem(P) || P->mem_ready)) take_type_locked(e, P);
    }
    /* the whole plugin's on/off and output level */
#if defined(ZFX) || defined(ZS_NO_ALLFX)   /* 4.3: Z-Rack (and Z-Stomp 4.3) have no all-FX switch (the MPC bypasses the
                                              * plugin); a project saved with it off still plays */
    float target = 1.0f, g = e->byp_gain;
#else
    float target = e->pedal ? 1.0f : 0.0f, g = e->byp_gain;
#endif
    float step = 1.0f / (0.01f * SR);
    float mg0 = e->mg, mg1 = e->master / 100.0f, dmg = (mg1 - mg0) / n;
    int settled = g == target && mg0 == mg1;
    for (int j = 0; j < n; j++) {
        float l, r, mg;
        if (settled) { mg = mg1; l = (g >= 1.0f ? L[j] : dryL[j]) * mg; r = (g >= 1.0f ? R[j] : dryR[j]) * mg; }
        else {
            g += target > g ? step : -step;
            g = clampf(g, 0, 1);
            mg = mg0 + dmg * (j + 1);
            l = (dryL[j] + (L[j] - dryL[j]) * g) * mg; r = (dryR[j] + (R[j] - dryR[j]) * g) * mg;
        }
        if (!(l == l)) l = 0;
        if (!(r == r)) r = 0;
        if (fabsf(l) > 0.8f) l = (l > 0 ? 1.0f : -1.0f) * (0.8f + 0.2f * softclip((fabsf(l) - 0.8f) * 5.0f));
        if (fabsf(r) > 0.8f) r = (r > 0 ? 1.0f : -1.0f) * (0.8f + 0.2f * softclip((fabsf(r) - 0.8f) * 5.0f));
        L[j] = l; R[j] = r;
    }
    e->byp_gain = g;
    e->mg = mg1;
}

/* 4.3: overs bend in above -1 dBFS instead of clipping flat at full scale (a hot transient through a comp or a rig was
 * squared off); anything below is untouched. A NaN from a broken knob path comes out as silence, not a full-scale click. */
static inline int16_t to16(float f) {
    if (!(f == f)) f = 0.0f;
    float a = fabsf(f);
    if (a > 0.89f) f = (f > 0 ? 1.0f : -1.0f) * (0.89f + 0.11f * tanhf((a - 0.89f) / 0.11f));
    f *= 32767.0f;
    return f > 32767.0f ? 32767 : f < -32768.0f ? -32768 : (int16_t)lrintf(f);
}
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
    e->proc_t = mono_s();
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

/* the controls a knob turn moved, one key per call (the wrapper asks once per block, under the engine lock) */
int mpc_engine_changed(void *inst, char *key, int len) {
    eng_t *e = inst;
    if (!e || e->chn <= 0) return 0;
    uint8_t c = e->chq[--e->chn];
    char b[16]; int n = 0;
    b[n++] = 's'; b[n++] = (char)('1' + (c >> 5)); b[n++] = '_'; b[n++] = (c >> 4 & 1) ? 'k' : 'p'; b[n++] = (char)('1' + (c & 15)); b[n] = 0;
    if (len <= n) return 0;
    memcpy(key, b, (size_t)n + 1);
    return n;
}
