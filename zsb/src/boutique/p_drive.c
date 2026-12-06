/* p_drive.c -- Z-Boutique's drives, fuzzes, amp, synth, filters and dynamics: Voltaic IV, Hearth, Granite, Parlor,
 * Roadhouse, Twin Reel, Daybreak, Two-Head, Twin Tide, Pulsar, Varimu. Control indices follow tools/boutique/pedals.py. */
#include "zb.h"
#include "dsp.h"

/* ============================================================ Voltaic IV (four-voice monophonic guitar synth) */
typedef struct {
    trk_t trk; env_t env; float f0s, ph[4], amp[4], prev_env; int refr;
    svf_t fl; svfc_t fc; float sh; float shph; int cc;
    float cbuf[4096]; dl_t cd; float cph; op_t bh, pre; uint32_t seed;
} voltaic_t;
static void voltaic_init(void *st, zb_ctx_t *c) { voltaic_t *v = st; (void)c; dl_init(&v->cd, v->cbuf, 4096); v->seed = 0x2468aceu; }
static void voltaic_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    voltaic_t *v = st;
    float gain = expmap(0.5f, 8.0f, zv(c, 0)), flux = zv(c, 1), dry = zv(c, 2);
    static const float P1[3] = {1, 2, 4}, DN[3] = {0.5f, 0.25f, 0.125f}, P2[3] = {0.5f, 1.4983f, 1.5874f};
    float m1 = P1[zo(c, 3)], m2 = m1 * DN[zo(c, 6)], m3 = P2[zo(c, 9)], m4 = m3 * DN[zo(c, 12)];
    float mul[4] = {m1, m2, m3, m4};
    float lvl[4] = {zv(c, 5), zv(c, 8), zv(c, 11), zv(c, 14)}, dec[4];
    for (int k = 0; k < 4; k++) { float d = zv(c, 4 + 3 * k); dec[k] = d < 0.02f ? 0 : expf(-1.0f / (expmap(0.05f, 3.0f, (d - 0.02f) / 0.98f) * SR)); }
    int sh_mode = zo(c, 15) == 0; float freq = expmap(80.0f, 2400.0f, zv(c, 16)), vel = zv(c, 17);
    int bright = zo(c, 18); float cdep = zv(c, 19), cmix = zv(c, 20);
    int syn = c->fs[0], fon = c->fs[1], con = c->fs[2];
    float glide = 1.0f - expf(-1.0f / ((0.0005f + flux * flux * 0.6f) * SR));
    float att = op_coef(300), rel = op_coef(10);
    float crate = bright ? 1.6f : 0.55f, cd = ms2s(bright ? 1.4f : 3.2f) * (0.3f + cdep), cbase = ms2s(bright ? 5.0f : 8.0f);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]), g = x * gain;
        float hz = trk_run(&v->trk, g);
        float e = env_run(&v->env, g, att, rel);
        if (--v->refr < 0 && e > v->prev_env * 1.5f + 0.01f) { for (int k = 0; k < 4; k++) v->amp[k] = 1.0f; v->refr = (int)(0.06f * SR); }
        v->prev_env = v->prev_env * 0.995f + e * 0.005f;
        float gate = clampf((e - 0.004f) * 25.0f, 0, 1);
        if (hz > 0) { if (v->f0s <= 0) v->f0s = hz; v->f0s += (hz - v->f0s) * glide; }
        float s = 0;
        if (syn && v->f0s > 0) {
            float lev = clampf(e * 3.0f, 0, 1);
            for (int k = 0; k < 4; k++) {
                float f = v->f0s * mul[k], dt = f / SR;
                if (dt > 0.45f) dt = 0.45f;
                v->ph[k] += dt; if (v->ph[k] >= 1) v->ph[k] -= 1;
                float a = dec[k] > 0 ? (v->amp[k] *= dec[k]) * gate : lev * gate;
                float w = k == 2 ? osc_saw(v->ph[k], dt) : osc_sqr(v->ph[k], dt);
                s += w * a * lvl[k];
            }
            s *= 0.16f;
        }
        float y = syn ? s + x * dry * 1.2f : x;
        if (fon) {
            if (--v->cc <= 0) {
                v->cc = 8;
                float o;
                if (sh_mode) { v->shph += 7.0f * 8.0f / SR; if (v->shph >= 1) { v->shph -= 1; v->sh = urand(&v->seed); } o = v->sh * vel * 5.5f; }
                else o = clampf(e * 5.0f, 0, 1) * vel * 6.5f;
                svf_set(&v->fc, clampf(freq * powf(2.0f, o), 40, 14000), 4.5f);
            }
            y = svf_lp(&v->fl, &v->fc, y) * 1.15f;
        }
        float ol = y, orr = y;
        if (con) {
            dl_push(&v->cd, y);
            v->cph += crate / SR; if (v->cph >= 1) v->cph -= 1;
            float a = dl_read(&v->cd, cbase + cd * (0.5f + 0.5f * tri01(v->cph)));
            float b = dl_read(&v->cd, cbase + cd * (0.5f - 0.5f * tri01(v->cph)));
            if (bright) { a += 0.6f * op_hp(&v->bh, a, 0.33f); }
            ol = y * (1.0f - 0.5f * cmix) + a * cmix * 0.8f; orr = y * (1.0f - 0.5f * cmix) + b * cmix * 0.8f;
        }
        L[i] = ol; R[i] = orr;
    }
}
const zb_impl_t ZBI_voltaic = {sizeof(voltaic_t), voltaic_init, voltaic_run};

/* ============================================================ Hearth (fuzz driver) */
typedef struct { op_t hp; bq_t pk, l1, l2; bqc_t cpk, cl; } hearth_t;
static void hearth_init(void *st, zb_ctx_t *c) { hearth_t *h = st; (void)c; bq_peak(&h->cpk, 800, 0.8f, 6); bq_lp(&h->cl, 4800, 0.7f); }
static void hearth_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    hearth_t *h = st;
    float lvl = zv(c, 0), drv = zv(c, 1);
    float g = expmap(1.5f, 140.0f, drv), fz = clampf((drv - 0.35f) / 0.65f, 0, 1), out = (2.4f * lvl * lvl + 0.1f) * 0.5f;
    float norm = 1.0f / (0.35f + 0.65f * sat(g * 0.08f));
    for (int i = 0; i < n; i++) {
        float x = op_hp(&h->hp, 0.5f * (L[i] + R[i]), 0.009f);
        x = bq_run(&h->pk, &h->cpk, x);
        float a = sat(g * x);
        float b = asym(3.0f * a, 0.3f) * 0.8f;
        float y = (a * (1.0f - fz) + b * fz) * 0.55f * norm;
        y = bq_run(&h->l2, &h->cl, bq_run(&h->l1, &h->cl, y));
        L[i] = R[i] = y * out;
    }
}
const zb_impl_t ZBI_hearth = {sizeof(hearth_t), hearth_init, hearth_run};

/* ============================================================ Granite (high-gain distortion, active 3-band with a sweepable mid) */
typedef struct { op_t hp, lp1, lp2; bq_t pre, b, m, t; bqc_t cpre, cb, cm, ct; } granite_t;
static void granite_init(void *st, zb_ctx_t *c) { granite_t *g = st; (void)c; bq_peak(&g->cpre, 1200, 0.7f, 4); }
static void granite_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    granite_t *g = st;
    float drv = zv(c, 0), vol = zv(c, 1), mf = zv(c, 2), bass = zv(c, 3), mid = zv(c, 4), tre = zv(c, 5), dw = zv(c, 6);
    bq_ls(&g->cb, 120, bass); bq_peak(&g->cm, mf, 0.9f, mid); bq_hs(&g->ct, 3500, tre);
    float gain = expmap(4.0f, 600.0f, drv), out = (1.6f * vol * vol + 0.05f) * 0.55f;
    float l7 = op_coef(7000), l9 = op_coef(9000);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        float y = op_hp(&g->hp, x, 0.0156f);
        y = bq_run(&g->pre, &g->cpre, y);
        y = sat(y * gain);
        y = op_lp(&g->lp1, y, l7);
        y = sat(2.2f * y) * 0.5f;
        y = bq_run(&g->b, &g->cb, y); y = bq_run(&g->m, &g->cm, y); y = bq_run(&g->t, &g->ct, y);
        y = op_lp(&g->lp2, y, l9);
        y = y * out * dw + x * (1.0f - dw);
        L[i] = R[i] = y;
    }
}
const zb_impl_t ZBI_granite = {sizeof(granite_t), granite_init, granite_run};

/* ============================================================ Parlor (clean combo amp + 1x12 speaker) */
typedef struct { bq_t s[8]; bqc_t c[8]; dc_t dc; } parlor_t;
static void parlor_init(void *st, zb_ctx_t *c) {
    parlor_t *p = st; (void)c;
    bq_ls(&p->c[0], 120, 3); bq_peak(&p->c[1], 650, 0.7f, -5); bq_hs(&p->c[2], 2800, 4);          /* the tone stack's voicing */
    bq_hp(&p->c[3], 75, 0.7f); bq_peak(&p->c[4], 120, 1.2f, 3); bq_peak(&p->c[5], 2200, 1.5f, 3); /* the speaker */
    bq_lp(&p->c[6], 5000, 0.8f); bq_lp(&p->c[7], 6500, 0.6f);
}
static void parlor_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    parlor_t *p = st;
    float lvl = zv(c, 0), out = 4.0f * lvl * lvl + 0.05f;
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        float y = asym(x * 2.2f, 0.05f) / 2.2f * 1.6f;
        for (int k = 0; k < 3; k++) y = bq_run(&p->s[k], &p->c[k], y);
        y = sat(y * 1.2f) / 1.2f;
        y = dc_run(&p->dc, y);
        for (int k = 3; k < 8; k++) y = bq_run(&p->s[k], &p->c[k], y);
        L[i] = R[i] = y * out;
    }
}
const zb_impl_t ZBI_parlor = {sizeof(parlor_t), parlor_init, parlor_run};

/* ============================================================ Roadhouse (overdrive -> delay -> reverb) */
#define RH_LEN 32768
typedef struct { op_t hp, tl, a, b; bq_t br; bqc_t cbr; float buf[RH_LEN]; dl_t d; float tsm, ph; fdn_t rv; } road_t;
static void road_init(void *st, zb_ctx_t *c) { road_t *r = st; dl_init(&r->d, r->buf, RH_LEN); r->tsm = ms2s(zv(c, 3)); fdn_init(&r->rv); bq_hs(&r->cbr, 2000, 4); }
static void road_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    road_t *r = st;
    float gain = zv(c, 0), tone = zv(c, 1), outp = zv(c, 2), tt = ms2s(zv(c, 3)), rep = zv(c, 4) * 1.1f, mix = zv(c, 5), rev = zv(c, 6);
    int don = c->fs[0], eon = c->fs[1], ron = c->fs[2];
    float g = expmap(1.5f, 70.0f, gain), tl = op_coef(expmap(1500, 9000, tone)), dl = op_coef(2800), og = (2.0f * powf(outp, 1.5f) + 0.05f) * 0.45f;
    fdn_set(&r->rv, 1.0f, 0.8f + 2.7f * rev, 5500, 3, 0.6f, 6);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        if (don) {
            float y = op_hp(&r->hp, x, 0.0127f);
            y = bq_run(&r->br, &r->cbr, y);
            y = asym(g * y, 0.15f) * 0.5f;
            x = op_lp(&r->tl, y, tl) * og;
        }
        float ol = x, orr = x;
        if (eon) {
            r->tsm += (tt - r->tsm) * 0.0006f;
            r->ph += 0.4f / SR; if (r->ph >= 1) r->ph -= 1;
            float y = dl_read(&r->d, r->tsm + 3.0f * fsin01(r->ph) + 4.0f);
            y = op_lp(&r->b, op_lp(&r->a, y, dl), dl);
            dl_push(&r->d, x + sat(y * rep));
            ol += y * mix * 1.2f; orr += y * mix * 1.2f;
        }
        if (ron) {
            float yl, yr; fdn_run(&r->rv, ol, orr, &yl, &yr);
            ol += yl * rev * 0.9f; orr += yr * rev * 0.9f;
        }
        L[i] = ol; R[i] = orr;
    }
}
const zb_impl_t ZBI_roadhouse = {sizeof(road_t), road_init, road_run};

/* ============================================================ Twin Reel (tape saturation + doubletracker) */
#define TR_LEN 32768
typedef struct { bq_t pe, hb, lp1, lp2, tl, th; bqc_t cpe, chb, clp1, clp2, ctl, cth; float buf[TR_LEN]; dl_t d; float tsm, fb; rnd_t rn; float ph; uint32_t seed; int vset; dc_t dc; } twinreel_t;
static void twinreel_init(void *st, zb_ctx_t *c) { twinreel_t *t = st; dl_init(&t->d, t->buf, TR_LEN); t->tsm = ms2s(zv(c, 3)); t->seed = 0x13572468u; t->vset = -1; }
static void twinreel_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    twinreel_t *t = st;
    float sa = zv(c, 0), vol = zv(c, 1), tone = zv(c, 2), tt = ms2s(zv(c, 3)), wob = zv(c, 4), bl = zv(c, 5);
    int cass = zo(c, 6), type = zo(c, 7), ton = c->fs[0], don = c->fs[1];
    if (cass != t->vset) {
        t->vset = cass;
        bq_hs(&t->cpe, 3000, 3);
        if (cass) { bq_peak(&t->chb, 110, 1.0f, 3.5f); bq_lp(&t->clp1, 7500, 0.7f); bq_lp(&t->clp2, 9000, 0.6f); }
        else { bq_peak(&t->chb, 80, 1.0f, 2.5f); bq_lp(&t->clp1, 15000, 0.7f); bq_lp(&t->clp2, 18000, 0.6f); }
    }
    bq_hs(&t->cth, 1500, (tone - 0.5f) * 12.0f); bq_ls(&t->ctl, 300, (0.5f - tone) * 6.0f);
    float g = expmap(1.0f, 12.0f, sa) * (cass ? 1.5f : 1.0f), comp = 1.0f / sqrtf(g), vg = 2.0f * vol;
    float wd = wob * (2.0f + tt * 0.015f);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        if (ton) {
            float y = bq_run(&t->pe, &t->cpe, x);
            y = asym(y * g, 0.08f) * comp * 1.1f;
            y = dc_run(&t->dc, y);
            y = bq_run(&t->hb, &t->chb, y);
            y = bq_run(&t->lp2, &t->clp2, bq_run(&t->lp1, &t->clp1, y));
            y = bq_run(&t->th, &t->cth, bq_run(&t->tl, &t->ctl, y));
            x = y * vg;
        }
        float ol = x, orr = x;
        if (don) {
            t->tsm += (tt - t->tsm) * 0.0008f;
            t->ph += 6.5f / SR; if (t->ph >= 1) t->ph -= 1;
            float m = wd * (rnd_run(&t->rn, 1.1f, 1.0f, &t->seed) + 0.15f * fsin01(t->ph));
            float lag = dl_read(&t->d, t->tsm + 2.0f + wd + m);
            if (type == 2) {   /* bounce: the lag deck echoes back into itself, and sits to the right */
                dl_push(&t->d, x + sat(lag * 0.5f));
                ol = x * (1.0f - 0.6f * bl) + lag * bl * 0.45f; orr = x * (1.0f - bl) * 0.7f + lag * bl;
            } else {
                dl_push(&t->d, x);
                float s = type == 1 ? -1.0f : 1.0f, d = 1.0f - bl;
                ol = orr = (x * d + s * lag * bl) * 1.35f;
            }
        }
        L[i] = ol; R[i] = orr;
    }
}
const zb_impl_t ZBI_twinreel = {sizeof(twinreel_t), twinreel_init, twinreel_run};

/* ============================================================ Daybreak (transparent overdrive with a clean blend) */
typedef struct { op_t hp, mid, tl, tl2; } daybreak_t;
static void daybreak_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }
static void daybreak_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    daybreak_t *d = st;
    float drv = zv(c, 0), vol = zv(c, 1), tone = zv(c, 2), cln = zv(c, 3);
    float g = expmap(1.0f, 40.0f, drv), tl = op_coef(expmap(1800, 11000, tone)), og = 2.0f * powf(vol, 1.5f) + 0.05f;
    for (int i = 0; i < n; i++) {
        float x = op_hp(&d->hp, 0.5f * (L[i] + R[i]), 0.0057f);
        float mid = op_hp(&d->mid, x, 0.097f);   /* ~720 Hz: the clipping is mid-forward */
        float cl = sat((g - 1.0f) * (0.35f * x + 0.65f * mid) * 1.5f) * 0.6f;
        float y = x * 0.7f + cl;
        y = op_lp(&d->tl2, op_lp(&d->tl, y, tl), tl * 1.5f > 1 ? 1 : tl * 1.5f);
        y = y * (1.0f - cln * 0.6f) + x * cln;
        L[i] = R[i] = y * og;
    }
}
const zb_impl_t ZBI_daybreak = {sizeof(daybreak_t), daybreak_init, daybreak_run};

/* ============================================================ Two-Head (two sixties fuzzes: B splatters and dies, A buzzes and gates) */
typedef struct { op_t hpb, hpa, lpa, col, lpb; env_t eb, ea; bq_t ma; bqc_t cma; int mset; uint32_t seed; float sp; } twohead_t;
static void twohead_init(void *st, zb_ctx_t *c) { twohead_t *t = st; (void)c; t->mset = -1; t->seed = 0xfeedu; }
static void twohead_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    twohead_t *t = st;
    float fb = zv(c, 0), lb = zv(c, 1), fa = zv(c, 2), ba = zv(c, 3), la = zv(c, 5);
    int full = zo(c, 4), aon = c->fs[0], bon = c->fs[1];
    if (full != t->mset) { t->mset = full; if (full) bq_ls(&t->cma, 150, 4); else bq_hs(&t->cma, 400, 0); }
    float gb = expmap(30.0f, 300.0f, fb), starve = 1.0f - fb, ga = expmap(20.0f, 400.0f, fa);
    float ob = (2.0f * powf(lb, 1.5f) + 0.05f) * 0.4f, oa = (2.0f * powf(la, 1.5f) + 0.05f) * 0.4f, att = op_coef(400), rel = op_coef(20);
    float tha = 0.004f * (1.6f - fa), thb = 0.003f + 0.03f * starve;
    float hpa = full ? 0.0085f : 0.055f, lcol = op_coef(6000), lpb = op_coef(5000), lpa = op_coef(4200);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        if (bon) {   /* head B first */
            float h = op_hp(&t->hpb, x, 0.017f);
            float e = env_run(&t->eb, h, att, rel);
            float gate = clampf((e - thb) / (thb + 1e-4f), 0, 1);
            if (gate < 1 && urand(&t->seed) > 0.5f + 0.5f * gate) t->sp = 0; else t->sp += (1.0f - t->sp) * 0.2f;   /* the dying sputter */
            float y = asym(gb * h, 0.6f * starve) * gate * t->sp;
            x = op_lp(&t->lpb, y, lpb) * 0.5f * ob;
        }
        if (aon) {
            float h = op_hp(&t->hpa, x, hpa);
            h = bq_run(&t->ma, &t->cma, h);
            float e = env_run(&t->ea, h, att, rel);
            float gate = clampf((e - tha) / (tha + 1e-4f), 0, 1);
            float fz = op_lp(&t->lpa, sat(ga * h) * gate, lpa) * 0.55f;
            float colr = sat(op_lp(&t->col, x, lcol) * 1.3f);
            x = (colr * (1.0f - ba) + fz * ba) * oa;
        }
        L[i] = R[i] = x;
    }
}
const zb_impl_t ZBI_twohead = {sizeof(twohead_t), twohead_init, twohead_run};

/* ============================================================ Twin Tide (two moving filters) */
typedef struct { svf_t f1, f2; svfc_t c1, c2; env_t env; float ph1, ph2; rnd_t r1, r2; uint32_t seed; int cc; } twintide_t;
static void twintide_init(void *st, zb_ctx_t *c) { twintide_t *t = st; (void)c; t->seed = 0x8badf00du; }
static inline float tt_lfo(float ph, int shape, rnd_t *r, float hz, uint32_t *seed) {
    switch (shape) {
    case 0: return tri01(ph);
    case 1: return fsin01(ph);
    case 2: return sat(fsin01(ph) * 6.0f);
    case 3: return 1.0f - 2.0f * ph;
    case 4: return 2.0f * ph - 1.0f;
    default: return rnd_run(r, hz, 0.25f, seed);
    }
}
static void twintide_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    twintide_t *t = st;
    float cut1 = zv(c, 0), res1 = zv(c, 1), rate1 = zv(c, 2), sens1 = zv(c, 3), vol1 = zv(c, 4);
    float cut2 = zv(c, 7), res2 = zv(c, 8), rate2 = zv(c, 9), sens2 = zv(c, 10), vol2 = zv(c, 11);
    int sh1 = zo(c, 5), ty1 = zo(c, 6), sh2 = zo(c, 12), ty2 = zo(c, 13), sync = zo(c, 14), mx = zo(c, 15), ser = zo(c, 16);
    int on2 = c->fs[0], on1 = c->fs[1];
    float hz1 = rate1 > 0.02f ? expmap(0.05f, 15.0f, (rate1 - 0.02f) / 0.98f) : 0, hz2 = rate2 > 0.02f ? expmap(0.05f, 15.0f, (rate2 - 0.02f) / 0.98f) : 0;
    float mult = rate2 < 0.34f ? 1.0f : rate2 < 0.67f ? 2.0f : 3.0f;
    float q1 = 0.6f + res1 * res1 * 14.0f, q2 = 0.6f + res2 * res2 * 14.0f, att = op_coef(200), rel = op_coef(6);
    float l1 = 0, l2 = 0;
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        float e = clampf(env_run(&t->env, x, att, rel) * 5.0f, 0, 1);
        float r1 = mx ? hz1 * (1.0f + sens1 * e * 6.0f) : hz1, r2 = mx ? hz2 * (1.0f + sens2 * e * 6.0f) : hz2;
        t->ph1 += r1 / SR; if (t->ph1 >= 1) t->ph1 -= floorf(t->ph1);
        if (sync && hz1 > 0) t->ph2 = fracf(t->ph1 * mult); else { t->ph2 += r2 / SR; if (t->ph2 >= 1) t->ph2 -= floorf(t->ph2); }
        if (--t->cc <= 0) {
            t->cc = 8;
            l1 = hz1 > 0 ? tt_lfo(t->ph1, sh1, &t->r1, hz1 * 8.0f, &t->seed) : 0;
            l2 = (sync ? hz1 : hz2) > 0 ? tt_lfo(t->ph2, sh2, &t->r2, (sync ? hz1 * mult : hz2) * 8.0f, &t->seed) : 0;
            float o1 = l1 * 1.6f + (mx ? 0 : sens1 * e * 5.0f), o2 = l2 * 1.6f + (mx ? 0 : sens2 * e * 5.0f);
            svf_set(&t->c1, clampf(cut1 * powf(2.0f, o1), 30, 16000), q1);
            svf_set(&t->c2, clampf(cut2 * powf(2.0f, o2), 30, 16000), q2);
        }
        float p1, p2;
        if (ser) {
            p1 = on1 ? sat(svf_mode(&t->f1, &t->c1, x, ty1) * vol1 * 2.2f) : x;
            p2 = on2 ? sat(svf_mode(&t->f2, &t->c2, p1, ty2) * vol2 * 2.2f) : p1;
            L[i] = R[i] = p2;
        } else {
            p1 = on1 ? sat(svf_mode(&t->f1, &t->c1, x, ty1) * vol1 * 2.2f) : x;
            p2 = on2 ? sat(svf_mode(&t->f2, &t->c2, x, ty2) * vol2 * 2.2f) : x;
            L[i] = 0.8f * p1 + 0.2f * p2; R[i] = 0.8f * p2 + 0.2f * p1;
        }
    }
}
const zb_impl_t ZBI_twintide = {sizeof(twintide_t), twintide_init, twintide_run};

/* ============================================================ Pulsar (envelope-PWM square fuzz into an overdrive) */
typedef struct { op_t hp, lp, lp2, ohp; env_t env, slow; } pulsar_t;
static void pulsar_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }
static void pulsar_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    pulsar_t *p = st;
    float fl = zv(c, 0), sens = zv(c, 1), wid = zv(c, 2), dl = zv(c, 3), gain = zv(c, 4);
    int fon = c->fs[0], don = c->fs[1];
    float of = (1.6f * powf(fl, 1.5f) + 0.03f) * 0.5f, od = (2.0f * powf(dl, 1.5f) + 0.05f) * 0.8f, g = expmap(1.0f, 30.0f, gain);
    float att = op_coef(500), rel = op_coef(14), lp = op_coef(6000);
    for (int i = 0; i < n; i++) {
        float x = 0.5f * (L[i] + R[i]);
        if (fon) {
            float h = op_hp(&p->hp, x, 0.0113f);
            float e = env_run(&p->env, h, att, rel), pk = env_run(&p->slow, h, 0.02f, 0.00005f) + 1e-4f;
            float rel_level = clampf(e / pk, 0, 1);
            /* the comparator's threshold sets the pulse width: WIDTH where it rests, SENS how far a fading note narrows it */
            float th = clampf((wid - 0.5f) * 1.4f + sens * (1.0f - rel_level) * 1.6f, -0.95f, 1.6f);
            float sq = sat(12.0f * (h / (e * 1.6f + 1e-4f) - th));
            float gate = clampf(e * 60.0f, 0, 1) * (sens > 0.95f && rel_level < 0.35f ? 0.2f : 1.0f);
            x = op_lp(&p->lp, sq * gate, lp) * 0.35f * of;
        }
        if (don) x = op_lp(&p->lp2, sat(g * op_hp(&p->ohp, x, 0.006f)) * 0.55f, 0.55f) * od;
        L[i] = R[i] = x;
    }
}
const zb_impl_t ZBI_pulsar = {sizeof(pulsar_t), pulsar_init, pulsar_run};

/* ============================================================ Varimu (variable-mu compressor) */
typedef struct { float det, grf, grs; bq_t tl, tr; bqc_t ct; dc_t dl, dr; } varimu_t;
static void varimu_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }
static void varimu_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    varimu_t *v = st;
    float thr = zv(c, 0), outdb = zv(c, 1), tone = zv(c, 2), blend = zv(c, 3);
    bq_hs(&v->ct, 4000, (tone - 0.5f) * 16.0f);
    float tdb = -10.0f - 35.0f * thr, mk = db2g(outdb), att = 1.0f - expf(-1.0f / (0.0006f * SR));
    float rf = 1.0f - expf(-1.0f / (0.3f * SR)), rs = 1.0f - expf(-1.0f / (1.6f * SR));
    for (int i = 0; i < n; i++) {
        float l = L[i], r = R[i];
        float a = fmaxf(fabsf(l), fabsf(r));
        v->det += (a > v->det ? att : rf * 0.5f) * (a - v->det);
        float ldb = 20.0f * log10f(v->det + 1e-6f), over = ldb - tdb;
        /* a soft 12 dB knee, and a ratio that rises the further over it goes */
        float o = over < -6 ? 0 : over > 6 ? over : (over + 6) * (over + 6) / 24.0f;
        float ratio = clampf(1.5f + o / 5.0f, 1.5f, 14.0f);
        float gr = o * (1.0f - 1.0f / ratio);
        /* program-dependent release: a fast part and a slow part */
        v->grf += (gr > v->grf ? att : rf) * (gr - v->grf);
        v->grs += (gr > v->grs ? att * 0.25f : rs) * (gr - v->grs);
        float g = db2g(-(0.65f * v->grf + 0.35f * v->grs)) * mk;
        float cl = l * g, cr = r * g;
        cl += 0.06f * cl * cl; cr += 0.06f * cr * cr;     /* a touch of even harmonics */
        cl = dc_run(&v->dl, cl); cr = dc_run(&v->dr, cr);
        cl = bq_run(&v->tl, &v->ct, cl); cr = bq_run(&v->tr, &v->ct, cr);
        L[i] = l * (1.0f - blend) + cl * blend; R[i] = r * (1.0f - blend) + cr * blend;
    }
}
const zb_impl_t ZBI_varimu = {sizeof(varimu_t), varimu_init, varimu_run};
