/* fx.c -- the effect kernels. Each pedal effect runs on one of these families with its own flavour, and its
 * knobs are read through their roles (fx_table.h), in the pedal's own units. These are models written for this
 * plugin -- voiced after the pedal's effect descriptions and knob ranges, not copies of Zoom's DSP. */
#include "fx.h"
#include "ir.h"
#include <stdio.h>
#include <stdlib.h>

/* ------------------------------------------------------------------ knob access */
static inline int has(const slot_t *s, int r) { return s->ri[r] >= 0; }
static inline const fxp_t *pp(const slot_t *s, int r) { return &FX[s->type].p[(int)s->ri[r]]; }
static inline int pr(const slot_t *s, int r, int d) { return s->ri[r] < 0 ? d : s->raw[(int)s->ri[r]]; }
static inline int pmax(const slot_t *s, int r) { return s->ri[r] < 0 ? 1 : pp(s, r)->max; }
/* normalised 0..1 */
static inline float pn(const slot_t *s, int r, float d) {
    if (s->ri[r] < 0) return d;
    int k = s->ri[r], mx = pp(s, r)->max;
    if (s->sv_ok) return s->sv[k];
    return mx > 0 ? (float)s->raw[k] / (float)mx : 0.0f;
}
/* smoothed value in pedal units */
static inline float psm(const slot_t *s, int r) { return s->ri[r] < 0 ? 0.0f : pn(s, r, 0) * (float)pp(s, r)->max; }
/* a switch (max 1) or amount knob: on/1.0 when absent */
static inline float pswitch(const slot_t *s, int r, float d) { return s->ri[r] < 0 ? d : pn(s, r, d); }
static float p_level(const slot_t *s) {
    if (!has(s, R_LEVEL)) return 1.0f;
    const fxp_t *p = pp(s, R_LEVEL);
    float unity = p->max >= 120 ? 100.0f : p->max * 0.5f;
    return psm(s, R_LEVEL) / unity;
}
/* centred EQ knob in dB */
static float p_db(const slot_t *s, int r, float range) {
    if (!has(s, r)) return 0.0f;
    int mx = pmax(s, r);
    float c = mx * 0.5f;
    return (psm(s, r) - c) / c * range;
}

static const float SYNC_BEATS[28] = {0.125f, 0.1667f, 0.1875f, 0.25f, 0.3333f, 0.375f, 0.5f, 0.6667f, 0.75f, 1.0f,
                                     1.3333f, 1.5f, 2.0f, 3.0f, 4.0f, 5.0f, 6.0f, 7.0f, 8.0f, 12.0f, 16.0f, 20.0f,
                                     24.0f, 32.0f, 40.0f, 48.0f, 56.0f, 64.0f};
static const char *SYNC_NAMES[28] = {"1/32", "1/16T", "1/32.", "1/16", "1/8T", "1/16.", "1/8", "1/4T", "1/8.", "1/4",
                                     "1/2T", "1/4.", "1/2", "1/2.", "1 bar", "5/4", "6/4", "7/4", "2 bar", "3 bar",
                                     "4 bar", "5 bar", "6 bar", "8 bar", "10 bar", "12 bar", "14 bar", "16 bar"};

/* the free-time part of a Time knob (beyond it the pedal lists tempo divisions) */
static int time_cap(int mx) {
    if (mx >= 1000) { int r = mx % 100; return r < 30 ? mx - r : mx; }
    return mx;
}
static float bpm_of(const slot_t *s, const fxctx_t *c) {
    if (has(s, R_TEMPO)) { int t = pr(s, R_TEMPO, 0); if (t >= 30) return (float)t; }
    return c->bpm > 20 ? c->bpm : 120.0f;
}
static float time_ms(const slot_t *s, int r, float dflt, float bpm) {
    if (!has(s, r)) return dflt;
    int v = pr(s, r, 0), mx = pmax(s, r);
    if (mx >= 250) {
        int cap = time_cap(mx);
        if (v < cap) return (float)(v + 1);
        int i = v - cap; if (i > 27) i = 27;
        return SYNC_BEATS[i] * 60000.0f / bpm;
    }
    if (mx >= 150) return v * 10.0f + 10.0f;
    float n = (float)v / mx;
    if (has(s, R_TEMPO) || has(s, R_DIV)) { int i = (int)(n * 14.0f); return SYNC_BEATS[3 + (i > 24 ? 24 : i)] * 60000.0f / bpm; }
    return 10.0f + n * n * 1990.0f;
}
static float rate_hz(const slot_t *s, int r, float dflt, float bpm) {
    if (!has(s, r)) return dflt;
    int v = pr(s, r, 0), mx = pmax(s, r);
    int cap = (mx >= 60 && mx <= 80) ? 49 : mx;
    if (v > cap) { int i = v - cap - 1; if (i > 27) i = 27; if (i < 0) i = 0; return bpm / 60.0f / SYNC_BEATS[i + 3 > 27 ? 27 : i + 3]; }
    return 0.08f * powf(150.0f, (float)v / (cap > 0 ? cap : 1));
}
static float rv(const slot_t *s, int r, float d);
static float pred_ms(const slot_t *s, float dflt) {
    if (!has(s, R_PRED)) return dflt;
    if (pp(s, R_PRED)->fmt) return rv(s, R_PRED, dflt);   /* 4.0: a knob in ms */
    int v = pr(s, R_PRED, 0), mx = pmax(s, R_PRED);
    if (mx <= 1) return v ? 40.0f : 0.0f;
    if (mx <= 50) return v * 2.0f;
    return (float)v;
}
static float semis_of(const slot_t *s, int r, float dflt) {
    if (!has(s, r)) return dflt;
    int v = pr(s, r, 0), mx = pmax(s, r);
    if (mx == 25 || mx == 24) return (float)(v - 12);
    if (mx == 30) return (float)(v - 12);
    if (mx == 50) return (v - 25) * 0.1f;           /* cents knobs: tenths of a semitone */
    if (mx == 66) return (float)(v - 33) * 0.75f;   /* DualShft: +-2 octaves */
    return (pn(s, r, 0.5f) - 0.5f) * 24.0f;
}
static inline float hz_log(float n, float lo, float hi) { return lo * fast_exp2(clampf(n, 0, 1) * log2f(hi / lo)); }   /* log2f of constants folds at compile time */

/* wet/dry helpers: delay/reverb keep the dry and add the effect; "Dry" switches can mute it */
static float dry_gain(const slot_t *s) {
    if (!has(s, R_DRY)) return 1.0f;
    return pmax(s, R_DRY) <= 1 ? (float)pr(s, R_DRY, 1) : pn(s, R_DRY, 1.0f);
}
static float bal_wet(const slot_t *s, float d) { return has(s, R_BAL) ? pn(s, R_BAL, d) : d; }

/* ------------------------------------------------------------------ setup */
void fx_slot_init(slot_t *s) {
    /* 4.0 rebuild: a slot starts with no memory; the engine attaches each buffer group (or one whole arena) when an
     * effect that needs it is picked (allocated off the audio thread, zeroed and faulted in) */
    memset(s, 0, sizeof *s);
    s->seed = 0x9E3779B9u;
    fx_bind(s);
}
size_t fx_group_floats(int g) {
    switch (g) {
    case BUF_DL0: case BUF_DL1: return DL_MAIN;
    case BUF_FDN: return 8 * DL_FDN;
    case BUF_SH: return 8 * DL_SHORT;
    default: return DL_AUX;   /* BUF_AUX0, BUF_AUX1 */
    }
}
void fx_attach(slot_t *s, int g, float *p) {
#define ATTACH(d, len) do { (d)->buf = p; (d)->mask = (len) - 1; (d)->w = 0; p += (len); } while (0)
    switch (g) {
    case BUF_DL0: ATTACH(&s->dl[0], DL_MAIN); break;
    case BUF_DL1: ATTACH(&s->dl[1], DL_MAIN); break;
    case BUF_FDN: for (int i = 0; i < 8; i++) ATTACH(&s->fdn[i], DL_FDN); break;
    case BUF_SH: for (int i = 0; i < 8; i++) ATTACH(&s->sh[i], DL_SHORT); break;
    case BUF_AUX0: ATTACH(&s->aux[0], DL_AUX); break;
    case BUF_AUX1: ATTACH(&s->aux[1], DL_AUX); break;
    }
#undef ATTACH
    s->have |= (uint8_t)g;
}
void fx_attach_whole(slot_t *s, float *a) {
    /* one contiguous arena (the Tetrachrome and Terrarium states live in it); every group points into it */
    s->mem = a;
    float *p = a;
    for (int g = BUF_DL0; g <= BUF_AUX1; g <<= 1) { fx_attach(s, g, p); p += fx_group_floats(g); }
    s->have |= BUF_WHOLE;
}


static int role_stepped(int r) {
    switch (r) {
    case R_MODE: case R_WAVE: case R_WAVE2: case R_SYNC: case R_DIV: case R_PATTERN: case R_STEP: case R_DIR: case R_TAIL:
    case R_PP: case R_LINK: case R_TRIG: case R_KNEE: case R_TIME: case R_TIME2: case R_PITCH: case R_PITCH2: case R_BITS:
    case R_SRATE: case R_TEMPO: case R_CHAR: case R_TUBE: case R_RATE: case R_RATE2: case R_PRED: case R_PRED2: return 1;
    default: return 0;
    }
}

void fx_bind(slot_t *s) {
    memset(s->ri, -1, sizeof s->ri);
    const fxdef_t *d = &FX[s->type];
    for (int k = d->np - 1; k >= 0; k--) s->ri[d->p[k].role] = (int8_t)k;   /* first knob of a role wins */
    s->disc = 0;
    for (int k = 0; k < d->np; k++) if (d->p[k].max < 10 || role_stepped(d->p[k].role)) s->disc |= (uint16_t)(1u << k);
    s->sv_ok = 0;
}

/* knob smoothing, once per block (~30 ms glide); stepped knobs and the first block after a change snap */
static void smooth_knobs(slot_t *s, int n) {
    const fxdef_t *d = &FX[s->type];
    float a = 1.0f - expf(-(float)n / (0.03f * SR));
    for (int k = 0; k < d->np; k++) {
        float t = d->p[k].max > 0 ? (float)s->raw[k] / (float)d->p[k].max : 0.0f;
        float fi = s->fine[k];
        if (!(s->disc >> k & 1) && fi >= 0.0f && d->p[k].max > 0 && (int)lroundf(fi * d->p[k].max) == s->raw[k]) t = fi;   /* between steps */
        if (!s->sv_ok || (s->disc >> k & 1)) s->sv[k] = t;
        else { s->sv[k] += a * (t - s->sv[k]); if (fabsf(t - s->sv[k]) < 1e-5f) s->sv[k] = t; }
    }
    s->sv_ok = 1;
}

void fx_set_type(slot_t *s, int type) {
    if (type < 0 || type >= FX_COUNT) type = 0;
    s->type = type;
    const fxdef_t *d = &FX[type];
    for (int k = 0; k < 9; k++) { s->raw[k] = k < d->np ? d->p[k].def : 0; s->fine[k] = -1.0f; }
    fx_bind(s);
    s->need_reset = 1;
}

/* 2.5: which buffer groups each family writes (checked by grepping each run_*: s->dl / fdn / sh / aux) */
static const uint8_t FAM_BUFS[FAM_COUNT] = {
    [FAM_DELAY] = BUF_DL0 | BUF_DL1 | BUF_AUX0 | BUF_AUX1 | BUF_SH,
    [FAM_REVERB] = BUF_DL0 | BUF_DL1 | BUF_FDN | BUF_SH | BUF_AUX0 | BUF_AUX1,
    [FAM_CHORUS] = BUF_SH, [FAM_PITCH] = BUF_DL0 | BUF_SH | BUF_AUX0 | BUF_AUX1, [FAM_FILTER] = BUF_SH,
    [FAM_AMP] = BUF_FDN | BUF_SH, [FAM_SYNTH] = BUF_DL0, [FAM_LOFI] = BUF_SH, [FAM_GLITCH] = BUF_DL0 | BUF_DL1,
    [FAM_LOOPER] = BUF_DL0 | BUF_DL1,
    /* 4.0 */
    [FAM_STRIP] = BUF_SH, [FAM_TAPE] = BUF_SH, [FAM_RETRO] = BUF_SH, [FAM_SCREAM] = BUF_SH, [FAM_FILTER2] = BUF_SH,
    [FAM_IRVERB] = BUF_FDN | BUF_SH | BUF_AUX0 | BUF_AUX1, [FAM_RIG] = BUF_SH | BUF_FDN,
    [FAM_CHROMA] = BUF_DL0 | BUF_DL1 | BUF_FDN | BUF_SH | BUF_AUX0 | BUF_AUX1,   /* their state is the whole arena */
    [FAM_COSMOS] = BUF_DL0 | BUF_DL1 | BUF_FDN | BUF_SH | BUF_AUX0 | BUF_AUX1,
#ifdef HAVE_BQ
    [FAM_BQ] = BUF_DL0 | BUF_DL1 | BUF_FDN | BUF_SH | BUF_AUX0 | BUF_AUX1,   /* a boutique pedal: the whole arena */
#endif
};

void fx_reset(slot_t *s) {
    /* the small state now; the old effect's buffers (only the groups it wrote) a slice at a time, in fx_settle() */
    memset(s->lfo, 0, sizeof s->lfo);
    memset(s->xs, 0, sizeof s->xs); s->xenv = 0.0f; s->xg = 1.0f;   /* 4.0: the extra controls */
    memset(s->op, 0, sizeof s->op);
    memset(s->bs, 0, sizeof s->bs);
    memset(s->svf, 0, sizeof s->svf);
    memset(s->env, 0, sizeof s->env);
    memset(s->psh, 0, sizeof s->psh);
    memset(s->sm, 0, sizeof s->sm);
    memset(s->st, 0, sizeof s->st);
    memset(s->ist, 0, sizeof s->ist);   /* (4.0: ist[15] = 0 also re-inits a Tetrachrome / Terrarium state) */
    for (int i = 0; i < 2; i++) s->dl[i].w = 0;
    for (int i = 0; i < 8; i++) { s->fdn[i].w = 0; s->sh[i].w = 0; }
    for (int i = 0; i < 2; i++) s->aux[i].w = 0;
    s->lfo[1].ph = 0.25f; s->lfo[3].ph = 0.5f;
    s->clr |= s->dirty;
    s->dirty = 0;
    s->clr_pos = 0;
    s->need_reset = 0;
}

uint8_t fx_need(int type) {
    int f = FX[type].fam;
#ifdef HAVE_BQ
    if (f == FAM_BQ) return (uint8_t)(BUF_WHOLE | 63);
#endif
    return f == FAM_CHROMA || f == FAM_COSMOS ? (uint8_t)(BUF_WHOLE | 63) : FAM_BUFS[f];
}

int fx_settle(slot_t *s, uint32_t budget) {
    if (s->need_reset) fx_reset(s);
    s->clr &= s->have;   /* 4.0: only memory the slot has */
    while (s->clr && budget) {
        int g = __builtin_ctz(s->clr);
        float *base; uint32_t len;
        switch (1 << g) {
        case BUF_DL0: base = s->dl[0].buf; len = DL_MAIN; break;
        case BUF_DL1: base = s->dl[1].buf; len = DL_MAIN; break;
        case BUF_FDN: base = s->fdn[0].buf; len = 8 * DL_FDN; break;    /* the groups are contiguous in the arena */
        case BUF_SH: base = s->sh[0].buf; len = 8 * DL_SHORT; break;
        case BUF_AUX0: base = s->aux[0].buf; len = DL_AUX; break;
        default: base = s->aux[1].buf; len = DL_AUX; break;
        }
        uint32_t k = len - s->clr_pos < budget ? len - s->clr_pos : budget;
        memset(base + s->clr_pos, 0, k * sizeof(float));
        s->clr_pos += k; budget -= k;
        if (s->clr_pos >= len) { s->clr &= (uint8_t)~(1u << g); s->clr_pos = 0; }
    }
    return s->clr != 0;
}

int fx_has_tail(const slot_t *s) {
    int fam = FX[s->type].fam;
    if (fam != FAM_DELAY && fam != FAM_REVERB) return 0;
    return has(s, R_TAIL) ? pr(s, R_TAIL, 0) : 0;
}

/* ------------------------------------------------------------------ reverse reader: two heads, triangular windows */
static float rev_read(const dl_t *d, float *ph, float seg) {
    /* ph runs 0..1 over one segment; the head reads the last segment backwards */
    *ph += 1.0f / seg;
    if (*ph >= 1.0f) *ph -= 1.0f;
    float p2 = *ph + 0.5f; if (p2 >= 1.0f) p2 -= 1.0f;
    float a = dl_read(d, 1.0f + 2.0f * *ph * seg), b = dl_read(d, 1.0f + 2.0f * p2 * seg);
    float wa = 1.0f - fabsf(2.0f * *ph - 1.0f), wb = 1.0f - fabsf(2.0f * p2 - 1.0f);
    return a * wa + b * wb;
}

/* ================================================================== DELAY */
/* 2.3: a model's own voicing (tools/rb_models.py): FXV[type][k], 0 = the kernel's built-in constant */
#define VOX(s) (FXV[(s)->type])
/* 2.5: the per-model special cases test the effect's name; the first letter settles almost every test without strcmp */
#define NM(lit) (nm[0] == (lit)[0] && !strcmp(nm, lit))
#define NMS(lit) (FX[s->type].name[0] == (lit)[0] && !strcmp(FX[s->type].name, lit))
#define VV(v, k, d) ((v)[k] != 0.0f ? (v)[k] : (d))
#include "revir.h"
#include "fx40.inc"   /* 4.0: the new families and the helpers the 3.x kernels now share (formats, gate, clippers) */

#ifdef HAVE_BQ
/* ------------------------------------------------------------------ Z-Stomp Boutique: a Z-Boutique pedal as an effect.
 * Its state lives in the slot's whole arena (zeroed by fx_settle before it runs): a header (the pedal's control
 * context) then the pedal's own state. Knob k is the pedal's control k (knobs 0..1 as the slot smooths them,
 * switches by position), then its latching footswitches as on/off knobs; controls past nine stay at their defaults. */
#include "boutique/zb.h"
const zb_impl_t *zbl_impl(int p);
void zbl_text(int p, int i, float v, char *b, int len);
const zb_pedal_t *zbl_def(int p);
typedef struct { zb_ctx_t c; int pedal; } bqh_t;
#define BQ_HDR_FLOATS ((int)((sizeof(bqh_t) + 63) / 64 * 16))
static int bq_pedal(int type) { return (int)FXV[type][0] - 1; }
int fx_bq_fits(int p) { const zb_impl_t *m = zbl_impl(p); return m && m->size + BQ_HDR_FLOATS * sizeof(float) <= ARENA_FLOATS * sizeof(float); }
static void run_bq(slot_t *s, float *L, float *R, int n, const fxctx_t *fc) {
    int p = bq_pedal(s->type);
    const zb_impl_t *m = zbl_impl(p);
    if (!m || !s->mem || !fx_bq_fits(p)) return;
    bqh_t *h = (bqh_t *)s->mem;
    void *st = s->mem + BQ_HDR_FLOATS;
    const zb_pedal_t *d = zbl_def(p);
    if (!s->ist[15] || h->pedal != p) {
        memset(h, 0, sizeof *h);
        h->pedal = p; h->c.def = d; h->c.seed = 0x2545F491u + (uint32_t)p;
        for (int i = 0; i < d->nctl; i++) h->c.t[i] = h->c.s[i] = d->ctl[i].def;
        for (int j = 0; j < d->nfs; j++) h->c.fs[j] = d->fs[j].on;
        m->init(st, &h->c);
        s->ist[15] = 1;
    }
    const fxdef_t *fd = &FX[s->type];
    int k = 0;
    for (int i = 0; i < d->nctl && k < fd->np && k < 9; i++, k++) {
        float t = d->ctl[i].kind >= CK_SW ? (fd->p[k].max ? (float)s->raw[k] / fd->p[k].max : 0.0f) : s->sv[k];
        h->c.t[i] = h->c.s[i] = t;
    }
    for (int j = 0; j < d->nfs && k < fd->np; j++) { if (d->fs[j].tap) continue; h->c.fs[j] = s->raw[k] > 0; k++; }
    h->c.host_bpm = fc ? fc->bpm : 0.0f;
    for (int i0 = 0; i0 < n; i0 += 128) {   /* the pedals work in blocks of up to 256 */
        int m0 = n - i0 < 128 ? n - i0 : 128;
        m->run(st, &h->c, L + i0, R + i0, m0);
    }
    float tr = d->trim;
    for (int i = 0; i < n; i++) {
        float l = L[i] * tr, r = R[i] * tr;
        union { float f; uint32_t u; } ul = {l}, ur = {r};
        if ((ul.u & 0x7f800000u) == 0x7f800000u || (ur.u & 0x7f800000u) == 0x7f800000u) { l = r = 0; s->ist[15] = 0; }   /* never a NaN: restart it */
        L[i] = l; R[i] = r;
    }
}
#endif

static void run_delay(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    float bpm = bpm_of(s, c);
    float tL = time_ms(s, R_TIME, fl == D_SLAP ? 100.0f : 400.0f, bpm), tR = has(s, R_TIME2) ? time_ms(s, R_TIME2, tL, bpm) : tL;
    if (has(s, R_DIV) && !has(s, R_TIME)) {
        int mx = pmax(s, R_DIV), v = pr(s, R_DIV, 0);
        int i = mx <= 16 ? 3 + v * 2 : 3 + (int)(pn(s, R_DIV, 0.5f) * 13.0f);
        tL = tR = SYNC_BEATS[i > 18 ? 18 : i] * 60000.0f / bpm;
    }
    if (fl == D_SLAP && has(s, R_SYNC) && pr(s, R_SYNC, 0)) tL = tR = SYNC_BEATS[3 + 3 * pr(s, R_SYNC, 0)] * 60000.0f / bpm;
    float tmax = (DL_MAIN - 4096) * 1000.0f / SR;
    tL = clampf(tL, 1.0f, tmax); tR = clampf(tR, 1.0f, tmax);
    float fbmx = has(s, R_FB) && pmax(s, R_FB) > 100 ? 1.08f : 0.98f;
    float fb = pn(s, R_FB, 0.35f) * fbmx, fb2 = has(s, R_FB2) ? pn(s, R_FB2, 0.35f) * fbmx : fb;
    if (FX[s->type].name[0] == 'E' && NMS("Echo")) fb = pn(s, R_DECAY, 0.3f) * 0.95f, fb2 = fb;
    float mix = pn(s, R_MIX, 0.5f);
    if (has(s, R_BAL) && !has(s, R_MIX)) mix = pn(s, R_BAL, 0.5f);
    float dry = dry_gain(s);
    if (has(s, R_BAL) && !has(s, R_MIX)) dry *= 1.0f - 0.5f * mix;
    float lev = p_level(s);
    /* loop filter: HiDMP/Tone/Damp (high = bright), LoCut */
    float bright = has(s, R_HIDMP) ? pn(s, R_HIDMP, 0.8f) : has(s, R_TONE) ? pn(s, R_TONE, 0.7f) : 0.85f;
    if (fl == D_ANALOG) bright *= 0.55f;
    if (fl == D_TAPE) bright *= 0.65f;
    if (fl == D_LOFI) bright *= 0.5f;
    const float *vx = VOX(s);
    bright = clampf(bright * VV(vx, 0, 1.0f), 0.0f, 1.0f);
    float lpc = op_coef(hz_log(bright, 900.0f, 18000.0f));
    float hpc = op_coef(has(s, R_LOCUT) ? hz_log(pn(s, R_LOCUT, 0), 30.0f, 1200.0f) : (fl == D_TAPE || fl == D_ANALOG ? 90.0f : 30.0f));
    int pingpong = has(s, R_PP) ? pr(s, R_PP, 0) : (NMS("A-Pan DLY") || NMS("FLTR PPD"));
    float rate = rate_hz(s, R_RATE, fl == D_TAPE ? 0.6f : 0.8f, bpm);
    float depth = pn(s, R_DEPTH, fl == D_MOD ? 0.5f : 0.3f);
    float wow = has(s, R_WOW) ? pn(s, R_WOW, 0.3f) : 0.25f;
    float sat = fl == D_TAPE ? 1.2f + 3.0f * pn(s, R_GAIN, 0.3f) : fl == D_ANALOG ? 1.3f : 0.0f;
    if (vx[1] != 0.0f) sat = vx[1];
    wow *= VV(vx, 2, 1.0f);
    float semis = semis_of(s, R_PITCH, fl == D_PITCH ? 12.0f : 0.0f);
    if (NMS("Spiral") || NMS("Gyre")) semis = (pn(s, R_SWELL, 0.6f) - 0.5f) * 14.0f;
    float ratio = powf(2.0f, semis / 12.0f);
    float sense = pn(s, R_SENSE, 0.3f);
    int taps = fl == D_MULTITAP ? 4 : 1;
    int pat = pr(s, R_PATTERN, 1);
    float duck = fl == D_DYNA ? 1.0f : has(s, R_DEPTH2) && NMS("GridDly") ? pn(s, R_DEPTH2, 0) : 0.0f;
    float crush_bits = fl == D_LOFI ? 4.0f + 12.0f * (1.0f - pn(s, R_BITS, 0.4f)) : 0.0f;
    int crush_hold = fl == D_LOFI ? 1 + (int)(pn(s, R_SRATE, 0.3f) * 14.0f) : 1;
    float crush_q = powf(2.0f, crush_bits);   /* 2.5: once per block, not per sample */
    float swell_ms = 30.0f + 1500.0f * pn(s, R_SWELL, 0.5f);
    float a_sm = 1.0f - expf(-1.0f / (0.12f * SR));   /* time smoothing: ~120 ms glide, tape-like */
    float trem_rate = rate_hz(s, R_RATE, 4.0f, bpm), trem_depth = pn(s, R_DEPTH, 0.7f);
    float freq_n = has(s, R_FREQ) ? pn(s, R_FREQ, 0.5f) : 0.5f;
    float reso = 0.7f + 6.0f * pn(s, R_RESO, 0.6f);
    float att = ms_coef(5.0f), rel = ms_coef(300.0f);

    if (s->sm[0].v == 0) s->sm[0].v = tL * SR * 0.001f, s->sm[1].v = tR * SR * 0.001f;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i], xm = 0.5f * (xl + xr);
        float dL = sm_run(&s->sm[0], tL * SR * 0.001f, a_sm), dR = sm_run(&s->sm[1], tR * SR * 0.001f, a_sm);
        float mod = 0;
        if (fl == D_MOD || fl == D_ANALOG || fl == D_TAPE) {
            float l = lfo_run(&s->lfo[0], fl == D_TAPE ? 0.7f + rate * 0.2f : rate, W_SINE);
            float fl2 = fl == D_TAPE ? lfo_run(&s->lfo[2], 6.5f, W_SINE) * 0.15f + lfo_run(&s->lfo[3], 0.31f, W_SMOOTH) * wow : 0;
            float amt = fl == D_MOD ? depth * 0.006f * SR : fl == D_TAPE ? (0.0015f + 0.004f * wow) * SR : 0.0004f * SR;
            mod = (l + fl2) * amt;
        }
        /* read */
        float wl = 0, wr = 0;
        if (fl == D_REVERSE) {
            wl = rev_read(&s->dl[0], &s->st[0], dL);
            wr = rev_read(&s->dl[1], &s->st[1], dR);
        } else if (fl == D_PITCH) {
            float win = clampf(dL, 600.0f, 4000.0f);
            wl = dl_read(&s->dl[0], dL);
            wr = dl_read(&s->dl[1], dR);
            dl_push(&s->aux[0], wl); dl_push(&s->aux[1], wr);
            wl = psh_run(&s->psh[0], &s->aux[0], ratio, win * 0.5f);
            wr = psh_run(&s->psh[1], &s->aux[1], ratio, win * 0.5f);
        } else if (taps > 1) {
            static const float P[8][4] = {{1, .75f, .5f, .25f}, {1, .66f, .33f, .17f}, {1, .5f, .375f, .125f}, {1, .875f, .625f, .25f},
                                          {1, .8f, .4f, .2f}, {1, .6f, .3f, .1f}, {1, .5f, .25f, .125f}, {1, .9f, .7f, .35f}};
            const float *pt = P[pat & 7];
            for (int t = 0; t < 4; t++) { float g = 1.0f - t * 0.2f; wl += g * dl_read(&s->dl[0], dL * pt[t]); wr += g * dl_read(&s->dl[1], dR * pt[(t + 1) & 3]); }
            wl *= 0.45f; wr *= 0.45f;
        } else {
            wl = dl_read3(&s->dl[0], dL + mod);
            wr = dl_read3(&s->dl[1], dR + (fl == D_MOD ? -mod : mod));
        }
        /* colour in the loop */
        wl = op_lp(&s->op[0], wl, lpc); wr = op_lp(&s->op[1], wr, lpc);
        wl = op_hp(&s->op[2], wl, hpc); wr = op_hp(&s->op[3], wr, hpc);
        if (sat > 0) { wl = softclip(wl * sat) / sat * 1.05f; wr = softclip(wr * sat) / sat * 1.05f; }
        if (crush_bits > 0) {
            float q = crush_q;
            if (++s->ist[0] >= crush_hold) { s->ist[0] = 0; s->st[2] = ffloor(wl * q) / q; s->st[3] = ffloor(wr * q) / q; }
            wl = s->st[2]; wr = s->st[3];
        }
        if (fl == D_FILTER) {
            float l = lfo_run(&s->lfo[1], rate, W_SINE) * 0.5f + 0.5f;
            float f = hz_log(freq_n * (1.0f - depth) + l * depth, 200.0f, 5000.0f);
            wl = svf_run(&s->svf[0], wl, f, reso, 1) * 1.8f / reso;
            wr = svf_run(&s->svf[1], wr, f, reso, 1) * 1.8f / reso;
        }
        if (fl == D_PHASE) {
            float l = lfo_run(&s->lfo[1], rate * 0.3f, W_TRI) * 0.5f + 0.5f;
            bqc_t ap = {0}; bq_design(&ap, BQ_AP, hz_log(l, 300.0f, 3000.0f), 0.7f, 0);
            for (int k = 0; k < 4; k++) { wl = bq_run(&ap, &s->bs[k][0], wl); wr = bq_run(&ap, &s->bs[k][1], wr); }
        }
        /* write with feedback */
        float inl = xl, inr = xr;
        if (fl == D_SWELL) {
            float e = env_run(&s->env[0], xm, att, ms_coef(80.0f));
            if (e > 0.02f && s->st[4] < 0.005f) s->st[5] = 0;          /* a new note: restart the swell */
            s->st[4] = e;
            s->st[5] = fminf(1.0f, s->st[5] + 1000.0f / (swell_ms * SR));
            float g = s->st[5] * s->st[5];
            inl *= g; inr *= g;
            xl *= g; xr *= g;
        }
        if (fl == D_TRIG) {
            float e = env_run(&s->env[0], xm, att, rel);
            float th = 0.01f + 0.3f * pn(s, R_THRESH, 0.5f);
            float hold = e > th ? 0.0f : 1.0f;     /* below threshold: the loop holds */
            inl *= 1.0f - hold; inr *= 1.0f - hold;
            float fbh = hold > 0 ? 0.995f : fb;
            if (pingpong) { dl_push(&s->dl[0], inl + wr * fbh); dl_push(&s->dl[1], inr + wl * fbh); }
            else { dl_push(&s->dl[0], inl + wl * fbh); dl_push(&s->dl[1], inr + wr * fbh); }
        } else if (pingpong) {
            dl_push(&s->dl[0], xm + wr * fb2);
            dl_push(&s->dl[1], wl * fb);
        } else {
            dl_push(&s->dl[0], inl + wl * fb);
            dl_push(&s->dl[1], inr + wr * fb2);
        }
        /* wet post-processing */
        float g = 1.0f;
        if (duck > 0 || fl == D_DYNA) {
            float e = env_run(&s->env[1], xm, att, ms_coef(200.0f));
            g = 1.0f / (1.0f + e * (fl == D_DYNA ? 4.0f + 40.0f * (1.0f - sense) : 30.0f * duck));
        }
        if (fl == D_TREM) g *= 1.0f - trem_depth * (0.5f + 0.5f * lfo_run(&s->lfo[2], trem_rate, W_SINE));
        if (NMS("A-Pan DLY")) {
            float p = lfo_run(&s->lfo[2], rate, W_SINE) * depth;
            float wm = 0.5f * (wl + wr);
            wl = wm * (1.0f - p); wr = wm * (1.0f + p);
        }
        float vl = has(s, R_LEVA) ? pn(s, R_LEVA, 1) : 1, vr = has(s, R_LEVB) ? pn(s, R_LEVB, 1) : 1;
        L[i] = (xl * dry + wl * mix * g * vl) * lev;
        R[i] = (xr * dry + wr * mix * g * vr) * lev;
    }
}

/* ================================================================== REVERB (8-line FDN) */
static const int FDN_LEN[8] = {1427, 1637, 1871, 2053, 2311, 2549, 2767, 3011};
static const int DIF_LEN[4] = {142, 107, 379, 277};

static void run_reverb(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    if (fl == V_ALGO) {   /* 4.0: RV-7K picks its algorithm with a knob */
        static const int ALG[9] = {V_EARLY, V_ROOM, V_HALL, V_BIG, V_PLATE, V_SPRING, V_EARLY, V_EARLY, V_REVERSE};
        int a = pr(s, R_ALGO, 2) % 9;
        if (a != s->ist[13] + 0 && s->ist[12]) { /* switching: the lines keep running, no reset needed */ }
        s->ist[12] = 1; s->ist[13] = a;
        fl = ALG[a];
    }
    const char *nm = FX[s->type].name;
    float bpm = bpm_of(s, c);
    float size = 1.0f, rtmul = 1.0f, diff = 0.62f, modamt = 4.0f, brightmul = 1.0f, er = 0.0f;
    switch (fl) {
    case V_ROOM: size = 0.45f; rtmul = 0.6f; diff = 0.55f; er = 0.5f; break;
    case V_HALL: size = 1.0f; rtmul = 1.6f; break;
    case V_PLATE: size = 0.7f; rtmul = 1.4f; diff = 0.72f; brightmul = 1.2f; break;
    case V_SPRING: size = 0.5f; rtmul = 1.6f; diff = 0.7f; break;
    case V_BIG: size = 1.5f; rtmul = 2.6f; modamt = 8.0f; break;
    case V_EARLY: size = 0.5f; rtmul = 0.25f; er = 1.0f; break;
    case V_GATE: size = 0.8f; rtmul = 1.5f; break;
    case V_REVERSE: size = 1.0f; rtmul = 1.5f; break;
    case V_SHIMMER: size = 1.3f; rtmul = 2.5f; modamt = 10.0f; break;
    case V_MOD: size = 1.0f; rtmul = 1.5f; modamt = 24.0f; break;
    case V_LOFI: size = 0.9f; rtmul = 1.5f; brightmul = 0.5f; break;
    case V_DYNA: size = 1.0f; rtmul = 1.8f; break;
    case V_FREEZE: size = 1.4f; rtmul = 3.0f; break;
    }
    const float *vx = VOX(s);
    size = VV(vx, 0, size); rtmul = VV(vx, 1, rtmul); diff = VV(vx, 2, diff); modamt = VV(vx, 3, modamt);
    brightmul = VV(vx, 4, brightmul); if (vx[5] != 0.0f) er = vx[5] - 1.0f;
    if (has(s, R_SIZE)) size *= 0.5f + pn(s, R_SIZE, 0.5f);
    if (NM("Galactic")) size *= 1.0f + pn(s, R_SIZE, 1.0f) * 0.5f, rtmul *= 2.0f;
    if (NM("Arena") || NM("SpaceHole")) size *= 1.2f;
    size = clampf(size, 0.25f, 2.6f);
    /* decay -> RT60 seconds */
    float dn = has(s, R_DECAY) ? pn(s, R_DECAY, 0.5f) : 0.5f;
    if (has(s, R_FB) && fl == V_BIG) dn = 0.5f * (dn + pn(s, R_FB, 0.5f));
    float rt = 0.15f * powf(60.0f, dn) * rtmul;
    if (has(s, R_DECAY) && pmax(s, R_DECAY) <= 30) rt = (0.3f + 0.25f * pr(s, R_DECAY, 10)) * (rtmul < 1.0f ? rtmul : 1.0f + (rtmul - 1.0f) * 0.4f);
    int freeze = fl == V_FREEZE && has(s, R_MODE) && pr(s, R_MODE, 0) > 0;
    if (freeze) rt = 1000.0f;
    float bright = has(s, R_HIDMP) ? pn(s, R_HIDMP, 0.7f) : has(s, R_TONE) ? pn(s, R_TONE, 0.6f) : 0.6f;
    if (has(s, R_HIGH)) bright = pn(s, R_HIGH, 0.5f);
    bright = clampf(bright * brightmul, 0, 1);
    float lo = has(s, R_LODMP) ? pn(s, R_LODMP, 0.8f) : has(s, R_LOW) ? pn(s, R_LOW, 0.5f) : 0.8f;
    float lpc = op_coef(hz_log(bright, 1200.0f, 16000.0f));
    float hpc = op_coef(hz_log(1.0f - lo, 20.0f, 600.0f));
    float mix = pn(s, R_MIX, 0.4f), dry = dry_gain(s), lev = p_level(s);
    if (!has(s, R_MIX) && has(s, R_LEVEL) && pmax(s, R_LEVEL) <= 100) mix = pn(s, R_LEVEL, 0.5f), lev = 1.0f;   /* ReverseRv/GateRev: Level is the reverb level */
    if (NM("HolyFLERB")) mix = pn(s, R_DECAY, 0.5f), rt = 3.0f;
    float pre = clampf(pred_ms(s, fl == V_HALL || fl == V_BIG ? 30.0f : 10.0f) * SR * 0.001f, 1.0f, DL_AUX - 2.0f);
    float rate = rate_hz(s, R_RATE, 0.5f, bpm), depth = pn(s, R_DEPTH, 0.4f);
    if (fl == V_MOD) modamt *= 0.3f + depth;
    float gl[8];
    int len[8];
    for (int k = 0; k < 8; k++) {
        len[k] = (int)(FDN_LEN[k] * size);
        if (len[k] > (int)DL_FDN - 64) len[k] = DL_FDN - 64;
        gl[k] = powf(10.0f, -3.0f * len[k] / (rt * SR));
        if (freeze) gl[k] = 1.0f;
    }
    float ratio = 2.0f, shimmer = fl == V_SHIMMER ? 0.25f + 0.35f * dn : 0.0f;
    if (NM("ParticleR")) shimmer *= 0.6f;
    if (vx[6] != 0.0f) shimmer = (vx[6] - 1.0f) * (0.6f + 0.4f * dn);
    ratio = VV(vx, 7, ratio);
    float duck_s = fl == V_DYNA ? pn(s, R_SENSE, 0.8f) : 0.0f;
    float gate_th = 0.02f, gate_hold = (0.05f + 0.5f * dn) * SR;
    float att = ms_coef(3.0f), rel = ms_coef(120.0f);
    float spring = fl == V_SPRING ? 0.7f : 0.0f;
    float inscale = freeze ? 0.0f : 0.5f;

    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i], xm = (xl + xr) * inscale;
        if (shimmer > 0) {
            dl_push(&s->aux[1], s->st[20]);
            xm += shimmer * psh_run(&s->psh[0], &s->aux[1], ratio, 2400.0f);
        }
        dl_push(&s->aux[0], xm);
        float in = dl_read(&s->aux[0], pre);
        /* early reflections from the pre-delay line */
        float erl = 0, err = 0;
        if (er > 0) {
            static const float T[6] = {0.0043f, 0.0071f, 0.0109f, 0.0157f, 0.0211f, 0.0283f};
            for (int k = 0; k < 6; k++) {
                float v = dl_read(&s->aux[0], pre + T[k] * size * SR) * (0.9f - 0.12f * k);
                if (k & 1) err += v; else erl += v;
            }
            erl *= er * 0.6f; err *= er * 0.6f;
        }
        /* diffusion (springs: a dispersive chain) */
        float d = in;
        for (int k = 0; k < 4; k++) {
            int l = (int)(DIF_LEN[k] * (0.6f + 0.4f * size));
            float z = dl_tap(&s->sh[k], (uint32_t)l);
            float g = spring > 0 ? 0.72f : diff;
            float v = d + g * z;
            dl_push(&s->sh[k], v);
            d = z - g * v;
        }
        if (spring > 0) {
            for (int k = 4; k < 8; k++) {
                float z = dl_tap(&s->sh[k], 17 + k * 3);
                float v = d + 0.6f * z;
                dl_push(&s->sh[k], v);
                d = z - 0.6f * v;
            }
        }
        /* FDN */
        float y[8], sum = 0;
        for (int k = 0; k < 8; k++) {
            float m = 0;
            if (k == 0 || k == 3 || k == 5) m = lfo_run(&s->lfo[k == 0 ? 0 : k == 3 ? 1 : 2], (0.3f + 0.2f * k) * (fl == V_MOD ? rate : 0.6f), W_SINE) * modamt;
            float v = m != 0 ? dl_read(&s->fdn[k], (float)len[k] + m) : dl_tap(&s->fdn[k], (uint32_t)len[k]);
            v = op_lp(&s->op[k], v, lpc);
            y[k] = v * gl[k];
            sum += y[k];
        }
        sum *= 0.25f;
        float lo_s = 0;
        for (int k = 0; k < 8; k++) {
            float v = y[k] - sum + ((k & 1) ? -d : d) * 0.35f;
            dl_push(&s->fdn[k], v);
        }
        float wl = (y[0] - y[1] + y[2] - y[3] + y[4] * 0.7f) * 0.6f + erl;
        float wr = (y[4] - y[5] + y[6] - y[7] + y[1] * 0.7f) * 0.6f + err;
        /* low damping on the output */
        lo_s = op_lp(&s->op[10], wl, hpc); wl -= lo_s;
        lo_s = op_lp(&s->op[11], wr, hpc); wr -= lo_s;
        s->st[20] = 0.5f * (wl + wr);
        if (fl == V_REVERSE) {
            dl_push(&s->dl[0], wl); dl_push(&s->dl[1], wr);
            float seg = (0.4f + 1.2f * dn) * SR;
            wl = rev_read(&s->dl[0], &s->st[0], seg) * 0.9f;
            wr = rev_read(&s->dl[1], &s->st[1], seg) * 0.9f;
        }
        if (fl == V_GATE) {
            float e = env_run(&s->env[0], 0.5f * (xl + xr), att, rel);
            if (e > gate_th) s->st[2] = gate_hold;
            float target = s->st[2] > 0 ? 1.0f : 0.0f;
            s->st[2] -= 1.0f;
            s->st[3] += (target - s->st[3]) * 0.004f;
            wl *= s->st[3]; wr *= s->st[3];
        }
        if (fl == V_DYNA) {
            float e = env_run(&s->env[1], 0.5f * (xl + xr), att, ms_coef(300.0f));
            float g = 1.0f / (1.0f + e * 30.0f * duck_s);
            wl *= g; wr *= g;
        }
        if (NM("TremoloRv")) {
            float t = 1.0f - pn(s, R_DEPTH, 0.8f) * (0.5f + 0.5f * lfo_run(&s->lfo[3], rate * 2.0f, W_SINE));
            wl *= t; wr *= t;
        }
        if (fl == V_LOFI) {
            if (++s->ist[0] >= 4) { s->ist[0] = 0; s->st[4] = ffloor(wl * 64) / 64; s->st[5] = ffloor(wr * 64) / 64; }
            wl = s->st[4]; wr = s->st[5];
        }
        if (NM("HolyFLERB")) {
            float m = (lfo_run(&s->lfo[3], 0.25f, W_TRI) * 0.5f + 0.5f) * 0.004f * SR + 40.0f;
            dl_push(&s->sh[4], wl + s->st[6] * 0.6f); dl_push(&s->sh[5], wr);
            s->st[6] = dl_read(&s->sh[4], m);
            wl = 0.5f * (wl + s->st[6]); wr = 0.5f * (wr + dl_read(&s->sh[5], m));
        }
        if (s->ri[R_WIDTH] >= 0) { float w = rv(s, R_WIDTH, 1.0f), md = 0.5f * (wl + wr), sd = 0.5f * (wl - wr) * w; wl = md + sd; wr = md - sd; }   /* 4.0 */
        L[i] = (xl * dry + wl * mix * 1.3f) * lev;
        R[i] = (xr * dry + wr * mix * 1.3f) * lev;
    }
}

/* ================================================================== CHORUS / FLANGER / VIBRATO / ROTARY */
static void run_chorus(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float bpm = bpm_of(s, c);
    float rate = rate_hz(s, R_RATE, 0.8f, bpm), depth = pn(s, R_DEPTH, 0.5f);
    float mix = has(s, R_MIX) ? pn(s, R_MIX, 0.5f) : bal_wet(s, 0.5f);
    float lev = p_level(s), dryg = dry_gain(s);
    float base = 0, amt = 0, fb = 0;
    int voices = 1;
    switch (fl) {
    case C_CHORUS: base = 0.012f; amt = 0.006f; break;
    case C_ENSEMBLE: base = 0.015f; amt = 0.005f; voices = 3; break;
    case C_FLANGER: base = 0.0008f; amt = 0.004f; break;
    case C_VIBRATO: base = 0.004f; amt = 0.004f; mix = bal_wet(s, 1.0f); dryg = 1.0f - mix; break;
    case C_ROTARY: base = 0.002f; amt = 0.0012f; break;
    }
    {
        const float *vx = VOX(s);
        base = vx[0] != 0.0f ? vx[0] * 0.001f : base; amt = vx[1] != 0.0f ? vx[1] * 0.001f : amt;
        if (vx[2] != 0.0f) voices = (int)vx[2];
        if (vx[3] != 0.0f) fb = vx[3] - 1.0f;
    }
    if (has(s, R_PRED)) base += pred_ms(s, 0) * 0.001f * (fl == C_FLANGER ? 0.25f : 1.0f);
    if (fl == C_FLANGER) {
        int mx = pmax(s, R_RESO);
        fb = has(s, R_RESO) ? (mx >= 20 ? ((float)pr(s, R_RESO, 10) - mx * 0.5f) / (mx * 0.5f) * 0.9f : pn(s, R_RESO, 0.5f) * 0.9f) : 0.6f;
        if (NM("BF FLG 2")) base += pn(s, R_DEPTH2, 0.5f) * 0.003f;
    }
    if (fl == C_ROTARY) {
        int fast = pr(s, R_MODE, 0);
        float target = fast ? 6.7f : 0.8f;
        rate = s->st[10] = s->st[10] + (target - s->st[10]) * 0.004f * n / 128.0f;
        if (rate < 0.1f) rate = s->st[10] = target;
        mix = bal_wet(s, 0.5f); depth = 1.0f;
    }
    float tone = has(s, R_TONE) ? pn(s, R_TONE, 0.7f) : 0.8f;
    float lpc = op_coef(hz_log(tone, 1500.0f, 16000.0f));
    float locut = op_coef(has(s, R_LOCUT) ? hz_log(pn(s, R_LOCUT, 0), 20.0f, 800.0f) : 20.0f);
    float att = ms_coef(4.0f), rel = ms_coef(250.0f);
    int dyn = NM("DynaFLNGR"), bend = NM("BendCho");
    float sense = pn(s, R_SENSE, 0.5f);
    float drive = fl == C_ROTARY ? 1.0f + 6.0f * pn(s, R_GAIN, 0.2f) : 1.0f;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i];
        float inl = xl, inr = xr;
        if (drive > 1.0f) { inl = softclip(inl * drive) / softclip(drive); inr = softclip(inr * drive) / softclip(drive); }
        float wl = 0, wr = 0;
        float envm = 0;
        if (dyn || bend) envm = env_run(&s->env[0], 0.5f * (xl + xr), att, rel) * (2.0f + 10.0f * sense);
        for (int v = 0; v < voices; v++) {
            float ph = v / 3.0f;
            float l1 = lfo_run(&s->lfo[v], rate * (1.0f + 0.07f * v), W_SINE);
            if (v == 0 && voices == 1) { s->lfo[1].ph = s->lfo[0].ph + 0.25f; if (s->lfo[1].ph >= 1) s->lfo[1].ph -= 1; }
            float q2 = voices == 1 ? s->lfo[1].ph : s->lfo[v].ph + 0.5f + ph;   /* 2.5: sin2pi, no libm call per sample */
            q2 -= ffloor(q2);
            float l2 = sin2pi(q2);
            float m1 = l1, m2 = l2;
            if (dyn) m1 = m2 = clampf(envm, 0, 1) * 2.0f - 1.0f;
            if (bend) m1 = m2 = clampf(1.0f - envm, 0, 1) * 2.0f - 1.0f;
            float d1 = (base + amt * depth * (0.5f + 0.5f * m1)) * SR, d2 = (base + amt * depth * (0.5f + 0.5f * m2)) * SR;
            if (fl == C_ROTARY) d2 = (base + amt * (0.5f - 0.5f * m1)) * SR;
            wl += dl_read3(&s->sh[0], d1 + 2.0f);
            wr += dl_read3(&s->sh[1], d2 + 2.0f);
            if (fl == C_ROTARY) {   /* amplitude modulation of the horn */
                wl *= 1.0f - 0.35f * (0.5f + 0.5f * m1);
                wr *= 1.0f - 0.35f * (0.5f - 0.5f * m1);
            }
        }
        wl /= voices; wr /= voices;
        dl_push(&s->sh[0], inl + wl * fb);
        dl_push(&s->sh[1], inr + wr * fb);
        wl = op_lp(&s->op[0], wl, lpc); wr = op_lp(&s->op[1], wr, lpc);
        wl = op_hp(&s->op[2], wl, locut); wr = op_hp(&s->op[3], wr, locut);
        if (fl == C_FLANGER || fl == C_ROTARY) { L[i] = (xl * (1.0f - 0.5f * mix) * dryg + wl * mix) * lev; R[i] = (xr * (1.0f - 0.5f * mix) * dryg + wr * mix) * lev; }
        else { L[i] = (xl * dryg + wl * mix) * lev; R[i] = (xr * dryg + wr * mix) * lev; }
    }
}

/* ================================================================== PHASER */
static void run_phaser(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float bpm = bpm_of(s, c);
    float rate = rate_hz(s, R_RATE, 0.5f, bpm), rate2 = rate_hz(s, R_RATE2, rate * 0.37f, bpm);
    float depth = pn(s, R_DEPTH, 0.9f), reso = pn(s, R_RESO, 0.3f) * 0.85f, lev = p_level(s);
    int stages = 4;
    if (has(s, R_MODE)) { int m = pr(s, R_MODE, 0); stages = pmax(s, R_MODE) >= 3 ? 4 + 2 * m : (m ? 8 : 4); }
    if (NM("StonePha")) reso = pr(s, R_MODE, 0) ? 0.5f : 0.0f, stages = 4;
    if (NM("MojoRolle")) stages = 4 + 2 * pr(s, R_MODE, 0), reso = 0.4f * pn(s, R_SWELL, 0.7f);
    if (fl == P_VIBE) stages = 4;
    int vibe_vib = fl == P_VIBE && pr(s, R_MODE, 1) == 0;
    if (stages > 10) stages = 10;
    int dir = pr(s, R_DIR, 0);
    float depth2 = pn(s, R_DEPTH2, 0.6f), reso2 = fl == P_DUO ? pn(s, R_RESO2, 0.3f) * 0.85f : reso;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i];
        float l1 = lfo_run(&s->lfo[0], rate, fl == P_VIBE ? W_SINE : W_TRI) * 0.5f + 0.5f;
        if (NM("WarpPhase")) { l1 = dir ? 1.0f - s->lfo[0].ph : s->lfo[0].ph; }
        float l2 = fl == P_DUO ? lfo_run(&s->lfo[1], rate2, W_TRI) * 0.5f + 0.5f : l1;
        float f1 = hz_log(0.05f + l1 * depth * 0.95f, 120.0f, 4000.0f), f2 = hz_log(0.05f + l2 * depth2 * 0.95f, 120.0f, 4000.0f);
        /* one-pole allpass stages: coefficient from the sweep frequency */
        float t1 = tan_small((float)M_PI * f1 * INV_SR), a1 = (t1 - 1.0f) / (t1 + 1.0f);   /* f <= 4 kHz: x <= 0.29 */
        float t2 = tan_small((float)M_PI * f2 * INV_SR), a2 = (t2 - 1.0f) / (t2 + 1.0f);
        float yl = xl + s->st[0] * reso, yr = xr + s->st[1] * reso2;
        for (int k = 0; k < stages; k++) {
            float a = (fl == P_VIBE) ? a1 * (0.7f + 0.1f * k) : a1;
            float z = s->st[4 + k];
            float o = a * yl + z;
            s->st[4 + k] = yl - a * o;
            yl = o;
            float b = (fl == P_DUO) ? a2 : a;
            float z2 = s->st[16 + k];
            float o2 = b * yr + z2;
            s->st[16 + k] = yr - b * o2;
            yr = o2;
        }
        s->st[0] = yl; s->st[1] = yr;
        if (vibe_vib) { L[i] = yl * lev; R[i] = yr * lev; }
        else { L[i] = 0.5f * (xl + yl) * lev * 1.3f; R[i] = 0.5f * (xr + yr) * lev * 1.3f; }
        if (fl == P_VIBE) { float am = 1.0f - 0.15f * l1; L[i] *= am; R[i] *= am; }
    }
}

/* ================================================================== TREMOLO / PAN / SLICER */
static void run_trem(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float bpm = bpm_of(s, c);
    float rate = rate_hz(s, R_RATE, 4.0f, bpm), rate2 = rate_hz(s, R_RATE2, rate, bpm);
    float depth = pn(s, R_DEPTH, 0.8f), depth2 = pn(s, R_DEPTH2, depth), lev = p_level(s);
    int wv = pr(s, R_WAVE, 0), wmx = pmax(s, R_WAVE);
    int wave = wmx >= 29 ? (wv / 10 == 0 ? W_SAWUP : wv / 10 == 1 ? W_TRI : W_SQUARE) : W_SINE;
    float shape = wmx >= 29 ? (wv % 10) / 9.0f : 0.5f;   /* the pedal's wave knob: shape family x 10 steps */
    if (NM("Breather") || NM("EuGate") || fl == T_SLICER) {
        float div = 0.25f;
        if (has(s, R_DIV)) { int d = pr(s, R_DIV, 2); static const float D[5] = {1.0f, 0.5f, 0.25f, 0.125f, 0.0625f}; div = D[d > 4 ? 4 : d]; }
        rate = bpm / 60.0f / (div * 4.0f);
        if (fl == T_SLICER && has(s, R_RATE)) rate = rate_hz(s, R_RATE, 4.0f, bpm);
    }
    float width = pn(s, R_WIDTH, 1.0f);
    float att = ms_coef(3.0f), rel = ms_coef(150.0f);
    float th = 0.003f + 0.2f * pn(s, R_THRESH, 0.2f);
    int pat = pr(s, R_PATTERN, 0);
    uint16_t bits = (uint16_t)(0xB6D5u ^ (pat * 0x2F1Bu) ^ (pat << 3));
    if (NM("EuGate")) {
        int k = pr(s, R_PATTERN, 4), steps = 16;
        bits = 0;
        for (int i = 0; i < steps; i++) if (((i * k) % steps) < k) bits |= 1u << i;   /* Bjorklund-equivalent spread */
    }
    float gap = pn(s, R_DEPTH2, 0.15f);
    int harm = VOX(s)[0] == 1.0f;   /* 2.3: harmonic tremolo -- lows and highs pulse against each other */
    float hcoef = op_coef(800.0f);
    /* 3.6.3: the gains glide (a 1.5 ms one-pole): square and saw edges, the pump's reset and knob jumps no longer click */
    const float gk = 1.0f - expf(-1.0f / (0.0015f * SR));
    float *sg = &s->st[2];   /* st[2], st[3]: the gliding left / right (or low / high) gains; st[4]: primed */
    int prime = s->st[4] == 0.0f; s->st[4] = 1.0f;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i];
        float gl = 1, gr = 1;
        if (fl == T_PAN) {
            float p = lfo_run(&s->lfo[0], rate, W_SINE) * width * pn(s, R_DEPTH, 0.7f);
            float m = 0.5f * (xl + xr);
            xl = m * (1.0f - p) + xl * 0.0f; xr = m * (1.0f + p);
        } else if (fl == T_SLICER) {
            float ph = s->lfo[0].ph;
            lfo_run(&s->lfo[0], rate, W_SINE);
            int step = (int)(s->st[0]) & 15;
            if (ph + rate * INV_SR >= 1.0f) s->st[0] += 1.0f;
            int open = (bits >> step) & 1;
            float frac = ph;
            float target = open && frac < 1.0f - gap ? 1.0f : 0.0f;
            float e = env_run(&s->env[0], 0.5f * (xl + xr), att, rel);
            if (e < th && NM("Slicer")) target = 1.0f;   /* below the threshold the slicer lets go */
            s->st[1] += (target - s->st[1]) * 0.02f;
            gl = gr = s->st[1];
        } else {
            float l = lfo_run(&s->lfo[0], rate, wave);
            if (wave == W_SQUARE) l = softclip(l * (1.0f + 6.0f * shape));
            else if (wave == W_SAWUP) l = l * (0.4f + shape);
            float g1 = 1.0f - depth * (0.5f + 0.5f * l);
            float g2 = g1;
            if (NM("DuoTrem")) {
                float l2 = lfo_run(&s->lfo[1], rate2, wave);
                g2 = 1.0f - depth2 * (0.5f + 0.5f * l2);
                if (pr(s, R_LINK, 0) == 2) { gl = g1; gr = g2; } else gl = gr = sqrtf(g1 * g2);
            } else gl = gr = g1;
            if (harm) {
                float g3 = 1.0f - depth * (0.5f - 0.5f * l);
                if (prime) { sg[0] = g1; sg[1] = g3; prime = 0; }
                sg[0] += gk * (g1 - sg[0]); sg[1] += gk * (g3 - sg[1]);
                float lo_l = op_lp(&s->op[0], xl, hcoef), lo_r = op_lp(&s->op[1], xr, hcoef);
                /* 3.6.3: no fixed +1.2 dB any more (it clipped hot inputs): the two bands, each at most unity, sum to at
                 * most the input, so the output never goes over it */
                L[i] = (lo_l * sg[0] + (xl - lo_l) * sg[1]) * lev;
                R[i] = (lo_r * sg[0] + (xr - lo_r) * sg[1]) * lev;
                continue;
            }
            if (NM("Breather")) {   /* a pump: duck at each division, recover along the curve */
                float ph = s->lfo[0].ph;
                float curve = 0.3f + 2.0f * pn(s, R_SWELL, 0.5f);
                gl = gr = 1.0f - depth * powf(1.0f - ph, curve);
            }
        }
        if (fl != T_SLICER && fl != T_PAN) {
            if (prime) { sg[0] = gl; sg[1] = gr; prime = 0; }
            sg[0] += gk * (gl - sg[0]); sg[1] += gk * (gr - sg[1]);
            gl = sg[0]; gr = sg[1];
        }
        L[i] = xl * gl * lev;
        R[i] = xr * gr * lev;
    }
}

/* ================================================================== PITCH */
static void run_pitch(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float lev = p_level(s);
    float semis = semis_of(s, R_PITCH, 12.0f) + (has(s, R_FINE) && fl != PT_DETUNE ? (pn(s, R_FINE, 0.5f) - 0.5f) : 0.0f);
    float wet = has(s, R_BAL) ? pn(s, R_BAL, 0.5f) : has(s, R_MIX) ? pn(s, R_MIX, 0.5f) : 0.5f;
    float dryg = has(s, R_BAL) ? 1.0f - wet : dry_gain(s);
    float r1 = 1, r2 = 1, g1 = 1, g2 = 0, win = 1800.0f;
    switch (fl) {
    case PT_SHIFT:
        if (NM("HPS")) {   /* intelligent harmony: the scale knob picks the interval */
            static const float HI[10] = {-12, -5, -3, 3, 4, 5, 7, 9, 12, 16};
            semis = HI[pr(s, R_MODE, 6) % 10];
            wet = pn(s, R_MIX, 0.7f); dryg = 1.0f;
        }
        r1 = powf(2.0f, semis / 12.0f); break;
    case PT_OCTAVE:
        r1 = 0.5f; r2 = 0.25f; g1 = pn(s, R_MIX, 0.8f); g2 = has(s, R_PITCH2) ? pn(s, R_PITCH2, 0.2f) : 0.0f;
        wet = 1.0f; dryg = has(s, R_DRY) ? pn(s, R_DRY, 1) : 1.0f; win = 2600.0f;
        if (NM("Ba Octave")) g1 = pn(s, R_MIX, 0.8f), g2 = 0;
        break;
    case PT_DETUNE: {
        float cents = has(s, R_PITCH) ? (pr(s, R_PITCH, 35) - 25) * 1.0f : 10.0f;
        r1 = powf(2.0f, cents / 1200.0f); r2 = 1.0f / r1; g1 = g2 = 1.0f; win = 900.0f;
        wet = pn(s, R_MIX, 0.5f); dryg = 1.0f - 0.5f * wet;
        break;
    }
    case PT_PEDAL: {
        static const float CI[9] = {12, 24, -12, -24, 7, 5, -5, 0.15f, -0.15f};
        float target = CI[pr(s, R_TONE, 0) % 9];
        float bend = pn(s, R_PITCH, 0.0f);
        r1 = powf(2.0f, target * bend / 12.0f);
        wet = pr(s, R_MODE, 0) ? 1.0f : 0.5f; dryg = pr(s, R_MODE, 0) ? 0.0f : 1.0f;
        break;
    }
    case PT_SUB: {
        float det = pn(s, R_PITCH, 0.6f) * 0.3f;
        r1 = 0.5f * powf(2.0f, det / 12.0f); r2 = 0.5f * powf(2.0f, -det / 12.0f); g1 = g2 = 0.8f; win = 3000.0f;
        wet = pn(s, R_MIX, 0.5f); dryg = 1.0f - 0.4f * wet;
        break;
    }
    case PT_CLOUD:
        r1 = 2.0f; r2 = powf(2.0f, pn(s, R_PITCH, 1.0f) * 19.0f / 12.0f); g1 = 0.6f; g2 = 0.5f; win = 2400.0f;
        wet = pn(s, R_MIX, 0.5f); dryg = 1.0f - 0.3f * wet;
        break;
    }
    float tone = pn(s, R_TONE, 0.8f);
    if (fl == PT_PEDAL) tone = 0.9f;
    float lpc = op_coef(hz_log(tone, 1500.0f, 16000.0f));
    float regen = fl == PT_CLOUD ? pn(s, R_FB, 0.7f) * 0.8f : 0.0f;
    float pre = has(s, R_PRED) ? pred_ms(s, 0) * SR * 0.001f : 0.0f;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i], xm = 0.5f * (xl + xr);
        dl_push(&s->aux[0], (fl == PT_DETUNE ? xl : xm) + s->st[0] * regen);
        dl_push(&s->aux[1], fl == PT_DETUNE ? xr : xm);
        float a = psh_run(&s->psh[0], &s->aux[0], r1, win);
        float b = g2 > 0 ? psh_run(&s->psh[1], &s->aux[1], r2, win) : 0;
        if (fl == PT_CLOUD) {   /* grains smeared through a short delay */
            dl_push(&s->dl[0], a * g1 + b * g2);
            float cl = dl_read(&s->dl[0], 0.11f * SR), cr = dl_read(&s->dl[0], 0.17f * SR);
            s->st[0] = 0.5f * (cl + cr);
            float wl2 = op_lp(&s->op[0], cl, lpc), wr2 = op_lp(&s->op[1], cr, lpc);
            L[i] = (xl * dryg + wl2 * wet) * lev; R[i] = (xr * dryg + wr2 * wet) * lev;
            continue;
        }
        float wl, wr;
        if (fl == PT_DETUNE) { wl = a; wr = b; }
        else { wl = a * g1 + b * g2; wr = wl; }
        if (pre > 0) { dl_push(&s->sh[0], wl); dl_push(&s->sh[1], wr); wl = dl_read(&s->sh[0], pre); wr = dl_read(&s->sh[1], pre); }
        wl = op_lp(&s->op[0], wl, lpc); wr = op_lp(&s->op[1], wr, lpc);
        if (fl == PT_SUB) { wl = op_lp(&s->op[2], wl, 0.05f) * 1.6f; wr = op_lp(&s->op[3], wr, 0.05f) * 1.6f; }
        L[i] = (xl * dryg + wl * wet) * lev;
        R[i] = (xr * dryg + wr * wet) * lev;
    }
}

/* ================================================================== RING MOD */
static void run_ring(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    float f = hz_log(pn(s, R_FREQ, 0.5f), 30.0f, 3000.0f), lev = p_level(s);
    float wet = has(s, R_BAL) ? pn(s, R_BAL, 0.5f) : pn(s, R_MIX, 0.5f);
    float sweep = pn(s, R_DEPTH, 0.0f);
    float lpc = op_coef(hz_log(pn(s, R_TONE, 1.0f), 1500.0f, 18000.0f));
    for (int i = 0; i < n; i++) {
        float sw = sweep > 0 ? lfo_run(&s->lfo[1], 0.3f + 3.0f * sweep, W_SINE) * sweep : 0;
        float car = lfo_run(&s->lfo[0], f * (1.0f + 0.8f * sw), W_SINE);
        float xl = L[i], xr = R[i];
        float wl = op_lp(&s->op[0], xl * car, lpc), wr = op_lp(&s->op[1], xr * car, lpc);
        L[i] = (xl * (1.0f - wet) + wl * wet) * lev;
        R[i] = (xr * (1.0f - wet) + wr * wet) * lev;
    }
}

/* ================================================================== FILTERS (wahs, envelope, LFO, step, comb) */
static void run_filter(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float bpm = bpm_of(s, c);
    float lev = p_level(s);
    float reso = 1.0f + 9.0f * pn(s, R_RESO, 0.6f);
    float wet = has(s, R_BAL) ? pn(s, R_BAL, 1.0f) : has(s, R_MIX) ? pn(s, R_MIX, 1.0f) : 1.0f;
    float dry = has(s, R_DRY) && pmax(s, R_DRY) > 1 ? pn(s, R_DRY, 0.0f) : 1.0f - wet;
    float sense = pn(s, R_SENSE, 0.7f);
    float rate = rate_hz(s, R_RATE, 1.0f, bpm), depth = pn(s, R_DEPTH, 0.8f);
    int mode = 1;   /* band-pass wahs */
    if (has(s, R_MODE) && NM("M-Filter")) { int t = pr(s, R_MODE, 2); mode = t == 0 ? 2 : t == 1 ? 1 : 0; }
    if (NM("Z Tron") || NM("SlowFLTR") || NM("RndmFLTR") || NM("SeqFLTR")) mode = 0;
    if (NM("RndmFLTR")) { int t = pr(s, R_MODE, 2); mode = t == 0 ? 2 : t == 1 ? 1 : 0; }
    float lo = 250.0f, hi = 3200.0f;
    if (NM("Cry") || NM("Ba Cry")) { lo = 400.0f + 200.0f * pr(s, R_RANGE, 4); hi = lo * 4.0f; }
    float att = ms_coef(2.0f), rel = ms_coef(fl == FL_ENV ? 120.0f : 300.0f);
    int up = !has(s, R_MODE) || strcmp(nm, "A-Filter") || pr(s, R_MODE, 0) == 0;
    int pat = pr(s, R_PATTERN, 0), steps = has(s, R_STEP) ? 2 + pr(s, R_STEP, 6) : 8;
    float shape = pn(s, R_SHAPE, 1.0f);
    float slow_ms = 20.0f + 2000.0f * pn(s, R_TIME, 0.4f);
    float comb_hz = hz_log(pn(s, R_FREQ, 0.5f), 60.0f, 2000.0f);
    float comb_fb = clampf(pn(s, R_RESO, 0.6f) * 0.95f, 0, 0.97f);
    if (NM("Ring")) comb_hz = hz_log(1.0f - pn(s, R_TIME, 0.3f), 80.0f, 1500.0f), comb_fb = 0.6f + 0.38f * pn(s, R_SIZE, 0.4f), wet = 0.6f, dry = 0.6f;
    if (NM("Howl")) comb_hz = hz_log(pn(s, R_PITCH, 0.2f), 60.0f, 1200.0f), comb_fb = 0.92f, wet = pn(s, R_MIX, 0.5f), dry = 1.0f - wet;
    float comb_damp = op_coef(hz_log(pn(s, R_HIDMP, 0.6f), 1000.0f, 16000.0f));   /* 2.5: once per block */
    float howl_drive = 1.0f + 12.0f * pn(s, R_GAIN, 0.3f);
    float wah = pn(s, R_FREQ, 0.5f);
    if (NM("WAH100")) wah = pn(s, R_FREQ, 0.0f) * pn(s, R_DEPTH, 1.0f) + 0.1f * (1.0f - pn(s, R_DEPTH, 1.0f));
    float lfo_wave = has(s, R_WAVE) ? pr(s, R_WAVE, 3) : 0;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i], xm = 0.5f * (xl + xr);
        float pos = 0.5f;
        switch (fl) {
        case FL_ENV: {
            float e = sqrtf(env_run(&s->env[0], xm, att, rel)) * (0.4f + 1.6f * sense);
            pos = clampf(e, 0, 1);
            if (!up) pos = 1.0f - pos;
            if (NM("M-Filter")) pos = clampf(pn(s, R_FREQ, 0.5f) + e * 0.5f, 0, 1);
            break;
        }
        case FL_PEDAL: pos = wah; break;
        case FL_LFO: {
            int w = lfo_wave == 0 ? W_SINE : lfo_wave == 1 ? W_TRI : lfo_wave == 2 ? W_SQUARE : W_SAWUP;
            pos = 0.5f + 0.5f * depth * lfo_run(&s->lfo[0], rate, w);
            if (NM("Sweep")) pos = clampf(pn(s, R_FREQ, 0.5f) + 0.5f * depth * lfo_run(&s->lfo[0], rate, W_TRI), 0, 1);
            break;
        }
        case FL_RANDOM:
            pos = 0.5f + 0.5f * lfo_run(&s->lfo[0], rate, W_SH) * (has(s, R_RANGE) ? pn(s, R_RANGE, 0.5f) * 2.0f : 1.0f);
            s->st[0] += (clampf(pos, 0, 1) - s->st[0]) * 0.01f;
            pos = s->st[0];
            break;
        case FL_STEP: {
            float ph = s->lfo[0].ph;
            lfo_run(&s->lfo[0], rate * 2.0f, W_SAWUP);
            if (ph + rate * 2.0f * INV_SR >= 1.0f) s->ist[0] = (s->ist[0] + 1) % steps;
            uint32_t h = (uint32_t)(s->ist[0] * 2654435761u) ^ (uint32_t)(pat * 40503u);
            float target = ((h >> 8) & 255) / 255.0f * depth + (1.0f - depth) * 0.3f;
            float k = 0.0005f + 0.05f * (1.0f - shape);
            s->st[0] += (target - s->st[0]) * (shape >= 0.99f ? 1.0f : k);
            pos = s->st[0];
            break;
        }
        case FL_SLOW: {
            float e = env_run(&s->env[0], xm, att, ms_coef(50.0f));
            if (e > 0.03f && s->st[2] < 0.01f) s->st[1] = 0;
            s->st[2] = e;
            s->st[1] = fminf(1.0f, s->st[1] + 1000.0f / (slow_ms * SR));
            pos = powf(s->st[1], 0.5f + 2.0f * pn(s, R_SWELL, 0.5f));
            if (pr(s, R_DIR, 0)) pos = 1.0f - pos;
            break;
        }
        case FL_COMB: {
            float d = SR / comb_hz;
            float yl = dl_read(&s->sh[0], d), yr = dl_read(&s->sh[1], d * 1.01f);
            float inl = xl, inr = xr;
            if (NM("Howl")) { yl = softclip(yl * howl_drive) / howl_drive * 1.2f; yr = softclip(yr * howl_drive) / howl_drive * 1.2f; }
            yl = op_lp(&s->op[0], yl, comb_damp);
            yr = op_lp(&s->op[1], yr, comb_damp);
            dl_push(&s->sh[0], inl + yl * comb_fb);
            dl_push(&s->sh[1], inr + yr * comb_fb);
            L[i] = (xl * (1.0f - wet * 0.5f) + yl * wet) * lev;
            R[i] = (xr * (1.0f - wet * 0.5f) + yr * wet) * lev;
            continue;
        }
        }
        float f = hz_log(clampf(pos, 0, 1), lo, hi);
        if (mode == 0) f = hz_log(clampf(pos, 0, 1), 200.0f, 7000.0f);
        float yl = svf_run(&s->svf[0], xl, f, reso, mode), yr = svf_run(&s->svf[1], xr, f, reso, mode);
        if (mode == 1) { float g = (fl == FL_ENV ? 3.2f : 1.9f) / sqrtf(reso); yl = yl * g + s->svf[0].lp * 0.3f; yr = yr * g + s->svf[1].lp * 0.3f; }
        else if (reso > 3.0f) { float g = 1.6f / sqrtf(reso); yl *= g; yr *= g; }
        L[i] = (xl * dry + yl * wet) * lev;
        R[i] = (xr * dry + yr * wet) * lev;
    }
}

/* ================================================================== EQ / PREAMP / UTILITY */
static void run_eq(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    const fxdef_t *d = &FX[s->type];
    float lev = p_level(s);
    int nb = 0;
    {   /* redesign every block: cheap (a few biquads) */
        if (fl == E_GEQ) {
            for (int k = 0; k < d->np && nb < 10; k++)
                if (d->p[k].role == R_BAND) bq_design(&s->bc[nb++], BQ_PEAK, d->p[k].aux, 1.2f, ((float)s->raw[k] - d->p[k].max * 0.5f) / (d->p[k].max * 0.5f) * 12.0f);
        } else if (fl == E_PEQ) {
            if (NM("SyncEQ")) {
                bq_design(&s->bc[nb++], BQ_HP, hz_log(pn(s, R_LOCUT, 0), 20.0f, 800.0f), 0.7f, 0);
                bq_design(&s->bc[nb++], BQ_LS, 120.0f, 0.7f, p_db(s, R_BASS, 12));
                bq_design(&s->bc[nb++], BQ_PEAK, hz_log(pn(s, R_FREQ, 0.5f), 150.0f, 6000.0f), 0.9f, p_db(s, R_MID, 12));
                bq_design(&s->bc[nb++], BQ_HS, 4000.0f, 0.7f, p_db(s, R_TREB, 12));
                bq_design(&s->bc[nb++], BQ_LP, hz_log(pn(s, R_HICUT, 1), 1500.0f, 20000.0f), 0.7f, 0);
                lev = db2g(p_db(s, R_LEVEL, 12));
            } else {
                static const float Q[6] = {0.5f, 1.0f, 2.0f, 4.0f, 8.0f, 16.0f};
                int f1 = pr(s, R_FREQ, 8), f2 = pr(s, R_FREQ2, 15), m1 = pmax(s, R_FREQ), m2 = pmax(s, R_FREQ2);
                bq_design(&s->bc[nb++], BQ_PEAK, hz_log((float)f1 / m1, 20.0f, 20000.0f), Q[pr(s, R_Q, 1) % 6], p_db(s, R_GAIN1, 12));
                bq_design(&s->bc[nb++], BQ_PEAK, hz_log((float)f2 / m2, 20.0f, 20000.0f), Q[pr(s, R_Q2, 1) % 6], p_db(s, R_GAIN2, 12));
            }
        } else if (fl == E_EXCITER) {
            if (NM("Aco.Sim")) {
                float top = pn(s, R_TONE, 0.8f), body = pn(s, R_DEPTH2, 0.5f);
                bq_design(&s->bc[nb++], BQ_PEAK, 220.0f, 0.8f, 3.0f + 6.0f * body);
                bq_design(&s->bc[nb++], BQ_PEAK, 1600.0f, 0.7f, -6.0f);
                bq_design(&s->bc[nb++], BQ_HS, 5500.0f, 0.7f, -2.0f + 8.0f * top);
            }
        } else {
            /* preamps / tilt: bass, mid (freq), treble shelves */
            float bdb = p_db(s, R_BASS, 12), mdb = p_db(s, R_MID, 12), tdb = p_db(s, R_TREB, 12);
            float mf = has(s, R_FREQ) ? hz_log(pn(s, R_FREQ, 0.5f), 150.0f, 5000.0f) : 600.0f;
            if (NM("Spectrum") || NM("Scope") || NM("Tonic")) {
                float t = (pn(s, R_TONE, 0.5f) - 0.5f) * 12.0f;
                bdb = -t; tdb = t; mdb = 0;
                if (NM("Spectrum")) tdb += (pn(s, R_RANGE, 0.5f) - 0.5f) * 6.0f;
            }
            if (NM("DI5")) { tdb = (pr(s, R_TONE, 0) - 3) * 2.0f; }
            bq_design(&s->bc[nb++], BQ_LS, 110.0f, 0.7f, bdb);
            bq_design(&s->bc[nb++], BQ_PEAK, mf, 0.8f, mdb);
            bq_design(&s->bc[nb++], BQ_HS, 3500.0f, 0.7f, tdb);
            if (has(s, R_HICUT) && pr(s, R_HICUT, 0)) bq_design(&s->bc[nb++], BQ_LP, 5000.0f, 0.7f, 0);
        }
    }
    float gain = has(s, R_GAIN) ? 1.0f + 4.0f * pn(s, R_GAIN, 0.5f) : 1.0f;
    float blend = has(s, R_BLEND) ? pn(s, R_BLEND, 1.0f) : 1.0f;
    float exc_b = fl == E_EXCITER && NM("Exciter") ? pn(s, R_BASS, 0) : 0, exc_t = fl == E_EXCITER && NM("Exciter") ? pn(s, R_TREB, 0) : 0;
    float split_hi = 1, split_lo = 1, sc = 0;
    if (NM("Splitter")) { split_hi = pn(s, R_HIGH, 0.4f) * 2.0f; split_lo = pn(s, R_LOW, 0.3f) * 2.0f; sc = op_coef(hz_log(pn(s, R_FREQ, 0.2f), 80.0f, 4000.0f)); }
    if (NM("LineSel")) lev = (float)s->raw[0] / 100.0f * (float)s->raw[1] / 100.0f;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i], yl = xl, yr = xr;
        if (gain > 1.0f) { float k = 1.0f / sqrtf(gain); yl = softclip(yl * gain) * k; yr = softclip(yr * gain) * k; }
        for (int b = 0; b < nb; b++) { yl = bq_run(&s->bc[b], &s->bs[b][0], yl); yr = bq_run(&s->bc[b], &s->bs[b][1], yr); }
        if (exc_b > 0 || exc_t > 0) {
            float h = op_hp(&s->op[0], yl, 0.25f), hr = op_hp(&s->op[1], yr, 0.25f);
            float lo1 = op_lp(&s->op[2], yl, 0.01f), lo2 = op_lp(&s->op[3], yr, 0.01f);
            yl += exc_t * softclip(h * 4.0f) * 0.4f + exc_b * softclip(lo1 * 3.0f) * 0.6f;
            yr += exc_t * softclip(hr * 4.0f) * 0.4f + exc_b * softclip(lo2 * 3.0f) * 0.6f;
        }
        if (sc > 0) {
            float a = op_lp(&s->op[4], yl, sc), b = op_lp(&s->op[5], yr, sc);
            yl = a * split_lo + (yl - a) * split_hi; yr = b * split_lo + (yr - b) * split_hi;
        }
        L[i] = (yl * blend + xl * (1.0f - blend)) * lev;
        R[i] = (yr * blend + xr * (1.0f - blend)) * lev;
    }
}

/* ================================================================== DRIVE (stompboxes) */
static void run_drive(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float g = pn(s, R_GAIN, 0.5f), tone = has(s, R_TONE) ? pn(s, R_TONE, 0.5f) : 0.6f, lev = p_level(s);
    float maxdb = fl == DR_BOOST ? 26 : fl == DR_OD ? 38 : fl == DR_DIST ? 48 : fl == DR_FUZZ ? 56 : fl == DR_METAL ? 60 : 30;
    const float *vx = VOX(s);
    maxdb = VV(vx, 0, maxdb);
    float pre = db2g(g * maxdb);
    float bal = has(s, R_BAL) ? pn(s, R_BAL, 1.0f) : has(s, R_BLEND) ? pn(s, R_BLEND, 1.0f) : has(s, R_MIX) ? pn(s, R_MIX, 1.0f) : 1.0f;
    float hp_in = fl == DR_OD ? 600.0f : fl == DR_METAL ? 250.0f : fl == DR_FUZZ ? 60.0f : 90.0f;
    if (!strncmp(nm, "Ba", 2) || !strncmp(nm, "Bass", 4)) hp_in = 35.0f;   /* bass versions keep the lows */
    hp_in = VV(vx, 1, hp_in);
    float hpc = op_coef(hp_in), lpre = op_coef(VV(vx, 2, fl == DR_FUZZ ? 4000.0f : 7000.0f));
    /* tone: a tilt between a low-pass and a presence lift */
    float lpost = op_coef(hz_log(tone, 900.0f, 9000.0f));
    float asym = fl == DR_OD ? 0.25f : fl == DR_FUZZ ? 0.6f : 0.1f;
    float clean_lo = fl == DR_OD ? 1.0f : 0.0f;    /* screamer-style: the lows pass around the clipper */
    if (vx[3] != 0.0f) asym = vx[3] - 1.0f;
    if (vx[6] != 0.0f) clean_lo = vx[6] - 1.0f;
    int kind = (int)vx[7];
    /* 4.0: the remade pedals' extra knobs -- Style (clipper by voice[12+i]), Octave, Sub, Sustain / Punish, Gate,
     * filters, Thump, a crusher */
    if (has(s, R_STYLE) && vx[12 + pr(s, R_STYLE, 0)] != 0.0f) kind = (int)vx[12 + pr(s, R_STYLE, 0)];
    float oct = has(s, R_OCT) ? rv(s, R_OCT, 0.45f) : -1.0f, sub = rv(s, R_SUB, 0.0f), punish = rv(s, R_SAT, 0.0f);
    if (punish > 0.0f) pre *= db2g(punish * (NM("Beheader") ? 20.0f : 12.0f));
    float hpk = has(s, R_HPF) ? hpf_hz(s) : 0.0f, lpk = has(s, R_LPF) ? rv(s, R_LPF, 20000.0f) : 0.0f, thump = rv(s, R_BUMP, 0.0f);
    if (hpk > 0.0f) hpc = op_coef(hpk);
    if (lpk > 0.0f && lpk < 19500.0f) bq_design(&s->bc[12], BQ_LP, lpk, 0.707f, 0); else lpk = 0.0f;
    if (thump > 0.0f) bq_design(&s->bc[13], BQ_LS, 90.0f, 0.8f, thump * 9.0f);
    float gate = rv(s, R_THRESH, 0.0f);
    int bits = has(s, R_BITS) ? (int)rv(s, R_BITS, 16) : 0;
    float bq_ = bits && bits < 16 ? fast_exp2((float)bits - 1.0f) : 0.0f, rinc = has(s, R_SRATE) ? rv(s, R_SRATE, 44100.0f) / SR : 1.0f;
    float dgate[128], ggate[128];
    if (gate > 0.0f && n <= 128) { for (int i = 0; i < n; i++) dgate[i] = 0.5f * (L[i] + R[i]); gate_gain(s, dgate, ggate, n, gate, 56); }
    bqc_t *scoop = &s->bc[11];   /* 2.5: kept in the slot, so its design is cached */
    if (vx[4] != 0.0f) bq_design(scoop, BQ_PEAK, vx[4], 0.8f, vx[5]);
    else bq_design(scoop, BQ_PEAK, 750.0f, 0.7f, fl == DR_METAL ? -9.0f : fl == DR_FUZZ ? -4.0f * (1.0f - fabsf(tone - 0.5f) * 2.0f) : 0.0f);
    float out_comp = fl == DR_BOOST ? 1.0f / sqrtf(pre) : fl == DR_OD ? 0.38f : fl == DR_FOLD ? 0.4f : 0.22f;
    if (kind) out_comp = kind == 1 ? 1.0f / sqrtf(pre) : kind == 2 || kind == 12 || kind == 14 || kind == 16 || kind == 18 ? 0.38f : 0.22f;
    float trim = db2g(vx[8]);                                          /* 2.4: level match (dB) */
    if (vx[9] != 0.0f) bq_design(&s->bc[4], BQ_LP, vx[9], 0.7f, 0);   /* 2.4: top-end limit (Hz) */
    float dcc = op_coef(12.0f), ihp = op_coef(110.0f);
    int dirt = NM("DirtBox");
    if (dirt) {   /* Model 0..6 picks the clipper */
        int m = pr(s, R_MODE, 3);
        asym = 0.1f * m;
    }
    float bdb = p_db(s, R_BASS, 12), mdb = p_db(s, R_MID, 12), tdb = p_db(s, R_TREB, 12);
    int eq3 = has(s, R_BASS) || has(s, R_TREB);
    if (eq3) { bq_design(&s->bc[0], BQ_LS, 120.0f, 0.7f, bdb); bq_design(&s->bc[1], BQ_PEAK, 800.0f, 0.8f, mdb); bq_design(&s->bc[2], BQ_HS, 3500.0f, 0.7f, tdb); }
    for (int i = 0; i < n; i++) {
        float in[2] = {L[i], R[i]};
        for (int ch = 0; ch < 2; ch++) {
            float x = in[ch];
            float lowpart = op_lp(&s->op[8 + ch], x, 0.04f);
            float h = op_hp(&s->op[ch], x, hpc);
            h = op_lp(&s->op[2 + ch], h, lpre) * pre;
            float y;
            if (kind >= 19) y = clip_kind(kind, h, asym, s, ch, g);
            else if (kind) {   /* 2.3: the model's own clipper */
                switch (kind) {
                case 1: y = softclip(h * 0.6f) * 1.4f; break;
                case 2: y = diode(h, asym); break;
                case 3: y = hardclip(softclip(h * 1.5f) * 1.3f); break;
                case 4: y = hardclip(h + 0.3f * asym) - hardclip(0.3f * asym); y = softclip(y * 3.0f); break;
                case 5: y = hardclip(softclip(h) * 4.0f); y = softclip(y * 2.0f); break;
                case 6: y = softclip((fabsf(h) * 1.6f + h * 0.35f) * 2.0f) * 2.2f; break;           /* rectified: an octave up */
                case 7: { float th = 0.02f + 0.16f * g, tl = 0.05f + 0.40f * g;                    /* starved: sputters, more as gain rises */
                          y = h > th ? softclip((h - th) * 2.5f) : h < -tl ? softclip((h + tl) * 2.5f) : 0.0f; } break;
                case 9: y = softclip(h * 1.5f); y -= op_lp(&s->op[10 + ch], y, ihp); y = softclip(y * 6.0f); break;   /* two cascaded stages */
                case 10: y = h > 0 ? softclip(h * 1.3f) : softclip(h * 0.7f) * 1.25f; y = softclip(y * 2.0f); break; /* germanium, lopsided */
                case 11: y = hardclip(h * 0.8f); break;                                              /* op-amp into silicon diodes */
                /* 2.4 */
                case 12: { float t = softclip(h * 0.7f); y = (t + 0.12f * t * t) * 1.3f; } break;   /* tape: soft, compressed, a little 2nd */
                case 13: { float x2 = h * h; y = h / sqrtf(sqrtf(1.0f + x2 * x2)); } break;          /* silicon diodes to ground: sharp knee */
                case 14: { float u = h * 0.5f, x2 = u * u; y = u / sqrtf(sqrtf(1.0f + x2 * x2)) * 1.6f; } break;   /* LEDs: more headroom */
                case 15: y = h > 0 ? softclip(h * 1.4f) : softclip(h * 0.25f) * 0.3f; break;        /* half-wave rectifier */
                case 16: y = h / sqrtf(1.0f + 2.2f * h * h) * 1.4f; break;                          /* germanium diodes: soft, low knee */
                case 17: {                                                                            /* doom fuzz: two stages + octave */
                    float a = softclip(h * 1.5f); a -= op_lp(&s->op[10 + ch], a, ihp); a = softclip(a * 6.0f);
                    float o = softclip(fabsf(h) * 2.0f); o -= op_lp(&s->op[6 + ch], o, dcc);
                    y = a * 0.7f + softclip(o * 2.0f) * (oct >= 0.0f ? oct : 0.45f); } break;
                case 18: y = h > 0 ? softclip(h * 0.9f) : hardclip(softclip(h * 1.3f) * 1.1f) * 0.85f; break;   /* triode: soft top, hard cutoff */
                default: y = hardclip(softclip(h * 3.0f) * 3.0f); break;                           /* buzzsaw */
                }
                if (kind == 6 || kind == 7 || kind == 10 || kind == 12 || kind == 15 || kind == 18) y -= op_lp(&s->op[10 + ch], y, dcc);    /* lose the DC the clipper made */
            } else
            switch (fl) {
            case DR_BOOST: y = softclip(h * 0.6f) * 1.4f; break;
            case DR_OD: y = diode(h, asym); break;
            case DR_DIST: y = hardclip(softclip(h * 1.5f) * 1.3f); break;
            case DR_FUZZ: y = hardclip(h + 0.3f) - hardclip(0.3f); y = softclip(y * 3.0f); break;
            case DR_METAL: y = hardclip(softclip(h) * 4.0f); y = softclip(y * 2.0f); break;
            case DR_FOLD: y = fold(h * 0.5f + (pn(s, R_CLIP, 0.5f) - 0.5f)); break;
            default: y = softclip(h);
            }
            if (oct >= 0.0f && kind != 17) { float o = softclip(fabsf(h) * 1.5f); o -= op_lp(&s->op[6 + ch], o, dcc); y += softclip(o * 2.0f) * oct * 0.6f; }
            if (sub > 0.0f) {   /* 4.0: a flip-flop an octave down */
                float sg = h > 0.03f ? 1.0f : h < -0.03f ? -1.0f : s->st[24 + ch];
                if (sg > 0.0f && s->st[24 + ch] <= 0.0f) s->st[26 + ch] = s->st[26 + ch] > 0.0f ? -1.0f : 1.0f;
                s->st[24 + ch] = sg;
                float ev = env_run(&s->env[2 + ch], y, 0.01f, 0.0005f);
                y += op_lp(&s->op[12 + ch], s->st[26 + ch] * ev, 0.03f) * sub * 1.6f;
            }
            if (bq_ > 0.0f || rinc < 0.999f) {
                s->st[28 + ch] += rinc;
                if (s->st[28 + ch] >= 1.0f) { s->st[28 + ch] -= ffloor(s->st[28 + ch]); s->st[30 + ch] = bq_ > 0.0f ? ffloor(y * bq_ + 0.5f) / bq_ : y; }
                y = s->st[30 + ch];
            }
            y = bq_run(scoop, &s->bs[0][ch], y);
            float lp = op_lp(&s->op[4 + ch], y, lpost);
            y = lp + (y - lp) * (tone * 0.6f);
            if (vx[9] != 0.0f) y = bq_run(&s->bc[4], &s->bs[5][ch], y);   /* 2.4: the model's own top-end limit */
            y = y * out_comp * trim + lowpart * clean_lo * 0.6f;
            if (eq3) for (int b = 0; b < 3; b++) y = bq_run(&s->bc[b], &s->bs[1 + b][ch], y);
            if (lpk > 0.0f) y = bq_run(&s->bc[12], &s->bs[12][ch], y);
            if (thump > 0.0f) y = bq_run(&s->bc[13], &s->bs[13][ch], y);
            if (gate > 0.0f && n <= 128) y *= ggate[i];
            in[ch] = (y * bal + x * (1.0f - bal)) * lev;
        }
        L[i] = in[0]; R[i] = in[1];
    }
}

/* ================================================================== AMP (preamp + tone stack + power + cab) */
static void run_amp(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    float gain = pn(s, R_GAIN, 0.5f), lev = p_level(s);
    float tube = pn(s, R_TUBE, 0.3f);
    int bass_amp = fl == AM_BASS;
    float bdb, mdb, tdb, pdb, mf = 650.0f;
    if (bass_amp) {
        bdb = p_db(s, R_BASS, 12); mdb = p_db(s, R_MID, 12); tdb = p_db(s, R_TREB, 12);
        pdb = has(s, R_PRES) ? pn(s, R_PRES, 0.3f) * 8.0f : 0.0f;
        mf = has(s, R_MIDF) ? hz_log(pn(s, R_MIDF, 0.4f), 120.0f, 4000.0f) : 500.0f;
    } else {
        bdb = (pn(s, R_BASS, 0.5f) - 0.5f) * 20.0f; mdb = (pn(s, R_MID, 0.5f) - 0.5f) * 18.0f; tdb = (pn(s, R_TREB, 0.5f) - 0.5f) * 18.0f;
        pdb = (pn(s, R_PRES, 0.5f) - 0.5f) * 12.0f;
    }
    float maxdb = fl == AM_FENDER ? 34 : fl == AM_VOX ? 38 : fl == AM_BRIT ? 46 : fl == AM_HIGAIN ? 58 : 30;
    const float *vx = VOX(s);
    maxdb = VV(vx, 0, maxdb);
    float pre = db2g(gain * maxdb);
    float scoop = fl == AM_HIGAIN ? -4.0f : fl == AM_FENDER ? -3.0f : 0.0f;
    float midc = fl == AM_VOX ? 1100.0f : fl == AM_BRIT ? 700.0f : fl == AM_FENDER ? 450.0f : 650.0f;
    if (vx[1] != 0.0f) { midc = vx[1]; scoop = vx[2]; }
    float stage2 = vx[4];
    bq_design(&s->bc[10], BQ_HS, 2000.0f, 0.7f, vx[7]);   /* bright cap */
    if (!bass_amp) mf = midc;
    bq_design(&s->bc[0], BQ_HP, VV(vx, 5, bass_amp ? 30.0f : 75.0f), 0.7f, 0);
    bq_design(&s->bc[1], BQ_LS, bass_amp ? 80.0f : 120.0f, 0.7f, bdb);
    bq_design(&s->bc[2], BQ_PEAK, mf, 0.7f, mdb + scoop);
    bq_design(&s->bc[3], BQ_HS, bass_amp ? 2500.0f : 2800.0f, 0.7f, tdb);
    bq_design(&s->bc[4], BQ_HS, 5000.0f, 0.7f, pdb);
    /* cab: OUT 0..2 = combo / stack / 4x12, 3..4 = line (no cab) */
    int out = has(s, R_OUT) ? pr(s, R_OUT, 0) : s->line_out ? 3 : 0;
    int cab = out < 3;
    float cab_lp = VV(vx, 3, bass_amp ? 4200.0f : fl == AM_FENDER || fl == AM_VOX ? 5200.0f : 4600.0f);
    bq_design(&s->bc[5], BQ_PEAK, VV(vx, 6, bass_amp ? 90.0f : fl == AM_HIGAIN || fl == AM_BRIT ? 110.0f : 130.0f), 1.2f,
              has(s, R_ADEPTH) ? rv(s, R_ADEPTH, 0.5f) * 9.0f : 4.0f);   /* 4.0: Depth = the cab's low resonance */
    bq_design(&s->bc[6], BQ_LP, cab_lp, 0.8f, 0);
    bq_design(&s->bc[7], BQ_LP, cab_lp * 1.25f, 0.6f, 0);
    bq_design(&s->bc[8], BQ_PEAK, 2400.0f, 1.5f, out == 1 ? 3.0f : 1.5f);
    bq_design(&s->bc[9], BQ_HP, bass_amp ? 35.0f : 70.0f, 0.7f, 0);
    float mix = bass_amp && has(s, R_MIX) ? pn(s, R_MIX, 0.5f) : 1.0f;
    float post = (0.35f + 0.65f * (1.0f - gain)) * (bass_amp ? 1.0f : 0.5f);
    float power = 1.0f + 5.0f * tube;
    /* 2.4: [8] the combo's spring tank (mix), [9] solid-state preamp, [10] power-supply sag, [11] level trim dB */
    float spring = vx[8], sag = has(s, R_SAG) ? rv(s, R_SAG, 0.2f) : vx[10], trim = db2g(vx[11]);
    float gate = rv(s, R_THRESH, 0.0f), dgate[128], ggate[128];   /* 4.0: the remade amps' gate */
    if (gate > 0.0f && n <= 128) { for (int i = 0; i < n; i++) dgate[i] = 0.5f * (L[i] + R[i]); gate_gain(s, dgate, ggate, n, gate, 56); }
    int ss = vx[9] != 0.0f;
    float sg_a = ms_coef(8.0f), sg_r = ms_coef(180.0f), sp_lp = op_coef(3800.0f), sp_hp = op_coef(300.0f);
    for (int i = 0; i < n; i++) {
        float in[2] = {L[i], R[i]};
        float pw = power;
        if (sag > 0.0f) {   /* the supply droops with the signal: the power stage gets softer and quieter */
            float e = env_run(&s->env[0], s->st[0], sg_a, sg_r);
            pw = power * (1.0f + sag * 3.0f * e);
        }
        for (int ch = 0; ch < 2; ch++) {
            float x = in[ch];
            float y = bq_run(&s->bc[0], &s->bs[0][ch], x) * pre;
            if (vx[7] != 0.0f) y = bq_run(&s->bc[10], &s->bs[10][ch], y);
            if (ss) y = hardclip(y * 1.2f) * 0.8f + softclip(y) * 0.2f;   /* transistor preamp: hard, fizzy */
            else y = diode(y, 0.35f);                                    /* preamp stage */
            if (stage2 != 0.0f) { y = op_hp(&s->op[ch], y, 0.02f) * stage2; y = ss ? hardclip(y) : diode(y, 0.2f); }
            else if (fl == AM_HIGAIN || fl == AM_BRIT) { y = op_hp(&s->op[ch], y, 0.02f) * (fl == AM_HIGAIN ? 6.0f : 2.5f); y = diode(y, 0.2f); }
            for (int b = 1; b <= 3; b++) y = bq_run(&s->bc[b], &s->bs[b][ch], y);
            y = softclip(y * pw) / pw * 1.4f;                        /* power stage */
            if (ch == 0) s->st[0] = fabsf(y);
            y = bq_run(&s->bc[4], &s->bs[4][ch], y);
            if (spring > 0.0f) {   /* a two-spring tank: dispersive chirp, two damped loops */
                float d = op_hp(&s->op[4 + ch], y, sp_hp);
                for (int k = 0; k < 3; k++) {
                    dl_t *q = &s->sh[ch * 4 + k];
                    float z = dl_tap(q, (uint32_t)(23 + 31 * k + 7 * ch)), v = d + 0.68f * z;
                    dl_push(q, v); d = z - 0.68f * v;
                }
                float a = dl_tap(&s->fdn[ch * 2], 1450 + 97 * ch), b2 = dl_tap(&s->fdn[ch * 2 + 1], 1871 + 113 * ch);
                float fbk = op_lp(&s->op[6 + ch], (a + b2) * 0.5f, sp_lp);
                dl_push(&s->fdn[ch * 2], d + fbk * 0.78f);
                dl_push(&s->fdn[ch * 2 + 1], d - fbk * 0.74f);
                y += (a - b2) * spring * 1.2f;
            }
            if (cab) for (int b = 5; b <= 9; b++) y = bq_run(&s->bc[b], &s->bs[b][ch], y);
            y *= post * trim;
            if (gate > 0.0f && n <= 128) y *= ggate[i];
            in[ch] = (y * mix + x * (1.0f - mix)) * lev;
        }
        L[i] = in[0]; R[i] = in[1];
    }
}

/* ================================================================== DYNAMICS */
static void run_comp(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float thr_db = -20, ratio = 4, att_ms = 10, rel_ms = 150, knee = 6, makeup = 0, lev = p_level(s);
    static const float RT[10] = {1.5f, 2, 3, 4, 5, 6, 8, 10, 20, 50};
    static const float AT[10] = {1, 2, 4, 6, 10, 15, 20, 30, 40, 60};
    if (has(s, R_SENSE) && !has(s, R_THRESH)) {     /* simple stomp comps: Sense = how hard */
        float sn = pn(s, R_SENSE, 0.6f);
        thr_db = -6.0f - 36.0f * sn; ratio = 3.0f + 8.0f * sn; makeup = 12.0f * sn;
        att_ms = has(s, R_ATTACK) && pr(s, R_ATTACK, 0) ? 25.0f : 3.0f;
    }
    if (has(s, R_THRESH)) {
        int mx = pmax(s, R_THRESH);
        thr_db = -(float)pr(s, R_THRESH, 20) * (mx >= 50 ? 1.0f : 2.0f);
        if (mx == 60) thr_db = -60.0f + (float)pr(s, R_THRESH, 38);   /* 160 Comp: threshold up the dial */
        makeup = -thr_db * 0.4f;
    }
    if (has(s, R_RATIO)) { int mx = pmax(s, R_RATIO), v = pr(s, R_RATIO, 3); ratio = mx >= 90 ? 1.0f + v * 0.1f : RT[v % 10]; }
    if (has(s, R_ATTACK) && pmax(s, R_ATTACK) >= 9) att_ms = AT[pr(s, R_ATTACK, 3) % 10];
    if (has(s, R_RELEASE)) rel_ms = 30.0f + 100.0f * pr(s, R_RELEASE, 2);
    if (has(s, R_KNEE)) knee = pr(s, R_KNEE, 0) ? 10.0f : 0.5f;
    if (has(s, R_GAIN) && pmax(s, R_GAIN) == 20) makeup = (float)pr(s, R_GAIN, 6);
    if (NM("OptComp")) { float d = pn(s, R_GAIN, 0.7f); thr_db = -40.0f * d; ratio = 4; att_ms = 15; rel_ms = 400; makeup = 24.0f * d; }
    if (NM("GrayComp")) { float d = pn(s, R_DECAY, 0.6f); thr_db = -45.0f * d; ratio = 6; att_ms = 8; rel_ms = 200; makeup = 16.0f * d; lev = pn(s, R_LEVEL, 0.88f) * 1.1f; }
    if (NM("OrangeLim")) { thr_db = -12; ratio = 20; att_ms = 1; rel_ms = 120; makeup = 3; }
    if (fl == CO_LIMIT && strcmp(nm, "OrangeLim")) { att_ms = 0.5f; ratio = fmaxf(ratio, 8.0f); }
    const float *vx = VOX(s);   /* 2.4: [0] threshold offset dB, [1] ratio, [2] attack ms, [3] release ms, [4] makeup offset dB, [5] drive */
    thr_db += vx[0]; ratio = VV(vx, 1, ratio); att_ms = VV(vx, 2, att_ms); rel_ms = VV(vx, 3, rel_ms); makeup += vx[4];
    float cdrive = vx[5];
    float tone = has(s, R_TONE) ? pn(s, R_TONE, 0.5f) : 0.5f;
    bq_design(&s->bc[0], BQ_HS, 3000.0f, 0.7f, (tone - 0.5f) * 10.0f);
    int dual = NM("DualComp");
    float xo = dual ? op_coef(hz_log(pn(s, R_FREQ, 0.5f), 150.0f, 3000.0f)) : 0;
    float amt_hi = pn(s, R_HIGH, 0.5f), amt_lo = pn(s, R_LOW, 0.3f);
    float a = ms_coef(att_ms), r = ms_coef(rel_ms), mk = db2g(makeup);
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i];
        if (dual) {
            float ll = op_lp(&s->op[0], xl, xo), lr = op_lp(&s->op[1], xr, xo);
            float hl = xl - ll, hr = xr - lr;
            float el = env_run(&s->env[0], 0.5f * (ll + lr), a, r), eh = env_run(&s->env[1], 0.5f * (hl + hr), a, r);
            float gl = 1.0f / (1.0f + el * 20.0f * amt_lo), gh = 1.0f / (1.0f + eh * 30.0f * amt_hi);
            float ml = 1.0f + 3.0f * amt_lo, mh = 1.0f + 3.0f * amt_hi;
            L[i] = (ll * gl * ml + hl * gh * mh) * lev; R[i] = (lr * gl * ml + hr * gh * mh) * lev;
            continue;
        }
        float e = env_run(&s->env[0], fmaxf(fabsf(xl), fabsf(xr)), a, r);
        float edb = g2db(e + 1e-9f), over = edb - thr_db, gr = 0;
        if (over > knee * 0.5f) gr = over * (1.0f - 1.0f / ratio);
        else if (over > -knee * 0.5f) { float t = over + knee * 0.5f; gr = (1.0f - 1.0f / ratio) * t * t / (2.0f * knee); }
        float g = db2g(-gr) * mk;
        float yl = bq_run(&s->bc[0], &s->bs[0][0], xl * g), yr = bq_run(&s->bc[0], &s->bs[0][1], xr * g);
        if (cdrive > 0.0f) { yl = softclip(yl * cdrive) / cdrive; yr = softclip(yr * cdrive) / cdrive; }
        if (fl == CO_LIMIT) { yl = hardclip(yl * 1.0f); yr = hardclip(yr); }
        L[i] = yl * lev; R[i] = yr * lev;
    }
}

static void run_gate(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float lev = p_level(s);
    if (fl == G_SWELL) {
        float ms = 10.0f + 1500.0f * pn(s, R_TIME, 0.4f), curve = 0.5f + 3.0f * pn(s, R_SWELL, 1.0f);
        float a = ms_coef(1.0f), r = ms_coef(60.0f);
        for (int i = 0; i < n; i++) {
            float e = env_run(&s->env[0], 0.5f * (L[i] + R[i]), a, r);
            if (e > 0.015f && s->st[0] < 0.006f) s->st[1] = 0;
            s->st[0] = e;
            s->st[1] = fminf(1.0f, s->st[1] + 1000.0f / (ms * SR));
            float g = powf(s->st[1], curve);
            L[i] *= g * lev; R[i] *= g * lev;
        }
        return;
    }
    int mx = pmax(s, R_THRESH);
    float th = db2g(-80.0f + 60.0f * (float)pr(s, R_THRESH, 9) / (mx ? mx : 24));
    const float *vx = VOX(s);   /* 2.3: [release ms, close speed x] */
    float a = ms_coef(0.5f), r = ms_coef(VV(vx, 0, fl == G_GATE && NM("ZNR") ? 60.0f : 20.0f));
    float close = (NM("DirtyGate") ? 0.5f : 0.0025f) * VV(vx, 1, 1.0f);
    for (int i = 0; i < n; i++) {
        float e = env_run(&s->env[0], fmaxf(fabsf(L[i]), fabsf(R[i])), a, r);
        float target = e > th ? 1.0f : 0.0f;
        s->st[0] += (target - s->st[0]) * (target > s->st[0] ? 0.05f : close * 0.02f);
        L[i] *= s->st[0] * lev; R[i] *= s->st[0] * lev;
    }
}

/* ================================================================== SYNTHS (pitch-tracked oscillators) */
static void run_synth(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float lev = p_level(s);
    float synth = has(s, R_MIX) ? pn(s, R_MIX, 0.8f) : 0.8f, dry = has(s, R_DRY) ? pn(s, R_DRY, 0.5f) : 0.5f;
    int wave = has(s, R_WAVE) ? pr(s, R_WAVE, 0) : pr(s, R_MODE, 0);
    float reso = 1.0f + 10.0f * pn(s, R_RESO, 0.6f);
    float decay = 50.0f + 1500.0f * pn(s, R_DECAY, 0.4f);
    float tone = pn(s, R_TONE, 0.7f);
    float sense = has(s, R_SENSE) ? pn(s, R_SENSE, 0.3f) : 0.4f;
    float bpm = bpm_of(s, c);
    if (fl == SY_SIREN) {
        int trig = pr(s, R_MODE, 1);
        float base = hz_log(pn(s, R_PITCH, 0.5f), 150.0f, 1500.0f), rate = rate_hz(s, R_RATE, 2.0f, bpm), depth = pn(s, R_DEPTH, 0.35f);
        float vol = pn(s, R_LEVEL, 0.5f) * 0.6f;
        float tms = 50.0f + 900.0f * pn(s, R_TIME, 0.4f), fbk = clampf(pn(s, R_FB, 0.56f) * 0.95f, 0, 0.95f);
        (void)trig;
        for (int i = 0; i < n; i++) {
            float l = lfo_run(&s->lfo[1], rate, (wave & 1) ? W_SQUARE : W_TRI);
            float f = base * (1.0f + depth * l);
            float o = lfo_run(&s->lfo[0], f, W_SINE) * vol;
            float d = dl_read(&s->dl[0], tms * SR * 0.001f);
            dl_push(&s->dl[0], o + d * fbk);
            L[i] = L[i] + (o + d * 0.7f);
            R[i] = R[i] + (o + d * 0.7f);
        }
        return;
    }
    float lpc_track = op_coef(900.0f), lp_tone = op_coef(hz_log(tone, 600.0f, 12000.0f));
    for (int i = 0; i < n; i++) {
        float xm = 0.5f * (L[i] + R[i]);
        /* pitch tracking: zero crossings of a low-passed copy, period smoothed */
        float t = op_lp(&s->op[0], op_lp(&s->op[1], xm, lpc_track), lpc_track);
        s->st[0] += 1.0f;
        if (s->st[1] <= 0 && t > 0 && s->st[0] > 20) {
            float period = s->st[0];
            if (period > 30 && period < 2000) s->st[2] += (period - s->st[2]) * (s->st[2] > 0 ? 0.3f : 1.0f);
            s->st[0] = 0;
        }
        s->st[1] = t;
        float freq = s->st[2] > 0 ? SR / s->st[2] : 110.0f;
        float e = env_run(&s->env[0], xm, ms_coef(3.0f), ms_coef(decay));
        float gate = clampf(e * (4.0f + 30.0f * sense), 0, 1);
        float o;
        if (fl == SY_ORGAN) {
            float up = pn(s, R_UPPER, 0.7f), lo2 = pn(s, R_LOWER, 0.8f);
            o = lfo_run(&s->lfo[0], freq, W_SINE) * 0.5f + up * lfo_run(&s->lfo[1], freq * 2.0f, W_SINE) * 0.35f + lo2 * lfo_run(&s->lfo[2], freq * 0.5f, W_SINE) * 0.5f;
        } else if (fl == SY_DEFRET) {
            /* fretless: a short swell of a resonant low-pass on the dry signal */
            if (e > 0.02f && s->st[4] < 0.008f) s->st[5] = 0;
            s->st[4] = e;
            s->st[5] = fminf(1.0f, s->st[5] + 1.0f / (0.08f * SR));
            float f = hz_log(0.2f + 0.6f * s->st[5] * pn(s, R_TONE, 0.7f), 200.0f, 5000.0f);
            float y = svf_run(&s->svf[0], xm, f, 1.0f + pn(s, R_SENSE, 0.4f) * 4.0f, 0);
            L[i] = (L[i] * 0.3f + y * 0.6f) * lev; R[i] = (R[i] * 0.3f + y * 0.6f) * lev;
            continue;
        } else {
            int w = wave % 3;
            if (NM("Corrupt")) { w = 2; freq *= 0.5f; }
            o = lfo_run(&s->lfo[0], freq, w == 0 ? W_SAWUP : w == 1 ? W_SQUARE : W_SQUARE);
            if (NM("4VoiceSyn")) o = 0.4f * (o + lfo_run(&s->lfo[1], freq * 1.26f, W_SAWUP) + lfo_run(&s->lfo[2], freq * 1.5f, W_SAWUP));
            float f = hz_log(clampf(0.15f + gate * 0.7f * tone, 0, 1), 150.0f, 8000.0f);
            o = svf_run(&s->svf[0], o, f, reso, NM("SynTlk") ? 1 : 0);
        }
        o = op_lp(&s->op[2], o, lp_tone) * gate * 0.15f;
        L[i] = (L[i] * dry + o * synth) * lev;
        R[i] = (R[i] * dry + o * synth) * lev;
    }
}

/* ================================================================== LO-FI */
static void run_lofi(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float lev = p_level(s);
    float wet = has(s, R_BAL) ? pn(s, R_BAL, 0.9f) : pn(s, R_MIX, 1.0f);
    int bmx = pmax(s, R_BITS);
    float bits = bmx <= 20 && has(s, R_BITS) ? 4.0f + (float)pr(s, R_BITS, 5) : 4.0f + 12.0f * (1.0f - pn(s, R_BITS, 0.5f));
    int hold = 1 + (has(s, R_SRATE) ? (pmax(s, R_SRATE) <= 50 ? pr(s, R_SRATE, 2) : (int)(pn(s, R_SRATE, 0.3f) * 30.0f)) : 0);
    float lpc = op_coef(hz_log(pn(s, R_TONE, 0.8f), 1200.0f, 16000.0f));
    float drive = has(s, R_GAIN) ? 1.0f + 10.0f * pn(s, R_GAIN, 0.3f) : 1.0f;
    float ring = NM("Rewire") ? pn(s, R_DEPTH, 0.2f) : 0;
    float comb = NM("Rewire") ? pn(s, R_DEPTH2, 0.25f) : 0;
    float wow = fl == LO_TAPE ? pn(s, R_PITCH, 0.7f) : 0, hiss = fl == LO_TAPE ? pn(s, R_HISS, 0.02f) : 0;
    if (fl == LO_TAPE) wow = pn(s, R_WOW, 0.72f);
    float chance = NM("S.GN_L") ? pn(s, R_CHANCE, 0.3f) : 0;
    float q = powf(2.0f, bits);
    /* 2.4: a model's own voice -- [0] wow rate x, [1] crackle, [2] squash, [3] low cut Hz, [4] top cut Hz,
     * [5] tape drive x, [6] flutter, [7] hiss x, [8] squash makeup dB, [9] wow depth x */
    const float *vx = VOX(s);
    float wrate = VV(vx, 0, 1.0f), crackle = vx[1], squash = vx[2], tdrive = VV(vx, 5, 1.5f), flut = vx[6];
    hiss *= VV(vx, 7, 1.0f); wow *= VV(vx, 9, 1.0f);
    if (fl != LO_TAPE && vx[7] != 0.0f) hiss = 0.02f * vx[7];
    float vhp = vx[3] != 0.0f ? op_coef(vx[3]) : 0.0f, vlp = vx[4] != 0.0f ? op_coef(vx[4]) : 0.0f;
    float sq_a = ms_coef(4.0f), sq_r = ms_coef(120.0f), sq_mk = db2g(VV(vx, 8, 6.0f * squash));
    float tick_c = op_coef(7000.0f), cdrive = fl != LO_TAPE ? vx[5] : 0.0f;   /* 3.6.3: a crush model's own valve warmth */
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i], yl = xl, yr = xr;
        if (fl == LO_TAPE) {
            dl_push(&s->sh[0], xl); dl_push(&s->sh[1], xr);
            float m = 60.0f + (lfo_run(&s->lfo[0], 0.5f * wrate, W_SINE) * 0.7f + lfo_run(&s->lfo[1], 0.13f * wrate, W_SMOOTH)) * wow * 50.0f;
            if (flut > 0.0f) m += lfo_run(&s->lfo[2], 7.3f, W_SINE) * flut * 4.0f;
            yl = dl_read3(&s->sh[0], m); yr = dl_read3(&s->sh[1], m);
            yl = op_lp(&s->op[0], softclip(yl * tdrive) / (tdrive * 0.8f), lpc); yr = op_lp(&s->op[1], softclip(yr * tdrive) / (tdrive * 0.8f), lpc);
            float h = rnd(&s->seed) * hiss * 0.05f;
            yl += h; yr += h;
        } else {
            if (drive > 1.0f) { yl = softclip(yl * drive) / softclip(drive); yr = softclip(yr * drive) / softclip(drive); }
            if (cdrive > 0.0f) { yl = softclip(yl * cdrive) / (cdrive * 0.8f); yr = softclip(yr * cdrive) / (cdrive * 0.8f); }
            if (++s->ist[0] >= hold) { s->ist[0] = 0; s->st[0] = ffloor(yl * q + 0.5f) / q; s->st[1] = ffloor(yr * q + 0.5f) / q; }
            yl = s->st[0]; yr = s->st[1];
            if (ring > 0) { float car = lfo_run(&s->lfo[0], 220.0f + 880.0f * ring, W_SINE); yl = yl * (1.0f - ring) + yl * car * ring; yr = yr * (1.0f - ring) + yr * car * ring; }
            if (comb > 0) { dl_push(&s->sh[0], yl); dl_push(&s->sh[1], yr); yl += dl_tap(&s->sh[0], 90) * comb * 0.8f; yr += dl_tap(&s->sh[1], 120) * comb * 0.8f; }
            if (chance > 0) {
                if (s->ist[1] <= 0) { s->ist[1] = (int)(0.02f * SR + (rnd(&s->seed) * 0.5f + 0.5f) * 0.1f * SR); s->ist[2] = (rnd(&s->seed) * 0.5f + 0.5f) < chance * 0.5f; }
                s->ist[1]--;
                if (s->ist[2]) { yl *= 0.05f; yr *= 0.05f; }
            }
            yl = op_lp(&s->op[0], yl, lpc); yr = op_lp(&s->op[1], yr, lpc);
            if (hiss > 0.0f) { float h = rnd(&s->seed) * hiss * 0.05f; yl += h; yr += h; }
        }
        if (vhp > 0.0f) { yl -= op_lp(&s->op[2], yl, vhp); yr -= op_lp(&s->op[3], yr, vhp); }
        if (vlp > 0.0f) { yl = op_lp(&s->op[4], yl, vlp); yr = op_lp(&s->op[5], yr, vlp); yl = op_lp(&s->op[6], yl, vlp); yr = op_lp(&s->op[7], yr, vlp); }
        if (squash > 0.0f) {   /* a cheap deck's limiter: fast, heavy, pumping */
            float e = env_run(&s->env[0], fmaxf(fabsf(yl), fabsf(yr)), sq_a, sq_r);
            float g = sq_mk / (1.0f + e * 12.0f * squash);
            yl *= g; yr *= g;
        }
        if (crackle > 0.0f) {
            /* 3.6.3: a modern record -- sparse, small ticks (mostly -50..-35 dBFS), each channel its own, softened above
             * 7 kHz; a rare louder pop; a quiet surface bed. (2.4's were up to -4 dBFS and the same in both channels.) */
            for (int ch = 0; ch < 2; ch++) {
                float u = rnd(&s->seed);
                if (fabsf(u) > 1.0f - crackle * 0.0006f) {
                    float m = fabsf(rnd(&s->seed));
                    float a = m > 0.985f ? 0.05f : 0.003f + 0.02f * m * m * m;
                    s->st[10 + ch] = u > 0.0f ? a : -a;
                }
            }
            float tl = op_lp(&s->op[10], s->st[10], tick_c), tr = op_lp(&s->op[11], s->st[11], tick_c);
            s->st[10] *= -0.5f; s->st[11] *= -0.5f;
            float surf = op_lp(&s->op[9], rnd(&s->seed), 0.05f) * crackle * 0.004f;
            yl += tl + surf; yr += tr + surf;
        }
        L[i] = (xl * (1.0f - wet) + yl * wet) * lev;
        R[i] = (xr * (1.0f - wet) + yr * wet) * lev;
    }
}

/* ================================================================== GLITCH (stutter, warp, booms) */
static void run_glitch(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    int fl = FX[s->type].flav;
    const char *nm = FX[s->type].name;
    float bpm = bpm_of(s, c);
    float lev = p_level(s), mix = pn(s, R_MIX, 0.5f);
    if (fl == GL_BOOM) {
        /* an attack above the threshold fires a pitched boom (a falling sine with a noise click) */
        float th = 0.02f + 0.3f * (has(s, R_THRESH) ? pn(s, R_THRESH, 0.8f) : 1.0f - pn(s, R_SENSE, 0.5f));
        float decay = 0.05f + 0.8f * pn(s, R_DECAY, 0.5f), power = has(s, R_DEPTH2) ? pn(s, R_DEPTH2, 0.5f) : 0.7f;
        float wet = has(s, R_BAL) ? pn(s, R_BAL, 0.15f) : 0.6f;
        for (int i = 0; i < n; i++) {
            float xm = 0.5f * (L[i] + R[i]);
            float e = env_run(&s->env[0], xm, ms_coef(1.0f), ms_coef(40.0f));
            if (e < th * 0.5f) s->st[0] = 1.0f;                      /* re-armed after the level falls */
            if (e > th && s->st[0] > 0.5f) { s->st[0] = 0; s->st[1] = 1.0f; s->st[2] = 0; }
            float boom = 0;
            if (s->st[1] > 0.0001f) {
                float f = 45.0f + 140.0f * s->st[1] * s->st[1];
                s->st[2] += f * INV_SR; if (s->st[2] > 1) s->st[2] -= 1;
                boom = (sin2pi(s->st[2] - ffloor(s->st[2])) + rnd(&s->seed) * 0.4f * s->st[1] * s->st[1]) * s->st[1] * (0.6f + power);
                s->st[1] *= 1.0f - 1.0f / (decay * SR);
            }
            L[i] = (L[i] + boom * wet * 1.5f) * lev; R[i] = (R[i] + boom * wet * 1.5f) * lev;
        }
        return;
    }
    float slice = 60000.0f / bpm / 4.0f * SR * 0.001f;   /* a sixteenth */
    float chance = has(s, R_CHANCE) ? pn(s, R_CHANCE, 0.5f) : 0.5f;
    if (fl == GL_WARP) {
        float speed = rate_hz(s, R_RATE, 0.5f, bpm), depth = pn(s, R_DEPTH, 0.6f), glide = pn(s, R_DEPTH2, 0.6f);
        for (int i = 0; i < n; i++) {
            float xl = L[i], xr = R[i];
            dl_push(&s->dl[0], xl); dl_push(&s->dl[1], xr);
            if (s->ist[0]-- <= 0) {
                s->ist[0] = (int)(SR / fmaxf(speed, 0.05f));
                s->st[1] = (rnd(&s->seed) * 0.5f + 0.5f) < chance ? 1.0f + rnd(&s->seed) * depth * 0.5f : 1.0f;
            }
            s->st[2] += (s->st[1] - s->st[2]) * (0.00005f + 0.002f * (1.0f - glide));
            s->st[3] += 1.0f - s->st[2];      /* read head drift (in samples) */
            s->st[3] = clampf(s->st[3], 0.0f, 3.0f * SR);
            float d = 400.0f + s->st[3];
            if (s->st[2] > 0.999f && s->st[2] < 1.001f) s->st[3] *= 0.9995f;
            float yl = dl_read3(&s->dl[0], d), yr = dl_read3(&s->dl[1], d);
            L[i] = (xl * (1.0f - mix) + yl * mix) * lev; R[i] = (xr * (1.0f - mix) + yr * mix) * lev;
        }
        return;
    }
    /* stutter: on each sixteenth, maybe freeze the last slice and repeat it */
    int dissolve = NM("Dissolve"), scrub = NM("Scrub");
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i];
        if (dissolve) {
            /* gated input into a ~400 ms delay; smeared repeats */
            if (s->ist[0]-- <= 0) { s->ist[0] = (int)(0.046f * SR); s->ist[1] = (rnd(&s->seed) * 0.5f + 0.5f) < chance; }
            s->st[0] += ((float)s->ist[1] - s->st[0]) * 0.01f;
            float d = 0.4f * SR + lfo_run(&s->lfo[0], 0.4f, W_SMOOTH) * pn(s, R_DEPTH2, 0.55f) * 400.0f;
            float yl = dl_read3(&s->dl[0], d), yr = dl_read3(&s->dl[1], d);
            dl_push(&s->dl[0], xl * s->st[0] + yl * 0.55f); dl_push(&s->dl[1], xr * s->st[0] + yr * 0.55f);
            L[i] = (xl + yl * mix) * lev; R[i] = (xr + yr * mix) * lev;
            continue;
        }
        if (s->ist[1] == 0) { dl_push(&s->dl[0], xl); dl_push(&s->dl[1], xr); }
        if (s->ist[0]-- <= 0) {
            s->ist[0] = (int)slice;
            if (s->ist[1] > 0) s->ist[1]--;
            else if ((rnd(&s->seed) * 0.5f + 0.5f) < chance * 0.6f) { s->ist[1] = 1 + (int)((rnd(&s->seed) * 0.5f + 0.5f) * 3.0f); s->st[0] = 0; }
        }
        float yl = xl, yr = xr;
        if (s->ist[1] > 0 || scrub) {
            float len = scrub ? (0.03f + 0.3f * pn(s, R_DEPTH2, 0.5f)) * SR : slice;
            float back = scrub ? 1.0f + pn(s, R_TIME, 1.0f) * 2.0f * SR : slice;
            s->st[0] += 1.0f; if (s->st[0] >= len) s->st[0] = 0;
            float pos = back - s->st[0];
            float w = fminf(1.0f, fminf(s->st[0], len - s->st[0]) / 64.0f);
            yl = dl_read(&s->dl[0], pos) * w; yr = dl_read(&s->dl[1], pos) * w;
        }
        L[i] = (xl * (1.0f - mix) + yl * mix) * lev; R[i] = (xr * (1.0f - mix) + yr * mix) * lev;
    }
}

/* ================================================================== LOOPER */
/* st[0] = state (0 empty, 1 rec, 2 play, 3 overdub, 4 stopped), ist[0] = length, ist[1] = position */
static void run_looper(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    float lev = pn(s, R_MIX, 1.0f), dry = pn(s, R_DRY, 1.0f), fade = has(s, R_DEPTH2) ? 0.9f + 0.1f * pn(s, R_DEPTH2, 1.0f) : 1.0f;
    int longm = 0;
    for (int k = 0; k < FX[s->type].np; k++) if (!strcmp(FX[s->type].p[k].name, "Long")) longm = s->raw[k];
    for (int k = 0; k < FX[s->type].np; k++) if (!strcmp(FX[s->type].p[k].name, "Undo") && s->raw[k]) { s->ist[0] = 0; s->ist[1] = 0; s->st[0] = 0; s->raw[k] = 0; }
    int maxlen = longm ? (int)DL_MAIN * 2 - 1 : (int)DL_MAIN - 1;
    int beats = 0;
    for (int k = 0; k < FX[s->type].np; k++) if (!strcmp(FX[s->type].p[k].name, "Beats")) beats = s->raw[k];
    float bpm = bpm_of(s, c);
    if (c->fsw_event) {
        int st = (int)s->st[0];
        if (st == 0) { s->st[0] = 1; s->ist[0] = 0; s->ist[1] = 0; }
        else if (st == 1) { s->st[0] = 2; s->ist[1] = 0; if (s->ist[0] < 64) s->st[0] = 0; }
        else if (st == 2) s->st[0] = 3;
        else s->st[0] = 2;
    }
    if ((int)s->st[0] == 1 && beats > 0) {
        int want = (int)(beats * 4 * 60.0f / bpm * SR);
        if (want > maxlen) want = maxlen;
        if (s->ist[0] >= want) { s->st[0] = 2; s->ist[1] = 0; }
    }
    float *bl = s->dl[0].buf, *br = s->dl[1].buf;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i], yl = 0, yr = 0;
        int st = (int)s->st[0];
        if (st == 1) {
            if (s->ist[0] < maxlen) {
                if (longm) { float *b = s->ist[0] < (int)DL_MAIN ? bl : br; b[s->ist[0] % DL_MAIN] = 0.5f * (xl + xr); }
                else { bl[s->ist[0]] = xl; br[s->ist[0]] = xr; }
                s->ist[0]++;
            } else { s->st[0] = 2; s->ist[1] = 0; }
        } else if ((st == 2 || st == 3) && s->ist[0] > 0) {
            int p = s->ist[1];
            if (longm) { float *b = p < (int)DL_MAIN ? bl : br; yl = yr = b[p % DL_MAIN]; if (st == 3) b[p % DL_MAIN] = yl * fade + 0.5f * (xl + xr); }
            else { yl = bl[p]; yr = br[p]; if (st == 3) { bl[p] = yl * fade + xl; br[p] = yr * fade + xr; } }
            if (++s->ist[1] >= s->ist[0]) s->ist[1] = 0;
        }
        L[i] = xl * dry + yl * lev;
        R[i] = xr * dry + yr * lev;
    }
}

/* ================================================================== NAM + CAB */
static void run_cab(slot_t *s, float *L, float *R, int n, const fxctx_t *c, int slot_index) {
    float mix = pn(s, R_MIX, 1.0f), lev = p_level(s);
    bq_design(&s->bc[0], BQ_PEAK, 110.0f, 1.0f, (pn(s, R_RESO, 0.5f) - 0.5f) * 12.0f);
    bq_design(&s->bc[1], BQ_HS, 4000.0f, 0.7f, (pn(s, R_PRES, 0.5f) - 0.5f) * 12.0f);
    /* fallback cab voicing when no IR is loaded */
    bq_design(&s->bc[2], BQ_HP, 75.0f, 0.7f, 0);
    bq_design(&s->bc[3], BQ_LP, 4800.0f, 0.8f, 0);
    bq_design(&s->bc[4], BQ_LP, 6000.0f, 0.6f, 0);
    bq_design(&s->bc[5], BQ_PEAK, 2300.0f, 1.4f, 2.5f);
    float mono[128], out[128];
    for (int off = 0; off < n; off += 128) {
        int m = n - off < 128 ? n - off : 128;
        for (int i = 0; i < m; i++) mono[i] = 0.5f * (L[off + i] + R[off + i]);
        if (s->irk[0] && s->ir_want && s->ir_have == s->ir_want) ir_process((ir_kernel_t *)s->irk[0], slot_index, mono, out, m);   /* 4.0: its own IR */
        else for (int i = 0; i < m; i++) { float y = mono[i]; for (int b = 2; b <= 5; b++) y = bq_run(&s->bc[b], &s->bs[b][0], y); out[i] = y; }
        for (int i = 0; i < m; i++) {
            float y = bq_run(&s->bc[1], &s->bs[1][0], bq_run(&s->bc[0], &s->bs[0][0], out[i])) * lev;
            L[off + i] = y * mix + L[off + i] * (1.0f - mix);
            R[off + i] = y * mix + R[off + i] * (1.0f - mix);
        }
    }
}

/* ------------------------------------------------------------------ dispatch */

/* 4.0 (engine 2.0): the extra controls every bigger effect gets after its own knobs (tools/gen_fx.py X_BY_FAM).
 * Each is neutral at 0. Low cut runs before the effect (it tightens a drive), gate detection too (its gain after,
 * so a drive's hiss is gated with it); high cut, body, air, width and the dry blend after. */
static inline int xk(const slot_t *s, int role) { int k = s->ri[role]; return k >= 0 ? s->raw[k] : 0; }
static void ext_pre(slot_t *s, float *L, float *R, int n, float *dl, float *dr, float *genv) {
    int lc = xk(s, R_XLOCUT), dry = xk(s, R_XDRY), gt = xk(s, R_XGATE);
    if (dry) { memcpy(dl, L, sizeof(float) * n); memcpy(dr, R, sizeof(float) * n); }
    if (gt) {   /* the gate's detector follows the input */
        float a = ms_coef(0.5f), r = ms_coef(60.0f), e = s->xenv;
        for (int i = 0; i < n; i++) {
            float x = fmaxf(fabsf(L[i]), fabsf(R[i]));
            e += (x > e ? a : r) * (x - e);
            genv[i] = e;
        }
        s->xenv = e;
    }
    if (lc) {
        bq_design(&s->xc[0], BQ_HP, 20.0f * fast_exp2((lc - 1) * (4.9069f / 29.0f)), 0.707f, 0.0f);   /* 20..600 Hz */
        for (int i = 0; i < n; i++) { L[i] = bq_run(&s->xc[0], &s->xs[0][0], L[i]); R[i] = bq_run(&s->xc[0], &s->xs[0][1], R[i]); }
    }
}
static void ext_post(slot_t *s, float *L, float *R, int n, const float *dl, const float *dr, const float *genv) {
    int hc = xk(s, R_XHICUT), bo = xk(s, R_XBODY), ai = xk(s, R_XAIR), wd = xk(s, R_XWIDTH), dry = xk(s, R_XDRY), gt = xk(s, R_XGATE);
    if (gt) {   /* a soft expander: -80..-30 dB, 1 ms open, 80 ms close */
        float thr = db2g(-80.0f + (gt - 1) * (50.0f / 29.0f)), g = s->xg, ga = ms_coef(1.0f), gr = ms_coef(80.0f);
        for (int i = 0; i < n; i++) {
            float q = genv[i] / thr, t = q >= 1.0f ? 1.0f : q * q * q;
            g += (t > g ? ga : gr) * (t - g);
            L[i] *= g; R[i] *= g;
        }
        s->xg = g;
    }
    if (hc) {
        bq_design(&s->xc[1], BQ_LP, 18000.0f * fast_exp2((hc - 1) * (-3.585f / 29.0f)), 0.707f, 0.0f);   /* 18k..1.5k */
        for (int i = 0; i < n; i++) { L[i] = bq_run(&s->xc[1], &s->xs[1][0], L[i]); R[i] = bq_run(&s->xc[1], &s->xs[1][1], R[i]); }
    }
    if (bo) {
        bq_design(&s->xc[2], BQ_LS, 120.0f, 0.707f, bo * 0.5f);   /* up to +12 dB */
        for (int i = 0; i < n; i++) { L[i] = bq_run(&s->xc[2], &s->xs[2][0], L[i]); R[i] = bq_run(&s->xc[2], &s->xs[2][1], R[i]); }
    }
    if (ai) {
        bq_design(&s->xc[3], BQ_HS, 6000.0f, 0.707f, ai * 0.5f);
        for (int i = 0; i < n; i++) { L[i] = bq_run(&s->xc[3], &s->xs[3][0], L[i]); R[i] = bq_run(&s->xc[3], &s->xs[3][1], R[i]); }
    }
    if (wd) {   /* the side signal up to twice as wide */
        float w = 1.0f + wd * 0.05f;
        for (int i = 0; i < n; i++) { float m = 0.5f * (L[i] + R[i]), d = 0.5f * (L[i] - R[i]) * w; L[i] = m + d; R[i] = m - d; }
    }
    if (dry) {   /* the clean signal under the effect: a parallel blend */
        float g = dry * 0.01f;
        for (int i = 0; i < n; i++) { L[i] += dl[i] * g; R[i] += dr[i] * g; }
    }
}

void fx_run(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    if (fx_settle(s, 1u << 30)) return;   /* callers that don't settle first get it done here in one go */
    smooth_knobs(s, n);
    s->dirty |= FAM_BUFS[FX[s->type].fam];
    int idx = s->index;
    float xdl[128], xdr[128], xge[128];
    int ext = n <= 128 && (xk(s, R_XLOCUT) | xk(s, R_XHICUT) | xk(s, R_XBODY) | xk(s, R_XAIR) | xk(s, R_XWIDTH) | xk(s, R_XDRY) | xk(s, R_XGATE));
    if (ext) ext_pre(s, L, R, n, xdl, xdr, xge);
    switch (FX[s->type].fam) {
    case FAM_DELAY: run_delay(s, L, R, n, c); break;
    case FAM_REVERB: run_reverb(s, L, R, n, c); break;
    case FAM_CHORUS: run_chorus(s, L, R, n, c); break;
    case FAM_PHASER: run_phaser(s, L, R, n, c); break;
    case FAM_TREM: run_trem(s, L, R, n, c); break;
    case FAM_PITCH: run_pitch(s, L, R, n, c); break;
    case FAM_RING: run_ring(s, L, R, n, c); break;
    case FAM_FILTER: run_filter(s, L, R, n, c); break;
    case FAM_EQ: run_eq(s, L, R, n, c); break;
    case FAM_DRIVE: run_drive(s, L, R, n, c); break;
    case FAM_AMP: run_amp(s, L, R, n, c); break;
    case FAM_COMP: run_comp(s, L, R, n, c); break;
    case FAM_GATE: run_gate(s, L, R, n, c); break;
    case FAM_SYNTH: run_synth(s, L, R, n, c); break;
    case FAM_LOFI: run_lofi(s, L, R, n, c); break;
    case FAM_GLITCH: run_glitch(s, L, R, n, c); break;
    case FAM_LOOPER: run_looper(s, L, R, n, c); break;
    case FAM_NAM: run_nam(s, L, R, n, c); break;   /* 4.0 beta 5: neural amp captures, one model per pedal */
    case FAM_CAB: run_cab(s, L, R, n, c, idx); break;
    case FAM_STRIP: run_strip(s, L, R, n, c); break;
    case FAM_DYN: run_dyn(s, L, R, n, c); break;
    case FAM_TAPE: run_tape(s, L, R, n, c); break;
    case FAM_RETRO: run_retro(s, L, R, n, c); break;
    case FAM_SCREAM: run_scream(s, L, R, n, c); break;
    case FAM_IRVERB: run_irverb(s, L, R, n, c); break;
    case FAM_FILTER2: run_filter2(s, L, R, n, c); break;
    case FAM_CHROMA: run_chroma(s, L, R, n, c); break;
    case FAM_COSMOS: run_cosmos(s, L, R, n, c); break;
    case FAM_RIG: run_rig(s, L, R, n, c); break;
#ifdef HAVE_BQ
    case FAM_BQ: run_bq(s, L, R, n, c); break;
#endif
    default: break;
    }
    if (FXT[s->type] != 1.0f) { float t = FXT[s->type]; for (int i = 0; i < n; i++) { L[i] *= t; R[i] *= t; } }   /* 4.0: level match */
    if (ext) ext_post(s, L, R, n, xdl, xdr, xge);
}

/* ------------------------------------------------------------------ value text, pedal style */
void fx_knob_text(const slot_t *s, int k, float bpm, char *o, int len) {
    const fxdef_t *d = &FX[s->type];
    if (k < 0 || k >= d->np) { snprintf(o, len, "-"); return; }
    const fxp_t *p = &d->p[k];
    int v = s->raw[k];
    if (bpm < 20) bpm = 120;
#ifdef HAVE_BQ
    if (d->fam == FAM_BQ && !p->fmt) { zbl_text(bq_pedal(s->type), k, p->max ? (float)v / p->max : 0.0f, o, len); return; }   /* the pedal's own units */
#endif
    if (fmt_text(p, v, o, len)) return;   /* 4.0: the knob's format says how */
    switch (p->role) {   /* 4.0: the extra controls */
    case R_XGATE: if (!v) snprintf(o, len, "Off"); else snprintf(o, len, "%ddB", (int)lrintf(-80.0f + (v - 1) * (50.0f / 29.0f))); return;
    case R_XLOCUT: case R_XHICUT: {
        if (!v) { snprintf(o, len, "Off"); return; }
        float hz = p->role == R_XLOCUT ? 20.0f * exp2f((v - 1) * (4.9069f / 29.0f)) : 18000.0f * exp2f((v - 1) * (-3.585f / 29.0f));
        if (hz >= 1000.0f) snprintf(o, len, "%.1fk", hz / 1000.0f); else snprintf(o, len, "%dHz", (int)lrintf(hz));
        return;
    }
    case R_XBODY: case R_XAIR: if (!v) snprintf(o, len, "0dB"); else snprintf(o, len, "+%d%sdB", v / 2, v & 1 ? ".5" : ""); return;
    case R_XWIDTH: if (!v) snprintf(o, len, "Std"); else snprintf(o, len, "+%d%%", v * 5); return;
    case R_XDRY: snprintf(o, len, "%d%%", v); return;
    case R_TIME: case R_TIME2:
        if (p->max >= 250) {
            int cap = time_cap(p->max);
            if (v < cap) { snprintf(o, len, "%dms", v + 1); return; }
            int i = v - cap; if (i > 27) i = 27;
            snprintf(o, len, "%s", SYNC_NAMES[i]); return;
        }
        if (p->max >= 150) { snprintf(o, len, "%dms", v * 10 + 10); return; }
        break;
    case R_RATE: case R_RATE2:
        if (p->max >= 60 && p->max <= 80 && v > 49) { int i = v - 50 + 3; if (i > 27) i = 27; snprintf(o, len, "%s", SYNC_NAMES[i]); return; }
        break;
    case R_BAND: case R_GAIN1: case R_GAIN2:
        snprintf(o, len, "%+ddB", (int)lroundf((v - p->max * 0.5f) / (p->max * 0.5f) * 12.0f)); return;
    case R_BASS: case R_MID: case R_TREB:
        if (p->max == 20 || p->max == 24) { snprintf(o, len, "%+d", v - p->max / 2); return; }
        break;
    case R_PITCH:
        if (p->max == 25 || p->max == 24 || p->max == 30) { snprintf(o, len, "%+d", v - 12); return; }
        break;
    case R_PP: case R_TAIL: case R_DRY: case R_KNEE: case R_ATTACK:
        if (p->max == 1) { snprintf(o, len, "%s", v ? "ON" : "OFF"); return; }
        break;
    case R_TEMPO:
        if (v < 30) { snprintf(o, len, "Host"); return; }
        snprintf(o, len, "%d BPM", v); return;
    }
    if (p->max == 1 && (p->role == R_MODE || p->role == R_LINK)) { snprintf(o, len, "%s", v ? "ON" : "OFF"); return; }
    snprintf(o, len, "%d", v);
}
