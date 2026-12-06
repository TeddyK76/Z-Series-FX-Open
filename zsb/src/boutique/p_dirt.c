/* p_dirt.c -- Z-Boutique 2.0's boutique drives, boosts, amp-in-a-box pedals and fuzzes. Control indices follow
 * tools/boutique/pedals2.py. Mono (the sum of the inputs) to both outputs, as a pedal is. */
#include "zb.h"
#include "circ.h"

#define IMPL(name) const zb_impl_t ZBI_##name = {sizeof(name##_t), name##_init, name##_run}
#define NOINIT(name) static void name##_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }
#define LV(k) (0.5f * vol_taper(k))

typedef struct { tstage_t s[4]; eq3_t eq; lp1_t hp, lp1, lp2, tight; } amp_t;
static inline float amp_run(amp_t *a, float x, int ns, const float *g, const float *bias, float ac_cpl, float ac_mill, float ac_out) {
    float y = hp1(&a->hp, x, 0.004f);
    for (int k = 0; k < ns; k++) y = tstage(&a->s[k], y, g[k], ac_cpl, ac_mill, bias[k]);
    y = eq3(&a->eq, y);
    return lp1(&a->lp2, lp1(&a->lp1, y, ac_out), ac_out);
}
/* a simple overdrive pedal: od stage, tilt tone, level */
typedef struct { od_t od; tilt_t t; } odp_t;
static inline void odp_block(odp_t *s, const odv_t *v, float gk, float tn, float tf, float out, float *L, float *R, int n) {
    float k[3]; od_coefs(v, k); float g = od_gain(v, gk), ta = AC(tf);
    out *= od_norm(v->clip);
    for (int i = 0; i < n; i++) L[i] = R[i] = tilt(&s->t, od_run(&s->od, v, mono(L, R, i), g, k), tn, ta) * out;
}

/* ============================================================ Monarch (dual blues-breaker style drive) */
typedef struct { od_t a, b; tilt_t ta, tb; } kot_t;
NOINIT(kot)
static const odv_t KOT_V[3] = {{25, 0, 0.0f, 1.0f, 6, 9000, CL_NONE, 1.0f}, {25, 700, 0.25f, 1.5f, 40, 7000, CL_SI, 0.8f},
                               {25, 600, 0.3f, 3.0f, 160, 6000, CL_SI_ASYM, 1.0f}};
static void kot_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    kot_t *s = st;
    const odv_t *v1 = &KOT_V[zo(c, 3)], *v2 = &KOT_V[zo(c, 7)];
    float k1[3], k2[3]; od_coefs(v1, k1); od_coefs(v2, k2);
    float g1 = od_gain(v1, zv(c, 1)), g2 = od_gain(v2, zv(c, 5)), t1 = zv(c, 2), t2 = zv(c, 6);
    float o1 = LV(zv(c, 0)) * od_norm(v1->clip), o2 = LV(zv(c, 4)) * od_norm(v2->clip), af = AC(1000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (c->fs[1]) { float d = od_run(&s->b, v2, x, g2, k2); x = tilt(&s->tb, d + x * 0.25f, t2, af) * o2; }   /* side 2 feeds side 1 */
        if (c->fs[0]) { float d = od_run(&s->a, v1, x, g1, k1); x = tilt(&s->ta, d + x * 0.25f, t1, af) * o1; }
        L[i] = R[i] = x;
    }
}
IMPL(kot);

/* ============================================================ Timbre (transparent drive with bass/treble cuts) */
typedef struct { od_t od; lp1_t bc, tc; } timmy_t;
NOINIT(timmy)
static void timmy_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    timmy_t *s = st; int m = zo(c, 4);
    static const int CL[3] = {CL_SI, CL_SI_ASYM, CL_LED};
    const odv_t V = {20, 0, 0.0f, 1.3f, 45, 11000, CL[m], 0.8f};
    float k[3]; od_coefs(&V, k);
    float g = od_gain(&V, zv(c, 0)), out = LV(zv(c, 1)) * od_norm(V.clip) * 1.2f;
    float bc = zv(c, 2), ab = AC(expmap(40, 600, bc)), tc = zv(c, 3), at = AC(expmap(12000, 1800, tc));
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->bc, mono(L, R, i), ab);   /* the bass cut sits before the gain */
        float y = od_run(&s->od, &V, x, g, k) + x * 0.3f;
        L[i] = R[i] = lp1(&s->tc, y, at) * out;
    }
}
IMPL(timmy);

/* ============================================================ Zenith (dumble-style) */
typedef struct { od_t od; tilt_t t; bq_t pk; bqc_t cpk; comp_t cp; } zendrive_t;
NOINIT(zendrive)
static void zendrive_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    zendrive_t *s = st;
    float vo = zv(c, 3);
    const odv_t V = {40, 500 + 500 * (1 - vo), 0.15f, 2.0f, 110, 5500, CL_SI, 1.0f};
    bq_peak(&s->cpk, 700 + 300 * vo, 0.8f, 2 + 6 * vo);
    float k[3]; od_coefs(&V, k);
    float g = od_gain(&V, zv(c, 1)), tn = zv(c, 2), ta = AC(1100), out = LV(zv(c, 0)) * 0.95f;
    float att = AC(200), rel = AC(8);
    for (int i = 0; i < n; i++) {
        float x = bq_run(&s->pk, &s->cpk, mono(L, R, i));
        float gc = comp_gain(&s->cp, x, -20, 1.5f + 2.0f * vo, 10, att, rel);   /* the voice's sag and compression */
        L[i] = R[i] = tilt(&s->t, od_run(&s->od, &V, x * gc * 1.3f, g, k), tn, ta) * out;
    }
}
IMPL(zendrive);

/* ============================================================ Clover Honey (sweet low-mid gain OD) */
typedef struct { odp_t o; } sweethoney_t;
NOINIT(sweethoney)
static void sweethoney_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    sweethoney_t *s = st;
    static const odv_t V = {35, 800, 0.2f, 1.6f, 50, 7000, CL_SI_ASYM, 0.9f};
    odp_block(&s->o, &V, zv(c, 1), zv(c, 2), 900 + 600 * zv(c, 2), LV(zv(c, 0)), L, R, n);
}
IMPL(sweethoney);

/* ============================================================ Fixation (MOSFET overdrive, HP/LP) */
typedef struct { odp_t o; lp1_t lp; } ocd_t;
NOINIT(ocd)
static void ocd_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    ocd_t *s = st; int hp = zo(c, 3);
    const odv_t V = {hp ? 45.0f : 30.0f, 900, 0.25f, 2.0f, hp ? 260.0f : 180.0f, hp ? 7200.0f : 4500.0f, CL_FET, 1.0f};
    odp_block(&s->o, &V, zv(c, 1), zv(c, 2), 1100, LV(zv(c, 0)) * (hp ? 1.05f : 0.9f), L, R, n);
}
IMPL(ocd);

/* ============================================================ Pocket Echo (tape-preamp boost) */
typedef struct { lp1_t hp, lp, br; } epbooster_t;
NOINIT(epbooster)
static void epbooster_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    epbooster_t *s = st;
    float g = db2g(20.0f * zv(c, 0)); int br = zo(c, 1); float ab = AC(3000), al = AC(11000);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.0035f);
        if (br) x += 0.4f * hp1(&s->br, x, ab);
        float y = x * g;
        y = y > 0 ? sat(y * 0.8f) / 0.8f : sat(y * 0.95f) / 0.95f;   /* a JFET's soft, lopsided top */
        L[i] = R[i] = lp1(&s->lp, y, al);
    }
}
IMPL(epbooster);

/* ============================================================ Bluebird (BB preamp) */
typedef struct { od_t od; bq_t t, b; bqc_t ct, cb; } bbpreamp_t;
NOINIT(bbpreamp)
static void bbpreamp_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    bbpreamp_t *s = st;
    static const odv_t V = {30, 500, 0.3f, 1.5f, 70, 8000, CL_SI, 0.9f};
    bq_hs(&s->ct, 3200, kdb(zv(c, 2), 15)); bq_ls(&s->cb, 120, kdb(zv(c, 3), 15));
    float k[3]; od_coefs(&V, k); float g = od_gain(&V, zv(c, 1)), out = LV(zv(c, 0));
    for (int i = 0; i < n; i++) {
        float y = od_run(&s->od, &V, mono(L, R, i), g, k);
        L[i] = R[i] = bq_run(&s->b, &s->cb, bq_run(&s->t, &s->ct, y)) * out;
    }
}
IMPL(bbpreamp);

/* ============================================================ Bento (tube-amp preamp: clean, drive, fuzz) */
typedef struct { amp_t a; ff_t ff; } benson_t;
NOINIT(benson)
static void benson_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    benson_t *s = st; int m = zo(c, 4); float gk = zv(c, 1);
    eq3_set(&s->a.eq, kdb(zv(c, 3), 12), 120, 1.5f, 700, 0.7f, kdb(zv(c, 2), 12), 3000);
    float g[2] = {m == 0 ? expmap(0.8f, 3.0f, gk) : expmap(1.5f, 12.0f, gk), m == 0 ? 1.0f : 2.5f}, b[2] = {0.1f, 0.2f};
    float out = LV(zv(c, 0)) * (m == 0 ? 1.6f : 1.0f), cp = AC(70), ml = AC(7000), ol = AC(8000), fg = expmap(20, 200, gk);
    float ah = AC(80), al = AC(6000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (m == 2) x = ffuzz(&s->ff, x, fg, 0.5f, 0, ah, al) * 0.6f;
        L[i] = R[i] = amp_run(&s->a, x, m == 0 ? 1 : 2, g, b, cp, ml, ol) * out;
    }
}
IMPL(benson);

/* ============================================================ Saturn Ray (blackface-style low gain) */
typedef struct { amp_t a; } janray_t;
NOINIT(janray)
static void janray_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    janray_t *s = st; float gk = zv(c, 1);
    eq3_set(&s->a.eq, kdb(zv(c, 3), 10) + 1.5f, 110, -3.0f, 650, 0.6f, kdb(zv(c, 2), 10) + 2.5f, 3200);
    float g[2] = {expmap(1.0f, 7.0f, gk), 1.8f}, b[2] = {0.06f, 0.12f};
    float out = LV(zv(c, 0)) * 1.3f, cp = AC(40), ml = AC(11000), ol = AC(11000);
    for (int i = 0; i < n; i++) L[i] = R[i] = amp_run(&s->a, mono(L, R, i), 2, g, b, cp, ml, ol) * out;
}
IMPL(janray);

/* ============================================================ Amino (dual drive, green into blue) */
typedef struct { od_t g, b; tilt_t tg, tb; lp1_t bite; } protein_t;
NOINIT(protein)
static void protein_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    protein_t *s = st;
    static const odv_t VG = {30, 720, 0.0f, 2.0f, 70, 5800, CL_SI, 1.0f}, VB = {30, 500, 0.2f, 1.5f, 60, 7500, CL_SI_ASYM, 0.9f};
    float kg[3], kb[3]; od_coefs(&VG, kg); od_coefs(&VB, kb);
    float gg = od_gain(&VG, zv(c, 1)), gb = od_gain(&VB, zv(c, 4)), og = LV(zv(c, 0)), ob = LV(zv(c, 3)), tg = zv(c, 2), tb = zv(c, 5);
    int bite = zo(c, 6); float af = AC(850), ab = AC(3500);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (c->fs[0]) x = tilt(&s->tg, od_run(&s->g, &VG, x, gg, kg), tg, af) * og;
        if (c->fs[1]) { float y = tilt(&s->tb, od_run(&s->b, &VB, x, gb, kb), tb, af); if (bite) y += 0.5f * hp1(&s->bite, y, ab); x = y * ob; }
        L[i] = R[i] = x;
    }
}
IMPL(protein);

/* ============================================================ B-Engine (hot-rodded British high gain) */
typedef struct { amp_t a; bq_t pr; bqc_t cpr; } beod_t;
NOINIT(beod)
static void beod_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    beod_t *s = st; float gk = zv(c, 1);
    eq3_set(&s->a.eq, kdb(zv(c, 2), 10), 100, -2.0f, 750, 0.8f, kdb(zv(c, 3), 10) + 1, 2600);
    bq_hs(&s->cpr, 4500, kdb(zv(c, 4), 8));
    float g[4] = {expmap(3.0f, 20.0f, gk), expmap(2.0f, 12.0f, gk), 6.0f, 2.0f}, b[4] = {0.15f, 0.3f, 0.2f, 0.05f};
    float tight = AC(expmap(60, 600, zv(c, 5))), out = LV(zv(c, 0)) * 0.8f, cp = AC(120), ml = AC(6000), ol = AC(7000);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->a.tight, mono(L, R, i), tight);
        float y = amp_run(&s->a, x * 1.5f, 4, g, b, cp, ml, ol);
        L[i] = R[i] = bq_run(&s->pr, &s->cpr, y) * out;
    }
}
IMPL(beod);

/* ============================================================ Bullseye (precision metal drive + gate) */
typedef struct { od_t od; lp1_t at, br; gate_t gt; bq_t pk; bqc_t cpk; } precision_t;
NOINIT(precision)
static void precision_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    precision_t *s = st;
    float atk = zv(c, 2), gk = zv(c, 3);
    const odv_t V = {expmap(80, 500, atk), 1200, 0.05f, 1.5f, 40, 9000, CL_SI_ASYM, 0.8f};
    bq_peak(&s->cpk, 1500 + 1500 * atk, 0.8f, 2 + 6 * atk);
    float k[3]; od_coefs(&V, k);
    float g = od_gain(&V, zv(c, 1)), out = LV(zv(c, 0)) * 1.3f, th = gk < 0.02f ? 0 : db2g(-75 + 50 * gk); int br = zo(c, 4);
    float ab = AC(3000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float y = od_run(&s->od, &V, bq_run(&s->pk, &s->cpk, x), g, k) * 0.7f + hp1(&s->at, x, k[0]) * 0.4f;
        if (br) y += 0.4f * hp1(&s->br, y, ab);
        if (th > 0) y = gate_run(&s->gt, y, x, th, 0.0015f);
        L[i] = R[i] = y * out;
    }
}
IMPL(precision);

/* ============================================================ Third Gear (modern high-gain amp channel) */
typedef struct { amp_t a; } revvg3_t;
NOINIT(revvg3)
static void revvg3_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    revvg3_t *s = st; int ag = zo(c, 3); float gk = zv(c, 1);
    static const float TF[3] = {200, 120, 70}, BB[3] = {-2, 0, 2};
    eq3_set(&s->a.eq, BB[ag], 90, -4.0f + ag, 650, 0.7f, kdb(zv(c, 2), 10) + 1, 3000);
    float g[4] = {expmap(4.0f, 30.0f, gk), expmap(2.0f, 14.0f, gk), 8.0f, 2.0f}, b[4] = {0.2f, 0.3f, 0.2f, 0.05f};
    float out = LV(zv(c, 0)) * 0.75f, cp = AC(TF[ag]), ml = AC(5500), ol = AC(6500);
    for (int i = 0; i < n; i++) L[i] = R[i] = amp_run(&s->a, mono(L, R, i) * 1.4f, 4, g, b, cp, ml, ol) * out;
}
IMPL(revvg3);

/* ============================================================ Thirty-Three (tight boost + gate) */
typedef struct { lp1_t hp, lp; bq_t pk; bqc_t cpk; gate_t gt; } fortin33_t;
static void fortin33_init(void *st, zb_ctx_t *c) { (void)c; bq_peak(&((fortin33_t *)st)->cpk, 1100, 0.8f, 7); }
static void fortin33_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    fortin33_t *s = st;
    float g = db2g(4 + 16 * zv(c, 0)), gk = zv(c, 1), th = gk < 0.02f ? 0 : db2g(-75 + 50 * gk);
    float ah = AC(zo(c, 2) ? 380.0f : 160.0f), al = AC(7500);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float y = bq_run(&s->pk, &s->cpk, hp1(&s->hp, x, ah));
        y = lp1(&s->lp, sat(y * g * 0.6f) / 0.6f, al) * 0.6f;
        if (th > 0) y = gate_run(&s->gt, y, x, th, 0.002f);
        L[i] = R[i] = y;
    }
}
IMPL(fortin33);

/* ============================================================ bass drive helper: a clean low path blended with a driven one */
typedef struct { lp1_t lo, hp, grunt, att, post, post2; } bdrv_t;
static inline float bdrive(bdrv_t *s, float x, float g, float ac_grunt, float grunt_amt, float ac_att, float att_amt, float ac_post, int clip) {
    float y = hp1(&s->hp, x, ac_grunt) + lp1(&s->grunt, x, ac_grunt) * grunt_amt;   /* how much low end goes into the drive */
    y = clip_el(clip, y * g);
    y += hp1(&s->att, y, ac_att) * att_amt;
    return lp1(&s->post2, lp1(&s->post, y, ac_post), ac_post);
}

/* ============================================================ Hydrabass (bass preamp + drive) */
typedef struct { bdrv_t d; bq_t e[4]; bqc_t c[4]; lp1_t clean; } b7k_t;
NOINIT(b7k)
static void b7k_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    b7k_t *s = st;
    bq_ls(&s->c[0], 80, kdb(zv(c, 3), 12)); bq_peak(&s->c[1], 500, 0.8f, kdb(zv(c, 4), 12));
    bq_peak(&s->c[2], 1500, 0.8f, kdb(zv(c, 5), 12)); bq_hs(&s->c[3], 4000, kdb(zv(c, 6), 12));
    static const float GR[3] = {0.2f, 0.5f, 1.0f}, AT[3] = {-0.5f, 0.0f, 0.8f};
    float g = expmap(2, 80, zv(c, 2)), bl = zv(c, 1), out = LV(zv(c, 0)) * 1.3f;
    float gr = GR[zo(c, 7)], at = AT[zo(c, 8)], ag = AC(250), aa = AC(2500), ap = AC(6500);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float d = bdrive(&s->d, x, g, ag, gr, aa, at, ap, CL_SI) * 0.5f;
        float y = x * (1.0f - bl) * 1.2f + d * bl;
        for (int k = 0; k < 4; k++) y = bq_run(&s->e[k], &s->c[k], y);
        L[i] = R[i] = y * out;
    }
}
IMPL(b7k);

/* ============================================================ First and Last (alpha / omega bass drive) */
typedef struct { bdrv_t d; eq3_t eq; bq_t pk; bqc_t cpk; } alphaomega_t;
NOINIT(alphaomega)
static void alphaomega_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    alphaomega_t *s = st; int om = zo(c, 6);
    eq3_set(&s->eq, kdb(zv(c, 3), 12), 90, kdb(zv(c, 4), 12), 800, 0.7f, kdb(zv(c, 5), 12), 3500);
    bq_peak(&s->cpk, om ? 400.0f : 1200.0f, 0.8f, om ? 3.0f : 7.0f);
    float g = expmap(3, om ? 60.0f : 120.0f, zv(c, 2)), bl = zv(c, 1), out = LV(zv(c, 0)) * 1.3f;
    float ag = AC(om ? 150.0f : 300.0f), aa = AC(2500), ap = AC(om ? 4500.0f : 7000.0f);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float d = bdrive(&s->d, bq_run(&s->pk, &s->cpk, x), g, ag, om ? 0.6f : 0.2f, aa, om ? 0.0f : 0.5f, ap, om ? CL_SI : CL_SI_ASYM) * 0.5f;
        L[i] = R[i] = eq3(&s->eq, x * (1.0f - bl) * 1.2f + d * bl) * out;
    }
}
IMPL(alphaomega);

/* ============================================================ Rock Crate (stack distortion + boost) */
typedef struct { amp_t a; lp1_t t; } boxofrock_t;
NOINIT(boxofrock)
static void boxofrock_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    boxofrock_t *s = st; float d = zv(c, 2);
    eq3_set(&s->a.eq, 2, 110, 3, 800, 0.7f, 0, 3000);
    float g[3] = {expmap(2.0f, 16.0f, d), expmap(1.5f, 8.0f, d), 2.0f}, b[3] = {0.12f, 0.25f, 0.05f};
    float out = LV(zv(c, 0)) * 0.9f, at = AC(expmap(1200, 9000, zv(c, 1))), bo = db2g(zv(c, 3) * 20.0f);
    float cp = AC(100), ml = AC(7000), ol = AC(9000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (c->fs[0]) x = lp1(&s->t, amp_run(&s->a, x * 1.4f, 3, g, b, cp, ml, ol), at) * out;
        if (c->fs[1]) x = sat(x * bo * 0.7f) / 0.7f;
        L[i] = R[i] = x;
    }
}
IMPL(boxofrock);

/* ============================================================ Feathers (three clipping modes) */
typedef struct { odp_t o; } plumes_t;
NOINIT(plumes)
static void plumes_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    plumes_t *s = st; int m = zo(c, 3);
    static const odv_t V[3] = {{30, 720, 0.0f, 2.0f, 60, 7000, CL_LED, 1.0f}, {30, 720, 0.0f, 1.5f, 25, 9000, CL_OPAMP, 0.35f},
                               {30, 720, 0.0f, 2.0f, 60, 5800, CL_SI_ASYM, 1.0f}};
    odp_block(&s->o, &V[m], zv(c, 2), zv(c, 1), 800, LV(zv(c, 0)) * (m == 1 ? 1.6f : 1.0f), L, R, n);
}
IMPL(plumes);

/* ============================================================ Delta Drive (multistage drive, 3-band, push) */
typedef struct { amp_t a; bq_t pu; bqc_t cpu; } riverside_t;
NOINIT(riverside)
static void riverside_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    riverside_t *s = st; int hi = zo(c, 6); float d = zv(c, 0);
    eq3_set(&s->a.eq, kdb(zv(c, 1), 12), 100, kdb(zv(c, 2), 12), 650, 0.7f, kdb(zv(c, 3), 12), 3000);
    bq_peak(&s->cpu, 900, 0.8f, zo(c, 5) ? 6.0f : 0.0f);
    float g[3] = {hi ? expmap(2.5f, 22.0f, d) : expmap(1.0f, 7.0f, d), hi ? expmap(1.5f, 10.0f, d) : 1.5f, 2.0f}, b[3] = {0.12f, 0.2f, 0.05f};
    float out = LV(zv(c, 4)) * (hi ? 0.8f : 1.2f), cp = AC(80), ml = AC(8000), ol = AC(8000);
    for (int i = 0; i < n; i++) L[i] = R[i] = amp_run(&s->a, bq_run(&s->pu, &s->cpu, mono(L, R, i)), 3, g, b, cp, ml, ol) * out;
}
IMPL(riverside);

/* ============================================================ Little Lie (modded plexi) */
typedef struct { amp_t a; bq_t pr; bqc_t cpr; } dls_t;
NOINIT(dls)
static void dls_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    dls_t *s = st; int bass = zo(c, 5); float d = zv(c, 1);
    eq3_set(&s->a.eq, kdb(zv(c, 3), 10) + (bass ? 3 : 0), 110, 2.0f, 800, 0.7f, kdb(zv(c, 4), 10), 2800);
    bq_hs(&s->cpr, 5000, kdb(zv(c, 2), 8));
    float g[3] = {expmap(2.0f, 18.0f, d), expmap(1.5f, 9.0f, d), 2.5f}, b[3] = {0.12f, 0.25f, 0.05f};
    float out = LV(zv(c, 0)) * 0.9f, cp = AC(bass ? 50.0f : 160.0f), ml = AC(7500), ol = AC(8000);
    for (int i = 0; i < n; i++) L[i] = R[i] = bq_run(&s->pr, &s->cpr, amp_run(&s->a, mono(L, R, i) * 1.3f, 3, g, b, cp, ml, ol)) * out;
}
IMPL(dls);

/* ============================================================ Epochs (five-state distortion with a blend) */
typedef struct { od_t a, b; bq_t lo, hi; bqc_t clo, chi; } eras_t;
NOINIT(eras)
static void eras_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    eras_t *s = st; int m = zo(c, 5);
    static const int CA[5] = {CL_SI, CL_GE, CL_LED, CL_SI, CL_NONE}, CB[5] = {CL_SI_ASYM, CL_GE, CL_SI, CL_GE, CL_SI};
    const odv_t VA = {40, 650, 0.15f, 3.0f, 200, 6500, CA[m], 1.0f}, VB = {30, 900, 0.3f, 2.0f, 120, 5000, CB[m], 1.0f};
    bq_ls(&s->clo, 120, kdb(zv(c, 3), 12)); bq_hs(&s->chi, 3000, kdb(zv(c, 4), 12));
    float ka[3], kb[3]; od_coefs(&VA, ka); od_coefs(&VB, kb);
    float gk = zv(c, 2), ga = od_gain(&VA, gk), gb = od_gain(&VB, gk), bl = zv(c, 1), out = LV(zv(c, 0));
    float na = od_norm(VA.clip), nb = od_norm(VB.clip);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float y = od_run(&s->a, &VA, x, ga, ka) * na * (1 - bl) + od_run(&s->b, &VB, x, gb, kb) * nb * bl;
        L[i] = R[i] = bq_run(&s->hi, &s->chi, bq_run(&s->lo, &s->clo, y)) * out;
    }
}
IMPL(eras);

/* ============================================================ Fuzz Foundry (gate / comp / drive / stab) */
typedef struct { lp1_t hp, lp, dc, os; env_t e; float osc_ph, held; uint32_t seed; } fuzzfactory_t;
static void fuzzfactory_init(void *st, zb_ctx_t *c) { (void)c; ((fuzzfactory_t *)st)->seed = 0xff77u; }
static void fuzzfactory_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    fuzzfactory_t *s = st;
    float gate = zv(c, 1), comp = zv(c, 2), drive = zv(c, 3), stab = zv(c, 4), out = LV(zv(c, 0)) * 0.9f;
    float g = expmap(4, 500, drive), bias = (comp - 0.5f) * 1.6f;
    float thr = (1.0f - gate) * 0.08f;                        /* low GATE: the gate shuts on everything but the attack */
    float osc = clampf((0.45f - stab) / 0.45f, 0, 1) * clampf((0.6f - gate) / 0.6f + 0.3f, 0, 1);   /* low STAB: it squeals */
    float ohz = 200 + 2500 * comp * comp, ah = AC(120), al = AC(5500);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), ah);
        float e = env_run(&s->e, x, 0.02f, 0.0006f);
        float d = g * x + bias;
        float y = d > 0 ? 0.75f * knee2(d * 1.2f) : 0.9f * knee2(d * 0.9f);
        y -= bias > 0 ? 0.75f * knee2(bias * 1.2f) : 0.9f * knee2(bias * 0.9f);
        if (e < thr) y *= clampf(e / (thr + 1e-6f), 0, 1) * clampf(e / (thr + 1e-6f), 0, 1);   /* sputter */
        if (osc > 0) {   /* a whine that rides your playing and pitch-bends with the comp */
            s->osc_ph += ohz * (1.0f + 0.5f * clampf(e * 8, 0, 1)) / SR; if (s->osc_ph >= 1) s->osc_ph -= 1;
            y += osc * 0.6f * (s->osc_ph < 0.5f ? 1.0f : -1.0f) * (0.3f + clampf(e * 6, 0, 0.7f));
            y = knee2(y * 1.2f);
        }
        y = hp1(&s->dc, y, 0.0008f);
        L[i] = R[i] = lp1(&s->lp, y, al) * out;
    }
}
IMPL(fuzzfactory);

/* ============================================================ Sunflower (fuzz with bias) */
typedef struct { ff_t ff; } sunface_t;
NOINIT(sunface)
static void sunface_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    sunface_t *s = st; int si = zo(c, 3);
    float g = expmap(si ? 10.0f : 6.0f, si ? 320.0f : 130.0f, zv(c, 1)), out = LV(zv(c, 0)) * (si ? 0.8f : 1.1f);
    float ah = AC(si ? 130.0f : 60.0f), al = AC(si ? 7000.0f : 4500.0f), bias = zv(c, 2);
    for (int i = 0; i < n; i++) L[i] = R[i] = ffuzz(&s->ff, mono(L, R, i), g, bias, !si, ah, al) * out;
}
IMPL(sunface);

/* ============================================================ muff-family helper with a movable mid (SHIFT) */
typedef struct { lp1_t hp, lo1, lo2, hi; mst_t s1, s2; bq_t mid; bqc_t cmid; } muffx_t;
static inline float muffx(muffx_t *s, float x, float g1, float g2, float tone, const float *k, int c1, int c2, float scoop_db) {
    float y = hp1(&s->hp, x, k[0]);
    y = muff_stage(&s->s1, y, g1, 0.02f, k[1], c1);
    y = muff_stage(&s->s2, y, g2, 0.02f, k[1], c2);
    float lo = lp1(&s->lo2, lp1(&s->lo1, y, k[2]), k[2]), h = hp1(&s->hi, y, k[3]);
    y = lo * (1.0f - tone) * 1.3f + h * tone * 1.15f;
    return scoop_db != 0 ? bq_run(&s->mid, &s->cmid, y) : y;
}

/* ============================================================ Hoofbeat (Ge/Si muff with SHIFT) */
typedef struct { muffx_t m; } hoof_t;
NOINIT(hoof)
static void hoof_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    hoof_t *s = st; int fz = zo(c, 4); float sh = zv(c, 2);
    bq_peak(&s->m.cmid, expmap(300, 2000, sh), 0.7f, 4.0f);
    float k[4] = {AC(40), AC(fz ? 5000.0f : 3800.0f), AC(450), AC(1100)};
    float f = zv(c, 1), g1 = expmap(5, fz ? 80.0f : 40.0f, f), out = LV(zv(c, 0)) * 0.8f;
    for (int i = 0; i < n; i++) L[i] = R[i] = muffx(&s->m, mono(L, R, i), g1, 40, zv(c, 3), k, CL_GE, CL_SI, 4.0f) * out;
}
IMPL(hoof);

/* ============================================================ Ashen Wall (doom muff) */
typedef struct { muffx_t m; } hizumitas_t;
NOINIT(hizumitas)
static void hizumitas_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    hizumitas_t *s = st;
    bq_peak(&s->m.cmid, 700, 0.8f, 3.0f);   /* mid-heavy: less scoop than the usual muff */
    float k[4] = {AC(25), AC(3600), AC(420), AC(1000)};
    float g1 = expmap(10, 110, zv(c, 1)), out = LV(zv(c, 0)) * 0.8f;
    for (int i = 0; i < n; i++) L[i] = R[i] = muffx(&s->m, mono(L, R, i), g1, 70, zv(c, 2), k, CL_SI, CL_SI, 3.0f) * out;
}
IMPL(hizumitas);

/* ============================================================ Monolith (octave doom distortion) */
typedef struct { lp1_t hp, lp, t, hp2; oct_t o; od_t od; ff_t ff; } life_t;
NOINIT(life)
static void life_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    life_t *s = st;
    int open = zo(c, 4);
    const odv_t V = {open ? 20.0f : 90.0f, 500, 0.4f, 6, 600, 5000, CL_SI, 1.0f};
    float k[3]; od_coefs(&V, k);
    float g = od_gain(&V, zv(c, 1)), oc = zv(c, 2), at = AC(expmap(500, 6000, zv(c, 3))), out = LV(zv(c, 0)) * 0.9f;
    float fg = expmap(10, 200, zv(c, 1)), ah = AC(150), al = AC(5000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float d = od_run(&s->od, &V, x, g, k);
        float o = ffuzz(&s->ff, oct_up(&s->o, hp1(&s->hp, x, 0.02f) * 2.0f), fg, 0.5f, 0, ah, al);
        float y = d * (1.0f - 0.5f * oc) + o * oc;
        L[i] = R[i] = lp1(&s->t, y, at) * out * 1.2f;
    }
}
IMPL(life);

/* ============================================================ Warfront (high-gain fuzz, huge tone sweep) */
typedef struct { lp1_t hp, s1, s2, lo, hi, dc; } fuzzwar_t;
NOINIT(fuzzwar)
static void fuzzwar_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    fuzzwar_t *s = st;
    float g = expmap(20, 2000, zv(c, 2)), tn = zv(c, 1), out = LV(zv(c, 0)) * 0.7f, alo = AC(350), ahi = AC(1500);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.01f);
        float y = knee4(x * sqrtf(g));
        y = knee4(hp1(&s->s1, y, 0.01f) * sqrtf(g) * 0.5f);   /* two hard stages: square-ish and loud */
        y = hp1(&s->dc, y, 0.0005f);
        float lo = lp1(&s->lo, y, alo), hi = hp1(&s->hi, y, ahi);
        L[i] = R[i] = (lo * (1 - tn) * 1.4f + hi * tn * 1.2f + y * 0.15f) * out;
    }
}
IMPL(fuzzwar);

/* ============================================================ Starbound (space overdriver) */
typedef struct { od_t od; bq_t lo, hi; bqc_t clo, chi; } interstellar_t;
NOINIT(interstellar)
static void interstellar_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    interstellar_t *s = st;
    static const odv_t V = {30, 600, 0.3f, 3.0f, 400, 6000, CL_FET, 1.0f};
    bq_ls(&s->clo, 150, kdb(zv(c, 2), 14)); bq_hs(&s->chi, 2500, kdb(zv(c, 3), 14));
    float k[3]; od_coefs(&V, k); float g = od_gain(&V, zv(c, 1)), out = LV(zv(c, 0));
    for (int i = 0; i < n; i++) L[i] = R[i] = bq_run(&s->hi, &s->chi, bq_run(&s->lo, &s->clo, od_run(&s->od, &V, mono(L, R, i), g, k))) * out;
}
IMPL(interstellar);

/* ============================================================ Pickle Jar (muff with SCOOP and CRUNCH) */
typedef struct { muffx_t m; } swollenpickle_t;
NOINIT(swollenpickle)
static void swollenpickle_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    swollenpickle_t *s = st;
    float sc = zv(c, 3), cr = zv(c, 4);
    bq_peak(&s->m.cmid, 750, 0.6f, -12.0f * sc + 3.0f);
    float k[4] = {AC(30), AC(expmap(3000, 7000, cr)), AC(420), AC(1100)};
    float g1 = expmap(8, 120, zv(c, 1)), out = LV(zv(c, 0)) * 0.85f;
    int c2 = cr > 0.5f ? CL_HARD : CL_SI;
    for (int i = 0; i < n; i++) L[i] = R[i] = muffx(&s->m, mono(L, R, i), g1, 50 + 60 * cr, zv(c, 2), k, CL_SI, c2, 1.0f) * out;
}
IMPL(swollenpickle);

/* ============================================================ Sphinx (doom muff with bass) */
typedef struct { muffx_t m; bq_t b; bqc_t cb; } pharaoh_t;
NOINIT(pharaoh)
static void pharaoh_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    pharaoh_t *s = st;
    bq_peak(&s->m.cmid, 800, 0.7f, -4.0f); bq_ls(&s->cb, 110, kdb(zv(c, 3), 12));
    float k[4] = {AC(20), AC(3200), AC(380), AC(950)};
    float g1 = expmap(10, 140, zv(c, 2)), out = LV(zv(c, 0)) * 0.8f;
    for (int i = 0; i < n; i++) L[i] = R[i] = bq_run(&s->b, &s->cb, muffx(&s->m, mono(L, R, i), g1, 60, zv(c, 1), k, CL_SI, CL_SI, 1.0f)) * out;
}
IMPL(pharaoh);

/* ============================================================ Hellgate (metal fuzz-distortion) */
typedef struct { lp1_t hp, s1, lp, t; bq_t ct; bqc_t cct; gate_t gt; } hailsatan_t;
NOINIT(hailsatan)
static void hailsatan_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    hailsatan_t *s = st;
    static const float CD[3] = {-9, 0, 6};
    bq_peak(&s->cct, 750, 0.6f, CD[zo(c, 3)]);
    float g = expmap(20, 3000, zv(c, 1)), at = AC(expmap(1200, 9000, zv(c, 2))), out = LV(zv(c, 0)) * 0.7f;
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.012f);
        float y = knee4(x * sqrtf(g) * 1.2f);
        y = knee4(hp1(&s->s1, y, 0.006f) * sqrtf(g) * 0.4f);
        y = bq_run(&s->ct, &s->cct, y);
        y = lp1(&s->t, lp1(&s->lp, y, AC(8000)), at);
        L[i] = R[i] = gate_run(&s->gt, y, x, 0.0015f, 0.002f) * out;
    }
}
IMPL(hailsatan);

/* ============================================================ Rude Awakening (gated bias fuzz with envelope) */
typedef struct { lp1_t hp, lp, dc; env_t e; uint32_t seed; } unpleasant_t;
static void unpleasant_init(void *st, zb_ctx_t *c) { (void)c; ((unpleasant_t *)st)->seed = 0xbad5u; }
static void unpleasant_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    unpleasant_t *s = st;
    float g = expmap(5, zo(c, 4) ? 600.0f : 150.0f, zv(c, 2)), bias = zv(c, 3), out = LV(zv(c, 0)) * 0.9f;
    float af = AC(expmap(500, 8000, zv(c, 1)));
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.01f);
        float e = env_run(&s->e, x, 0.03f, 0.0004f);
        float b = -0.6f * (1.0f - bias) + clampf(e * 8.0f, 0, 0.6f);   /* your picking pulls the starved bias back up */
        float d = g * x + b;
        float y = d > 0 ? knee4(d) : 0.15f * knee2(d);                   /* a half-wave, broken clip */
        y -= b > 0 ? knee4(b) : 0.15f * knee2(b);
        if (urand(&s->seed) < (1.0f - bias) * 0.002f) y = 0;            /* crackles */
        y = hp1(&s->dc, y, 0.001f);
        L[i] = R[i] = lp1(&s->lp, y, af) * out * 1.2f;
    }
}
IMPL(unpleasant);

/* ============================================================ Gobstopper (tone bender with a muff tone) */
typedef struct { lp1_t hp, s1, lo, hi; } stonk_t;
NOINIT(stonk)
static void stonk_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    stonk_t *s = st;
    float g = expmap(8, 300, zv(c, 1)), tn = zv(c, 2), out = LV(zv(c, 0)) * 0.85f, alo = AC(500), ahi = AC(1200);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.01f);
        float y = clip_el(CL_GE, x * sqrtf(g));
        y = knee4(hp1(&s->s1, y, 0.008f) * sqrtf(g) * 0.6f);
        float lo = lp1(&s->lo, y, alo), hi = hp1(&s->hi, y, ahi);
        L[i] = R[i] = (lo * (1 - tn) * 1.3f + hi * tn * 1.2f) * out;
    }
}
IMPL(stonk);

/* ============================================================ Swarm Octave (high-gain fuzz + octave) */
typedef struct { lp1_t hp; oct_t o; mst_t s1, s2; bq_t t, b; bqc_t ct, cb; } octahive_t;
NOINIT(octahive)
static void octahive_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    octahive_t *s = st; int oc = zo(c, 4);
    bq_hs(&s->ct, 2500, kdb(zv(c, 2), 12)); bq_ls(&s->cb, 150, kdb(zv(c, 3), 12));
    float g = expmap(10, 300, zv(c, 1)), out = LV(zv(c, 0)) * 0.8f, al = AC(5500);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.006f);
        if (oc) x = 0.5f * x + oct_up(&s->o, x * 2.0f);
        float y = muff_stage(&s->s1, x, sqrtf(g) * 2.0f, 0.02f, al, CL_SI);
        y = muff_stage(&s->s2, y, sqrtf(g), 0.02f, al, CL_SI);
        L[i] = R[i] = bq_run(&s->b, &s->cb, bq_run(&s->t, &s->ct, y)) * out;
    }
}
IMPL(octahive);
