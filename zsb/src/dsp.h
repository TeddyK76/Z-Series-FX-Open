/* dsp.h -- small DSP building blocks for Z Stomp MPC (filters, delay lines, LFOs, shapers).
 * Everything is per-instance and allocation-free after create; 44.1 kHz. */
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

#define SR 44100.0f
#define INV_SR (1.0f / 44100.0f)
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#define TWOPI 6.283185307179586f

static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
/* 2.5: floor without the libm call ARMv7 makes for floorf (no VFP rounding instruction before ARMv8); |x| < 2^31 */
static inline float ffloor(float x) { int i = (int)x; return (float)(i - (x < (float)i)); }
static inline float lerpf(float a, float b, float t) { return a + (b - a) * t; }
/* 2.5: exp2 / log2 without libm (both called per sample by compressors, sweeps and tone controls; a libm call is
 * 100+ cycles on the MPC's ARM core). exp2: 7th-order polynomial on the fraction, exponent by bits, rel. error < 2e-7;
 * log2: exponent by bits, atanh series on the mantissa, abs. error < 3e-6 (0.00002 dB) */
static inline float fast_exp2(float x) {
    if (!(x > -126.0f)) x = -126.0f;   /* also catches NaN: (int)NaN is undefined */
    if (x > 126.0f) x = 126.0f;
    float xi = ffloor(x), f = x - xi;
    float p = 1.0f + f * (0.69314718f + f * (0.24022651f + f * (0.05550411f + f * (0.00961813f + f * (0.00133336f + f * (0.00015404f + f * 0.00001525f))))));
    union { float f; int32_t i; } u = {p};
    u.i += (int32_t)((uint32_t)(int32_t)xi << 23);   /* (shifted unsigned: a negative exponent is fine, no UB) */
    return u.f;
}
static inline float fast_log2(float x) {
    union { float f; int32_t i; } u = {x};
    float e = (float)(((u.i >> 23) & 255) - 127);
    u.i = (u.i & 0x007FFFFF) | 0x3F800000;                 /* mantissa in [1, 2) */
    if (u.f > 1.41421356f) { u.f *= 0.5f; e += 1.0f; }     /* [0.707, 1.414): t stays small */
    float t = (u.f - 1.0f) / (u.f + 1.0f), t2 = t * t;
    return e + t * (2.88539008f + t2 * (0.96179669f + t2 * (0.57707801f + t2 * (0.41219858f + t2 * 0.32059889f))));
}
static inline float db2g(float db) { return fast_exp2(db * 0.16609640f); }   /* 10^(db/20) */
static inline float g2db(float g) { return fast_log2(g) * 6.02059991f; }    /* 20 log10(g) */
/* tan for 0 <= x <= ~0.8 (a one-pole allpass or filter coefficient up to ~11 kHz): odd series, rel. error < 1e-6 at 0.3 */
static inline float tan_small(float x) {
    float x2 = x * x;
    return x * (1.0f + x2 * (0.33333333f + x2 * (0.13333334f + x2 * (0.05396825f + x2 * (0.02186949f + x2 * 0.00886323f)))));
}
static inline float flush(float x) { return (fabsf(x) < 1e-15f) ? 0.0f : x; }

/* fast tanh-like soft clipper (Pade), exact enough for audio and cheap on ARM */
static inline float softclip(float x) {
    if (x > 3.0f) return 1.0f;
    if (x < -3.0f) return -1.0f;
    float x2 = x * x;
    return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}
static inline float hardclip(float x) { return clampf(x, -1.0f, 1.0f); }
/* asymmetric diode pair: different knee for each half wave */
static inline float diode(float x, float asym) {
    return x >= 0 ? softclip(x) : softclip(x * (1.0f + asym)) / (1.0f + asym * 0.5f);
}
static inline float fold(float x) {
    /* triangle fold into [-1,1] */
    x = x * 0.25f + 0.25f;
    x = x - ffloor(x);
    return 4.0f * fabsf(x - 0.5f) - 1.0f;
}

/* xorshift noise */
static inline float rnd(uint32_t *s) {
    uint32_t x = *s; x ^= x << 13; x ^= x >> 17; x ^= x << 5; *s = x;
    return (float)(int32_t)x * (1.0f / 2147483648.0f);
}

/* ---- one-pole filters ---- */
typedef struct { float z; } op_t;
static inline float op_coef(float hz) { return 1.0f - expf(-TWOPI * clampf(hz, 1.0f, 20000.0f) * INV_SR); }
static inline float op_lp(op_t *f, float x, float a) { f->z += a * (x - f->z); return f->z; }   /* 2.5: FTZ, no flush */
static inline float op_hp(op_t *f, float x, float a) { return x - op_lp(f, x, a); }

/* ---- biquad (RBJ cookbook), transposed direct form II ---- */
typedef struct { float b0, b1, b2, a1, a2; float khz, kq, kdb; int ktype; } bqc_t;   /* k*: the last design (2.5 cache) */
typedef struct { float z1, z2; } bqs_t;
enum { BQ_LP, BQ_HP, BQ_BP, BQ_PEAK, BQ_LS, BQ_HS, BQ_NOTCH, BQ_AP };
static inline void bq_design(bqc_t *c, int type, float hz, float q, float db) {
    hz = clampf(hz, 10.0f, 20000.0f);
    q = clampf(q, 0.05f, 40.0f);
    /* 2.5: kernels design their filters every block; when nothing moved, the coefficients are already right */
    if (c->ktype == type + 1 && c->khz == hz && c->kq == q && c->kdb == db) return;
    c->ktype = type + 1; c->khz = hz; c->kq = q; c->kdb = db;
    float w = TWOPI * hz * INV_SR, cw = cosf(w), sw = sinf(w), al = sw / (2.0f * q);
    float A = powf(10.0f, db / 40.0f), b0 = 1, b1 = 0, b2 = 0, a0 = 1, a1 = 0, a2 = 0, sq;
    switch (type) {
    case BQ_LP: b0 = (1 - cw) * 0.5f; b1 = 1 - cw; b2 = b0; a0 = 1 + al; a1 = -2 * cw; a2 = 1 - al; break;
    case BQ_HP: b0 = (1 + cw) * 0.5f; b1 = -(1 + cw); b2 = b0; a0 = 1 + al; a1 = -2 * cw; a2 = 1 - al; break;
    case BQ_BP: b0 = al; b1 = 0; b2 = -al; a0 = 1 + al; a1 = -2 * cw; a2 = 1 - al; break;
    case BQ_NOTCH: b0 = 1; b1 = -2 * cw; b2 = 1; a0 = 1 + al; a1 = -2 * cw; a2 = 1 - al; break;
    case BQ_AP: b0 = 1 - al; b1 = -2 * cw; b2 = 1 + al; a0 = 1 + al; a1 = -2 * cw; a2 = 1 - al; break;
    case BQ_PEAK: b0 = 1 + al * A; b1 = -2 * cw; b2 = 1 - al * A; a0 = 1 + al / A; a1 = -2 * cw; a2 = 1 - al / A; break;
    case BQ_LS: sq = 2 * sqrtf(A) * al;
        b0 = A * ((A + 1) - (A - 1) * cw + sq); b1 = 2 * A * ((A - 1) - (A + 1) * cw); b2 = A * ((A + 1) - (A - 1) * cw - sq);
        a0 = (A + 1) + (A - 1) * cw + sq; a1 = -2 * ((A - 1) + (A + 1) * cw); a2 = (A + 1) + (A - 1) * cw - sq; break;
    case BQ_HS: sq = 2 * sqrtf(A) * al;
        b0 = A * ((A + 1) + (A - 1) * cw + sq); b1 = -2 * A * ((A - 1) + (A + 1) * cw); b2 = A * ((A + 1) + (A - 1) * cw - sq);
        a0 = (A + 1) - (A - 1) * cw + sq; a1 = 2 * ((A - 1) - (A + 1) * cw); a2 = (A + 1) - (A - 1) * cw - sq; break;
    }
    c->b0 = b0 / a0; c->b1 = b1 / a0; c->b2 = b2 / a0; c->a1 = a1 / a0; c->a2 = a2 / a0;
}
static inline float bq_run(const bqc_t *c, bqs_t *s, float x) {
    float y = c->b0 * x + s->z1;
    s->z1 = c->b1 * x - c->a1 * y + s->z2;
    s->z2 = c->b2 * x - c->a2 * y;   /* 2.5: no per-sample flush -- the FPU flushes denormals (denormals_off()) */
    return y;
}

/* ---- state-variable filter (Chamberlin, oversampled 2x for stability at high cutoff) ---- */
typedef struct { float lp, bp; } svf_t;
/* mode 0 lp, 1 bp, 2 hp, 3 notch; returns the selected output */
static inline float svf_run(svf_t *s, float x, float hz, float q, int mode) {
    float f = 2.0f * sinf((float)M_PI * clampf(hz, 20.0f, 9000.0f) / (2.0f * SR));
    float damp = 1.0f / clampf(q, 0.5f, 30.0f), hp = 0, out = 0;
    for (int i = 0; i < 2; i++) {
        hp = x - s->lp - damp * s->bp;
        s->bp += f * hp;
        s->lp += f * s->bp;
        s->bp = clampf(flush(s->bp), -8.0f, 8.0f);
        s->lp = clampf(flush(s->lp), -8.0f, 8.0f);
    }
    switch (mode) { case 0: out = s->lp; break; case 1: out = s->bp; break; case 2: out = hp; break; default: out = hp + s->lp; }
    return out;
}

/* ---- delay line over a caller-provided buffer (power-of-two length) ---- */
typedef struct { float *buf; uint32_t mask, w; } dl_t;
static inline void dl_init(dl_t *d, float *mem, uint32_t pow2len) { d->buf = mem; d->mask = pow2len - 1; d->w = 0; memset(mem, 0, pow2len * sizeof(float)); }
static inline void dl_push(dl_t *d, float x) { d->buf[d->w] = x; d->w = (d->w + 1) & d->mask; }
static inline float dl_tap(const dl_t *d, uint32_t n) { return d->buf[(d->w - 1 - n) & d->mask]; }
/* fractional read, samples back (>= 1), linear */
static inline float dl_read(const dl_t *d, float n) {
    if (n < 1.0f) n = 1.0f;
    float fl = ffloor(n);
    uint32_t i = (uint32_t)fl;
    float fr = n - fl;
    float a = d->buf[(d->w - i) & d->mask], b = d->buf[(d->w - i - 1) & d->mask];
    return a + (b - a) * fr;
}
/* cubic (Hermite) fractional read for modulated lines */
static inline float dl_read3(const dl_t *d, float n) {
    if (n < 2.0f) n = 2.0f;
    float fl = ffloor(n);
    uint32_t i = (uint32_t)fl;
    float t = n - fl;
    float xm1 = d->buf[(d->w - i + 1) & d->mask], x0 = d->buf[(d->w - i) & d->mask];
    float x1 = d->buf[(d->w - i - 1) & d->mask], x2 = d->buf[(d->w - i - 2) & d->mask];
    float c1 = 0.5f * (x1 - xm1), c2 = xm1 - 2.5f * x0 + 2.0f * x1 - 0.5f * x2, c3 = 0.5f * (x2 - xm1) + 1.5f * (x0 - x1);
    return ((c3 * t + c2) * t + c1) * t + x0;
}

/* ---- allpass diffuser over a delay line ---- */
typedef struct { dl_t d; uint32_t len; float g; } ap_t;
static inline float ap_run(ap_t *a, float x) {
    float z = dl_tap(&a->d, a->len - 1);
    float v = x + a->g * z;
    dl_push(&a->d, v);
    return z - a->g * v;
}

/* 2.5: sin(2 pi p) for p in [0, 1) without libm: folded to a quarter wave, 9th-order odd polynomial (error < 4e-6) */
static inline float sin2pi(float p) {
    float x = p < 0.5f ? p : p - 1.0f;
    if (x > 0.25f) x = 0.5f - x; else if (x < -0.25f) x = -0.5f - x;
    float t = x * 6.28318531f, t2 = t * t;
    return t * (1.0f + t2 * (-1.6666667e-1f + t2 * (8.3333333e-3f + t2 * (-1.9841270e-4f + t2 * 2.7557319e-6f))));
}

/* ---- LFO ---- */
enum { W_SINE, W_TRI, W_SQUARE, W_SAWUP, W_SAWDN, W_SH, W_SMOOTH };
typedef struct { float ph, held, prev; uint32_t seed; } lfo_t;
static inline float lfo_run(lfo_t *l, float hz, int wave) {
    float p = l->ph;
    l->ph += hz * INV_SR;
    int wrapped = 0;
    if (l->ph >= 1.0f) { l->ph -= ffloor(l->ph); wrapped = 1; }
    switch (wave) {
    case W_TRI: return p < 0.5f ? 4.0f * p - 1.0f : 3.0f - 4.0f * p;
    case W_SQUARE: return p < 0.5f ? 1.0f : -1.0f;
    case W_SAWUP: return 2.0f * p - 1.0f;
    case W_SAWDN: return 1.0f - 2.0f * p;
    case W_SH: if (wrapped || l->seed == 0) { if (!l->seed) l->seed = 0x1234567u; l->held = rnd(&l->seed); } return l->held;
    case W_SMOOTH:
        if (wrapped || l->seed == 0) { if (!l->seed) l->seed = 0x7654321u; l->prev = l->held; l->held = rnd(&l->seed); }
        { float t = p * p * (3 - 2 * p); return l->prev + (l->held - l->prev) * t; }
    default: return sin2pi(p);
    }
}

/* ---- envelope follower ---- */
typedef struct { float env; } envf_t;
static inline float env_run(envf_t *e, float x, float att, float rel) {
    float a = fabsf(x);
    e->env += (a > e->env ? att : rel) * (a - e->env);
    e->env = flush(e->env);
    return e->env;
}
static inline float ms_coef(float ms) { return 1.0f - expf(-1.0f / (clampf(ms, 0.05f, 60000.0f) * 0.001f * SR)); }

/* ---- smoothed value ---- */
typedef struct { float v; } sm_t;
static inline float sm_run(sm_t *s, float target, float a) { s->v += a * (target - s->v); return s->v; }

/* ---- pitch shifter: two crossfaded read heads sweeping a delay line ---- */
typedef struct { float ph; } psh_t;
/* ratio = output pitch / input pitch; win = window in samples */
static inline float psh_run(psh_t *p, const dl_t *d, float ratio, float win) {
    p->ph += (1.0f - ratio) / win;
    p->ph -= ffloor(p->ph);
    float p2 = p->ph + 0.5f; if (p2 >= 1.0f) p2 -= 1.0f;
    float a = dl_read(d, 2.0f + p->ph * win), b = dl_read(d, 2.0f + p2 * win);
    float ga = sin2pi(0.5f * p->ph), gb = sin2pi(0.5f * p2);
    return a * ga + b * gb;
}
