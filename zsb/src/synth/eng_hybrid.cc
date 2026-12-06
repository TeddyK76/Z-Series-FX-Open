/* eng_hybrid.cc -- HYBRID: Emilie Gillet's Plaits macro-oscillator (MIT, vendor/plaits: VA-VCF, phase distortion, wave
 * terrain, string machine, chiptune, VA, waveshaping, 2-op FM, grain, additive, wavetable, chords, speech, swarm,
 * noise, particles, string, modal, drums) through its low-pass gate, layered with a second source (sub, detuned saws,
 * a ROM zone or noise), into the shared voice chain. Tone: HARMONICS, TIMBRE, MORPH, LAYER. */
#include "poly.h"
#include "rom.h"
#include "sampler.h"
#include <stdio.h>
#include "plaits/dsp/voice.h"

enum { HY_MODEL = CX_E, HY_LPG, HY_DECAY, HY_AUX, HY_LAYER, HY_LSET, HY_LINT, HY_FMOD, HY_TMOD, HY_MMOD, HY_TRIG, HY_LDET };

struct HVoice {
    plaits::Voice pv; char buf[16384];
    plaits::Patch patch; plaits::Modulations mod;
    BlepOsc s1, s2, sub; SPlay sp; Rng r;
    plaits::Voice::Frame fr[16];
    int low, high;
};

class Hybrid : public PolyEngine {
public:
    const RomBank *bank;
    HVoice *hv;
    int model = 8, layer = 0, lset = 0, trigmode = 0;
    float lpg = 0.5f, decay = 0.5f, aux = 0, lint = -12, fmod = 0, tmod = 0, mmod = 0, ldet = 0.1f;
    float harm = 0.5f, timb = 0.5f, morph = 0.5f, lmix = 0;
    Hybrid(const char *dir) : PolyEngine(6) {
        bank = rom_bank(dir);
        hv = new HVoice[MAXV];
        for (int i = 0; i < MAXV; i++) {
            stmlib::BufferAllocator al(hv[i].buf, sizeof hv[i].buf);
            hv[i].pv.Init(&al);
            memset(&hv[i].patch, 0, sizeof hv[i].patch); memset(&hv[i].mod, 0, sizeof hv[i].mod);
            hv[i].low = 0; hv[i].high = 0;
        }
    }
    ~Hybrid() { delete[] hv; }
    void cart_extra(const Cart *c) override {
        model = (int)c->x[HY_MODEL]; if (model >= 2 && model <= 4) model = 8;   /* the six-op models ship no voices */
        lpg = c->x[HY_LPG]; decay = c->x[HY_DECAY]; aux = c->x[HY_AUX]; layer = (int)c->x[HY_LAYER]; lset = (int)c->x[HY_LSET];
        lint = c->x[HY_LINT]; fmod = c->x[HY_FMOD]; tmod = c->x[HY_TMOD]; mmod = c->x[HY_MMOD]; trigmode = (int)c->x[HY_TRIG];
        ldet = c->x[HY_LDET];
    }
    void knobs_tone(const float *k) override { harm = k[0]; timb = k[1]; morph = k[2]; lmix = k[3]; glide_s = 0; }
    void v_start(int i, bool legato) override {
        if (legato) return;
        HVoice &w = hv[i];
        w.low = 1; w.high = 3;   /* one low block (so a held voice re-triggers), then the gate */
        if (layer == 2) w.sp.start(bank, lset, (int)lroundf(v[i].note + lint), 0); else w.sp.stop();
    }
    void v_stop(int i) override { hv[i].sp.stop(); }
    void v_source(int i, float *L, float *, int n, float pitch) override {
        HVoice &w = hv[i];
        plaits::Patch &p = w.patch; plaits::Modulations &m = w.mod;
        p.note = pitch; p.engine = model;
        p.harmonics = clampf(harm, 0, 1); p.timbre = clampf(timb + v[i].tone_mod * 0.5f, 0, 1); p.morph = clampf(morph, 0, 1);
        p.frequency_modulation_amount = fmod; p.timbre_modulation_amount = tmod; p.morph_modulation_amount = mmod;
        p.decay = decay; p.lpg_colour = lpg;
        memset(&m, 0, sizeof m);
        m.trigger_patched = true;
        float t;
        if (w.low > 0) { t = 0; w.low--; }
        else if (trigmode == 1) { t = w.high > 0 ? 1.0f : 0.0f; if (w.high > 0) w.high--; }
        else t = v[i].gate ? 1.0f : 0.0f;
        m.trigger = t;
        if (trigmode == 0) { m.level_patched = true; m.level = v[i].gate ? 1.0f : 0.0f; }
        else if (trigmode == 2) { m.level_patched = true; m.level = 1.0f; }
        else m.level_patched = false;
        w.pv.Render(p, m, w.fr, (size_t)n);
        float lf = mtof(pitch + lint) / SR, la = lmix;
        float ga = 1.0f / 32768.0f;
        float tl[CR];
        if (layer == 2 && la > 0.001f) w.sp.render(tl, n, pitch + lint);
        for (int j = 0; j < n; j++) {
            float s = (w.fr[j].out * (1.0f - aux) + w.fr[j].aux * aux) * ga;
            float l = 0;
            if (la > 0.001f) {
                switch (layer) {
                case 0: l = sinf(2.0f * (float)M_PI * w.sub.ph); w.sub.ph += lf; if (w.sub.ph >= 1) w.sub.ph -= 1; l *= 0.8f; break;
                case 1: l = (w.s1.tick(lf * exp2f(ldet / 12.0f), 0) + w.s2.tick(lf * exp2f(-ldet / 12.0f), 0)) * 0.35f; break;
                case 2: l = tl[j]; break;
                default: l = w.r.b() * 0.4f;
                }
            }
            L[j] = s + l * la;
        }
    }
    const char *tone_name(int t) override { static const char *N[4] = {"Harmon", "Timbre", "Morph", "Layer"}; return N[t]; }
    void tone_text(int t, float k, char *b, int n) override { pct(b, n, k); (void)t; }
};
Engine *make_hybrid(const char *dir) { return new Hybrid(dir); }
