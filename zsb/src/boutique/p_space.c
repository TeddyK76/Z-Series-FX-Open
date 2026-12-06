/* p_space.c -- Z-Boutique's reverbs, delays and modulation: Aurora Field, Mothlight, Skipframe, Tempest Wall, Tidepool,
 * Halation, Lantern, Velvet Echo, Polymeter. Control indices follow tools/boutique/pedals.py. */
#include "zb.h"
#include "dsp.h"
#include <stdlib.h>

/* ============================================================ Aurora Field (soundscape reverb, resonant filter in the tails) */
typedef struct {
    fdn_t rv; svf_t fl, fr; svfc_t cl, cr; env_t env; float lph, bend, ctr;
    ps_t psl, psr; op_t lol, lor; float hl, hr; int hc, cc;
} aurora_t;
static const float AU_V[8][6] = {   /* size, rt multiplier, damping Hz, mod samples, mod Hz, predelay ms */
    {0.55f, 0.45f, 6500, 2, 0.6f, 4}, {1.3f, 1.0f, 5200, 3, 0.5f, 18}, {0.9f, 0.9f, 9500, 2, 0.8f, 0}, {2.7f, 1.6f, 4200, 4, 0.3f, 38},
    {1.6f, 1.2f, 1700, 2, 0.4f, 10}, {1.4f, 1.0f, 5600, 14, 1.1f, 14}, {1.9f, 1.3f, 4000, 6, 0.4f, 120}, {3.0f, 2.4f, 3400, 10, 0.2f, 60}};
static void aurora_init(void *st, zb_ctx_t *c) { aurora_t *a = st; (void)c; fdn_init(&a->rv); a->bend = 1.0f; }
static void aurora_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    aurora_t *a = st;
    float len = zv(c, 0), fq = zv(c, 1), mix = zv(c, 3), fmix = zv(c, 5);
    int mode = zo(c, 2), v = zo(c, 4), stretch = c->fs[0];
    const float *V = AU_V[v];
    float rt = V[1] * expmap(0.4f, 12.0f, len) * (stretch ? 2.0f : 1.0f);
    fdn_set(&a->rv, V[0], rt > 40 ? 40 : rt, V[2], V[3], V[4], V[5]);
    a->rv.diff = v == 6 ? 0.78f : 0.7f;
    float dg, wg; mix_law(mix, &dg, &wg); wg *= 0.9f;
    float glide = 1.0f / (expmap(0.15f, 4.0f, len) * SR);   /* Stretch's bend speed follows LENGTH */
    float lrate = expmap(0.03f, 6.0f, fq), att = op_coef(250), rel = op_coef(5), lo = op_coef(5000);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        float e = env_run(&a->env, x, att, rel);
        float yl, yr; fdn_run(&a->rv, L[i], R[i], &yl, &yr);
        /* the filter's frequency: by hand (left and right move apart), by the picking, or by the LFO (with a pan) */
        float pan = 0;
        if (--a->cc <= 0) {
            a->cc = 8;
            float fL, fR;
            if (mode == 0) { fL = expmap(120, 9000, fq); fR = expmap(120, 9000, 1.0f - fq); }
            else if (mode == 1) { float o = clampf(e * fq * 60.0f, 0, 6); fL = 160.0f * powf(2.0f, o); fR = fL * 1.25f; }
            else { fL = expmap(200, 6000, 0.5f + 0.5f * fsin01(a->lph)); fR = expmap(200, 6000, 0.5f - 0.5f * fsin01(a->lph)); }
            svf_set(&a->cl, fL, 3.5f); svf_set(&a->cr, fR, 3.5f);
        }
        if (mode == 2) { a->lph += lrate / SR; if (a->lph >= 1) a->lph -= 1; pan = 0.6f * fsin01(a->lph); }
        float fl = svf_lp(&a->fl, &a->cl, yl), fr = svf_lp(&a->fr, &a->cr, yr);
        yl = yl + (fl - yl) * fmix; yr = yr + (fr - yr) * fmix;
        if (pan != 0) { float gl = 1.0f - pan, gr = 1.0f + pan; yl *= gl; yr *= gr; }
        /* Stretch: half-rate grit and a bend down an octave; it comes back up when Stretch goes off */
        float tgt = stretch ? 0.5f : 1.0f;
        a->bend += (tgt - a->bend) * glide * 4.0f;
        if (stretch || a->bend < 0.995f) {
            if (++a->hc >= 2) { a->hc = 0; a->hl = yl; a->hr = yr; }
            float sl = op_lp(&a->lol, stretch ? a->hl : yl, lo), sr = op_lp(&a->lor, stretch ? a->hr : yr, lo);
            yl = ps_run(&a->psl, sl, a->bend, 2400); yr = ps_run(&a->psr, sr, a->bend, 2400);
        }
        L[i] = L[i] * dg + yl * wg; R[i] = R[i] * dg + yr * wg;
    }
}
const zb_impl_t ZBI_aurora = {sizeof(aurora_t), aurora_init, aurora_run};

/* ============================================================ Mothlight (8-mode modulated delay) */
#define MO_LEN 131072
typedef struct { float buf[MO_LEN]; dl_t d; float tsm, lph; rev_t rv; ps_t ps; svf_t sv; svfc_t sc; op_t haze; int cc; } moth_t;
static void moth_init(void *st, zb_ctx_t *c) { moth_t *m = st; dl_init(&m->d, m->buf, MO_LEN); m->tsm = ms2s(zv(c, 0)); }
static void moth_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    moth_t *m = st;
    float tt = ms2s(zv(c, 0)), fb = zv(c, 1) * 1.05f, mix = zv(c, 3), mod = zv(c, 4);
    int mode = zo(c, 2);
    int filt = mode < 4, rev = mode >= 2 && mode <= 5, oct = mode == 1 || mode == 3 || mode == 4 || mode == 6;
    float rate = 0.15f + 3.5f * mod * mod, hz = op_coef(6000);
    float dg, wg; mix_law(mix, &dg, &wg);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        m->tsm += (tt - m->tsm) * 0.0006f;
        float y = rev ? rev_run(&m->rv, &m->d, m->tsm) : dl_read(&m->d, m->tsm);
        if (oct) y = ps_run(&m->ps, y, 2.0f, 1800);
        m->lph += rate / SR; if (m->lph >= 1) m->lph -= 1;
        float l = 0.5f + 0.5f * fsin01(m->lph);
        if (filt) {
            if (--m->cc <= 0) { m->cc = 8; svf_set(&m->sc, 3800.0f * powf(2.0f, -mod * 3.2f * l), 1.4f); }
            y = svf_lp(&m->sv, &m->sc, y);
        } else y *= 1.0f - mod * l;
        y = op_lp(&m->haze, y, hz);
        dl_push(&m->d, x + sat(y * fb));
        L[i] = L[i] * dg + y * wg; R[i] = R[i] * dg + y * wg;
    }
}
const zb_impl_t ZBI_moth = {sizeof(moth_t), moth_init, moth_run};

/* ============================================================ Skipframe (glitch / stutter delay) */
#define SK_LEN 65536
#define SK_LOOP 20000
typedef struct {
    float buf[SK_LEN], loop[SK_LOOP]; dl_t d; float tsm;
    int active, pos, len, reps, timer; float hold; int hc; uint32_t seed;
} skip_t;
static void skip_init(void *st, zb_ctx_t *c) { skip_t *s = st; dl_init(&s->d, s->buf, SK_LEN); s->tsm = ms2s(zv(c, 4)); s->seed = 0x5eed1234u; s->timer = 4000; }
static void skip_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    skip_t *s = st;
    float fb = zv(c, 0) * 0.95f, ghost = zv(c, 1), cuts = zv(c, 2), mix = zv(c, 3), tt = ms2s(zv(c, 4));
    int hold = 1 + (int)(ghost * ghost * 15.0f);
    float q = ghost > 0.5f ? powf(2.0f, 12.0f - 14.0f * (ghost - 0.5f)) : 0;
    int latch = cuts > 0.92f;
    float dg, wg; mix_eqp(mix, &dg, &wg); dg *= 1.0f; wg *= 1.2f;
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        s->tsm += (tt - s->tsm) * 0.001f;
        float y = dl_read(&s->d, s->tsm);
        if (!s->active && cuts > 0.04f && --s->timer <= 0) {   /* a skip: copy a slice of the repeats and play it over */
            float lm = cuts < 0.6f ? lerpf(25, 90, cuts / 0.6f) : lerpf(90, 380, (cuts - 0.6f) / 0.4f);
            s->len = (int)clampf(ms2s(lm * (0.7f + 0.6f * urand(&s->seed))), 256, SK_LOOP - 1);
            for (int k = 0; k < s->len; k++) s->loop[k] = dl_read(&s->d, s->tsm + (float)(s->len - k));
            s->reps = 2 + (int)(urand(&s->seed) * (2.0f + cuts * 10.0f));
            s->pos = 0; s->active = 1;
        }
        if (s->active) {
            float f = 1.0f; int fz = 88;   /* 2 ms fades at the slice's ends */
            if (s->pos < fz) f = (float)s->pos / fz; else if (s->len - s->pos < fz) f = (float)(s->len - s->pos) / fz;
            y = y * (1.0f - f) + s->loop[s->pos] * f;
            if (++s->pos >= s->len) {
                s->pos = 0;
                if (!latch && --s->reps <= 0) { s->active = 0; s->timer = (int)(SR * expmap(1.6f, 0.15f, cuts) * (0.5f + urand(&s->seed))); }
            }
        }
        dl_push(&s->d, x + sat(y * fb));
        if (++s->hc >= hold) { s->hc = 0; s->hold = y; }   /* GHOST: the repeats at a lower sample rate */
        float w = s->hold;
        if (q > 0) w = floorf(w * q + 0.5f) / q;
        L[i] = L[i] * dg + w * wg; R[i] = R[i] * dg + w * wg;
    }
}
const zb_impl_t ZBI_skip = {sizeof(skip_t), skip_init, skip_run};

/* ============================================================ Tempest Wall (distortion + reverb) */
#define TW_REV 65536
typedef struct {
    fdn_t rv; ps_t psl, psr; float rbuf[TW_REV]; dl_t rd; rev_t rr;
    op_t hp, pre; bq_t t1l, t1r, t2l, t2r, prl, prr; bqc_t t1, t2, pc; float sus; int tone_set;
} tempest_t;
static void tempest_init(void *st, zb_ctx_t *c) { tempest_t *t = st; (void)c; fdn_init(&t->rv); dl_init(&t->rd, t->rbuf, TW_REV); t->tone_set = -1; }
static inline float tw_dist(tempest_t *t, float x, float d) {
    if (d < 0.01f) return x;
    float g = expmap(1.5f, 380.0f, d);
    float y = sat(op_hp(&t->hp, x, 0.014f) * g);
    y = op_lp(&t->pre, y, 0.5f);
    y = asym(2.5f * y, 0.2f) * 0.55f;
    float k = clampf(d * 5.0f, 0, 1);
    return x * (1.0f - k) + y * k;
}
static void tempest_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    tempest_t *t = st;
    float dist = zv(c, 0), mix = zv(c, 1), vol = zv(c, 2);
    int tone = zo(c, 3), dec = zo(c, 4), order = zo(c, 5), prog = zo(c, 6), mod = zo(c, 7);
    if (tone != t->tone_set) {
        t->tone_set = tone;
        static const float lp[3] = {5200, 2300, 9500};
        bq_lp(&t->t1, lp[tone], 0.7f); bq_lp(&t->t2, lp[tone] * 1.4f, 0.6f); bq_peak(&t->pc, 3000, 0.8f, tone == 2 ? 4.0f : 0.0f);
    }
    static const float rt[3] = {2.0f, 4.5f, 12.0f}, dmp[3] = {4500, 2400, 8000}, md[3] = {0, 7, 12}, mr[3] = {0, 0.55f, 0.75f};
    float tgt = c->fs[0] ? 1.0f : 0.0f;
    t->sus += (tgt - t->sus) * (128.0f / SR);   /* ~1 s ramp each way */
    float r60 = rt[dec] + t->sus * t->sus * (300.0f - rt[dec]);
    fdn_set(&t->rv, 2.3f, r60, dmp[tone], md[mod] + 1.5f, mr[mod] > 0 ? mr[mod] : 0.3f, 12);
    float rfb = 0.3f + 0.25f * dec + 0.3f * t->sus;
    float dg, wg; mix_eqp(mix, &dg, &wg); wg *= 1.1f;
    float out = (2.2f * vol * vol + 0.2f * vol) * 0.22f;
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        if (order == 0) x = tw_dist(t, x, dist);
        float yl, yr; fdn_run(&t->rv, x, x, &yl, &yr);
        if (prog == 1) { yl = ps_run(&t->psl, yl, 0.5f, 2600); yr = ps_run(&t->psr, yr, 0.5f, 2600); }
        else if (prog == 2) {
            float m = 0.5f * (yl + yr);
            float rv = rev_run(&t->rr, &t->rd, 0.65f * SR);
            dl_push(&t->rd, m + rv * rfb);
            yl = yr = rv * 1.3f;
        }
        float ol = x * dg + yl * wg, orr = x * dg + yr * wg;
        if (order == 1) { float m = tw_dist(t, 0.5f * (ol + orr), dist); float sd = 0.5f * (ol - orr); ol = m + sd * 0.3f; orr = m - sd * 0.3f; }
        ol = bq_run(&t->t1l, &t->t1, ol); orr = bq_run(&t->t1r, &t->t1, orr);
        ol = bq_run(&t->t2l, &t->t2, ol); orr = bq_run(&t->t2r, &t->t2, orr);
        if (tone == 2) { ol = bq_run(&t->prl, &t->pc, ol); orr = bq_run(&t->prr, &t->pc, orr); }
        L[i] = ol * out; R[i] = orr * out;
    }
}
const zb_impl_t ZBI_tempest = {sizeof(tempest_t), tempest_init, tempest_run};

/* ============================================================ Tidepool (multi-voice chorus) */
typedef struct { float buf[8192]; dl_t d; float ph, ramp, deep; rnd_t rn[3]; svf_t fl, fr; svfc_t fc; float fbv; int fmode; uint32_t seed; } tide_t;
static void tide_init(void *st, zb_ctx_t *c) { tide_t *t = st; (void)c; dl_init(&t->d, t->buf, 8192); t->seed = 0xabcd1357u; t->fmode = -1; }
static void tide_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    tide_t *t = st;
    float fb = zv(c, 0), rate = zv(c, 1), depth = zv(c, 2);
    int filt = zo(c, 3), mode = zo(c, 4), vibe = zo(c, 5);
    t->ramp += ((c->fs[0] ? 1.0f : 0.0f) - t->ramp) * (128.0f / (2.0f * SR));
    t->deep += ((c->fs[1] ? 1.0f : 0.0f) - t->deep) * (128.0f / (0.3f * SR));
    rate *= 1.0f + 2.0f * t->ramp;
    depth = depth + (1.0f - depth) * t->deep;
    if (filt != t->fmode) { t->fmode = filt; if (filt == 1) svf_set(&t->fc, 900, 0.8f); else if (filt == 2) svf_set(&t->fc, 650, 0.7f); }
    float base, dep, fbg; int nv = mode == 0 ? 2 : 3;
    if (mode == 0) { base = ms2s(1.0f); dep = ms2s(4.0f) * depth; fbg = fb * 0.9f; }
    else { base = ms2s(mode == 1 ? 9.0f : 8.0f); dep = ms2s(mode == 1 ? 6.0f : 7.0f) * depth; fbg = fb * 0.6f; }
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        t->ph += rate / SR; if (t->ph >= 1) t->ph -= 1;
        float v[3] = {0, 0, 0};
        for (int k = 0; k < nv; k++) {
            float l;
            if (mode == 2) l = rnd_run(&t->rn[k], rate * (0.7f + 0.3f * k), 1.0f, &t->seed);
            else if (mode == 0) { float p = t->ph + k * 0.27f; p = fracf(p); l = tri01(powf(p, 1.3f)); }   /* uneven, flanger-like */
            else l = tri01(t->ph + k / 3.0f);
            v[k] = dl_read(&t->d, base + dep * (0.5f + 0.5f * l) + k * 9.0f);
        }
        float wl, wr;
        if (nv == 2) { wl = v[0]; wr = v[1]; } else { wl = v[0] + 0.5f * v[1]; wr = v[2] + 0.5f * v[1]; wl *= 0.67f; wr *= 0.67f; }
        float fbs = 0.5f * (wl + wr);
        dl_push(&t->d, x + sat(fbs * fbg));
        if (filt == 1) { wl = svf_mode(&t->fl, &t->fc, wl, 1) * 1.5f; wr = svf_mode(&t->fr, &t->fc, wr, 1) * 1.5f; }
        else if (filt == 2) { wl = svf_mode(&t->fl, &t->fc, wl, 2) * 1.2f; wr = svf_mode(&t->fr, &t->fc, wr, 2) * 1.2f; }
        if (vibe) { L[i] = wl; R[i] = wr; }
        else { L[i] = 0.7f * (L[i] + wl); R[i] = 0.7f * (R[i] + wr); }
    }
}
const zb_impl_t ZBI_tidepool = {sizeof(tide_t), tide_init, tide_run};

/* ============================================================ Halation (shoegaze plate: chorus, octave and clean paths into the reverb) */
typedef struct { fdn_t rv; float cbuf[4096]; dl_t cd; ps_t ps; float ph; } halation_t;
static void halation_init(void *st, zb_ctx_t *c) { halation_t *h = st; (void)c; fdn_init(&h->rv); dl_init(&h->cd, h->cbuf, 4096); h->rv.diff = 0.75f; }
static void halation_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    halation_t *h = st;
    float sym = zv(c, 0), mod = zv(c, 1), verb = zv(c, 2), mix = zv(c, 3), vol = zv(c, 4);
    fdn_set(&h->rv, 1.25f, expmap(0.8f, 18.0f, verb), 6500, 3 + mod * 10, 0.25f + mod, 8);
    float pre = 0.5f + 1.5f * vol, rate = 0.1f + 4.0f * mod * mod, dep = ms2s(4.0f);
    float dg, wg; mix_eqp(mix, &dg, &wg); wg *= 1.05f;
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]) * pre;
        x = x > 0.8f || x < -0.8f ? sat(x) : x;
        h->ph += rate / SR; if (h->ph >= 1) h->ph -= 1;
        dl_push(&h->cd, x);
        float ch = 0;
        for (int k = 0; k < 3; k++) ch += dl_read(&h->cd, ms2s(7.0f) + dep * (0.5f + 0.5f * fsin01(h->ph + k / 3.0f)));
        ch *= 0.33f;
        float oc = ps_run(&h->ps, x, 2.0f, 1600) * sym * 1.3f;
        float in = 0.5f * x + 0.6f * ch + oc;
        float yl, yr; fdn_run(&h->rv, in, in, &yl, &yr);
        L[i] = (L[i] * pre * dg + yl * wg) * 0.75f; R[i] = (R[i] * pre * dg + yr * wg) * 0.75f;
    }
}
const zb_impl_t ZBI_halation = {sizeof(halation_t), halation_init, halation_run};

/* ============================================================ Lantern (grain cloud, grain verb, forward/reverse verb) */
#define LA_LEN 131072
typedef struct { float pos, len, age; } grain_t;
typedef struct {
    float buf[LA_LEN]; dl_t d; fdn_t rv; float rbuf[LA_LEN]; dl_t rd; rev_t rr;
    grain_t g[2]; op_t ll, lr; float mom, fbs; uint32_t seed;
} lantern_t;
static void lantern_init(void *st, zb_ctx_t *c) {
    lantern_t *l = st; (void)c;
    dl_init(&l->d, l->buf, LA_LEN); dl_init(&l->rd, l->rbuf, LA_LEN); fdn_init(&l->rv); l->seed = 0x77aa11u;
    l->g[0].len = l->g[1].len = 4000; l->g[1].age = 2000;
}
static inline float la_grains(lantern_t *l, float glen, float rate) {
    float out = 0;
    for (int k = 0; k < 2; k++) {
        grain_t *g = &l->g[k];
        if (g->age >= g->len) {   /* a new grain: somewhere in the last second and a bit, far enough back to play at its speed */
            g->len = glen; g->age = 0;
            float back = glen * (rate > 1 ? rate : 1) + SR * (0.05f + 1.1f * urand(&l->seed));
            g->pos = back;
        }
        float w = fsin01(g->age / g->len * 0.5f);
        out += dl_read(&l->d, g->pos) * w * w;
        g->pos -= rate - 1.0f;   /* the read point moves at the playback speed while the line moves on */
        if (g->pos < 2) g->pos = 2;
        g->age += 1.0f;
    }
    return out;
}
static void lantern_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    lantern_t *l = st;
    float decay = zv(c, 0), filt = zv(c, 1), mix = zv(c, 2), xg = zv(c, 3), stretch = zv(c, 4);
    int mode = zo(c, 5);
    l->mom += ((c->fs[0] ? 1.0f : 0.0f) - l->mom) * (128.0f / (1.5f * SR));
    stretch = lerpf(stretch, 0.5f, l->mom); decay = lerpf(decay, 0.97f, l->mom);
    float glen = ms2s(expmap(20.0f, 450.0f, xg)), lp = op_coef(expmap(300.0f, 14000.0f, filt));
    fdn_set(&l->rv, 1.7f, expmap(1.0f, 20.0f, decay), 5000, 6, 0.3f, 10);
    float seg = SR * expmap(0.15f, 1.5f, (logf(stretch) - logf(0.5f)) / logf(4.0f));
    float dg, wg; mix_eqp(mix, &dg, &wg);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        float wl, wr;
        if (mode == 0) {
            float gr = la_grains(l, glen, stretch);
            dl_push(&l->d, x + sat(gr * decay * 0.92f));
            float yl, yr; fdn_run(&l->rv, gr * 0.15f, gr * 0.15f, &yl, &yr);
            wl = gr + yl; wr = gr + yr;
        } else if (mode == 1) {
            float yl, yr; fdn_run(&l->rv, x, x, &yl, &yr);
            dl_push(&l->d, 0.5f * (yl + yr));
            float gr = la_grains(l, glen, stretch);
            wl = 0.6f * yl + gr; wr = 0.6f * yr + gr;
        } else {
            float yl, yr; fdn_run(&l->rv, x, x, &yl, &yr);
            float rv = rev_run(&l->rr, &l->rd, seg);
            dl_push(&l->rd, 0.5f * (yl + yr) + rv * xg * 0.85f);
            wl = 0.45f * yl + rv; wr = 0.45f * yr + rv;
        }
        wl = op_lp(&l->ll, wl, lp); wr = op_lp(&l->lr, wr, lp);
        L[i] = L[i] * dg + wl * wg; R[i] = R[i] * dg + wr * wg;
    }
}
const zb_impl_t ZBI_lantern = {sizeof(lantern_t), lantern_init, lantern_run};

/* ============================================================ Velvet Echo (tape-voiced modulated delay) */
#define VE_LEN 131072
typedef struct { float buf[VE_LEN]; dl_t d; float tsm, ph, ph2; op_t a, b; rnd_t rn; uint32_t seed; } velvet_t;
static float ve_time(zb_ctx_t *c) { return ms2s(zo(c, 4) ? expmap(120, 2200, zv(c, 0)) : expmap(25, 350, zv(c, 0))); }
static void velvet_init(void *st, zb_ctx_t *c) { velvet_t *v = st; dl_init(&v->d, v->buf, VE_LEN); v->tsm = ve_time(c); v->seed = 0x1234567u; }
static void velvet_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    velvet_t *v = st;
    float tt = ve_time(c), regen = zv(c, 1) * 1.12f, depth = zv(c, 2), blend = zv(c, 3);
    int fast = zo(c, 5);
    float lp = op_coef(3300), dg, wg; mix_eqp(blend, &dg, &wg); wg *= 1.1f;
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        v->tsm += (tt - v->tsm) * 0.00025f;   /* a tape-like glide when the time moves */
        float m;
        if (!fast) {   /* slow and lopsided, with a little drift */
            v->ph += 0.55f / SR; if (v->ph >= 1) v->ph -= 1;
            m = fsin01(v->ph + 0.12f * fsin01(v->ph)) + 0.3f * rnd_run(&v->rn, 0.7f, 1.0f, &v->seed);
            m *= 1.0f + 29.0f * depth * depth;
        } else {
            v->ph += 4.6f / SR; if (v->ph >= 1) v->ph -= 1;
            v->ph2 += 11.0f / SR; if (v->ph2 >= 1) v->ph2 -= 1;
            m = (fsin01(v->ph) + 0.4f * fsin01(v->ph2)) * (0.5f + 7.5f * depth * depth);
        }
        float y = dl_read(&v->d, v->tsm + 32.0f + m);
        y = op_lp(&v->b, op_lp(&v->a, y, lp), lp);
        dl_push(&v->d, x + sat(y * regen));
        L[i] = L[i] * dg + y * wg; R[i] = R[i] * dg + y * wg;
    }
}
const zb_impl_t ZBI_velvet = {sizeof(velvet_t), velvet_init, velvet_run};

/* ============================================================ Polymeter (four modulators on one tempo) */
typedef struct { float buf[4096]; dl_t d; double beat; float ap[6], fbv; svf_t fl, fr; svfc_t fc; int cc; } poly_t;
static const float PO_DIV[10] = {0, 4.0f, 2.0f, 1.5f, 1.0f, 2.0f / 3.0f, 0.75f, 0.5f, 1.0f / 3.0f, 0.25f};   /* beats per cycle; 0 off */
static void poly_init(void *st, zb_ctx_t *c) { poly_t *p = st; (void)c; dl_init(&p->d, p->buf, 4096); }
static inline float po_lfo(double beat, int div, int shape) {
    if (!div) return 0;
    double ph = beat / PO_DIV[div]; ph -= floor(ph);
    return lfo_shape((float)ph, shape == 3 ? 3 : shape);
}
static void poly_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    poly_t *p = st;
    float vol = zv(c, 0), bpm = zv(c, 1);
    if (zo(c, 2) == 1 && c->host_bpm > 20) bpm = c->host_bpm;
    int mt = zo(c, 3), md = zo(c, 4), ms = zo(c, 7), td = zo(c, 8), ts = zo(c, 10), pd = zo(c, 11), pshp = zo(c, 13);
    int fd = zo(c, 14), ft = zo(c, 16), fsh = zo(c, 17);
    float mdep = zv(c, 5), mfb = zv(c, 6), tdep = zv(c, 9), pdep = zv(c, 12), res = zv(c, 15);
    float q = 0.7f + res * res * 9.0f, out = 2.4f * vol;
    double inc = bpm / 60.0 / SR;
    for (int i = 0; i < n; i++) {
        float l = L[i], r = R[i];
        p->beat += inc;
        if (md) {   /* MOD: flanger, chorus, vibrato or phaser (mono into the line, stereo out) */
            float lf = 0.5f + 0.5f * po_lfo(p->beat, md, ms);
            float x = 0.5f * (l + r), y;
            if (mt == 3) {
                float fc = expmap(180.0f, 4200.0f, lf * mdep + (1 - mdep) * 0.3f);
                float a = (1.0f - PI_F * fc / SR) / (1.0f + PI_F * fc / SR);
                float s = x + p->fbv * mfb * 0.85f;
                for (int k = 0; k < 6; k++) { float o = a * s + p->ap[k]; p->ap[k] = s - a * o; s = o; }
                p->fbv = s; y = 0.5f * (x + s);
                l = y; r = y;
            } else {
                float dms = mt == 0 ? 0.5f + lf * mdep * 6.0f : mt == 1 ? 8.0f + lf * mdep * 12.0f : 2.0f + lf * mdep * 6.0f;
                float tap = dl_read(&p->d, ms2s(dms));
                dl_push(&p->d, x + (mt == 0 ? sat(tap * mfb * 0.9f) : 0));
                if (mt == 2) { l = r = tap; }
                else { l = 0.5f * (l + tap) * 1.3f; r = 0.5f * (r + tap) * 1.3f; }
            }
        }
        if (td) { float g = 1.0f - tdep * (0.5f - 0.5f * po_lfo(p->beat, td, ts)); l *= g; r *= g; }
        if (pd) { float pp = pdep * po_lfo(p->beat, pd, pshp); float a = (pp + 1.0f) * 0.125f; l *= 1.4142f * fcos01(a); r *= 1.4142f * fsin01(a); }
        if (fd) {
            if (--p->cc <= 0) { p->cc = 8; svf_set(&p->fc, expmap(250.0f, 7000.0f, 0.5f + 0.5f * po_lfo(p->beat, fd, fsh)), q); }
            l = svf_mode(&p->fl, &p->fc, l, ft == 0 ? 0 : ft == 1 ? 2 : 1); r = svf_mode(&p->fr, &p->fc, r, ft == 0 ? 0 : ft == 1 ? 2 : 1);
            if (ft == 2) { l *= 1.4f; r *= 1.4f; }
        }
        L[i] = l * out; R[i] = r * out;
    }
    if (p->beat > 1e6) p->beat = fmod(p->beat, 48.0);
}
const zb_impl_t ZBI_poly = {sizeof(poly_t), poly_init, poly_run};
