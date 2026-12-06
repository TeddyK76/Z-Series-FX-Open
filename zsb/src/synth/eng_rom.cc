/* eng_rom.cc -- ROMPLER: two multisampled layers from the bank (rom.h: VSCO 2 Community Edition orchestra, CC0, and
 * Z-Synth's own rendered instruments), sustain loops, cubic interpolation, into the shared voice chain.
 * Tone: LAYER (B's level), START (skips into the attack), OCTAVE, WIDTH (A left / B right, detuned). Written for Z-Synth. */
#include "poly.h"
#include "rom.h"
#include "sampler.h"
#include <stdio.h>

enum { RM_SETA = CX_E, RM_SETB, RM_BINT, RM_BDET, RM_BVEL, RM_AINT };

class Rom : public PolyEngine {
public:
    const RomBank *bank;
    SPlay a[MAXV], b[MAXV];
    int seta = 0, setb = -1; float bint = 0, bdet = 0, bvel = 0, aint = 0;
    float layer = 0, start = 0, width = 0; int octv = 0;
    Rom(const char *dir) : PolyEngine(10) { bank = rom_bank(dir); stereo_src = true; }
    void cart_extra(const Cart *c) override {
        seta = (int)c->x[RM_SETA]; setb = (int)c->x[RM_SETB] - 1; bint = c->x[RM_BINT]; bdet = c->x[RM_BDET]; bvel = c->x[RM_BVEL];
        aint = c->x[RM_AINT];
    }
    void knobs_tone(const float *k) override {
        layer = k[0]; start = k[1]; octv = (int)lroundf(k[2] * 4.0f) - 2; width = k[3]; glide_s = 0;
    }
    void v_start(int i, bool legato) override {
        if (legato) return;
        int n = v[i].note + octv * 12;
        a[i].start(bank, seta, (int)lroundf(n + aint), start);
        if (setb >= 0) b[i].start(bank, setb, (int)lroundf(n + bint), start); else b[i].stop();
    }
    void v_stop(int i) override { a[i].stop(); b[i].stop(); }
    bool v_done(int i) override { return v[i].amp.idle() || (!a[i].on && !b[i].on); }
    void v_source(int i, float *L, float *R, int n, float pitch) override {
        float p = pitch + octv * 12;
        float wd = width * 18.0f;   /* cents */
        float ga = 1.0f - layer * 0.55f, gb = setb >= 0 ? layer * (1.0f - bvel + bvel * v[i].vel) : 0.0f;
        float ta[CR], tb[CR];
        a[i].render(ta, n, p + aint - wd / 200.0f);
        if (setb >= 0 && gb > 0.001f) b[i].render(tb, n, p + bint + bdet / 100.0f + wd / 200.0f); else memset(tb, 0, sizeof(float) * n);
        float w1 = 0.7071f * (1.0f + width), w2 = 0.7071f * (1.0f - width);   /* A leans left, B right, as Width opens */
        for (int j = 0; j < n; j++) {
            float x = ta[j] * ga, y = tb[j] * gb;
            L[j] = x * w1 + y * w2;
            R[j] = x * w2 + y * w1;
        }
    }
    const char *tone_name(int t) override { static const char *N[4] = {"Layer", "Start", "Octave", "Width"}; return N[t]; }
    void tone_text(int t, float k, char *b2, int n) override {
        if (t == 2) snprintf(b2, n, "%+d", (int)lroundf(k * 4.0f) - 2);
        else if (t == 1) snprintf(b2, n, "%d%%", (int)lroundf(k * 100));
        else pct(b2, n, k);
    }
};
Engine *make_rom(const char *dir) { return new Rom(dir); }
