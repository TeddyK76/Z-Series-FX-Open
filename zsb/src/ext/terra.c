/* terra.c -- Terrarium's effects. One capture buffer holds the recent input plus REPEATS feedback; grain/slice voices
 * (16, enveloped by SHAPE, panned, pitched by read speed, gliding) and fixed delay taps read from it. TIME picks a
 * note value of the tempo (TAP, MPC sync or 100 BPM), which sets each algorithm's step, slice or delay length; ACTIVITY
 * sets its density / speed / probability. FILTER (low-pass <- flat -> high-pass) and SPACE (an 8-line FDN reverb) shape
 * the wet sound. HOLD rewrites the buffer from itself one loop-length back, so it becomes a repeating loop and every
 * algorithm freezes on it. REVERSE plays voices backwards (and the delays through reversing heads).
 * All original DSP; no allocation in the audio path. */
#include "terra.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define SR 44100.0f
#define ISR (1.0f / 44100.0f)
#define PI_F 3.14159265f

static const float DIVB[NDIV] = {0.125f, 1.0f / 6.0f, 0.25f, 1.0f / 3.0f, 0.5f, 2.0f / 3.0f, 0.75f, 1.0f, 1.5f, 2.0f, 4.0f, 8.0f};
static const char *const DIVN[NDIV] = {"1/32", "1/16T", "1/16", "1/8T", "1/8", "1/4T", "1/8D", "1/4", "1/4D", "1/2", "1 BAR", "2 BARS"};
static const char *const FXN[FX_COUNT] = {"MOSAIC", "SEQ", "GLIDE", "HAZE", "TUNNEL", "STRUM", "BLOCKS", "INTERRUPT", "ARP", "PATTERN", "WARP"};
const char *terra_fx_name(int fx) { return fx >= 0 && fx < FX_COUNT ? FXN[fx] : "?"; }
static int div_of(float k) { int i = (int)(k * (NDIV - 0.001f)); return i < 0 ? 0 : i >= NDIV ? NDIV - 1 : i; }
const char *terra_div_name(float k) { return DIVN[div_of(k)]; }
double terra_unit(float k, float bpm) {
    if (bpm < 30.0f) bpm = 30.0f;
    if (bpm > 300.0f) bpm = 300.0f;
    double u = 60.0 / bpm * SR * DIVB[div_of(k)];
    return u < 256.0 ? 256.0 : u > 4.5 * SR ? 4.5 * SR : u;
}

/* ------------------------------------------------------------------ helpers */
static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float sat(float x) { x = clampf(x, -3.0f, 3.0f); return x * (27.0f + x * x) / (27.0f + 9.0f * x * x); }
static inline float rnd(terra_t *t) { uint32_t x = t->seed; x ^= x << 13; x ^= x >> 17; x ^= x << 5; t->seed = x; return (float)(x >> 8) * (1.0f / 16777216.0f); }
static inline float rndb(terra_t *t) { return 2.0f * rnd(t) - 1.0f; }
static inline float semi(float s) { return powf(2.0f, s / 12.0f); }
static inline float wrap1(float p) { return p - floorf(p); }
static inline float hs(float x) { return x * x * (3.0f - 2.0f * x); }   /* smooth 0..1 */
static inline float fsin(float p) {
    p -= floorf(p);
    float v = 2.0f * p - 1.0f, y = 4.0f * v * (1.0f - fabsf(v));
    return -(0.225f * (y * fabsf(y) - y) + y);
}
static inline float cread(const terra_t *t, int ch, double pos) {
    double f = floor(pos); long long i = (long long)f; float fr = (float)(pos - f);
    float a = t->cap[ch][i & CMASK], b = t->cap[ch][(i + 1) & CMASK];
    return a + (b - a) * fr;
}
static inline float dread(const terra_t *t, int ch, double d) { return cread(t, ch, (double)t->now - d); }

/* ------------------------------------------------------------------ voices */
/* seg_delay: how far back the segment STARTS (its older end). A forward voice plays [start, start + len*rate]; a
 * backward one plays the same span from its newer end. Delays are pushed back so no voice ever reads past the write
 * head, and shortened so none reads older than the buffer holds. */
static void spawn(terra_t *t, double seg_delay, double len, double r0, double r1, float gain, float pan) {
    if (t->rev) { r0 = -r0; r1 = -r1; }
    if (len < 64) len = 64;
    double rmax = fmax(fabs(r0), fabs(r1)), span = len * 0.5 * (fabs(r0) + fabs(r1));
    int fwd = r0 + r1 > 0;
    if (fwd) { double need = (fmax(r0, r1) - 1.0) * len + 128.0; if (seg_delay < need) seg_delay = need; }
    else if (seg_delay < span + 128.0) seg_delay = span + 128.0;
    if (seg_delay < 128.0) seg_delay = 128.0;
    double lim = CAP - 16384.0;
    if (seg_delay > lim) seg_delay = lim;
    if (!fwd && seg_delay - span < 128.0) { len = (seg_delay - 128.0) / rmax; span = len * rmax; }
    if (len < 64) return;
    int k = -1; float worst = -1;
    for (int i = 0; i < NV; i++) {
        if (!t->v[i].on) { k = i; break; }
        float a = t->v[i].age / t->v[i].len;
        if (a > worst) { worst = a; k = i; }
    }
    voice_t *v = &t->v[k];
    v->on = 1;
    v->pos = (double)t->now - seg_delay + (fwd ? 0.0 : span);
    v->rate = r0; v->drate = (r1 - r0) / len;
    v->len = (float)len; v->age = 0;
    v->att = 0.02f + 0.96f * t->shape;
    v->gain = gain;
    float p = clampf(pan, -1, 1) * 0.25f * PI_F + 0.25f * PI_F;
    v->pl = cosf(p) * 1.414f; v->pr = sinf(p) * 1.414f;
}
static inline void voices(terra_t *t, float *ol, float *orr) {
    float l = 0, r = 0;
    for (int i = 0; i < NV; i++) {
        voice_t *v = &t->v[i];
        if (!v->on) continue;
        float ph = v->age / v->len;
        float e = ph < v->att ? hs(ph / v->att) : hs(1.0f - (ph - v->att) / (1.0f - v->att + 1e-6f));
        float g = e * v->gain;
        l += cread(t, 0, v->pos) * g * v->pl; r += cread(t, 1, v->pos) * g * v->pr;
        v->pos += v->rate; v->rate += v->drate; v->age += 1.0f;
        if (v->age >= v->len) v->on = 0;
    }
    *ol = l; *orr = r;
}

/* ------------------------------------------------------------------ the algorithms' clocks */
static double step_of(terra_t *t) { float a = t->act; return t->unit * (a < 0.34f ? 1.0 : a < 0.67f ? 0.5 : 0.25); }

static void event(terra_t *t) {
    double U = t->unit, st = U;
    int v = t->var;
    float a = t->act;
    switch (t->fx) {
    case FX_MOSAIC: {
        static const float R[4][3] = {{1, 2, 2}, {2, 4, 2}, {2, -2, 1}, {0.5f, 1, 2}};
        st = step_of(t);
        double W = fmin(fmax(2.0 * U, 0.1 * SR), 4.0 * SR), len = fmin(W * 0.5, 2.5 * SR);
        float r = R[v][(int)(rnd(t) * 2.999f)];
        double off = floor(rnd(t) * 4.0) * W * 0.25;
        spawn(t, W - off + 64, len, r, r, 0.62f, rndb(t) * 0.6f);
        break;
    }
    case FX_SEQ: {
        static const float P[4][8] = {{0, 0, 12, 0, 0, 12, 7, 0}, {0, -12, 0, 12, 0, -12, 12, 7}, {0}, {0, 12, 7, 0, 0, 12, 7, 0}};
        static const float RS[4] = {-12, 0, 7, 12};
        st = step_of(t);
        int k = t->step & 7;
        if (k == 0) t->anchor = t->now - (long long)(8 * st);
        int idx = v == 0 ? k : v == 1 ? (k * 5) & 7 : v == 2 ? (int)(rnd(t) * 7.999f) : 7 - k;
        float s = v == 2 ? RS[(int)(rnd(t) * 3.999f)] : P[v][k];
        double r = semi(s) * (v == 3 ? -1.0 : 1.0);
        double seg = (double)(t->now - t->anchor) - idx * st;
        spawn(t, seg, st * 0.98, r, r, 0.75f, (k & 1) ? 0.45f : -0.45f);
        break;
    }
    case FX_GLIDE: {
        st = U * (2.0 - 1.5 * a);
        double len = fmin(fmax(1.5 * U, 0.15 * SR), 4.0 * SR);
        static const float G[3] = {0.5f, 1.0f, 2.0f};
        float r0 = 1, r1 = 2;
        if (v == 1) r1 = 0.5f;
        else if (v == 2) { if (t->step & 1) { r0 = 2; r1 = 0.5f; } else { r0 = 0.5f; r1 = 2; } }
        else if (v == 3) { r0 = G[(int)(rnd(t) * 2.999f)]; r1 = G[(int)(rnd(t) * 2.999f)]; }
        spawn(t, 2.0 * U, len, r0, r1, 0.62f, (t->step & 1) ? 0.5f : -0.5f);
        break;
    }
    case FX_HAZE: {
        st = SR / (3.0f + 37.0f * a) * (0.5f + rnd(t));
        double len = fmin(fmax(U * 0.5, 0.03 * SR), 0.8 * SR) * (0.7 + 0.6 * rnd(t));
        double r = semi(rndb(t) * 0.25f);
        if (v == 1 && rnd(t) < 0.35f) r *= 0.5;
        if (v == 2 && rnd(t) < 0.35f) r *= 2.0;
        if (v == 3) r = -r;
        spawn(t, len + rnd(t) * 1.5 * SR, len, r, r, 0.42f - 0.18f * a, rndb(t) * 0.9f);
        break;
    }
    case FX_TUNNEL: {
        static const float R[4][2] = {{1, 0.5f}, {1, 1}, {1, 1.5f}, {1, 2}};
        st = SR * (0.55f - 0.4f * a) * (0.8f + 0.4f * rnd(t));
        double base = fmin(0.3 * SR + U, 3.0 * SR) + rndb(t) * 0.1 * SR;
        float r = R[v][rnd(t) < 0.5f];
        spawn(t, base, 1.6 * SR, r, r, 0.42f, rndb(t));
        break;
    }
    case FX_BLOCKS: {
        st = U * 0.5;
        if (t->blk_left <= 0 && rnd(t) < 0.25f + 0.7f * a) {
            t->blk_len = st; t->blk_pos = (double)t->now - st; t->blk_left = 2 + (int)(rnd(t) * 2.999f); t->blk_n = 0;
        }
        if (t->blk_left > 0) {
            double r = 1.0, seg = (double)t->now - t->blk_pos, len = t->blk_len;
            if (v == 1 && (t->blk_n & 1)) r = -1.0;
            if (v == 2 && t->blk_n > 0) r = 0.5;
            if (v == 3) { r = rnd(t) < 0.5f ? 2.0 : -1.0; len = t->blk_len * 0.5; seg += floor(rnd(t) * 2.0) * t->blk_len * 0.5; }
            spawn(t, seg, len, r, r, 0.85f, rndb(t) * 0.4f);
            t->blk_left--; t->blk_n++;
        } else spawn(t, 128, st, 1, 1, 0.85f, 0);   /* between blocks: the playing itself */
        break;
    }
    case FX_INTERRUPT: {
        st = U * 0.5;
        if (rnd(t) < 0.2f + 0.6f * a) {
            t->itarget = 0.0f;
            if (v == 0) spawn(t, st, st, 1, 1, 0.85f, 0);                        /* repeat the last step */
            else if (v == 2) spawn(t, 128, st, 1.0, 0.15, 0.9f, 0);              /* tape stop */
            else if (v == 3) spawn(t, st, st, -1, -1, 0.85f, 0);                 /* the last step backwards */
        } else t->itarget = 1.0f;
        break;
    }
    case FX_ARP: {
        static const float P[4][6] = {{0, 7, 12, 19, 0, 7}, {19, 12, 7, 0, 19, 12}, {0, 7, 12, 19, 12, 7}, {0}};
        static const float RS[5] = {0, 7, 12, 19, 24};
        static const int N[4] = {4, 4, 6, 1};
        st = step_of(t) * 0.5;
        float s = v == 3 ? RS[(int)(rnd(t) * 4.999f)] : P[v][t->step % N[v]];
        double r = semi(s);
        spawn(t, U, st * 0.95, r, r, 0.68f, (t->step & 1) ? 0.5f : -0.5f);
        break;
    }
    default: st = U; break;   /* PATTERN, WARP and STRUM run continuously */
    }
    if (st < 64) st = 64;
    t->next_ev += (long long)st;
    t->step++;
}

/* ------------------------------------------------------------------ continuous parts */
/* a reversing read: two heads sweep back through `chunk` behind delay d, crossfaded */
static inline float rev_read(terra_t *t, int ch, double d, double chunk) {
    float p1 = t->ph_rev, p2 = wrap1(p1 + 0.5f);
    float g1 = 0.5f - 0.5f * fsin(p1 + 0.25f), g2 = 1.0f - g1;
    return g1 * dread(t, ch, d + 2.0 * p1 * chunk) + g2 * dread(t, ch, d + 2.0 * p2 * chunk);
}
static const float PAT[4][4] = {{1, 2, 3, 4}, {0.75f, 1.5f, 2.25f, 3}, {0.6667f, 1.3333f, 2, 2.6667f}, {0.5f, 1.5f, 2, 3.5f}};

/* ------------------------------------------------------------------ reverb (SPACE) */
static const int RLEN[NLINES] = {1601, 1867, 2053, 2297, 2539, 2803, 3109, 3413};
static const int APL[4] = {241, 593, 337, 719};
static inline float allpass(terra_t *t, int i, float x, float g) {
    int r = (t->apw[i] - APL[i]) & 1023;
    float d = t->ap[i][r], y = d - g * x;
    t->ap[i][t->apw[i]] = x + g * y;
    t->apw[i] = (t->apw[i] + 1) & 1023;
    return y;
}

/* ------------------------------------------------------------------ public */
int terra_init(terra_t *t) {
    memset(t, 0, sizeof *t);
    t->loop = calloc((size_t)LOOP_MAX * 2, sizeof(int16_t));
    if (!t->loop) return -1;
    t->seed = 0x2545F491u;
    t->act = 0.5f; t->rep = 0.3f; t->shape = 0.5f; t->time = 0.6f; t->filt = 0.5f; t->space = 0.3f; t->mix = 0.5f; t->loop_lvl = 0.8f;
    t->bpm = 100.0f;
    t->sm_mix = t->mix; t->sm_filt = t->filt; t->sm_space = t->space; t->sm_rep = t->rep;
    t->igain = t->itarget = 1.0f;
    t->unit = terra_unit(t->time, t->bpm);
    return 0;
}
void terra_free(terra_t *t) { free(t->loop); t->loop = NULL; }
void terra_reset(terra_t *t) {
    memset(t->cap, 0, sizeof t->cap); memset(t->v, 0, sizeof t->v);
    memset(t->rl, 0, sizeof t->rl); memset(t->ap, 0, sizeof t->ap); memset(t->fl, 0, sizeof t->fl); memset(t->ps, 0, sizeof t->ps);
    memset(t->rdamp, 0, sizeof t->rdamp); t->fbl = t->fbr = 0; t->tlp[0] = t->tlp[1] = 0;
    t->blk_left = 0; t->strum_left = 0; t->igain = t->itarget = 1.0f;
    t->next_ev = t->now;
}
void terra_set_fx(terra_t *t, int fx, int var) {
    fx = fx < 0 ? 0 : fx >= FX_COUNT ? FX_COUNT - 1 : fx;
    var = var < 0 ? 0 : var > 3 ? 3 : var;
    if (fx != t->fx || var != t->var) {
        t->fx = fx; t->var = var;
        for (int i = 0; i < NV; i++) if (t->v[i].on && t->v[i].len - t->v[i].age > 2205.0f) { t->v[i].len = t->v[i].age + 2205.0f; }   /* old voices fade out over 50 ms */
        t->blk_left = 0; t->strum_left = 0; t->itarget = 1.0f; t->step = 0;
        t->next_ev = t->now;
        for (int i = 0; i < 5; i++) t->tap_d[i] = 0;
    }
}
float terra_tail(const terra_t *t) { return fabsf(t->fbl) + fabsf(t->fbr) + fabsf(t->rdamp[0]) + fabsf(t->rdamp[1]); }

void terra_process(terra_t *t, const float *inL, const float *inR, float *wl, float *wr, int n) {
    t->unit = terra_unit(t->time, t->bpm);
    double U = t->unit;
    /* smoothed controls */
    float sm0[4] = {t->sm_mix, t->sm_filt, t->sm_space, t->sm_rep};
    t->sm_mix += (t->mix - t->sm_mix) * 0.3f; t->sm_filt += (t->filt - t->sm_filt) * 0.3f;
    t->sm_space += (t->space - t->sm_space) * 0.3f; t->sm_rep += (t->rep - t->sm_rep) * 0.3f;
    (void)sm0;
    /* FILTER: low-pass below noon, high-pass above, flat around it */
    float f = t->sm_filt, fc, mode;
    if (f < 0.47f) { fc = 20000.0f * powf(2.0f, -(0.47f - f) / 0.47f * 6.0f); mode = 0; }
    else if (f > 0.53f) { fc = 20.0f * powf(2.0f, (f - 0.53f) / 0.47f * 7.3f); mode = 1; }
    else { fc = 1000.0f; mode = 2; }
    float g = tanf(PI_F * clampf(fc, 20.0f, 20000.0f) * ISR), k = 1.25f, a1 = 1.0f / (1.0f + g * (g + k)), a2 = g * a1, a3 = g * a2;
    /* SPACE */
    float sp = t->sm_space, rt = 1.2f + 10.0f * sp * sp, gk[NLINES];
    for (int i = 0; i < NLINES; i++) gk[i] = powf(10.0f, -3.0f * (float)RLEN[i] / (SR * rt));
    float send = sp > 0.002f ? 1.0f : 0.0f, rmix = sp * 0.9f;
    /* REPEATS: feedback into the capture, normalised per algorithm */
    float fbk = t->fx == FX_PATTERN ? 0.9f / (1.0f + 0.8f + 0.64f + 0.51f) : t->fx == FX_WARP ? 0.98f : 0.75f;
    float rep = t->sm_rep * 0.97f * fbk;
    /* HOLD */
    if (t->hold && t->hold_len == 0) t->hold_len = (long long)fmin(fmax(4.0 * U, 0.25 * SR), 8.0 * SR);
    float tone = 1.0f - expf(-2.0f * PI_F * 1500.0f * powf(2.0f, t->shape * 3.6f) * ISR);
    float lfo_inc = (0.2f + 3.0f * t->act) * ISR;
    double chunk = fmin(fmax(U, 2048.0), CAP * 0.2);
    for (int j = 0; j < n; j++) {
        float xl = inL[j], xr = inR[j];
        /* clocked algorithms */
        while (t->now >= t->next_ev) event(t);
        /* STRUM: onsets in the playing start a strum of pitched grains */
        if (t->fx == FX_STRUM) {
            static const float C[4][4] = {{0, 4, 7, 12}, {0, 3, 7, 12}, {0, 7, 12, 19}, {0, 5, 7, 12}};
            float pk = fmaxf(fabsf(xl), fabsf(xr));
            t->env_f += (pk - t->env_f) * (pk > t->env_f ? 0.02f : 0.0008f);
            t->env_s += (pk - t->env_s) * (pk > t->env_s ? 0.0015f : 0.00008f);
            if (t->env_f > 0.012f && t->env_f > 1.7f * t->env_s && t->now - t->last_onset > (long long)(0.09f * SR)) {
                t->last_onset = t->now; t->strum_left = 4; t->strum_next = t->now; t->strum_pos = (double)t->now; t->strum_i = 0;
            }
            if (t->strum_left > 0 && t->now >= t->strum_next) {
                double r = semi(C[t->var][t->strum_i]);
                double len = fmin(fmax(U, 0.12 * SR), 2.0 * SR);
                spawn(t, (double)t->now - t->strum_pos + 256.0, len, r, r, 0.55f, -0.6f + 0.4f * t->strum_i);
                t->strum_i++; t->strum_left--;
                t->strum_next += (long long)((0.012f + 0.11f * (1.0f - t->act)) * SR);
            }
        }
        float ol, orr;
        voices(t, &ol, &orr);
        float fbl_extra = 0, fbr_extra = 0;
        if (t->fx == FX_INTERRUPT) {
            t->igain += (t->itarget - t->igain) * 0.01f;
            ol += xl * t->igain; orr += xr * t->igain;
        } else if (t->fx == FX_PATTERN) {
            int nt = 2 + (int)(t->act * 2.999f);
            float gl = 1.0f, sl = 0, sr = 0;
            for (int i = 0; i < nt; i++) {
                double target = fmin(fmax(PAT[t->var][i] * U, 64.0), CAP - 20000.0);
                if (t->tap_d[i] <= 0) t->tap_d[i] = target;
                t->tap_d[i] += (target - t->tap_d[i]) * 0.0002;
                float a = t->rev ? rev_read(t, 0, t->tap_d[i], chunk * 0.5) : dread(t, 0, t->tap_d[i]);
                float b = t->rev ? rev_read(t, 1, t->tap_d[i], chunk * 0.5) : dread(t, 1, t->tap_d[i]);
                float pl = (i & 1) ? 0.35f : 1.0f, pr = (i & 1) ? 1.0f : 0.35f;
                sl += gl * (a * pl + b * (1 - pl) * 0.5f); sr += gl * (b * pr + a * (1 - pr) * 0.5f);
                gl *= 0.8f;
            }
            t->tlp[0] += (sl - t->tlp[0]) * tone; t->tlp[1] += (sr - t->tlp[1]) * tone;
            ol += t->tlp[0]; orr += t->tlp[1];
        } else if (t->fx == FX_WARP) {
            if (t->tap_d[0] <= 0) t->tap_d[0] = U;
            t->tap_d[0] += (U - t->tap_d[0]) * 0.0002;
            t->ph_lfo = wrap1(t->ph_lfo + lfo_inc);
            double d = t->tap_d[0];
            float a, b;
            if (t->var == 3 || t->rev) { a = rev_read(t, 0, d, chunk * 0.5); b = rev_read(t, 1, d, chunk * 0.5); }
            else {
                if (t->var == 0) d *= 1.0 + (0.002 + 0.02 * t->shape) * fsin(t->ph_lfo);
                a = dread(t, 0, d); b = dread(t, 1, d);
            }
            ol += a; orr += b;
            if (t->var == 1 || t->var == 2) {   /* the repeats climb / fall an octave each time round */
                t->ps[0][t->psw] = a; t->ps[1][t->psw] = b;
                float ratio = t->var == 1 ? 2.0f : 0.5f, W = 2048.0f;
                t->ps_ph = wrap1(t->ps_ph + (1.0f - ratio) / W);
                float p2 = wrap1(t->ps_ph + 0.5f), g1 = 0.5f - 0.5f * fsin(t->ps_ph + 0.25f), g2 = 1.0f - g1;
                for (int c = 0; c < 2; c++) {
                    float s1, s2;
                    { double pos = t->psw - 4.0 - t->ps_ph * W; double fl = floor(pos); int i = (int)fl; float fr = (float)(pos - fl); s1 = t->ps[c][i & 4095] + (t->ps[c][(i + 1) & 4095] - t->ps[c][i & 4095]) * fr; }
                    { double pos = t->psw - 4.0 - p2 * W; double fl = floor(pos); int i = (int)fl; float fr = (float)(pos - fl); s2 = t->ps[c][i & 4095] + (t->ps[c][(i + 1) & 4095] - t->ps[c][i & 4095]) * fr; }
                    float sh = g1 * s1 + g2 * s2, mx = 0.35f + 0.65f * t->act;
                    if (c) fbr_extra = (sh - b) * mx; else fbl_extra = (sh - a) * mx;
                }
                t->psw = (t->psw + 1) & 4095;
            }
        }
        if (t->fx == FX_PATTERN || t->fx == FX_WARP || t->rev) t->ph_rev = wrap1(t->ph_rev + (float)(1.0 / (chunk * 0.5)));
        /* FILTER */
        float y[2] = {ol, orr};
        if (mode < 2) for (int c = 0; c < 2; c++) {
            float *s = t->fl[c], v3 = y[c] - s[1], v1 = a1 * s[0] + a2 * v3, v2 = s[1] + a2 * s[0] + a3 * v3;
            s[0] = 2.0f * v1 - s[0]; s[1] = 2.0f * v2 - s[1];
            y[c] = mode == 0 ? v2 : y[c] - k * v1 - v2;
        }
        t->fbl = y[0] + fbl_extra; t->fbr = y[1] + fbr_extra;
        /* SPACE */
        if (send > 0 || t->rdamp[0] != 0.0f) {
            t->rph[0] = wrap1(t->rph[0] + 0.29f * ISR); t->rph[1] = wrap1(t->rph[1] + 0.41f * ISR);
            float il = allpass(t, 0, allpass(t, 1, y[0] + 0.2f * xl, 0.62f), 0.62f) * send;
            float ir = allpass(t, 2, allpass(t, 3, y[1] + 0.2f * xr, 0.62f), 0.62f) * send;
            float yy[NLINES], sum = 0;
            for (int i = 0; i < NLINES; i++) {
                float md = fsin(t->rph[i & 1] + 0.13f * (float)i);
                float pos = (float)t->rw - (float)RLEN[i] + 6.0f * (1.0f + md);
                int ip = (int)floorf(pos); float fr = pos - (float)ip;
                float vv = t->rl[i][ip & 4095] + (t->rl[i][(ip + 1) & 4095] - t->rl[i][ip & 4095]) * fr;
                t->rdamp[i] += (vv - t->rdamp[i]) * 0.42f;
                yy[i] = t->rdamp[i] * gk[i]; sum += yy[i];
            }
            sum *= 0.25f;
            for (int i = 0; i < NLINES; i++) t->rl[i][t->rw] = yy[i] - sum + ((i & 1) ? ir : il) * 0.3f;
            t->rw = (t->rw + 1) & 4095;
            y[0] += rmix * (yy[0] - yy[2] + yy[4] - yy[6]);
            y[1] += rmix * (yy[1] - yy[3] + yy[5] - yy[7]);
            if (fabsf(t->rdamp[0]) < 1e-9f && send == 0) t->rdamp[0] = 0;
        }
        wl[j] = y[0]; wr[j] = y[1];
        /* capture: the input plus REPEATS -- or, held, the buffer itself one loop back */
        float cl = sat(xl + rep * t->fbl), cr = sat(xr + rep * t->fbr);
        float hx = t->hold_x;
        if (t->hold || hx > 0.0f) {
            long long hp = t->now - t->hold_len;
            float ol2 = t->cap[0][hp & CMASK], or2 = t->cap[1][hp & CMASK];
            cl = cl + (ol2 - cl) * hx; cr = cr + (or2 - cr) * hx;
            t->hold_x = clampf(hx + (t->hold ? 1.0f : -1.0f) / 441.0f, 0, 1);
            if (!t->hold && t->hold_x <= 0.0f) t->hold_len = 0;
        }
        t->cap[0][t->now & CMASK] = cl; t->cap[1][t->now & CMASK] = cr;
        t->now++;
    }
}

/* ------------------------------------------------------------------ phrase looper */
void terra_loop_cmd(terra_t *t, int cmd) {
    switch (cmd) {
    case 0:   /* REC / DUB */
        if (t->lp_state == LP_EMPTY) { t->lp_state = LP_REC; t->lp_pos = 0; t->lp_len = 0; }
        else if (t->lp_state == LP_REC) t->lp_pending = 1;
        else if (t->lp_state == LP_PLAY) t->lp_state = LP_DUB;
        else if (t->lp_state == LP_DUB) t->lp_state = LP_PLAY;
        else if (t->lp_state == LP_STOP) { t->lp_state = LP_DUB; t->lp_pos = t->lp_rev ? (double)t->lp_len - 1 : 0; }
        break;
    case 1:   /* PLAY / STOP */
        if (t->lp_state == LP_REC) t->lp_pending = 1;
        else if (t->lp_state == LP_PLAY || t->lp_state == LP_DUB) t->lp_state = LP_STOP;
        else if (t->lp_state == LP_STOP) { t->lp_state = LP_PLAY; t->lp_pos = t->lp_rev ? (double)t->lp_len - 1 : 0; }
        break;
    case 2:   /* CLEAR */
        t->lp_state = LP_EMPTY; t->lp_len = 0; t->lp_pos = 0; t->lp_pending = 0;
        break;
    }
}
static void finish_rec(terra_t *t) {
    long long L = (long long)t->lp_pos;
    if (L < 4410) { t->lp_state = LP_EMPTY; t->lp_len = 0; return; }   /* under 0.1 s: nothing kept */
    t->lp_len = L;
    int fade = 256;
    for (int i = 0; i < fade; i++) {   /* soft seam */
        float g = (float)i / fade;
        for (int c = 0; c < 2; c++) {
            t->loop[2 * i + c] = (int16_t)(t->loop[2 * i + c] * g);
            t->loop[2 * (L - 1 - i) + c] = (int16_t)(t->loop[2 * (L - 1 - i) + c] * g);
        }
    }
    t->lp_state = LP_PLAY; t->lp_pos = t->lp_rev ? (double)L - 1 : 0;
}
static inline int16_t s16(float x) { x *= 32767.0f; return x > 32767.0f ? 32767 : x < -32768.0f ? -32768 : (int16_t)lrintf(x); }
void terra_loop(terra_t *t, float *L, float *R, int n) {
    if (t->lp_pending) { t->lp_pending = 0; if (t->lp_state == LP_REC) finish_rec(t); }
    float want = (t->lp_state == LP_PLAY || t->lp_state == LP_DUB) ? 1.0f : 0.0f;
    double rate = (t->lp_half ? 0.5 : 1.0) * (t->lp_rev ? -1.0 : 1.0);
    for (int j = 0; j < n; j++) {
        if (t->lp_state == LP_REC) {
            long long p = (long long)t->lp_pos;
            t->loop[2 * p] = s16(L[j]); t->loop[2 * p + 1] = s16(R[j]);
            t->lp_pos += 1.0;
            if (t->lp_pos >= LOOP_MAX) finish_rec(t);
            continue;
        }
        t->lp_g += (want - t->lp_g) * 0.005f;
        if (t->lp_len <= 0 || (t->lp_g < 1e-4f && want == 0.0f)) continue;
        double p = t->lp_pos; long long i = (long long)floor(p); float fr = (float)(p - (double)i);
        long long i2 = i + 1 >= t->lp_len ? 0 : i + 1;
        float a = (t->loop[2 * i] + (t->loop[2 * i2] - t->loop[2 * i]) * fr) * (1.0f / 32768.0f);
        float b = (t->loop[2 * i + 1] + (t->loop[2 * i2 + 1] - t->loop[2 * i + 1]) * fr) * (1.0f / 32768.0f);
        if (t->lp_state == LP_DUB && rate == 1.0) {   /* overdub at normal speed, forwards */
            t->loop[2 * i] = s16(sat(a + L[j])); t->loop[2 * i + 1] = s16(sat(b + R[j]));
        }
        float lv = t->loop_lvl * t->lp_g;
        L[j] += a * lv; R[j] += b * lv;
        {   /* keeps moving while fading out too */
            t->lp_pos += rate;
            if (t->lp_pos >= (double)t->lp_len) t->lp_pos -= (double)t->lp_len;
            if (t->lp_pos < 0) t->lp_pos += (double)t->lp_len;
        }
    }
}

/* Z-Stomp 4.0: in a pedal's (zeroed) arena, without the phrase looper */
void terra_init_nz(terra_t *t) {
    t->loop = NULL;
    t->seed = 0x2545F491u;
    t->act = 0.5f; t->rep = 0.3f; t->shape = 0.5f; t->time = 0.6f; t->filt = 0.5f; t->space = 0.3f; t->mix = 0.5f; t->loop_lvl = 0.0f;
    t->bpm = 100.0f;
    t->sm_mix = t->mix; t->sm_filt = t->filt; t->sm_space = t->space; t->sm_rep = t->rep;
    t->igain = t->itarget = 1.0f;
    t->unit = terra_unit(t->time, t->bpm);
}
