/* native.c -- Z-XY Pad's own modules (see native.h). */
#include "native.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

#define SR 44100.0f
#define MASK (NAT_LEN - 1)
static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float expmap(float lo, float hi, float t) { return lo * powf(hi / lo, t); }
static inline float sat(float x) { x = clampf(x, -3, 3); return x * (27 + x * x) / (27 + 9 * x * x); }
static inline uint32_t xr(uint32_t *s) { uint32_t x = *s ? *s : 0x9e3779b9u; x ^= x << 13; x ^= x >> 17; x ^= x << 5; return *s = x; }
static inline float urand(uint32_t *s) { return (float)(xr(s) >> 8) * (1.0f / 16777216.0f); }
static inline float rd(const float *b, double pos) {   /* read at an absolute (fractional) buffer position */
    double fl = floor(pos); uint32_t i = (uint32_t)(int64_t)fl; float f = (float)(pos - fl);
    float a = b[i & MASK], c = b[(i + 1) & MASK];
    return a + (c - a) * f;
}
/* Simper state-variable filter, one stage: st[0], st[1] the integrators */
static inline void svf(float *st, float x, float g, float k, float *lp, float *bp, float *hp) {
    float a1 = 1.0f / (1.0f + g * (g + k)), a2 = g * a1, a3 = g * a2;
    float v3 = x - st[1], v1 = a1 * st[0] + a2 * v3, v2 = st[1] + a2 * st[0] + a3 * v3;
    st[0] = 2 * v1 - st[0]; st[1] = 2 * v2 - st[1];
    *lp = v2; *bp = v1; *hp = x - k * v1 - v2;
}
static inline float gof(float hz) { return tanf(3.14159265f * clampf(hz, 16, SR * 0.45f) / SR); }

static const float RPT_BEATS[9] = {2.0f, 1.0f, 2.0f / 3.0f, 0.5f, 1.0f / 3.0f, 0.25f, 1.0f / 6.0f, 0.125f, 0.0625f};
static const char *const RPT_NAMES[9] = {"1/2", "1/4", "1/4T", "1/8", "1/8T", "1/16", "1/16T", "1/32", "1/64"};
static const float GATE_BEATS[6] = {1.0f, 0.5f, 1.0f / 3.0f, 0.25f, 1.0f / 6.0f, 0.125f};
static const char *const GATE_NAMES[6] = {"1/4", "1/8", "1/8T", "1/16", "1/16T", "1/32"};
static const char *const PAT_NAMES[5] = {"Straight", "Offbeat", "Dotted", "5 of 8", "Random"};
static const uint16_t PAT_MASK[4] = {0xffff, 0xaaaa, 0x4925 /* x..x..x. */, 0x5a5a};

void nat_run(int kind, natst_t *s, const float *v, float *L, float *R, int n, float bpm, int reset) {
    if (bpm < 20) bpm = 120;
    switch (kind) {
    case NAT_BRPT: {   /* Length, Decay, Pitch, Tone, Gate, Mix */
        int li = (int)lroundf(clampf(v[0], 0, 8));
        double len = RPT_BEATS[li] * 60.0 / bpm * SR;
        if (len < 64) len = 64;
        float decay = v[1] / 100.0f, pitch = v[2] / 100.0f, gate = clampf(v[4] / 100.0f, 0.05f, 1.0f), mix = v[5] / 100.0f;
        float lp = 1.0f - expf(-6.2831853f * expmap(500, 20000, v[3] / 100.0f) / SR);
        if (reset) { s->cap = s->w; s->ph = 0; s->rep = 0; s->rgain = 1.0f; }
        for (int i = 0; i < n; i++) {
            s->bl[s->w & MASK] = L[i]; s->br[s->w & MASK] = R[i]; s->w++;
            double got = (double)(uint32_t)(s->w - s->cap);
            if (got <= len) { s->ph = got; continue; }   /* still catching the slice: play through */
            s->ph += 1.0;
            if (s->ph >= len) {
                s->ph -= len; s->rep++; s->rgain = powf(1.0f - 0.85f * decay, (float)s->rep);
                if (s->rgain < 0.06f || (pitch > 0 && s->rep >= 12)) { s->cap = s->w; s->ph = 0; s->rep = 0; s->rgain = 1.0f; continue; }   /* faded away: catch a new slice */
            }
            float rate = powf(2.0f, -pitch * 2.0f * (float)s->rep / 12.0f);
            double p = s->ph * rate;
            float env = 1.0f, fz = 88.0f;   /* 2 ms fades at the slice's ends and at the gate */
            double gl = len * gate;
            if (s->ph < fz) env = (float)(s->ph / fz);
            if (s->ph > gl - fz) env = fminf(env, (float)((gl - s->ph) / fz));
            if (env < 0) env = 0;
            float a = rd(s->bl, (double)s->cap + p) * env * s->rgain, b = rd(s->br, (double)s->cap + p) * env * s->rgain;
            s->lpl += lp * (a - s->lpl); s->lpr += lp * (b - s->lpr);
            L[i] = L[i] * (1 - mix) + s->lpl * mix; R[i] = R[i] * (1 - mix) + s->lpr * mix;
        }
        if ((uint32_t)(s->w - s->cap) > NAT_LEN - 8192) s->cap = s->w - (uint32_t)len;   /* never read what was overwritten */
        return;
    }
    case NAT_STOP: {   /* Time, Depth, Curve, Tone, Mix */
        float T = expmap(0.05f, 3.0f, v[0] / 100.0f), tgt = 1.0f - v[1] / 100.0f, curve = v[2] / 100.0f, mix = v[4] / 100.0f;
        float base = expmap(400, 18000, v[3] / 100.0f);
        if (reset) { s->rp = (double)s->w; s->speed = 1.0f; }
        float lin = (1.0f - tgt) / (T * SR), ex = 1.0f - expf(-3.0f / (T * SR));
        for (int i = 0; i < n; i++) {
            s->bl[s->w & MASK] = L[i]; s->br[s->w & MASK] = R[i]; s->w++;
            if (s->speed > tgt) { float d = (1 - curve) * lin + curve * ex * (s->speed - tgt); s->speed -= d > 1e-7f ? d : 1e-7f; if (s->speed < tgt) s->speed = tgt; }
            s->rp += s->speed;
            if ((double)s->w - s->rp > NAT_LEN - 8) s->rp = (double)s->w - (NAT_LEN - 8);
            float g = sqrtf(clampf((s->speed - 0.03f) * 5.0f, 0, 1));   /* below 3 % speed: stopped */
            float c = 1.0f - expf(-6.2831853f * base * (0.25f + 0.75f * s->speed) / SR);
            float a = rd(s->bl, s->rp - 2) * g, b = rd(s->br, s->rp - 2) * g;
            s->lpl += c * (a - s->lpl); s->lpr += c * (b - s->lpr);
            L[i] = L[i] * (1 - mix) + s->lpl * mix; R[i] = R[i] * (1 - mix) + s->lpr * mix;
        }
        return;
    }
    case NAT_GRAIN: {   /* Size, Pitch, Spread, Density, Reverse, Mix */
        float size = expmap(10, 400, v[0] / 100.0f) * 0.001f * SR, semis = v[1] - 12.0f, spread = v[2] / 100.0f, dens = v[3] / 100.0f;
        float rev = v[4] / 100.0f, mix = v[5] / 100.0f;
        float every = size / (1.0f + dens * 3.0f), norm = 1.0f / sqrtf(1.0f + dens * 3.0f) * 1.2f;
        if (reset) { for (int k = 0; k < 4; k++) s->g[k].on = 0; s->spawn = 0; if (!s->seed) s->seed = 0x6a09e667u; }
        for (int i = 0; i < n; i++) {
            s->bl[s->w & MASK] = L[i]; s->br[s->w & MASK] = R[i]; s->w++;
            if ((s->spawn -= 1.0f) <= 0) {
                s->spawn += every;
                for (int k = 0; k < 4; k++) if (!s->g[k].on) {
                    ngrain_t *g = &s->g[k];
                    float st = semis + spread * 12.0f * (2 * urand(&s->seed) - 1);
                    g->rate = powf(2.0f, st / 12.0f);
                    if (urand(&s->seed) < rev) g->rate = -g->rate;
                    g->len = size; g->age = 0; g->on = 1;
                    float need = size * (fabsf(g->rate) + 1.0f) + 64.0f;
                    g->pos = (float)s->w - need - urand(&s->seed) * size;   /* an absolute start, far enough back */
                    if (g->rate < 0) g->pos += size * fabsf(g->rate);
                    break;
                }
            }
            float a = 0, b = 0;
            for (int k = 0; k < 4; k++) {
                ngrain_t *g = &s->g[k];
                if (!g->on) continue;
                float t = g->age / g->len, w = 0.5f - 0.5f * cosf(6.2831853f * t);
                double p = (double)g->pos + (double)g->age * g->rate;
                a += rd(s->bl, p) * w; b += rd(s->br, p) * w;
                if ((g->age += 1.0f) >= g->len) g->on = 0;
            }
            L[i] = L[i] * (1 - mix) + a * norm * mix; R[i] = R[i] * (1 - mix) + b * norm * mix;
        }
        return;
    }
    case NAT_GATE: {   /* Rate, Depth, Shape, Pattern, Swing, Mix */
        int ri = (int)lroundf(clampf(v[0], 0, 5)), pat = (int)lroundf(clampf(v[3], 0, 4));
        float step = GATE_BEATS[ri], depth = v[1] / 100.0f, shape = v[2] / 100.0f, swing = v[4] / 100.0f, mix = v[5] / 100.0f;
        double inc = bpm / 60.0 / SR;
        float sm = 1.0f - expf(-1.0f / ((0.0008f + shape * step * 60.0f / bpm * 0.25f) * SR));
        if (reset) { s->beat = 0; if (!s->seed) s->seed = 0x3c6ef372u; }
        for (int i = 0; i < n; i++) {
            double st = s->beat / step; long k = (long)floor(st); double fr = st - (double)k;
            if (k & 1) fr -= swing * 0.33;
            int on;
            if (pat == 4) { uint32_t h = (uint32_t)k * 2654435761u ^ s->seed; on = (h >> 13) & 1; }
            else on = (PAT_MASK[pat] >> (k & 15)) & 1;
            float tgt = on && fr >= 0 && fr < 0.5 ? 1.0f : 0.0f;
            s->genv += sm * (tgt - s->genv);
            float g = 1.0f - depth * (1.0f - s->genv);
            L[i] = L[i] * (1 - mix) + L[i] * g * mix; R[i] = R[i] * (1 - mix) + R[i] * g * mix;
            s->beat += inc;
        }
        if (s->beat > 1e6) s->beat = fmod(s->beat, 64.0);
        return;
    }
    case NAT_DJF: {   /* Freq (0..100, 50 open), Reso, Drive, Slope */
        float f = v[0], q = 0.707f + (v[1] / 100.0f) * (v[1] / 100.0f) * 9.0f, k = 1.0f / q, drv = 1.0f + v[2] / 100.0f * 4.0f;
        int two = v[3] > 0.5f, hp = f > 52.0f, open = f >= 48.0f && f <= 52.0f;
        float fc = hp ? expmap(20, 9000, (f - 52.0f) / 48.0f) : expmap(60, 20000, clampf(f / 48.0f, 0, 1));
        float g = gof(fc);
        float edge = open ? 0.0f : 1.0f;
        for (int i = 0; i < n; i++) {
            float x[2] = {L[i], R[i]};
            for (int c = 0; c < 2; c++) {
                float y = drv > 1.01f ? sat(x[c] * drv) / sat(drv) : x[c], lp, bp, h;
                svf(s->f[c], y, g, k, &lp, &bp, &h); y = hp ? h : lp;
                if (two) { svf(s->f[2 + c], y, g, 1.414f, &lp, &bp, &h); y = hp ? h : lp; }
                x[c] = x[c] + (y - x[c]) * edge;
            }
            L[i] = x[0]; R[i] = x[1];
        }
        return;
    }
    case NAT_ISO: {   /* Low, Mid, High, LoXover, HiXover */
        float gl = powf(v[0] / 100.0f, 2.0f), gm = powf(v[1] / 100.0f, 2.0f), gh = powf(v[2] / 100.0f, 2.0f);
        float g1 = gof(expmap(80, 800, v[3] / 100.0f)), g2 = gof(expmap(1200, 8000, v[4] / 100.0f));
        for (int i = 0; i < n; i++) {
            float x[2] = {L[i], R[i]};
            for (int c = 0; c < 2; c++) {
                float lo, bp, hi, lo2, bp2, hi2;
                svf(s->iso[c], x[c], g1, 1.414f, &lo, &bp, &hi);
                svf(s->iso[2 + c], x[c], g2, 1.414f, &lo2, &bp2, &hi2);
                float mid = x[c] - lo - hi2;
                x[c] = lo * gl + mid * gm + hi2 * gh;
            }
            L[i] = x[0]; R[i] = x[1];
        }
        return;
    }
    default: return;
    }
}

int nat_text(int kind, int k, float v, char *buf, int len) {
    int iv = (int)lroundf(v);
    switch (kind) {
    case NAT_BRPT: if (k == 0) return snprintf(buf, len, "%s", RPT_NAMES[iv < 0 ? 0 : iv > 8 ? 8 : iv]);
        if (k == 2) return v < 0.5f ? snprintf(buf, len, "0 st") : snprintf(buf, len, "-%.1f st", v / 100.0f * 2.0f);
        break;
    case NAT_STOP: if (k == 0) return snprintf(buf, len, "%.2fs", expmap(0.05f, 3.0f, v / 100.0f)); break;
    case NAT_GRAIN: if (k == 0) return snprintf(buf, len, "%dms", (int)expmap(10, 400, v / 100.0f));
        if (k == 1) return snprintf(buf, len, "%+d st", iv - 12);
        break;
    case NAT_GATE: if (k == 0) return snprintf(buf, len, "%s", GATE_NAMES[iv < 0 ? 0 : iv > 5 ? 5 : iv]);
        if (k == 3) return snprintf(buf, len, "%s", PAT_NAMES[iv < 0 ? 0 : iv > 4 ? 4 : iv]);
        break;
    case NAT_DJF:
        if (k == 0) {
            if (v > 52) { float f = expmap(20, 9000, (v - 52) / 48.0f); return f < 1000 ? snprintf(buf, len, "HP %d", (int)f) : snprintf(buf, len, "HP %.1fk", f / 1000); }
            if (v < 48) { float f = expmap(60, 20000, v / 48.0f); return f < 1000 ? snprintf(buf, len, "LP %d", (int)f) : snprintf(buf, len, "LP %.1fk", f / 1000); }
            return snprintf(buf, len, "OPEN");
        }
        if (k == 3) return snprintf(buf, len, iv ? "24 dB" : "12 dB");
        break;
    case NAT_ISO:
        if (k == 3) return snprintf(buf, len, "%dHz", (int)expmap(80, 800, v / 100.0f));
        if (k == 4) { float f = expmap(1200, 8000, v / 100.0f); return snprintf(buf, len, "%.1fk", f / 1000); }
        if (k < 3) return iv <= 0 ? snprintf(buf, len, "KILL") : snprintf(buf, len, "%d%%", iv);
        break;
    default: break;
    }
    return snprintf(buf, len, "%d%%", iv);
}
