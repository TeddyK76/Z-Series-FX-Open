/* p_time.c -- Z-Boutique 2.0's boutique delays and reverbs. Control indices follow tools/boutique/pedals2.py.
 * Mono in (the sum of the inputs), stereo out. */
#include "zb.h"
#include "circ.h"

#define IMPL(name) const zb_impl_t ZBI_##name = {sizeof(name##_t), name##_init, name##_run}
#define NOINIT(name) static void name##_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }

/* ============================================================ Iron Spool (tape echo: fixed, multi-head, sound-on-sound) */
typedef struct { dly_t d; tape_t tp; float cur; uint32_t seed; lp1_t age; float hiss; hissg_t hg; } elcap_t;
static void elcap_init(void *st, zb_ctx_t *c) { (void)c; ((elcap_t *)st)->seed = 0xe1cau; }
static void elcap_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    elcap_t *s = st;
    int head = zo(c, 5); float ms = zv(c, 0) * (head == 2 ? 1.9f : 1.0f), fb = zv(c, 2), wow = zv(c, 3), age = zv(c, 4);
    if (head == 2) fb = 0.75f + 0.25f * fb;   /* sound on sound: long, near-endless layers */
    float dry, wet; mix_law(zv(c, 1), &dry, &wet);
    float tgt = ms2s(ms), bw = expmap(9000, 2200, age), ah = AC(expmap(40, 180, age));
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float t = glide_to(&s->cur, tgt, 0.00015f);
        float m = tape_mod(&s->tp, wow * 0.8f, wow * 0.6f, &s->seed);
        float r = dly_read(&s->d, t + m);
        if (head == 1) r = 0.55f * r + 0.35f * dly_read(&s->d, t * 0.5f + m) + 0.3f * dly_read(&s->d, t * 0.75f + m);   /* three heads */
        float w = tape_color(&s->tp, r, 1.2f + 1.5f * age, bw);
        w = hp1(&s->age, w, ah);
        w += age * 0.0015f * frand(&s->seed) * hiss_gate(&s->hg, x + w);
        dly_push(&s->d, x + sat(w * fb * 1.05f));
        L[i] = x * dry + w * wet; R[i] = x * dry + w * wet * 0.97f;
    }
}
IMPL(elcap);

/* ============================================================ Belle Echo (tape-echo preamp + echo) */
typedef struct { dly_t d; tape_t tp; float cur; uint32_t seed; lp1_t pre, pre2; } belle_t;
static void belle_init(void *st, zb_ctx_t *c) { (void)c; ((belle_t *)st)->seed = 0xbe11u; }
static void belle_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    belle_t *s = st;
    float tgt = ms2s(zv(c, 0)), fb = zv(c, 2) * 1.05f, rec = 1.0f + 4.0f * zv(c, 3), mod = zv(c, 4);
    float dry, wet; mix_law(zv(c, 1), &dry, &wet);
    float ap = AC(12000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float p = lp1(&s->pre, x > 0 ? sat(x * 1.3f) / 1.3f : sat(x * 1.5f) / 1.5f, ap) * 1.15f;   /* the preamp on everything */
        float t = glide_to(&s->cur, tgt, 0.0002f);
        float w = tape_color(&s->tp, dly_read(&s->d, t + tape_mod(&s->tp, mod, mod * 0.7f, &s->seed)), rec, 3800);
        dly_push(&s->d, p + sat(w * fb));
        L[i] = R[i] = p * dry + w * wet;
    }
}
IMPL(belle);

/* ============================================================ Matron (dark BBD delay that oscillates) */
typedef struct { dly_t d; bbd_t b; float cur, ph; lp1_t f; } meetmaude_t;
NOINIT(meetmaude)
static void meetmaude_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    meetmaude_t *s = st;
    float ms = zv(c, 0), fb = zv(c, 1) * 1.25f, mod = zv(c, 3), af = AC(expmap(700, 6000, zv(c, 4)));
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    float tgt = ms2s(ms);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float t = glide_to(&s->cur, tgt, 0.0003f);
        s->ph += 0.7f / SR; if (s->ph >= 1) s->ph -= 1;
        float w = bbd_color(&s->b, dly_read(&s->d, t * (1.0f + 0.012f * mod * fsin01(s->ph))), ms);
        w = lp1(&s->f, w, af);
        dly_push(&s->d, x + sat(w * fb));
        L[i] = R[i] = x * dry + w * wet;
    }
}
IMPL(meetmaude);

/* ============================================================ Oil Well (oil-can delay) */
typedef struct { dly_t d; float cur, ph; lp1_t lp, hp; rnd_t r; uint32_t seed; } blackfountain_t;
static void blackfountain_init(void *st, zb_ctx_t *c) { (void)c; ((blackfountain_t *)st)->seed = 0x011u; }
static void blackfountain_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    blackfountain_t *s = st;
    float tgt = ms2s(zv(c, 0)), fb = zv(c, 1) * 1.05f, rate = expmap(0.3f, 9.0f, zv(c, 3)), dep = zv(c, 4); int v = zo(c, 5);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    float al = AC(3200), sw = ms2s(v == 1 ? 3.0f : 6.0f) * dep;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float t = glide_to(&s->cur, tgt, v == 2 ? 0.00003f : 0.0003f);   /* BEND: the time glides slowly (pitch bends) */
        s->ph += rate / SR; if (s->ph >= 1) s->ph -= 1;
        float l = fsin01(s->ph) + 0.3f * rnd_run(&s->r, rate * 0.7f, 0.9f, &s->seed);   /* oil: an uneven smear */
        float r = 0.5f * (dly_read(&s->d, t + sw * l) + dly_read(&s->d, t * 1.004f + sw * fsin01(s->ph + 0.3f)));
        float w = hp1(&s->hp, lp1(&s->lp, r, al), 0.006f);
        dly_push(&s->d, x + sat(w * fb));
        L[i] = x * dry + w * wet; R[i] = x * dry + r * wet * 0.9f;
    }
}
IMPL(blackfountain);

/* ============================================================ Daydream Echo (delay + fuzz) */
typedef struct { dly_t d; float cur, ph; lp1_t f, hp; } echodream_t;
NOINIT(echodream)
static void echodream_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    echodream_t *s = st;
    float tgt = ms2s(zv(c, 0)), fb = zv(c, 1) * 1.1f, mod = zv(c, 3), af = AC(expmap(600, 9000, zv(c, 4))), fz = zv(c, 5);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    float g = expmap(1, 120, fz);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (fz > 0.02f) x = knee4(hp1(&s->hp, x, 0.01f) * g) * (0.3f + 0.2f / (1 + fz)) * (1.0f + 1.0f / g) * 0.6f;
        float t = glide_to(&s->cur, tgt, 0.0003f);
        s->ph += (0.2f + 4.0f * mod) / SR; if (s->ph >= 1) s->ph -= 1;
        float w = lp1(&s->f, dly_read(&s->d, t + ms2s(5.0f) * mod * fsin01(s->ph)), af);
        dly_push(&s->d, x + sat(w * fb));
        L[i] = x * dry + w * wet; R[i] = x * dry + w * wet;
    }
}
IMPL(echodream);

/* ============================================================ Snowslide (stereo delay + reverb, reverse, swell) */
typedef struct { dly_t d; rev_t rv; fdn_t f; float cur; lp1_t t; env_t e; float sw; dl_t view; } avalanche_t;
static void avalanche_init(void *st, zb_ctx_t *c) { (void)c; avalanche_t *s = st; fdn_init(&s->f); }
static void avalanche_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    avalanche_t *s = st;
    int m = zo(c, 5); float tgt = ms2s(zv(c, 0)), fb = zv(c, 1) * 1.05f, at = AC(expmap(900, 11000, zv(c, 3))), rv = zv(c, 4);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    fdn_set(&s->f, 1.6f, 1.5f + 3.0f * rv, 6000, 4, 0.5f, 10);
    s->view.b = s->d.b; s->view.mask = DLY_LEN - 1;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), in = x;
        if (m == 2) {   /* swell: every note fades in */
            float e = env_run(&s->e, x, 0.05f, 0.001f);
            if (e < 0.003f) { s->sw = 0; }
            s->sw += 0.00012f * (1.0f - s->sw); in = x * s->sw * s->sw;
        }
        float t = glide_to(&s->cur, tgt, 0.0003f);
        s->view.w = s->d.w;
        float w = m == 1 ? rev_run(&s->rv, &s->view, t) : dly_read(&s->d, t);
        w = lp1(&s->t, w, at);
        dly_push(&s->d, in + sat(w * fb));
        float yl, yr; fdn_run(&s->f, w * rv, w * rv, &yl, &yr);
        float d0 = m == 2 ? in : x;
        L[i] = d0 * dry + (w + yl * 0.8f) * wet; R[i] = d0 * dry + (w * 0.9f + yr * 0.8f) * wet;
    }
}
IMPL(avalanche);

/* ============================================================ Hot Spring (delay whose repeats step through two pitch intervals) */
typedef struct { dly_t d; ps_t ps; float cur, ratio, rtgt, cnt; int which; bbd_t b; } thermae_t;
static void thermae_init(void *st, zb_ctx_t *c) { (void)c; ((thermae_t *)st)->ratio = ((thermae_t *)st)->rtgt = 1.0f; }
static void thermae_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    thermae_t *s = st;
    static const float SEM[7] = {-12, -7, -5, 0, 5, 7, 12}, DIV[3] = {1.0f, 0.5f, 0.25f};
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    float lag = zv(c, 1), fb = zv(c, 2) * 1.02f, ms = zv(c, 3);
    float r1 = powf(2.0f, SEM[zo(c, 4)] / 12.0f), r2 = powf(2.0f, SEM[zo(c, 5)] / 12.0f);
    float tgt = ms2s(ms), step = tgt * DIV[zo(c, 6)] * 2.0f, gl = expmap(0.02f, 0.00005f, lag);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if ((s->cnt -= 1.0f) <= 0) { s->cnt = step; s->which ^= 1; s->rtgt = s->which ? r2 : r1; }   /* the interval steps */
        s->ratio += gl * (s->rtgt - s->ratio);
        float t = glide_to(&s->cur, tgt, 0.0003f);
        float w = bbd_color(&s->b, dly_read(&s->d, t), ms);
        float p = ps_run(&s->ps, w, s->ratio, 1800);
        dly_push(&s->d, x + sat(p * fb));
        L[i] = x * dry + p * wet; R[i] = x * dry + p * wet * 0.95f;
    }
}
IMPL(thermae);

/* ============================================================ Many Moons (cascade of modulated delays) */
typedef struct { dly_t d; float cur, ph; phz_t ph1, ph2; lp1_t t; md_t fl; } polymoon_t;
NOINIT(polymoon)
static void polymoon_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    polymoon_t *s = st;
    float tgt = ms2s(zv(c, 0)), fb = zv(c, 1), dim = zv(c, 3), mod = zv(c, 4), at = AC(expmap(1000, 12000, zv(c, 5)));
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    static const float TAP[6] = {1.0f, 0.83f, 0.71f, 0.59f, 0.47f, 0.37f};
    float a = 0; int cnt = 0;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float t = glide_to(&s->cur, tgt, 0.0003f);
        s->ph += 0.3f / SR; if (s->ph >= 1) s->ph -= 1;
        float wl = 0, wr = 0;
        for (int k = 0; k < 6; k++) {   /* six taps, spread by DIMENSION, each with its own wobble */
            float tk = t * (1.0f - dim * (1.0f - TAP[k])) + ms2s(1.5f) * fsin01(s->ph + k * 0.17f);
            float v = dly_read(&s->d, tk) * (1.0f - 0.1f * k);
            if (k & 1) wr += v; else wl += v;
        }
        wl *= 0.45f; wr *= 0.45f;
        if (cnt-- <= 0) { cnt = 4; a = ap1_coef(expmap(200, 3000, 0.5f + 0.5f * fsin01(s->ph * 3.0f))); }
        float pl = phaser(&s->ph1, wl, 6, a, 0.4f * mod), pr = phaser(&s->ph2, wr, 6, -a * 0.9f, 0.4f * mod);
        wl = wl * (1 - mod * 0.5f) + pl * mod * 0.5f; wr = wr * (1 - mod * 0.5f) + pr * mod * 0.5f;
        float fbs = lp1(&s->t, 0.5f * (wl + wr), at);
        dly_push(&s->d, x + sat(fbs * fb * 1.6f));
        L[i] = x * dry + wl * wet * 1.2f; R[i] = x * dry + wr * wet * 1.2f;
    }
}
IMPL(polymoon);

/* ============================================================ Tensile (tape manipulator: speed, hold, reverse, chop) */
typedef struct { dly_t d; float rp; int cnt, mute; uint32_t seed; } tensor_t;
static void tensor_init(void *st, zb_ctx_t *c) { (void)c; ((tensor_t *)st)->seed = 0x7e50u; }
static void tensor_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    tensor_t *s = st;
    float sp = zv(c, 0), win = clampf(ms2s(zv(c, 1)), 1024, DLY_LEN / 2 - 8), chop = zv(c, 3);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    int hold = c->fs[0], rv = c->fs[1];
    float rate = rv ? -sp : sp;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        s->rp += rate; if (s->rp >= win) s->rp -= win; if (s->rp < 0) s->rp += win;
        if (chop > 0.02f && --s->cnt <= 0) { s->cnt = (int)(SR * (0.04f + 0.25f * (1 - chop) * urand(&s->seed))); s->mute = urand(&s->seed) < chop * 0.4f; if (urand(&s->seed) < chop * 0.5f) s->rp = urand(&s->seed) * win; }
        float y = dly_read(&s->d, win - s->rp + 2.0f);
        float e = s->rp < 300 ? s->rp / 300.0f : (win - s->rp) < 300 ? (win - s->rp) / 300.0f : 1.0f;
        y *= e * (s->mute ? 0.0f : 1.0f);
        if (!hold) dly_push(&s->d, x); else dly_push(&s->d, dly_read(&s->d, win));
        L[i] = R[i] = x * dry + y * wet;
    }
}
IMPL(tensor);

/* ============================================================ Tracking Error (VHS degrader) */
typedef struct { md_t m; tape_t tp; uint32_t seed; lp1_t g1, g2, hp; float drop, dtg; int cnt; rnd_t wr; float fph; hissg_t hg; } genloss_t;
static void genloss_init(void *st, zb_ctx_t *c) { (void)c; genloss_t *s = st; s->seed = 0x6e11u; s->drop = s->dtg = 1; }
static void genloss_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    genloss_t *s = st;
    float wow = zv(c, 0), flu = zv(c, 1), satk = zv(c, 2), fail = zv(c, 3), gen = zv(c, 4), dry = zv(c, 5);
    float bw = AC(expmap(12000, 1800, gen)), drv = 1.0f + 6.0f * satk;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        md_push(&s->m, x);
        s->fph += 9.0f / SR; if (s->fph >= 1) s->fph -= 1;
        float d = ms2s(12.0f) + ms2s(10.0f) * wow * rnd_run(&s->wr, 0.6f, 0.95f, &s->seed) + ms2s(0.4f) * flu * fsin01(s->fph);
        float y = md_read(&s->m, d);
        y = sat(y * drv) / sqrtf(drv);
        y = lp1(&s->g2, lp1(&s->g1, y, bw), bw);
        y = hp1(&s->hp, y, AC(60 + 200 * gen));
        if (--s->cnt <= 0) { s->cnt = (int)(SR * 0.05f); s->dtg = urand(&s->seed) < fail * 0.35f ? 0.05f + 0.3f * urand(&s->seed) : 1.0f; }
        s->drop += 0.004f * (s->dtg - s->drop);
        y = y * s->drop + gen * 0.004f * frand(&s->seed) * hiss_gate(&s->hg, x);
        L[i] = R[i] = y * 1.1f + x * dry;
    }
}
IMPL(genloss);

/* ============================================================ Phantom Room (vintage reverb with a slap) */
typedef struct { fdn_t f; dly_t *dummy; md_t sl; lp1_t lp; } ghostecho_t;
static void ghostecho_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((ghostecho_t *)st)->f); }
static void ghostecho_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    ghostecho_t *s = st;
    float out = vol_taper(zv(c, 0)) * 1.6f, dw = zv(c, 1);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    fdn_set(&s->f, 0.9f + 0.8f * dw, 0.6f + 3.0f * dw, 4500, 3, 0.8f, 20);
    float al = AC(5000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), yl, yr;
        float slap = md_read(&s->sl, ms2s(80.0f));
        md_push(&s->sl, x);
        fdn_run(&s->f, x + slap * 0.6f, x + slap * 0.6f, &yl, &yr);
        float w = lp1(&s->lp, 0.5f * (yl + yr), al);
        L[i] = (x * dry + (yl * 0.7f + w * 0.3f + slap * 0.25f) * wet) * out; R[i] = (x * dry + (yr * 0.7f + w * 0.3f + slap * 0.25f) * wet) * out;
    }
}
IMPL(ghostecho);

/* ============================================================ a reverb pedal helper: an FDN, optional shimmer (a pitch shifter in
 * the feedback), damping on both ends */
typedef struct { fdn_t f; ps_t ps, ps2; float shl, shr; bq_t lo[2], hi[2]; bqc_t clo, chi; spring_t sp; env_t e; float sw; } rvb_t;
static inline void rvb_out(rvb_t *s, float x, float shim, float ratio, float *yl, float *yr) {
    float in = x + shim * 0.5f * (s->shl + s->shr);
    fdn_run(&s->f, in, in, yl, yr);
    *yl = bq_run(&s->hi[0], &s->chi, bq_run(&s->lo[0], &s->clo, *yl));
    *yr = bq_run(&s->hi[1], &s->chi, bq_run(&s->lo[1], &s->clo, *yr));
    if (shim > 0) { s->shl = ps_run(&s->ps, *yl, ratio, 2400); s->shr = s->shl; }
}

/* ============================================================ Open Sky (room / spring / plate, normal / mod / shimmer) */
typedef struct { rvb_t r; } bluesky_t;
static void bluesky_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((bluesky_t *)st)->r.f); }
static void bluesky_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    bluesky_t *s = st;
    int ty = zo(c, 5), md = zo(c, 6); float dec = zv(c, 0), pre = zv(c, 1);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    static const float SZ[3] = {0.7f, 1.0f, 1.4f}, RT[3] = {2.0f, 3.0f, 6.0f};
    fdn_set(&s->r.f, SZ[ty], 0.3f + RT[ty] * dec * dec * 2.0f, 9000, md == 1 ? 10.0f : 2.0f, md == 1 ? 0.8f : 0.4f, pre);
    bq_hp(&s->r.clo, expmap(30, 500, zv(c, 3)), 0.7f); bq_lp(&s->r.chi, expmap(1500, 14000, 1.0f - zv(c, 4)), 0.7f);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), yl, yr;
        if (ty == 1) { float a, b; spring_run(&s->r.sp, x, 0.4f + 0.55f * dec, 0.7f, &a, &b); x = x * 0.4f + a * 0.6f; }
        rvb_out(&s->r, x, md == 2 ? 0.45f : 0.0f, 2.0f, &yl, &yr);
        L[i] = mono(L, R, i) * dry + yl * wet; R[i] = mono(L, R, i) * dry + yr * wet;
    }
}
IMPL(bluesky);

/* ============================================================ Cumulus (ambient reverb with an ensemble) */
typedef struct { rvb_t r; md_t en; float ph; } cloudburst_t;
static void cloudburst_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((cloudburst_t *)st)->r.f); }
static void cloudburst_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    cloudburst_t *s = st;
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    float dec = zv(c, 1), tn = zv(c, 2), pre = zv(c, 3), ens = zv(c, 4), mod = zv(c, 5);
    fdn_set(&s->r.f, 2.6f, 1.5f + 18.0f * dec * dec, 12000, 2.0f + 18.0f * mod, 0.25f + 0.4f * mod, pre);
    bq_hp(&s->r.clo, 60, 0.7f); bq_lp(&s->r.chi, expmap(2000, 14000, tn), 0.7f);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), yl, yr;
        md_push(&s->en, x);
        s->ph += 0.17f / SR; if (s->ph >= 1) s->ph -= 1;
        float e = x + ens * 0.6f * (md_read(&s->en, ms2s(18) + ms2s(6) * fsin01(s->ph)) + md_read(&s->en, ms2s(27) + ms2s(7) * fsin01(s->ph + 0.5f)));
        rvb_out(&s->r, e, ens * 0.25f, 2.0f, &yl, &yr);
        L[i] = x * dry + yl * wet; R[i] = x * dry + yr * wet;
    }
}
IMPL(cloudburst);

/* ============================================================ Quicksilver (space reverb with a pitch vector) */
typedef struct { rvb_t r; env_t e; float sw; } mercury7_t;
static void mercury7_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((mercury7_t *)st)->r.f); }
static void mercury7_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    mercury7_t *s = st;
    float sp = zv(c, 0), mod = zv(c, 1), pv = zv(c, 4); int cath = zo(c, 6);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    fdn_set(&s->r.f, cath ? 3.0f : 1.2f, 1.0f + 25.0f * sp * sp, 14000, 3.0f + 20.0f * mod, 0.3f + 0.5f * mod, cath ? 30 : 5);
    bq_hp(&s->r.clo, expmap(20, 600, zv(c, 3)), 0.7f); bq_lp(&s->r.chi, expmap(1200, 15000, zv(c, 5)), 0.7f);
    float shim = fabsf(pv - 0.5f) * 1.1f, ratio = pv < 0.5f ? 0.5f : (pv > 0.75f ? 2.0f : 1.5f);
    if (shim < 0.04f) shim = 0;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), in = x, yl, yr;
        if (c->fs[0]) { float e = env_run(&s->e, x, 0.05f, 0.001f); if (e < 0.003f) { s->sw = 0; } s->sw += 0.0001f * (1 - s->sw); in = x * s->sw * s->sw; }
        rvb_out(&s->r, in, shim, ratio, &yl, &yr);
        L[i] = in * dry + yl * wet; R[i] = in * dry + yr * wet;
    }
}
IMPL(mercury7);

/* ============================================================ Netherwing (a swarm of short delays) */
typedef struct { dly_t d; float fb, dcur; lp1_t lp, d1, d2; ap_t ap[4]; float apb[4][1200]; } afterneath_t;
static void afterneath_init(void *st, zb_ctx_t *c) {
    (void)c; afterneath_t *s = st; static const int AL[4] = {331, 557, 829, 1103};
    for (int i = 0; i < 4; i++) { s->ap[i].b = s->apb[i]; s->ap[i].len = AL[i]; }
}
static void afterneath_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    afterneath_t *s = st;
    float len = zv(c, 0), dif = zv(c, 1), damp = zv(c, 2), drag = zv(c, 3), refl = zv(c, 4);
    float dry, wet; mix_law(zv(c, 5), &dry, &wet);
    float ad = AC(expmap(9000, 1200, damp));
    float tgt = ms2s(20.0f + 280.0f * drag);
    static const float TP[8] = {1.0f, 0.87f, 0.73f, 0.61f, 0.52f, 0.41f, 0.33f, 0.24f};
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float base = glide_to(&s->dcur, tgt, 0.00002f);   /* moving DRAG slides every tap: a pitch-bending smear */
        float yl = 0, yr = 0;
        for (int k = 0; k < 8; k++) { float v = dly_read(&s->d, base * TP[k] * (1.0f + len)); if (k & 1) yr += v; else yl += v; }
        float y = 0.5f * (yl + yr) * 0.35f;
        for (int k = 0; k < 4; k++) y = ap_run(&s->ap[k], y, 0.3f + 0.4f * dif);
        y = lp1(&s->lp, y, ad);
        dly_push(&s->d, x + sat(y * (0.3f + 0.62f * refl)));
        L[i] = x * dry + (yl * 0.3f + y) * wet; R[i] = x * dry + (yr * 0.3f + y) * wet;
    }
}
IMPL(afterneath);

/* ============================================================ Slow Bloom (dark / rise / dream) */
typedef struct { rvb_t r; float ph; svf_t f; svfc_t fc; int cnt; } slo_t;
static void slo_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((slo_t *)st)->r.f); }
static void slo_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    slo_t *s = st;
    int m = zo(c, 4); float dec = zv(c, 0), flt = zv(c, 1), dep = zv(c, 3);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    s->r.f.freeze = c->fs[0];
    fdn_set(&s->r.f, 2.8f, 2.0f + 20.0f * dec * dec, 10000, 4.0f + 12.0f * dep, 0.3f, 15);
    bq_hp(&s->r.clo, 40, 0.7f); bq_lp(&s->r.chi, expmap(1500, 12000, flt), 0.7f);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), yl, yr, in = x;
        if (m == 1) { s->ph += (0.1f + 0.6f * (1 - dep)) / SR; if (s->ph > 1) s->ph = 1; }
        rvb_out(&s->r, in, m == 0 ? 0.35f : 0.0f, 0.5f, &yl, &yr);   /* DARK: an octave down fed back into the tail */
        if (m == 2) {   /* DREAM: a slow low-pass sweep over the tail */
            if (--s->cnt <= 0) { s->cnt = 16; s->ph += 16 * 0.08f / SR; if (s->ph >= 1) s->ph -= 1; svf_set(&s->fc, expmap(400, 6000, 0.5f + 0.5f * fsin01(s->ph) * (0.3f + 0.7f * dep)), 1.2f); }
            yl = svf_lp(&s->f, &s->fc, yl); yr = yl * 0.8f + yr * 0.2f;
        }
        float rise = m == 1 ? 1.0f : 1.0f;
        L[i] = x * dry + yl * wet * rise; R[i] = x * dry + yr * wet * rise;
    }
}
IMPL(slo);

/* ============================================================ Umbra Duo (dark + world reverbs) */
typedef struct { rvb_t d; fdn_t w; spring_t sp; float ph; } darkworld_t;
static void darkworld_init(void *st, zb_ctx_t *c) { (void)c; darkworld_t *s = st; fdn_init(&s->d.f); fdn_init(&s->w); }
static void darkworld_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    darkworld_t *s = st;
    float dec = zv(c, 0), dw = 0.4f + 1.2f * zv(c, 2), modf = zv(c, 3), tn = zv(c, 4), pre = zv(c, 5);
    float dry, wet; mix_law(zv(c, 1), &dry, &wet);
    int dk = zo(c, 6), wo = zo(c, 7), rt = zo(c, 8);
    fdn_set(&s->d.f, dk == 2 ? 3.4f : 2.2f, dk == 2 ? 30.0f * dec + 3 : 2 + 12 * dec, 9000, dk == 0 ? 6 + 20 * modf : 3, 0.5f, pre);
    static const float WS[3] = {2.0f, 1.0f, 0.6f};
    fdn_set(&s->w, WS[wo], 0.8f + 5.0f * dec, expmap(2000, 12000, tn), 2, 0.4f, pre);
    bq_hp(&s->d.clo, 50, 0.7f); bq_lp(&s->d.chi, expmap(1500, 12000, tn), 0.7f);
    float shim = dk == 1 ? 0.3f + 0.4f * modf : 0;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i) * dw, dl, dr, wl, wr;
        if (rt == 0) { rvb_out(&s->d, x, shim, 2.0f, &dl, &dr); if (wo == 2) spring_run(&s->sp, 0.5f * (dl + dr), 0.6f + 0.3f * dec, tn, &wl, &wr); else fdn_run(&s->w, dl, dr, &wl, &wr); L[i] = mono(L, R, i) * dry + wl * wet; R[i] = mono(L, R, i) * dry + wr * wet; continue; }
        if (rt == 2) { if (wo == 2) spring_run(&s->sp, x, 0.6f + 0.3f * dec, tn, &wl, &wr); else fdn_run(&s->w, x, x, &wl, &wr); rvb_out(&s->d, 0.5f * (wl + wr), shim, 2.0f, &dl, &dr); L[i] = mono(L, R, i) * dry + dl * wet; R[i] = mono(L, R, i) * dry + dr * wet; continue; }
        rvb_out(&s->d, x, shim, 2.0f, &dl, &dr);
        if (wo == 2) spring_run(&s->sp, x, 0.6f + 0.3f * dec, tn, &wl, &wr); else fdn_run(&s->w, x, x, &wl, &wr);
        L[i] = mono(L, R, i) * dry + (dl + wl) * 0.7f * wet; R[i] = mono(L, R, i) * dry + (dr + wr) * 0.7f * wet;
    }
}
IMPL(darkworld);

/* ============================================================ Event Horizon (pad reverb with two pitched voices) */
typedef struct { rvb_t r; ps_t p2; float s2; svf_t f; svfc_t fc; } darkstar_t;
static void darkstar_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((darkstar_t *)st)->r.f); }
static float pitch_knob(float k) {   /* -1 oct .. off at noon .. +1 oct, with fifths in between */
    static const float R[7] = {0.5f, 0.667f, 0.75f, 1.0f, 1.335f, 1.498f, 2.0f};
    int i = (int)(k * 6.0f + 0.5f); return R[i < 0 ? 0 : i > 6 ? 6 : i];
}
static void darkstar_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    darkstar_t *s = st;
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    float dec = zv(c, 1), p1 = pitch_knob(zv(c, 3)), p2 = pitch_knob(zv(c, 4));
    s->r.f.freeze = c->fs[0];
    fdn_set(&s->r.f, 3.0f, 3.0f + 25.0f * dec * dec, 8000, 6, 0.3f, 20);
    bq_hp(&s->r.clo, 50, 0.7f); bq_lp(&s->r.chi, 12000, 0.7f);
    svf_set(&s->fc, expmap(300, 12000, zv(c, 2)), 0.9f);
    float sh1 = p1 == 1.0f ? 0 : 0.35f, sh2 = p2 == 1.0f ? 0 : 0.3f;
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), yl, yr;
        rvb_out(&s->r, x + s->s2 * sh2, sh1, p1, &yl, &yr);
        s->s2 = ps_run(&s->p2, yr, p2, 2600);
        float l = svf_lp(&s->f, &s->fc, 0.5f * (yl + yr));
        L[i] = x * dry + (l * 0.7f + yl * 0.4f) * wet; R[i] = x * dry + (l * 0.7f + yr * 0.4f) * wet;
    }
}
IMPL(darkstar);

/* ============================================================ Submerge (eight studio reverbs) */
typedef struct { rvb_t r; dly_t *nil; md_t ec, dt; float ph; } immerse_t;
static void immerse_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((immerse_t *)st)->r.f); }
static void immerse_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    immerse_t *s = st;
    int m = zo(c, 3); float dep = zv(c, 1), tn = zv(c, 2);
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    if (m == 0) { dry = 0; wet = 1; }   /* WET: a kill-dry hall */
    static const float SZ[8] = {2.0f, 2.6f, 1.6f, 0.8f, 1.0f, 2.2f, 1.8f, 2.4f}, RT[8] = {5, 30, 4, 3, 4, 7, 6, 8};
    fdn_set(&s->r.f, SZ[m], 0.5f + RT[m] * dep * dep, 12000, m == 6 ? 14.0f : 3.0f, m == 6 ? 0.6f : 0.4f, m == 3 ? 3 : 15);
    bq_hp(&s->r.clo, 50, 0.7f); bq_lp(&s->r.chi, expmap(1800, 14000, tn), 0.7f);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), in = x, yl, yr;
        if (m == 2) { float e = md_read(&s->ec, ms2s(80)); md_push(&s->ec, x); in = x * 0.5f + e; }
        if (m == 3) { float a, b; spring_run(&s->r.sp, x, 0.4f + 0.5f * dep, tn, &a, &b); L[i] = x * dry + a * wet * 1.2f; R[i] = x * dry + b * wet * 1.2f; continue; }
        rvb_out(&s->r, in, m == 7 ? 0.5f : 0.0f, 2.0f, &yl, &yr);
        L[i] = x * dry + yl * wet; R[i] = x * dry + yr * wet;
    }
}
IMPL(immerse);

/* ============================================================ Perigee (modulated reverb) */
typedef struct { rvb_t r; } supermoon_t;
static void supermoon_init(void *st, zb_ctx_t *c) { (void)c; fdn_init(&((supermoon_t *)st)->r.f); }
static void supermoon_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    supermoon_t *s = st;
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    s->r.f.freeze = c->fs[0];
    fdn_set(&s->r.f, 2.3f, 1.5f + 12.0f * zv(c, 1) * zv(c, 1), 9000, 4.0f + 36.0f * zv(c, 4), expmap(0.1f, 4.0f, zv(c, 3)), 12);
    bq_hp(&s->r.clo, 60, 0.7f); bq_lp(&s->r.chi, expmap(1500, 12000, zv(c, 2)), 0.7f);
    for (int i = 0; i < n; i++) { float x = mono(L, R, i), yl, yr; rvb_out(&s->r, x, 0, 1, &yl, &yr); L[i] = x * dry + yl * wet; R[i] = x * dry + yr * wet; }
}
IMPL(supermoon);

/* ============================================================ Lightwire (optical spring: plain, modulated, pulsing) */
typedef struct { spring_t sp; float ph; md_t m; } lightpedal_t;
NOINIT(lightpedal)
static void lightpedal_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    lightpedal_t *s = st;
    float dry, wet; mix_law(zv(c, 0), &dry, &wet);
    float dec = zv(c, 1), tn = zv(c, 2), mod = zv(c, 3); int m = zo(c, 4);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), yl, yr;
        spring_run(&s->sp, x, 0.4f + 0.55f * dec, tn, &yl, &yr);
        s->ph += (m == 2 ? 2.0f + 8.0f * mod : 0.3f + 4.0f * mod) / SR; if (s->ph >= 1) s->ph -= 1;
        if (m == 1) { md_push(&s->m, 0.5f * (yl + yr)); float v = md_read(&s->m, ms2s(4) + ms2s(3) * mod * fsin01(s->ph)); yl = v; yr = md_read(&s->m, ms2s(4) - ms2s(3) * mod * fsin01(s->ph)); }
        if (m == 2) { float g = trem_gain(s->ph, 2, 0.4f + 0.6f * mod); yl *= g; yr *= g; }
        L[i] = x * dry + yl * wet * 1.3f; R[i] = x * dry + yr * wet * 1.3f;
    }
}
IMPL(lightpedal);
