/* common.h -- Z-Synth's shared DSP kit: envelopes, filters, LFO, oscillators, the cart record, the engine interface.
 * 44.1 kHz; control-rate work runs every CR (16) samples. Written for Z-Synth. */
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

#define SR 44100.0f
#define CR 16                       /* control-rate step, samples */
#define NKNOB 16
#define NX 40                       /* engine-specific cart values */
#define MAXV 10                     /* most voices any engine plays */

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float mtof(float n) { return 440.0f * exp2f((n - 69.0f) / 12.0f); }
static inline float lerpf(float a, float b, float t) { return a + (b - a) * t; }
static inline float fast_tanh(float x) {           /* Pade, clamped: smooth, cheap */
    if (x > 3.0f) return 1.0f;
    if (x < -3.0f) return -1.0f;
    float x2 = x * x;
    return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}
static inline float db2a(float db) { return powf(10.0f, db / 20.0f); }

struct Rng {
    uint32_t s = 22222;
    inline uint32_t u() { s = s * 1664525u + 1013904223u; return s; }
    inline float f() { return (float)(u() >> 8) * (1.0f / 16777216.0f); }          /* 0..1 */
    inline float b() { return f() * 2.0f - 1.0f; }                                   /* -1..1 */
};

/* ------------------------------------------------------------------ ADSR (exponential segments, control rate) */
struct ADSR {
    enum { IDLE, ATT, DEC, SUS, REL } st = IDLE;
    float v = 0, a = 0.01f, d = 0.2f, s = 0.7f, r = 0.3f;
    float ka = 0, kd = 0, kr = 0;
    void set(float at, float dt, float sl, float rt) {
        a = at; d = dt; s = sl; r = rt;
        ka = 1.0f - expf(-(float)CR / (fmaxf(at, 0.0005f) * SR * 0.4f));   /* attack aims past 1 */
        kd = 1.0f - expf(-(float)CR / (fmaxf(dt, 0.001f) * SR * 0.25f));
        kr = 1.0f - expf(-(float)CR / (fmaxf(rt, 0.001f) * SR * 0.25f));
    }
    void gate(bool on, bool retrig = true) {
        if (on) { if (retrig || st == IDLE || st == REL) st = ATT; }
        else if (st != IDLE) st = REL;
    }
    void kill() { st = IDLE; v = 0; }
    float step() {                     /* one control step */
        switch (st) {
        case ATT: v += (1.35f - v) * ka; if (v >= 1.0f) { v = 1.0f; st = DEC; } break;
        case DEC: v += (s - v) * kd; if (fabsf(v - s) < 1e-4f) { v = s; st = SUS; } break;
        case SUS: v = s; break;
        case REL: v -= v * kr; if (v < 2e-4f) { v = 0; st = IDLE; } break;
        default: v = 0;
        }
        return v;
    }
    bool idle() const { return st == IDLE; }
};

/* ------------------------------------------------------------------ filters */
struct SVF {                       /* Simper's trapezoidal SVF: LP/BP/HP/notch from one core */
    float ic1 = 0, ic2 = 0, g = 0.1f, k = 1.4f, a1 = 0, a2 = 0, a3 = 0;
    void set(float fc, float q) {   /* q: resonance 0..1 */
        fc = clampf(fc, 15.0f, SR * 0.47f);
        g = tanf((float)M_PI * fc / SR);
        k = 2.0f - 1.97f * clampf(q, 0, 1);
        a1 = 1.0f / (1.0f + g * (g + k)); a2 = g * a1; a3 = g * a2;
    }
    inline void tick(float x, float &lp, float &bp, float &hp) {
        float v3 = x - ic2, v1 = a1 * ic1 + a2 * v3, v2 = ic2 + a2 * ic1 + a3 * v3;
        ic1 = 2 * v1 - ic1; ic2 = 2 * v2 - ic2;
        lp = v2; bp = v1; hp = x - k * v1 - v2;
    }
    void reset() { ic1 = ic2 = 0; }
};

struct Ladder {                    /* a 4-pole ZDF-style ladder with a tanh'd input stage (one-pole TPT stages) */
    float s[4] = {0, 0, 0, 0}, G = 0.1f, k = 0;
    void set(float fc, float res) {
        fc = clampf(fc, 15.0f, SR * 0.45f);
        float g = tanf((float)M_PI * fc / SR);
        G = g / (1.0f + g);
        k = 4.1f * clampf(res, 0, 1);
    }
    inline float tick(float x) {
        /* estimate the feedback from the stored states (one-sample-free approximation good to ~10 kHz) */
        float G2 = G * G, G4 = G2 * G2;
        float S = G2 * G * s[0] * (1 - G) + G2 * s[1] * (1 - G) + G * s[2] * (1 - G) + s[3] * (1 - G);
        float u = (x - k * S) / (1.0f + k * G4);
        u = fast_tanh(u * 0.8f) * 1.25f;
        float y = u;
        for (int i = 0; i < 4; i++) {
            float v = (y - s[i]) * G;
            float o = v + s[i];
            s[i] = o + v;
            y = o;
        }
        return y * (1.0f + k * 0.18f);   /* make up some of the passband the resonance takes */
    }
    void reset() { s[0] = s[1] = s[2] = s[3] = 0; }
};

struct OnePole {
    float z = 0, a = 0.5f;
    void lp(float fc) { a = 1.0f - expf(-2.0f * (float)M_PI * clampf(fc, 5, SR * 0.49f) / SR); }
    inline float tick(float x) { z += a * (x - z); return z; }
};

/* the voice filter: type 0 ladder LP24, 1 SVF LP12, 2 SVF BP, 3 SVF HP, 4 notch, 5 off */
struct VFilter {
    int type = 0; Ladder lad; SVF svf;
    void set(float fc, float res) { if (type == 0) lad.set(fc, res); else svf.set(fc, res); }
    inline float tick(float x) {
        if (type == 0) return lad.tick(x);
        if (type == 5) return x;
        float lp, bp, hp; svf.tick(x, lp, bp, hp);
        switch (type) { case 1: return lp; case 2: return bp * 1.6f; case 3: return hp; default: return lp + hp; }
    }
    void reset() { lad.reset(); svf.reset(); }
};

/* ------------------------------------------------------------------ oscillators */
static inline float polyblep(float t, float dt) {
    if (t < dt) { t /= dt; return t + t - t * t - 1.0f; }
    if (t > 1.0f - dt) { t = (t - 1.0f) / dt; return t * t + t + t + 1.0f; }
    return 0.0f;
}
struct BlepOsc {                    /* saw / pulse morph with PolyBLEP; tri by leaky-integrating the square */
    float ph = 0, tri = 0;
    /* shape 0 saw .. 0.5 square .. 1 narrow pulse (pw 0.5 -> 0.06) */
    inline float tick(float dt, float shape, bool *wrapped = 0) {
        ph += dt; bool w = false;
        if (ph >= 1.0f) { ph -= 1.0f; w = true; }
        if (wrapped) *wrapped = w;
        float saw = 2.0f * ph - 1.0f - polyblep(ph, dt);
        if (shape <= 0.001f) return saw;
        float pw = shape < 0.5f ? 0.5f : 0.5f - (shape - 0.5f) * 0.88f;
        float t2 = ph + (1.0f - pw); if (t2 >= 1.0f) t2 -= 1.0f;
        float sq = (ph < pw ? 1.0f : -1.0f) + polyblep(ph, dt) - polyblep(t2, dt);
        if (shape < 0.5f) return lerpf(saw, sq, shape * 2.0f);
        return sq;
    }
    inline float tick_tri(float dt) {
        ph += dt; if (ph >= 1.0f) ph -= 1.0f;
        float t = ph < 0.5f ? 4.0f * ph - 1.0f : 3.0f - 4.0f * ph;
        return t;
    }
    void sync() { ph = 0; }
};

struct LFO {                        /* 0 sine 1 tri 2 square 3 saw down 4 S&H */
    float ph = 0, sh = 0; Rng r;
    float step(float hz, int shape, float dt_samples) {
        ph += hz * dt_samples / SR;
        bool wrap = false;
        while (ph >= 1.0f) { ph -= 1.0f; wrap = true; }
        switch (shape) {
        case 1: return ph < 0.5f ? 4 * ph - 1 : 3 - 4 * ph;
        case 2: return ph < 0.5f ? 1.0f : -1.0f;
        case 3: return 1.0f - 2.0f * ph;
        case 4: if (wrap) sh = r.b(); return sh;
        default: return sinf(2.0f * (float)M_PI * ph);
        }
    }
};

/* ------------------------------------------------------------------ carts and engines */
struct Cart {
    const char *name, *type, *desc;
    float k[NKNOB];                 /* the 16 knobs' cart settings */
    float x[NX];                    /* engine-specific values (tools/synth/carts.py names them) */
    const unsigned char *dx;        /* FM: a DX7-format voice (156 bytes), else 0 */
    float level;                    /* levelling gain (measured by tools/synth/level.py) */
};

/* common cart values: x[0..15] (CX_*), the engine's own from x[16] */
enum { CX_POLY = 0, CX_FTYPE, CX_FDEC, CX_FSUS, CX_KEYTRK, CX_VELS, CX_LFODEST, CX_LFOSHAPE,
       CX_CHORUS, CX_DLDIV, CX_DLFB, CX_DLMIX, CX_RVSIZE, CX_RVMIX, CX_OCT, CX_GLIDEMODE, CX_E = 16 };
/* LFO destinations */
enum { LD_VIB = 0, LD_FILT, LD_AMP, LD_TONE, LD_PAN };

struct Mods {                       /* what the core hands the engines each control step */
    float bend;                     /* semitones */
    float wheel;                    /* 0..1 */
    float lfo;                      /* -1..1, the shared LFO */
    float bpm;
};

class Engine {
public:
    virtual ~Engine() {}
    virtual void set_cart(const Cart *c) = 0;          /* a new cart: hidden values; knobs follow via set_knobs */
    virtual void set_knobs(const float *k) = 0;        /* any knob moved (called at control rate, cheap) */
    virtual void note_on(int note, float vel) = 0;
    virtual void note_off(int note) = 0;
    virtual void all_off(bool hard) = 0;
    virtual void render(float *L, float *R, int n, const Mods &m) = 0;   /* adds into L/R */
    virtual int voices_active() = 0;
    /* the knob readouts the engine owns: T1..T4 names and value text */
    virtual const char *tone_name(int t) = 0;
    virtual void tone_text(int t, float v, char *buf, int n) = 0;
    /* an engine whose rows 2-4 knobs mean something else (Acid) words them here; false = the shared wording */
    virtual bool knob_text(int i, float v, char *buf, int n) { (void)i; (void)v; (void)buf; (void)n; return false; }
};

Engine *make_va();
Engine *make_chip();
Engine *make_acid();
Engine *make_fm();
Engine *make_rom(const char *data_dir);
Engine *make_grain(const char *data_dir);
Engine *make_hybrid(const char *data_dir);
