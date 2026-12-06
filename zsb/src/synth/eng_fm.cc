/* eng_fm.cc -- FM: six-operator FM from Raph Levien's MSFA (Apache-2.0, vendor/msfa), the DX7-compatible core Dexed
 * grew from. Each FM cart is a DX7-format voice written for Z-Synth (tools/synth/fm_voices.py). The knobs edit a copy
 * of the voice that new notes play: Tone = BRIGHT (modulator levels), FEEDBACK, MOD DECAY (modulator decay rates),
 * DETUNE (operator spread); Attack/Decay/Sustain/Release move the carriers' envelopes. A post filter follows. */
#include "poly.h"
#include <pthread.h>
#include <stdio.h>
#include "vendor/msfa/synth.h"
#include "vendor/msfa/controllers.h"
#include "vendor/msfa/dx7note.h"
#include "vendor/msfa/exp2.h"
#include "vendor/msfa/sin.h"
#include "vendor/msfa/freqlut.h"
#include "vendor/msfa/lfo.h"
#include "vendor/msfa/pitchenv.h"

static pthread_once_t msfa_once = PTHREAD_ONCE_INIT;
static void msfa_init() { Exp2::init(); Tanh::init(); Sin::init(); Freqlut::init(SR); Lfo::init(SR); PitchEnv::init(SR); }

/* the carriers of the 32 algorithms (bit i = patch operator i, i.e. OP6..OP1), from MSFA's table (OUT_BUS_ADD) */
static const uint8_t CARRIERS[32] = {   /* ops whose output bus is the main output (flags & 3 == 0) */
    0x28, 0x28, 0x24, 0x24, 0x2a, 0x2a, 0x28, 0x28, 0x28, 0x24, 0x24, 0x28, 0x28, 0x28, 0x28, 0x20,
    0x20, 0x20, 0x26, 0x34, 0x36, 0x2e, 0x36, 0x3e, 0x3e, 0x34, 0x34, 0x29, 0x3a, 0x39, 0x3e, 0x3f};

struct FMVoice { Dx7Note note; int32_t buf[N]; int pos = N; float peak = 0; int quiet = 0, rel = 0; };

class FM : public PolyEngine {
public:
    FMVoice fv[MAXV];
    char cur[156], base[156];
    Lfo lfo7;
    float bright = 0.5f, fb = 0.5f, mdec = 0.5f, det = 0;
    bool dirty = true;
    FM() : PolyEngine(8) { pthread_once(&msfa_once, msfa_init); own_amp = true; memset(cur, 0, sizeof cur); memset(base, 0, sizeof base); }
    void cart_extra(const Cart *c) override {
        if (c->dx) memcpy(base, c->dx, 156);
        lfo7.reset(base + 137);
        dirty = true;
    }
    void knobs_tone(const float *k) override { bright = k[0]; fb = k[1]; mdec = k[2]; det = k[3]; glide_s = 0; dirty = true; }
    static int cl(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }
    void rebuild() {
        dirty = false;
        memcpy(cur, base, 156);
        if (!cart) return;
        const float *ck = cart->k;
        int alg = cl(base[134], 0, 31);
        uint8_t car = CARRIERS[alg];
        float db = (bright - ck[0]) * 60.0f, dd = (ck[2] - mdec) * 60.0f;
        float da = (ck[8] - K[8]) * 70.0f, dde = (ck[9] - K[9]) * 70.0f, ds = (K[10] - ck[10]) * 99.0f, dr = (ck[11] - K[11]) * 70.0f;
        for (int op = 0; op < 6; op++) {
            char *o = cur + op * 21;
            bool carrier = (car >> op) & 1;
            if (!carrier) {
                o[16] = (char)cl((int)lroundf(o[16] + db), 0, 99);
                o[1] = (char)cl((int)lroundf(o[1] + dd), 0, 99);
                o[2] = (char)cl((int)lroundf(o[2] + dd), 0, 99);
            } else {
                o[0] = (char)cl((int)lroundf(o[0] + da), 1, 99);
                o[1] = (char)cl((int)lroundf(o[1] + dde), 0, 99);
                o[2] = (char)cl((int)lroundf(o[2] + dde), 0, 99);
                o[6] = (char)cl((int)lroundf(o[6] + ds), 0, 99);
                o[3] = (char)cl((int)lroundf(o[3] + dr), 1, 99);
            }
            if (det > 0.01f) {
                int sp = (int)lroundf(det * 7.0f);
                o[20] = (char)cl(o[20] + ((op & 1) ? sp : -sp), 0, 14);
            }
        }
        cur[135] = (char)cl((int)lroundf(fb * 7.0f), 0, 7);
    }
    void v_start(int i, bool legato) override {
        if (dirty) rebuild();
        if (legato) return;
        int vel = (int)lroundf(v[i].vel * 127.0f); if (vel < 1) vel = 1;
        fv[i].note.init(cur, v[i].note, vel);
        fv[i].pos = N; fv[i].quiet = 0; fv[i].peak = 0;
        lfo7.keydown();
    }
    void v_release(int i) override { fv[i].note.keyup(); fv[i].quiet = 0; fv[i].rel = 0; }
    /* ~22 ms of near silence after the key went up, or 6 s after it (a voice whose release never quite ends) */
    bool v_done(int i) override { return fv[i].quiet > 60 || fv[i].rel > (int)(6.0f * SR / CR); }
    void v_source(int i, float *L, float *, int n, float pitch) override {
        FMVoice &w = fv[i];
        w.note.pitch_offset = (int32_t)((pitch - (float)v[i].note) / 12.0f * (float)(1 << 24));
        float pk = 0;
        for (int j = 0; j < n; j++) {
            if (w.pos >= N) {
                memset(w.buf, 0, sizeof w.buf);
                int32_t lv = lfo7.getsample(), ld = lfo7.getdelay();
                w.note.compute(w.buf, lv, ld, 0);
                w.pos = 0;
            }
            float s = (float)w.buf[w.pos++] * (1.0f / (float)(1 << 26));   /* MSFA full scale is 1 << 28; x4 headroom for one voice */
            L[j] = s; float a = fabsf(s); if (a > pk) pk = a;
        }
        if (!v[i].gate) { w.rel++; if (pk < 2e-4f) w.quiet++; else w.quiet = 0; }
    }
    bool knob_text(int i, float k, char *b, int n) override {
        if (i < 8 || i > 11 || !cart) return false;
        int d = (int)lroundf((k - cart->k[i]) * 100.0f);
        if (d == 0) snprintf(b, n, "Patch"); else snprintf(b, n, "%+d", d);
        return true;
    }
    const char *tone_name(int t) override { static const char *N_[4] = {"Bright", "Feedbk", "ModDec", "Detune"}; return N_[t]; }
    void tone_text(int t, float k, char *b, int n) override {
        if (t == 1) snprintf(b, n, "%d", (int)lroundf(k * 7));
        else if (t == 3) { if (k < 0.01f) snprintf(b, n, "Patch"); else snprintf(b, n, "+-%d", (int)lroundf(k * 7)); }
        else if (cart) snprintf(b, n, "%+d", (int)lroundf((k - cart->k[t == 0 ? 0 : 2]) * 100));
        else pct(b, n, k);
    }
};
Engine *make_fm() { return new FM(); }
