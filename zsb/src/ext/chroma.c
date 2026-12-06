/* chroma.c -- Tetrachrome's four modules. Every effect is original DSP written for this plugin, sized for an MPC Live
 * (armv7 NEON, one core shared with everything else): first-order and TPT filters, short interpolated delay lines, an
 * 8-line feedback delay network for SPACE, fixed-size grain voices for COLLAGE. One effect per module runs at a time;
 * a module that is off, or fading between effects, costs nothing once silent. */
#include "chroma.h"
#include <math.h>
#include <string.h>

#define SR 44100.0f
#define ISR (1.0f / 44100.0f)
#define PI_F 3.14159265f

static const char *const NAMES[M_COUNT][NFX] = {
    {"DRIVE", "SWEETEN", "FUZZ", "HOWL", "SWELL"},
    {"DOUBLER", "VIBRATO", "PHASER", "TREMOLO", "PITCH"},
    {"CASCADE", "REELS", "SPACE", "COLLAGE", "REVERSE"},
    {"FILTER", "SQUASH", "CASSETTE", "BROKEN", "INTERFERENCE"},
};
static const char *const MODS[M_COUNT] = {"CHARACTER", "MOVEMENT", "DIFFUSION", "TEXTURE"};
const char *chroma_fx_name(int m, int fx) { return (m >= 0 && m < M_COUNT && fx >= 0 && fx < NFX) ? NAMES[m][fx] : "?"; }
const char *chroma_mod_name(int m) { return (m >= 0 && m < M_COUNT) ? MODS[m] : "?"; }

/* ------------------------------------------------------------------ helpers */
static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float sat(float x) { x = clampf(x, -3.0f, 3.0f); return x * (27.0f + x * x) / (27.0f + 9.0f * x * x); }
static inline float fsin(float p) {          /* sin(2 pi p), any p */
    p -= (float)(int)p; if (p < 0) p += 1.0f;
    float v = 2.0f * p - 1.0f;                /* sin(2 pi p) = -sin(pi v) */
    float y = 4.0f * v * (1.0f - fabsf(v));
    y = 0.225f * (y * fabsf(y) - y) + y;
    return -y;
}
static inline float wrap1(float p) { return p - floorf(p); }
static inline float frand(uint32_t *s) { uint32_t x = *s; x ^= x << 13; x ^= x >> 17; x ^= x << 5; *s = x; return (float)(int32_t)x * (1.0f / 2147483648.0f); }
static inline float fast_log2(float x) {      /* Mineiro's fastlog2 */
    union { float f; uint32_t i; } vx = {x};
    union { uint32_t i; float f; } mx = {(vx.i & 0x007FFFFF) | 0x3f000000};
    float y = (float)vx.i * 1.1920928955078125e-7f;
    return y - 124.22551499f - 1.498030302f * mx.f - 1.72587999f / (0.3520887068f + mx.f);
}
static inline float fast_exp2(float p) {      /* Mineiro's fastpow2 */
    float offset = (p < 0) ? 1.0f : 0.0f, cp = p < -126.0f ? -126.0f : p > 60.0f ? 60.0f : p;
    int w = (int)cp; float z = cp - (float)w + offset;
    union { uint32_t i; float f; } v = {(uint32_t)((1 << 23) * (cp + 121.2740575f + 27.7280233f / (4.84252568f - z) - 1.49012907f * z))};
    return v.f;
}
static inline float db2g(float db) { return fast_exp2(db * 0.16609640f); }
static inline float onepole(float hz) { return 1.0f - expf(-2.0f * PI_F * hz * ISR); }
static inline float volg(float v) { return 4.0f * v * v; }   /* effect vol: 0 = silent, noon = unity, max = +12 dB */

static inline float rdbuf(const float *b, int mask, float pos) {   /* linear interpolation, pos in buffer samples */
    int i = (int)floorf(pos); float f = pos - (float)i;
    float a = b[i & mask], c = b[(i + 1) & mask];
    return a + (c - a) * f;
}
/* TPT state variable filter (Zavalishin / Simper): g = tan(pi fc / fs), k = 1/Q */
static inline void svf(svf_t *s, float x, float g, float k, float *lp, float *bp, float *hp) {
    float a1 = 1.0f / (1.0f + g * (g + k)), a2 = g * a1, a3 = g * a2;
    float v3 = x - s->lp, v1 = a1 * s->bp + a2 * v3, v2 = s->lp + a2 * s->bp + a3 * v3;
    s->bp = 2.0f * v1 - s->bp; s->lp = 2.0f * v2 - s->lp;
    *lp = v2; *bp = v1; if (hp) *hp = x - k * v1 - v2;
}
static inline float svf_g(float hz) { hz = clampf(hz, 10.0f, 20500.0f); return tanf(PI_F * hz * ISR); }
/* slow random walk in -1..1 (drift): a new target every `period` samples, glided to */
static inline float drift_step(mod_t *m, int n, float period) {
    m->rnd_c -= (float)n;
    if (m->rnd_c <= 0) { m->rnd_t = frand(&m->seed); m->rnd_c = period * (0.6f + 0.4f * fabsf(frand(&m->seed))); }
    m->rnd += (m->rnd_t - m->rnd) * clampf((float)n / period * 2.0f, 0, 1);
    return m->rnd;
}
/* small Schroeder allpasses for the CASCADE / SPACE diffusers */
static const int APL[4] = {241, 593, 337, 719};
static inline float allpass_(chroma_t *c, int i, float x, float g) {
    int r = (c->apw[i] - APL[i]) & 1023;
    float d = c->apb[i][r], y = d - g * x;
    c->apb[i][c->apw[i]] = x + g * y;
    c->apw[i] = (c->apw[i] + 1) & 1023;
    return y;
}
#define allpass(i, x, g) allpass_(c, i, x, g)

/* ------------------------------------------------------------------ CHARACTER: tilt EQ, dynamics, drive */
typedef struct { float gl, gh, a; } tilt_t;
static inline tilt_t tilt_make(float t) {
    tilt_t r = {db2g((0.5f - t) * 16.0f), db2g((t - 0.5f) * 16.0f), 0.0884f};   /* +-8 dB around 650 Hz */
    return r;
}
static inline float tilt_run(const tilt_t *t, float *z, float x) { *z += (x - *z) * t->a; return *z * t->gl + (x - *z) * t->gh; }

static void fx_drive(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], g = 1.0f + 4.0f * a + 44.0f * a * a, gin = 0.5f + m->sm[2];
    float mk = 0.25f / sat(g * 0.25f), off = sat(0.08f), vg = volg(m->sm[3]);
    tilt_t t = tilt_make(m->sm[0]);
    float *z = m->s;   /* 0,1 hp; 2,3 dc; 4,5 post lp; 6,7 tilt */
    for (int j = 0; j < n; j++) {
        float *x[2] = {&L[j], &R[j]};
        for (int c = 0; c < 2; c++) {
            float v = *x[c] * gin;
            z[c] += (v - z[c]) * 0.0141f;            /* 100 Hz: keep 20 % of the lows */
            v -= 0.8f * z[c];
            float y = (sat(g * v + 0.08f) - off) * mk;
            z[2 + c] += (y - z[2 + c]) * 0.0007f; y -= z[2 + c];
            z[4 + c] += (y - z[4 + c]) * 0.62f; y = z[4 + c];   /* ~7 kHz soften */
            *x[c] = tilt_run(&t, &z[6 + c], y) * vg;
        }
    }
}
static void fx_sweeten(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], thr_db = -10.0f - 26.0f * m->sm[2], ratio = 1.0f + 5.0f * a, slope = 1.0f - 1.0f / ratio;
    float mk_db = -thr_db * slope * 0.55f, ex = 0.6f * a, vg = volg(m->sm[3]);
    tilt_t t = tilt_make(m->sm[0]);
    float *z = m->s;   /* 0 env; 2,3 dc; 6,7 tilt */
    for (int j = 0; j < n; j++) {
        float pk = fmaxf(fabsf(L[j]), fabsf(R[j]));
        z[0] += (pk - z[0]) * (pk > z[0] ? 0.0045f : 0.00019f);      /* 5 ms attack, 120 ms release */
        float edb = 6.0206f * fast_log2(z[0] + 1e-6f);
        float gdb = (edb > thr_db ? (thr_db - edb) * slope : 0.0f) + mk_db;
        float g = db2g(gdb);
        float *x[2] = {&L[j], &R[j]};
        for (int c = 0; c < 2; c++) {
            float y = *x[c] * g;
            y = y + ex * y * fabsf(y);                                 /* warm even harmonics */
            y = sat(y);
            z[2 + c] += (y - z[2 + c]) * 0.0007f; y -= z[2 + c];
            *x[c] = tilt_run(&t, &z[6 + c], y) * vg;
        }
    }
}
static void fx_fuzz(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], g = 6.0f + 500.0f * a * a + 30.0f * a, gin = 0.4f + 1.2f * m->sm[2], vg = volg(m->sm[3]) * 0.2f;
    tilt_t t = tilt_make(m->sm[0]);
    float *z = m->s;   /* 0,1 hp; 2,3 dc; 4,5 lp1; 8,9 lp2; 6,7 tilt; 10 env */
    for (int j = 0; j < n; j++) {
        float pk = fmaxf(fabsf(L[j]), fabsf(R[j]));
        z[10] += (pk - z[10]) * (pk > z[10] ? 0.01f : 0.0004f);
        float gate = clampf((z[10] - 0.0015f) * 300.0f, 0, 1);
        float *x[2] = {&L[j], &R[j]};
        for (int c = 0; c < 2; c++) {
            float v = *x[c] * gin;
            z[c] += (v - z[c]) * 0.0085f; v -= z[c];                  /* 60 Hz */
            float y = sat(g * v);
            y = y > 0 ? y * 0.82f : y;                                 /* asymmetric: the germanium-ish rasp */
            y = sat(y * 2.2f + 0.15f) - 0.148f;
            z[2 + c] += (y - z[2 + c]) * 0.0007f; y -= z[2 + c];
            z[4 + c] += (y - z[4 + c]) * 0.48f; z[8 + c] += (z[4 + c] - z[8 + c]) * 0.48f; y = z[8 + c];   /* ~4.5 kHz, 2 poles */
            *x[c] = tilt_run(&t, &z[6 + c], y * gate) * vg;
        }
    }
}
static void fx_howl(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], k = 1.0f / (1.0f + 22.0f * a), fb = 0.62f * a, sens = m->sm[2], vg = volg(m->sm[3]);
    float *z = m->s;   /* 0 env; 6,7 feedback */
    float pk = 0; for (int j = 0; j < n; j++) pk = fmaxf(pk, fmaxf(fabsf(L[j]), fabsf(R[j])));
    z[0] += (pk - z[0]) * (pk > z[0] ? 0.5f : 0.03f);
    float fc = 180.0f * fast_exp2(m->sm[0] * 4.6f) * (1.0f + sens * 6.0f * clampf(z[0] * 3.0f, 0, 1));
    float g = svf_g(fminf(fc, 9000.0f)), dry = 1.0f - 0.55f * a, wet = 0.25f + 0.6f * a;
    for (int j = 0; j < n; j++) {
        float *x[2] = {&L[j], &R[j]};
        for (int c = 0; c < 2; c++) {
            float lp, bp, in = *x[c] + fb * sat(z[6 + c] * 1.5f);
            svf(&m->f[c], in, g, k, &lp, &bp, NULL);
            z[6 + c] = bp;
            *x[c] = (dry * *x[c] + wet * k * 2.0f * sat(bp * 1.2f) * (0.6f + 2.0f * a)) * vg;
        }
    }
}
static void fx_swell(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], thr = db2g(-18.0f - 32.0f * m->sm[2]), tau = 0.02f + 2.2f * a * a, rc = 1.0f - expf(-ISR / tau), vg = volg(m->sm[3]);
    tilt_t t = tilt_make(m->sm[0]);
    float *z = m->s;   /* 0 env, 1 armed, 2 gain, 6,7 tilt */
    for (int j = 0; j < n; j++) {
        float pk = fmaxf(fabsf(L[j]), fabsf(R[j]));
        z[0] += (pk - z[0]) * (pk > z[0] ? 0.02f : 0.0005f);
        if (z[0] < thr * 0.5f) z[1] = 1.0f;
        else if (z[1] > 0.5f && z[0] > thr) { z[1] = 0.0f; if (a > 0.02f) z[2] = 0.0f; }
        z[2] += (1.0f - z[2]) * rc;
        float gg = z[2] * z[2];
        L[j] = tilt_run(&t, &z[6], L[j] * gg) * vg;
        R[j] = tilt_run(&t, &z[7], R[j] * gg) * vg;
    }
}

/* ------------------------------------------------------------------ MOVEMENT */
static inline float rate_hz(float k) { return 0.05f * fast_exp2(k * 7.9f); }   /* 0.05 .. 12 Hz */
static const float PITCH_SEMI[12] = {-24, -12, -7, -5, -3, -2, 2, 3, 5, 7, 12, 19};
float chroma_pitch_semi(float k) { int i = (int)(k * 11.999f); return PITCH_SEMI[i < 0 ? 0 : i > 11 ? 11 : i]; }

static void fx_doubler(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], d = m->sm[2], vg = volg(m->sm[3]), dr = drift_step(m, n, 9000.0f);
    float inc = rate_hz(m->sm[0]) * 0.25f * ISR, dep = (0.0008f + 0.0025f * d) * SR;
    float norm = 1.0f / (1.0f + 0.45f * a * vg);
    for (int j = 0; j < n; j++) {
        c->pb[0][c->pw] = L[j]; c->pb[1][c->pw] = R[j];
        m->ph = wrap1(m->ph + inc);
        float dl = 0.013f * SR + dep * (fsin(m->ph) + 0.4f * dr), drr = 0.021f * SR + dep * (fsin(m->ph + 0.37f) - 0.4f * dr);
        float wl = rdbuf(c->pb[0], PBUF - 1, (float)c->pw - dl), wr = rdbuf(c->pb[1], PBUF - 1, (float)c->pw - drr);
        m->s[0] += (wl - m->s[0]) * 0.55f; m->s[1] += (wr - m->s[1]) * 0.55f;   /* a slightly darker double */
        L[j] = (L[j] + a * vg * m->s[1]) * norm;                                  /* cross-panned: wide */
        R[j] = (R[j] + a * vg * m->s[0]) * norm;
        c->pw = (c->pw + 1) & (PBUF - 1);
    }
}
static void fx_vibrato(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), dr = drift_step(m, n, 4000.0f);
    float inc = rate_hz(m->sm[0]) * (1.0f + 0.6f * m->sm[2] * dr) * ISR, dep = (0.0002f + 0.0045f * a * a) * SR;
    for (int j = 0; j < n; j++) {
        c->pb[0][c->pw] = L[j]; c->pb[1][c->pw] = R[j];
        m->ph = wrap1(m->ph + inc);
        float dl = 0.002f * SR + dep * (1.0f + fsin(m->ph));
        L[j] = rdbuf(c->pb[0], PBUF - 1, (float)c->pw - dl) * vg;
        R[j] = rdbuf(c->pb[1], PBUF - 1, (float)c->pw - dl) * vg;
        c->pw = (c->pw + 1) & (PBUF - 1);
    }
}
static void fx_phaser(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), dr = drift_step(m, n, 5000.0f);
    float inc = rate_hz(m->sm[0]) * (1.0f + 0.6f * m->sm[2] * dr) * ISR, oct = 1.0f + 3.6f * a, fb = 0.15f + 0.55f * a;
    float *z = m->s;   /* 0..5 L stages, 6..11 R stages, 12,13 feedback */
    for (int j0 = 0; j0 < n; j0 += 16) {
        int j1 = j0 + 16 < n ? j0 + 16 : n;
        m->ph = wrap1(m->ph + inc * (float)(j1 - j0));
        float co[2];
        for (int c = 0; c < 2; c++) {
            float lfo = 0.5f + 0.5f * fsin(m->ph + 0.25f * (float)c);
            float fc = 160.0f * fast_exp2(oct * lfo), x = PI_F * fc * ISR, tn = x + x * x * x * (1.0f / 3.0f);
            co[c] = (tn - 1.0f) / (tn + 1.0f);
        }
        for (int j = j0; j < j1; j++) {
            float *x[2] = {&L[j], &R[j]};
            for (int c = 0; c < 2; c++) {
                float v = *x[c] + fb * z[12 + c], *st = &z[6 * c];
                for (int s = 0; s < 6; s++) { float y = co[c] * v + st[s]; st[s] = v - co[c] * y; v = y; }
                z[12 + c] = v;
                *x[c] = 0.5f * (*x[c] + v) * vg * 1.15f;
            }
        }
    }
}
static void fx_tremolo(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], d = m->sm[2], vg = volg(m->sm[3]);
    float hz = rate_hz(m->sm[0]), inc = hz * ISR, sq = 1.0f + 5.0f * a * a, sqn = 1.0f / sat(sq), off = 0.5f * d;
    for (int j = 0; j < n; j++) {
        m->ph = wrap1(m->ph + inc);
        float l1 = sat(sq * fsin(m->ph)) * sqn, l2 = sat(sq * fsin(m->ph + off)) * sqn;
        L[j] *= (1.0f - a * (0.5f - 0.5f * l1)) * vg;
        R[j] *= (1.0f - a * (0.5f - 0.5f * l2)) * vg;
    }
}
static void fx_pitch(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), dr = drift_step(m, n, 6000.0f);
    float semi = chroma_pitch_semi(m->sm[0]);
    float ratio = fast_exp2(semi / 12.0f) * (1.0f + 0.008f * m->sm[2] * dr);
    const float W = 0.055f * SR;
    float inc = (1.0f - ratio) / W, dry = 1.0f - 0.7f * a * a, wet = a * vg;
    for (int j = 0; j < n; j++) {
        c->pb[0][c->pw] = L[j]; c->pb[1][c->pw] = R[j];
        m->ph = wrap1(m->ph + inc);
        float p2 = wrap1(m->ph + 0.5f);
        float g1 = 0.5f - 0.5f * fsin(m->ph + 0.25f), g2 = 1.0f - g1;
        float d1 = 6.0f + m->ph * W, d2 = 6.0f + p2 * W, w = (float)c->pw;
        float sl = g1 * rdbuf(c->pb[0], PBUF - 1, w - d1) + g2 * rdbuf(c->pb[0], PBUF - 1, w - d2);
        float sr = g1 * rdbuf(c->pb[1], PBUF - 1, w - d1) + g2 * rdbuf(c->pb[1], PBUF - 1, w - d2);
        L[j] = L[j] * dry + sl * wet; R[j] = R[j] * dry + sr * wet;
        c->pw = (c->pw + 1) & (PBUF - 1);
    }
}

/* ------------------------------------------------------------------ DIFFUSION */
static inline float dread(chroma_t *c, int ch, float dly) { return rdbuf(c->db[ch], DBUF - 1, (float)c->dw - dly); }
static inline float dly_target(chroma_t *c) { return clampf(c->delay_s * SR, 64.0f, (float)DBUF * 0.8f); }

static void fx_cascade(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), dr = drift_step(m, n, 12000.0f), d = m->sm[2];
    float fb = 0.9f * a, wet = fminf(1.0f, 2.2f * a) * vg * 0.7f, tgt = dly_target(c);
    float *z = m->s;   /* 0,1 loop lp */
    for (int j = 0; j < n; j++) {
        c->dsm += (tgt - c->dsm) * 0.0004f;
        float T = c->dsm * (1.0f + 0.004f * d * dr);
        float t1l = dread(c, 0, T * 0.25f), t2l = dread(c, 0, T * 0.5f), t3l = dread(c, 0, T * 0.75f), t4l = dread(c, 0, T);
        float t1r = dread(c, 1, T * 0.25f), t2r = dread(c, 1, T * 0.5f), t3r = dread(c, 1, T * 0.75f), t4r = dread(c, 1, T);
        float ol = 0.3f * t1r + 0.55f * t2l + 0.45f * t3r + 0.85f * t4l;     /* taps step across the field */
        float orr = 0.3f * t1l + 0.55f * t2r + 0.45f * t3l + 0.85f * t4r;
        float fl = allpass(0, allpass(1, t4r, 0.55f), 0.55f), fr = allpass(2, allpass(3, t4l, 0.55f), 0.55f);   /* each repeat smears more */
        z[0] += (fl - z[0]) * 0.55f; z[1] += (fr - z[1]) * 0.55f;
        c->db[0][c->dw] = L[j] + fb * sat(z[0]); c->db[1][c->dw] = R[j] + fb * sat(z[1]);
        c->dw = (c->dw + 1) & (DBUF - 1);
        L[j] += wet * ol; R[j] += wet * orr;
    }
}
static void fx_reels(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), d = m->sm[2], dr = drift_step(m, n, 20000.0f);
    float fb = 1.04f * a, wet = fminf(1.0f, 1.8f * a) * vg * 0.8f, tgt = dly_target(c);
    float *z = m->s;   /* 0,1 lp; 2,3 hp */
    for (int j = 0; j < n; j++) {
        c->dsm += (tgt - c->dsm) * 0.00025f;                          /* tape glide when the time moves */
        m->ph = wrap1(m->ph + 0.55f * ISR); m->ph2 = wrap1(m->ph2 + 6.3f * ISR);
        float mod = 1.0f + (0.2f + d) * (0.0035f * fsin(m->ph) + 0.0009f * fsin(m->ph2) + 0.0015f * dr);
        float yl = dread(c, 0, c->dsm * mod), yr = dread(c, 1, c->dsm * mod * 1.013f);
        z[0] += (yl - z[0]) * 0.36f; z[1] += (yr - z[1]) * 0.36f;     /* ~3.2 kHz */
        z[2] += (z[0] - z[2]) * 0.017f; z[3] += (z[1] - z[3]) * 0.017f;
        float ll = z[0] - z[2], lr = z[1] - z[3];
        c->db[0][c->dw] = L[j] + sat(fb * ll * 1.1f) * 0.92f; c->db[1][c->dw] = R[j] + sat(fb * lr * 1.1f) * 0.92f;
        c->dw = (c->dw + 1) & (DBUF - 1);
        L[j] += wet * ll; R[j] += wet * lr;
    }
}
static const int RLEN[NLINES] = {1187, 1427, 1601, 1867, 2053, 2297, 2539, 2803};
static void fx_space(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), d = m->sm[2];
    float rt = 0.5f + 17.5f * m->sm[0] * m->sm[0];      /* SPACE: TIME is the decay, 0.5 .. 18 s */
    float gk[NLINES];
    for (int i = 0; i < NLINES; i++) gk[i] = db2g(-60.0f * (float)RLEN[i] / (SR * rt));
    float wet = a * 1.3f * vg * 0.5f, mdep = 2.0f + 10.0f * d;
    float *z = m->s;   /* 0..7 damping */
    for (int j = 0; j < n; j++) {
        m->ph = wrap1(m->ph + 0.31f * ISR); m->ph2 = wrap1(m->ph2 + 0.43f * ISR);
        float il = allpass(0, allpass(1, L[j], 0.62f), 0.62f), ir = allpass(2, allpass(3, R[j], 0.62f), 0.62f);
        float y[NLINES], sum = 0;
        for (int i = 0; i < NLINES; i++) {
            float md = (i & 1) ? fsin(m->ph2 + 0.13f * i) : fsin(m->ph + 0.11f * i);
            float v = rdbuf(c->rl[i], 4095, (float)c->rw - (float)RLEN[i] + mdep * (1.0f + md) * 0.5f);
            z[i] += (v - z[i]) * 0.48f;            /* air damping ~4.6 kHz */
            y[i] = z[i] * gk[i];
            sum += y[i];
        }
        sum *= 0.25f;                              /* Householder: y - 2/N sum */
        for (int i = 0; i < NLINES; i++) c->rl[i][c->rw] = y[i] - sum + ((i & 1) ? ir : il) * 0.35f;
        c->rw = (c->rw + 1) & 4095;
        float ol = y[0] - y[2] + y[4] - y[6], orr = y[1] - y[3] + y[5] - y[7];
        L[j] += wet * ol; R[j] += wet * orr;
    }
}
static void fx_collage(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), d = m->sm[2], T = clampf(c->delay_s, 0.03f, 2.0f);
    float wet = fminf(1.0f, 1.6f * a) * vg * 0.75f, fb = 0.42f * a;
    float glen = clampf(T * 0.6f, 0.04f, 0.6f) * SR, every = (0.04f + T * 0.35f) * SR;
    float span = fminf(2.6f, 0.3f + T * 2.0f) * SR;
    for (int j = 0; j < n; j++) {
        if ((m->s[0] -= 1.0f) <= 0) {                                 /* spawn a grain */
            m->s[0] = every * (0.5f + fabsf(frand(&m->seed)));
            for (int g = 0; g < NGRAIN; g++) if (!c->gr[g].on) {
                grain_t *gr = &c->gr[g];
                float r = fabsf(frand(&m->seed));
                gr->inc = 1.0f;
                if (fabsf(frand(&m->seed)) < 0.7f * d) gr->inc = r < 0.4f ? 2.0f : r < 0.7f ? 0.5f : 1.5f;
                if (fabsf(frand(&m->seed)) < 0.3f) gr->inc = -gr->inc;    /* backwards */
                gr->len = glen * (0.6f + 0.4f * r);
                float dmin = gr->len * (gr->inc > 1.0f ? gr->inc : 1.0f) + 128.0f, D = dmin + fabsf(frand(&m->seed)) * fmaxf(span - dmin, 0.0f);
                if (gr->inc < 0) D = 64.0f + fabsf(frand(&m->seed)) * fmaxf(span - 2.0f * gr->len, 0.0f);
                gr->pos = (float)c->dw - D; gr->age = 0; gr->pan = frand(&m->seed) * 0.8f; gr->gain = 0.55f + 0.45f * r; gr->on = 1;
                break;
            }
        }
        float ol = 0, orr = 0;
        for (int g = 0; g < NGRAIN; g++) {
            grain_t *gr = &c->gr[g];
            if (!gr->on) continue;
            float w = 0.5f - 0.5f * fsin(gr->age / gr->len + 0.25f), sl = rdbuf(c->db[0], DBUF - 1, gr->pos), sr = rdbuf(c->db[1], DBUF - 1, gr->pos);
            float v = 0.5f * (sl + sr) * w * gr->gain;
            ol += v * (1.0f - gr->pan); orr += v * (1.0f + gr->pan);
            gr->pos += gr->inc; gr->age += 1.0f;
            if (gr->age >= gr->len) gr->on = 0;
        }
        c->db[0][c->dw] = L[j] + fb * sat(ol); c->db[1][c->dw] = R[j] + fb * sat(orr);
        c->dw = (c->dw + 1) & (DBUF - 1);
        L[j] += wet * ol; R[j] += wet * orr;
    }
}
static void fx_reverse(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), d = m->sm[2];
    float fb = 0.65f * a, wet = fminf(1.0f, 1.8f * a) * vg * 0.8f, tgt = clampf(c->delay_s * SR, 2048.0f, (float)DBUF * 0.45f);
    float *z = m->s;   /* 2,3 latched chunk lengths of the two heads */
    if (z[2] < 1.0f) z[2] = tgt;
    if (z[3] < 1.0f) z[3] = tgt;
    float sp = 1.0f + 0.003f * d * drift_step(m, n, 15000.0f);
    for (int j = 0; j < n; j++) {
        float p1 = m->ph, p2 = wrap1(m->ph + 0.5f);
        float g1 = 0.5f - 0.5f * fsin(p1 + 0.25f), g2 = 1.0f - g1;
        float d1 = 2.0f * p1 * z[2] * sp + 2.0f, d2 = 2.0f * p2 * z[3] * sp + 2.0f;
        float ol = g1 * dread(c, 0, d1) + g2 * dread(c, 0, d2), orr = g1 * dread(c, 1, d1) + g2 * dread(c, 1, d2);
        float np = m->ph + 1.0f / z[2];
        if (np >= 1.0f) { np -= 1.0f; z[2] = tgt; }           /* each head takes a new length only as it restarts */
        if (wrap1(np + 0.5f) < p2) z[3] = tgt;
        m->ph = np;
        c->db[0][c->dw] = L[j] + fb * sat(orr); c->db[1][c->dw] = R[j] + fb * sat(ol);
        c->dw = (c->dw + 1) & (DBUF - 1);
        L[j] += wet * ol; R[j] += wet * orr;
    }
}

/* ------------------------------------------------------------------ TEXTURE */
static void fx_filter(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]);
    float g = svf_g(19000.0f * fast_exp2(-7.0f * a)), k = 1.0f / (0.707f + 2.6f * a);
    for (int j = 0; j < n; j++) {
        float lp, bp;
        svf(&m->f[0], L[j], g, k, &lp, &bp, NULL); L[j] = lp * vg;
        svf(&m->f[1], R[j], g, k, &lp, &bp, NULL); R[j] = lp * vg;
    }
}
static void fx_squash(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), thr = -4.0f - 34.0f * a, slope = 1.0f - 1.0f / 8.0f, mk = -thr * 0.6f;
    float *z = m->s;
    for (int j = 0; j < n; j++) {
        float pk = fmaxf(fabsf(L[j]), fabsf(R[j]));
        z[0] += (pk - z[0]) * (pk > z[0] ? 0.045f : 0.00038f);         /* 0.5 ms / 60 ms */
        float edb = 6.0206f * fast_log2(z[0] + 1e-6f);
        float g = db2g((edb > thr ? (thr - edb) * slope : 0.0f) + mk);
        L[j] = sat(L[j] * g) * vg; R[j] = sat(R[j] * g) * vg;
    }
}
static void fx_cassette(chroma_t *c, mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), dr = drift_step(m, n, 8000.0f);
    float lpc = onepole(15000.0f * fast_exp2(-2.0f * a)), drive = 1.0f + 2.5f * a, mk = 1.0f / sat(drive * 0.3f) * 0.3f;
    float hiss = 0.006f * a * a;
    float *z = m->s;   /* 0..3 lp, 4,5 hp, 6 hiss lp */
    for (int j = 0; j < n; j++) {
        c->tb[0][c->tw] = L[j]; c->tb[1][c->tw] = R[j];
        m->ph = wrap1(m->ph + 0.45f * ISR); m->ph2 = wrap1(m->ph2 + 7.1f * ISR);
        float dl = 0.004f * SR + a * SR * (0.0016f * (1.0f + fsin(m->ph)) + 0.00025f * (1.0f + fsin(m->ph2)) + 0.0006f * (1.0f + dr));
        float yl = rdbuf(c->tb[0], 2047, (float)c->tw - dl), yr = rdbuf(c->tb[1], 2047, (float)c->tw - dl);
        c->tw = (c->tw + 1) & 2047;
        float nz = frand(&m->seed); z[6] += (nz - z[6]) * 0.3f;
        float *y[2] = {&yl, &yr};
        for (int ch = 0; ch < 2; ch++) {
            float v = sat(*y[ch] * drive) * mk + hiss * z[6];
            z[ch] += (v - z[ch]) * lpc; z[2 + ch] += (z[ch] - z[2 + ch]) * lpc;
            v = z[2 + ch];
            z[4 + ch] += (v - z[4 + ch]) * 0.0057f; v -= z[4 + ch] * 0.85f;   /* thin lows */
            *y[ch] = v;
        }
        L[j] = yl * vg; R[j] = yr * vg;
    }
}
static void fx_broken(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]);
    int hold = 1 + (int)(a * a * 22.0f);
    float levels = fast_exp2(15.0f - 11.5f * a), step = 1.0f / levels;
    float *z = m->s;   /* 0,1 held; 2 hold count; 3 drop gain; 4 drop target; 5 seg count; 6 drop segs */
    for (int j = 0; j < n; j++) {
        if ((z[5] -= 1.0f) <= 0) {
            z[5] = 2205.0f;
            if (z[6] > 0) z[6] -= 1.0f;
            else if (fabsf(frand(&m->seed)) < a * a * 0.35f) z[6] = 1.0f + floorf(fabsf(frand(&m->seed)) * 4.0f);
            z[4] = z[6] > 0 ? 0.04f : 1.0f;
        }
        z[3] += (z[4] - z[3]) * 0.02f;
        if ((z[2] -= 1.0f) <= 0) {
            z[2] = (float)hold;
            z[0] = floorf(L[j] * levels + 0.5f) * step; z[1] = floorf(R[j] * levels + 0.5f) * step;
        }
        L[j] = z[0] * z[3] * vg; R[j] = z[1] * z[3] * vg;
    }
}
static void fx_interference(mod_t *m, float *L, float *R, int n) {
    float a = m->sm[1], vg = volg(m->sm[3]), dr = drift_step(m, n, 7000.0f);
    float fc = 120.0f * fast_exp2(1.6f * (dr + 1.0f)), inc = fc * ISR;
    float g = svf_g(1400.0f), k = 1.0f / 1.2f;
    float *z = m->s;   /* 0 static env, 1 static target, 2 burst count, 3 crackle */
    float dry = 1.0f - 0.55f * a;
    for (int j = 0; j < n; j++) {
        if ((z[2] -= 1.0f) <= 0) { z[2] = 600.0f + 6000.0f * fabsf(frand(&m->seed)); z[1] = fabsf(frand(&m->seed)) < 0.35f ? fabsf(frand(&m->seed)) : 0.05f; }
        z[0] += (z[1] - z[0]) * 0.004f;
        float nz = frand(&m->seed), cr = 0;
        if (fabsf(frand(&m->seed)) < 0.0012f * a) cr = frand(&m->seed) * 0.5f;
        z[3] = z[3] * 0.6f + cr;
        m->ph = wrap1(m->ph + inc);
        float car = fsin(m->ph);
        for (int ch = 0; ch < 2; ch++) {
            float x = ch ? R[j] : L[j], lp, bp;
            float radio = x * (0.6f + 0.4f * car) + (nz * 0.12f * z[0] + z[3]) * a;
            svf(&m->f[ch], radio, g, k, &lp, &bp, NULL);
            float y = x * dry + a * 1.6f * bp;
            if (ch) R[j] = y * vg; else L[j] = y * vg;
        }
    }
}

/* ------------------------------------------------------------------ chain */
void chroma_reset_mod(chroma_t *c, int mi) {
    mod_t *m = &c->m[mi];
    memset(m->s, 0, sizeof m->s); memset(m->f, 0, sizeof m->f);
    m->ph = m->ph2 = 0; m->rnd = m->rnd_t = 0; m->rnd_c = 0;
    if (mi == M_MOVE) { memset(c->pb, 0, sizeof c->pb); }
    if (mi == M_DIFF) { memset(c->db, 0, sizeof c->db); memset(c->rl, 0, sizeof c->rl); memset(c->gr, 0, sizeof c->gr); memset(c->apb, 0, sizeof c->apb); c->dsm = dly_target(c); }
    if (mi == M_TEX) { memset(c->tb, 0, sizeof c->tb); }
}
void chroma_init(chroma_t *c) {
    memset(c, 0, sizeof *c);
    for (int i = 0; i < M_COUNT; i++) {
        c->m[i].seed = 0x9e3779b9u * (uint32_t)(i + 1);
        c->m[i].on = 1;
        c->k[i].knob = c->k[i].amount = c->k[i].second = c->k[i].vol = 0.5f;
        for (int j = 0; j < 4; j++) c->m[i].sm[j] = 0.5f;
    }
    c->delay_s = 0.4f;
    c->dsm = 0.4f * SR;
}
int chroma_active(const chroma_t *c) { for (int i = 0; i < M_COUNT; i++) if (c->m[i].xf > 0.0f) return 1; return 0; }

static void run_fx(chroma_t *c, int mi, float *L, float *R, int n) {
    mod_t *m = &c->m[mi];
    switch (mi * 8 + m->fx) {
    case M_CHAR * 8 + FX_DRIVE: fx_drive(m, L, R, n); break;
    case M_CHAR * 8 + FX_SWEETEN: fx_sweeten(m, L, R, n); break;
    case M_CHAR * 8 + FX_FUZZ: fx_fuzz(m, L, R, n); break;
    case M_CHAR * 8 + FX_HOWL: fx_howl(m, L, R, n); break;
    case M_CHAR * 8 + FX_SWELL: fx_swell(m, L, R, n); break;
    case M_MOVE * 8 + FX_DOUBLER: fx_doubler(c, m, L, R, n); break;
    case M_MOVE * 8 + FX_VIBRATO: fx_vibrato(c, m, L, R, n); break;
    case M_MOVE * 8 + FX_PHASER: fx_phaser(m, L, R, n); break;
    case M_MOVE * 8 + FX_TREMOLO: fx_tremolo(m, L, R, n); break;
    case M_MOVE * 8 + FX_PITCH: fx_pitch(c, m, L, R, n); break;
    case M_DIFF * 8 + FX_CASCADE: fx_cascade(c, m, L, R, n); break;
    case M_DIFF * 8 + FX_REELS: fx_reels(c, m, L, R, n); break;
    case M_DIFF * 8 + FX_SPACE: fx_space(c, m, L, R, n); break;
    case M_DIFF * 8 + FX_COLLAGE: fx_collage(c, m, L, R, n); break;
    case M_DIFF * 8 + FX_REVERSE: fx_reverse(c, m, L, R, n); break;
    case M_TEX * 8 + FX_FILTER: fx_filter(m, L, R, n); break;
    case M_TEX * 8 + FX_SQUASH: fx_squash(m, L, R, n); break;
    case M_TEX * 8 + FX_CASSETTE: fx_cassette(c, m, L, R, n); break;
    case M_TEX * 8 + FX_BROKEN: fx_broken(m, L, R, n); break;
    case M_TEX * 8 + FX_INTERFERENCE: fx_interference(m, L, R, n); break;
    }
}

void chroma_process(chroma_t *c, float *L, float *R, int n) {
    float dl[128], dr[128];
    for (int mi = 0; mi < M_COUNT; mi++) {
        mod_t *m = &c->m[mi];
        const modk_t *k = &c->k[mi];
        float tgt[4] = {k->knob, k->amount, k->second, k->vol};
        for (int i = 0; i < 4; i++) m->sm[i] += (tgt[i] - m->sm[i]) * 0.3f;   /* ~10 ms knob smoothing */
        float want = (m->on && m->pend == m->fx) ? 1.0f : 0.0f;
        if (m->xf <= 0.0f && want == 0.0f) {
            if (m->pend != m->fx) { m->fx = m->pend; chroma_reset_mod(c, mi); }
            continue;                                   /* off: no work at all */
        }
        if (m->xf <= 0.0f) { for (int i = 0; i < 4; i++) m->sm[i] = tgt[i]; }   /* coming in: start at the knobs */
        memcpy(dl, L, sizeof(float) * n); memcpy(dr, R, sizeof(float) * n);
        run_fx(c, mi, L, R, n);
        float x0 = m->xf, st = (float)n / (0.012f * SR), x1 = want > x0 ? fminf(want, x0 + st) : fmaxf(want, x0 - st);
        if (x0 < 1.0f || x1 < 1.0f) {
            for (int j = 0; j < n; j++) {
                float g = x0 + (x1 - x0) * (float)(j + 1) / (float)n;
                L[j] = dl[j] + (L[j] - dl[j]) * g; R[j] = dr[j] + (R[j] - dr[j]) * g;
            }
        }
        m->xf = x1;
    }
}

/* Z-Stomp 4.0: the state lives in a pedal's arena, which the engine hands over already zeroed -- set only what
 * chroma_init sets beyond zero (no 1.2 MB memset on the audio thread) */
void chroma_init_nz(chroma_t *c) {
    for (int i = 0; i < M_COUNT; i++) {
        c->m[i].seed = 0x9e3779b9u * (uint32_t)(i + 1);
        c->m[i].on = 1;
        c->k[i].knob = c->k[i].amount = c->k[i].second = c->k[i].vol = 0.5f;
        for (int j = 0; j < 4; j++) c->m[i].sm[j] = 0.5f;
    }
    c->delay_s = 0.4f;
    c->dsm = 0.4f * SR;
}
