/* poly.h -- the voice base most engines share: allocation (poly, mono, legato glide), the shared LFO, and the voice
 * chain after each engine's source: drive -> filter (ladder or SVF, its own envelope, key tracking, LFO) -> amp ADSR ->
 * pan. An engine supplies the source (v_source) and its Tone knobs. */
#pragma once
#include "common.h"
#include <stdio.h>

struct PV {
    bool on = false, gate = false;
    int note = 60; float vel = 1;
    uint32_t age = 0;
    float pitch = 60, target = 60;
    ADSR amp, fenv;
    VFilter flt, fltR;
    float pan = 0, g0 = 0, tone_mod = 0;
};

class PolyEngine : public Engine {
public:
    PV v[MAXV];
    const Cart *cart = 0;
    float K[NKNOB];
    int npoly = 8, maxpoly = 8;
    bool stereo_src = false;          /* the engine writes L and R (two filters per voice) */
    bool own_amp = false;             /* the source is enveloped already: the ADSR only gates and releases */
    float glide_s = 0;                /* glide time, seconds (the engine sets it from a Tone knob or the cart) */
    int glide_mode = 0;               /* 0 off/retrigger, 1 legato glide, 2 always glide */
    int ftype = 0, lfodest = LD_VIB, lfoshape = 0;
    float fdec = 0.4f, fsus = 0.0f, keytrk = 0.5f, vels = 0.5f, oct = 0;
    float cut_hz = 2000, res = 0, envamt = 0, drive = 0, lfo_hz = 5, lfo_dep = 0;
    float lfo_val = 0;
    LFO lfo;
    uint32_t clock = 0;
    int stack[16]; int nstack = 0;    /* mono: held notes */
    float spread = 0.0f;              /* poly pan spread 0..1 */

    PolyEngine(int maxp) : maxpoly(maxp) { memset(K, 0, sizeof K); }

    /* ---- engine hooks */
    virtual void v_start(int i, bool legato) = 0;
    virtual void v_source(int i, float *L, float *R, int n, float pitch) = 0;   /* R only when stereo_src */
    virtual void v_stop(int i) { (void)i; }
    virtual void v_release(int i) { (void)i; }
    virtual bool v_done(int i) { return v[i].amp.idle(); }
    virtual void knobs_tone(const float *k) { (void)k; }
    virtual void cart_extra(const Cart *c) { (void)c; }

    void set_cart(const Cart *c) override {
        all_off(true);
        cart = c;
        npoly = (int)c->x[CX_POLY]; if (npoly < 1) npoly = 1; if (npoly > maxpoly) npoly = maxpoly;
        ftype = (int)c->x[CX_FTYPE]; fdec = c->x[CX_FDEC]; fsus = c->x[CX_FSUS]; keytrk = c->x[CX_KEYTRK];
        vels = c->x[CX_VELS]; lfodest = (int)c->x[CX_LFODEST]; lfoshape = (int)c->x[CX_LFOSHAPE];
        oct = c->x[CX_OCT]; glide_mode = (int)c->x[CX_GLIDEMODE];
        for (int i = 0; i < MAXV; i++) { v[i].flt.type = v[i].fltR.type = ftype; v[i].flt.reset(); v[i].fltR.reset(); }
        cart_extra(c);
    }
    static float ktime(float k, float lo, float hi) { return lo * powf(hi / lo, clampf(k, 0, 1)); }
    void set_knobs(const float *k) override {
        memcpy(K, k, sizeof K);
        cut_hz = 20.0f * exp2f(k[4] * 10.0f);
        res = k[5]; envamt = k[6]; drive = k[7];
        float a = ktime(k[8], 0.0008f, 10.0f), d = ktime(k[9], 0.005f, 15.0f), s = k[10], r = ktime(k[11], 0.005f, 15.0f);
        if (own_amp) { a = 0.001f; d = 1.0f; s = 1.0f; r = 30.0f; }
        float cd = cart ? fmaxf(cart->k[9], 0.02f) : 0.5f;
        float fd = fdec * powf(2.0f, (k[9] - cd) * 8.0f);    /* the filter decay follows the Decay knob */
        for (int i = 0; i < MAXV; i++) { v[i].amp.set(a, d, s, r); v[i].fenv.set(a, fmaxf(fd, 0.003f), fsus, r); }
        lfo_hz = 0.05f * powf(400.0f, k[12]); lfo_dep = k[13];
        knobs_tone(k);
    }
    int pick() {
        int best = -1; float bv = 9;
        for (int i = 0; i < npoly; i++) if (!v[i].on) return i;
        for (int i = 0; i < npoly; i++) if (!v[i].gate && v[i].amp.v < bv) { bv = v[i].amp.v; best = i; }
        if (best >= 0) return best;
        uint32_t oldest = 0xffffffff;
        for (int i = 0; i < npoly; i++) if (v[i].age < oldest) { oldest = v[i].age; best = i; }
        return best < 0 ? 0 : best;
    }
    void start(int i, int note, float vel, bool legato, bool glide) {
        PV &p = v[i];
        bool was = p.on;
        p.note = note; p.target = (float)note;
        if (!glide || !was || glide_s <= 0.0005f) p.pitch = (float)note;
        p.vel = vel; p.age = ++clock;
        if (!legato) {
            p.amp.gate(true); p.fenv.gate(true);
            if (!was) { p.flt.reset(); p.fltR.reset(); p.g0 = 0; }
            p.pan = npoly > 1 ? spread * (((clock * 7) % 9) / 4.0f - 1.0f) : 0.0f;
        }
        p.on = true; p.gate = true;
        v_start(i, legato);
    }
    void note_on(int note, float vel) override {
        if (npoly == 1) {
            if (nstack < 16) stack[nstack++] = note;
            bool held = v[0].on && v[0].gate;
            bool leg = held && glide_mode == 1;
            start(0, note, vel, leg, glide_mode == 2 || leg);
            return;
        }
        start(pick(), note, vel, false, glide_mode == 2);
    }
    void note_off(int note) override {
        if (npoly == 1) {
            int j = 0;
            for (int i = 0; i < nstack; i++) if (stack[i] != note) stack[j++] = stack[i];
            nstack = j;
            if (v[0].on && v[0].note == note) {
                if (nstack > 0) start(0, stack[nstack - 1], v[0].vel, glide_mode == 1, glide_mode >= 1);
                else { v[0].gate = false; v[0].amp.gate(false); v[0].fenv.gate(false); v_release(0); }
            }
            return;
        }
        for (int i = 0; i < npoly; i++)
            if (v[i].on && v[i].gate && v[i].note == note) { v[i].gate = false; v[i].amp.gate(false); v[i].fenv.gate(false); v_release(i); }
    }
    void all_off(bool hard) override {
        nstack = 0;
        for (int i = 0; i < MAXV; i++) {
            if (!v[i].on) continue;
            if (hard) { v[i].on = false; v[i].gate = false; v[i].amp.kill(); v[i].fenv.kill(); v_stop(i); }
            else { v[i].gate = false; v[i].amp.gate(false); v[i].fenv.gate(false); v_release(i); }
        }
    }
    int voices_active() override { int n = 0; for (int i = 0; i < MAXV; i++) n += v[i].on; return n; }

    void render(float *L, float *R, int n, const Mods &m) override {
        float bufL[CR], bufR[CR];
        float gk = glide_s > 0.0005f ? 1.0f - expf(-(float)CR / (glide_s * SR * 0.35f)) : 1.0f;
        for (int off = 0; off < n; off += CR) {
            int len = n - off < CR ? n - off : CR;
            lfo_val = lfo.step(lfo_hz, lfoshape, (float)len);
            float dep = lfo_dep, wheel = m.wheel;
            float vib = 0, ffm = 0, trem = 0;
            if (lfodest == LD_VIB) vib = lfo_val * dep * dep * 1.0f;
            if (lfodest == LD_FILT) ffm = lfo_val * dep * 3.0f;
            if (lfodest == LD_AMP) trem = (lfo_val * 0.5f + 0.5f) * dep;
            vib += lfo_val * wheel * 0.6f;
            for (int i = 0; i < npoly; i++) {
                PV &p = v[i];
                if (!p.on) continue;
                p.pitch += (p.target - p.pitch) * gk;
                float a = own_amp ? (p.gate ? 1.0f : p.amp.step()) : p.amp.step();
                if (own_amp && p.gate) p.amp.v = 1.0f, p.amp.st = ADSR::SUS;
                float fe = p.fenv.step();
                float vm = 1.0f - vels + vels * p.vel;
                float oc = envamt * 7.0f * fe * (0.4f + 0.6f * vm) + keytrk * (p.note - 60) / 12.0f + ffm;
                float fc = cut_hz * exp2f(oc);
                p.flt.set(fc, res); if (stereo_src) p.fltR.set(fc, res);
                p.tone_mod = lfodest == LD_TONE ? lfo_val * dep : 0.0f;
                float pitch = p.pitch + m.bend + vib + oct * 12.0f;
                v_source(i, bufL, bufR, len, pitch);
                float g1 = a * vm * (1.0f - trem);
                if (drive > 0.01f) {
                    float dg = 1.0f + drive * drive * 24.0f, comp = 1.0f / sqrtf(dg);
                    for (int j = 0; j < len; j++) bufL[j] = fast_tanh(bufL[j] * dg) * comp * 1.4f;
                    if (stereo_src) for (int j = 0; j < len; j++) bufR[j] = fast_tanh(bufR[j] * dg) * comp * 1.4f;
                }
                float pl = sqrtf(0.5f * (1.0f - p.pan)), pr = sqrtf(0.5f * (1.0f + p.pan));
                float g = p.g0, dg = (g1 - p.g0) / len;
                if (stereo_src) {
                    for (int j = 0; j < len; j++) {
                        g += dg;
                        L[off + j] += p.flt.tick(bufL[j]) * g * pl * 1.4142f;
                        R[off + j] += p.fltR.tick(bufR[j]) * g * pr * 1.4142f;
                    }
                } else {
                    for (int j = 0; j < len; j++) {
                        g += dg;
                        float y = p.flt.tick(bufL[j]) * g;
                        L[off + j] += y * pl; R[off + j] += y * pr;
                    }
                }
                p.g0 = g1;
                if (!p.gate && v_done(i)) { p.on = false; p.g0 = 0; v_stop(i); }
            }
        }
    }
    /* readouts shared by the engines that keep the Tone knobs simple */
    static void pct(char *b, int n, float v) { snprintf(b, n, "%d%%", (int)lroundf(v * 100)); }
};
