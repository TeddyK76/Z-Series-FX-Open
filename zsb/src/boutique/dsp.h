/* dsp.h -- Z-Boutique's shared building blocks: delay lines, filters, envelopes, LFOs, clippers, an 8-line feedback
 * delay network reverb, a two-head pitch shifter, a reverse reader, a zero-crossing pitch tracker, band-limited
 * oscillators. Everything is mono float at 44100 Hz; buffers live in each pedal's own state (calloc'd on selection). */
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

#define SR 44100.0f
#define PI_F 3.14159265f
#define TWO_PI_F 6.28318531f

static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float lerpf(float a, float b, float t) { return a + (b - a) * t; }
static inline float db2g(float d) { return powf(10.0f, d * 0.05f); }
static inline float expmap(float lo, float hi, float t) { return lo * powf(hi / lo, t); }
static inline float fracf(float x) { return x - floorf(x); }
static inline float ms2s(float ms) { return ms * 0.001f * SR; }

/* ---- clippers */
static inline float sat(float x) {   /* tanh, Pade, exact enough to |x| = 3, then flat */
    x = clampf(x, -3.0f, 3.0f);
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}
static inline float softclip(float x) { return x / (1.0f + fabsf(x)); }
static inline float asym(float x, float b) { return sat(x + b) - sat(b); }   /* biased: one side clips first */
static inline float hardclip(float x, float l) { return clampf(x, -l, l); }

/* ---- noise */
static inline uint32_t xr(uint32_t *s) { uint32_t x = *s ? *s : 0x9e3779b9u; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return *s = x; }
static inline float frand(uint32_t *s) { return (float)(xr(s) >> 8) * (2.0f / 16777216.0f) - 1.0f; }   /* -1 .. 1 */
static inline float urand(uint32_t *s) { return (float)(xr(s) >> 8) * (1.0f / 16777216.0f); }        /* 0 .. 1 */

/* ---- sine of a phase in turns (0..1): parabola with one correction, about 0.1% */
static inline float fsin01(float p) {
    float x = fracf(p) * 2.0f - 1.0f;
    float y = 4.0f * x * (1.0f - fabsf(x));
    return -(0.775f * y + 0.225f * y * fabsf(y));
}
static inline float fcos01(float p) { return fsin01(p + 0.25f); }
static inline float tri01(float p) { float f = fracf(p); return f < 0.5f ? 4.0f * f - 1.0f : 3.0f - 4.0f * f; }   /* -1 .. 1, peak at 0.5 */

/* ---- delay line (power-of-two buffer owned by the caller) */
typedef struct { float *b; uint32_t mask, w; } dl_t;
static inline void dl_init(dl_t *d, float *buf, uint32_t size) { d->b = buf; d->mask = size - 1; d->w = 0; }
static inline void dl_push(dl_t *d, float x) { d->b[d->w & d->mask] = x; d->w++; }
static inline float dl_tap(const dl_t *d, uint32_t t) { return d->b[(d->w - t) & d->mask]; }   /* t = 1: the last sample pushed */
static inline float dl_read(const dl_t *d, float t) {
    if (t < 1.0f) t = 1.0f;
    float mx = (float)(d->mask - 2);
    if (t > mx) t = mx;
    uint32_t i = (uint32_t)t; float f = t - (float)i;
    float a = dl_tap(d, i), b = dl_tap(d, i + 1);
    return a + (b - a) * f;
}

/* ---- one-pole filters */
typedef struct { float z; } op_t;
static inline float op_coef(float hz) { return 1.0f - expf(-TWO_PI_F * hz / SR); }
static inline float op_lp(op_t *o, float x, float a) { o->z += a * (x - o->z); return o->z; }
static inline float op_hp(op_t *o, float x, float a) { o->z += a * (x - o->z); return x - o->z; }
typedef struct { float x1, y1; } dc_t;
static inline float dc_run(dc_t *d, float x) { float y = x - d->x1 + 0.995f * d->y1; d->x1 = x; d->y1 = y; return y; }

/* ---- state-variable filter (Simper / Cytomic, trapezoidal) */
typedef struct { float ic1, ic2; } svf_t;
typedef struct { float k, a1, a2, a3; } svfc_t;
static inline void svf_set(svfc_t *c, float fc, float q) {
    fc = clampf(fc, 16.0f, SR * 0.45f);
    float g = tanf(PI_F * fc / SR);
    c->k = 1.0f / (q < 0.3f ? 0.3f : q);
    c->a1 = 1.0f / (1.0f + g * (g + c->k)); c->a2 = g * c->a1; c->a3 = g * c->a2;
}
static inline void svf_run(svf_t *s, const svfc_t *c, float x, float *lp, float *bp, float *hp) {
    float v3 = x - s->ic2;
    float v1 = c->a1 * s->ic1 + c->a2 * v3;
    float v2 = s->ic2 + c->a2 * s->ic1 + c->a3 * v3;
    s->ic1 = 2.0f * v1 - s->ic1; s->ic2 = 2.0f * v2 - s->ic2;
    *lp = v2; *bp = v1; *hp = x - c->k * v1 - v2;
}
static inline float svf_lp(svf_t *s, const svfc_t *c, float x) { float l, b, h; svf_run(s, c, x, &l, &b, &h); return l; }
static inline float svf_mode(svf_t *s, const svfc_t *c, float x, int mode) {   /* 0 LP, 1 BP (unity peak), 2 HP */
    float l, b, h; svf_run(s, c, x, &l, &b, &h);
    return mode == 0 ? l : mode == 1 ? b * c->k : h;
}

/* ---- biquad (RBJ), transposed direct form II */
typedef struct { float b0, b1, b2, a1, a2; } bqc_t;
typedef struct { float z1, z2; } bq_t;
static inline float bq_run(bq_t *s, const bqc_t *c, float x) {
    float y = c->b0 * x + s->z1;
    s->z1 = c->b1 * x - c->a1 * y + s->z2;
    s->z2 = c->b2 * x - c->a2 * y;
    return y;
}
static inline void bq_norm(bqc_t *c, float b0, float b1, float b2, float a0, float a1, float a2) {
    c->b0 = b0 / a0; c->b1 = b1 / a0; c->b2 = b2 / a0; c->a1 = a1 / a0; c->a2 = a2 / a0;
}
static inline void bq_lp(bqc_t *c, float f, float q) {
    float w = TWO_PI_F * clampf(f, 10, SR * 0.45f) / SR, cs = cosf(w), al = sinf(w) / (2 * q);
    bq_norm(c, (1 - cs) / 2, 1 - cs, (1 - cs) / 2, 1 + al, -2 * cs, 1 - al);
}
static inline void bq_hp(bqc_t *c, float f, float q) {
    float w = TWO_PI_F * clampf(f, 10, SR * 0.45f) / SR, cs = cosf(w), al = sinf(w) / (2 * q);
    bq_norm(c, (1 + cs) / 2, -(1 + cs), (1 + cs) / 2, 1 + al, -2 * cs, 1 - al);
}
static inline void bq_peak(bqc_t *c, float f, float q, float db) {
    float A = powf(10, db / 40), w = TWO_PI_F * clampf(f, 10, SR * 0.45f) / SR, cs = cosf(w), al = sinf(w) / (2 * q);
    bq_norm(c, 1 + al * A, -2 * cs, 1 - al * A, 1 + al / A, -2 * cs, 1 - al / A);
}
static inline void bq_ls(bqc_t *c, float f, float db) {
    float A = powf(10, db / 40), w = TWO_PI_F * clampf(f, 10, SR * 0.45f) / SR, cs = cosf(w), al = sinf(w) / 2 * sqrtf(2), sq = 2 * sqrtf(A) * al;
    bq_norm(c, A * ((A + 1) - (A - 1) * cs + sq), 2 * A * ((A - 1) - (A + 1) * cs), A * ((A + 1) - (A - 1) * cs - sq),
            (A + 1) + (A - 1) * cs + sq, -2 * ((A - 1) + (A + 1) * cs), (A + 1) + (A - 1) * cs - sq);
}
static inline void bq_hs(bqc_t *c, float f, float db) {
    float A = powf(10, db / 40), w = TWO_PI_F * clampf(f, 10, SR * 0.45f) / SR, cs = cosf(w), al = sinf(w) / 2 * sqrtf(2), sq = 2 * sqrtf(A) * al;
    bq_norm(c, A * ((A + 1) + (A - 1) * cs + sq), -2 * A * ((A - 1) + (A + 1) * cs), A * ((A + 1) + (A - 1) * cs - sq),
            (A + 1) - (A - 1) * cs + sq, 2 * ((A - 1) - (A + 1) * cs), (A + 1) - (A - 1) * cs - sq);
}

/* ---- envelope follower (coefficients from op_coef) */
typedef struct { float e; } env_t;
static inline float env_run(env_t *s, float x, float att, float rel) { float a = fabsf(x); s->e += (a > s->e ? att : rel) * (a - s->e); return s->e; }

/* ---- LFO shapes, phase in turns. 0 sine, 1 triangle, 2 square (softened), 3 ramp up, 4 ramp down */
static inline float lfo_shape(float p, int shape) {
    p = fracf(p);
    switch (shape) {
    case 1: return tri01(p + 0.25f);
    case 2: return sat(fsin01(p) * 6.0f) * 1.004f;
    case 3: return 2.0f * p - 1.0f;
    case 4: return 1.0f - 2.0f * p;
    default: return fsin01(p);
    }
}
/* a smoothed random walk (sample and hold with a glide): call once a sample with the rate in Hz */
typedef struct { float ph, cur, tgt, out; } rnd_t;
static inline float rnd_run(rnd_t *r, float hz, float glide, uint32_t *seed) {
    r->ph += hz / SR;
    if (r->ph >= 1.0f) { r->ph -= floorf(r->ph); r->cur = r->tgt; r->tgt = frand(seed); }
    float t = glide > 0 ? clampf(r->ph / glide, 0, 1) : 1.0f;
    r->out = r->cur + (r->tgt - r->cur) * (t * t * (3 - 2 * t));
    return r->out;
}

/* ---- Schroeder allpass on its own buffer */
typedef struct { float *b; int len, w; } ap_t;
static inline float ap_run(ap_t *a, float x, float g) {
    float d = a->b[a->w];
    float y = d - g * x;
    a->b[a->w] = x + g * y;
    if (++a->w >= a->len) a->w = 0;
    return y;
}

/* ---- the reverb: 8 delay lines, Hadamard feedback, damping, gentle modulation, 4 input diffusers, a predelay */
#define FDN_N 8
#define FDN_LEN 8192
#define FDN_PRE 16384
typedef struct {
    float line[FDN_N][FDN_LEN];
    float apb[4][1100];
    float pre[FDN_PRE];
    ap_t ap[4];
    uint32_t w, pw;
    float len[FDN_N], g[FDN_N], lp[FDN_N];
    float damp, mod_depth, mod_rate, mph, pre_d, diff;
    int freeze;
} fdn_t;
static const float FDN_BASE[FDN_N] = {1117, 1279, 1433, 1601, 1777, 1951, 2137, 2311};
static inline void fdn_init(fdn_t *f) {
    static const int al[4] = {142, 379, 107, 277};
    for (int i = 0; i < 4; i++) { f->ap[i].b = f->apb[i]; f->ap[i].len = al[i]; f->ap[i].w = 0; }
    f->diff = 0.7f;
    for (int i = 0; i < FDN_N; i++) f->len[i] = FDN_BASE[i];
}
/* size 0.4 .. 3.4 (line lengths), rt60 seconds, damping Hz, modulation in samples and Hz, predelay ms */
static inline void fdn_set(fdn_t *f, float size, float rt60, float damp_hz, float mod_samples, float mod_hz, float pre_ms) {
    size = clampf(size, 0.3f, 3.4f);
    if (rt60 < 0.05f) rt60 = 0.05f;
    for (int i = 0; i < FDN_N; i++) {
        f->len[i] = FDN_BASE[i] * size;
        f->g[i] = f->freeze ? 1.0f : powf(10.0f, -3.0f * f->len[i] / (rt60 * SR));
    }
    f->damp = f->freeze ? 1.0f : op_coef(damp_hz);
    f->mod_depth = mod_samples; f->mod_rate = mod_hz;
    f->pre_d = clampf(ms2s(pre_ms), 1.0f, FDN_PRE - 4);
}
static inline void fdn_run(fdn_t *f, float xl, float xr, float *yl, float *yr) {
    /* predelay, then diffusion on the mono sum; the side signal goes in unsmeared for width */
    f->pre[f->pw & (FDN_PRE - 1)] = 0.5f * (xl + xr);
    float side = 0.5f * (xl - xr);
    uint32_t pi = (uint32_t)f->pre_d;
    float m = f->pre[(f->pw - pi) & (FDN_PRE - 1)];
    f->pw++;
    for (int i = 0; i < 4; i++) m = ap_run(&f->ap[i], m, f->diff);
    if (f->freeze) { m = 0; side = 0; }
    float o[FDN_N];
    f->mph += f->mod_rate / SR; if (f->mph >= 1.0f) f->mph -= 1.0f;
    for (int i = 0; i < FDN_N; i++) {
        float t = f->len[i];
        if (f->mod_depth > 0) t += f->mod_depth * fsin01(f->mph + i * 0.125f) * ((i & 1) ? 1.0f : 0.7f);
        if (t > FDN_LEN - 3) t = FDN_LEN - 3;
        uint32_t ti = (uint32_t)t; float fr = t - (float)ti;
        float a = f->line[i][(f->w - ti) & (FDN_LEN - 1)], b = f->line[i][(f->w - ti - 1) & (FDN_LEN - 1)];
        float v = a + (b - a) * fr;
        f->lp[i] += f->damp * (v - f->lp[i]);
        o[i] = f->lp[i];
    }
    /* fast Walsh-Hadamard, scaled to stay orthonormal */
    for (int h = 1; h < FDN_N; h <<= 1)
        for (int i = 0; i < FDN_N; i += h << 1)
            for (int j = i; j < i + h; j++) { float a = o[j], b = o[j + h]; o[j] = a + b; o[j + h] = a - b; }
    const float sc = 0.35355339f;
    for (int i = 0; i < FDN_N; i++) {
        float in = m + ((i & 1) ? side : -side);
        f->line[i][f->w & (FDN_LEN - 1)] = o[i] * sc * f->g[i] + in * 0.5f + 1e-18f;
    }
    f->w++;
    /* taps straight off the lines (before mixing) for a decorrelated pair */
    *yl = (f->lp[0] + f->lp[2] + f->lp[4] + f->lp[6]) * 0.5f;
    *yr = (f->lp[1] + f->lp[3] + f->lp[5] + f->lp[7]) * 0.5f;
}

/* ---- pitch shifter: two read heads sweeping a short window, sin^2 crossfade */
#define PS_LEN 8192
typedef struct { float b[PS_LEN]; uint32_t w; float ph; } ps_t;
static inline float ps_run(ps_t *p, float x, float ratio, float win) {
    p->b[p->w & (PS_LEN - 1)] = x; p->w++;
    p->ph += (1.0f - ratio) / win;
    p->ph -= floorf(p->ph);
    float p2 = p->ph + 0.5f; if (p2 >= 1.0f) p2 -= 1.0f;
    float d1 = 2.0f + p->ph * win, d2 = 2.0f + p2 * win;
    uint32_t i1 = (uint32_t)d1, i2 = (uint32_t)d2; float f1 = d1 - i1, f2 = d2 - i2;
    float a = p->b[(p->w - i1) & (PS_LEN - 1)] + (p->b[(p->w - i1 - 1) & (PS_LEN - 1)] - p->b[(p->w - i1) & (PS_LEN - 1)]) * f1;
    float b = p->b[(p->w - i2) & (PS_LEN - 1)] + (p->b[(p->w - i2 - 1) & (PS_LEN - 1)] - p->b[(p->w - i2) & (PS_LEN - 1)]) * f2;
    float s = fsin01(p->ph * 0.5f); float w1 = s * s;   /* sin^2(pi ph): 0 where head 1 jumps */
    return a * w1 + b * (1.0f - w1);
}

/* ---- reverse reader over a delay line: two heads playing segments of seg samples backwards, crossfaded */
typedef struct { float ph; } rev_t;
static inline float rev_run(rev_t *r, const dl_t *d, float seg) {
    if (seg < 64) seg = 64;
    r->ph += 1.0f / seg; if (r->ph >= 1.0f) r->ph -= 1.0f;
    float p2 = r->ph + 0.5f; if (p2 >= 1.0f) p2 -= 1.0f;
    float s = fsin01(r->ph * 0.5f); float w1 = s * s;
    return dl_read(d, 1.0f + 2.0f * r->ph * seg) * w1 + dl_read(d, 1.0f + 2.0f * p2 * seg) * (1.0f - w1);
}

/* ---- zero-crossing pitch tracker (monophonic guitar): band-limits, then times rising crossings with hysteresis */
typedef struct { op_t hp, lp1, lp2; env_t env; int armed, since; float period, hz; } trk_t;
static inline float trk_run(trk_t *t, float x) {
    float y = op_hp(&t->hp, x, 0.0085f);            /* ~60 Hz */
    y = op_lp(&t->lp1, y, 0.12f); y = op_lp(&t->lp2, y, 0.12f);   /* ~900 Hz, 12 dB */
    float e = env_run(&t->env, y, 0.05f, 0.0006f);
    float th = 0.25f * e + 1e-4f;
    t->since++;
    if (!t->armed && y < -th) t->armed = 1;
    if (t->armed && y > th) {
        t->armed = 0;
        float per = (float)t->since; t->since = 0;
        if (per > SR / 1500.0f && per < SR / 35.0f) {
            float hz = SR / per;
            if (t->hz <= 0 || (hz > t->hz * 0.55f && hz < t->hz * 1.9f)) t->hz = t->hz <= 0 ? hz : t->hz * 0.5f + hz * 0.5f;
            else t->hz = t->hz * 0.8f + hz * 0.2f;   /* an outlier moves it slowly (an octave jump settles in a few cycles) */
        }
    }
    if (t->since > (int)(SR / 30.0f)) t->since = (int)(SR / 30.0f);
    return t->hz;
}

/* ---- band-limited oscillators (PolyBLEP) */
static inline float blep(float t, float dt) {
    if (t < dt) { t /= dt; return t + t - t * t - 1.0f; }
    if (t > 1.0f - dt) { t = (t - 1.0f) / dt; return t * t + t + t + 1.0f; }
    return 0.0f;
}
static inline float osc_saw(float ph, float dt) { return 2.0f * ph - 1.0f - blep(ph, dt); }
static inline float osc_sqr(float ph, float dt) {
    float p2 = ph + 0.5f; if (p2 >= 1.0f) p2 -= 1.0f;
    return (ph < 0.5f ? 1.0f : -1.0f) + blep(ph, dt) - blep(p2, dt);
}

/* ---- mix laws */
static inline void mix_law(float m, float *dry, float *wet) {   /* full dry to noon, full wet at the end */
    *dry = m < 0.5f ? 1.0f : 2.0f * (1.0f - m);
    *wet = m > 0.5f ? 1.0f : 2.0f * m;
}
static inline void mix_eqp(float m, float *dry, float *wet) { *dry = fcos01(m * 0.25f); *wet = fsin01(m * 0.25f); }
