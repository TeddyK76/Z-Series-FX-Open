/* p_jhs.c -- Z-Boutique 2.0's twenty-eight pedals after JHS designs (pedals 21-48). Control indices follow
 * tools/boutique/pedals2.py. Drives and fuzzes are mono (the sum of the inputs) to both outputs, as a pedal is;
 * the time effects keep a stereo output. */
#include "zb.h"
#include "circ.h"

#define IMPL(name) const zb_impl_t ZBI_##name = {sizeof(name##_t), name##_init, name##_run}
#define NOINIT(name) static void name##_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }
#define LV(k) (0.5f * vol_taper(k))   /* a drive's output knob: about unity at noon for a clipped signal */

/* ============================================================ Nine Pines (9-way green-box overdrive) */
static const odv_t BONSAI_V[9] = {
    /* hp_in split low gmin gmax post clip drive_in */
    {30, 720, 0, 2.0f, 50, 5200, CL_SI_ASYM, 0.9f},   /* OD-1: asymmetric, the original */
    {30, 720, 0, 2.0f, 60, 5500, CL_SI, 1.0f},        /* 808 */
    {30, 720, 0, 2.0f, 60, 6800, CL_SI, 1.0f},        /* TS9: brighter */
    {60, 500, 0.3f, 6.0f, 320, 5200, CL_SI, 1.2f},    /* metal TS: more gain, more lows into the clip */
    {30, 720, 0, 2.0f, 50, 6200, CL_SI, 0.95f},       /* TS10 */
    {25, 480, 0.12f, 3.0f, 90, 7600, CL_SI, 1.0f},    /* Keeley mod: fuller, more gain, more top */
    {30, 720, 0, 2.5f, 75, 6000, CL_SI, 1.05f},       /* TS7: a hot setting */
    {30, 650, 0, 2.0f, 55, 7000, CL_SI_ASYM, 1.0f},   /* Exar */
    {22, 400, 0.22f, 3.0f, 120, 8200, CL_LED, 1.1f},  /* JHS mod: LEDs, open */
};
static const float BONSAI_OUT[9] = {1.05f, 1.0f, 1.0f, 0.85f, 1.0f, 0.95f, 0.95f, 1.0f, 0.9f};
typedef struct { od_t od; tilt_t t; } bonsai_t;
NOINIT(bonsai)
static void bonsai_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    bonsai_t *s = st; int m = zo(c, 3); const odv_t *v = &BONSAI_V[m];
    float k[3]; od_coefs(v, k);
    float g = od_gain(v, zv(c, 1)), tn = zv(c, 2), ta = AC(m == 2 ? 950.0f : 760.0f);
    float out = LV(zv(c, 0)) * od_norm(v->clip) * BONSAI_OUT[m];
    for (int i = 0; i < n; i++) {
        float y = od_run(&s->od, v, mono(L, R, i), g, k);
        L[i] = R[i] = tilt(&s->t, y, tn, ta) * out;
    }
}
IMPL(bonsai);

/* ============================================================ amp-in-a-box helper: n tube stages, an EQ, a top roll-off */
typedef struct { tstage_t s[4]; eq3_t eq; lp1_t hp, lp1, lp2; } amp_t;
static inline float amp_run(amp_t *a, float x, int ns, const float *g, const float *bias, float ac_cpl, float ac_mill, float ac_out) {
    float y = hp1(&a->hp, x, 0.004f);
    for (int k = 0; k < ns; k++) y = tstage(&a->s[k], y, g[k], ac_cpl, ac_mill, bias[k]);
    y = eq3(&a->eq, y);
    return lp1(&a->lp2, lp1(&a->lp1, y, ac_out), ac_out);
}

/* ============================================================ Stack Fury (British stack distortion) */
typedef struct { amp_t a; } angrycharlie_t;
NOINIT(angrycharlie)
static void angrycharlie_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    angrycharlie_t *s = st;
    float d = zv(c, 1);
    float g[3] = {expmap(2.0f, 14.0f, d), expmap(1.5f, 9.0f, d), 2.2f}, b[3] = {0.1f, 0.25f, 0.05f};
    eq3_set(&s->a.eq, kdb(zv(c, 2), 12), 110, kdb(zv(c, 3), 10), 700, 0.7f, kdb(zv(c, 4), 12), 2800);
    float out = LV(zv(c, 0)) * 0.9f, cp = AC(140), ml = AC(7000), ol = AC(7500);
    for (int i = 0; i < n; i++) L[i] = R[i] = amp_run(&s->a, mono(L, R, i) * 1.4f, 3, g, b, cp, ml, ol) * out;
}
IMPL(angrycharlie);

/* ============================================================ Thunderhead (small-combo overdrive, sag) */
typedef struct { amp_t a; env_t sag; tilt_t t; } superbolt_t;
NOINIT(superbolt)
static void superbolt_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    superbolt_t *s = st;
    int hi = zo(c, 3); float d = zv(c, 1);
    float g0 = hi ? expmap(3.0f, 24.0f, d) : expmap(1.2f, 8.0f, d);
    eq3_set(&s->a.eq, 2.5f, 150, 3.0f, 900, 0.6f, -1.0f, 3500);
    float out = LV(zv(c, 0)) * 0.95f, cp = AC(60), ml = AC(5200), ol = AC(6500), tn = zv(c, 2), ta = AC(1000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float e = env_run(&s->sag, x, 0.002f, 0.0002f);
        float sg = 1.0f / (1.0f + 3.0f * e * g0 * 0.1f);   /* the power supply sags on hard notes */
        float g[2] = {g0 * sg, 2.5f}, b[2] = {0.18f, 0.3f};
        float y = amp_run(&s->a, x, 2, g, b, cp, ml, ol);
        L[i] = R[i] = tilt(&s->t, y, tn, ta) * out;
    }
}
IMPL(superbolt);

/* ============================================================ Six Sisters (6-way muff) */
typedef struct { float hp_in, g1, g2, lp, tlo, thi, mid, out; int c1, c2; } muffv_t;
static const muffv_t MUFF_V[6] = {
    /* hp_in g1 g2 lp tone-lo tone-hi mid out clip1 clip2 */
    {40, 45, 40, 4500, 480, 1200, 0.30f, 1.0f, CL_SI, CL_SI},        /* triangle '71: smoother, more mids */
    {40, 70, 60, 5000, 440, 1100, 0.10f, 1.0f, CL_SI, CL_SI},        /* ram's head: more gain, scooped */
    {60, 90, 35, 6500, 520, 1500, 0.15f, 0.9f, CL_OPAMP, CL_SI},     /* op-amp: brighter, buzzier */
    {30, 55, 55, 3600, 380, 1000, 0.05f, 1.1f, CL_SI, CL_SI},        /* Russian: dark, huge lows, deep scoop */
    {30, 50, 50, 3300, 420, 900, 0.40f, 1.1f, CL_SI, CL_SI},         /* Civil War: dark with mids */
    {90, 65, 50, 5500, 520, 1300, 0.35f, 0.95f, CL_SI, CL_SI_ASYM},  /* modern: tight lows */
};
typedef struct { lp1_t hp, lo1, lo2, hi; mst_t s1, s2; } muffuletta_t;
NOINIT(muffuletta)
static inline float muff_core(lp1_t *hp, mst_t *s1, mst_t *s2, lp1_t *lo1, lp1_t *lo2, lp1_t *hi, const muffv_t *v, float x,
                              float sus, float tone, const float *k) {
    float y = hp1(hp, x, k[0]);
    y = muff_stage(s1, y * expmap(1.0f, 4.0f, sus), v->g1 * (0.3f + 0.7f * sus), 0.02f, k[1], v->c1);
    y = muff_stage(s2, y, v->g2, 0.02f, k[1], v->c2);
    float lo = lp1(lo2, lp1(lo1, y, k[2]), k[2]), h = hp1(hi, y, k[3]);
    return (lo * (1.0f - tone) * 1.3f + h * tone * 1.15f) * (1.0f - 0.2f * (1 - v->mid)) + y * v->mid * 0.5f;
}
static void muffuletta_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    muffuletta_t *s = st; const muffv_t *v = &MUFF_V[zo(c, 3)];
    float k[4] = {AC(v->hp_in), AC(v->lp), AC(v->tlo), AC(v->thi)};
    float sus = zv(c, 1), tn = zv(c, 2), out = LV(zv(c, 0)) * 0.75f * v->out;
    for (int i = 0; i < n; i++)
        L[i] = R[i] = muff_core(&s->hp, &s->s1, &s->s2, &s->lo1, &s->lo2, &s->hi, v, mono(L, R, i), sus, tn, k) * out;
}
IMPL(muffuletta);

/* ============================================================ Nine Lives (9-way rodent distortion) */
typedef struct { float split, low, gmax, fmax; int clip; float out, hp; } ratv_t;
static const ratv_t RAT_V[9] = {
    {1500, 0.08f, 1800, 30000, CL_SI, 1.0f, 40},      /* '78 */
    {1500, 0.08f, 1600, 22000, CL_SI, 1.0f, 40},      /* '85 */
    {1400, 0.10f, 1500, 20000, CL_SI, 1.0f, 50},      /* reissue */
    {1500, 0.08f, 1600, 24000, CL_LED, 0.7f, 40},     /* turbo: LEDs */
    {1300, 0.10f, 1400, 18000, CL_GE, 1.3f, 40},      /* germanium */
    {1500, 0.06f, 1200, 30000, CL_NONE, 0.35f, 40},   /* open: no diodes, op-amp only */
    {900, 0.20f, 1600, 22000, CL_SI, 1.0f, 25},       /* fat: more bass in the gain */
    {1600, 0.08f, 2000, 26000, CL_SI_ASYM, 1.0f, 60}, /* white face: asymmetric */
    {1200, 0.12f, 2200, 26000, CL_SI, 0.95f, 70},     /* JHS: tight, more gain */
};
typedef struct { lp1_t hp, split, slew, f1, f2, dc; } packrat_t;
NOINIT(packrat)
static void packrat_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    packrat_t *s = st; const ratv_t *v = &RAT_V[zo(c, 3)];
    float g = expmap(1.5f, v->gmax, zv(c, 2)), fz = expmap(v->fmax, 480.0f, zv(c, 1));
    float ah = AC(v->hp), as = AC(v->split), af = AC(fz);
    float slew = AC(clampf(150000.0f / g, 2500, 20000));   /* the op-amp runs out of bandwidth at high gain */
    float out = LV(zv(c, 0)) * od_norm(v->clip) * v->out * 0.9f;
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), ah);
        float lo = lp1(&s->split, x, as), hi = x - lo;
        float y = sat((lo * (1.0f + (g - 1) * v->low) + hi * g) * 0.25f) * 4.0f;   /* the op-amp's rails */
        y = lp1(&s->slew, y, slew);
        y = clip_el(v->clip, y * 0.6f);
        y = lp1(&s->f2, lp1(&s->f1, y, af), af * 1.3f > 1 ? 1 : af * 1.3f);
        L[i] = R[i] = hp1(&s->dc, y, 0.001f) * out;
    }
}
IMPL(packrat);

/* ============================================================ Tartan (overdrive / fuzz) */
typedef struct { od_t od; ff_t ff; tilt_t t; } kilt_t;
NOINIT(kilt)
static void kilt_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    kilt_t *s = st; int m = zo(c, 3);
    static const odv_t V = {40, 600, 0.1f, 2.5f, 90, 6000, CL_SI, 1.0f};
    float k[3]; od_coefs(&V, k);
    float gn = zv(c, 1), g = od_gain(&V, gn), tn = zv(c, 2), ta = AC(800), out = LV(zv(c, 0));
    float fz = m == 0 ? 0 : m == 1 ? 0.5f : 1.0f;
    float fg = expmap(8, 160, gn), ah = AC(90), al = AC(5000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), y = 0;
        if (fz < 1) y += od_run(&s->od, &V, x, g, k) * (1 - fz);
        if (fz > 0) y += ffuzz(&s->ff, x, fg, 0.55f, 0, ah, al) * fz * 1.1f;
        L[i] = R[i] = tilt(&s->t, y, tn, ta) * out;
    }
}
IMPL(kilt);

/* ============================================================ Brown Study (plexi overdrive) */
typedef struct { amp_t a; lp1_t br; } charliebrown_t;
NOINIT(charliebrown)
static void charliebrown_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    charliebrown_t *s = st; float d = zv(c, 1); int brite = zo(c, 3);
    float g[2] = {expmap(1.5f, 12.0f, d), expmap(1.4f, 6.0f, d)}, b[2] = {0.12f, 0.2f};
    float t = zv(c, 2);
    eq3_set(&s->a.eq, 1.5f, 120, 3.5f, 800, 0.6f, kdb(t, 9) + (brite ? 3.0f : 0), 3000);
    float out = LV(zv(c, 0)), cp = AC(90), ml = AC(6000), ol = AC(7000), ab = AC(2500);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (brite) x += 0.8f * hp1(&s->br, x, ab);   /* the bright cap */
        L[i] = R[i] = amp_run(&s->a, x, 2, g, b, cp, ml, ol) * out;
    }
}
IMPL(charliebrown);

/* ============================================================ Timberline (signature drive + boost) */
typedef struct { od_t od; tilt_t t; lp1_t bh; } atplus_t;
NOINIT(atplus)
static void atplus_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    atplus_t *s = st; int r = zo(c, 3);
    static const odv_t V[3] = {{40, 650, 0.1f, 1.5f, 20, 6500, CL_SI_ASYM, 1.0f}, {40, 650, 0.1f, 2.0f, 55, 6500, CL_SI_ASYM, 1.0f},
                               {40, 600, 0.12f, 3.0f, 140, 6200, CL_SI_ASYM, 1.0f}};
    float k[3]; od_coefs(&V[r], k);
    float g = od_gain(&V[r], zv(c, 1)), tn = zv(c, 2), ta = AC(850), out = LV(zv(c, 0));
    float bo = c->fs[0] ? db2g(zv(c, 4) * 18.0f) : 1.0f;
    for (int i = 0; i < n; i++) {
        float y = tilt(&s->t, od_run(&s->od, &V[r], mono(L, R, i), g, k), tn, ta) * out;
        if (c->fs[0]) y = sat(y * bo * 0.8f) / 0.8f;   /* the boost after it (clean until it runs out of headroom) */
        L[i] = R[i] = y;
    }
}
IMPL(atplus);

/* ============================================================ Halfhorse (transparent overdrive: clean + Ge drive) */
typedef struct { lp1_t hp, pre, post, cl, tr; } notaklon_t;
NOINIT(notaklon)
static void notaklon_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    notaklon_t *s = st;
    float gk = zv(c, 0), g = expmap(1.6f, 70.0f, gk), tre = zv(c, 1), out = LV(zv(c, 2)) * 1.25f;
    float clean = 0.9f * (1.0f - gk) + 0.12f;   /* the dual-gang gain pot: drive up, clean down */
    float ap = AC(1600), apo = AC(6500), at = AC(1100);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.0015f);
        float lo = lp1(&s->pre, x, ap);
        float d = (x - lo) * g + lo * sqrtf(g);   /* a mid-forward gain */
        d = 0.5f * knee2(d * 1.4f) / 0.8f;        /* germanium diodes: soft */
        d = lp1(&s->post, d, apo);
        float y = d + x * clean * 1.4f;           /* summed with the clean path */
        float h = hp1(&s->tr, y, at);             /* the active treble */
        y += h * (tre - 0.5f) * 2.2f;
        L[i] = R[i] = y * out;
    }
}
IMPL(notaklon);

/* ============================================================ Still House (hot green-box) */
typedef struct { od_t od; tilt_t t; } moonshine_t;
NOINIT(moonshine)
static void moonshine_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    moonshine_t *s = st; int hot = zo(c, 3);
    const odv_t V = {30, hot ? 450.0f : 600.0f, hot ? 0.2f : 0.08f, 2.5f, hot ? 220.0f : 100.0f, 6200, CL_SI, 1.0f};
    float k[3]; od_coefs(&V, k);
    float g = od_gain(&V, zv(c, 1)), tn = zv(c, 2), ta = AC(780), out = LV(zv(c, 0)) * 0.95f;
    for (int i = 0; i < n; i++) L[i] = R[i] = tilt(&s->t, od_run(&s->od, &V, mono(L, R, i), g, k), tn, ta) * out;
}
IMPL(moonshine);

/* ============================================================ Twin Bore (two drives) */
typedef struct { od_t a, b; tilt_t ta, tb; lp1_t cl; } doublebarrel_t;
NOINIT(doublebarrel)
static void doublebarrel_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    doublebarrel_t *s = st;
    static const odv_t VA = {30, 550, 0.12f, 2.5f, 160, 6000, CL_SI, 1.0f};    /* hot green-box */
    static const odv_t VB = {30, 900, 0.3f, 1.4f, 35, 8000, CL_SI_ASYM, 0.9f};  /* open, transparent */
    float ka[3], kb[3]; od_coefs(&VA, ka); od_coefs(&VB, kb);
    float ga = od_gain(&VA, zv(c, 1)), gb = od_gain(&VB, zv(c, 4)), tna = zv(c, 2), tnb = zv(c, 5);
    float oa = LV(zv(c, 0)) * 1.2f, ob = LV(zv(c, 3)) * 1.2f, af = AC(800), bf = AC(1200);
    int ba = zo(c, 6), onA = c->fs[0], onB = c->fs[1];
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        for (int st2 = 0; st2 < 2; st2++) {
            int which = ba ? !st2 : st2;
            if (which == 0 && onA) x = tilt(&s->ta, od_run(&s->a, &VA, x * 1.0f, ga, ka), tna, af) * oa;
            if (which == 1 && onB) {
                float d = od_run(&s->b, &VB, x, gb, kb);
                x = tilt(&s->tb, d * 0.8f + x * 0.35f, tnb, bf) * ob;   /* the open drive keeps some clean */
            }
        }
        L[i] = R[i] = x;
    }
}
IMPL(doublebarrel);

/* ============================================================ Paintbox Console (console preamp) */
typedef struct { lp1_t hp, hpf; eq3_t eq; tstage_t s1, s2; lp1_t air, t1; } colourbox_t;
NOINIT(colourbox)
static void colourbox_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    colourbox_t *s = st;
    static const float STEP[5] = {1.0f, 2.5f, 6.0f, 14.0f, 32.0f}, MF[3] = {360, 700, 1600};
    float g = STEP[zo(c, 1)] * expmap(0.6f, 2.5f, zv(c, 2));
    eq3_set(&s->eq, kdb(zv(c, 5), 15), 100, kdb(zv(c, 4), 15), MF[zo(c, 6)], 0.8f, kdb(zv(c, 3), 15), 9000);
    int hpf = zo(c, 7), air = zo(c, 8);
    float out = LV(zv(c, 0)) * 1.1f / (0.7f + 0.3f * sqrtf(g)), ahp = AC(150), aair = AC(8000);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.002f);
        if (hpf) x = hp1(&s->hpf, x, ahp);
        float y = tstage(&s->s1, x, g, 0.003f, AC(14000), 0.08f);   /* the transformer and the first stage */
        y = tstage(&s->s2, y * 0.8f, 1.6f, 0.003f, AC(16000), 0.04f);
        y = eq3(&s->eq, y);
        if (air) y += 0.6f * hp1(&s->air, y, aair);
        L[i] = R[i] = y * out;
    }
}
IMPL(colourbox);

/* ============================================================ Cassette Four (portastudio preamp) */
typedef struct { lp1_t hp, lp; bq_t hi, lo; bqc_t chi, clo; float hiss; uint32_t seed; } gainstage424_t;
static void gainstage424_init(void *st, zb_ctx_t *c) { (void)c; ((gainstage424_t *)st)->seed = 0x424u; }
static void gainstage424_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    gainstage424_t *s = st;
    static const float ST[3] = {1.0f, 3.0f, 9.0f};
    float g = ST[zo(c, 4)] * expmap(1.0f, 12.0f, zv(c, 1));
    bq_hs(&s->chi, 4500, kdb(zv(c, 2), 10)); bq_ls(&s->clo, 120, kdb(zv(c, 3), 10));
    float out = LV(zv(c, 0)) * 1.2f / (0.6f + 0.4f * sqrtf(g)), al = AC(9000);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.004f);
        float y = x * g;
        y = y > 0 ? sat(y * 0.9f) : sat(y * 1.2f) * 0.85f;   /* a discrete transistor preamp: lopsided */
        y = lp1(&s->lp, y, al);
        y = bq_run(&s->lo, &s->clo, bq_run(&s->hi, &s->chi, y));
        L[i] = R[i] = y * out;
    }
}
IMPL(gainstage424);

/* ============================================================ Juicer (studio compressor + dirt) */
typedef struct { comp_t cp; tilt_t t; lp1_t sc; } pulpnpeel_t;
NOINIT(pulpnpeel)
static void pulpnpeel_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    pulpnpeel_t *s = st;
    float amt = zv(c, 1), th = -12.0f - 30.0f * amt, ratio = 2.0f + 8.0f * amt, bl = zv(c, 2), tn = zv(c, 3);
    float mk = db2g(-th * (1.0f - 1.0f / ratio) * 0.6f), out = vol_taper(zv(c, 0)) * 1.6f, ta = AC(1200);
    int dirt = zo(c, 4);
    float att = AC(300), rel = AC(6);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float gn = comp_gain(&s->cp, x, th, ratio, 8.0f, att, rel);
        float y = x * gn * mk;
        if (dirt) y = sat(y * 2.5f) / 2.0f;
        y = y * bl + x * (1.0f - bl);
        L[i] = R[i] = tilt(&s->t, y, tn, ta) * out;
    }
}
IMPL(pulpnpeel);

/* ============================================================ delay helpers (mono in, stereo out) */
static const float RATIO3[3] = {1.0f, 0.75f, 0.5f};
typedef struct { dly_t d; bbd_t col; float cur, ph; tape_t tp; lp1_t eq, eh; uint32_t seed; } bbdly_t;

/* ============================================================ Bobcat (analog-style delay) */
typedef struct { bbdly_t a; } panthercub_t;
NOINIT(panthercub)
static void panthercub_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    panthercub_t *s = st;
    float ms = zv(c, 2) * RATIO3[zo(c, 6)], fb = zv(c, 1) * 1.05f, rate = expmap(0.1f, 6.0f, zv(c, 3)), dep = zv(c, 4);
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    float tgt = ms2s(ms), eqk = zv(c, 5), ae = AC(expmap(800, 5000, eqk));
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float t = glide_to(&s->a.cur, tgt, 0.0004f);
        s->a.ph += rate / SR; if (s->a.ph >= 1) s->a.ph -= 1;
        float r = dly_read(&s->a.d, t + dep * ms2s(4.0f) * (1.0f + fsin01(s->a.ph)));
        float w = bbd_color(&s->a.col, r, ms);
        w = lp1(&s->a.eq, w, ae) * (1.4f - 0.4f * eqk) + (w - s->a.eq.z) * eqk * 0.6f;
        dly_push(&s->a.d, x + sat(w * fb));
        L[i] = x * dry + w * wet; R[i] = x * dry + w * wet * 0.96f;
    }
}
IMPL(panthercub);

/* ============================================================ Waving Cat (tape-style delay) */
typedef struct { bbdly_t a; } luckycat_t;
static void luckycat_init(void *st, zb_ctx_t *c) { (void)c; ((luckycat_t *)st)->a.seed = 0xca7u; }
static void luckycat_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    luckycat_t *s = st;
    float ms = zv(c, 2) * RATIO3[zo(c, 6)], fb = zv(c, 1) * 1.05f, wow = zv(c, 4), rate = zv(c, 3);
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    float tgt = ms2s(ms), bw = expmap(1500, 9000, zv(c, 5));
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float t = glide_to(&s->a.cur, tgt, 0.0002f);
        float m = tape_mod(&s->a.tp, wow * (0.5f + rate), wow * rate, &s->a.seed);
        float w = tape_color(&s->a.tp, dly_read(&s->a.d, t + m), 1.3f, bw);
        dly_push(&s->a.d, x + sat(w * fb * 1.1f) / 1.1f);
        L[i] = x * dry + w * wet; R[i] = x * dry + w * wet;
    }
}
IMPL(luckycat);

/* ============================================================ Dairy Run (slapback + boost) */
typedef struct { bbdly_t a; srr_t sr; } milkman_t;
static void milkman_init(void *st, zb_ctx_t *c) { (void)c; ((milkman_t *)st)->a.seed = 0x311u; }
static void milkman_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    milkman_t *s = st;
    float tgt = ms2s(zv(c, 1)), fb = zv(c, 2) * 0.9f, bo = db2g(zv(c, 3) * 15.0f), lofi = zo(c, 4);
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    for (int i = 0; i < n; i++) {
        float x = sat(mono(L, R, i) * bo * 0.9f) / 0.9f;
        float t = glide_to(&s->a.cur, tgt, 0.0005f);
        float r = dly_read(&s->a.d, t + (lofi ? tape_mod(&s->a.tp, 0.25f, 0.4f, &s->a.seed) : 0));
        float w = lofi ? tape_color(&s->a.tp, crush(srr(&s->sr, r, 12000), 10), 1.8f, 2800) : r;
        dly_push(&s->a.d, x + w * fb);
        L[i] = R[i] = x * dry + w * wet;
    }
}
IMPL(milkman);

/* ============================================================ Narwhal (photocell vibe) */
typedef struct { vibe_t v; float ph; } unicorn_t;
NOINIT(unicorn)
static void unicorn_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    unicorn_t *s = st;
    float dep = zv(c, 0), hz = zv(c, 1), out = vol_taper(zv(c, 2)) * 1.6f; int vib = zo(c, 3);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float l = fsin01(s->ph); l = l > 0 ? l : l * 0.7f;   /* the lamp's throb is lopsided */
        float w = vibe(&s->v, x, l, dep);
        float y = vib ? w : 0.5f * (x + w) * 1.1f;
        L[i] = R[i] = y * out;
    }
}
IMPL(unicorn);

/* ============================================================ Regent (BBD chorus / vibrato) */
typedef struct { md_t m; float ph; lp1_t lp, eq; } emperor_t;
NOINIT(emperor)
static void emperor_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    emperor_t *s = st;
    float out = vol_taper(zv(c, 0)) * 1.6f, eqk = zv(c, 1), dep = zv(c, 2), hz = zv(c, 3); int vib = zo(c, 4);
    float base = ms2s(vib ? 4.0f : 7.5f), sw = ms2s(0.4f + 4.0f * dep), ae = AC(expmap(1500, 9000, eqk)), al = AC(7000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        md_push(&s->m, x);
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float w = lp1(&s->lp, md_read(&s->m, base + sw * (0.5f + 0.5f * tri01(s->ph))), al);
        w = lp1(&s->eq, w, ae);
        float y = vib ? w : 0.5f * (x + w) * 1.15f;
        float y2 = vib ? w : 0.5f * (x - 0.2f * w + w * 0.9f) * 1.15f;
        L[i] = y * out; R[i] = y2 * out;
    }
}
IMPL(emperor);

/* ============================================================ Ebbtide (tremolo, sine to square) */
typedef struct { float ph; } tidewater_t;
NOINIT(tidewater)
static void tidewater_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    tidewater_t *s = st;
    float out = vol_taper(zv(c, 0)) * 1.6f, dep = zv(c, 1), hz = zv(c, 2), shp = zv(c, 3);
    for (int i = 0; i < n; i++) {
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float l = sat(fsin01(s->ph) * (1.0f + 9.0f * shp)) / sat(1.0f + 9.0f * shp);
        float g = 1.0f - dep * (0.5f + 0.5f * l);
        L[i] *= g * out; R[i] *= g * out;
    }
}
IMPL(tidewater);

/* ============================================================ Coil Tank (spring reverb) */
typedef struct { spring_t sp; lp1_t hp; } springtank_t;
NOINIT(springtank)
static void springtank_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    springtank_t *s = st;
    float dwell = zv(c, 1), tn = zv(c, 2), drv = 0.6f + 2.2f * dwell;
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), yl, yr;
        spring_run(&s->sp, sat(hp1(&s->hp, x, 0.02f) * drv) / sqrtf(drv), 0.35f + 0.55f * dwell, tn, &yl, &yr);
        L[i] = x * dry + yl * wet * 1.4f; R[i] = x * dry + yr * wet * 1.4f;
    }
}
IMPL(springtank);

/* ============================================================ Gila Queen (octave-up fuzz) */
typedef struct { lp1_t hp, lp, t; oct_t o; ff_t ff; } lizardqueen_t;
NOINIT(lizardqueen)
static void lizardqueen_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    lizardqueen_t *s = st;
    float fz = zv(c, 1), g = expmap(6, 180, fz), tn = zv(c, 2), oc = zv(c, 3), out = LV(zv(c, 0)) * 0.9f;
    float at = AC(expmap(700, 6000, tn)), ah = AC(100), al = AC(6000);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.006f);
        float o = oct_up(&s->o, x * 2.0f);
        float y = ffuzz(&s->ff, x * (1.0f - oc) + o * oc * 1.3f, g, 0.5f, 0, ah, al);
        L[i] = R[i] = lp1(&s->t, y, at) * out * 1.3f;
    }
}
IMPL(lizardqueen);

/* ============================================================ Grin (two-transistor fuzz) */
typedef struct { ff_t ff; lp1_t tone; } smiley_t;
NOINIT(smiley)
static void smiley_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    smiley_t *s = st; int si = zo(c, 2);
    float g = expmap(si ? 10.0f : 6.0f, si ? 300.0f : 120.0f, zv(c, 1)), out = LV(zv(c, 0)) * (si ? 0.8f : 1.1f);
    float ah = AC(si ? 140.0f : 70.0f), al = AC(si ? 7000.0f : 4200.0f);
    for (int i = 0; i < n; i++) L[i] = R[i] = ffuzz(&s->ff, mono(L, R, i), g, 0.5f, !si, ah, al) * out;
}
IMPL(smiley);

/* ============================================================ Bentback (three-transistor fuzz) */
typedef struct { lp1_t hp, s1, s2, lp, t; bq_t pk; bqc_t cpk; } bender_t;
static void bender_init(void *st, zb_ctx_t *c) { (void)c; bq_peak(&((bender_t *)st)->cpk, 900, 0.9f, 5); }
static void bender_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    bender_t *s = st;
    float a = zv(c, 1), g = expmap(8, 400, a), out = LV(zv(c, 0)) * 0.9f, at = AC(expmap(900, 7000, zv(c, 2)));
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.012f);
        x = bq_run(&s->pk, &s->cpk, x);
        float y = clip_el(CL_GE, x * sqrtf(g));                       /* the first transistor, early */
        y = clip_el(CL_GE, hp1(&s->s1, y, 0.01f) * sqrtf(g) * 0.7f);   /* the second and third: a hard, biting clip */
        y = knee4(hp1(&s->s2, y, 0.004f) * 2.2f);
        y = lp1(&s->t, lp1(&s->lp, y, AC(6500)), at);
        L[i] = R[i] = y * out;
    }
}
IMPL(bender);

/* ============================================================ Midnight Hollow (mid sweep) */
typedef struct { bq_t m; bqc_t cm; } hauntingmids_t;
NOINIT(hauntingmids)
static void hauntingmids_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    hauntingmids_t *s = st;
    bq_peak(&s->cm, zv(c, 2), zo(c, 3) ? 2.4f : 0.7f, kdb(zv(c, 1), 15));
    float out = vol_taper(zv(c, 0)) * 1.6f;
    for (int i = 0; i < n; i++) L[i] = R[i] = sat(bq_run(&s->m, &s->cm, mono(L, R, i)) * 0.9f) / 0.9f * out;
}
IMPL(hauntingmids);

/* ============================================================ Peroxide (pitch vibrato) */
typedef struct { md_t m; float ph; lp1_t t; } artificialblonde_t;
NOINIT(artificialblonde)
static void artificialblonde_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    artificialblonde_t *s = st;
    float out = vol_taper(zv(c, 0)) * 1.6f, hz = zv(c, 1), dep = zv(c, 2), at = AC(expmap(1500, 12000, zv(c, 3)));
    float sw = ms2s(0.2f + 6.0f * dep * dep) / (0.5f + hz * 0.3f), base = ms2s(1.0f) + sw;
    for (int i = 0; i < n; i++) {
        md_push(&s->m, mono(L, R, i));
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        L[i] = R[i] = lp1(&s->t, md_read(&s->m, base + sw * fsin01(s->ph)), at) * out;
    }
}
IMPL(artificialblonde);

/* ============================================================ Halo Ring (ring modulator) */
typedef struct { float ph, hz; } ringmod_t;
NOINIT(ringmod)
static void ringmod_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    ringmod_t *s = st;
    float tgt = zv(c, 1), out = vol_taper(zv(c, 0)) * 1.6f; int sq = zo(c, 3);
    float dry, wet; mix_eqp(zv(c, 2), &dry, &wet);
    for (int i = 0; i < n; i++) {
        s->hz += 0.002f * (tgt - s->hz);
        float x = mono(L, R, i);
        L[i] = R[i] = (x * dry + ring(x, &s->ph, s->hz, sq) * wet * 1.3f) * out;
    }
}
IMPL(ringmod);

/* ============================================================ Laurel (clean boost) */
typedef struct { lp1_t br, hp; } prestige_t;
NOINIT(prestige)
static void prestige_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    prestige_t *s = st;
    float g = db2g(-4.0f + 24.0f * zv(c, 0)); int br = zo(c, 1); float ab = AC(2500);
    for (int i = 0; i < n; i++) {
        float x = hp1(&s->hp, mono(L, R, i), 0.003f);
        if (br) x += 0.7f * hp1(&s->br, x, ab);
        float y = x * g;
        L[i] = R[i] = sat(y * 0.7f) / 0.7f;   /* clean until the last few dB of the rail */
    }
}
IMPL(prestige);
