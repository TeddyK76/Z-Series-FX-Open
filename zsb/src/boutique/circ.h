/* circ.h -- Z-Boutique 2.0's circuit kit, on top of dsp.h: the clipping elements, coupling and tone circuits, the
 * fuzz, amp and compressor stages, and the modulation, delay, spring and lo-fi blocks the new pedals are built from.
 * Everything is mono float at 44100 Hz and keeps its state in the caller's struct (calloc'd when a pedal is picked). */
#pragma once
#include "dsp.h"

/* ================================================================ clipping elements */
enum { CL_OPAMP, CL_SI, CL_SI_ASYM, CL_LED, CL_GE, CL_FET, CL_TUBE, CL_HARD, CL_NONE };
static inline float knee4(float x) { float x2 = x * x; return x / sqrtf(sqrtf(1.0f + x2 * x2)); }   /* a hard knee */
static inline float knee2(float x) { return x / sqrtf(1.0f + x * x); }                             /* a soft knee */
/* one clipping element: x in "volts" (1 is about where a silicon pair starts to conduct) */
static inline float clip_el(int type, float x) {
    switch (type) {
    case CL_SI: return knee4(x);                                       /* a silicon pair to ground: hard, symmetric */
    case CL_SI_ASYM: return x > 0 ? knee4(x) : 1.35f * knee4(x * 0.74f);   /* 1 diode one way, 2 the other */
    case CL_LED: return 1.8f * knee4(x * 0.555f);                       /* LEDs: louder, more open */
    case CL_GE: return x > 0 ? 0.62f * knee2(x * 1.6f) : 0.8f * knee2(x * 1.25f);   /* germanium: soft, early, lopsided */
    case CL_FET: { float y = knee2(x * 1.1f); return y + 0.12f * y * y; }    /* MOSFET: soft with even harmonics (od_run blocks the DC) */
    case CL_TUBE: return x > 0 ? sat(x) : 0.9f * knee2(x * 1.15f) - 0.02f * x;       /* a triode: soft, asymmetric */
    case CL_HARD: return clampf(x, -1.0f, 1.0f) * 0.85f + 0.15f * sat(x);
    case CL_NONE: return x;
    default: return sat(x);                                            /* the op-amp's own soft limit */
    }
}

/* ================================================================ small filters */
typedef struct { float z; } lp1_t;   /* one-pole low-pass by frequency (recomputed per block by the caller) */
static inline float lp1(lp1_t *s, float x, float a) { s->z += a * (x - s->z); return s->z; }
static inline float hp1(lp1_t *s, float x, float a) { s->z += a * (x - s->z); return x - s->z; }
#define AC(hz) op_coef(hz)
/* first-order allpass (phasers, vibes, springs): a = (tan - 1) / (tan + 1) of the break frequency */
typedef struct { float x1, y1; } ap1_t;
static inline float ap1(ap1_t *s, float x, float a) { float y = a * x + s->x1 - a * s->y1; s->x1 = x; s->y1 = y; return y; }
static inline float ap1_coef(float hz) { float t = tanf(PI_F * clampf(hz, 10.0f, SR * 0.45f) / SR); return (t - 1.0f) / (t + 1.0f); }

/* a passive treble-cut tone (TS-style tilt): t 0 dark .. 1 bright, around fc. Returns about unity at noon. */
typedef struct { lp1_t a; } tilt_t;
static inline float tilt(tilt_t *s, float x, float t, float ac) {
    float lo = lp1(&s->a, x, ac), hi = x - lo;
    return lo * (1.25f - 0.5f * t) + hi * (0.08f + 1.5f * t * t);
}
/* the big-muff tone stack: a low-pass and a high-pass blended, a mid scoop at noon. mid: 0 scooped .. 1 flat */
typedef struct { lp1_t l1, l2, h1; } muff_t;
static inline float muff_tone(muff_t *s, float x, float t, float mid) {
    float lo = lp1(&s->l2, lp1(&s->l1, x, 0.072f), 0.09f);   /* ~500 Hz, two poles */
    float hi = hp1(&s->h1, x, 0.14f);                        /* ~1.1 kHz */
    float sc = (1.0f - mid) * 1.0f;
    return (lo * (1.0f - t) * 1.25f + hi * t * 1.05f) * (1.0f - 0.25f * sc) + x * mid * 0.55f;
}
/* an active three-band (Baxandall shelves and a peaking mid), set per block */
typedef struct { bq_t b, m, t; bqc_t cb, cm, ct; } eq3_t;
static inline void eq3_set(eq3_t *e, float bass_db, float bf, float mid_db, float mf, float mq, float tre_db, float tf) {
    bq_ls(&e->cb, bf, bass_db); bq_peak(&e->cm, mf, mq, mid_db); bq_hs(&e->ct, tf, tre_db);
}
static inline float eq3(eq3_t *e, float x) { return bq_run(&e->t, &e->ct, bq_run(&e->m, &e->cm, bq_run(&e->b, &e->cb, x))); }
/* knob (0..1) to dB, centred */
static inline float kdb(float k, float range) { return (k - 0.5f) * 2.0f * range; }
/* an audio-taper output level: 0 silent, ~unity at about 0.6, +12 dB at the end */
static inline float vol_taper(float k) {   /* the first 60% an audio taper, then a gentler rise to about +6 dB */
    return k < 0.6f ? 3.98f * k * k * k + 0.25f * k * k : 0.95f + (k - 0.6f) * 2.4f;
}

/* ================================================================ the overdrive stage
 * the gain applies above "split" Hz (the TS feedback leg); below it the gain is "low" times that (1/g keeps bass at
 * unity). Then the clipping element, then a fixed low-pass (the cap across the clipper). */
typedef struct { lp1_t hp_in, split, post, post2, dc; } od_t;
typedef struct { float hp_in, split, low, gmin, gmax, post; int clip; float drive_in; } odv_t;
static inline float od_run(od_t *s, const odv_t *v, float x, float g, const float k[3]) {
    /* k[]: per-block coefficients: hp_in, split, post */
    float y = hp1(&s->hp_in, x, k[0]);
    float lo = lp1(&s->split, y, k[1]), hi = y - lo;
    float bass = v->low >= 1.0f ? 1.0f : 1.0f + (g - 1.0f) * v->low;
    float d = (lo * bass + hi * g) * v->drive_in;
    d = clip_el(v->clip, d);
    d = lp1(&s->post2, lp1(&s->post, d, k[2]), k[2] * 1.4f > 1 ? 1 : k[2] * 1.4f);
    return hp1(&s->dc, d, 0.0012f);
}
static inline float od_gain(const odv_t *v, float k01) { return expmap(v->gmin, v->gmax, k01); }
static inline void od_coefs(const odv_t *v, float k[3]) { k[0] = AC(v->hp_in); k[1] = AC(v->split > 0 ? v->split : 20.0f); k[2] = AC(v->post); }
/* the overall level after clipping, so one knob setting means about the same loudness across voices */
static inline float od_norm(int clip) { return clip == CL_GE ? 1.5f : clip == CL_LED ? 0.6f : clip == CL_NONE ? 0.5f : clip == CL_OPAMP ? 0.95f : 1.0f; }

/* ================================================================ a tube-amp stage chain (amp-in-a-box pedals) */
typedef struct { lp1_t cpl, mill; float bias; } tstage_t;
static inline float tstage(tstage_t *s, float x, float g, float ac_cpl, float ac_mill, float bias) {
    float y = hp1(&s->cpl, x, ac_cpl);          /* the coupling cap */
    y = lp1(&s->mill, y, ac_mill);              /* the Miller roll-off */
    y = g * y + bias;
    return clip_el(CL_TUBE, y) - clip_el(CL_TUBE, bias);
}

/* ================================================================ fuzz stages */
/* a two-transistor fuzz (Fuzz-Face family): big gain into a lopsided soft clip, the bias (0.5 = right) moving the
 * clip point; low bias starves it into a gated sputter. Cleans up as the input drops (guitar volume). */
typedef struct { lp1_t hp, lp, dc; env_t e; } ff_t;
static inline float ffuzz(ff_t *s, float x, float g, float bias, int ge, float ac_hp, float ac_lp) {
    float y = hp1(&s->hp, x, ac_hp);
    float b = (bias - 0.5f) * 1.2f;
    float d = g * y + b;
    float o = ge ? (d > 0 ? 0.7f * knee2(d * 1.3f) : 0.95f * knee2(d * 0.85f)) : (d > 0 ? knee4(d) : 0.9f * knee4(d * 0.8f));
    o -= ge ? (b > 0 ? 0.7f * knee2(b * 1.3f) : 0.95f * knee2(b * 0.85f)) : (b > 0 ? knee4(b) : 0.9f * knee4(b * 0.8f));
    float e = env_run(&s->e, y, 0.02f, 0.0004f);
    if (bias < 0.35f) { float gate = clampf((e - (0.35f - bias) * 0.08f) * 60.0f, 0, 1); o *= gate; }
    o = hp1(&s->dc, o, 0.0005f);
    return lp1(&s->lp, o, ac_lp);
}
/* a big-muff gain stage: coupling high-pass, gain, a diode pair in the feedback, a cap low-pass */
typedef struct { lp1_t hp, lp; } mst_t;
static inline float muff_stage(mst_t *s, float x, float g, float ac_hp, float ac_lp, int clip) {
    return lp1(&s->lp, clip_el(clip, g * hp1(&s->hp, x, ac_hp)), ac_lp);
}
/* a full-wave rectifier octave up (the octave-fuzz trick), with its own DC block */
typedef struct { lp1_t dc; } oct_t;
static inline float oct_up(oct_t *s, float x) { return hp1(&s->dc, fabsf(x) * 1.6f, 0.002f); }
/* a flip-flop octave down: a square at half the input's zero-crossing rate, shaped by the input's envelope */
typedef struct { lp1_t lp; int st, arm; float y; env_t e; } odn_t;
static inline float oct_down(odn_t *s, float x, int steps) {
    float f = lp1(&s->lp, x, 0.05f);
    float e = env_run(&s->e, f, 0.01f, 0.0008f), th = e * 0.2f + 1e-4f;
    if (!s->arm && f < -th) s->arm = 1;
    if (s->arm && f > th) { s->arm = 0; s->st = (s->st + 1) % (2 << (steps - 1)); }
    float sq = s->st < (1 << (steps - 1)) ? 1.0f : -1.0f;
    s->y += 0.2f * (sq - s->y);
    return s->y * e * 2.5f;
}
/* a noise gate (attack fast, release by "rel" coefficient), threshold in linear units */
typedef struct { env_t e; float g; } gate_t;
static inline float gate_run(gate_t *s, float x, float detect, float th, float rel) {
    float e = env_run(&s->e, detect, 0.05f, 0.002f);
    float t = e > th ? 1.0f : 0.0f;
    s->g += (t > s->g ? 0.02f : rel) * (t - s->g);
    return x * s->g;
}

/* ================================================================ compressors */
/* a feed-forward compressor in the log domain: threshold dB, ratio, knee dB, attack/release coefficients */
typedef struct { float env, gr; } comp_t;
static inline float comp_gain(comp_t *s, float detect, float th_db, float ratio, float knee, float att, float rel) {
    float lv = fabsf(detect);
    s->env += (lv > s->env ? att : rel) * (lv - s->env);
    float db = 20.0f * log10f(s->env + 1e-9f), over = db - th_db, red;
    if (over <= -knee * 0.5f) red = 0;
    else if (over >= knee * 0.5f) red = over * (1.0f - 1.0f / ratio);
    else { float t = over + knee * 0.5f; red = (1.0f - 1.0f / ratio) * t * t / (2.0f * knee); }
    s->gr = red;
    return db2g(-red);
}
/* an optical cell: attack ~10 ms, a release that slows the longer it was compressed */
typedef struct { float env, mem; } opto_t;
static inline float opto_gain(opto_t *s, float detect, float amount) {
    float lv = fabsf(detect) * amount;
    float rel = 0.00012f + 0.0006f * (1.0f - s->mem);
    s->env += (lv > s->env ? 0.0025f : rel) * (lv - s->env);
    s->mem += 0.00002f * (clampf(s->env * 4.0f, 0, 1) - s->mem);
    return 1.0f / (1.0f + 3.5f * s->env);
}

/* ================================================================ modulation */
/* a modulated short delay (chorus, vibrato, flanger): 4096 samples (93 ms) */
#define MD_LEN 4096
typedef struct { float b[MD_LEN]; uint32_t w; } md_t;
static inline void md_push(md_t *m, float x) { m->b[m->w & (MD_LEN - 1)] = x; m->w++; }
static inline float md_read(const md_t *m, float t) {
    t = clampf(t, 1.0f, MD_LEN - 3.0f);
    uint32_t i = (uint32_t)t; float f = t - (float)i;
    float a = m->b[(m->w - i) & (MD_LEN - 1)], b = m->b[(m->w - i - 1) & (MD_LEN - 1)];
    return a + (b - a) * f;
}
/* an N-stage phaser: every stage swept together; returns the wet (allpassed) signal */
typedef struct { ap1_t s[12]; float fb; } phz_t;
static inline float phaser(phz_t *p, float x, int stages, float a, float fbk) {
    float y = x + p->fb * fbk;
    for (int i = 0; i < stages; i++) y = ap1(&p->s[i], y, a);
    p->fb = y;
    return y;
}
/* the vibe: four stages, each at its own break (the photocells don't match), driven by a lamp that is slow to turn
 * off: lfo -1..1 in, returns the wet path */
typedef struct { ap1_t s[4]; float lamp; } vibe_t;
static inline float vibe(vibe_t *v, float x, float lfo, float depth) {
    float tgt = 0.5f + 0.5f * lfo;
    v->lamp += (tgt > v->lamp ? 0.02f : 0.006f) * (tgt - v->lamp);
    float l = v->lamp * v->lamp;
    static const float BR[4] = {1.0f, 2.6f, 6.2f, 16.0f};
    float y = x;
    for (int i = 0; i < 4; i++) {
        float hz = BR[i] * (60.0f + 900.0f * l * depth + 40.0f * (1.0f - depth));
        y = ap1(&v->s[i], y, ap1_coef(hz));
    }
    return y;
}
/* a tremolo shape: 0 sine, 1 triangle, 2 square (soft), 3 opto (lopsided, smooth); returns gain 1-depth .. 1 */
static inline float trem_gain(float ph, int shape, float depth) {
    float l;
    switch (shape) {
    case 1: l = tri01(ph); break;
    case 2: l = sat(fsin01(ph) * 5.0f) * 1.004f; break;
    case 3: { float s = 0.5f + 0.5f * fsin01(ph); l = 2.0f * s * s * (1.5f - 0.5f * s) - 1.0f; break; }
    default: l = fsin01(ph);
    }
    return 1.0f - depth * (0.5f + 0.5f * l);
}
/* an envelope-swept state-variable filter (auto-wah): returns LP/BP/HP picked by mode */
typedef struct { svf_t f; svfc_t c; env_t e; int cnt; } ewah_t;
static inline float ewah(ewah_t *w, float x, float detect, float base_hz, float range_oct, float sens, float q, int mode, int down) {
    float e = env_run(&w->e, detect * sens, 0.02f, 0.0006f);
    if (--w->cnt <= 0) {
        w->cnt = 8;
        float o = clampf(e * 6.0f, 0, 1) * range_oct;
        svf_set(&w->c, clampf(base_hz * powf(2.0f, down ? -o : o), 40, 12000), q);
    }
    return svf_mode(&w->f, &w->c, x, mode);
}

/* ================================================================ delays */
#define DLY_LEN 131072   /* 2.97 s */
typedef struct { float b[DLY_LEN]; uint32_t w; } dly_t;
static inline void dly_push(dly_t *d, float x) { d->b[d->w & (DLY_LEN - 1)] = x; d->w++; }
static inline float dly_read(const dly_t *d, float t) {
    t = clampf(t, 1.0f, DLY_LEN - 4.0f);
    uint32_t i = (uint32_t)t; float f = t - (float)i;
    /* 4-point cubic: the tape and BBD delays sweep their time and want no zipper or dullness */
    float y0 = d->b[(d->w - i + 1) & (DLY_LEN - 1)], y1 = d->b[(d->w - i) & (DLY_LEN - 1)];
    float y2 = d->b[(d->w - i - 1) & (DLY_LEN - 1)], y3 = d->b[(d->w - i - 2) & (DLY_LEN - 1)];
    float c1 = 0.5f * (y2 - y0), c2 = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3, c3 = 0.5f * (y3 - y0) + 1.5f * (y1 - y2);
    return ((c3 * f + c2) * f + c1) * f + y1;
}
/* a delay time that glides to its target like a tape motor or a BBD clock (no clicks when the knob moves) */
static inline float glide_to(float *cur, float tgt, float rate) { *cur += rate * (tgt - *cur); return *cur; }
/* the repeat colour of a bucket-brigade line: darker the longer the time (the clock drops), a little soft clipping */
typedef struct { lp1_t a, b; lp1_t h; } bbd_t;
static inline float bbd_color(bbd_t *s, float x, float time_ms) {
    float fc = clampf(9000.0f * powf(60.0f / clampf(time_ms, 20, 1500), 0.55f), 1400.0f, 9000.0f);
    float a = AC(fc);
    return hp1(&s->h, lp1(&s->b, lp1(&s->a, sat(x * 1.1f) / 1.1f, a), a), 0.005f);
}
/* tape: wow (slow, lopsided) and flutter (fast) in samples, and the head's soft saturation and bandwidth */
typedef struct { float wph, fph; rnd_t r; lp1_t lp, hp; } tape_t;
static inline float tape_mod(tape_t *t, float wow, float flutter, uint32_t *seed) {
    t->wph += 0.55f / SR; if (t->wph >= 1) t->wph -= 1;
    t->fph += 6.3f / SR; if (t->fph >= 1) t->fph -= 1;
    float w = fsin01(t->wph); w = w + 0.35f * w * w;   /* lopsided */
    return wow * 45.0f * w + flutter * 5.0f * fsin01(t->fph) + wow * 12.0f * rnd_run(&t->r, 1.7f, 0.9f, seed);
}
static inline float tape_color(tape_t *t, float x, float drive, float bw_hz) {
    float y = sat(x * drive) / (drive > 1 ? sqrtf(drive) : 1.0f);
    y = lp1(&t->lp, y, AC(bw_hz));
    return hp1(&t->hp, y, AC(70.0f));
}

/* ================================================================ springs: three springs of a long tank, each a delay
 * loop with a dispersive allpass chain in it (the drip and chirp) */
#define SPR_LEN 4096
typedef struct { float b[3][SPR_LEN]; uint32_t w; ap1_t ch[3][10]; lp1_t lp[3], hp[3]; float mph; } spring_t;
static inline void spring_run(spring_t *s, float x, float decay, float tone, float *yl, float *yr) {
    static const float LEN[3] = {1531, 1873, 2213};
    float ac_lp = AC(1800.0f + 4200.0f * tone), o[3];
    s->mph += 0.7f / SR; if (s->mph >= 1) s->mph -= 1;
    float g = 0.55f + 0.42f * decay;
    for (int k = 0; k < 3; k++) {
        float t = LEN[k] + 6.0f * fsin01(s->mph + k * 0.33f);
        uint32_t ti = (uint32_t)t; float f = t - (float)ti;
        float a = s->b[k][(s->w - ti) & (SPR_LEN - 1)], b = s->b[k][(s->w - ti - 1) & (SPR_LEN - 1)];
        float v = a + (b - a) * f;
        o[k] = v;
        float y = x * 0.6f + v * g;
        for (int i = 0; i < 10; i++) y = ap1(&s->ch[k][i], y, 0.62f);
        y = lp1(&s->lp[k], y, ac_lp);
        y = hp1(&s->hp[k], y, 0.012f);
        s->b[k][s->w & (SPR_LEN - 1)] = sat(y);
    }
    s->w++;
    *yl = (o[0] + 0.6f * o[1]) * 0.7f; *yr = (o[2] + 0.6f * o[1]) * 0.7f;
}

/* ================================================================ lo-fi */
static inline float crush(float x, float bits) { float q = powf(2.0f, bits - 1.0f); return floorf(x * q + 0.5f) / q; }
typedef struct { float ph, hold; } srr_t;
static inline float srr(srr_t *s, float x, float hz) {   /* sample-rate reduction: hold at hz */
    s->ph += hz / SR;
    if (s->ph >= 1.0f) { s->ph -= floorf(s->ph); s->hold = x; }
    return s->hold;
}
/* a ring modulator carrier */
static inline float ring(float x, float *ph, float hz, int shape) {
    *ph += hz / SR; if (*ph >= 1.0f) *ph -= 1.0f;
    float c = shape ? (*ph < 0.5f ? 1.0f : -1.0f) * 0.8f : fsin01(*ph);
    return x * c;
}
/* a hiss that follows the playing: full while there is signal, gone a couple of seconds after it stops */
typedef struct { float e; } hissg_t;
static inline float hiss_gate(hissg_t *h, float x) { float a = fabsf(x); h->e += (a > h->e ? 0.01f : 0.00003f) * (a - h->e); return clampf(h->e * 80.0f, 0, 1); }
/* stereo helpers */
static inline float mono(const float *L, const float *R, int i) { return 0.5f * (L[i] + R[i]); }
/* tempo from a BPM knob or the MPC: returns samples per beat */
static inline float beat_samples(const zb_ctx_t *c, float bpm_knob, int sync) {
    float bpm = sync && c->host_bpm > 20 ? c->host_bpm : bpm_knob;
    return SR * 60.0f / clampf(bpm, 20, 400);
}
