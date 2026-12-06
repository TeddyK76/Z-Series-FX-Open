/* eng_chip.cc -- CHIP TUNES: the sound chips of 8-bit consoles and home computers, clean-room: 2A03-style pulses (four
 * duties) and 4-bit stepped triangle, LFSR noise (long and short loops), 4-bit wave RAM tables, SID-style saw/tri/
 * pulse with combined waves; 60 Hz frame macros (arpeggio, duty cycling, vibrato delay, pitch sweep), 16-step volume.
 * Written for Z-Synth. Tone: DUTY/TABLE/WIDTH (by wave), ARP, SWEEP, CRUSH. */
#include "poly.h"

enum { CH_WAVE = CX_E, CH_ARP, CH_TABLE, CH_NOISE, CH_STEP, CH_DUTYSEQ, CH_VIBDLY, CH_SWDIR, CH_DBL, CH_DBLDET, CH_W2, CH_ARPLOOP };
enum { W_PULSE = 0, W_TRI, W_NOISE, W_WAVE, W_SAW, W_STRI, W_COMB, W_PULSE2 };

static const int ARPS[10][4] = {{0, 0, 0, 0}, {0, 4, 7, 4}, {0, 3, 7, 3}, {0, 12, 0, 12}, {0, 7, 12, 7}, {0, 12, 24, 12},
                                {0, 5, 7, 5}, {0, 7, 0, 7}, {0, 4, 7, 11}, {0, 3, 7, 10}};
static int8_t WT[8][32];
static void wt_init() {
    static bool done = false; if (done) return; done = true;
    for (int t = 0; t < 8; t++) for (int i = 0; i < 32; i++) {
        float ph = i / 32.0f, v = 0;
        switch (t) {
        case 0: v = sinf(2 * M_PI * ph); break;                                                           /* sine */
        case 1: v = 1 - 2 * ph; break;                                                                    /* saw */
        case 2: v = sinf(2 * M_PI * ph) + 0.5f * sinf(6 * M_PI * ph) + 0.3f * sinf(10 * M_PI * ph); v *= 0.7f; break;   /* organ */
        case 3: v = ph < 0.25f ? 1 : -0.6f; break;                                                        /* 25% square */
        case 4: v = sinf(2 * M_PI * ph) * 0.6f + (1 - 2 * ph) * 0.4f; break;                               /* bass */
        case 5: v = sinf(4 * M_PI * ph + 2 * sinf(2 * M_PI * ph)) ; break;                                 /* fm bell */
        case 6: v = fabsf(sinf(2 * M_PI * ph)) * 2 - 1; break;                                              /* hollow */
        default: v = ph < 0.5f ? 4 * ph - 1 : 3 - 4 * ph; v = v > 0 ? sqrtf(v) : -sqrtf(-v); break;        /* round tri */
        }
        int q = (int)lroundf((clampf(v, -1, 1) * 0.5f + 0.5f) * 15.0f);
        WT[t][i] = (int8_t)q;
    }
}

struct ChipV { BlepOsc p, p2; float ph = 0, ph2 = 0; uint16_t lfsr = 1; float nacc = 0, nout = 1; float hold = 0, hcnt = 0;
               float frame = 0; int fidx = 0; float sweep = 0; float t = 0; };

class Chip : public PolyEngine {
public:
    ChipV cv[MAXV];
    int wave = 0, arp = 0, table = 0, noisemode = 0, dutyseq = 0, w2 = -1; bool step = true, arploop = true;
    float duty = 0.5f, arpk = 0, sweepk = 0, crush = 0, vibdly = 0, swdir = -1, dbl = 0, dbldet = 0;
    Chip() : PolyEngine(6) { wt_init(); }
    void cart_extra(const Cart *c) override {
        wave = (int)c->x[CH_WAVE]; arp = (int)c->x[CH_ARP]; table = (int)c->x[CH_TABLE]; noisemode = (int)c->x[CH_NOISE];
        step = c->x[CH_STEP] > 0.5f; dutyseq = (int)c->x[CH_DUTYSEQ]; vibdly = c->x[CH_VIBDLY]; swdir = c->x[CH_SWDIR] < 0 ? -1.0f : 1.0f;
        dbl = c->x[CH_DBL]; dbldet = c->x[CH_DBLDET]; w2 = c->x[CH_W2] > 0 ? (int)c->x[CH_W2] - 1 : -1; arploop = c->x[CH_ARPLOOP] < 0.5f;
    }
    void knobs_tone(const float *k) override { duty = k[0]; arpk = k[1]; sweepk = k[2]; crush = k[3]; glide_s = 0; }
    void v_start(int i, bool legato) override {
        ChipV &w = cv[i];
        if (legato) return;
        w.frame = 0; w.fidx = 0; w.t = 0; w.sweep = 1.0f; w.lfsr = 1; w.p.ph = 0; w.p2.ph = 0.25f; w.ph = 0; w.ph2 = 0;
    }
    static float quant_duty(float k) { return k < 0.25f ? 0.125f : k < 0.5f ? 0.25f : k < 0.75f ? 0.5f : 0.75f; }
    float osc(ChipV &w, int wv, float dt, float d, BlepOsc &o, float &ph) {
        switch (wv) {
        case W_PULSE: case W_PULSE2: {
            float t2 = o.ph + (1.0f - d); if (t2 >= 1) t2 -= 1;
            o.ph += dt; if (o.ph >= 1) o.ph -= 1;
            return (o.ph < d ? 1.0f : -1.0f) + polyblep(o.ph, dt) - polyblep(t2, dt);
        }
        case W_TRI: { ph += dt; if (ph >= 1) ph -= 1; int s = (int)(ph * 32); int q = s < 16 ? s : 31 - s; return q / 7.5f - 1.0f; }
        case W_NOISE: {
            /* the LFSR is clocked at a rate set by the note (the chip's noise "period") */
            w.nacc += dt * 16.0f;
            while (w.nacc >= 1.0f) {
                w.nacc -= 1.0f;
                int fb = ((w.lfsr ^ (w.lfsr >> (noisemode ? 6 : 1))) & 1);
                w.lfsr = (uint16_t)((w.lfsr >> 1) | (fb << 14));
                w.nout = (w.lfsr & 1) ? 1.0f : -1.0f;
            }
            return w.nout * 0.8f;
        }
        case W_WAVE: { ph += dt; if (ph >= 1) ph -= 1; int tb = (int)lroundf(d * 7) & 7; return WT[tb][(int)(ph * 32) & 31] / 7.5f - 1.0f; }
        case W_SAW: { o.ph += dt; if (o.ph >= 1) o.ph -= 1; float s = 2 * o.ph - 1 - polyblep(o.ph, dt); return floorf(s * 64) / 64; }
        case W_STRI: { ph += dt; if (ph >= 1) ph -= 1; float t = ph < 0.5f ? 4 * ph - 1 : 3 - 4 * ph; return floorf(t * 128) / 128; }
        default: { /* combined pulse & saw: the bitwise AND the chip makes, approximated */
            o.ph += dt; if (o.ph >= 1) o.ph -= 1;
            int sa = (int)(o.ph * 4095), pu = o.ph < d ? 4095 : 0; return ((sa & pu) / 2047.5f) - 1.0f;
        }
        }
    }
    void v_source(int i, float *L, float *, int n, float pitch) override {
        ChipV &w = cv[i];
        /* 60 Hz frame macros */
        w.t += n / SR;
        w.frame += n * 60.0f / SR;
        int frames_per_step = arpk < 0.02f ? 0 : 1 + (int)((1.0f - arpk) * 7.0f);
        int a = arp ? arp : (frames_per_step ? 3 : 0);
        int semi = 0;
        if (frames_per_step && a) {
            int idx = (int)(w.frame / frames_per_step);
            int len = (a == 3 || a == 7) ? 2 : 4;
            if (!arploop && idx >= len) idx = len - 1;
            semi = ARPS[a][idx % len];
        }
        float sw = sweepk * sweepk * 24.0f * swdir * (1.0f - expf(-w.t * 9.0f));
        float vib = 0;
        if (vibdly > 0 && w.t > vibdly) vib = 0.25f * sinf(w.t * 2 * M_PI * 6.0f);
        float p = pitch + semi + sw + vib;
        if (wave == W_NOISE) p = 36.0f + (p - 36.0f) * 0.75f;   /* the noise period table is coarser than notes */
        float dt = clampf(mtof(p) / SR, 0, 0.45f), dt2 = clampf(mtof(p + dbldet) / SR, 0, 0.45f);
        float d;
        if (wave == W_PULSE || wave == W_PULSE2) {
            d = quant_duty(duty);
            if (dutyseq == 1) { static const float S[3] = {0.125f, 0.25f, 0.5f}; int f = (int)w.frame; d = f < 3 ? S[f] : d; }
            if (dutyseq == 2) { int f = ((int)(w.frame / 2)) & 3; static const float S[4] = {0.125f, 0.25f, 0.5f, 0.25f}; d = S[f]; }
            if (v[i].tone_mod != 0) d = clampf(d + v[i].tone_mod * 0.3f, 0.06f, 0.94f);
        } else if (wave == W_WAVE) d = (table + duty * 7.99f) / 7.0f;
        else d = clampf(0.05f + duty * 0.9f + v[i].tone_mod * 0.3f, 0.03f, 0.97f);
        if (wave == W_WAVE) d = clampf(d, 0, 1);
        /* the 16-step volume (4-bit DAC) */
        float av = v[i].amp.v, q = 1.0f;
        if (step && av > 0.0005f) q = (ceilf(av * 15.0f) / 15.0f) / av;
        int bits = 16 - (int)(crush * 13.0f);
        float qs = (float)(1 << (bits - 1)), hrate = 1.0f - crush * 0.88f;
        int ww2 = w2 >= 0 ? w2 : wave;
        for (int j = 0; j < n; j++) {
            float s = osc(w, wave, dt, d, w.p, w.ph);
            if (dbl > 0) s += osc(w, ww2, dt2, ww2 == W_WAVE ? d : 0.5f, w.p2, w.ph2) * dbl;
            s *= q * 0.55f;
            if (crush > 0.01f) {
                w.hcnt += hrate;
                if (w.hcnt >= 1.0f) { w.hcnt -= 1.0f; w.hold = floorf(s * qs) / qs; }
                s = w.hold;
            }
            L[j] = s;
        }
    }
    const char *tone_name(int t) override {
        if (t == 0) return wave == W_WAVE ? "Table" : wave == W_NOISE ? "Width" : (wave == W_PULSE || wave == W_PULSE2) ? "Duty" : "Width";
        static const char *N[4] = {"", "Arp", "Sweep", "Crush"}; return N[t];
    }
    void tone_text(int t, float k, char *b, int n) override {
        if (t == 0) {
            if (wave == W_PULSE || wave == W_PULSE2) snprintf(b, n, "%.1f%%", quant_duty(k) * 100);
            else if (wave == W_WAVE) snprintf(b, n, "Wave %d", 1 + (int)lroundf(clampf((table + k * 7.99f) / 7.0f, 0, 1) * 7));
            else pct(b, n, k);
        } else if (t == 1) { if (k < 0.02f) snprintf(b, n, "Off"); else snprintf(b, n, "%.0fHz", 60.0f / (1 + (int)((1 - k) * 7))); }
        else if (t == 2) snprintf(b, n, "%+.1fst", k * k * 24.0f * swdir);
        else { if (k < 0.01f) snprintf(b, n, "Clean"); else snprintf(b, n, "%dbit", 16 - (int)(k * 13)); }
    }
};
Engine *make_chip() { return new Chip(); }
