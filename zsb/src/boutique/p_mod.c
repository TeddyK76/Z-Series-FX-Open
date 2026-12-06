/* p_mod.c -- Z-Boutique 2.0's boutique modulation pedals: choruses, vibratos, phasers, tremolos, a rotary, an
 * envelope filter, a lo-fi modulator and a playback sampler. Control indices follow tools/boutique/pedals2.py. */
#include "zb.h"
#include "circ.h"

#define IMPL(name) const zb_impl_t ZBI_##name = {sizeof(name##_t), name##_init, name##_run}
#define NOINIT(name) static void name##_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }

/* ============================================================ Juniper (chorus / vibrato with LAG and a D-C-V blend) */
typedef struct { md_t m; float ph; rnd_t r; uint32_t seed; lp1_t lp; } julia_t;
static void julia_init(void *st, zb_ctx_t *c) { (void)c; ((julia_t *)st)->seed = 0x1a1au; }
static void julia_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    julia_t *s = st;
    float hz = zv(c, 0), dep = zv(c, 1), lag = zv(c, 2), dcv = zv(c, 3); int wv = zo(c, 4);
    float base = ms2s(2.0f + 22.0f * lag), sw = ms2s(0.3f + 5.0f * dep);
    /* D-C-V: dry only, half dry half wet (chorus), wet only (vibrato) */
    float wet = dcv < 0.5f ? dcv : 0.5f + (dcv - 0.5f), dry = dcv < 0.5f ? 1.0f - dcv : 1.0f - dcv;
    float al = AC(8000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        md_push(&s->m, x);
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float l = wv == 0 ? tri01(s->ph) : wv == 1 ? fsin01(s->ph) : rnd_run(&s->r, hz * 2.0f, 0.8f, &s->seed);
        float w = lp1(&s->lp, md_read(&s->m, base + sw * (0.5f + 0.5f * l)), al);
        L[i] = R[i] = (x * dry + w * wet) * 1.2f;
    }
}
IMPL(julia);

/* ============================================================ Obelisk (five-shape tap tremolo, harmonic mode) */
typedef struct { float ph; lp1_t sp; } monument_t;
NOINIT(monument)
static void monument_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    monument_t *s = st;
    static const float DIV[3] = {1.0f, 2.0f, 3.0f};
    float out = vol_taper(zv(c, 0)) * 1.6f, dep = zv(c, 1), hz = zv(c, 2) * DIV[zo(c, 4)]; int w = zo(c, 3);
    float as = AC(800);
    for (int i = 0; i < n; i++) {
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float x = mono(L, R, i), y;
        if (w == 4) {   /* harmonic: lows and highs swap */
            float lo = lp1(&s->sp, x, as), hi = x - lo, l = fsin01(s->ph);
            y = lo * (1.0f - dep * (0.5f + 0.5f * l)) + hi * (1.0f - dep * (0.5f - 0.5f * l));
        } else {
            static const int SH[4] = {0, 2, 1, -1};
            float g = SH[w] >= 0 ? trem_gain(s->ph, SH[w], dep) : 1.0f - dep * (1.0f - s->ph);
            y = x * g;
        }
        L[i] = R[i] = y * out;
    }
}
IMPL(monument);

/* ============================================================ Undertow (super chorus) */
typedef struct { md_t m; float ph, fb; lp1_t lp; } seamachine_t;
NOINIT(seamachine)
static void seamachine_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    seamachine_t *s = st;
    float dep = zv(c, 0), hz = zv(c, 1), dim = zv(c, 2), warp = zv(c, 3), fbk = zv(c, 4) * 0.75f;
    float dry, wet; mix_law(zv(c, 5), &dry, &wet);
    float base = ms2s(4.0f + 26.0f * dim), sw = ms2s(0.5f + 8.0f * dep), al = AC(6000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        md_push(&s->m, x + s->fb * fbk);
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float p = s->ph + warp * 0.25f * fsin01(s->ph * 2.0f);   /* WARP bends the sweep */
        float l = fsin01(p), l2 = fsin01(p + 0.33f);
        float a = md_read(&s->m, base + sw * (0.5f + 0.5f * l)), b = md_read(&s->m, base * 1.13f + sw * (0.5f + 0.5f * l2));
        s->fb = lp1(&s->lp, a, al);
        L[i] = x * dry + a * wet; R[i] = x * dry + b * wet;
    }
}
IMPL(seamachine);

/* ============================================================ Prismatic (polyphonic pitch modulation) */
typedef struct { ps_t p1, p2; float ph, fb; lp1_t t; } rainbow_t;
NOINIT(rainbow)
static void rainbow_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    rainbow_t *s = st;
    float trk = zv(c, 0), pk = zv(c, 1), pri = zv(c, 2), sec = zv(c, 3), at = AC(expmap(1000, 12000, zv(c, 4)));
    float mg = c->fs[0] ? 0.95f : zv(c, 5) * 0.85f;
    float semi = (pk - 0.5f) * 24.0f, ratio = powf(2.0f, semi / 12.0f), rate = 0.1f + 6.0f * trk * trk;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        s->ph += rate / SR; if (s->ph >= 1) s->ph -= 1;
        float in = x + s->fb * mg;
        float a = ps_run(&s->p1, in, ratio * (1.0f + 0.01f * fsin01(s->ph)), 1600);
        float b = ps_run(&s->p2, in, ratio * (1.0f + 0.06f * fsin01(s->ph + 0.5f)), 2200);   /* the modulated second voice */
        float w = lp1(&s->t, a * pri + b * sec, at);
        s->fb = sat(w);
        L[i] = x * 0.6f + w; R[i] = x * 0.6f + w * 0.95f;
    }
}
IMPL(rainbow);

/* ============================================================ Gravity Well (4/6/8 stage phaser) */
typedef struct { phz_t p; float ph; } grandorbiter_t;
NOINIT(grandorbiter)
static void grandorbiter_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    grandorbiter_t *s = st;
    static const int NS[3] = {4, 6, 8};
    float hz = zv(c, 0), wid = zv(c, 1), fb = zv(c, 2) * 0.8f; int ns = NS[zo(c, 4)];
    float dry, wet; mix_eqp(zv(c, 3), &dry, &wet);
    float a = 0; int cnt = 0;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        if (cnt-- <= 0) { cnt = 4; float l = 0.5f + 0.5f * tri01(s->ph); a = ap1_coef(expmap(120, 120 + 3800 * wid, l * l)); }
        float w = phaser(&s->p, x, ns, a, fb);
        L[i] = R[i] = (x * dry + w * wet) * 1.15f;
    }
}
IMPL(grandorbiter);

/* ============================================================ Shoreline (random pitch wobble + low-pass gate) */
typedef struct { md_t m; rnd_t r; uint32_t seed; svf_t f; svfc_t fc; env_t e; int cnt; } shallowwater_t;
static void shallowwater_init(void *st, zb_ctx_t *c) { (void)c; ((shallowwater_t *)st)->seed = 0x5ea5u; }
static void shallowwater_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    shallowwater_t *s = st;
    float rate = expmap(0.3f, 12.0f, zv(c, 0)), wid = zv(c, 1), lpf = zv(c, 2), damp = zv(c, 3), sens = zv(c, 4); int lpg = zo(c, 5);
    float base = ms2s(1.0f) + ms2s(8.0f * wid);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        md_push(&s->m, x);
        float l = rnd_run(&s->r, rate, 0.95f, &s->seed);
        float y = md_read(&s->m, base + ms2s(7.0f * wid) * l);
        float e = env_run(&s->e, x, 0.03f, 0.0004f);
        if (--s->cnt <= 0) {
            s->cnt = 8;
            float fc = expmap(250, 12000, lpf) * (lpg ? (0.15f + 4.0f * clampf(e * sens * 12.0f, 0, 1)) : 1.0f);
            svf_set(&s->fc, fc, 0.6f + 5.0f * damp);
        }
        y = svf_lp(&s->f, &s->fc, y);
        if (lpg) y *= clampf(0.15f + e * sens * 25.0f, 0, 1);   /* the gate: quieter as well as darker */
        L[i] = R[i] = y * 1.1f;
    }
}
IMPL(shallowwater);

/* ============================================================ Rotunda (rotary speaker) */
typedef struct { md_t hm, dm; lp1_t xo, hp; float hph, dph, hs, ds; } lex_t;
NOINIT(lex)
static void lex_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    lex_t *s = st;
    float drv = 1.0f + 6.0f * zv(c, 0), horn = zv(c, 1), mic = zv(c, 2), fast = 0.6f + 0.6f * zv(c, 3);
    float acc = expmap(0.00002f, 0.0004f, 1.0f - zv(c, 4));
    float ht = c->fs[0] ? 6.8f * fast : 0.8f, dt = c->fs[0] ? 5.9f * fast : 0.66f;   /* horn and drum target speeds, Hz */
    float ax = AC(800), w = 1.0f - 0.6f * mic;
    for (int i = 0; i < n; i++) {
        float x = sat(mono(L, R, i) * drv) / sqrtf(drv);
        s->hs += acc * 1.6f * (ht - s->hs); s->ds += acc * (dt - s->ds);   /* the horn spins up faster than the drum */
        s->hph += s->hs / SR; if (s->hph >= 1) s->hph -= 1;
        s->dph += s->ds / SR; if (s->dph >= 1) s->dph -= 1;
        float lo = lp1(&s->xo, x, ax), hi = x - lo;
        md_push(&s->hm, hi); md_push(&s->dm, lo);
        float hs = fsin01(s->hph), hc = fcos01(s->hph), ds = fsin01(s->dph);
        float hl = md_read(&s->hm, ms2s(1.5f) + ms2s(0.9f) * hs) * (1.0f - 0.45f * w * hc);
        float hr = md_read(&s->hm, ms2s(1.5f) - ms2s(0.9f) * hs) * (1.0f + 0.45f * w * hc);
        float dl = md_read(&s->dm, ms2s(2.0f) + ms2s(0.6f) * ds) * (1.0f - 0.25f * w * ds);
        float dr = md_read(&s->dm, ms2s(2.0f) - ms2s(0.6f) * ds) * (1.0f + 0.25f * w * ds);
        float hg = 0.4f + 1.2f * horn, dg = 1.6f - 1.0f * horn;
        L[i] = hl * hg + dl * dg; R[i] = hr * hg + dr * dg;
    }
}
IMPL(lex);

/* ============================================================ Tinder (vintage tremolos + reverbs) */
typedef struct { float ph; lp1_t sp; fdn_t f; spring_t sp2; lp1_t col; } flint_t;
static void flint_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((flint_t *)st)->f); }
static void flint_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    flint_t *s = st;
    float hz = zv(c, 0), dep = zv(c, 1); int tt = zo(c, 2), rt = zo(c, 3);
    float col = zv(c, 4), dec = zv(c, 5);
    float dry, wet; mix_law(zv(c, 6), &dry, &wet);
    if (rt == 1) fdn_set(&s->f, 0.8f, 0.6f + 3.0f * dec, expmap(2500, 12000, col), 2, 0.6f, 5);
    else if (rt == 2) fdn_set(&s->f, 2.2f, 1.0f + 5.0f * dec, expmap(2000, 9000, col), 6, 0.4f, 25);
    float as = AC(700), ac = AC(expmap(1500, 9000, col));
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), y = x;
        if (c->fs[0]) {
            s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
            if (tt == 0) { float lo = lp1(&s->sp, x, as), hi = x - lo, l = fsin01(s->ph); y = lo * (1 - dep * (0.5f + 0.5f * l)) + hi * (1 - dep * (0.5f - 0.5f * l)); }
            else if (tt == 1) y = x * trem_gain(s->ph, 0, dep);
            else y = x * trem_gain(s->ph, 3, dep) * (1.0f + 0.1f * dep);   /* bias: lopsided, a little louder */
        }
        float ol = y, orr = y;
        if (c->fs[1]) {
            float wl, wr;
            if (rt == 0) spring_run(&s->sp2, y, 0.4f + 0.5f * dec, col, &wl, &wr);
            else { fdn_run(&s->f, y, y, &wl, &wr); wl = lp1(&s->col, wl, ac); }
            ol = y * dry + wl * wet * 1.3f; orr = y * dry + wr * wet * 1.3f;
        }
        L[i] = ol; R[i] = orr;
    }
}
IMPL(flint);

/* ============================================================ Chrysalis (morphing 4..12 stage phaser) */
typedef struct { phz_t p; float ph; } larva_t;
NOINIT(larva)
static void larva_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    larva_t *s = st;
    float hz = zv(c, 0), dep = zv(c, 1), mo = zv(c, 2), fb = zv(c, 3) * 0.85f;
    int ns = 4 + 2 * (int)(mo * 4.0f + 0.5f); if (ns > 12) ns = 12;
    float dry, wet; mix_eqp(zv(c, 4), &dry, &wet);
    float a = 0; int cnt = 0;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        if (cnt-- <= 0) { cnt = 4; float l = 0.5f + 0.5f * fsin01(s->ph); a = ap1_coef(expmap(150, 150 + 3500 * dep, l)); }
        float w = phaser(&s->p, x, ns, a, fb);
        L[i] = R[i] = (x * dry + w * wet) * 1.15f;
    }
}
IMPL(larva);

/* ============================================================ Bloomfilter (envelope filter) */
typedef struct { ewah_t w; } mutron_t;
NOINIT(mutron)
static void mutron_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    mutron_t *s = st;
    float gain = expmap(1, 20, zv(c, 0)), q = 0.7f + 4.0f * zv(c, 1); int mode = zo(c, 2), hi = zo(c, 3), down = zo(c, 4);
    float base = down ? (hi ? 3500.0f : 1600.0f) : (hi ? 450.0f : 220.0f), oct = hi ? 3.0f : 2.6f;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        L[i] = R[i] = ewah(&s->w, x, x, base, oct, gain, q, mode, down) * (mode == 1 ? 1.0f + 0.5f * q : 1.0f);
    }
}
IMPL(mutron);

/* ============================================================ Slicer (optical tremolo, soft or hard) */
typedef struct { float ph, lag; } supatrem_t;
NOINIT(supatrem)
static void supatrem_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    supatrem_t *s = st;
    float out = vol_taper(zv(c, 0)) * 1.6f, hz = zv(c, 1), dep = zv(c, 2); int hard = zo(c, 3);
    for (int i = 0; i < n; i++) {
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float tgt = hard ? (s->ph < 0.5f ? 1.0f : 1.0f - dep) : trem_gain(s->ph, 3, dep);
        s->lag += (hard ? 0.05f : 0.01f) * (tgt - s->lag);   /* a hard chop still has the photocell's tiny lag */
        L[i] *= s->lag * out; R[i] *= s->lag * out;
    }
}
IMPL(supatrem);

/* ============================================================ Cartwheel (lo-fi BBD chorus / vibrato) */
typedef struct { md_t m; float ph; rnd_t r; uint32_t seed; lp1_t lp, hp; hissg_t hg; } somersault_t;
static void somersault_init(void *st, zb_ctx_t *c) { (void)c; ((somersault_t *)st)->seed = 0x50e5u; }
static void somersault_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    somersault_t *s = st;
    float hz = zv(c, 0), dep = zv(c, 1), grit = zv(c, 2); int vib = zo(c, 4);
    float dry, wet; mix_law(zv(c, 3), &dry, &wet);
    if (vib) { dry = 0; wet = 1; }
    float base = ms2s(5.0f), sw = ms2s(0.5f + 6.0f * dep), al = AC(expmap(9000, 2200, grit));
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        md_push(&s->m, sat(x * (1.0f + 4.0f * grit)) / (1.0f + 2.0f * grit));
        s->ph += hz / SR; if (s->ph >= 1) s->ph -= 1;
        float l = fsin01(s->ph) + grit * 0.4f * rnd_run(&s->r, 9.0f, 0.7f, &s->seed);
        float w = md_read(&s->m, base + sw * (0.5f + 0.5f * l));
        w = lp1(&s->lp, w, al) + grit * 0.004f * frand(&s->seed) * hiss_gate(&s->hg, x);
        w = hp1(&s->hp, w, 0.006f);
        L[i] = R[i] = (x * dry + w * wet) * 1.15f;
    }
}
IMPL(somersault);

/* ============================================================ Five Count (playback sampler) */
typedef struct { dly_t d; float rp, xf; int held, held_len, cnt; uint32_t seed; float gl_ph, gl_pos; } count5_t;
static void count5_init(void *st, zb_ctx_t *c) { (void)c; ((count5_t *)st)->seed = 0xc5u; }
static void count5_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    count5_t *s = st;
    int m = zo(c, 0); float win = clampf(ms2s(zv(c, 1)), 512, DLY_LEN / 2 - 8), fine = zv(c, 2), fb = zv(c, 3) * 0.9f;
    float dry, wet; mix_law(zv(c, 4), &dry, &wet);
    static const float SPD[5] = {1.0f, -1.0f, 2.0f, 0.5f, 1.0f};
    float sp = SPD[m] * fine;
    int hold = c->fs[0];
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        /* the read head runs through the last window at its own speed, behind the write head */
        s->rp += sp;
        if (s->rp >= win) s->rp -= win;
        if (s->rp < 0) s->rp += win;
        if (m == 4 && --s->cnt <= 0) {   /* glitch: jumps to a random slice now and then */
            s->cnt = (int)(SR * (0.06f + 0.2f * urand(&s->seed)));
            s->rp = floorf(urand(&s->seed) * 8.0f) * win / 8.0f;
        }
        float pos = win - s->rp + 2.0f;
        float y = dly_read(&s->d, pos);
        float e = s->rp < 256 ? s->rp / 256.0f : (win - s->rp) < 256 ? (win - s->rp) / 256.0f : 1.0f;   /* fades at the loop seam */
        y *= e;
        if (!hold) dly_push(&s->d, x + y * fb);
        else { float r = dly_read(&s->d, win); dly_push(&s->d, r); }   /* held: the window keeps cycling */
        L[i] = R[i] = x * dry + y * wet;
    }
}
IMPL(count5);
