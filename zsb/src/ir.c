/* ir.c -- see ir.h. */
#include "ir.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <pthread.h>

#define B 128
#define NFFT 256
#define NB (NFFT / 2 + 1)

typedef struct { float re, im; } cpx;

typedef struct {
    float in_prev[B];      /* the previous input block (overlap-save) */
    float fifo_in[B], fifo_out[B], fifo_out2[B];
    int fill;              /* samples buffered when called with partial blocks */
    int head;              /* newest spectrum in the FDL */
    cpx *fdl;              /* [P][NB] */
} conv_t;

struct ir_kernel {
    char name[64];
    int taps, P;
    cpx *H;                /* [P][NB] */
    conv_t st[IR_SLOTS];
};

/* 4.0 optimisation: the 256-point transforms of real signals run as 128-point complex ones (the even samples in the
 * real part, the odd in the imaginary) plus a split -- half the work of a 256-point complex FFT */
#define M (NFFT / 2)
static cpx twf[M / 2], twi[M / 2];   /* 128-point twiddles, forward and inverse */
static cpx wk[M + 1];               /* e^-2pi i k / 256, for the split */
static uint8_t rev[M];
static pthread_once_t fft_once = PTHREAD_ONCE_INIT;   /* 4.1.5: once per process, safe with several instances loading at once */

static void fft_build(void) {
    for (int i = 0; i < M / 2; i++) { double a = -2.0 * M_PI * i / M; twf[i].re = (float)cos(a); twf[i].im = (float)sin(a); twi[i].re = twf[i].re; twi[i].im = -twf[i].im; }
    for (int k = 0; k <= M; k++) { double a = -2.0 * M_PI * k / NFFT; wk[k].re = (float)cos(a); wk[k].im = (float)sin(a); }
    int bits = 0; while ((1 << bits) < M) bits++;
    for (int i = 0; i < M; i++) { int r = 0; for (int b = 0; b < bits; b++) if (i & (1 << b)) r |= 1 << (bits - 1 - b); rev[i] = (uint8_t)r; }
}
static void fft_init(void) { pthread_once(&fft_once, fft_build); }

/* in-place 128-point complex FFT, unscaled; tw: twf (forward) or twi (inverse) */
static void fft128(cpx *x, const cpx *tw) {
    for (int i = 0; i < M; i++) if (i < rev[i]) { cpx t = x[i]; x[i] = x[rev[i]]; x[rev[i]] = t; }
    for (int i = 0; i < M; i += 2) {   /* the first stage: no twiddles */
        cpx a = x[i], b = x[i + 1];
        x[i].re = a.re + b.re; x[i].im = a.im + b.im; x[i + 1].re = a.re - b.re; x[i + 1].im = a.im - b.im;
    }
    for (int len = 4; len <= M; len <<= 1) {
        int step = M / len, h = len / 2;
        for (int i = 0; i < M; i += len)
            for (int j = 0; j < h; j++) {
                cpx w = tw[j * step];
                cpx a = x[i + j], b = x[i + j + h];
                cpx t = {b.re * w.re - b.im * w.im, b.re * w.im + b.im * w.re};
                x[i + j].re = a.re + t.re; x[i + j].im = a.im + t.im;
                x[i + j + h].re = a.re - t.re; x[i + j + h].im = a.im - t.im;
            }
    }
}

/* X[0..M] = the DFT of the 256 real samples x */
static void rfft(const float *x, cpx *X) {
    cpx z[M];
    for (int n = 0; n < M; n++) { z[n].re = x[2 * n]; z[n].im = x[2 * n + 1]; }
    fft128(z, twf);
    for (int k = 0; k <= M; k++) {
        cpx a = z[k & (M - 1)], b = z[(M - k) & (M - 1)];          /* Z[k], Z[M-k] */
        float er = 0.5f * (a.re + b.re), ei = 0.5f * (a.im - b.im);   /* E = (Z[k] + conj Z[M-k]) / 2 */
        float or_ = 0.5f * (a.im + b.im), oi = -0.5f * (a.re - b.re); /* O = (Z[k] - conj Z[M-k]) / 2i */
        cpx w = wk[k];
        X[k].re = er + w.re * or_ - w.im * oi;
        X[k].im = ei + w.re * oi + w.im * or_;
    }
}

/* the second half (samples 128..255) of the real inverse DFT of X[0..M], times M (unscaled) */
static void irfft_hi(const cpx *X, float *out) {
    cpx z[M];
    for (int k = 0; k < M; k++) {
        cpx a = X[k], b = X[M - k];
        float er = 0.5f * (a.re + b.re), ei = 0.5f * (a.im - b.im);    /* E = (X[k] + conj X[M-k]) / 2 */
        float dr = 0.5f * (a.re - b.re), di = 0.5f * (a.im + b.im);    /* (X[k] - conj X[M-k]) / 2 */
        cpx w = wk[k];                                                 /* O = that / W^k = that * conj W^k */
        float or_ = dr * w.re + di * w.im, oi = di * w.re - dr * w.im;
        z[k].re = er - oi; z[k].im = ei + or_;                         /* Z = E + i O */
    }
    fft128(z, twi);
    for (int n = 0; n < M / 2; n++) { out[2 * n] = z[M / 2 + n].re; out[2 * n + 1] = z[M / 2 + n].im; }
}

static uint32_t rd32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static uint16_t rd16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }

static int fail(char *e, int l, const char *m) { if (e) snprintf(e, l, "%s", m); return 0; }

/* -> one channel's float samples at the file's rate (4.0: channel picks; zrv gets a ZRV1 chunk's numbers or stays) */
static float *load_wav_ch(const char *path, int chan, int maxsec, int *count, int *rate, float *zrv, char *err, int el);
static float *load_wav(const char *path, int *count, int *rate, char *err, int el) { return load_wav_ch(path, 0, 2, count, rate, NULL, err, el); }
static float *load_wav_ch(const char *path, int chan, int maxsec, int *count, int *rate, float *zrv, char *err, int el) {
    FILE *f = fopen(path, "rb");
    if (!f) { fail(err, el, "cannot read file"); return NULL; }
    fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
    if (sz < 44 || sz > (16 << 20)) { fclose(f); fail(err, el, "not a usable WAV"); return NULL; }
    uint8_t *b = malloc(sz);
    if (!b || fread(b, 1, sz, f) != (size_t)sz) { fclose(f); free(b); fail(err, el, "read error"); return NULL; }
    fclose(f);
    if (memcmp(b, "RIFF", 4) || memcmp(b + 8, "WAVE", 4)) { free(b); fail(err, el, "not a RIFF/WAVE file"); return NULL; }
    int fmt = 0, ch = 0, bits = 0, sr = 0;
    const uint8_t *data = NULL; uint32_t dlen = 0;
    long p = 12;
    while (p + 8 <= sz) {
        uint32_t cl = rd32(b + p + 4);
        if (!memcmp(b + p, "fmt ", 4) && cl >= 16 && p + 8 + 16 <= sz) {
            fmt = rd16(b + p + 8); ch = rd16(b + p + 10); sr = (int)rd32(b + p + 12); bits = rd16(b + p + 22);
            if (fmt == 0xFFFE && cl >= 26) fmt = rd16(b + p + 32);   /* WAVE_FORMAT_EXTENSIBLE sub-format */
        } else if (!memcmp(b + p, "ZRV1", 4) && cl >= 12 && zrv && p + 8 + 12 <= sz) {   /* our own reverb IRs: rt60, tail, brightness */
            for (int i = 0; i < 3; i++) { uint32_t u = rd32(b + p + 8 + 4 * i); memcpy(&zrv[i], &u, 4); }
        } else if (!memcmp(b + p, "data", 4)) {
            data = b + p + 8;
            dlen = cl;
            if ((long)(p + 8 + dlen) > sz) dlen = (uint32_t)(sz - p - 8);
        }
        p += 8 + cl + (cl & 1);
    }
    int bps = bits / 8;
    if (!data || ch < 1 || sr < 8000 || (fmt == 1 && bps != 2 && bps != 3 && bps != 4) || (fmt == 3 && bps != 4) || (fmt != 1 && fmt != 3)) {
        free(b); fail(err, el, "unsupported WAV format (16/24/32-bit PCM or 32-bit float)"); return NULL;
    }
    int n = (int)(dlen / (bps * ch));
    if (n > 48000 * maxsec) n = 48000 * maxsec;   /* 2 s is plenty for a cab IR */
    if (chan >= ch) chan = ch - 1;
    float *o = malloc(sizeof(float) * (n + 1));
    if (!o) { free(b); fail(err, el, "out of memory"); return NULL; }
    for (int i = 0; i < n; i++) {
        const uint8_t *s = data + ((size_t)i * ch + chan) * bps;   /* the channel asked for */
        float v;
        if (fmt == 3) { uint32_t u = rd32(s); memcpy(&v, &u, 4); }
        else if (bps == 2) v = (int16_t)rd16(s) / 32768.0f;
        else if (bps == 3) v = (float)((int32_t)((uint32_t)s[0] << 8 | (uint32_t)s[1] << 16 | (uint32_t)s[2] << 24) >> 8) / 8388608.0f;
        else v = (int32_t)rd32(s) / 2147483648.0f;
        o[i] = v;
    }
    free(b);
    *count = n; *rate = sr;
    return o;
}

ir_kernel_t *ir_load(const char *path, char *err, int el) {
    fft_init();
    if (err) err[0] = 0;
    int n = 0, sr = 0;
    float *raw = load_wav(path, &n, &sr, err, el);
    if (!raw) return NULL;
    /* resample to 44.1 kHz (linear; IRs are smooth enough at cab bandwidth) and cut to IR_MAX_TAPS */
    int taps = (int)((double)n * 44100.0 / sr);
    if (taps > IR_MAX_TAPS) taps = IR_MAX_TAPS;
    if (taps < 1) taps = 1;
    float *h = calloc(taps, sizeof(float));
    for (int i = 0; i < taps; i++) {
        double t = (double)i * sr / 44100.0;
        int k = (int)t; double fr = t - k;
        float a = k < n ? raw[k] : 0, c = k + 1 < n ? raw[k + 1] : 0;
        h[i] = (float)(a + (c - a) * fr);
    }
    free(raw);
    /* drop a silent tail: cut where what is left holds under -65 dB of the IR's energy (fewer partitions = less CPU) */
    {
        double tot = 0, acc = 0;
        for (int i = 0; i < taps; i++) tot += (double)h[i] * h[i];
        int keep = taps;
        for (int i = taps - 1; i >= 256; i--) { acc += (double)h[i] * h[i]; if (acc > tot * 3.2e-7) { keep = i + 1; break; } keep = i; }
        keep = (keep + 63) & ~63;
        if (keep < taps) taps = keep;
    }
    /* fade the last 64 taps so a cut IR doesn't click */
    for (int i = 0; i < 64 && i < taps; i++) h[taps - 1 - i] *= (float)i / 64.0f;
    /* normalise: peak of the magnitude response = 1 (computed on an 8192-point DFT grid, coarse but stable) */
    double peak = 1e-9;
    for (int f = 1; f < 512; f++) {   /* 4.1: the phasor turned by multiplication, not sin/cos per tap (loads ~30x faster) */
        double w = M_PI * f / 512.0 * (16000.0 / 22050.0), re = 0, im = 0, cr = 1, ci = 0, dr = cos(w), di = -sin(w);
        for (int i = 0; i < taps; i++) {
            re += h[i] * cr; im += h[i] * ci;
            double nr = cr * dr - ci * di; ci = cr * di + ci * dr; cr = nr;
            if ((i & 255) == 255) { double g = 1.0 / sqrt(cr * cr + ci * ci); cr *= g; ci *= g; }   /* keep it on the unit circle */
        }
        double mag = sqrt(re * re + im * im);
        if (mag > peak) peak = mag;
    }
    float g = (float)(1.0 / peak);
    for (int i = 0; i < taps; i++) h[i] *= g;

    ir_kernel_t *k = calloc(1, sizeof *k);
    if (!k) { free(h); fail(err, el, "out of memory"); return NULL; }
    k->taps = taps;
    k->P = (taps + B - 1) / B;
    k->H = calloc((size_t)k->P * NB, sizeof(cpx));
    int ok = k->H != NULL;
    for (int p = 0; ok && p < k->P; p++) {
        float x[NFFT];
        memset(x, 0, sizeof x);
        for (int i = 0; i < B; i++) { int t = p * B + i; x[i] = t < taps ? h[t] : 0; }
        rfft(x, k->H + (size_t)p * NB);
    }
    for (int s = 0; ok && s < IR_SLOTS; s++) {
        k->st[s].fdl = calloc((size_t)k->P * NB, sizeof(cpx));
        if (!k->st[s].fdl) ok = 0;
        else memset(k->st[s].fdl, 0, sizeof(cpx) * k->P * NB);   /* fault pages in off the audio thread */
    }
    free(h);
    if (!ok) { ir_free(k); fail(err, el, "out of memory"); return NULL; }
    const char *nm = strrchr(path, '/');
    snprintf(k->name, sizeof k->name, "%s", nm ? nm + 1 : path);
    char *dot = strrchr(k->name, '.');
    if (dot) *dot = 0;
    return k;
}

void ir_free(ir_kernel_t *k) {
    if (!k) return;
    for (int s = 0; s < IR_SLOTS; s++) free(k->st[s].fdl);
    free(k->H);
    free(k);
}
const char *ir_name(const ir_kernel_t *k) { return k ? k->name : ""; }
int ir_taps(const ir_kernel_t *k) { return k ? k->taps : 0; }

void ir_reset(ir_kernel_t *k, int s) {
    s = 0;   /* 4.0 rebuild: one state per kernel */
    if (!k) return;
    conv_t *c = &k->st[s];
    memset(c->in_prev, 0, sizeof c->in_prev);
    memset(c->fifo_in, 0, sizeof c->fifo_in);
    memset(c->fifo_out, 0, sizeof c->fifo_out);
    memset(c->fifo_out2, 0, sizeof c->fifo_out2);
    c->fill = 0; c->head = 0;
    if (c->fdl) memset(c->fdl, 0, sizeof(cpx) * k->P * NB);
}

/* the input block into the frequency-domain delay line */
static void fdl_push(conv_t *c, int P, const float *in) {
    float x[NFFT];
    memcpy(x, c->in_prev, sizeof(float) * B); memcpy(x + B, in, sizeof(float) * B);
    memcpy(c->in_prev, in, sizeof(float) * B);
    c->head = (c->head + P - 1) % P;
    rfft(x, c->fdl + (size_t)c->head * NB);
}
static void mac(const conv_t *c, const ir_kernel_t *k, cpx *y) {
    memset(y, 0, sizeof(cpx) * NB);
    for (int p = 0; p < k->P; p++) {
        int q = c->head + p; if (q >= k->P) q -= k->P;
        const cpx *X = c->fdl + (size_t)q * NB, *H = k->H + (size_t)p * NB;
        for (int b = 0; b < NB; b++) {
            y[b].re += X[b].re * H[b].re - X[b].im * H[b].im;
            y[b].im += X[b].re * H[b].im + X[b].im * H[b].re;
        }
    }
}
/* one full block: in[B] -> out[B] */
static void conv_block(ir_kernel_t *k, conv_t *c, const float *in, float *out) {
    cpx y[NB];
    fdl_push(c, k->P, in);
    mac(c, k, y);
    irfft_hi(y, out);
    for (int i = 0; i < B; i++) out[i] *= 1.0f / M;
}
/* 4.0 optimisation: one input, two kernels of the same length (a stereo reverb IR): one transform in, one delay line */
static void conv_block2(ir_kernel_t *kl, ir_kernel_t *kr, conv_t *c, const float *in, float *ol, float *or_) {
    cpx y[NB];
    fdl_push(c, kl->P, in);
    mac(c, kl, y); irfft_hi(y, ol);
    mac(c, kr, y); irfft_hi(y, or_);
    for (int i = 0; i < B; i++) { ol[i] *= 1.0f / M; or_[i] *= 1.0f / M; }
}

void ir_process(ir_kernel_t *k, int s, const float *in, float *out, int n) {
    s = 0;   /* 4.0 rebuild: a kernel belongs to one pedal */
    if (!k || !k->st[s].fdl) { if (out != in) memcpy(out, in, sizeof(float) * n); return; }
    conv_t *c = &k->st[s];
    if (n == B && c->fill == 0) { float tmp[B]; conv_block(k, c, in, tmp); memcpy(out, tmp, sizeof tmp); return; }
    /* partial blocks: buffer, one block of latency */
    for (int i = 0; i < n; i++) {
        c->fifo_in[c->fill] = in[i];
        float o = c->fifo_out[c->fill];
        if (++c->fill == B) { conv_block(k, c, c->fifo_in, c->fifo_out); c->fill = 0; }
        out[i] = o;
    }
}

void ir_process2(ir_kernel_t *kl, ir_kernel_t *kr, const float *in, float *outl, float *outr, int n) {
    if (!kl || !kr || kl->P != kr->P || !kl->st[0].fdl) {   /* not a matched pair: one at a time */
        ir_process(kl, 0, in, outl, n);
        if (kr && kr != kl) ir_process(kr, 0, in, outr, n); else memcpy(outr, outl, sizeof(float) * n);
        return;
    }
    conv_t *c = &kl->st[0];
    if (n == B && c->fill == 0) { float a[B], b[B]; conv_block2(kl, kr, c, in, a, b); memcpy(outl, a, sizeof a); memcpy(outr, b, sizeof b); return; }
    for (int i = 0; i < n; i++) {
        c->fifo_in[c->fill] = in[i];
        float o = c->fifo_out[c->fill], o2 = c->fifo_out2[c->fill];
        if (++c->fill == B) { conv_block2(kl, kr, c, c->fifo_in, c->fifo_out, c->fifo_out2); c->fill = 0; }
        outl[i] = o; outr[i] = o2;
    }
}

/* 4.0: a reverb impulse response, one channel. The convolution runs the first max_taps; the rest of the room is the
 * reverb's own tail, matched to the numbers this hands back (RT60 from the Schroeder decay, the level where the
 * convolution stops, how bright the tail is). Scaled to unit energy, so a 100 % wet reverb is about as loud as dry. */
ir_kernel_t *ir_load_rev(const char *path, int chan, int max_taps, float *info, char *err, int el) {
    fft_init();
    if (err) err[0] = 0;
    int n = 0, sr = 0;
    float zrv[3] = {0, 0, 0};
    float *raw = load_wav_ch(path, chan, 6, &n, &sr, zrv, err, el);
    if (!raw) return NULL;
    int full = (int)((double)n * 44100.0 / sr);
    if (full < 1) full = 1;
    float *h = calloc(full, sizeof(float));
    if (!h) { free(raw); fail(err, el, "out of memory"); return NULL; }
    for (int i = 0; i < full; i++) {
        double t = (double)i * sr / 44100.0;
        int k = (int)t; double fr = t - k;
        float a = k < n ? raw[k] : 0, c = k + 1 < n ? raw[k + 1] : 0;
        h[i] = (float)(a + (c - a) * fr);
    }
    free(raw);
    double tot = 0;
    for (int i = 0; i < full; i++) tot += (double)h[i] * h[i];
    if (tot < 1e-12) { free(h); fail(err, el, "silent IR"); return NULL; }
    float g = (float)(1.0 / sqrt(tot));
    for (int i = 0; i < full; i++) h[i] *= g;
    int taps = full < max_taps ? full : max_taps;
    float rt = zrv[0], tail = zrv[1], bright = zrv[2];
    if (rt <= 0.0f) {   /* Schroeder: the backward-integrated energy, its slope between -5 and -25 dB (or what there is) */
        double acc = 0; int t5 = -1, t25 = -1; float lo_db = -25.0f;
        double *edc = malloc(sizeof(double) * full);
        if (edc) {
            for (int i = full - 1; i >= 0; i--) { acc += (double)h[i] * h[i]; edc[i] = acc; }
            double e0 = edc[0];
            double floor_db = 10.0 * log10(edc[full > 64 ? full - 64 : 0] / e0 + 1e-30);
            if (floor_db > -25.0) lo_db = (float)(floor_db + 3.0 > -10.0 ? -10.0 : floor_db + 3.0);
            for (int i = 0; i < full; i++) {
                double db = 10.0 * log10(edc[i] / e0 + 1e-30);
                if (t5 < 0 && db <= -5.0) t5 = i;
                if (t25 < 0 && db <= lo_db) { t25 = i; break; }
            }
            free(edc);
        }
        rt = (t5 >= 0 && t25 > t5) ? (float)(t25 - t5) / 44100.0f * 60.0f / (-5.0f - lo_db) : 1.0f;
    }
    if (tail <= 0.0f) {   /* rms of the 10 ms where the convolution stops */
        int a = taps - 441 < 0 ? 0 : taps - 441; double e = 0, d = 0;
        for (int i = a; i < taps; i++) { e += (double)h[i] * h[i]; if (i > a) { double q = h[i] - h[i - 1]; d += q * q; } }
        tail = (float)sqrt(e / (taps - a + 1));
        bright = e > 0 ? (float)(d / (2.0 * e)) : 0.5f;
    }
    if (rt < 0.1f) rt = 0.1f;
    if (rt > 30.0f) rt = 30.0f;
    if (info) { info[0] = rt; info[1] = taps < full ? tail : 0.0f; info[2] = bright; }
    for (int i = 0; i < 1764 && i < taps && taps == max_taps; i++) h[taps - 1 - i] *= (float)i / 1764.0f;   /* the last 40 ms fade under the tail */
    ir_kernel_t *k = calloc(1, sizeof *k);
    if (!k) { free(h); fail(err, el, "out of memory"); return NULL; }
    k->taps = taps;
    k->P = (taps + B - 1) / B;
    k->H = calloc((size_t)k->P * NB, sizeof(cpx));
    int ok = k->H != NULL;
    for (int p = 0; ok && p < k->P; p++) {
        float x[NFFT];
        memset(x, 0, sizeof x);
        for (int i = 0; i < B; i++) { int t = p * B + i; x[i] = t < taps ? h[t] : 0; }
        rfft(x, k->H + (size_t)p * NB);
    }
    for (int s2 = 0; ok && s2 < IR_SLOTS; s2++) {
        k->st[s2].fdl = calloc((size_t)k->P * NB, sizeof(cpx));
        if (!k->st[s2].fdl) ok = 0;
    }
    free(h);
    if (!ok) { ir_free(k); fail(err, el, "out of memory"); return NULL; }
    const char *nm = strrchr(path, '/');
    snprintf(k->name, sizeof k->name, "%s", nm ? nm + 1 : path);
    char *dot = strrchr(k->name, '.');
    if (dot) *dot = 0;
    return k;
}
