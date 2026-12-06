/* zsynth.cc -- Z-Synth: seven synth engines, each with its carts (a cart = one synth of that engine's family), sixteen
 * knobs that mean the same thing on every engine (row 1 the engine's own Tone, then Filter, Amp, Mod/FX), master FX.
 * mpc_engine() for vst2_wrap.c. No presets: a cart loads its knob settings, the knobs edit them, the state keeps them.
 * Keys: see tools/synth/gen_synth.py (the params list). */
#include "common.h"
#include "sfx.h"
#include "rom.h"
#include "carts_gen.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern "C" {
#include "engine.h"
}

static const char *ROWNAME[12] = {"Cutoff", "Reso", "Env", "Drive", "Attack", "Decay", "Sustain", "Release", "Rate", "Depth", "Space", "Volume"};
static const char *DEPTHNAME[5] = {"Vibrato", "LFO>Flt", "Tremolo", "LFO>Ton", "AutoPan"};
static const float DLDIV[8] = {0.25f, 0.375f, 0.5f, 0.75f, 1.0f, 1.5f, 2.0f, 0.333f};   /* beats: 1/16 1/16. 1/8 1/8. 1/4 1/4. 1/2 1/8T */

enum { P_ENGINE = 0, P_CART, P_K1, P_KEND = P_K1 + 16, NP = P_KEND };

struct Synth {
    char dir[512];
    Engine *eng[NENG];
    int e = 0, cart[NENG];
    float K[NKNOB];
    const Cart *c = 0;
    Chorus ch; Delay dl; Reverb rv;
    float bend = 0, wheel = 0, bpm = 120;
    bool sustain = false; bool held[128], sus[128];
    unsigned rev = 1;
    uint32_t changed = 0;          /* bit per key: 0 engine, 1 cart, 2.. k1..k16 */
    float lim = 1.0f;
    const RomBank *bank;
    int bank_seen = 0;
};

/* the cart parameter counts every cart of every engine (0 .. total-1), so dragging the cart screen walks through all
 * of them; the arrows and the readouts stay inside the engine */
static int cart_base(int e) { int b = 0; for (int i = 0; i < e && i < NENG; i++) b += ENG[i].n; return b; }
static int cart_total() { return cart_base(NENG); }
static const Cart *cart_of(int e, int n) {
    if (e < 0 || e >= NENG) e = 0;
    if (n < 0) n = 0; if (n >= ENG[e].n) n = ENG[e].n - 1;
    return &ENG[e].carts[n];
}

static void load_cart(Synth *s, int e, int n, bool keep_knobs) {
    if (e < 0 || e >= NENG) e = 0;
    if (n < 0) n = 0; if (n >= ENG[e].n) n = ENG[e].n - 1;
    if (e != s->e) s->eng[s->e]->all_off(true);
    s->e = e; s->cart[e] = n; s->c = cart_of(e, n);
    s->eng[e]->set_cart(s->c);
    if (!keep_knobs) memcpy(s->K, s->c->k, sizeof s->K);
    s->eng[e]->set_knobs(s->K);
    s->changed |= 0x3ffff; s->rev++;
    memset(s->held, 0, sizeof s->held); memset(s->sus, 0, sizeof s->sus);
}

static void *create(const char *dir) {
    Synth *s = new Synth();
    snprintf(s->dir, sizeof s->dir, "%s", dir ? dir : ".");
    s->bank = rom_bank(s->dir);
    s->eng[0] = make_va(); s->eng[1] = make_chip(); s->eng[2] = make_acid(); s->eng[3] = make_fm();
    s->eng[4] = make_rom(s->dir); s->eng[5] = make_grain(s->dir); s->eng[6] = make_hybrid(s->dir);
    for (int i = 0; i < NENG; i++) s->cart[i] = 0;
    s->ch.init(); s->dl.init(); s->rv.init();
    memset(s->held, 0, sizeof s->held); memset(s->sus, 0, sizeof s->sus);
    load_cart(s, 0, 0, false);
    return s;
}
static void destroy(void *p) { Synth *s = (Synth *)p; for (int i = 0; i < NENG; i++) delete s->eng[i]; delete s; }

static void midi(void *p, const uint8_t *m, int len) {
    Synth *s = (Synth *)p;
    if (len < 1) return;
    int st = m[0] & 0xf0;
    Engine *E = s->eng[s->e];
    if (st == 0x90 && len >= 3 && m[2] > 0) {
        int n = m[1] & 127;
        if (s->held[n] || s->sus[n]) E->note_off(n);
        s->held[n] = true; s->sus[n] = false;
        E->note_on(n, m[2] / 127.0f);
    } else if ((st == 0x80 || (st == 0x90 && len >= 3 && m[2] == 0)) && len >= 2) {
        int n = m[1] & 127;
        if (!s->held[n]) return;
        s->held[n] = false;
        if (s->sustain) s->sus[n] = true; else E->note_off(n);
    } else if (st == 0xe0 && len >= 3) {
        int v = (m[1] & 127) | ((m[2] & 127) << 7);
        s->bend = (v - 8192) / 8192.0f * 2.0f;
    } else if (st == 0xb0 && len >= 3) {
        int cc = m[1], v = m[2];
        if (cc == 1) s->wheel = v / 127.0f;
        else if (cc == 64) {
            s->sustain = v >= 64;
            if (!s->sustain) for (int n = 0; n < 128; n++) if (s->sus[n]) { s->sus[n] = false; E->note_off(n); }
        } else if (cc == 120 || cc == 123) {
            E->all_off(cc == 120);
            memset(s->held, 0, sizeof s->held); memset(s->sus, 0, sizeof s->sus);
        }
    }
}

static int knob_idx(const char *k) {
    if (k[0] == 'k' && k[1] >= '1' && k[1] <= '9') {
        int n = atoi(k + 1);
        const char *q = k + 1; while (*q >= '0' && *q <= '9') q++;
        if (*q == 0 && n >= 1 && n <= 16) return n - 1;
    }
    return -1;
}

static void set_state(Synth *s, const char *v) {
    if (strncmp(v, "ZS1|", 4)) return;
    int e = 0, cs[NENG]; float k[NKNOB];
    memcpy(cs, s->cart, sizeof cs); memcpy(k, s->K, sizeof k);
    const char *p;
    if ((p = strstr(v, "|e="))) e = atoi(p + 3);
    if ((p = strstr(v, "|c="))) { p += 3; for (int i = 0; i < NENG && *p; i++) { cs[i] = atoi(p); while (*p && *p != ',' && *p != '|') p++; if (*p == ',') p++; } }
    bool hk = false;
    if ((p = strstr(v, "|k="))) { p += 3; hk = true; for (int i = 0; i < NKNOB && *p; i++) { k[i] = clampf((float)atof(p), 0, 1); while (*p && *p != ',' && *p != '|') p++; if (*p == ',') p++; } }
    memcpy(s->cart, cs, sizeof cs);
    if (e < 0 || e >= NENG) e = 0;
    load_cart(s, e, cs[e], false);
    if (hk) { memcpy(s->K, k, sizeof k); s->eng[s->e]->set_knobs(s->K); }
}

static void set_param(void *p, const char *key, const char *val) {
    Synth *s = (Synth *)p;
    float f = (float)atof(val);
    int ki = knob_idx(key);
    if (ki >= 0) {
        f = clampf(f, 0, 1);
        if (s->K[ki] == f) return;
        s->K[ki] = f; s->eng[s->e]->set_knobs(s->K); s->rev++;
        return;
    }
    if (!strcmp(key, "engine")) { int e = (int)lroundf(f); if (e != s->e && e >= 0 && e < NENG) load_cart(s, e, s->cart[e], false); return; }
    if (!strcmp(key, "cart_in")) { int n = (int)lroundf(f); if (n != s->cart[s->e]) load_cart(s, s->e, n, false); return; }   /* within the engine */
    if (!strcmp(key, "cart")) {
        int g = (int)lroundf(f), t = cart_total();
        if (g < 0) g = 0; if (g >= t) g = t - 1;
        int e = 0; while (e < NENG - 1 && g >= cart_base(e + 1)) e++;
        int n = g - cart_base(e);
        if (e != s->e || n != s->cart[s->e]) load_cart(s, e, n, false);
        return;
    }
    if (!strncmp(key, "e_", 2) && f > 0.5f) {
        static const char *EK[NENG] = {"e_va", "e_chip", "e_acid", "e_fm", "e_rom", "e_grain", "e_hyb"};
        for (int i = 0; i < NENG; i++) if (!strcmp(key, EK[i]) && i != s->e) load_cart(s, i, s->cart[i], false);
        return;
    }
    if (!strcmp(key, "cart_prev") && f > 0.5f) { int n = s->cart[s->e] - 1; if (n < 0) n = ENG[s->e].n - 1; load_cart(s, s->e, n, false); return; }
    if (!strcmp(key, "cart_next") && f > 0.5f) { int n = s->cart[s->e] + 1; if (n >= ENG[s->e].n) n = 0; load_cart(s, s->e, n, false); return; }
    if (!strcmp(key, "reload") && f > 0.5f) { load_cart(s, s->e, s->cart[s->e], false); return; }
    if (!strcmp(key, "panic") && f > 0.5f) { s->eng[s->e]->all_off(true); memset(s->held, 0, sizeof s->held); memset(s->sus, 0, sizeof s->sus); return; }
    if (!strcmp(key, "lfo_bpm")) { if (f >= 20 && f <= 400) s->bpm = f; return; }
    if (!strcmp(key, "state")) { set_state(s, val); return; }
}

static void time_text(char *b, int n, float sec) {
    if (sec < 1.0f) snprintf(b, n, "%dms", (int)lroundf(sec * 1000)); else snprintf(b, n, "%.2fs", sec);
}
static void knob_text(Synth *s, int i, char *b, int n) {
    float k = s->K[i];
    Engine *E = s->eng[s->e];
    if (i < 4) { E->tone_text(i, k, b, n); return; }
    if (E->knob_text(i, k, b, n)) return;
    switch (i) {
    case 4: { float hz = 20.0f * exp2f(k * 10.0f); if (hz < 1000) snprintf(b, n, "%dHz", (int)hz); else snprintf(b, n, "%.1fk", hz / 1000); break; }
    case 8: time_text(b, n, 0.0008f * powf(10.0f / 0.0008f, k)); break;
    case 9: case 11: time_text(b, n, 0.005f * powf(3000.0f, k)); break;
    case 12: { float hz = 0.05f * powf(400.0f, k); if (hz < 1) snprintf(b, n, "%.2fHz", hz); else snprintf(b, n, "%.1fHz", hz); break; }
    case 15: { float g = 2.0f * k * k; if (g < 0.001f) snprintf(b, n, "-inf"); else { float db = 20.0f * log10f(g); if (fabsf(db) < 0.05f) db = 0; snprintf(b, n, "%+.1fdB", db); } break; }
    default: snprintf(b, n, "%d%%", (int)lroundf(k * 100));
    }
}

static void line_of(const char *txt, int want, char *b, int n) {   /* the want-th line of a \n-separated text */
    b[0] = 0;
    const char *p = txt;
    for (int i = 0; i < want && p; i++) { p = strchr(p, '\n'); if (p) p++; }
    if (!p) return;
    const char *e = strchr(p, '\n');
    int len = e ? (int)(e - p) : (int)strlen(p);
    if (len >= n) len = n - 1;
    memcpy(b, p, len); b[len] = 0;
}

static int get_param(void *p, const char *key, char *b, int n) {
    Synth *s = (Synth *)p;
    if (n < 2) return 0;
    b[0] = 0;
    size_t kl = strlen(key);
    bool disp = kl > 8 && !strcmp(key + kl - 8, "_display"), name = kl > 5 && !strcmp(key + kl - 5, "_name");
    char base[32];
    if (disp || name) { int bl = (int)kl - (disp ? 8 : 5); if (bl > 31) bl = 31; memcpy(base, key, bl); base[bl] = 0; key = base; }
    int ki = knob_idx(key);
    Engine *E = s->eng[s->e];
    if (ki >= 0) {
        if (name) { snprintf(b, n, "%s", ki < 4 ? E->tone_name(ki) : ki == 13 ? DEPTHNAME[(int)s->c->x[CX_LFODEST] % 5] : ROWNAME[ki - 4]); return 1; }
        if (disp) { knob_text(s, ki, b, n); return 1; }
        snprintf(b, n, "%.4f", s->K[ki]); return 1;
    }
    if (!strncmp(key, "kn", 2) && key[2] >= '1' && key[2] <= '9') {   /* knob names for the readouts */
        int i = atoi(key + 2) - 1; if (i < 0 || i > 15) return 0;
        snprintf(b, n, "%s", i < 4 ? E->tone_name(i) : i == 13 ? DEPTHNAME[(int)s->c->x[CX_LFODEST] % 5] : ROWNAME[i - 4]); return 1;
    }
    if (!strncmp(key, "kv", 2) && key[2] >= '1' && key[2] <= '9') { int i = atoi(key + 2) - 1; if (i < 0 || i > 15) return 0; knob_text(s, i, b, n); return 1; }
    if (!strcmp(key, "engine")) { if (disp) snprintf(b, n, "%s", ENG[s->e].name); else snprintf(b, n, "%d", s->e); return 1; }
    if (!strcmp(key, "cart")) { if (disp) snprintf(b, n, "%s", s->c->name); else snprintf(b, n, "%d", cart_base(s->e) + s->cart[s->e]); return 1; }
    if (!strcmp(key, "cart_in")) { snprintf(b, n, "%d", s->cart[s->e]); return 1; }
    if (!strcmp(key, "cart_tg")) { snprintf(b, n, "%d", s->e); return 1; }
    if (!strcmp(key, "cart_tf")) { snprintf(b, n, "%d", s->cart[s->e]); return 1; }
    if (!strcmp(key, "cartname")) { snprintf(b, n, "%s", s->c->name); return 1; }
    if (!strcmp(key, "cart_type")) { snprintf(b, n, "%s", s->c->type); return 1; }
    if (!strcmp(key, "cart_num")) { snprintf(b, n, "%d/%d", s->cart[s->e] + 1, ENG[s->e].n); return 1; }
    if (!strcmp(key, "engtitle")) { snprintf(b, n, "%s", ENG[s->e].title); return 1; }
    if (key[0] == 'c' && key[1] >= '1' && key[1] <= '6' && key[2] == 0) { line_of(s->c->desc, key[1] - '1', b, n); return 1; }
    if (key[0] == 'i' && key[1] >= '1' && key[1] <= '8' && key[2] == 0) { line_of(ENG[s->e].info, key[1] - '1', b, n); return 1; }
    if (!strcmp(key, "status")) {
        int r = __atomic_load_n(&s->bank->ready, __ATOMIC_ACQUIRE);
        bool need = s->e >= 4;
        if (need && r == 0) snprintf(b, n, "Loading the sample ROM...");
        else if (need && r < 0) snprintf(b, n, "ZSynthData/ROM/zrom.bin missing");
        else snprintf(b, n, "%s  -  %d carts  -  %d voices", ENG[s->e].name, ENG[s->e].n, E->voices_active());
        return 1;
    }
    if (!strcmp(key, "display_rev")) {
        int r = __atomic_load_n(&s->bank->ready, __ATOMIC_ACQUIRE);
        if (r != s->bank_seen) { s->bank_seen = r; s->rev++; }
        snprintf(b, n, "%u", s->rev); return 1;
    }
    if (!strcmp(key, "state")) {
        int o = snprintf(b, n, "ZS1|e=%d|c=", s->e);
        for (int i = 0; i < NENG && o < n; i++) o += snprintf(b + o, n - o, i ? ",%d" : "%d", s->cart[i]);
        if (o < n) o += snprintf(b + o, n - o, "|k=");
        for (int i = 0; i < NKNOB && o < n; i++) o += snprintf(b + o, n - o, i ? ",%.4f" : "%.4f", s->K[i]);
        return o < n ? 1 : 0;
    }
    if (!strncmp(key, "e_", 2) || !strcmp(key, "cart_prev") || !strcmp(key, "cart_next") || !strcmp(key, "reload") || !strcmp(key, "panic")) { snprintf(b, n, "0"); return 1; }
    return 0;
}

/* flush denormals to zero while rendering (decaying filters, resonators and reverb tails would otherwise crawl
 * through subnormal floats: many times slower on x86, and on ARM's VFP), restoring the host's setting after */
#if defined(__arm__)
static inline uint32_t ftz_on() { uint32_t o, n; __asm__ volatile("vmrs %0, fpscr" : "=r"(o)); n = o | (1u << 24); __asm__ volatile("vmsr fpscr, %0" : : "r"(n)); return o; }
static inline void ftz_off(uint32_t o) { __asm__ volatile("vmsr fpscr, %0" : : "r"(o)); }
#elif defined(__aarch64__)
static inline uint64_t ftz_on() { uint64_t o, n; __asm__ volatile("mrs %0, fpcr" : "=r"(o)); n = o | (1ull << 24); __asm__ volatile("msr fpcr, %0" : : "r"(n)); return o; }
static inline void ftz_off(uint64_t o) { __asm__ volatile("msr fpcr, %0" : : "r"(o)); }
#elif defined(__SSE__) || defined(__x86_64__)
#include <xmmintrin.h>
static inline unsigned ftz_on() { unsigned o = _mm_getcsr(); _mm_setcsr(o | 0x8040); return o; }
static inline void ftz_off(unsigned o) { _mm_setcsr(o); }
#else
static inline int ftz_on() { return 0; }
static inline void ftz_off(int) {}
#endif

static void render_ftz(void *p, int16_t *out, int frames);
static void render(void *p, int16_t *out, int frames) {
    auto o = ftz_on();
    render_ftz(p, out, frames);
    ftz_off(o);
}
static void render_ftz(void *p, int16_t *out, int frames) {
    Synth *s = (Synth *)p;
    float L[128], R[128];
    while (frames > 0) {
        int n = frames > 128 ? 128 : frames;
        memset(L, 0, sizeof(float) * n); memset(R, 0, sizeof(float) * n);
        Mods m = {s->bend, s->wheel, 0, s->bpm};
        s->eng[s->e]->render(L, R, n, m);
        const Cart *c = s->c;
        float space = s->K[14], sd = fmaxf(c->k[14], 0.05f), sc = space / sd;
        s->ch.run(L, R, n, c->x[CX_CHORUS], 0.35f + c->x[CX_CHORUS] * 0.5f, 0.6f);
        float dmix = clampf(c->x[CX_DLMIX] * sc, 0, 0.9f), rmix = clampf(c->x[CX_RVMIX] * sc, 0, 1.0f);
        if (c->x[CX_DLMIX] <= 0 && c->x[CX_RVMIX] <= 0) rmix = space * 0.6f;
        float beats = DLDIV[(int)c->x[CX_DLDIV] & 7];
        s->dl.run(L, R, n, dmix, c->x[CX_DLFB], beats * 60.0f / s->bpm);
        s->rv.run(L, R, n, rmix, c->x[CX_RVSIZE]);
        float g = 2.0f * s->K[15] * s->K[15] * c->level;
        for (int i = 0; i < n; i++) {
            float l = L[i] * g, r = R[i] * g;
            float pk = fmaxf(fabsf(l), fabsf(r));
            if (pk * s->lim > 0.95f) s->lim = 0.95f / pk; else s->lim += (1.0f - s->lim) * 0.0002f;   /* a peak limiter */
            l *= s->lim; r *= s->lim;
            int a = (int)lroundf(clampf(l, -1, 1) * 32767.0f), b = (int)lroundf(clampf(r, -1, 1) * 32767.0f);
            out[2 * i] = (int16_t)a; out[2 * i + 1] = (int16_t)b;
        }
        out += 2 * n; frames -= n;
    }
}

static const mpc_engine_t E = {create, destroy, midi, set_param, get_param, render, NULL, NULL};
extern "C" const mpc_engine_t *mpc_engine(void) { return &E; }

/* the keys a cart load changed, one per call (the wrapper tells the host, so the knobs follow) */
extern "C" int mpc_engine_changed(void *p, char *key, int len) {
    Synth *s = (Synth *)p;
    for (int i = 0; i < 18; i++) {
        if (s->changed & (1u << i)) {
            s->changed &= ~(1u << i);
            if (i == 0) snprintf(key, len, "engine");
            else if (i == 1) snprintf(key, len, "cart");
            else snprintf(key, len, "k%d", i - 1);
            return 1;
        }
    }
    return 0;
}
