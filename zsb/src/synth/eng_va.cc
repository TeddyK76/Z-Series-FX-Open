/* eng_va.cc -- VIRTUAL ANALOG: two PolyBLEP oscillators (saw..square..pulse morph, up to 3 unison each), sub, noise,
 * hard sync, pitch blip, into the shared ladder/SVF voice chain. Written for Z-Synth.
 * Tone: SHAPE (osc 1 wave), DETUNE (osc 2 and unison), OSC 2 (its level), GLIDE. */
#include "poly.h"

enum { VA_INT = CX_E, VA_W2, VA_SUB, VA_NOISE, VA_UNI, VA_SYNC, VA_PWM, VA_SPREAD, VA_PENV, VA_PDEC, VA_W2F, VA_MUTE1 };

struct VAVoice { BlepOsc o1[3], o2[3], sub; float penv; Rng rn; };

class VA : public PolyEngine {
public:
    VAVoice vv[MAXV];
    float shape = 0, det = 0, mix2 = 0, w2 = 0, interval = 0, subl = 0, noisel = 0, pwm = 0, penv = 0, pdec = 0.05f;
    int uni = 1; bool sync = false, w2follow = false, mute1 = false;
    VA() : PolyEngine(8) {}
    void cart_extra(const Cart *c) override {
        interval = c->x[VA_INT]; w2 = c->x[VA_W2]; subl = c->x[VA_SUB]; noisel = c->x[VA_NOISE];
        uni = (int)c->x[VA_UNI]; if (uni < 1) uni = 1; if (uni > 3) uni = 3;
        sync = c->x[VA_SYNC] > 0.5f; pwm = c->x[VA_PWM]; spread = c->x[VA_SPREAD];
        penv = c->x[VA_PENV]; pdec = fmaxf(c->x[VA_PDEC], 0.005f); w2follow = c->x[VA_W2F] > 0.5f; mute1 = c->x[VA_MUTE1] > 0.5f;
        if (uni > 1 && npoly > 6) npoly = 6;     /* keep the unison carts inside the CPU budget */
    }
    void knobs_tone(const float *k) override {
        shape = k[0]; det = k[1]; mix2 = k[2]; glide_s = k[3] < 0.01f ? 0 : 0.002f * powf(1000.0f, k[3]);
    }
    void v_start(int i, bool legato) override {
        if (legato) return;
        VAVoice &w = vv[i];
        w.penv = 1.0f;
        for (int u = 0; u < 3; u++) { w.o1[u].ph = w.rn.f(); w.o2[u].ph = w.rn.f(); }
        w.sub.ph = w.o1[0].ph;
    }
    void v_source(int i, float *L, float *, int n, float pitch) override {
        VAVoice &w = vv[i];
        float pe = penv * w.penv;
        w.penv *= expf(-(float)n / (pdec * SR));
        float f1 = mtof(pitch + pe), f2 = mtof(pitch + interval + pe * (sync ? 3.0f : 1.0f));
        float sh1 = clampf(shape + v[i].tone_mod * 0.5f + (pwm > 0 ? pwm * 0.4f * lfo_val : 0), 0, 1);
        float sh2 = w2follow ? sh1 : w2;
        float cents = det * det * 40.0f;
        float d1[3], d2[3]; int nu = uni;
        static const float us[3] = {0.0f, -1.0f, 1.0f};
        for (int u = 0; u < nu; u++) {
            d1[u] = f1 * exp2f(us[u] * cents * (nu > 1 ? 0.5f : 0.0f) / 1200.0f) / SR;
            d2[u] = f2 * exp2f((cents + us[u] * cents * 0.7f) / 1200.0f) / SR;
        }
        float ug = 1.0f / sqrtf((float)nu), m1 = mute1 ? 0.0f : 1.0f - mix2 * 0.5f, m2 = mix2;
        float dsub = f1 * 0.5f / SR;
        for (int j = 0; j < n; j++) {
            float s = 0; bool wr = false;
            for (int u = 0; u < nu; u++) { bool ww; s += w.o1[u].tick(d1[u], sh1, &ww) * m1 * ug; if (u == 0) wr = ww; }
            if (m2 > 0.001f) {
                for (int u = 0; u < nu; u++) {
                    if (sync && wr) w.o2[u].sync();
                    s += (sh2 > 1.5f ? w.o2[u].tick_tri(d2[u]) : w.o2[u].tick(d2[u], sh2)) * m2 * ug;
                }
            }
            if (subl > 0) s += (w.sub.tick(dsub, 0.5f)) * subl * 0.7f;
            if (noisel > 0) s += w.rn.b() * noisel * 0.6f;
            L[j] = s * 0.5f;
        }
    }
    const char *tone_name(int t) override { static const char *N[4] = {"Shape", "Detune", "Osc 2", "Glide"}; return N[t]; }
    void tone_text(int t, float k, char *b, int n) override {
        if (t == 0) {
            if (k < 0.04f) snprintf(b, n, "Saw");
            else if (k < 0.47f) snprintf(b, n, "Saw>Sq %d", (int)(k * 200));
            else if (k < 0.53f) snprintf(b, n, "Square");
            else snprintf(b, n, "PW %d%%", (int)lroundf((0.5f - (k - 0.5f) * 0.88f) * 100));
        } else if (t == 1) snprintf(b, n, "%.1fct", k * k * 40.0f);
        else if (t == 2) pct(b, n, k);
        else { if (k < 0.01f) snprintf(b, n, "Off"); else { float s = 0.002f * powf(1000.0f, k); if (s < 1) snprintf(b, n, "%dms", (int)(s * 1000)); else snprintf(b, n, "%.2fs", s); } }
    }
};
Engine *make_va() { return new VA(); }
