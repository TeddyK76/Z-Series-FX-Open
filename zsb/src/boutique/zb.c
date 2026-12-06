/* zb.c -- Z-Boutique 2.0: 125 boutique-style pedals in one plugin, one pedal per instance.
 *
 *  - "pedal" picks the model; its state is allocated then (and the old one freed) under the wrapper's engine lock, so
 *    audio never sees a half-made pedal. Each pedal keeps its own knob and footswitch settings while you try others.
 *  - c1..c24 are the pedal's controls (0..1), named and shown in the pedal's own units (c<n>_name, c<n>_display);
 *    f1..f3 are its footswitches (each press toggles a latch, or taps a tempo); l1..l3 their LEDs.
 *  - Nothing is written to disk and there is no log: the host's project (the "state" string) keeps everything.
 *  - State: "ZB2|p=<pedal>|<key>=<i>:<v>,.../<f0><f1><f2>;" for the pedals that differ from their defaults (1.x's
 *    "ZB1|p=<pedal>|<key>=<v0>,...,<v23>/<f0><f1><f2>;" still loads). */
#ifdef ZB_LIB   /* Z-Stomp Boutique links the pedals in: the engine here goes unused (Z-Stomp's is the plugin's) */
#define mpc_engine zb_mpc_engine_unused
#endif
#include "engine.h"
#include "zb.h"
#include "dsp.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "pedals_impl.h"

typedef struct {
    int pedal;
    void *st;
    zb_ctx_t ctx;
    float vals[ZB_NP][ZB_NCTL];
    int fsw[ZB_NP][ZB_NFS];
    int pre[ZB_NP];          /* each pedal's last loaded preset: 0 its defaults, 1..npre a preset */
    int sysprog;             /* the MPC program last picked (or matching the pedal and preset now) */
    unsigned rev;
    double last_tap;
    int fade;
    float bl[256], br[256];
} eng_t;

static double now_ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000.0 + t.tv_nsec / 1e6; }

static void apply_preset(eng_t *e, int p, int q);
static void defaults(eng_t *e, int p) {
    const zb_pedal_t *d = &ZBP[p];
    for (int i = 0; i < ZB_NCTL; i++) e->vals[p][i] = i < d->nctl ? d->ctl[i].def : 0.0f;
    for (int k = 0; k < ZB_NFS; k++) e->fsw[p][k] = k < d->nfs ? d->fs[k].on : 0;
}

static void select_pedal(eng_t *e, int p) {
    p = p < 0 ? 0 : p >= ZB_NP ? ZB_NP - 1 : p;
    free(e->st); e->st = NULL;
    e->pedal = p;
    zb_ctx_t *c = &e->ctx;
    float hb = c->host_bpm; uint32_t sd = c->seed;
    memset(c, 0, sizeof *c);
    c->def = &ZBP[p]; c->host_bpm = hb; c->seed = sd ? sd : 0x51ed27u;
    for (int i = 0; i < ZB_NCTL; i++) c->t[i] = c->s[i] = e->vals[p][i];
    for (int k = 0; k < ZB_NFS; k++) c->fs[k] = e->fsw[p][k];
    e->st = calloc(1, IMPL[p]->size);
    if (e->st) IMPL[p]->init(e->st, c);
    e->fade = 0;
    e->rev++;
}

static void apply_preset(eng_t *e, int p, int q) {
    const zb_pedal_t *d = &ZBP[p];
    if (q < 0) q = 0;
    if (q > d->npre) q = d->npre;
    for (int i = 0; i < ZB_NCTL; i++) e->vals[p][i] = i < d->nctl ? (q > 0 && d->pre[q - 1][i] >= 0 ? d->pre[q - 1][i] : d->ctl[i].def) : 0.0f;
    for (int k = 0; k < ZB_NFS; k++) e->fsw[p][k] = k < d->nfs ? d->fs[k].on : 0;
    e->pre[p] = q;
    if (p == e->pedal) {
        for (int i = 0; i < ZB_NCTL; i++) e->ctx.t[i] = e->vals[p][i];
        for (int k = 0; k < ZB_NFS; k++) e->ctx.fs[k] = e->fsw[p][k];
    }
    e->rev++;
}
/* is the pedal still as its preset (or its defaults) left it? */
static int edited(eng_t *e, int p) {
    const zb_pedal_t *d = &ZBP[p]; int q = e->pre[p];
    for (int i = 0; i < d->nctl; i++) {
        float want = q > 0 && d->pre[q - 1][i] >= 0 ? d->pre[q - 1][i] : d->ctl[i].def;
        if (fabsf(e->vals[p][i] - want) > 1e-4f) return 1;
    }
    return 0;
}

static void *zb_create(const char *dir) {
    (void)dir;
    eng_t *e = calloc(1, sizeof *e);
    if (!e) return NULL;
    for (int p = 0; p < ZB_NP; p++) { defaults(e, p); e->pre[p] = 0; }
    select_pedal(e, 0);
    return e;
}
static void zb_destroy(void *p) { eng_t *e = p; if (!e) return; free(e->st); free(e); }

/* ---- state */
static const char *find_key(const char *s, const char *key) {   /* "|key=" or ";key=" */
    size_t kl = strlen(key);
    for (const char *r = s; (r = strstr(r, key)); r++)
        if ((r[-1] == '|' || r[-1] == ';') && r[kl] == '=') return r + kl + 1;
    return NULL;
}
static void load_state(eng_t *e, const char *s) {
    int v2 = !strncmp(s, "ZB2|", 4);
    if (!v2 && strncmp(s, "ZB1|", 4)) return;
    const char *q = strstr(s, "|p=");
    if (!q) return;   /* not a state of ours */
    const char *sp = strstr(s, "|s=");
    e->sysprog = sp ? atoi(sp + 3) : 0;
    int want = atoi(q + 3);
    for (int p = 0; p < ZB_NP; p++) {
        defaults(e, p); e->pre[p] = 0;
        const char *r = find_key(s + 3, ZBP[p].key);
        if (!r) continue;
        if (v2) {   /* index:value pairs */
            while (*r && *r != '/' && *r != ';' && *r != '|') {
                char *end; long i = strtol(r, &end, 10);
                if (end == r || *end != ':') break;
                r = end + 1;
                float v = strtof(r, &end);
                if (end == r) break;
                if (i >= 0 && i < ZB_NCTL) e->vals[p][i] = clampf(v, 0, 1);
                r = end; if (*r == ',') r++;
            }
        } else {
            for (int i = 0; i < ZB_NCTL; i++) {
                char *end; float v = strtof(r, &end);
                if (end == r) break;
                e->vals[p][i] = clampf(v, 0, 1);
                r = end; if (*r == ',') r++;
            }
        }
        if (*r == '/') { r++; for (int k = 0; k < ZB_NFS && (r[k] == '0' || r[k] == '1'); k++) e->fsw[p][k] = r[k] == '1'; r += ZB_NFS; }
        if (*r == '@') { int q = atoi(r + 1); if (q > 0 && q <= ZBP[p].npre) e->pre[p] = q; }
    }
    if (want < 0 || want >= ZB_NP) want = 0;
    if (want != e->pedal || !e->st) select_pedal(e, want);
    else {
        zb_ctx_t *c = &e->ctx;
        for (int i = 0; i < ZB_NCTL; i++) c->t[i] = e->vals[e->pedal][i];
        for (int k = 0; k < ZB_NFS; k++) c->fs[k] = e->fsw[e->pedal][k];
        e->rev++;
    }
}
/* 2.0: only what differs from each pedal's defaults is written (125 pedals would not fit the host's 8 KB
 * otherwise): "ZB2|p=<pedal>|<key>=<i>:<v>,<i>:<v>/<fsw>;..." with the current pedal first; a pedal left at its
 * defaults is not written at all. If it still runs out of room, the pedals that do not fit keep their defaults. */
static int pedal_entry(eng_t *e, int p, char *buf, int len) {
    const zb_pedal_t *d = &ZBP[p];
    int n = 0, any = 0, fsd = 0;
    for (int k = 0; k < d->nfs; k++) if (e->fsw[p][k] != d->fs[k].on) fsd = 1;
    n += snprintf(buf + n, len - n, "%s=", d->key);
    for (int i = 0; i < d->nctl && n < len; i++) {
        float v = e->vals[p][i];
        if (fabsf(v - d->ctl[i].def) < 1e-5f) continue;
        n += snprintf(buf + n, len - n, "%s%d:%.5g", any ? "," : "", i, v); any = 1;
    }
    if (!any && !fsd && p != e->pedal && e->pre[p] == 0) return 0;
    if (n < len) n += snprintf(buf + n, len - n, "/%d%d%d", e->fsw[p][0], e->fsw[p][1], e->fsw[p][2]);
    if (n < len && e->pre[p] > 0) n += snprintf(buf + n, len - n, "@%d", e->pre[p]);   /* 2.1: the preset it came from */
    return n < len ? n : -1;
}
static int save_state(eng_t *e, char *buf, int len) {
    int n = snprintf(buf, len, "ZB2|p=%d|s=%d", e->pedal, e->sysprog);
    char ent[1024];
    for (int k = -1; k < ZB_NP; k++) {
        int p = k < 0 ? e->pedal : k;
        if (k >= 0 && p == e->pedal) continue;
        int m = pedal_entry(e, p, ent, sizeof ent);
        if (m <= 0) continue;
        if (n + m + 2 >= len) continue;   /* no room: this pedal stays at its defaults */
        buf[n++] = k < 0 ? '|' : ';'; memcpy(buf + n, ent, m); n += m; buf[n] = 0;
    }
    return n;
}

/* ---- display text in each control's unit */
static int fmt_ctl(const zb_ctl_t *d, float x, char *b, int len) {
    float v = d->kind <= CK_PCT ? x : d->log ? d->lo * powf(d->hi / d->lo, x) : d->lo + (d->hi - d->lo) * x;
    switch (d->kind) {
    case CK_DIAL: return snprintf(b, len, "%.1f", x * 10.0f);
    case CK_PCT: return snprintf(b, len, "%d%%", (int)(x * 100.0f + 0.5f));
    case CK_MS: return v < 10 ? snprintf(b, len, "%.1fms", v) : v < 1000 ? snprintf(b, len, "%dms", (int)(v + 0.5f)) : snprintf(b, len, "%.2fs", v / 1000.0f);
    case CK_HZ: return v < 10 ? snprintf(b, len, "%.2fHz", v) : v < 1000 ? snprintf(b, len, "%dHz", (int)(v + 0.5f)) : snprintf(b, len, "%.1fk", v / 1000.0f);
    case CK_DB: return snprintf(b, len, "%+.1fdB", v);
    case CK_BPM: return snprintf(b, len, "%d", (int)(v + 0.5f));
    case CK_X: return snprintf(b, len, "%.2fx", v);
    default: {
        int k = (int)(x * (float)(d->nopt - 1) + 0.5f);
        k = k < 0 ? 0 : k >= d->nopt ? d->nopt - 1 : k;
        return snprintf(b, len, "%s", d->opts[k]);
    }
    }
}

/* ---- keys */
enum { K_NONE, K_PRESET, K_PEDAL, K_C, K_F, K_L, K_FACE, K_KN, K_D, K_I, K_H, K_PNAME, K_PTYPE, K_PMODEL, K_PNUM, K_STATE, K_REV, K_BPM, K_STATUS };
static int parse_key(const char *key, int *idx, int *suf) {
    *idx = 0; *suf = 0;
    if (!strcmp(key, "prename")) { *suf = 2; return K_PRESET; }   /* the preset's name as a readout */
    char k[48]; snprintf(k, sizeof k, "%s", key);
    size_t n = strlen(k);
    if (n > 5 && !strcmp(k + n - 5, "_name")) { *suf = 1; k[n - 5] = 0; }
    else if (n > 8 && !strcmp(k + n - 8, "_display")) { *suf = 2; k[n - 8] = 0; }
    static const struct { const char *k; int op; } FIX[] = {
        {"pedal", K_PEDAL}, {"preset", K_PRESET}, {"face", K_FACE}, {"pname", K_PNAME}, {"ptype", K_PTYPE}, {"pmodel", K_PMODEL}, {"pnum", K_PNUM},
        {"state", K_STATE}, {"display_rev", K_REV}, {"lfo_bpm", K_BPM}, {"status", K_STATUS}};
    for (unsigned i = 0; i < sizeof FIX / sizeof FIX[0]; i++) if (!strcmp(k, FIX[i].k)) return FIX[i].op;
    static const struct { const char *p; int op, max; } PRE[] = {
        {"kn", K_KN, ZB_NCTL}, {"c", K_C, ZB_NCTL}, {"f", K_F, ZB_NFS}, {"l", K_L, ZB_NFS}, {"d", K_D, ZB_NDESC}, {"i", K_I, ZB_NINFO}, {"h", K_H, ZB_NHELP}};
    for (unsigned i = 0; i < sizeof PRE / sizeof PRE[0]; i++) {
        size_t pl = strlen(PRE[i].p);
        if (!strncmp(k, PRE[i].p, pl) && k[pl] >= '1' && k[pl] <= '9') {
            char *end; long v = strtol(k + pl, &end, 10);
            if (*end || v < 1 || v > PRE[i].max) return K_NONE;
            *idx = (int)v - 1; return PRE[i].op;
        }
    }
    return K_NONE;
}

static void tap(eng_t *e) {
    double t = now_ms(), dt = t - e->last_tap;
    e->last_tap = t;
    if (dt < 60 || dt > 2000) return;
    /* the tapped interval sets the pedal's tempo (BPM), else its time (ms), else its speed (Hz) */
    const zb_pedal_t *d = &ZBP[e->pedal];
    static const int ORDER[3] = {CK_BPM, CK_MS, CK_HZ};
    for (int o = 0; o < 3; o++)
        for (int i = 0; i < d->nctl; i++) {
            const zb_ctl_t *k = &d->ctl[i];
            if (k->kind != ORDER[o]) continue;
            float want = o == 0 ? 60000.0f / (float)dt : o == 1 ? (float)dt : 1000.0f / (float)dt;
            want = clampf(want, k->lo > 0 ? k->lo : 0, k->hi);
            float v = k->log && k->lo > 0 ? logf(want / k->lo) / logf(k->hi / k->lo) : (want - k->lo) / (k->hi - k->lo);
            v = clampf(v, 0, 1);
            e->vals[e->pedal][i] = e->ctx.t[i] = v;
            e->rev++;
            return;
        }
}

/* ---- 2.3: the MPC's own preset list (VST programs). Program 0 is "Init" (pedal 1 at its defaults); then every pedal's
 * presets in order, pedal by pedal. Setting "sysprog" picks the pedal and loads the preset; "sysprog:<n>" names one. */
static int prog_find(int n, int *pp, int *qq) {
    if (n < 0) return 0;
    if (n == 0) { *pp = 0; *qq = 0; return 1; }
    n -= 1;
    for (int p = 0; p < ZB_NP; p++) {
        if (n < ZBP[p].npre) { *pp = p; *qq = n + 1; return 1; }
        n -= ZBP[p].npre;
    }
    return 0;
}
static int prog_of(int p, int q) {   /* the program for this pedal and preset, -1 if it has none */
    if (p == 0 && q == 0) return 0;
    if (q < 1) return -1;
    int n = 1; for (int k = 0; k < p; k++) n += ZBP[k].npre;
    return n + q - 1;
}
/* no program matches (a pedal at its defaults): it keeps the last one, so the host re-sending it changes nothing */
static void sync_prog(eng_t *e) { int n = prog_of(e->pedal, e->pre[e->pedal]); if (n >= 0) e->sysprog = n; }

static void zb_set(void *p, const char *key, const char *val) {
    eng_t *e = p; int idx, suf;
    if (!strcmp(key, "sysprog")) {
        int n = atoi(val), pp, qq;
        if (n == e->sysprog || !prog_find(n, &pp, &qq)) return;   /* the host re-sending the current one keeps edits */
        if (pp != e->pedal) select_pedal(e, pp);
        apply_preset(e, pp, qq);
        e->sysprog = n;
        return;
    }
    int op = parse_key(key, &idx, &suf);
    if (suf) return;
    float f = (float)atof(val);
    switch (op) {
    case K_PEDAL: { int v = (int)(f + 0.5f); if (v != e->pedal) { select_pedal(e, v); sync_prog(e); } return; }
    case K_PRESET: {   /* only a change loads it: the host re-sending the same value leaves your edits alone */
        int v = (int)(f + 0.5f), np = ZBP[e->pedal].npre;
        if (v > np) v = np;
        if (v < 0) v = 0;
        if (v != e->pre[e->pedal]) { apply_preset(e, e->pedal, v); sync_prog(e); }
        return;
    }
    case K_C:
        if (idx < ZBP[e->pedal].nctl) { f = clampf(f, 0, 1); e->vals[e->pedal][idx] = f; e->ctx.t[idx] = f; }
        return;
    case K_F: {
        const zb_pedal_t *d = &ZBP[e->pedal];
        if (f < 0.5f || idx >= d->nfs) return;
        if (d->fs[idx].tap) tap(e);
        else { e->fsw[e->pedal][idx] ^= 1; e->ctx.fs[idx] = e->fsw[e->pedal][idx]; e->rev++; }
        return;
    }
    case K_STATE: load_state(e, val); return;
    case K_BPM: e->ctx.host_bpm = f; return;
    default: return;
    }
}

static int put(char *b, int len, const char *s) { int n = snprintf(b, len, "%s", s); return n < len ? (n ? n : 1) : 0; }
static int zb_get(void *p, const char *key, char *buf, int len) {
    eng_t *e = p; int idx, suf;
    if (!strcmp(key, "sysprog")) return snprintf(buf, len, "%d", e->sysprog);
    if (!strncmp(key, "sysprog:", 8)) {   /* a program's name: "Init", else the pedal's name and the preset's */
        int pp, qq;
        if (!prog_find(atoi(key + 8), &pp, &qq)) return 0;
        if (pp == 0 && qq == 0) return snprintf(buf, len, "Init");
        return snprintf(buf, len, "%s %s", ZBP[pp].name, ZBP[pp].pre_name[qq - 1]);
    }
    int op = parse_key(key, &idx, &suf);
    const zb_pedal_t *d = &ZBP[e->pedal];
    char t[96];
    switch (op) {
    case K_PEDAL:
        if (suf == 2) return put(buf, len, d->name);
        return suf ? 0 : snprintf(buf, len, "%d", e->pedal);
    case K_FACE: return suf ? 0 : snprintf(buf, len, "%d", e->pedal);
    case K_PRESET: {
        int q = e->pre[e->pedal];
        if (suf == 1) return put(buf, len, "Preset");
        if (suf == 2) {
            if (q == 0) snprintf(t, sizeof t, "Default%s", edited(e, e->pedal) ? " *" : "");
            else snprintf(t, sizeof t, "%d/%d %s%s", q, d->npre, d->pre_name[q - 1], edited(e, e->pedal) ? " *" : "");
            return put(buf, len, t);
        }
        return snprintf(buf, len, "%d", q);
    }
    case K_C:
        if (suf == 1) return put(buf, len, idx < d->nctl ? d->ctl[idx].qname : "-");
        if (suf == 2) { if (idx >= d->nctl) return put(buf, len, " "); fmt_ctl(&d->ctl[idx], e->vals[e->pedal][idx], t, sizeof t); return put(buf, len, t); }
        return snprintf(buf, len, "%.5f", e->vals[e->pedal][idx]);
    case K_F: return suf ? 0 : put(buf, len, "0");
    case K_L: return suf ? 0 : put(buf, len, idx < d->nfs && !d->fs[idx].tap && e->fsw[e->pedal][idx] ? "1" : "0");
    case K_KN: return suf ? 0 : put(buf, len, idx < d->nctl ? d->ctl[idx].qname : " ");
    case K_D: return suf ? 0 : put(buf, len, d->desc[idx][0] ? d->desc[idx] : " ");
    case K_I: return suf ? 0 : put(buf, len, d->info[idx][0] ? d->info[idx] : " ");
    case K_H: return suf ? 0 : put(buf, len, d->help[idx][0] ? d->help[idx] : " ");
    case K_PNAME: return suf ? 0 : put(buf, len, d->name);
    case K_PTYPE: return suf ? 0 : put(buf, len, d->type);
    case K_PMODEL: if (suf) return 0; snprintf(t, sizeof t, "After the %s", d->model); return put(buf, len, t);
    case K_PNUM: if (suf) return 0; snprintf(t, sizeof t, "PEDAL %d / %d", e->pedal + 1, ZB_NP); return put(buf, len, t);
    case K_STATE: return suf ? 0 : save_state(e, buf, len);
    case K_REV: return suf ? 0 : snprintf(buf, len, "%u", e->rev);
    case K_STATUS: if (suf) return 0; snprintf(t, sizeof t, "%s  -  %s", d->name, d->type); return put(buf, len, t);
    default: return 0;
    }
}

static void zb_process(void *p, const int16_t *in, int16_t *out, int frames) {
#if defined(__arm__)
    uint32_t r; __asm__ volatile("vmrs %0, fpscr" : "=r"(r)); r |= 1u << 24; __asm__ volatile("vmsr fpscr, %0" ::"r"(r));
#elif defined(__SSE__) || defined(__x86_64__)
    unsigned csr = __builtin_ia32_stmxcsr(); __builtin_ia32_ldmxcsr(csr | 0x8040);
#endif
    eng_t *e = p;
    if (frames > 256) frames = 256;
    for (int i = 0; i < frames; i++) { e->bl[i] = in[2 * i] * (1.0f / 32768.0f); e->br[i] = in[2 * i + 1] * (1.0f / 32768.0f); }
    zb_ctx_t *c = &e->ctx;
    for (int i = 0; i < c->def->nctl; i++) {
        if (c->def->ctl[i].kind >= CK_SW) c->s[i] = c->t[i];
        else { float d = c->t[i] - c->s[i]; c->s[i] = fabsf(d) < 1e-5f ? c->t[i] : c->s[i] + d * 0.3f; }
    }
    if (e->st) IMPL[e->pedal]->run(e->st, c, e->bl, e->br, frames);
    const float trim = c->def->trim;   /* each pedal's own output trim (about unity at its defaults) */
    if (trim != 1.0f) for (int i = 0; i < frames; i++) { e->bl[i] *= trim; e->br[i] *= trim; }
    for (int i = 0; i < frames; i++) {
        float g = 1.0f;
        if (e->fade < 1024) { g = (float)e->fade / 1024.0f; e->fade++; }
        float l = e->bl[i] * g, rr = e->br[i] * g;
        union { float f; uint32_t u; } ul = {l}, ur = {rr};   /* (a bit test: -ffast-math drops x != x) */
        if ((ul.u & 0x7f800000u) == 0x7f800000u || (ur.u & 0x7f800000u) == 0x7f800000u) { l = rr = 0; select_pedal(e, e->pedal); }   /* never pass a NaN or Inf on: restart the pedal */
        /* a soft ceiling above -1.4 dBFS */
        if (fabsf(l) > 0.85f) l = (l > 0 ? 1 : -1) * (0.85f + 0.15f * sat((fabsf(l) - 0.85f) / 0.15f));
        if (fabsf(rr) > 0.85f) rr = (rr > 0 ? 1 : -1) * (0.85f + 0.15f * sat((fabsf(rr) - 0.85f) / 0.15f));
        out[2 * i] = (int16_t)(l * 32767.0f); out[2 * i + 1] = (int16_t)(rr * 32767.0f);
    }
#if defined(__SSE__) || defined(__x86_64__)
    __builtin_ia32_ldmxcsr(csr);
#endif
}

static void zb_midi(void *p, const uint8_t *m, int n) { (void)p; (void)m; (void)n; }   /* an effect: MIDI is ignored */
static void zb_render(void *p, int16_t *out, int frames) { (void)p; memset(out, 0, sizeof(int16_t) * 2 * frames); }
static const mpc_engine_t ENG = {zb_create, zb_destroy, zb_midi, zb_set, zb_get, zb_render, zb_process, NULL};
const mpc_engine_t *mpc_engine(void) { return &ENG; }

#ifdef ZB_LIB
/* ---- for Z-Stomp Boutique (src/fx.c run_bq): a pedal's engine, its controls' value text and its kind */
const zb_impl_t *zbl_impl(int p) { return p >= 0 && p < ZB_NP ? IMPL[p] : NULL; }
void zbl_text(int p, int i, float v, char *b, int len) { if (p >= 0 && p < ZB_NP && i < ZBP[p].nctl) fmt_ctl(&ZBP[p].ctl[i], v, b, len); else snprintf(b, len, "-"); }
const char *zbl_type(int p) { return p >= 0 && p < ZB_NP ? ZBP[p].type : ""; }
const zb_pedal_t *zbl_def(int p) { return p >= 0 && p < ZB_NP ? &ZBP[p] : NULL; }
#endif
