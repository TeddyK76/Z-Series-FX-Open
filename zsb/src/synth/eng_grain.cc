/* eng_grain.cc -- GRANULAR: each voice is a cloud of up to 16 grains read from a bank zone (rom.h), pitched to the
 * note: windowed, scattered, scanned, reversed, octave-thrown, spread in stereo; then the shared voice chain.
 * Tone: POSITION, SIZE, DENSITY, SPRAY. Written for Z-Synth (after the grain clouds of the classic granular texture
 * synths; no code taken). */
#include "poly.h"
#include "rom.h"
#include <stdio.h>

enum { GR_SET = CX_E, GR_SCAN, GR_PJIT, GR_OCT, GR_REV, GR_SPREAD, GR_SHAPE, GR_OCTDN, GR_FIFTH, GR_SET2, GR_MIX2 };
#define NG 16

struct Grain { bool on; double pos, inc; float age, len, gl, gr; const RomZone *z; };
struct GVoice { Grain g[NG]; float timer, scan; Rng r; };

class Gran : public PolyEngine {
public:
    const RomBank *bank;
    GVoice gv[MAXV];
    int set = 0, set2 = -1; float scan = 0, pjit = 0, poct = 0, prev = 0, gspread = 0, shape = 0, poctdn = 0, pfifth = 0, mix2 = 0;
    float posk = 0.3f, sizek = 0.4f, densk = 0.5f, sprayk = 0.2f;
    Gran(const char *dir) : PolyEngine(6) { bank = rom_bank(dir); stereo_src = true; }
    void cart_extra(const Cart *c) override {
        set = (int)c->x[GR_SET]; scan = c->x[GR_SCAN]; pjit = c->x[GR_PJIT]; poct = c->x[GR_OCT]; prev = c->x[GR_REV];
        gspread = c->x[GR_SPREAD]; shape = c->x[GR_SHAPE]; poctdn = c->x[GR_OCTDN]; pfifth = c->x[GR_FIFTH];
        set2 = (int)c->x[GR_SET2] - 1; mix2 = c->x[GR_MIX2];
    }
    void knobs_tone(const float *k) override { posk = k[0]; sizek = k[1]; densk = k[2]; sprayk = k[3]; glide_s = 0; }
    void v_start(int i, bool legato) override {
        if (legato) return;
        GVoice &w = gv[i];
        for (int g = 0; g < NG; g++) w.g[g].on = false;
        w.timer = 0; w.scan = 0;
    }
    void v_stop(int i) override { for (int g = 0; g < NG; g++) gv[i].g[g].on = false; }
    static inline float win(float t, float shp) {          /* t 0..1 -> window; shape 0 smooth (Hann) .. 1 sharp attack */
        float h = 0.5f - 0.5f * cosf(2.0f * (float)M_PI * t);
        if (shp <= 0.01f) return h;
        float e = t < 0.05f ? t / 0.05f : expf(-(t - 0.05f) * 5.0f);
        return lerpf(h, e, shp);
    }
    void spawn(int i, float pitch) {
        GVoice &w = gv[i];
        int slot = -1;
        for (int g = 0; g < NG; g++) if (!w.g[g].on) { slot = g; break; }
        if (slot < 0) return;
        Grain &G = w.g[slot];
        bool second = set2 >= 0 && w.r.f() < mix2;
        const RomZone *z = rom_zone(bank, second ? set2 : set, v[i].note);
        if (!z) return;
        float p = pitch + (w.r.b() * pjit) / 100.0f;
        float rr = w.r.f();
        if (rr < poct) p += 12; else if (rr < poct + poctdn) p -= 12; else if (rr < poct + poctdn + pfifth) p += 7;
        double inc = exp2((p - z->root) / 12.0) * (double)z->rate / SR;
        float len = 0.01f * powf(60.0f, sizek) * SR;      /* 10 ms .. 600 ms */
        uint32_t span = z->len > 64 ? z->len - 32 : 32;
        float pk = clampf(posk + v[i].tone_mod * 0.4f, 0, 1);
        float pos = (pk + w.scan) ; pos -= floorf(pos);
        pos += w.r.b() * sprayk * 0.25f; pos -= floorf(pos);
        double start = pos * span;
        bool rev = w.r.f() < prev;
        double need = len * inc;
        if (!rev && start + need >= span) start = span - need - 1;
        if (rev && start - need < 0) start = need + 1;
        if (start < 0 || start >= span) start = 0;
        G.on = true; G.pos = start; G.inc = rev ? -inc : inc; G.age = 0; G.len = len; G.z = z;
        float pan = w.r.b() * gspread;
        G.gl = sqrtf(0.5f * (1 - pan)); G.gr = sqrtf(0.5f * (1 + pan));
    }
    void v_source(int i, float *L, float *R, int n, float pitch) override {
        GVoice &w = gv[i];
        memset(L, 0, sizeof(float) * n); memset(R, 0, sizeof(float) * n);
        if (__atomic_load_n(&bank->ready, __ATOMIC_ACQUIRE) != 1) return;
        float dens = 2.0f * powf(40.0f, densk);           /* grains per second, 2 .. 80 */
        w.scan += scan * n / SR * 0.05f; if (w.scan > 1) w.scan -= 1;
        w.timer -= n / SR;
        int guard = 0;
        while (w.timer <= 0 && guard++ < 4) { spawn(i, pitch); w.timer += (1.0f / dens) * (0.7f + 0.6f * w.r.f() * (0.3f + sprayk)); }
        if (w.timer < 0) w.timer = 0;
        float norm = 1.0f / sqrtf(fmaxf(1.0f, dens * 0.01f * powf(60.0f, sizek) * 0.5f));
        for (int g = 0; g < NG; g++) {
            Grain &G = w.g[g];
            if (!G.on) continue;
            const int16_t *d = bank->data + G.z->off;
            float gn = G.z->gain * (1.0f / 32768.0f) * norm;
            int32_t lim = (int32_t)G.z->len - 2;
            for (int j = 0; j < n; j++) {
                float t = G.age / G.len;
                if (t >= 1.0f) { G.on = false; break; }
                int ip = (int)G.pos;
                if (ip < 0 || ip >= lim) { G.on = false; break; }
                float fr = (float)(G.pos - ip);
                float s = (d[ip] + (d[ip + 1] - d[ip]) * fr) * gn * win(t, shape);
                L[j] += s * G.gl; R[j] += s * G.gr;
                G.pos += G.inc; G.age += 1.0f;
            }
        }
    }
    const char *tone_name(int t) override { static const char *N[4] = {"Positn", "Size", "Density", "Spray"}; return N[t]; }
    void tone_text(int t, float k, char *b, int n) override {
        if (t == 1) { float ms = 10.0f * powf(60.0f, k); snprintf(b, n, "%dms", (int)ms); }
        else if (t == 2) snprintf(b, n, "%.0f/s", 2.0f * powf(40.0f, k));
        else pct(b, n, k);
    }
};
Engine *make_grain(const char *dir) { return new Gran(dir); }
