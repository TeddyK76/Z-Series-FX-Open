/* engine.c -- Z-Stomp 3.0 (and Z-FX, -DZFX): four stompboxes in a row for MPC OS (mpc_engine(), wrapper/engine.h).
 *
 * Each pedal is one effect slot with its own screen, three knobs that edit a page of three parameters (tap the
 * screen for the next page), an effect selector (Q-Link or the arrows), and a footswitch (on/off, or the looper's
 * record/play when the pedal is a looper). The PEDAL pages show all nine parameters of one pedal; the LIBRARY page
 * loads and saves patches, randomizes (by style, keeping locked pedals) and morphs (small random moves), with undo.
 *
 * Files (scanned on a worker thread, never on the audio thread) live in <plugin folder>/ZStompData and in
 * ZStomp/ folders on /sdcard and /media/<card> (StompCDR/ folders are still read):
 *   IR/<name>.wav       cab impulse responses (the CabIR effect)
 *   Patches/<name>.syx  pedal patch dumps (single or bank), .json Patch Editor libraries, .txt hex dumps
 * Patches with more than four effects keep their first four.
 *
 * 3.0 (rewritten in 2.5), for a quick load and a light, responsive plugin:
 *  - every parameter key is looked up once in a hash table (key -> what it is, which pedal, which knob) instead of
 *    walking chains of string compares; the wrapper reads every value and text on the audio thread (its 100 ms poll),
 *    so each read is now a hash and a switch;
 *  - per-effect facts the screens ask for (its number in its type, page count, browsable twin, id lookup) are tables
 *    built once per process;
 *  - the delay-line memory is mapped pre-faulted and zeroed by the kernel in one call (no 13 MB memset at load);
 *  - an effect change no longer clears the old effect's memory inside one audio block: only the buffers it used are
 *    cleared, a slice per block (fx_settle), while the pedal stays silent -- no CPU spike, no dropout;
 *  - readouts that only need a number read the worker's counters without taking its lock.
 * Behaviour, parameters and the saved state ("SC2|...") are unchanged. */
#include "engine.h"
#include "fx.h"
#include "cases.h"
#include "ir.h"
#include "patch.h"
#include "factory.h"
#include <dirent.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#ifndef NSLOT
#define NSLOT 4   /* Z Stomp: four pedals; Z-FX builds this engine with -DNSLOT=1 -DZFX */
#endif
#define MAXFILES 199
#define MAXPATCH 512   /* 3.6: 300+ factory patches and room for the user's own */
#define LIBROWS 8
#define HIST 16
#define TAIL_FRAMES (int)(8.0f * SR)
#define NV (FX_VISIBLE - 1)            /* browsable effects: FX[1..NV] */
#define CLEAR_BUDGET (64u * 1024u)     /* floats of an old effect's memory cleared per pedal per block (256 KB) */

typedef struct { char path[320]; char name[48]; } fent_t;
typedef struct { int type[NSLOT], on[NSLOT], raw[NSLOT][9]; char name[11]; } snap_t;
enum { ST_ALL, ST_CLEAN, ST_DIRT, ST_AMBIENT, ST_WEIRD, ST_COUNT };
static const char *const STYLE_NAMES[ST_COUNT] = {"ALL", "CLEAN", "DIRT", "AMBIENT", "WEIRD"};

typedef struct {
    slot_t sl[NSLOT];        /* the chain as edited (screen/params); never runs audio */
    slot_t dsp[NSLOT];       /* the chain as heard: follows sl at block boundaries, crossfading type changes */
    int swap[NSLOT];
    int ir_xf;
    float *arena;
    size_t arena_bytes;
    int arena_mapped;
    float gain[NSLOT];
    int master, pedal, patch, tempo;
    int page[NSLOT], lock[4], fsw_pending[NSLOT];   /* (lock and cse keep 4: the state line has four of each) */
    int cse[4];           /* each pedal's case finish (SETTINGS page) */
    /* the exact positions the host last set (anti-jitter): reported back instead of raw/max while they still round to
     * the stored value, so the wrapper's 100 ms read-back never snaps a knob that's being turned to a coarser step */
    float hnorm[NSLOT][9];
    float master_f, tempo_f;
    int style, morph_amt, rnd_count, lib_top;
    float host_bpm, byp_gain, mg;
    char pname[11], psrc[48];
    unsigned rev;
    uint8_t chq[32]; int chn;
    int ir_pick;              /* 3.6: the IR a patch loaded before the first scan asked for (taken by the scan) */   /* 3.3: twin controls a knob turn moved (mpc_engine_changed), not a display_rev sweep */
    uint32_t rng;
    snap_t hist[HIST];
    int nhist;

    /* files (worker thread; shared under fm; the counters are also read without it) */
    pthread_t th;
    int th_ok;
    pthread_mutex_t fm;
    pthread_cond_t fc;
    int quit, req_scan, req_save, want_ir;
    char data_dir[400];
    fent_t *ir_list;
    volatile int n_ir, n_user, ir_sel;   /* ir_sel: list index + 1 (0 = none) */
    int n_patfiles;
    zpatch_t *user;          /* patches found in files */
    char (*user_src)[48];    /* the file each came from */
    ir_kernel_t *ir_cur, *ir_pending, *ir_garbage;
    char ir_want[48];
    zpatch_t save_patch;
    char status[64];
} eng_t;

/* ================================================================== tables built once */
static int8_t TNUM_K[FX_COUNT];     /* an effect's number within its type (screen top row), 0 = not browsable */
static int16_t TNUM_N[CAT_COUNT];   /* how many browsable effects each type has */
static int16_t TWIN[FX_COUNT];      /* the browsable effect a patch-only variant plays as (0 = none) */
static int8_t NPAGES[FX_COUNT];     /* knob pages of three */
typedef struct { uint32_t id; int16_t t; } idx_t;
static idx_t BYID[FX_COUNT];        /* (id, index) sorted by id, for patches and saved states */

static int twin_slow(int t) {
    if (t <= 0 || t >= FX_COUNT) return 0;
    if (t < FX_VISIBLE) return t;
    char base[48];
    snprintf(base, sizeof base, "%s", FX[t].name);
    char *o = strstr(base, " (old");
    if (o) *o = 0;
    if (!strncmp(base, "CabIR", 5)) base[5] = 0;
    for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, base)) return i;
    return 0;
}
static int cmp_id(const void *a, const void *b) {
    uint32_t x = ((const idx_t *)a)->id, y = ((const idx_t *)b)->id;
    return x < y ? -1 : x > y;
}

/* ---- parameter keys: one hash lookup per read or write ---- */
enum {
    K_NONE, K_STATE, K_REV, K_MASTER, K_LFOBPM, K_TEMPO, K_PEDAL, K_PATCH, K_STYLE, K_MORPHAMT, K_RANDOMIZE, K_MORPH,
    K_UNDO, K_GRP, K_IRFILE, K_RESCAN, K_SAVE, K_STATUS, K_TOPPATCH, K_INFONAME, K_INFOSRC, K_INFOMETA, K_INFOFX, K_LIB,
    /* per pedal */
    K_CASE, K_CS, K_SEL, K_ON, K_LOCK, K_FSW, K_PAGE, K_KNOB, K_PARAM, K_NAME, K_PG, K_INFO, K_SNAME, K_SVAL, K_CAT,
    K_HALF, K_TA, K_TB, K_TNUM, K_NUM, K_LED, K_DESC, K_TG, K_TF,
};
enum { SUF_NONE, SUF_DISPLAY, SUF_NAME, SUF_ON };
typedef struct { char key[24]; uint8_t op, slot, arg; } kent_t;
#define KH 2048                      /* power of two, > 3x the keys */
static kent_t KTAB[KH];
static uint32_t khash(const char *s, int n) { uint32_t h = 2166136261u; for (int i = 0; i < n; i++) h = (h ^ (uint8_t)s[i]) * 16777619u; return h; }
static void kadd(const char *k, int op, int slot, int arg) {
    uint32_t h = khash(k, (int)strlen(k)) & (KH - 1);
    while (KTAB[h].op) h = (h + 1) & (KH - 1);
    snprintf(KTAB[h].key, sizeof KTAB[h].key, "%s", k);
    KTAB[h].op = (uint8_t)op; KTAB[h].slot = (uint8_t)slot; KTAB[h].arg = (uint8_t)arg;
}
static const kent_t *klook(const char *k, int n) {
    uint32_t h = khash(k, n) & (KH - 1);
    while (KTAB[h].op) {
        if (!strncmp(KTAB[h].key, k, (size_t)n) && !KTAB[h].key[n]) return &KTAB[h];
        h = (h + 1) & (KH - 1);
    }
    return NULL;
}
/* "s2_k1_display" -> the s2_k1 entry, SUF_DISPLAY */
static const kent_t *key_of(const char *key, int *suf) {
    int n = (int)strlen(key);
    const kent_t *e = klook(key, n);
    if (e) { *suf = SUF_NONE; return e; }
    static const struct { const char *s; int len, code; } SUF[] = {{"_display", 8, SUF_DISPLAY}, {"_name", 5, SUF_NAME}, {"_on", 3, SUF_ON}};
    for (int i = 0; i < 3; i++)
        if (n > SUF[i].len && !strcmp(key + n - SUF[i].len, SUF[i].s) && (e = klook(key, n - SUF[i].len))) { *suf = SUF[i].code; return e; }
    return NULL;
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
        {"state", K_STATE}, {"display_rev", K_REV}, {"master", K_MASTER}, {"lfo_bpm", K_LFOBPM}, {"tempo", K_TEMPO},
        {"pedal", K_PEDAL}, {"patch", K_PATCH}, {"style", K_STYLE}, {"morph_amt", K_MORPHAMT}, {"randomize", K_RANDOMIZE},
        {"morph", K_MORPH}, {"undo", K_UNDO}, {"ir_file", K_IRFILE}, {"rescan", K_RESCAN}, {"save", K_SAVE},
        {"status", K_STATUS}, {"top_patch", K_TOPPATCH}, {"info_name", K_INFONAME}, {"info_src", K_INFOSRC},
        {"info_meta", K_INFOMETA}};
    for (unsigned i = 0; i < sizeof G / sizeof G[0]; i++) kadd(G[i].k, G[i].op, 0, 0);
    kadd("grp_prev", K_GRP, 0, 0); kadd("grp_next", K_GRP, 0, 1);
    char k[24];
    for (int r = 0; r < LIBROWS; r++) { snprintf(k, sizeof k, "lib_%d", r + 1); kadd(k, K_LIB, 0, r); }
    static const struct { const char *k; int op; } P[] = {
        {"case", K_CASE}, {"sel", K_SEL}, {"fx", K_SEL}, {"on", K_ON}, {"lock", K_LOCK}, {"fsw", K_FSW}, {"page", K_PAGE},
        {"name", K_NAME}, {"pg", K_PG}, {"info", K_INFO}, {"cat", K_CAT}, {"half", K_HALF}, {"ta", K_TA}, {"tb", K_TB},
        {"tnum", K_TNUM}, {"num", K_NUM}, {"led", K_LED}, {"tg", K_TG}, {"tf", K_TF}};
    for (int s = 0; s < NSLOT; s++) {
        snprintf(k, sizeof k, "info_fx%d", s + 1); kadd(k, K_INFOFX, s, 0);
        for (unsigned i = 0; i < sizeof P / sizeof P[0]; i++) { snprintf(k, sizeof k, "s%d_%s", s + 1, P[i].k); kadd(k, P[i].op, s, 0); }
        for (int c = 0; c < N_CASES; c++) { snprintf(k, sizeof k, "s%d_cs_%d", s + 1, c + 1); kadd(k, K_CS, s, c); }
        for (int j = 0; j < 3; j++) {
            snprintf(k, sizeof k, "s%d_k%d", s + 1, j + 1); kadd(k, K_KNOB, s, j);
            snprintf(k, sizeof k, "s%d_n%d", s + 1, j + 1); kadd(k, K_SNAME, s, j);
            snprintf(k, sizeof k, "s%d_v%d", s + 1, j + 1); kadd(k, K_SVAL, s, j);
        }
        for (int j = 0; j < 9; j++) { snprintf(k, sizeof k, "s%d_p%d", s + 1, j + 1); kadd(k, K_PARAM, s, j); }
        for (int j = 0; j < 3; j++) { snprintf(k, sizeof k, "s%d_e%d", s + 1, j + 1); kadd(k, K_DESC, s, j); }
    }
}

/* ================================================================== helpers */
static int fx_index_of_id(uint32_t id) {
    if (!id) return 0;
    if ((id & 0xFFFF0000u) == 0x7E000000u) {   /* 3.6: an own model saved by 2.3..3.5 -> its new, .syx-safe id */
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
static inline void bump(eng_t *e) { e->rev++; }
static void changed(eng_t *e, int s, int knob, int j) {   /* queue "s<s>_k<j>" (knob) or "s<s>_p<j>" for the host */
    uint8_t c = (uint8_t)(s << 5 | knob << 4 | j);
    for (int i = 0; i < e->chn; i++) if (e->chq[i] == c) return;
    if (e->chn < (int)sizeof e->chq) e->chq[e->chn++] = c; else bump(e);   /* overflow: fall back to the full sweep */
}
static float bpm_now(const eng_t *e) { return e->tempo >= 30 ? (float)e->tempo : (e->host_bpm > 20 ? e->host_bpm : 120.0f); }
static inline int npages(const slot_t *s) { return NPAGES[s->type]; }
static inline int opt_of_type(int t) { return t > 0 && t < FX_VISIBLE ? t : 0; }
static inline int visible_twin(int t) { return t > 0 && t < FX_COUNT ? TWIN[t] : 0; }
static uint32_t urnd(eng_t *e) { uint32_t x = e->rng; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return e->rng = x ? x : 0x2545F491u; }
static float frand(eng_t *e) { return (urnd(e) >> 8) * (1.0f / 16777216.0f); }
static float gauss(eng_t *e) { return (frand(e) + frand(e) + frand(e) - 1.5f) * 1.41f; }   /* ~N(0,1), cheap */

static void set_status(eng_t *e, const char *msg) {
    pthread_mutex_lock(&e->fm);
    snprintf(e->status, sizeof e->status, "%.63s", msg);
    pthread_mutex_unlock(&e->fm);
}

static void set_type(eng_t *e, int i, int t) {
    if (t < 0 || t >= FX_COUNT || FX[t].fam == FAM_NAM) t = 0;
    t = visible_twin(t);
    fx_set_type(&e->sl[i], t);
    e->sl[i].on = t != 0;
    e->page[i] = 1;
}

/* ------------------------------------------------------------------ snapshots / undo */
static void snap_take(eng_t *e, snap_t *s) {
    for (int i = 0; i < NSLOT; i++) { s->type[i] = e->sl[i].type; s->on[i] = e->sl[i].on; memcpy(s->raw[i], e->sl[i].raw, sizeof s->raw[i]); }
    snprintf(s->name, sizeof s->name, "%s", e->pname);
}
static void snap_apply(eng_t *e, const snap_t *s) {
    for (int i = 0; i < NSLOT; i++) {
        if (e->sl[i].type != s->type[i]) set_type(e, i, s->type[i]);
        e->sl[i].on = s->type[i] && s->on[i];
        memcpy(e->sl[i].raw, s->raw[i], sizeof s->raw[i]);
        if (e->page[i] > npages(&e->sl[i])) e->page[i] = 1;
    }
    snprintf(e->pname, sizeof e->pname, "%s", s->name);
}
static void push_undo(eng_t *e) {
    if (e->nhist == HIST) { memmove(e->hist, e->hist + 1, sizeof(snap_t) * (HIST - 1)); e->nhist--; }
    snap_take(e, &e->hist[e->nhist++]);
}

/* ------------------------------------------------------------------ patches */
static void select_ir(eng_t *e, int iv);
static void load_zpatch(eng_t *e, const zpatch_t *p) {
    int unknown = 0, dropped = 0, n = 0;
    for (int s = 0; s < 6; s++) {
        if (!p->id[s]) continue;
        int t = fx_index_of_id(p->id[s]);
        if (t < 0 || FX[t].fam == FAM_NAM || !visible_twin(t)) { unknown++; continue; }
        if (n >= NSLOT) { dropped++; continue; }
        t = visible_twin(t);
        set_type(e, n, t);
        e->sl[n].on = p->on[s] != 0;
        for (int k = 0; k < FX[t].np; k++) {
            int v = p->v[s][k], mx = FX[t].p[k].max;
            e->sl[n].raw[k] = v < 0 ? 0 : v > mx ? mx : v;
        }
        n++;
    }
    for (; n < NSLOT; n++) set_type(e, n, 0);
    /* 3.6: a patch with the CabIR pedal brings its own IR (the Cab knob picks it, as when it is turned) */
    for (int s = 0; s < NSLOT; s++) {
        const slot_t *sl = &e->sl[s];
        if (FX[sl->type].fam != FAM_CAB) continue;
        for (int k = 0; k < FX[sl->type].np; k++)
            if (FX[sl->type].p[k].role == R_DEPTH2) {
                if (e->n_ir > 0) select_ir(e, sl->raw[k] + 1);
                else e->ir_pick = sl->raw[k] + 1;   /* before the first scan: the scan picks it */
                break;
            }
        break;
    }
    snprintf(e->pname, sizeof e->pname, "%s", p->name);
    char m[96] = "";
    if (unknown && dropped) snprintf(m, sizeof m, "%d effect(s) not available, %d past pedal 4 left out", unknown, dropped);
    else if (unknown) snprintf(m, sizeof m, "%d effect(s) not available here (NAM or unknown)", unknown);
    else if (dropped) snprintf(m, sizeof m, "Patch had %d effects: the first 4 are loaded", 4 + dropped);
    if (m[0]) set_status(e, m);
    bump(e);
}

static void factory_patch(int i, zpatch_t *p) {
    memset(p, 0, sizeof *p);
    snprintf(p->name, sizeof p->name, "%s", FACTORY[i].name);
    for (int s = 0; s < FACTORY[i].n && s < 6; s++) {
        p->id[s] = FACTORY[i].fx[s].id;
        p->on[s] = FACTORY[i].fx[s].on;
        memcpy(p->v[s], FACTORY[i].fx[s].v, sizeof p->v[s]);
    }
}
static int patch_count(const eng_t *e) {   /* lock-free: n_user only grows or is swapped whole by the worker */
    int n = N_FACTORY + e->n_user;
    return n > MAXPATCH ? MAXPATCH : n;
}
static int get_patch(eng_t *e, int i, zpatch_t *p, char *src, int srclen) {
    if (i < N_FACTORY) { factory_patch(i, p); if (src) snprintf(src, srclen, "FACTORY  -  %s", FACTORY[i].cat); return 1; }
    int ok = 0;
    pthread_mutex_lock(&e->fm);
    if (i - N_FACTORY < e->n_user) {
        *p = e->user[i - N_FACTORY];
        if (src) snprintf(src, srclen, "%s", e->user_src[i - N_FACTORY]);
        ok = 1;
    }
    pthread_mutex_unlock(&e->fm);
    return ok;
}
static int patch_name(eng_t *e, int i, char *out, int len) {   /* just the name, for the library rows */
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
    for (int s = 0; s < NSLOT; s++) {
        int t = e->sl[s].type;
        p->id[s] = FX[t].id;
        p->on[s] = e->sl[s].on;
        memcpy(p->v[s], e->sl[s].raw, sizeof p->v[s]);
    }
}
static const char *group_of(int i) { return i < N_FACTORY ? FACTORY[i].cat : "USER"; }
static void select_patch(eng_t *e, int i) {
    if (i < 0) i = 0;
    if (i >= MAXPATCH) i = MAXPATCH - 1;
    zpatch_t p;
    char src[48];
    if (i >= patch_count(e) || !get_patch(e, i, &p, src, sizeof src)) {
        memset(&p, 0, sizeof p);
        snprintf(p.name, sizeof p.name, "Empty");
        snprintf(src, sizeof src, "EMPTY SLOT - build a chain, then SAVE");
    }
    push_undo(e);
    e->patch = i;
    snprintf(e->psrc, sizeof e->psrc, "%s", src);
    load_zpatch(e, &p);
    if (e->patch < e->lib_top) e->lib_top = e->patch;
    if (e->patch >= e->lib_top + LIBROWS) e->lib_top = e->patch - LIBROWS + 1;
}

/* ------------------------------------------------------------------ randomize / morph */
static int fam_rank(int fam) {   /* where an effect sits in a sensible chain */
    switch (fam) {
    case FAM_COMP: case FAM_GATE: return 0;
    case FAM_FILTER: case FAM_EQ: return 1;
    case FAM_DRIVE: return 2;
    case FAM_AMP: return 3;
    case FAM_CAB: return 4;
    case FAM_SYNTH: case FAM_RING: case FAM_PITCH: return 5;
    case FAM_CHORUS: case FAM_PHASER: case FAM_TREM: return 6;
    case FAM_LOFI: case FAM_GLITCH: return 7;
    case FAM_DELAY: return 8;
    case FAM_REVERB: return 9;
    default: return 10;
    }
}
static int style_allows(int style, int fam) {
    switch (style) {
    case ST_CLEAN: return fam == FAM_COMP || fam == FAM_GATE || fam == FAM_FILTER || fam == FAM_EQ || fam == FAM_CHORUS ||
                          fam == FAM_PHASER || fam == FAM_TREM || fam == FAM_PITCH || fam == FAM_DELAY || fam == FAM_REVERB;
    case ST_DIRT: return fam == FAM_DRIVE || fam == FAM_AMP || fam == FAM_CAB || fam == FAM_COMP || fam == FAM_GATE ||
                         fam == FAM_EQ || fam == FAM_DELAY || fam == FAM_REVERB || fam == FAM_FILTER || fam == FAM_PHASER;
    case ST_AMBIENT: return fam == FAM_CHORUS || fam == FAM_PITCH || fam == FAM_DELAY || fam == FAM_REVERB ||
                            fam == FAM_TREM || fam == FAM_FILTER || fam == FAM_LOFI || fam == FAM_PHASER;
    case ST_WEIRD: return fam == FAM_GLITCH || fam == FAM_SYNTH || fam == FAM_RING || fam == FAM_LOFI || fam == FAM_FILTER ||
                          fam == FAM_PITCH || fam == FAM_DELAY || fam == FAM_TREM;
    default: return fam != FAM_LOOPER && fam != FAM_THRU && fam != FAM_NAM;
    }
}
static int pick_fx(eng_t *e, int style, int want_fam) {
    int cand[FX_VISIBLE], n = 0;
    for (int t = 1; t < FX_VISIBLE; t++) {
        int f = FX[t].fam;
        if (f == FAM_NAM || f == FAM_LOOPER || f == FAM_THRU) continue;
        if (want_fam >= 0 ? f == want_fam : style_allows(style, f)) cand[n++] = t;
    }
    return n ? cand[urnd(e) % n] : 0;
}
static int knob_stepped(const fxp_t *p) {
    switch (p->role) {
    case R_MODE: case R_WAVE: case R_WAVE2: case R_SYNC: case R_DIV: case R_PATTERN: case R_STEP: case R_DIR: case R_TAIL:
    case R_PP: case R_LINK: case R_TRIG: case R_KNEE: case R_BITS: case R_CHAR: case R_TUBE: return 1;
    default: return p->max < 10;
    }
}
/* a musical random value for knob k: near the default, levels at unity, feedback and mix kept sane */
static int rand_knob(eng_t *e, const fxp_t *p, float spread) {
    int mx = p->max, df = p->def;
    if (mx <= 0) return 0;
    if (knob_stepped(p)) return (int)(urnd(e) % (unsigned)(mx + 1));
    float v;
    switch (p->role) {
    case R_LEVEL: case R_OUT: v = df + gauss(e) * mx * 0.03f; break;
    case R_MIX: case R_BAL: v = mx * (0.2f + 0.45f * frand(e)); break;
    case R_FB: case R_FB2: v = mx * (0.1f + 0.55f * frand(e)); break;
    case R_TIME: case R_TIME2: { int cap = mx >= 1000 ? mx - mx % 100 : mx; v = df + gauss(e) * cap * spread * 0.6f; if (v > cap) v = cap; break; }
    default: v = df + gauss(e) * mx * spread; break;
    }
    int iv = (int)lroundf(v);
    return iv < 0 ? 0 : iv > mx ? mx : iv;
}
static void randomize(eng_t *e) {
    push_undo(e);
    int free_slots[NSLOT], nf = 0;
    for (int i = 0; i < NSLOT; i++) if (!e->lock[i]) free_slots[nf++] = i;
    if (!nf) { set_status(e, "All four pedals are locked"); return; }
    int n = nf == 1 ? 1 : 2 + (int)(urnd(e) % (unsigned)(nf - 1));   /* 2..nf effects */
    int picks[NSLOT + 2], np = 0;   /* (+2: room the compiler can see for a one-pedal build) */
    if (e->style == ST_DIRT) {   /* a dirt chain gets a drive or an amp, and usually a cab after an amp */
        int amp = frand(e) < 0.55f;
        picks[np++] = pick_fx(e, e->style, amp ? FAM_AMP : FAM_DRIVE);
        if (amp && np < n && frand(e) < 0.75f) picks[np++] = pick_fx(e, e->style, FAM_CAB);
    }
    for (int guard = 0; np < n && guard < 50; guard++) {
        int t = pick_fx(e, e->style, -1), dup = 0;
        for (int j = 0; j < np; j++) if (FX[picks[j]].fam == FX[t].fam && FX[t].fam != FAM_DELAY) dup = 1;   /* no two of a kind (two delays are fine) */
        if (!dup && t) picks[np++] = t;
    }
    for (int a = 0; a < np; a++)   /* chain order */
        for (int b = a + 1; b < np; b++)
            if (fam_rank(FX[picks[b]].fam) < fam_rank(FX[picks[a]].fam)) { int x = picks[a]; picks[a] = picks[b]; picks[b] = x; }
    for (int j = 0; j < nf && j < NSLOT; j++) {
        int i = free_slots[j];
        int t = j < np ? picks[j] : 0;
        set_type(e, i, t);
        for (int k = 0; k < FX[t].np; k++) e->sl[i].raw[k] = rand_knob(e, &FX[t].p[k], 0.22f);
    }
    char tag[2] = {e->style == ST_ALL ? 0 : STYLE_NAMES[e->style][0], 0};
    snprintf(e->pname, sizeof e->pname, "RND%s %03d", tag, ++e->rnd_count % 1000);
    snprintf(e->psrc, sizeof e->psrc, "RANDOM  (%s)", STYLE_NAMES[e->style]);
    char m[64]; snprintf(m, sizeof m, "Randomized %d pedal(s), style %s", nf, STYLE_NAMES[e->style]); set_status(e, m);
    bump(e);
}
static void morph(eng_t *e) {
    float a = e->morph_amt / 100.0f;
    if (a <= 0) { set_status(e, "Morph amount is 0"); return; }
    push_undo(e);
    int moved = 0;
    for (int i = 0; i < NSLOT; i++) {
        slot_t *s = &e->sl[i];
        if (e->lock[i] || !s->type) continue;
        if (frand(e) < a * 0.15f) {   /* a big morph sometimes swaps in a sibling effect */
            int t = pick_fx(e, ST_ALL, FX[s->type].fam);
            if (t && t != s->type) { int on = s->on; set_type(e, i, t); s->on = on; }
        }
        const fxdef_t *d = &FX[s->type];
        for (int k = 0; k < d->np; k++) {
            const fxp_t *p = &d->p[k];
            if (knob_stepped(p)) { if (frand(e) < a * 0.12f) s->raw[k] = (int)(urnd(e) % (unsigned)(p->max + 1)); continue; }
            float sp = (p->role == R_LEVEL || p->role == R_OUT) ? 0.03f : (p->role == R_FB || p->role == R_FB2) ? 0.12f : 0.25f;
            int v = (int)lroundf(s->raw[k] + gauss(e) * p->max * sp * a);
            if ((p->role == R_FB || p->role == R_FB2) && v > p->max * 0.8f) v = (int)(p->max * 0.8f);
            s->raw[k] = v < 0 ? 0 : v > p->max ? p->max : v;
        }
        moved++;
    }
    if (e->pname[0] && e->pname[strlen(e->pname) - 1] != '~' && strlen(e->pname) < 10) strcat(e->pname, "~");
    char m[64]; snprintf(m, sizeof m, "Morphed %d pedal(s) by %d%%  (UNDO goes back)", moved, e->morph_amt); set_status(e, m);
    bump(e);
}

/* ------------------------------------------------------------------ file worker */
static int has_ext(const char *n, const char *ext) {
    size_t a = strlen(n), b = strlen(ext);
    return a > b && !strcasecmp(n + a - b, ext);
}
static int cmp_fent(const void *a, const void *b) { return strcasecmp(((const fent_t *)a)->path, ((const fent_t *)b)->path); }

typedef struct { fent_t *ir; int ni; char (*pat)[320]; int np; } scan_t;

static void scan_dir(scan_t *sc, const char *dir, int depth) {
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
        else {   /* the file system doesn't say: ask (and still skip links) */
            struct stat st;
            if (lstat(p, &st) || S_ISLNK(st.st_mode)) continue;
            isdir = S_ISDIR(st.st_mode); isreg = S_ISREG(st.st_mode);
        }
        if (isdir) { scan_dir(sc, p, depth + 1); continue; }
        if (!isreg) continue;
        if (has_ext(de->d_name, ".wav") && sc->ni < MAXFILES) {
            fent_t *f = &sc->ir[sc->ni++];
            snprintf(f->path, sizeof f->path, "%s", p);
            snprintf(f->name, sizeof f->name, "%.47s", de->d_name);
            char *dot = strrchr(f->name, '.');
            if (dot) *dot = 0;
        } else if ((has_ext(de->d_name, ".syx") || has_ext(de->d_name, ".json") || has_ext(de->d_name, ".hex") ||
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
    sc.pat = calloc(64, 320);
    if (!sc.ir || !sc.pat) { free(sc.ir); free(sc.pat); return; }
    if (e->data_dir[0]) scan_dir(&sc, e->data_dir, 0);
    scan_dir(&sc, "/sdcard/ZStomp", 0);
    scan_dir(&sc, "/sdcard/StompCDR", 0);
    DIR *m = opendir("/media");
    if (m) {
        struct dirent *de;
        while ((de = readdir(m))) {
            if (de->d_name[0] == '.') continue;
            char p[320];
            snprintf(p, sizeof p, "/media/%s/ZStomp", de->d_name);
            scan_dir(&sc, p, 0);
            snprintf(p, sizeof p, "/media/%s/StompCDR", de->d_name);
            scan_dir(&sc, p, 0);
        }
        closedir(m);
    }
    qsort(sc.ir, sc.ni, sizeof(fent_t), cmp_fent);
    qsort(sc.pat, sc.np, 320, (int (*)(const void *, const void *))strcmp);
    plist_t pl = {calloc(MAXPATCH, sizeof(zpatch_t)), calloc(MAXPATCH, 48), 0, ""};
    for (int i = 0; pl.v && pl.src && i < sc.np; i++) { pl.file = sc.pat[i]; patch_read_file(sc.pat[i], add_patch, &pl); }
    free(sc.pat);
    pthread_mutex_lock(&e->fm);
    char ir_keep[48] = "";
    if (e->ir_sel > 0 && e->ir_sel <= e->n_ir) snprintf(ir_keep, sizeof ir_keep, "%s", e->ir_list[e->ir_sel - 1].name);
    if (!ir_keep[0]) snprintf(ir_keep, sizeof ir_keep, "%s", e->ir_want);
    free(e->ir_list); free(e->user); free(e->user_src);
    e->ir_list = sc.ir; e->n_ir = sc.ni;
    e->user = pl.v; e->user_src = pl.src; e->n_user = pl.v && pl.src ? pl.n : 0; e->n_patfiles = sc.np;
    int sel = 0;
    for (int i = 0; i < e->n_ir; i++) if (ir_keep[0] && !strcmp(e->ir_list[i].name, ir_keep)) sel = i + 1;
    if (!sel && !ir_keep[0] && e->ir_pick > 0 && e->ir_pick <= e->n_ir) sel = e->ir_pick;   /* 3.6: the boot patch's own IR */
    if (!sel && !ir_keep[0] && e->n_ir) sel = 1;   /* a cab is always loaded when there are IRs */
    e->ir_sel = sel;
    if (e->ir_sel && !e->ir_cur && !e->ir_pending) e->want_ir = e->ir_sel;
#ifdef ZFX
    snprintf(e->status, sizeof e->status, "%d IR(s) in ZFXData/IR", e->n_ir);
#else
    snprintf(e->status, sizeof e->status, "%d IR(s), %d patch(es) from files", e->n_ir, e->n_user);
#endif
    pthread_mutex_unlock(&e->fm);
    bump(e);
}

static void *worker(void *arg) {
    eng_t *e = arg;
    pthread_mutex_lock(&e->fm);
    while (!e->quit) {
        if (!e->req_scan && !e->req_save && e->want_ir < 0 && !e->ir_garbage)
            pthread_cond_wait(&e->fc, &e->fm);
        if (e->quit) break;
        ir_kernel_t *ig = e->ir_garbage; e->ir_garbage = NULL;
        int scan = e->req_scan, save = e->req_save, wi = e->want_ir;
        e->req_scan = 0; e->req_save = 0; e->want_ir = -1;
        char path_i[320] = "";
        if (wi > 0 && wi <= e->n_ir) snprintf(path_i, sizeof path_i, "%s", e->ir_list[wi - 1].path);
        zpatch_t sp = e->save_patch;
        pthread_mutex_unlock(&e->fm);

        ir_free(ig);
        if (save) {
            char dir[440], file[480];
            const char *root = e->data_dir[0] ? e->data_dir : "/sdcard/ZStomp";
            snprintf(dir, sizeof dir, "%s/Patches", root);
            mkdir(root, 0755);
            mkdir(dir, 0755);
            char nm[11];
            snprintf(nm, sizeof nm, "%s", sp.name[0] ? sp.name : "User");
            for (char *c = nm; *c; c++) if (*c == '/' || *c == ' ' || *c == '\\' || *c == '~') *c = '_';
            snprintf(file, sizeof file, "%s/%s.syx", dir, nm);
            int ok = patch_write_syx(file, &sp);
            char m[64];
            snprintf(m, sizeof m, ok ? "Saved Patches/%.40s.syx" : "Could not save %.40s", nm);
            if (ok) do_scan(e);
            set_status(e, m);
            scan = 0;
        }
        if (scan) do_scan(e);
        pthread_mutex_lock(&e->fm);
        if (e->want_ir > 0 && !path_i[0]) { wi = e->want_ir; e->want_ir = -1; snprintf(path_i, sizeof path_i, "%s", e->ir_list[wi - 1].path); }
        pthread_mutex_unlock(&e->fm);
        if (path_i[0]) {
            char err[96];
            ir_kernel_t *k = ir_load(path_i, err, sizeof err);
            char msg[128];
            if (k) snprintf(msg, sizeof msg, "Cab IR %.40s (%d ms)", ir_name(k), (ir_taps(k) * 1000 + 22050) / 44100);
            else snprintf(msg, sizeof msg, "IR: %s", err);
            pthread_mutex_lock(&e->fm);
            if (k) { if (e->ir_pending) ir_free(e->ir_pending); e->ir_pending = k; }
            if (!k) snprintf(e->status, sizeof e->status, "%.63s", msg);   /* 3.6.1: the chosen cab shows once (the IR read-out) */
            pthread_mutex_unlock(&e->fm);
            bump(e);
        }
        pthread_mutex_lock(&e->fm);
    }
    pthread_mutex_unlock(&e->fm);
    return NULL;
}

static void kick(eng_t *e) { pthread_cond_signal(&e->fc); }

/* ------------------------------------------------------------------ create / destroy */
static void *eng_create(const char *data_dir) {
    pthread_once(&TABLES_ONCE, build_tables);
    eng_t *e = calloc(1, sizeof *e);
    if (!e) return NULL;
    for (int i = 0; i < NSLOT; i++) e->cse[i] = CASE_DEFAULT[i];
    /* the delay lines: mapped pre-faulted and zeroed by the kernel in one call, so no delay line walks into a fresh
     * page on the audio thread (a page fault there is a dropout) and nothing is written twice at load */
    e->arena_bytes = (size_t)NSLOT * ARENA_FLOATS * sizeof(float);
    void *m = mmap(NULL, e->arena_bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_POPULATE, -1, 0);
    if (m != MAP_FAILED) { e->arena = m; e->arena_mapped = 1; }
    else {
        e->arena = calloc((size_t)NSLOT * ARENA_FLOATS, sizeof(float));
        if (!e->arena) { free(e); return NULL; }
        memset(e->arena, 0, e->arena_bytes);   /* touch every page now */
    }
    for (int s = 0; s < NSLOT; s++) for (int k = 0; k < 9; k++) e->hnorm[s][k] = -1.0f;
    for (int s = 0; s < NSLOT; s++) {
        fx_slot_init(&e->dsp[s], e->arena + (size_t)s * ARENA_FLOATS); e->dsp[s].index = s;
        memset(&e->sl[s], 0, sizeof e->sl[s]); e->sl[s].index = s; fx_bind(&e->sl[s]);
        e->page[s] = 1;
    }
    e->master = 100; e->master_f = 100.0f; e->tempo_f = -1.0f; e->pedal = 1; e->host_bpm = 120.0f; e->byp_gain = 1.0f; e->mg = 1.0f;
    e->morph_amt = 30; e->style = ST_ALL;
    e->rng = (uint32_t)time(NULL) * 2654435761u ^ (uint32_t)(uintptr_t)e;
    if (!e->rng) e->rng = 1;
    e->want_ir = -1; e->req_scan = 1;
    if (data_dir) snprintf(e->data_dir, sizeof e->data_dir, "%s", data_dir);
    pthread_mutex_init(&e->fm, NULL);
    pthread_cond_init(&e->fc, NULL);
#ifdef ZFX
    for (int s = 0; s < NSLOT; s++) e->sl[s].on = 1;   /* Z-FX: four rack units, all on THRU (on): an insert that changes nothing
                                                         * until an effect is picked (MPC's PRESET menu loads the patches) */
#else
    zpatch_t p;
    factory_patch(0, &p);
    load_zpatch(e, &p);
    snprintf(e->psrc, sizeof e->psrc, "FACTORY  -  %s", FACTORY[0].cat);
#endif
    e->status[0] = 0;
    for (int s = 0; s < NSLOT; s++) {
        fx_set_type(&e->dsp[s], e->sl[s].type);
        memcpy(e->dsp[s].raw, e->sl[s].raw, sizeof e->dsp[s].raw);
        memcpy(e->dsp[s].fine, e->sl[s].fine, sizeof e->dsp[s].fine);
        e->dsp[s].on = e->sl[s].on;
        e->gain[s] = e->sl[s].on ? 1.0f : 0.0f;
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
    ir_free(e->ir_cur); ir_free(e->ir_pending); ir_free(e->ir_garbage);
    free(e->ir_list); free(e->user); free(e->user_src);
    pthread_mutex_destroy(&e->fm);
    pthread_cond_destroy(&e->fc);
    if (e->arena_mapped) munmap(e->arena, e->arena_bytes); else free(e->arena);
    free(e);
}

static void eng_midi(void *inst, const uint8_t *msg, int len) { (void)inst; (void)msg; (void)len; }

/* ------------------------------------------------------------------ knobs */
static int proxy_knob(eng_t *e, int s, int j) {   /* the pedal's knob j (0..2) -> parameter index on its page, or -1 */
    int k = (e->page[s] - 1) * 3 + j;
    return k < FX[e->sl[s].type].np ? k : -1;
}
static void select_ir(eng_t *e, int iv) {
    pthread_mutex_lock(&e->fm);
    int v = iv < 0 ? 0 : iv > e->n_ir ? e->n_ir : iv;
    if (v != e->ir_sel) { e->ir_sel = v; e->want_ir = v; if (!v) { e->ir_want[0] = 0; e->ir_garbage = e->ir_cur; e->ir_cur = NULL; } }
    kick(e);
    pthread_mutex_unlock(&e->fm);
}
static void set_knob(eng_t *e, int si, int k, float norm) {
    slot_t *s = &e->sl[si];
    if (k < 0 || k >= FX[s->type].np) return;
    int mx = FX[s->type].p[k].max;
    norm = clampf(norm, 0, 1);
    int old = s->raw[k];
    s->raw[k] = (int)lroundf(norm * mx);
    e->hnorm[si][k] = norm;
    s->fine[k] = norm;
    /* the CabIR pedal's Cab knob picks the IR (0..100 -> IR 1..101), the same one the LIBRARY knob shows */
    if (FX[s->type].fam == FAM_CAB && FX[s->type].p[k].role == R_DEPTH2 && s->raw[k] != old) { select_ir(e, s->raw[k] + 1); bump(e); }
}
static float knob_norm(const eng_t *e, int si, int k) {
    const slot_t *s = &e->sl[si];
    if (k < 0 || k >= FX[s->type].np) return 0.0f;
    int mx = FX[s->type].p[k].max;
    if (!mx) return 0.0f;
    float h = e->hnorm[si][k];
    if (h >= 0.0f && h <= 1.0f && (int)lroundf(h * mx) == s->raw[k]) return h;   /* the host's own position: no snap */
    return (float)s->raw[k] / mx;
}

/* ------------------------------------------------------------------ set */
static void load_state(eng_t *e, const char *val) {
    /* SC2|m=..|pd=..|pt=..|tp=..|st=..|ma=..|lk=....|cs=a,b,c,d|pn=..|ir=..|s=id,on,v0..v8;... */
    if (strncmp(val, "SC2|", 4) && strncmp(val, "SC1|", 4)) return;
    char *buf = strdup(val), *save = NULL;
    if (!buf) return;
    for (char *tok = strtok_r(buf + 4, "|", &save); tok; tok = strtok_r(NULL, "|", &save)) {
        char *eq = strchr(tok, '=');
        if (!eq) continue;
        *eq = 0;
        const char *k = tok, *v = eq + 1;
        if (!strcmp(k, "m")) { e->master = atoi(v); e->master_f = (float)e->master; }
        else if (!strcmp(k, "pd")) e->pedal = atoi(v) != 0;
        else if (!strcmp(k, "pt")) e->patch = atoi(v) < 0 ? 0 : atoi(v);
        else if (!strcmp(k, "tp")) e->tempo = 0;   /* 3.6: no tempo knob any more: a saved manual tempo would be stuck, so follow the host */
        else if (!strcmp(k, "st")) e->style = atoi(v) < 0 || atoi(v) >= ST_COUNT ? 0 : atoi(v);
        else if (!strcmp(k, "ma")) e->morph_amt = atoi(v) < 0 ? 0 : atoi(v) > 100 ? 100 : atoi(v);
        else if (!strcmp(k, "lk")) for (int i = 0; i < NSLOT && v[i]; i++) e->lock[i] = v[i] == '1';
        else if (!strcmp(k, "cs")) { const char *q = v; for (int i = 0; i < 4 && *q; i++) { int c = atoi(q); e->cse[i] = c < 0 ? 0 : c >= N_CASES ? N_CASES - 1 : c; while (*q && *q != ',') q++; if (*q) q++; } }
        else if (!strcmp(k, "pn")) snprintf(e->pname, sizeof e->pname, "%s", v);
        else if (!strcmp(k, "ir")) {
            pthread_mutex_lock(&e->fm);
            snprintf(e->ir_want, sizeof e->ir_want, "%s", v);
            e->ir_sel = 0; e->req_scan = 1;
            kick(e);
            pthread_mutex_unlock(&e->fm);
        } else if (!strcmp(k, "s")) {
            char *ss = NULL;
            int si = 0;
            for (char *it = strtok_r((char *)v, ";", &ss); it; it = strtok_r(NULL, ";", &ss)) {
                unsigned id = 0; int on = 0, x[9] = {0};
                sscanf(it, "%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", &id, &on, &x[0], &x[1], &x[2], &x[3], &x[4], &x[5], &x[6], &x[7], &x[8]);
                int t = fx_index_of_id(id);
                if (t <= 0 || FX[t].fam == FAM_NAM || !visible_twin(t)) continue;   /* old 6-slot states: empty slots and NAM drop out */
                if (si >= NSLOT) break;
                t = visible_twin(t);
                set_type(e, si, t);
                e->sl[si].on = on;
                for (int q = 0; q < FX[t].np; q++) e->sl[si].raw[q] = x[q] < 0 ? 0 : x[q] > FX[t].p[q].max ? FX[t].p[q].max : x[q];
                si++;
            }
            for (; si < NSLOT; si++) set_type(e, si, 0);
        }
    }
    free(buf);
    bump(e);
}

static void eng_set(void *inst, const char *key, const char *val) {
    eng_t *e = inst;
    int suf;
    const kent_t *ke = key_of(key, &suf);
    if (!ke || suf != SUF_NONE) return;
    float f = (float)atof(val);
    int iv = (int)lroundf(f), s = ke->slot;
    slot_t *sl = &e->sl[s];
    switch (ke->op) {
    case K_STATE: load_state(e, val); return;
    case K_MASTER: e->master_f = clampf(f, 0, 150); e->master = (int)lroundf(e->master_f); return;
    case K_LFOBPM: e->host_bpm = f; return;
    case K_TEMPO: e->tempo_f = clampf(f, 0, 250); e->tempo = (int)lroundf(e->tempo_f); bump(e); return;
    case K_PEDAL: e->pedal = iv != 0; bump(e); return;
    case K_PATCH: select_patch(e, iv); return;
    case K_STYLE: e->style = iv < 0 ? 0 : iv >= ST_COUNT ? ST_COUNT - 1 : iv; bump(e); return;
    case K_MORPHAMT: e->morph_amt = iv < 0 ? 0 : iv > 100 ? 100 : iv; bump(e); return;
    case K_RANDOMIZE: if (f > 0.5f) randomize(e); return;
    case K_GRP:   /* 3.6: the LIBRARY's group jump: to the next group's first patch, or back to this group's (or the last one's) */
        if (f > 0.5f) {
            int n = patch_count(e), i = e->patch < n ? e->patch : n - 1, j;
            if (n <= 0) return;
            if (ke->arg) { for (j = i + 1; j < n && !strcmp(group_of(j), group_of(i)); j++) {} if (j >= n) j = 0; }
            else {
                for (j = i; j > 0 && !strcmp(group_of(j - 1), group_of(i)); j--) {}
                if (j == i) { j = i > 0 ? i - 1 : n - 1; int k = j; for (; j > 0 && !strcmp(group_of(j - 1), group_of(k)); j--) {} }
            }
            select_patch(e, j);
        }
        return;
    case K_MORPH: if (f > 0.5f) morph(e); return;
    case K_UNDO:
        if (f > 0.5f) {
            if (e->nhist) { snap_apply(e, &e->hist[--e->nhist]); char m[64]; snprintf(m, sizeof m, "Undo  (%d more step%s)", e->nhist, e->nhist == 1 ? "" : "s"); set_status(e, m); }
            else set_status(e, "Nothing to undo");
            bump(e);
        }
        return;
    case K_IRFILE: select_ir(e, iv); bump(e); return;
    case K_RESCAN:
        if (f > 0.5f) { pthread_mutex_lock(&e->fm); e->req_scan = 1; snprintf(e->status, sizeof e->status, "Scanning..."); kick(e); pthread_mutex_unlock(&e->fm); bump(e); }
        return;
    case K_SAVE:
        if (f > 0.5f) {
            zpatch_t p;
            current_as_zpatch(e, &p);
            pthread_mutex_lock(&e->fm);
            e->save_patch = p; e->req_save = 1; kick(e);
            pthread_mutex_unlock(&e->fm);
            bump(e);
        }
        return;
    case K_LIB:
        if (f > 0.5f) { int i = e->lib_top + ke->arg; if (i < patch_count(e)) select_patch(e, i); }
        return;
    case K_CASE: { int c = iv < 0 ? 0 : iv >= N_CASES ? N_CASES - 1 : iv; if (c != e->cse[s]) { e->cse[s] = c; bump(e); } return; }
    case K_CS: if (f > 0.5f && ke->arg != e->cse[s]) { e->cse[s] = ke->arg; bump(e); } return;
    case K_SEL: {
        int o = iv < 0 ? 0 : iv > NV ? NV : iv;
        if (o != opt_of_type(sl->type)) { int on = sl->type ? sl->on : 1; set_type(e, s, o); sl->on = o && on; bump(e); }   /* 3.3: only on a change */
        return;
    }
    case K_ON: sl->on = sl->type && iv; bump(e); return;
    case K_LOCK: e->lock[s] = iv != 0; bump(e); return;
    case K_FSW:
        if (f > 0.5f) {
            if (FX[sl->type].fam == FAM_LOOPER && sl->on) e->fsw_pending[s] = 1;
            else if (sl->type) sl->on = !sl->on;
            bump(e);
        }
        return;
    case K_PAGE: if (f > 0.5f) { e->page[s] = e->page[s] % npages(sl) + 1; bump(e); } return;
    /* 3.3: a knob turn moves only its twin (the STOMP knob <-> the PEDAL page knob), so report just that one: no
     * display_rev sweep of every param and no UpdateDisplay (MPC rebuilds its screen on each); the value text is polled */
    case K_KNOB: { int k = proxy_knob(e, s, ke->arg); set_knob(e, s, k, f); if (k >= 0) changed(e, s, 0, k); return; }
    case K_PARAM: { set_knob(e, s, ke->arg, f); int j = ke->arg - (e->page[s] - 1) * 3; if (j >= 0 && j < 3) changed(e, s, 1, j); return; }
    default: return;
    }
}

/* ------------------------------------------------------------------ get */
static const char *fam_word(int fam) {
    static const char *const W[FAM_COUNT] = {"Empty", "Delay", "Reverb", "Chorus / mod", "Phaser", "Tremolo / pan", "Pitch",
                                             "Ring mod", "Filter", "EQ", "Drive", "Amp", "Compressor", "Gate", "Synth",
                                             "Lo-fi", "Glitch", "Looper", "NAM", "Cab IR"};
    return fam >= 0 && fam < FAM_COUNT ? W[fam] : "";
}
static int put_str(char *buf, int len, const char *s) { return snprintf(buf, len, "%s", s[0] ? s : " "); }
static int put_int(char *buf, int len, int v) {   /* the polled numbers: a few digits, no printf */
    char t[12]; int n = 0; unsigned u = v < 0 ? (unsigned)-v : (unsigned)v;
    do { t[n++] = (char)('0' + u % 10); u /= 10; } while (u && n < 11);
    if (v < 0) t[n++] = '-';
    if (len <= n) return snprintf(buf, len, "%d", v);
    for (int i = 0; i < n; i++) buf[i] = t[n - 1 - i];
    buf[n] = 0;
    return n;
}
static int knob_text(eng_t *e, int s, int k, char *buf, int len) {
    slot_t *sl = &e->sl[s];
    if (k < 0) return snprintf(buf, len, " ");
    if (FX[sl->type].fam == FAM_CAB && FX[sl->type].p[k].role == R_DEPTH2) {   /* the IR this knob picks */
        int v = sl->raw[k] + 1;
        return v <= e->n_ir ? snprintf(buf, len, "IR %d", v) : snprintf(buf, len, "IR -");
    }
    fx_knob_text(sl, k, bpm_now(e), buf, len);
    return buf[0] ? (int)strlen(buf) : snprintf(buf, len, " ");
}

static int eng_get(void *inst, const char *key, char *buf, int len) {
    eng_t *e = inst;
    if (key[0] == 'p' && !strncmp(key, "patch:", 6)) {   /* the wrapper's program names */
        int i = atoi(key + 6);
        char nm[16];
        if (i < patch_count(e) && patch_name(e, i, nm, sizeof nm)) return snprintf(buf, len, "%03d %s", i + 1, nm);
        return snprintf(buf, len, "%03d ---", i + 1);
    }
    int suf;
    const kent_t *ke = key_of(key, &suf);
    if (!ke) return 0;
    int s = ke->slot;
    slot_t *sl = &e->sl[s];
    const fxdef_t *d = &FX[sl->type];
    switch (ke->op) {
    case K_REV: return suf ? 0 : put_int(buf, len, (int)e->rev);
    case K_STATE: {
        if (suf) return 0;
        int n = snprintf(buf, len, "SC2|m=%d|pd=%d|pt=%d|tp=%d|st=%d|ma=%d|lk=%d%d%d%d|cs=%d,%d,%d,%d|pn=%s", e->master, e->pedal, e->patch, e->tempo,
                         e->style, e->morph_amt, e->lock[0], e->lock[1], e->lock[2], e->lock[3], e->cse[0], e->cse[1], e->cse[2], e->cse[3], e->pname);
        pthread_mutex_lock(&e->fm);
        if (e->ir_sel > 0 && e->ir_sel <= e->n_ir) n += snprintf(buf + n, len - n > 0 ? len - n : 0, "|ir=%s", e->ir_list[e->ir_sel - 1].name);
        else if (e->ir_want[0]) n += snprintf(buf + n, len - n > 0 ? len - n : 0, "|ir=%s", e->ir_want);
        pthread_mutex_unlock(&e->fm);
        n += snprintf(buf + n, len - n > 0 ? len - n : 0, "|s=");
        for (int i = 0; i < NSLOT && n < len; i++) {
            slot_t *c = &e->sl[i];
            n += snprintf(buf + n, len - n, "%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d;", (unsigned)FX[c->type].id, c->on,
                          c->raw[0], c->raw[1], c->raw[2], c->raw[3], c->raw[4], c->raw[5], c->raw[6], c->raw[7], c->raw[8]);
        }
        return n < len ? n : len - 1;
    }
    case K_MASTER: return suf ? 0 : lroundf(e->master_f) == e->master ? snprintf(buf, len, "%.4f", e->master_f) : put_int(buf, len, e->master);
    case K_TEMPO:
        if (suf == SUF_DISPLAY) return e->tempo >= 30 ? snprintf(buf, len, "%d BPM", e->tempo) : snprintf(buf, len, "HOST %.0f", e->host_bpm);
        return suf ? 0 : lroundf(e->tempo_f) == e->tempo ? snprintf(buf, len, "%.4f", e->tempo_f) : put_int(buf, len, e->tempo);
    case K_PEDAL: return suf ? 0 : put_int(buf, len, e->pedal);
    case K_PATCH:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%03d %s", e->patch + 1, e->pname);
        return suf ? 0 : put_int(buf, len, e->patch);
    case K_STYLE: return suf ? 0 : put_int(buf, len, e->style);
    case K_MORPHAMT:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%d%%", e->morph_amt);
        return suf ? 0 : put_int(buf, len, e->morph_amt);
    case K_RANDOMIZE: case K_MORPH: case K_UNDO: case K_RESCAN: case K_SAVE: return suf ? 0 : put_int(buf, len, 0);
    case K_STATUS: {
        if (suf) return 0;
        pthread_mutex_lock(&e->fm);
        int n = put_str(buf, len, e->status);
        pthread_mutex_unlock(&e->fm);
        return n;
    }
    case K_TOPPATCH: return suf ? 0 : snprintf(buf, len, "%03d  %s%s", e->patch + 1, e->pname, e->pedal ? "" : "   [BYPASS]");
    case K_LIB: {
        int i = e->lib_top + ke->arg;
        if (suf == SUF_ON) return put_int(buf, len, i == e->patch ? 1 : 0);
        if (suf) return 0;
        char nm[16];
        if (i < patch_count(e) && patch_name(e, i, nm, sizeof nm)) return snprintf(buf, len, "%03d  %s", i + 1, nm);
        return snprintf(buf, len, " ");
    }
    case K_INFONAME: return suf ? 0 : snprintf(buf, len, "%s", e->pname[0] ? e->pname : "(unnamed)");
    case K_INFOSRC: return suf ? 0 : snprintf(buf, len, "%03d of %d  -  %s", e->patch + 1, patch_count(e), e->psrc);
    case K_INFOFX:
        if (suf) return 0;
        if (!sl->type) return snprintf(buf, len, "%d  ---", s + 1);
        return snprintf(buf, len, "%d  %-10s %s%s", s + 1, d->name, fam_word(d->fam), sl->on ? "" : "  (off)");
    case K_INFOMETA: {
        if (suf) return 0;
        int nfx = 0; for (int i = 0; i < NSLOT; i++) nfx += e->sl[i].type != 0;
        char tb[24];
        if (e->tempo >= 30) snprintf(tb, sizeof tb, "%d BPM", e->tempo); else snprintf(tb, sizeof tb, "HOST %.0f BPM", e->host_bpm);
        return snprintf(buf, len, "%d FX   %s   LEVEL %d", nfx, tb, e->master);
    }
    case K_IRFILE:
        if (suf == SUF_DISPLAY) {
            pthread_mutex_lock(&e->fm);
            int n = e->ir_sel > 0 && e->ir_sel <= e->n_ir ? snprintf(buf, len, "%d/%d  %s", e->ir_sel, e->n_ir, e->ir_list[e->ir_sel - 1].name)
                                                          : snprintf(buf, len, e->n_ir ? "none  (%d found)" : "none - add .wav files to IR/", e->n_ir);
            pthread_mutex_unlock(&e->fm);
            return n;
        }
        return suf ? 0 : put_int(buf, len, e->ir_sel);
    /* ---- per pedal */
    case K_CASE:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", CASE_NAMES[e->cse[s]]);
        return suf ? 0 : put_int(buf, len, e->cse[s]);
    case K_CS: return suf == SUF_NONE || suf == SUF_ON ? put_int(buf, len, ke->arg == e->cse[s]) : 0;   /* lit = this pedal's finish */
    case K_SEL:
        if (suf == SUF_DISPLAY) return snprintf(buf, len, "%s", sl->type ? d->name : "THRU");
        return suf ? 0 : put_int(buf, len, opt_of_type(sl->type));
    case K_HALF: case K_TA: case K_TB: {   /* the screen title: which of the two shared title filmstrips, and the frame in it */
        if (suf) return 0;
        const int na = (NV + 2) / 2, o = opt_of_type(sl->type);
        int v = ke->op == K_HALF ? o >= na : ke->op == K_TA ? (o < na ? o : 0) : (o >= na ? o - na : 0);
        return put_int(buf, len, v);
    }
    case K_TG: case K_TF: {   /* 3.2: the title picture: which filmstrip group, and the frame in it */
        if (suf) return 0;
        int o = opt_of_type(sl->type);
        return put_int(buf, len, ke->op == K_TG ? o / TITLE_PER : o % TITLE_PER);
    }
    case K_ON: return suf ? 0 : put_int(buf, len, sl->on);
    case K_LOCK: return suf ? 0 : put_int(buf, len, e->lock[s]);
    case K_LED: return suf ? 0 : put_int(buf, len, e->pedal && sl->on ? 1 : 0);
    case K_CAT: return suf ? 0 : put_int(buf, len, d->cat);
    case K_FSW: case K_PAGE: return suf ? 0 : put_int(buf, len, 0);
    case K_NAME: return suf ? 0 : snprintf(buf, len, "%s", sl->type ? d->name : "EMPTY");
    case K_PG: return suf ? 0 : sl->type ? snprintf(buf, len, "PG %d/%d", e->page[s], npages(sl)) : snprintf(buf, len, " ");
    case K_NUM: { if (suf) return 0; int o = opt_of_type(sl->type); return o ? snprintf(buf, len, "%d/%d", o, NV) : snprintf(buf, len, " "); }
    case K_TNUM: { if (suf) return 0; int o = opt_of_type(sl->type); return o ? snprintf(buf, len, "%d/%d", TNUM_K[o], TNUM_N[d->cat]) : snprintf(buf, len, " "); }
    case K_INFO:
        if (suf) return 0;
        if (!sl->type) return snprintf(buf, len, "Empty pedal - pick an effect with FX");
        return snprintf(buf, len, "%s  -  %d knob%s%s", fam_word(d->fam), d->np, d->np == 1 ? "" : "s", e->lock[s] ? "  -  LOCKED" : "");
    case K_DESC: return suf ? 0 : put_str(buf, len, FXD[sl->type][ke->arg]);
    case K_SNAME: { if (suf) return 0; int k = proxy_knob(e, s, ke->arg); return snprintf(buf, len, "%s", k < 0 ? " " : d->p[k].name); }
    case K_SVAL: { if (suf) return 0; return knob_text(e, s, proxy_knob(e, s, ke->arg), buf, len); }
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

/* ------------------------------------------------------------------ audio */
static void take_type(eng_t *e, int i) {
    slot_t *u = &e->sl[i], *d = &e->dsp[i];
    fx_set_type(d, u->type);
    memcpy(d->raw, u->raw, sizeof d->raw);
    memcpy(d->fine, u->fine, sizeof d->fine);
    d->on = u->on;
    d->tail_left = 0;
    e->gain[i] = 0.0f;   /* fades in from the dry signal */
    e->swap[i] = 0;
}

static void process_block(eng_t *e, float *L, float *R, int n) {
    /* a loaded IR: let the cab slots fade out for one block, then swap at the block end */
    if (e->ir_pending && pthread_mutex_trylock(&e->fm) == 0) {
        if (!e->ir_xf && e->ir_pending && !e->ir_garbage) e->ir_xf = 1;
        pthread_mutex_unlock(&e->fm);
    }
    /* follow the edited chain: knobs and on/off directly (smoothed in fx), effect types through a crossfade */
    for (int i = 0; i < NSLOT; i++) {
        slot_t *u = &e->sl[i], *d = &e->dsp[i];
        if (u->type != d->type) {
            if (d->type && e->gain[i] > 0.0f) e->swap[i] = 1;
            else take_type(e, i);
        } else if (!e->swap[i]) {
            memcpy(d->raw, u->raw, sizeof d->raw);
            memcpy(d->fine, u->fine, sizeof d->fine);
            d->on = u->on;
        }
    }
    fxctx_t c = {bpm_now(e), NULL, (const struct ir_kernel *)e->ir_cur, 0};
    float dryL[128], dryR[128], wl[128], wr[128];
    memcpy(dryL, L, sizeof(float) * n);
    memcpy(dryR, R, sizeof(float) * n);
    for (int i = 0; i < NSLOT; i++) {
        slot_t *s = &e->dsp[i];
        /* an effect change: the old effect's memory is cleared a slice per block, the pedal silent (dry) meanwhile */
        if (fx_settle(s, CLEAR_BUDGET)) { e->gain[i] = 0; s->tail_left = 0; continue; }
        if (!s->type) { e->gain[i] = 0; s->tail_left = 0; continue; }
        int fam = FX[s->type].fam;
        int out = e->swap[i] || (fam == FAM_CAB && e->ir_xf);
        float target = s->on && !out ? 1.0f : 0.0f;
        int active = s->on || e->gain[i] > 0.0f;
        if (!active && s->tail_left <= 0) continue;
        c.fsw_event = e->fsw_pending[i];
        if (active) {
            memcpy(wl, L, sizeof(float) * n);
            memcpy(wr, R, sizeof(float) * n);
            fx_run(s, wl, wr, n, &c);
            float g = e->gain[i];
            if (g >= 1.0f && target >= 1.0f) {   /* fully on: the effect's output as it is */
                memcpy(L, wl, sizeof(float) * n);
                memcpy(R, wr, sizeof(float) * n);
            } else {
                float step = out ? (g > 0 ? g / n : 1.0f) : 1.0f / (0.01f * SR);
                for (int j = 0; j < n; j++) {
                    g += target > g ? step : -step;
                    g = clampf(g, 0, 1);
                    float gs = g * g * (3.0f - 2.0f * g);   /* smoothstep: no corners at the ends of a fade */
                    L[j] = L[j] + (wl[j] - L[j]) * gs;
                    R[j] = R[j] + (wr[j] - R[j]) * gs;
                }
                e->gain[i] = g;
            }
            if (!s->on && e->gain[i] <= 0.0f) s->tail_left = fx_has_tail(s) ? TAIL_FRAMES : 0;
        } else {
            memset(wl, 0, sizeof(float) * n);
            memset(wr, 0, sizeof(float) * n);
            fx_run(s, wl, wr, n, &c);
            for (int j = 0; j < n; j++) { L[j] += wl[j]; R[j] += wr[j]; }
            s->tail_left -= n;
        }
        e->fsw_pending[i] = 0;
    }
    for (int i = 0; i < NSLOT; i++) if (e->swap[i] && e->gain[i] <= 0.0f) take_type(e, i);
    if (e->ir_xf && pthread_mutex_trylock(&e->fm) == 0) {
        int sig = 0;
        if (e->ir_pending && !e->ir_garbage) { e->ir_garbage = e->ir_cur; e->ir_cur = e->ir_pending; e->ir_pending = NULL; sig = 1; }
        e->ir_xf = 0;
        if (sig) pthread_cond_signal(&e->fc);
        pthread_mutex_unlock(&e->fm);
    }
    float target = e->pedal ? 1.0f : 0.0f, g = e->byp_gain, step = 1.0f / (0.01f * SR);
    float mg0 = e->mg, mg1 = e->master / 100.0f, dmg = (mg1 - mg0) / n;
    int settled = g == target && mg0 == mg1;
    for (int j = 0; j < n; j++) {
        float l, r, mg;
        if (settled) {   /* the common case: no fade, no level ramp */
            mg = mg1;
            l = (g >= 1.0f ? L[j] : dryL[j]) * mg; r = (g >= 1.0f ? R[j] : dryR[j]) * mg;
        } else {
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

static inline int16_t to16(float f) {
    f *= 32767.0f;
    return f > 32767.0f ? 32767 : f < -32768.0f ? -32768 : (int16_t)lrintf(f);
}

static void denormals_off(void) {
#if defined(__arm__) && !defined(__aarch64__)
    unsigned f; __asm__ volatile("vmrs %0, fpscr" : "=r"(f)); f |= 1u << 24; __asm__ volatile("vmsr fpscr, %0" : : "r"(f));
#elif defined(__aarch64__)
    unsigned long f; __asm__ volatile("mrs %0, fpcr" : "=r"(f)); f |= 1ul << 24; __asm__ volatile("msr fpcr, %0" : : "r"(f));
#elif defined(__SSE__)
    __builtin_ia32_ldmxcsr(__builtin_ia32_stmxcsr() | 0x8040);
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

/* 3.3: the controls a knob turn moved, one key per call (the wrapper asks once per block, under the engine lock) */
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
