/* eng_acid.cc -- ACID: Robin Schmidt's Open303 (MIT, vendor/open303) -- a 303-style bassline voice: blended saw/square,
 * the diode-ladder-like TeeBee filter, accent (velocity >= 100), slide (overlapping notes). Z-Synth adds a drive stage
 * (four kinds), a post tone filter, the LFO and the shared FX. Mono.
 * Tone: WAVE, ACCENT, SLIDE, DECAY (the filter envelope's). */
#include "common.h"
#include <climits>
#include "vendor/open303/rosic_Open303.h"
#include <stdio.h>

enum { AC_DTYPE = CX_E, AC_HPF, AC_FBHP, AC_MODE, AC_POST, AC_TUNE, AC_ACCDEC, AC_SQPH, AC_SUB };

class Acid : public Engine {
public:
    rosic::Open303 tb;
    const Cart *cart = 0;
    float K[NKNOB];
    int dtype = 0; float post = 8000, drive = 0, lfo_hz = 1, lfo_dep = 0, sub = 0;
    int lfodest = LD_FILT, lfoshape = 0; float cutoff = 500, oct = 0;
    LFO lfo; OnePole post1, post2; float subph = 0; int held = 0; float lastbend = 0; int curnote = -1;
    float subz = 0;
    Acid() { tb.setSampleRate(SR); memset(K, 0, sizeof K); }
    void set_cart(const Cart *c) override {
        all_off(true); cart = c;
        dtype = (int)c->x[AC_DTYPE];
        tb.setPreFilterHighpass(c->x[AC_HPF] > 0 ? c->x[AC_HPF] : 44.5);
        tb.setFeedbackHighpass(c->x[AC_FBHP] > 0 ? c->x[AC_FBHP] : 150);
        tb.filter.setMode(c->x[AC_MODE] > 0 ? (int)c->x[AC_MODE] : rosic::TeeBeeFilter::TB_303);
        post = c->x[AC_POST] > 0 ? c->x[AC_POST] : 12000; post1.lp(post); post2.lp(post * 1.3f);
        tb.setTuning(440.0 * exp2(c->x[AC_TUNE] / 1200.0));
        tb.setAccentDecay(c->x[AC_ACCDEC] > 0 ? c->x[AC_ACCDEC] : 200);
        if (c->x[AC_SQPH] != 0) tb.setSquarePhaseShift(c->x[AC_SQPH]);
        sub = c->x[AC_SUB];
        lfodest = (int)c->x[CX_LFODEST]; lfoshape = (int)c->x[CX_LFOSHAPE]; oct = c->x[CX_OCT];
        tb.setVolume(-6);
    }
    void set_knobs(const float *k) override {
        memcpy(K, k, sizeof K);
        tb.setWaveform(k[0]);
        tb.setAccent(k[1] * 100.0);
        tb.setSlideTime(5.0 + k[2] * k[2] * 400.0);
        tb.setDecay(80.0 + k[3] * k[3] * 2900.0);
        cutoff = 40.0f * powf(150.0f, k[4]);
        tb.setCutoff(cutoff);
        tb.setResonance(k[5] * 100.0);
        tb.setEnvMod(k[6] * 100.0);
        drive = k[7];
        tb.setNormalAttack(0.3 + k[8] * k[8] * 60.0);
        tb.setAmpDecay(30.0 + k[9] * k[9] * 3000.0);
        tb.setAmpSustain(k[10] <= 0.001f ? -60.0 : 20.0 * log10(k[10]));
        tb.setAmpRelease(1.0 + k[11] * k[11] * 800.0);
        lfo_hz = 0.05f * powf(400.0f, k[12]); lfo_dep = k[13];
    }
    void note_on(int note, float vel) override {
        int n = note + (int)(oct * 12);
        tb.noteOn(n, vel >= 100.0f / 127.0f ? 127 : (int)(vel * 99.0f) + 1, 0.0);
        held++; curnote = n;
    }
    void note_off(int note) override { tb.noteOn(note + (int)(oct * 12), 0, 0.0); if (held > 0) held--; }
    void all_off(bool hard) override { tb.allNotesOff(); held = 0; if (hard) { /* let the de-clicker finish */ } }
    int voices_active() override { return tb.ampEnv.endIsReached() ? 0 : 1; }
    void render(float *L, float *R, int n, const Mods &m) override {
        if (m.bend != lastbend) { tb.setPitchBend(m.bend); lastbend = m.bend; }
        for (int off = 0; off < n; off += CR) {
            int len = n - off < CR ? n - off : CR;
            float lv = lfo.step(lfo_hz, lfoshape, (float)len);
            float fm = 0;
            if (lfodest == LD_FILT) fm = lv * lfo_dep * 2.0f;
            fm += lv * m.wheel * 1.5f;
            if (lfodest == LD_FILT || m.wheel > 0) tb.setCutoff(clampf(cutoff * exp2f(fm), 20, 18000));
            if (lfodest == LD_TONE) tb.setWaveform(clampf(K[0] + lv * lfo_dep, 0, 1));
            float trem = lfodest == LD_AMP ? 1.0f - (lv * 0.5f + 0.5f) * lfo_dep : 1.0f;
            float dg = 1.0f + drive * drive * 30.0f, comp = 1.0f / powf(dg, 0.6f);
            float sf = curnote >= 0 ? mtof((float)curnote - 12.0f) / SR : 0;
            for (int j = 0; j < len; j++) {
                float s = (float)tb.getSample() * 1.6f;
                if (sub > 0 && curnote >= 0) {
                    subph += sf; if (subph >= 1) subph -= 1;
                    float sq = subph < 0.5f ? 1.0f : -1.0f;
                    subz += 0.02f * (sq - subz);
                    s += subz * sub * fabsf(s) * 1.5f;   /* follows the 303's own envelope */
                }
                if (drive > 0.01f) {
                    float x = s * dg;
                    switch (dtype) {
                    case 1: x = clampf(x, -1, 1); break;                                                     /* hard clip */
                    case 2: x = sinf(clampf(x, -6, 6) * 1.2f); break;                                        /* fold */
                    case 3: x = x > 0 ? fast_tanh(x * 1.5f) : fast_tanh(x * 0.6f) * 0.9f; break;              /* fuzz */
                    default: x = fast_tanh(x);
                    }
                    s = x * comp * 1.6f;
                }
                s = post2.tick(post1.tick(s)) * trem;
                L[off + j] += s; R[off + j] += s;
            }
        }
    }
    bool knob_text(int i, float k, char *b, int n) override {
        switch (i) {
        case 4: { float hz = 40.0f * powf(150.0f, k); if (hz < 1000) snprintf(b, n, "%dHz", (int)hz); else snprintf(b, n, "%.1fk", hz / 1000); return true; }
        case 8: snprintf(b, n, "%.1fms", 0.3f + k * k * 60.0f); return true;
        case 9: { float ms = 30.0f + k * k * 3000.0f; if (ms < 1000) snprintf(b, n, "%dms", (int)ms); else snprintf(b, n, "%.2fs", ms / 1000); return true; }
        case 10: if (k <= 0.001f) snprintf(b, n, "-inf"); else snprintf(b, n, "%.0fdB", 20.0f * log10f(k)); return true;
        case 11: snprintf(b, n, "%dms", (int)(1.0f + k * k * 800.0f)); return true;
        }
        return false;
    }
    const char *tone_name(int t) override { static const char *N[4] = {"Wave", "Accent", "Slide", "Decay"}; return N[t]; }
    void tone_text(int t, float k, char *b, int n) override {
        if (t == 0) { if (k < 0.03f) snprintf(b, n, "Saw"); else if (k > 0.97f) snprintf(b, n, "Square"); else snprintf(b, n, "Sq %d%%", (int)lroundf(k * 100)); }
        else if (t == 1) snprintf(b, n, "%d%%", (int)lroundf(k * 100));
        else if (t == 2) snprintf(b, n, "%dms", (int)(5 + k * k * 400));
        else snprintf(b, n, "%dms", (int)(80 + k * k * 2900));
    }
};
Engine *make_acid() { return new Acid(); }
