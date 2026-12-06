/* sfx.h -- Z-Synth's master effects: stereo chorus, tempo-synced ping-pong delay, an 8-line feedback-delay-network
 * reverb. The cart sets the balance; the SPACE knob scales the delay and reverb sends. Written for Z-Synth. */
#pragma once
#include "common.h"
#include <stdlib.h>

struct DLine {
    float *b = 0; int n = 0, w = 0;
    void init(int len) { free(b); n = len; b = (float *)calloc(len, sizeof(float)); w = 0; }
    ~DLine() { free(b); }
    inline void put(float x) { b[w] = x; if (++w >= n) w = 0; }
    inline float tap(float d) const {          /* fractional delay, d >= 1 */
        float r = (float)w - d; while (r < 0) r += n;
        int i = (int)r; float f = r - i;
        if (i >= n) i -= n;                    /* w - d a hair below 0 rounds up to n after the wrap */
        int j = i + 1; if (j >= n) j = 0;
        return b[i] + (b[j] - b[i]) * f;
    }
    inline float tapi(int d) const { int r = w - d; while (r < 0) r += n; return b[r]; }
    void clear() { if (b) memset(b, 0, sizeof(float) * n); }
};

struct Chorus {
    DLine l, r; float ph = 0;
    void init() { l.init(2048); r.init(2048); }
    void run(float *L, float *R, int n, float mix, float rate, float depth) {
        if (mix <= 0.001f) return;
        for (int i = 0; i < n; i++) {
            ph += rate / SR; if (ph >= 1) ph -= 1;
            float m1 = sinf(2 * (float)M_PI * ph), m2 = sinf(2 * (float)M_PI * (ph + 0.25f));
            l.put(L[i]); r.put(R[i]);
            float dl = 300 + (1 + m1) * depth * 260, dr = 300 + (1 + m2) * depth * 260;
            float wl = l.tap(dl), wr = r.tap(dr);
            L[i] = L[i] * (1 - mix * 0.5f) + wr * mix * 0.8f;
            R[i] = R[i] * (1 - mix * 0.5f) + wl * mix * 0.8f;
        }
    }
};

struct Delay {
    DLine l, r; OnePole dl, dr; float cur = 22050;
    void init() { l.init(88200 + 64); r.init(88200 + 64); }
    void run(float *L, float *R, int n, float mix, float fb, float secs) {
        if (mix <= 0.001f) return;
        float target = clampf(secs * SR, 64, 88200);
        dl.lp(5200); dr.lp(5200);
        for (int i = 0; i < n; i++) {
            cur += (target - cur) * 0.0005f;
            float a = l.tap(cur), b = r.tap(cur);
            float in = (L[i] + R[i]) * 0.5f;
            l.put(in + dr.tick(b) * fb);        /* ping-pong: each side feeds the other */
            r.put(dl.tick(a) * fb);
            L[i] += a * mix; R[i] += b * mix;
        }
    }
};

struct Reverb {                     /* 8 delay lines, Householder feedback, damping, slight modulation */
    DLine d[8], pre; OnePole damp[8]; float ph = 0; OnePole hp;
    float lp_l = 0, lp_r = 0;
    void init() {
        static const int len[8] = {1557, 1617, 1491, 1422, 1277, 1356, 1188, 1116};
        for (int i = 0; i < 8; i++) d[i].init(len[i] * 3 + 600);
        pre.init(4096);
    }
    void run(float *L, float *R, int n, float mix, float size) {
        if (mix <= 0.001f) return;
        static const float base[8] = {1557, 1617, 1491, 1422, 1277, 1356, 1188, 1116};
        float sc = 0.6f + size * 2.2f, fb = 0.72f + size * 0.25f;
        for (int k = 0; k < 8; k++) damp[k].lp(9000 - size * 4500);
        for (int i = 0; i < n; i++) {
            ph += 0.6f / SR; if (ph >= 1) ph -= 1;
            float md = sinf(2 * (float)M_PI * ph) * 6.0f;
            pre.put((L[i] + R[i]) * 0.5f);
            float in = pre.tapi(400);
            float o[8], s = 0;
            for (int k = 0; k < 8; k++) { o[k] = d[k].tap(base[k] * sc + (k & 1 ? md : -md)); s += o[k]; }
            s *= 0.25f;    /* Householder: x - 2/N * sum */
            for (int k = 0; k < 8; k++) d[k].put(damp[k].tick(o[k] - s) * fb + in * 0.35f);
            float wl = o[0] + o[2] + o[4] + o[6], wr = o[1] + o[3] + o[5] + o[7];
            L[i] += wl * mix * 0.35f; R[i] += wr * mix * 0.35f;
        }
    }
};
