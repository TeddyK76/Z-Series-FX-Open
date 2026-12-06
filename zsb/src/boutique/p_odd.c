/* p_odd.c -- Z-Boutique 2.0's synths, pitch pedals, lo-fi machines, a granular delay, a sustainer and two
 * compressors. Control indices follow tools/boutique/pedals2.py. */
#include "zb.h"
#include "circ.h"

#define IMPL(name) const zb_impl_t ZBI_##name = {sizeof(name##_t), name##_init, name##_run}
#define NOINIT(name) static void name##_init(void *st, zb_ctx_t *c) { (void)st; (void)c; }

/* ============================================================ Bitrot (PLL guitar synth) */
typedef struct { trk_t trk; env_t e; float f0, ph[3], vph; int sc; lp1_t lp; } datacorrupter_t;
NOINIT(datacorrupter)
static void datacorrupter_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    datacorrupter_t *s = st;
    static const float INT[8] = {0, 3, 4, 7, 8, 12, 19, 24};
    float sub = zv(c, 0), root = zv(c, 1), osc = zv(c, 2), dry = zv(c, 7);
    int div = zo(c, 3) + 2; float mul = powf(2.0f, INT[zo(c, 4)] / 12.0f);
    float gl = zv(c, 5); int vib = zo(c, 6);
    float glide = vib ? 0.02f : expmap(0.03f, 0.00003f, gl), al = AC(5000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float hz = trk_run(&s->trk, x * 4.0f);
        float e = env_run(&s->e, x, 0.01f, 0.0005f), gate = clampf((e - 0.003f) * 40.0f, 0, 1);
        if (hz > 0) { if (s->f0 <= 0) s->f0 = hz; s->f0 += (hz - s->f0) * glide; }
        float y = 0;
        if (s->f0 > 0 && gate > 0) {
            float v = 1.0f;
            if (vib) { s->vph += (1.0f + 8.0f * gl) / SR; if (s->vph >= 1) s->vph -= 1; v = 1.0f + 0.02f * fsin01(s->vph); }
            float f[3] = {s->f0 * v, s->f0 * v / (float)div, s->f0 * v * mul};
            float lv[3] = {root, sub, osc};
            for (int k = 0; k < 3; k++) {
                float dt = clampf(f[k] / SR, 0, 0.45f);
                s->ph[k] += dt; if (s->ph[k] >= 1) s->ph[k] -= 1;
                y += osc_sqr(s->ph[k], dt) * lv[k];
            }
            y *= 0.22f * gate * clampf(e * 6.0f, 0.3f, 1.0f);
        }
        L[i] = R[i] = lp1(&s->lp, y, al) + x * dry * 1.2f;
    }
}
IMPL(datacorrupter);

/* ============================================================ Pipeworks (polyphonic organ) */
typedef struct { ps_t dn, up; md_t ch; float ph; lp1_t t, lo; } organizer_t;
NOINIT(organizer)
static void organizer_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    organizer_t *s = st;
    float dry = zv(c, 0), lo = zv(c, 1), hi = zv(c, 2), at = AC(expmap(800, 9000, zv(c, 3))), ch = zv(c, 4);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float d = ps_run(&s->dn, x, 0.5f, 2400), u = ps_run(&s->up, x, 2.0f, 1200);
        float y = lp1(&s->t, x * dry + d * lo * 1.2f + u * hi, at);
        md_push(&s->ch, y);
        s->ph += 5.5f / SR; if (s->ph >= 1) s->ph -= 1;   /* the organ's scanner vibrato-chorus */
        float w = md_read(&s->ch, ms2s(2.0f) + ms2s(1.2f) * fsin01(s->ph));
        L[i] = y * (1 - 0.5f * ch) + w * ch * 0.7f; R[i] = y * (1 - 0.5f * ch) + md_read(&s->ch, ms2s(2.6f) - ms2s(1.2f) * fsin01(s->ph)) * ch * 0.7f;
    }
}
IMPL(organizer);

/* ============================================================ Nibble (bit crusher + sample-rate sequencer) */
typedef struct { srr_t sr; svf_t f; svfc_t fc; dly_t *nil; md_t st; float seqph, last_tap; int step, scnt; uint32_t seed; float steps[8]; } ottobit_t;
static void ottobit_init(void *st, zb_ctx_t *c) {
    (void)c; ottobit_t *s = st; s->seed = 0x0b17u;
    static const float S[8] = {1.0f, 0.5f, 0.75f, 0.25f, 1.0f, 0.4f, 0.6f, 0.15f};
    for (int i = 0; i < 8; i++) s->steps[i] = S[i];
}
static void ottobit_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    ottobit_t *s = st;
    float rate = zv(c, 0), bits = 2.0f + 14.0f * zv(c, 2), stut = zv(c, 3), seq = zv(c, 4);
    float dry, wet; mix_law(zv(c, 5), &dry, &wet);
    svf_set(&s->fc, expmap(300, 16000, zv(c, 1)), 0.9f);
    float bpm = c->host_bpm > 20 ? c->host_bpm : 120.0f, stepn = SR * 60.0f / bpm / 4.0f;   /* sixteenths */
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (++s->scnt >= (int)stepn) { s->scnt = 0; s->step = (s->step + 1) & 7; }
        float r = rate * (1.0f - seq * (1.0f - s->steps[s->step]));
        float hz = expmap(400, 44100, r);
        float y = crush(srr(&s->sr, x, hz), bits);
        md_push(&s->st, y);
        if (stut > 0.02f && (s->scnt % (int)(stepn / 2 + 1)) < (int)(stepn * 0.5f * stut) && (s->step & 1))
            y = md_read(&s->st, stepn * 0.5f > MD_LEN - 4 ? MD_LEN - 4 : stepn * 0.5f);   /* stutter: repeats the last half step */
        y = svf_lp(&s->f, &s->fc, y);
        L[i] = R[i] = x * dry + y * wet;
    }
}
IMPL(ottobit);

/* ============================================================ Dusty Junk (lo-fi vibe + comp) */
typedef struct { md_t m; float ph; lp1_t a, b, hp; comp_t cp; uint32_t seed; hissg_t hg; } lofijunky_t;
static void lofijunky_init(void *st, zb_ctx_t *c) { (void)c; ((lofijunky_t *)st)->seed = 0x10f1u; }
static void lofijunky_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    lofijunky_t *s = st;
    float lf = zv(c, 0), dep = zv(c, 1), spd = expmap(0.2f, 6.0f, zv(c, 2)), cmp = zv(c, 3), bl = zv(c, 4); int cho = zo(c, 5);
    float bw = AC(expmap(9000, 1200, lf)), att = AC(400), rel = AC(5);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float g = comp_gain(&s->cp, x, -24.0f - 10.0f * cmp, 1.0f + 9.0f * cmp, 6, att, rel);
        float y = x * g * (1.0f + 4.0f * cmp);
        y = hp1(&s->hp, lp1(&s->b, lp1(&s->a, y, bw), bw), AC(150 + 250 * lf));
        md_push(&s->m, y);
        s->ph += spd / SR; if (s->ph >= 1) s->ph -= 1;
        float w = md_read(&s->m, ms2s(3.0f) + ms2s(4.5f) * dep * (0.5f + 0.5f * fsin01(s->ph)));
        w += 0.0015f * lf * frand(&s->seed) * hiss_gate(&s->hg, x);
        float wet = cho ? 0.5f * (y + w) : w;
        L[i] = R[i] = x * (1 - bl) + wet * bl * 1.2f;
    }
}
IMPL(lofijunky);

/* ============================================================ Grain Field (granular delay) */
#define NGR 6
typedef struct { float pos, inc, age, len, amp; int on; } grain_t;
typedef struct { dly_t d; grain_t g[NGR]; float spawn; uint32_t seed; lp1_t lp; } particle_t;
static void particle_init(void *st, zb_ctx_t *c) { (void)c; ((particle_t *)st)->seed = 0x9a1u; }
static void particle_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    particle_t *s = st;
    float dly = ms2s(zv(c, 0)), fb = zv(c, 1) * 0.9f, gsz = ms2s(20 + 280 * zv(c, 3)), ch = zv(c, 4); int m = zo(c, 5);
    float dry, wet; mix_law(zv(c, 2), &dry, &wet);
    float rate = (m == 4 ? 60.0f : 12.0f) * (0.3f + ch) / (gsz / SR * 8.0f + 0.2f);   /* grains per second */
    int frz = c->fs[0];
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        s->spawn += rate / SR;
        if (s->spawn >= 1.0f) {
            s->spawn -= 1.0f;
            for (int k = 0; k < NGR; k++) if (!s->g[k].on) {
                grain_t *g = &s->g[k];
                float inc = m == 1 ? -1.0f : m == 2 ? 2.0f : m == 3 ? 0.5f : 1.0f;
                if (m == 5) inc = 1.0f;
                g->on = 1; g->age = 0; g->len = gsz * (m == 5 ? 0.3f : 1.0f); g->inc = inc;
                g->pos = dly + gsz * (inc > 1 ? 1.2f : 0.2f) + ch * urand(&s->seed) * dly * 0.5f;
                if (inc < 0) g->pos = dly;   /* reverse grains start near and walk back */
                g->amp = 0.5f + 0.5f * urand(&s->seed);
                break;
            }
        }
        float y = 0;
        for (int k = 0; k < NGR; k++) if (s->g[k].on) {
            grain_t *g = &s->g[k];
            float ph = g->age / g->len, win = fsin01(ph * 0.5f); win *= win;
            y += dly_read(&s->d, g->pos) * win * g->amp;
            g->pos += 1.0f - g->inc;   /* the write head moves 1 a sample; the grain plays at inc */
            if (g->pos < 2) g->pos = 2;
            if (++g->age >= g->len) g->on = 0;
        }
        y *= 0.55f;
        if (!frz) dly_push(&s->d, x + y * fb); else dly_push(&s->d, dly_read(&s->d, dly + gsz * 2));
        L[i] = R[i] = x * dry + lp1(&s->lp, y, 0.6f) * wet;
    }
}
IMPL(particle);

/* ============================================================ Pedal Point (sustain pedal) */
typedef struct { md_t m; float held[2][4096]; int len, rp, was; float lvl, ph; } plus_t;
NOINIT(plus)
static void plus_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    plus_t *s = st;
    float sus = zv(c, 0), tail = zv(c, 1), rise = zv(c, 2), bl = zv(c, 3);
    int on = c->fs[0];
    if (on && !s->was) {   /* stomp: catch the last 90 ms and loop it smoothly as two crossfaded copies */
        s->len = 4000;
        for (int k = 0; k < s->len; k++) s->held[0][k] = md_read(&s->m, (float)(s->len - k));
        s->rp = 0; s->lvl = 0;
    }
    s->was = on;
    float up = AC(1.0f / (0.02f + 2.0f * rise)), dn = AC(1.0f / (0.05f + 4.0f * tail));
    float decay = 1.0f - expmap(0.00003f, 0.0000005f, sus);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        md_push(&s->m, x);
        if (on) s->lvl += up * (1.0f - s->lvl), s->lvl *= decay; else s->lvl -= dn * s->lvl;
        float y = 0;
        if (s->len && s->lvl > 1e-4f) {
            int a = s->rp, b = (s->rp + s->len / 2) % s->len;
            float pa = (float)a / s->len, w = fsin01(pa * 0.5f); w *= w;
            y = (s->held[0][a] * w + s->held[0][b] * (1 - w)) * s->lvl;
            if (++s->rp >= s->len) s->rp = 0;
        }
        L[i] = x * (1.0f - 0.5f * bl) + y * bl * 1.8f; R[i] = L[i];
    }
}
IMPL(plus);

/* ============================================================ Automaton (8-bit octave) */
typedef struct { ps_t p; srr_t sr; odn_t od; } robot_t;
NOINIT(robot)
static void robot_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    robot_t *s = st;
    static const float OCT[4] = {0.25f, 0.5f, 2.0f, 4.0f};
    float out = vol_taper(zv(c, 0)) * 1.6f, cr = zv(c, 3); int o = zo(c, 2);
    float dry, wet; mix_eqp(zv(c, 1), &dry, &wet);
    float bits = 12.0f - 9.0f * cr, hz = expmap(22000, 3000, cr);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        float y = o < 2 ? oct_down(&s->od, x, o == 0 ? 2 : 1) * 0.6f + ps_run(&s->p, x, OCT[o], 2400) * 0.5f : ps_run(&s->p, x, OCT[o], 900);
        y = crush(srr(&s->sr, y, hz), bits);
        L[i] = R[i] = (x * dry + y * wet * 1.2f) * out;
    }
}
IMPL(robot);

/* ============================================================ Westcoast 76 (FET compressor) */
typedef struct { comp_t cp; lp1_t col; } cali76_t;
NOINIT(cali76)
static void cali76_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    cali76_t *s = st;
    static const float RA[4] = {4, 8, 12, 20};
    float in = db2g(-6 + 30 * zv(c, 0)), out = db2g(-24 + 30 * zv(c, 1)), ratio = RA[zo(c, 5)], dry = zv(c, 4);
    float att = AC(expmap(60, 4000, zv(c, 2))), rel = AC(expmap(1.5f, 25, zv(c, 3)));
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i), xi = x * in;
        float g = comp_gain(&s->cp, xi, -18, ratio, 2, att, rel);
        float y = xi * g;
        y = y + 0.06f * y * y;   /* the FET's colour */
        L[i] = R[i] = (y * out + x * dry) ;
    }
}
IMPL(cali76);

/* ============================================================ Squeezebox (OTA compressor) */
typedef struct { comp_t cp; tilt_t t; lp1_t pu; } compplus_t;
NOINIT(compplus)
static void compplus_run(void *st, zb_ctx_t *c, float *L, float *R, int n) {
    compplus_t *s = st;
    float sus = zv(c, 1), bl = zv(c, 2), tn = zv(c, 3), out = vol_taper(zv(c, 0)) * 1.8f; int hb = zo(c, 4);
    float th = -14 - 30 * sus, mk = db2g(-th * 0.55f), att = AC(150), rel = AC(3), ta = AC(1500), ap = AC(2000);
    for (int i = 0; i < n; i++) {
        float x = mono(L, R, i);
        if (!hb) x += 0.3f * hp1(&s->pu, x, ap);   /* single coils: a little more top into it */
        float g = comp_gain(&s->cp, x, th, 6.0f, 3, att, rel);
        float y = sat(x * g * mk);
        L[i] = R[i] = tilt(&s->t, y * bl + x * (1 - bl), tn, ta) * out;
    }
}
IMPL(compplus);
