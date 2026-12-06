/* fx40.inc -- 4.0's kernels (included by fx.c, after the 3.x kernels). The modules of tools/modules40.py:
 * channel strips and preamps (STRIP), studio dynamics (DYN), tape machines (TAPE), sampler colour and vintage
 * treatments (RETRO), a ten-mode distortion with body (SCREAM), the IR reverb (IRVERB), synth filters (FILTER2),
 * Tetrachrome and Terrarium (CHROMA, COSMOS: src/u_chroma.c, src/u_terra.c) and the artist rigs (RIG).
 * All original DSP, written for this plugin: biquads and one-poles, feed-forward compressors with smooth knees,
 * memoryless clippers, short modulated delay lines and an 8-line feedback delay network. Guitar rigs run mono and
 * widen at the end (half the work of a stereo rig). Knobs are read in physical units through their format. */
#include "u_units.h"

/* ------------------------------------------------------------------ knob values in physical units */
static float optnum(const char *opts, int v) {
    const char *p = opts;
    for (int i = 0; i < v && p; i++) { p = strchr(p, '|'); if (p) p++; }
    if (!p) return 0.0f;
    char *e; float x = strtof(p, &e);
    if (e == p) return 0.0f;
    if (*e == 'k') x *= 1000.0f;
    return x;
}
static float kphys(const fxp_t *p, float n, int raw) {
    switch (p->fmt) {
    case F_OPTS: return optnum(p->opts, raw);
    case F_DBC: return (n - 0.5f) * 2.0f * p->lo;
    case F_HZ: case F_MS: return p->lo * fast_exp2(n * fast_log2(p->hi / p->lo));
    case F_PCT: case F_LVL: return n * (float)p->max * 0.01f;
    case F_DB: case F_RATIO: case F_X: return p->lo + (p->hi - p->lo) * n;
    default: return (float)raw;
    }
}
/* role -> physical value (smoothed), d when the effect has no such knob */
static float rv(const slot_t *s, int r, float d) {
    if (s->ri[r] < 0) return d;
    int k = s->ri[r];
    const fxp_t *p = &FX[s->type].p[k];
    float n = s->sv_ok ? s->sv[k] : (p->max ? (float)s->raw[k] / p->max : 0.0f);
    return kphys(p, n, s->raw[k]);
}
#define ro(s, r, d) pr(s, r, d)   /* a choice knob's index */

/* the knob's text when its format says how (generic for every 4.0 module) */
static int fmt_text(const fxp_t *p, int v, char *o, int len) {
    if (!p->fmt) return 0;
    float n = p->max ? (float)v / p->max : 0.0f, x = kphys(p, n, v);
    switch (p->fmt) {
    case F_OPTS: {
        const char *a = p->opts; for (int i = 0; i < v && a; i++) { a = strchr(a, '|'); if (a) a++; }
        if (!a) { snprintf(o, len, "%d", v); return 1; }
        const char *b = strchr(a, '|'); int l = b ? (int)(b - a) : (int)strlen(a);
        snprintf(o, len, "%.*s", l, a); return 1;
    }
    case F_DBC: case F_DB:
        if (fabsf(x) < 0.05f) snprintf(o, len, "0dB");
        else if (fabsf(x) >= 9.95f) snprintf(o, len, "%+ddB", (int)lrintf(x));
        else snprintf(o, len, "%+.1fdB", x);
        return 1;
    case F_HZ:
        if (x < 10.0f) snprintf(o, len, "%.2fHz", x);
        else if (x < 1000.0f) snprintf(o, len, "%dHz", (int)lrintf(x));
        else snprintf(o, len, "%.1fk", x / 1000.0f);
        return 1;
    case F_MS:
        if (x < 10.0f) snprintf(o, len, "%.1fms", x);
        else if (x < 1000.0f) snprintf(o, len, "%dms", (int)lrintf(x));
        else snprintf(o, len, "%.2fs", x / 1000.0f);
        return 1;
    case F_PCT: snprintf(o, len, "%d%%", (int)lrintf(x * 100.0f)); return 1;
    case F_RATIO: snprintf(o, len, "%.1f:1", x); return 1;
    case F_X: snprintf(o, len, "x%.2f", x); return 1;
    case F_LVL: if (v <= 0) snprintf(o, len, "-inf"); else { float d = 20.0f * log10f(x); snprintf(o, len, fabsf(d) < 0.05f ? "0dB" : "%+.1fdB", d); } return 1;
    case F_IR: if (v <= 0) snprintf(o, len, "Int"); else snprintf(o, len, "IR %d", v); return 1;
    case F_RIR: snprintf(o, len, "%s", v >= 0 && v < N_REVIR ? REVIR_NAMES[v] : "?"); return 1;
    case F_NAM: snprintf(o, len, "Amp %d", v + 1); return 1;
    }
    return 0;
}

/* a gate and its smoothed gain, shared by drives, amps and rigs: n 0 = off, else -80..-30 dB; mono detector */
static void gate_gain(slot_t *s, const float *det, float *g, int n, float knob, int st) {
    if (knob <= 0.001f) { for (int i = 0; i < n; i++) g[i] = 1.0f; return; }
    float thr = db2g(-80.0f + 50.0f * knob), ga = ms_coef(0.8f), gr = ms_coef(90.0f), ea = ms_coef(0.3f), er = ms_coef(40.0f);
    float e = s->st[st], gg = s->st[st + 1];
    for (int i = 0; i < n; i++) {
        float x = fabsf(det[i]);
        e += (x > e ? ea : er) * (x - e);
        float q = e / thr, t = q >= 1.0f ? 1.0f : q * q * q * q;
        gg += (t > gg ? ga : gr) * (t - gg);
        g[i] = gg;
    }
    s->st[st] = e; s->st[st + 1] = gg;
}

/* the classic clippers by kind (3.x run_drive's numbering; 19 synth square, 20 the plain clip a crusher follows) */
static inline float clip_kind(int kind, float h, float asym, slot_t *s, int ch, float g) {
    float y;
    switch (kind) {
    case 1: y = softclip(h * 0.6f) * 1.4f; break;
    case 2: y = diode(h, asym); break;
    case 3: y = hardclip(softclip(h * 1.5f) * 1.3f); break;
    case 4: y = hardclip(h + 0.3f * asym) - hardclip(0.3f * asym); y = softclip(y * 3.0f); break;
    case 5: y = hardclip(softclip(h) * 4.0f); y = softclip(y * 2.0f); break;
    case 6: {   /* 4.4: the rectified octave saturates into DC (removed after) at high gain -- the fuzz went quiet as it went
                 * up; a straight fuzz now carries it once the octave tops out */
        float o = softclip(fabsf(h) * 1.6f), f = softclip(h * 1.8f);
        y = (o * 1.3f + f * (0.35f + 0.65f * o)) * 1.25f; } break;
    case 7: { float th = 0.02f + 0.16f * g, tl = 0.05f + 0.40f * g; y = h > th ? softclip((h - th) * 2.5f) : h < -tl ? softclip((h + tl) * 2.5f) : 0.0f; } break;
    case 9: y = softclip(h * 1.5f); y -= op_lp(&s->op[10 + ch], y, 0.0157f); y = softclip(y * 6.0f); break;
    case 10: y = h > 0 ? softclip(h * 1.3f) : softclip(h * 0.7f) * 1.25f; y = softclip(y * 2.0f); break;
    case 11: y = hardclip(h * 0.8f); break;
    case 12: { float t = softclip(h * 0.7f); y = (t + 0.12f * t * t) * 1.3f; } break;
    case 13: { float x2 = h * h; y = h / sqrtf(sqrtf(1.0f + x2 * x2)); } break;
    case 14: { float u = h * 0.5f, x2 = u * u; y = u / sqrtf(sqrtf(1.0f + x2 * x2)) * 1.6f; } break;
    case 15: y = h > 0 ? softclip(h * 1.4f) : softclip(h * 0.25f) * 0.3f; break;
    case 16: y = h / sqrtf(1.0f + 2.2f * h * h) * 1.4f; break;
    case 17: { float a = softclip(h * 1.5f); a -= op_lp(&s->op[10 + ch], a, 0.0157f); a = softclip(a * 6.0f);
               float o = softclip(fabsf(h) * 2.0f); o -= op_lp(&s->op[6 + ch], o, 0.0017f);
               y = a * 0.7f + softclip(o * 2.0f) * 0.45f; } break;
    case 18: y = h > 0 ? softclip(h * 0.9f) : hardclip(softclip(h * 1.3f) * 1.1f) * 0.85f; break;
    case 19: { float a = softclip(h * 8.0f); y = a > 0.2f ? 0.8f : a < -0.2f ? -0.8f : a * 4.0f; } break;   /* square: a synth on a string */
    case 20: y = hardclip(softclip(h * 1.2f) * 1.1f); break;
    default: y = hardclip(softclip(h * 3.0f) * 3.0f); break;
    }
    return y;
}

/* ================================================================== STRIP: preamps and channel strips */
static inline float strip_sat(int t, float x) {
    switch (t) {
    case 1: return softclip(x + 0.06f * x * x);                                   /* transformer: soft, a little 2nd */
    case 2: { float x2 = x * x; return x / sqrtf(sqrtf(1.0f + x2 * x2)); }        /* VCA / IC: clean, then a knee */
    case 3: return softclip(x * 1.15f) * 0.9f + 0.02f * x * x;                     /* discrete op-amp: odd, fast */
    case 4: return softclip(x + 0.22f * x * x);                                   /* tube: the 2nd harmonic */
    case 5: return softclip(x * 1.05f) + 0.04f * x * x;                            /* class-A FET */
    default: return x;
    }
}
static float hpf_hz(const slot_t *s) {
    if (!has(s, R_HPF)) return 0.0f;
    const fxp_t *p = pp(s, R_HPF);
    if (p->fmt == F_OPTS) return optnum(p->opts, pr(s, R_HPF, 0));
    float f = rv(s, R_HPF, 0.0f);
    return f <= p->lo * 1.02f ? 0.0f : f;
}
static void run_strip(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const float *vx = VOX(s);
    int st = (int)vx[0];
    float drive = rv(s, R_SAT, 0.15f), lev = p_level(s) * db2g(vx[5]);
    float pre = db2g(drive * VV(vx, 1, 12.0f)), comp_out = 1.0f / sqrtf(pre);
    float thick = vx[6];
    /* filters: 0 hpf, 1 iron-in, 2 LS, 3 LMF, 4 HMF, 5 HS, 6 iron-out, 7 extra (pultec atten / bbe), 8 extra */
    float hpf = hpf_hz(s);
    if (hpf > 0.0f) bq_design(&s->bc[0], BQ_HP, hpf, 0.707f, 0);
    if (thick != 0.0f) { bq_design(&s->bc[1], BQ_LS, 90.0f, 0.7f, thick * 4.0f); bq_design(&s->bc[6], BQ_LS, 90.0f, 0.7f, -thick * 2.8f); }
    int nb = 0;   /* how many EQ biquads run (2..5, 7, 8) */
    int use[9] = {0};
    if (fl == ST_CHAN || fl == ST_PRE) {
        float glo = rv(s, R_EQLO, 0), glm = rv(s, R_EQLM, 0), ghm = rv(s, R_EQHM, 0), ghi = rv(s, R_EQHI, 0);
        float flo = has(s, R_FLO) ? rv(s, R_FLO, 100) : 100.0f, flm = has(s, R_FLM) ? rv(s, R_FLM, 1000) : 1000.0f;
        float fhm = has(s, R_FHM) ? rv(s, R_FHM, 3000) : 3000.0f, fhi = has(s, R_FHI) ? rv(s, R_FHI, 10000) : 10000.0f;
        if (fl == ST_PRE && has(s, R_FHI)) { fhi = 10000.0f; ghi = pr(s, R_FHI, 0) ? 3.0f : 0.0f; }   /* Flat | Lift */
        float qlm = VV(vx, 2, 0.8f), qhm = VV(vx, 3, 0.9f);
        if (has(s, R_QLM)) qlm = pr(s, R_QLM, 0) ? 2.2f : 0.7f;
        if (vx[7] != 0.0f) { qlm *= 0.6f + fabsf(glm) / 15.0f; qhm *= 0.6f + fabsf(ghm) / 15.0f; }   /* proportional Q */
        if (glo != 0.0f) { bq_design(&s->bc[2], BQ_LS, flo, 0.7f, glo); use[2] = 1; }
        if (glm != 0.0f) { bq_design(&s->bc[3], BQ_PEAK, flm, qlm, glm); use[3] = 1; }
        if (ghm != 0.0f) { bq_design(&s->bc[4], BQ_PEAK, fhm, qhm, ghm); use[4] = 1; }
        if (ghi != 0.0f) { int bell = has(s, R_HSB) && pr(s, R_HSB, 0); bq_design(&s->bc[5], bell ? BQ_PEAK : BQ_HS, fhi, 0.7f, ghi); use[5] = 1; }
    } else if (fl == ST_PULTEC) {
        float lb = rv(s, R_EQLO, 0), la = rv(s, R_ATTLO, 0), hb = rv(s, R_EQHI, 0), ha = rv(s, R_ATTHI, 0);
        float flo = rv(s, R_FLO, 60), fhi = rv(s, R_FHI, 10000), fat = rv(s, R_FAT, 10000), bw = rv(s, R_QHI, 0.5f);
        if (lb > 0.0f) { bq_design(&s->bc[2], BQ_LS, flo, 0.6f, lb * 13.5f); use[2] = 1; }
        if (la > 0.0f) { bq_design(&s->bc[7], BQ_PEAK, flo * 2.6f, 0.55f, -la * 9.0f); use[7] = 1; }   /* the dip above the boost */
        if (hb > 0.0f) { bq_design(&s->bc[5], BQ_PEAK, fhi, 2.6f - 2.2f * bw, hb * 16.0f); use[5] = 1; }
        if (ha > 0.0f) { bq_design(&s->bc[8], BQ_HS, fat, 0.6f, -ha * 16.0f); use[8] = 1; }
    } else if (fl == ST_AIR) {
        static const float F[5] = {14.0f, 40.0f, 160.0f, 650.0f, 2500.0f};
        const int RL[5] = {R_EQLO, R_EQLM, R_EQHM, R_EQHI, R_ATTLO};
        for (int b = 0; b < 5; b++) { float g = rv(s, RL[b], 0); if (g != 0.0f) { bq_design(&s->bc[2 + b], b == 0 ? BQ_LS : BQ_PEAK, F[b], 0.6f, g); use[2 + b] = 1; } }
        float air = rv(s, R_ATTHI, 0), fa = rv(s, R_FHI, 20000);
        if (air > 0.0f) { bq_design(&s->bc[7], BQ_HS, fminf(fa, 16000.0f), 0.5f, air * 15.0f); use[7] = 1; }
    }
    (void)nb;
    /* channel compressor (one knob): VCA or opto */
    float cth = rv(s, R_CTHR, 0.0f);
    int ctype = (int)vx[4];
    float cthr = -cth * 30.0f, crat = ctype == 2 ? 3.0f : 4.0f;
    float ca = ms_coef(ctype == 2 ? (has(s, R_CATK) && pr(s, R_CATK, 0) ? 3.0f : 12.0f) : 3.0f), cr = ms_coef(ctype == 2 ? 300.0f : 120.0f);
    float cmk = db2g(-cthr * 0.45f);
    float hiss = vx[8] != 0.0f ? db2g(vx[8]) : 0.0f;
    float ex_drive = fl == ST_EXCITE ? 1.0f + 12.0f * drive : 0.0f, ex_amt = rv(s, R_AMT, 0.3f), ex_mix = rv(s, R_MIX, 0.3f);
    float bottom = fl == ST_EXCITE ? rv(s, R_EQLO, 0) : 0.0f;
    float tune = fl == ST_EXCITE ? rv(s, R_FHI, 3000) : 0.0f;
    if (fl == ST_EXCITE) { bq_design(&s->bc[2], BQ_HP, tune, 0.7f, 0); bq_design(&s->bc[3], BQ_HP, tune, 0.7f, 0); bq_design(&s->bc[4], BQ_LP, 110.0f, 0.7f, 0); }
    float bbe_lo = fl == ST_BBE ? rv(s, R_EQLO, 0.4f) : 0.0f, bbe_hi = fl == ST_BBE ? rv(s, R_EQHI, 0.4f) : 0.0f;
    if (fl == ST_BBE) { bq_design(&s->bc[2], BQ_LP, 150.0f, 0.7f, 0); bq_design(&s->bc[3], BQ_HP, 2400.0f, 0.7f, 0); }
    float dcc = op_coef(8.0f);
    for (int i = 0; i < n; i++) {
        float in[2] = {L[i], R[i]};
        float lvl = fmaxf(fabsf(in[0]), fabsf(in[1]));
        float cg = 1.0f;
        if (cth > 0.001f) {
            float e = env_run(&s->env[0], lvl, ca, cr), over = g2db(e + 1e-9f) - cthr;
            float gr = over > 3.0f ? over * (1.0f - 1.0f / crat) : over > -3.0f ? (1.0f - 1.0f / crat) * (over + 3.0f) * (over + 3.0f) / 12.0f : 0.0f;
            cg = db2g(-gr) * cmk;
        }
        for (int ch = 0; ch < 2; ch++) {
            float x = in[ch], y = x;
            if (hpf > 0.0f) y = bq_run(&s->bc[0], &s->bs[0][ch], y);
            if (fl == ST_EXCITE) {
                float hp = bq_run(&s->bc[2], &s->bs[2][ch], y);
                float h = softclip(hp * ex_drive) - hp * 0.5f;                     /* the new upper harmonics */
                h = bq_run(&s->bc[3], &s->bs[3][ch], h);
                float lo = bq_run(&s->bc[4], &s->bs[4][ch], y);
                y = y + h * ex_amt * ex_mix * 2.0f + softclip(lo * 3.0f) * bottom * 0.6f;
            } else if (fl == ST_BBE) {
                float lo = bq_run(&s->bc[2], &s->bs[2][ch], y), hi = bq_run(&s->bc[3], &s->bs[3][ch], y);
                dl_push(&s->sh[ch], lo);
                float lod = dl_tap(&s->sh[ch], 110);                                  /* lows 2.5 ms late: highs first */
                y = (y - lo - hi) + lod * (1.0f + bbe_lo * 2.0f) + hi * (1.0f + bbe_hi * 2.5f);
            } else {
                if (thick != 0.0f) y = bq_run(&s->bc[1], &s->bs[1][ch], y);
                if (st) { float d = strip_sat(st, y * pre) * comp_out; y = d - op_lp(&s->op[ch], d, dcc) * (st == 4 || st == 1 ? 1.0f : 0.0f); }
                if (thick != 0.0f) y = bq_run(&s->bc[6], &s->bs[6][ch], y);
                for (int b = 2; b <= 8; b++) if (use[b]) y = bq_run(&s->bc[b], &s->bs[b][ch], y);
                y *= cg;
            }
            if (hiss > 0.0f) y += rnd(&s->seed) * hiss;
            in[ch] = y * lev;
        }
        L[i] = in[0]; R[i] = in[1];
    }
}

/* ================================================================== DYN: compressors, transient, de-ess, M/S */
static inline float gr_soft(float over, float ratio, float knee) {
    if (over <= -knee * 0.5f) return 0.0f;
    if (over >= knee * 0.5f) return over * (1.0f - 1.0f / ratio);
    float t = over + knee * 0.5f;
    return (1.0f - 1.0f / ratio) * t * t / (2.0f * knee);
}
static void run_dyn(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const float *vx = VOX(s);
    float mix = rv(s, R_MIX, 1.0f), lev = p_level(s), mk = db2g(rv(s, R_CMAKE, 0.0f));
    float thr = -20.0f, ratio = 4.0f, knee = 6.0f, att = 10.0f, rel = 150.0f, pre = 1.0f, colour = vx[0];
    int prog = 0;   /* program-dependent release */
    switch (fl) {
    case DY_FET: {
        static const float AT[7] = {0.8f, 0.45f, 0.25f, 0.14f, 0.08f, 0.045f, 0.02f}, RT[7] = {1100, 700, 450, 300, 180, 100, 50};
        static const float RA[5] = {4, 8, 12, 20, 30};
        pre = db2g(rv(s, R_CTHR, 0.4f) * 48.0f); thr = -10.0f; att = AT[ro(s, R_CATK, 3) % 7]; rel = RT[ro(s, R_CREL, 4) % 7];
        int r = ro(s, R_CRAT, 0); ratio = RA[r % 5]; knee = r == 4 ? 1.0f : 3.0f; if (r == 4) colour = 2.5f;
        mk = mk / sqrtf(pre); break; }
    case DY_OPTO: thr = -6.0f - 36.0f * rv(s, R_CTHR, 0.4f); ratio = ro(s, R_CRAT, 0) ? 12.0f : 3.0f; knee = 10.0f; att = 10.0f; rel = 60.0f; prog = 2;
        mk *= db2g(-thr * 0.35f); break;
    case DY_VARIMU: {
        static const float TA[6] = {0.2f, 0.2f, 0.4f, 0.4f, 0.4f, 0.2f}, TR[6] = {300, 800, 2000, 5000, 2000, 300};
        pre = db2g(rv(s, R_SAT, 0.3f) * 18.0f); thr = -4.0f - 32.0f * rv(s, R_CTHR, 0.3f);
        int t = ro(s, R_CREL, 1) % 6; att = TA[t]; rel = TR[t]; prog = t >= 4 ? 1 : 0;
        ratio = 1.5f + 1.5f * ro(s, R_CRAT, 0); knee = 14.0f; mk *= db2g(-thr * 0.3f) / sqrtf(pre); break; }
    case DY_BUS: {
        static const float RA[3] = {2, 4, 10};
        thr = -30.0f * rv(s, R_CTHR, 0.4f); ratio = RA[ro(s, R_CRAT, 0) % 3]; knee = 2.0f;
        att = rv(s, R_CATK, 10.0f); int r = ro(s, R_CREL, 4); rel = r >= 4 ? 300.0f : rv(s, R_CREL, 0.3f) * 1000.0f; prog = r >= 4; break; }
    case DY_609: {
        static const float RA[5] = {1.5f, 2, 3, 4, 6}, RC[6] = {100, 400, 800, 1500, 300, 600};
        thr = -30.0f * rv(s, R_CTHR, 0.4f); ratio = RA[ro(s, R_CRAT, 1) % 5]; knee = 4.0f; att = 3.0f;
        int r = ro(s, R_CREL, 4) % 6; rel = RC[r]; prog = r >= 4; break; }
    case DY_DENSITY: thr = -10.0f - 34.0f * rv(s, R_CTHR, 0.5f); ratio = 1.5f + 6.0f * rv(s, R_CRAT, 0.5f); knee = 10.0f;
        att = (const float[]){30.0f, 10.0f, 2.0f}[ro(s, R_CATK, 1) % 3]; rel = att * 12.0f; break;
    default: break;
    }
    float a = ms_coef(att), r = ms_coef(rel), r2 = ms_coef(prog == 2 ? 2500.0f : 1200.0f);
    float scc = 0.0f;
    if (fl == DY_BUS && ro(s, R_HPF, 0)) scc = op_coef(optnum(pp(s, R_HPF)->opts, ro(s, R_HPF, 0)));
    float emph = fl == DY_OPTO ? rv(s, R_AMT, 0.0f) : 0.0f;
    if (emph > 0.0f) bq_design(&s->bc[0], BQ_HS, 2500.0f, 0.7f, emph * 12.0f);
    float lim = fl == DY_609 ? rv(s, R_LTHR, 0.0f) : 0.0f, lthr = db2g(-1.0f - 14.0f * lim);
    /* transient / de-ess / M/S: their own loops */
    if (fl == DY_TRANS) {
        static const float SP[3] = {1.0f, 2.0f, 4.0f};
        float sp = SP[ro(s, R_SPEED, 0) % 3], ad = rv(s, R_CATK, 0), sd = rv(s, R_CREL, 0), clip = rv(s, R_SAT, 0);
        float fa = ms_coef(0.5f * sp), fr = ms_coef(20.0f * sp), sa = ms_coef(15.0f * sp), sr = ms_coef(250.0f * sp);
        for (int i = 0; i < n; i++) {
            float x = fmaxf(fabsf(L[i]), fabsf(R[i]));
            float ef = env_run(&s->env[0], x, fa, fr), es = env_run(&s->env[1], x, sa, sr);
            float at = clampf((ef - es) / (es + 1e-5f), 0.0f, 3.0f) / 3.0f, su = clampf((es - ef) / (ef + 1e-5f), 0.0f, 3.0f) / 3.0f;
            float g = db2g(ad * at + sd * su);
            float yl = L[i] * g, yr = R[i] * g;
            if (clip > 0.0f) { float k = 1.0f + 3.0f * clip; yl = softclip(yl * k) / k * (1.0f + clip * 0.5f); yr = softclip(yr * k) / k * (1.0f + clip * 0.5f); }
            L[i] = yl * lev; R[i] = yr * lev;
        }
        return;
    }
    if (fl == DY_DEESS) {
        float f = rv(s, R_FHI, 6500), th = db2g(-8.0f - 40.0f * rv(s, R_CTHR, 0.4f));
        int split = ro(s, R_MODE, 1);
        bq_design(&s->bc[0], BQ_HP, f, 0.9f, 0); bq_design(&s->bc[1], BQ_HP, f, 0.7f, 0);
        float da = ms_coef(0.5f), dr = ms_coef(60.0f);
        for (int i = 0; i < n; i++) {
            float m = 0.5f * (L[i] + R[i]);
            float sb = bq_run(&s->bc[0], &s->bs[0][0], m);
            float e = env_run(&s->env[0], sb, da, dr);
            float g = e > th ? clampf(th / e, db2g(-14.0f), 1.0f) : 1.0f;
            g = sm_run(&s->sm[0], g, 0.02f);
            if (split) {
                float hl = bq_run(&s->bc[1], &s->bs[1][0], L[i]), hr = bq_run(&s->bc[1], &s->bs[1][1], R[i]);
                L[i] = (L[i] - hl + hl * g) * lev; R[i] = (R[i] - hr + hr * g) * lev;
            } else { L[i] *= g * lev; R[i] *= g * lev; }
        }
        return;
    }
    if (fl == DY_MS) {
        float w = rv(s, R_WIDTH, 1.0f), gm = db2g(rv(s, R_EQLM, 0)), gs = db2g(rv(s, R_EQHM, 0)), air = rv(s, R_EQHI, 0);
        float shp = rv(s, R_HPF, 20), mono = rv(s, R_FLO, 20), hpf = fmaxf(shp, mono);
        bq_design(&s->bc[0], BQ_HP, hpf, 0.707f, 0);
        if (air > 0.0f) bq_design(&s->bc[1], BQ_HS, 8000.0f, 0.6f, air * 9.0f);
        for (int i = 0; i < n; i++) {
            float m = 0.5f * (L[i] + R[i]), d = 0.5f * (L[i] - R[i]);
            if (hpf > 21.0f) d = bq_run(&s->bc[0], &s->bs[0][0], d);
            if (air > 0.0f) d = bq_run(&s->bc[1], &s->bs[1][0], d);
            m *= gm; d *= gs * w;
            L[i] = (m + d) * lev; R[i] = (m - d) * lev;
        }
        return;
    }
    float wl = fl == DY_DENSITY ? rv(s, R_EQLO, 0.4f) : 0.0f, dcol = fl == DY_DENSITY ? rv(s, R_SAT, 0.4f) : 0.0f;
    if (wl > 0.0f) bq_design(&s->bc[1], BQ_LS, 110.0f, 0.7f, wl * 9.0f);
    for (int i = 0; i < n; i++) {
        float xl = L[i] * pre, xr = R[i] * pre;
        float d = fmaxf(fabsf(xl), fabsf(xr));
        if (scc > 0.0f) { float m = 0.5f * (xl + xr); d = fabsf(m - op_lp(&s->op[0], m, scc)) * 1.4f; }
        if (emph > 0.0f) d = fmaxf(d, fabsf(bq_run(&s->bc[0], &s->bs[0][0], 0.5f * (xl + xr))));
        float e = env_run(&s->env[0], d, a, r);
        if (prog) { float e2 = env_run(&s->env[1], d, a, r2); e = 0.55f * e + 0.45f * e2; }   /* a slow second release */
        float over = g2db(e + 1e-9f) - thr;
        float rr = fl == DY_VARIMU ? ratio + 0.15f * fmaxf(over, 0.0f) : ratio;      /* variable-mu: harder as it works */
        float g = db2g(-gr_soft(over, rr, knee)) * mk;
        float yl = xl * g, yr = xr * g;
        if (fl == DY_DENSITY) {   /* the parallel thickener: squashed, saturated, weighted, under the dry */
            float pl = softclip(yl * (1.0f + 4.0f * dcol)) / (1.0f + 1.5f * dcol), pr_ = softclip(yr * (1.0f + 4.0f * dcol)) / (1.0f + 1.5f * dcol);
            if (wl > 0.0f) { pl = bq_run(&s->bc[1], &s->bs[1][0], pl); pr_ = bq_run(&s->bc[1], &s->bs[1][1], pr_); }
            float mkd = db2g(-thr * 0.5f);
            yl = pl * mkd; yr = pr_ * mkd;
        }
        if (colour > 0.0f) { float k = 1.0f + colour; yl = softclip(yl * k) / k * 1.1f; yr = softclip(yr * k) / k * 1.1f; }
        if (lim > 0.0f) {
            float le = env_run(&s->env[2], fmaxf(fabsf(yl), fabsf(yr)), ms_coef(1.0f), ms_coef(80.0f));
            float lg = le > lthr ? lthr / le : 1.0f; yl *= lg; yr *= lg;
        }
        L[i] = (L[i] * (1.0f - mix) + yl * mix) * lev;
        R[i] = (R[i] * (1.0f - mix) + yr * mix) * lev;
    }
}

/* ================================================================== TAPE */
static void run_tape(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const float *vx = VOX(s);
    float drive = rv(s, R_SAT, 0.45f), bias = rv(s, R_BIAS, 0.0f) / 10.0f, wow = rv(s, R_WOW, 0.1f), flut = rv(s, R_FLUT, 0.1f);
    float hiss = rv(s, R_HISS, 0.15f), bump = rv(s, R_BUMP, 0.5f), age = rv(s, R_AGE, 0.0f), lev = p_level(s);
    int si = ro(s, R_SPEED, 1);
    float ips = optnum(pp(s, R_SPEED)->opts, si);
    float sf = fl == TP_VHS ? (const float[]){1.0f, 0.55f, 0.35f}[si % 3] : ips / 15.0f;
    if (sf <= 0.0f) sf = 1.0f;
    float top = clampf(VV(vx, 1, 16000.0f) * sqrtf(sf) * (1.0f - 0.55f * age) * (1.0f - 0.25f * fmaxf(-bias, 0.0f)), 1500.0f, 21000.0f);
    float bf = clampf(VV(vx, 2, 60.0f) * sf, 20.0f, 300.0f);
    float pre = db2g(-6.0f + drive * 22.0f), hard = VV(vx, 3, 1.0f) * (1.0f + 0.5f * fmaxf(-bias, 0.0f));
    bq_design(&s->bc[0], BQ_HS, 2500.0f, 0.7f, 5.0f + 3.0f * bias);       /* record pre-emphasis */
    bq_design(&s->bc[1], BQ_HS, 2500.0f, 0.7f, -5.0f - 3.0f * bias);      /* playback de-emphasis */
    bq_design(&s->bc[2], BQ_PEAK, bf, 1.1f, (bump - 0.3f) * 7.0f);       /* the head bump */
    bq_design(&s->bc[3], BQ_PEAK, bf * 2.3f, 1.4f, -bump * 2.5f);
    bq_design(&s->bc[4], BQ_LP, top, 0.65f, 0);
    bq_design(&s->bc[5], BQ_HP, VV(vx, 8, 25.0f), 0.6f, 0);
    float hg = hiss > 0.0f ? db2g(VV(vx, 0, -66.0f) + 18.0f * (hiss - 0.5f)) * (1.0f + 1.5f * age) : 0.0f;
    float wr = VV(vx, 4, 0.5f), fr = VV(vx, 5, 8.0f) * sf;
    float wdep = wow * (fl == TP_CASS || fl == TP_VHS ? 26.0f : 14.0f) * (1.0f + age), fdep = flut * 3.5f * (1.0f + age * 0.5f);
    float drop = age * VV(vx, 6, 0.5f), xt = vx[7];
    float comp = 1.0f / (0.35f + 0.65f * pre);
    for (int i = 0; i < n; i++) {
        /* one transport for both channels: wow (slow, a little random), flutter (fast) */
        float m = 6.0f + lfo_run(&s->lfo[0], wr, W_SINE) * wdep * 0.6f + lfo_run(&s->lfo[1], wr * 0.37f, W_SMOOTH) * wdep * 0.4f
                + lfo_run(&s->lfo[2], fr, W_SINE) * fdep;
        m = fmaxf(m, 1.5f) + wdep + fdep;
        float g = 1.0f;
        if (drop > 0.0f) {   /* dropouts: short dips where the oxide is gone */
            if (s->ist[0] <= 0 && fabsf(rnd(&s->seed)) > 1.0f - drop * 0.00025f) { s->ist[0] = 200 + (int)(fabsf(rnd(&s->seed)) * 1500.0f); s->st[0] = 0.15f + 0.6f * fabsf(rnd(&s->seed)); }
            float tg = s->ist[0] > 0 ? s->st[0] : 1.0f; if (s->ist[0] > 0) s->ist[0]--;
            g = sm_run(&s->sm[0], tg, 0.004f);
        }
        float in[2] = {L[i], R[i]};
        if (xt > 0.0f) { float a = in[0], b = in[1]; in[0] = a + b * xt * 0.15f; in[1] = b + a * xt * 0.15f; }
        for (int ch = 0; ch < 2; ch++) {
            float y = bq_run(&s->bc[0], &s->bs[0][ch], in[ch]) * pre;
            float u = y * hard;
            y = (softclip(u) + 0.05f * softclip(u) * softclip(u)) / hard;                   /* soft tape compression, a bit of 2nd */
            y -= op_lp(&s->op[ch], y, 0.0011f);
            y = bq_run(&s->bc[1], &s->bs[1][ch], y);
            dl_push(&s->sh[ch], y);
            y = dl_read3(&s->sh[ch], m + (ch ? xt * 3.0f : 0.0f));
            y = bq_run(&s->bc[2], &s->bs[2][ch], y);
            y = bq_run(&s->bc[3], &s->bs[3][ch], y);
            y = bq_run(&s->bc[4], &s->bs[4][ch], y);
            y = bq_run(&s->bc[5], &s->bs[5][ch], y);
            if (hg > 0.0f) y += op_hp(&s->op[2 + ch], rnd(&s->seed), 0.03f) * hg;
            in[ch] = y * g * comp * lev;
        }
        L[i] = in[0]; R[i] = in[1];
    }
}

/* ================================================================== RETRO: sampler colour, vintage treatments */
static float crackle_tick(slot_t *s, int ch, float amt) {
    float u = rnd(&s->seed);
    if (fabsf(u) > 1.0f - amt * 0.0008f) { float m = fabsf(rnd(&s->seed)); float a = m > 0.98f ? 0.08f : 0.004f + 0.03f * m * m * m; s->st[20 + ch] = u > 0.0f ? a : -a; }
    float t = op_lp(&s->op[12 + ch], s->st[20 + ch], 0.5f);
    s->st[20 + ch] *= -0.55f;
    return t;
}
enum { RS_DUSTY, RS_VINYL, RS_TAPE, RS_RADIO, RS_PHONE, RS_WALKIE, RS_LOFI, RS_8BIT, RS_OLDPC, RS_VHS, RS_GHOST, RS_UNDER, RS_TIN, RS_FADE, RS_CRUSH, RS_WIDE,
       RS_78, RS_HORN, RS_WAX, RS_SHELLAC };
static void run_retro(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    const float *vx = VOX(s);
    float lev = p_level(s), mix = rv(s, R_MIX, 1.0f), drive = rv(s, R_SAT, 0.25f);
    float bits, rate, lpf, age, amt = 1.0f, tone = 0.5f;
    int ftype = (int)vx[2], style = -1;
    float hp = 0.0f, bp = 0.0f, bpq = 0.7f, crack = 0.0f, hiss = 0.0f, wow = 0.0f, wide = 0.0f, fade = 0.0f, ghost = 0.0f, mono = 0.0f, comp = 0.0f;
    if (fl == RT_SAMP) {
        bits = rv(s, R_BITS, VV(vx, 0, 12.0f)); rate = rv(s, R_SRATE, VV(vx, 1, 26040.0f)); lpf = rv(s, R_LPF, 20000.0f); age = rv(s, R_AGE, 0.2f);
        hiss = age * db2g(VV(vx, 4, -70.0f) + 20.0f); crack = 0.0f;
    } else {
        style = ro(s, R_STYLE, 0) + (int)vx[0];
        amt = rv(s, R_AMT, 0.6f); tone = rv(s, R_TONE, 0.5f);
        bits = 16.0f; rate = 44100.0f; lpf = 20000.0f; age = 0.0f;
        switch (style) {
        case RS_DUSTY: lpf = 9000; hp = 60; crack = 0.6f; hiss = 0.003f; mono = 0.4f; drive += 0.2f; break;
        case RS_VINYL: lpf = 12000; hp = 40; crack = 1.0f; wow = 0.25f; hiss = 0.0015f; break;
        case RS_TAPE: lpf = 11000; hp = 45; wow = 0.6f; hiss = 0.004f; drive += 0.3f; break;
        case RS_RADIO: lpf = 5000; hp = 200; comp = 0.8f; hiss = 0.004f; mono = 1.0f; drive += 0.2f; break;
        case RS_PHONE: lpf = 3400; hp = 320; bp = 1500; bpq = 0.9f; drive += 0.4f; mono = 1.0f; comp = 0.5f; break;
        case RS_WALKIE: lpf = 2800; hp = 450; bp = 1200; bpq = 1.4f; drive += 0.8f; hiss = 0.01f; mono = 1.0f; comp = 1.0f; break;
        case RS_LOFI: lpf = 5500; bits = 12; rate = 22050; drive += 0.2f; hp = 40; break;
        case RS_8BIT: bits = 8; rate = 16000; lpf = 7000; break;
        case RS_OLDPC: bits = 8; rate = 11025; lpf = 4500; hp = 120; mono = 1.0f; break;
        case RS_VHS: lpf = 8500; wow = 0.9f; hiss = 0.006f; hp = 50; drive += 0.15f; break;
        case RS_GHOST: lpf = 6000; ghost = 0.6f; wow = 0.3f; break;
        case RS_UNDER: lpf = 650; wow = 0.8f; ghost = 0.25f; break;
        case RS_TIN: bp = 1700; bpq = 4.0f; lpf = 4000; hp = 600; drive += 0.6f; mono = 1.0f; break;
        case RS_FADE: fade = 1.0f; lpf = 9000; break;
        case RS_CRUSH: bits = 6; rate = 9000; drive += 0.4f; break;
        case RS_WIDE: wide = 1.0f; break;
        case RS_78: lpf = 4500; hp = 280; bp = 1200; bpq = 0.8f; crack = 2.0f; hiss = 0.006f; wow = 0.3f; mono = 1.0f; break;
        case RS_HORN: lpf = 5000; hp = 350; bp = 900; bpq = 2.0f; crack = 1.0f; mono = 1.0f; break;
        case RS_WAX: lpf = 3500; hp = 250; bp = 800; bpq = 1.0f; crack = 2.5f; hiss = 0.012f; wow = 0.8f; mono = 1.0f; break;
        case RS_SHELLAC: lpf = 5500; hp = 220; crack = 3.0f; hiss = 0.008f; wow = 0.2f; mono = 1.0f; break;
        }
        /* Amount moves every treatment from subtle to all the way; Tone tilts the band it leaves */
        lpf = 20000.0f * fast_exp2(amt * fast_log2(lpf / 20000.0f)) * fast_exp2((tone - 0.5f) * 1.6f);
        hp = hp > 0.0f ? 20.0f * fast_exp2(amt * fast_log2(hp / 20.0f)) : 0.0f;
        bits = 16.0f - (16.0f - bits) * amt; rate = 44100.0f * fast_exp2(amt * fast_log2(rate / 44100.0f));
        crack *= amt; hiss *= amt; wow *= amt; ghost *= amt; mono *= amt; comp *= amt; wide *= amt;
    }
    lpf = clampf(lpf, 200.0f, 20000.0f);
    bq_design(&s->bc[0], BQ_LP, lpf, ftype == 1 ? 0.9f : 0.707f, 0);
    if (ftype == 1) bq_design(&s->bc[1], BQ_LP, lpf, 0.6f, 0);
    if (hp > 0.0f) bq_design(&s->bc[2], BQ_HP, hp, 0.7f, 0);
    if (bp > 0.0f) bq_design(&s->bc[3], BQ_PEAK, bp * fast_exp2((tone - 0.5f)), bpq, 6.0f * amt);
    float aa = rate < 40000.0f && ftype == 2 ? 1.0f : 0.0f;
    if (aa > 0.0f) bq_design(&s->bc[4], BQ_LP, rate * 0.45f, 0.707f, 0);
    float q = fast_exp2(bits - 1.0f), inc = rate / SR;
    float dg = 1.0f + 6.0f * drive, dcomp = 1.0f / softclip(dg * 0.5f + 0.5f);
    int mulaw = ftype == 3;
    float fade_hz = 0.15f + tone * 0.4f;
    for (int i = 0; i < n; i++) {
        float xl = L[i], xr = R[i];
        float yl = xl, yr = xr;
        if (mono > 0.0f) { float m = 0.5f * (yl + yr); yl += (m - yl) * mono; yr += (m - yr) * mono; }
        if (wow > 0.0f) {
            dl_push(&s->sh[0], yl); dl_push(&s->sh[1], yr);
            float m = 20.0f + (lfo_run(&s->lfo[0], 0.55f, W_SINE) * 0.7f + lfo_run(&s->lfo[1], 0.17f, W_SMOOTH) * 0.3f) * wow * 16.0f;
            yl = dl_read3(&s->sh[0], m); yr = dl_read3(&s->sh[1], m);
        }
        if (drive > 0.01f) { yl = softclip(yl * dg) * dcomp; yr = softclip(yr * dg) * dcomp; }
        if (aa > 0.0f) { yl = bq_run(&s->bc[4], &s->bs[4][0], yl); yr = bq_run(&s->bc[4], &s->bs[4][1], yr); }
        if (rate < 43000.0f || bits < 15.5f) {   /* zero-order hold at the sampler's rate, then its bit depth */
            float jit = fl == RT_SAMP ? age * vx[5] * 0.03f * rnd(&s->seed) : 0.0f;
            s->st[0] += inc * (1.0f + jit);
            if (s->st[0] >= 1.0f) {
                s->st[0] -= ffloor(s->st[0]);
                float a = yl, b = yr;
                if (mulaw) { a = (a > 0 ? 1 : -1) * logf(1.0f + 255.0f * fminf(fabsf(a), 1.0f)) / logf(256.0f); b = (b > 0 ? 1 : -1) * logf(1.0f + 255.0f * fminf(fabsf(b), 1.0f)) / logf(256.0f); }
                a = ffloor(a * q + 0.5f) / q; b = ffloor(b * q + 0.5f) / q;
                if (mulaw) { a = (a > 0 ? 1 : -1) * (fast_exp2(fabsf(a) * 8.0f) - 1.0f) / 255.0f; b = (b > 0 ? 1 : -1) * (fast_exp2(fabsf(b) * 8.0f) - 1.0f) / 255.0f; }
                s->st[1] = a; s->st[2] = b;
            }
            yl = s->st[1]; yr = s->st[2];
        }
        if (comp > 0.0f) { float e = env_run(&s->env[0], fmaxf(fabsf(yl), fabsf(yr)), ms_coef(3.0f), ms_coef(150.0f)); float g = (1.0f + comp * 2.0f) / (1.0f + e * 10.0f * comp); yl *= g; yr *= g; }
        if (hp > 0.0f) { yl = bq_run(&s->bc[2], &s->bs[2][0], yl); yr = bq_run(&s->bc[2], &s->bs[2][1], yr); }
        if (bp > 0.0f) { yl = bq_run(&s->bc[3], &s->bs[3][0], yl); yr = bq_run(&s->bc[3], &s->bs[3][1], yr); }
        yl = bq_run(&s->bc[0], &s->bs[0][0], yl); yr = bq_run(&s->bc[0], &s->bs[0][1], yr);
        if (ftype == 1) { yl = bq_run(&s->bc[1], &s->bs[1][0], yl); yr = bq_run(&s->bc[1], &s->bs[1][1], yr); }
        if (ghost > 0.0f) {   /* a smeared, distant copy: three diffuse echoes */
            dl_push(&s->sh[2], yl); dl_push(&s->sh[3], yr);
            float gl = dl_tap(&s->sh[2], 1103) * 0.5f + dl_tap(&s->sh[2], 2213) * 0.35f + dl_tap(&s->sh[3], 3301) * 0.25f;
            float gr = dl_tap(&s->sh[3], 1301) * 0.5f + dl_tap(&s->sh[3], 2027) * 0.35f + dl_tap(&s->sh[2], 3089) * 0.25f;
            yl = yl * (1.0f - ghost * 0.4f) + op_lp(&s->op[0], gl, 0.2f) * ghost; yr = yr * (1.0f - ghost * 0.4f) + op_lp(&s->op[1], gr, 0.2f) * ghost;
        }
        if (wide > 0.0f) { dl_push(&s->sh[4], yr); float d = dl_tap(&s->sh[4], 600); float m = 0.5f * (yl + yr), sd = 0.5f * (yl - d); yl = m + sd * (1.0f + wide); yr = m - sd * (1.0f + wide); }
        if (fade > 0.0f) { float f = 0.55f + 0.45f * lfo_run(&s->lfo[2], fade_hz, W_SINE); f = 1.0f - amt * (1.0f - f); yl *= f; yr *= f; }
        if (hiss > 0.0f) { float h = rnd(&s->seed) * hiss; yl += h; yr += h * 0.9f; }
        if (crack > 0.0f) { float t = crackle_tick(s, 0, crack); yl += t; yr += mono > 0.5f ? t : crackle_tick(s, 1, crack); }
        L[i] = (xl * (1.0f - mix) + yl * mix) * lev;
        R[i] = (xr * (1.0f - mix) + yr * mix) * lev;
    }
}

/* ================================================================== SCREAM: ten damage types, cut EQ, resonant body */
static void run_scream(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int type = ro(s, R_STYLE, 0);
    float dmg = rv(s, R_SAT, 0.5f), p1 = rv(s, R_P1, 0.5f), p2 = rv(s, R_P2, 0.5f), body = rv(s, R_BRESO, 0.0f), scale = rv(s, R_BSCALE, 0.5f);
    float lev = p_level(s);
    float gdb = 6.0f + dmg * (type == 0 ? 30.0f : type == 3 || type == 4 ? 28.0f : 44.0f);
    float pre = db2g(gdb), post = 1.0f / (0.6f + 0.4f * sqrtf(pre));
    bq_design(&s->bc[0], BQ_LS, 150.0f, 0.7f, rv(s, R_EQLO, 0));
    bq_design(&s->bc[1], BQ_PEAK, 900.0f, 0.8f, rv(s, R_EQLM, 0));
    bq_design(&s->bc[2], BQ_HS, 4000.0f, 0.7f, rv(s, R_EQHI, 0));
    float tonec = op_coef(hz_log(p1, 600.0f, 12000.0f));
    if (type == 9) bq_design(&s->bc[3], BQ_BP, hz_log(p2, 300.0f, 4000.0f), 1.5f + 6.0f * p1, 0);
    if (type == 0 || type == 1 || type == 2) bq_design(&s->bc[3], BQ_HS, 3500.0f, 0.7f, (p2 - 0.5f) * 14.0f);
    /* body: two formant resonators and a short comb, sized by Scale */
    float bf = hz_log(1.0f - scale, 180.0f, 1400.0f);
    if (body > 0.0f) { bq_design(&s->bc[4], BQ_BP, bf, 3.0f + 8.0f * body, 0); bq_design(&s->bc[5], BQ_BP, bf * 2.7f, 4.0f + 6.0f * body, 0); }
    float comb = 20.0f + 400.0f * scale;
    float fbd = 30.0f + 1300.0f * p1, fbf = op_coef(hz_log(p2, 300.0f, 6000.0f));
    float ringf = hz_log(p2, 30.0f, 2000.0f), bitsq = fast_exp2(2.0f + 12.0f * (1.0f - p1)), hold = 1.0f + p2 * 30.0f;
    for (int i = 0; i < n; i++) {
        float in[2] = {L[i], R[i]};
        float car = type == 6 ? lfo_run(&s->lfo[0], ringf, W_SINE) : 0.0f;
        for (int ch = 0; ch < 2; ch++) {
            float x = in[ch], y;
            float h = x * pre;
            switch (type) {
            case 0: y = diode(op_lp(&s->op[ch], h, tonec), 0.3f); break;
            case 1: y = hardclip(softclip(op_lp(&s->op[ch], h, tonec) * 1.5f) * 1.3f); break;
            case 2: { float u = op_lp(&s->op[ch], h, tonec); y = hardclip(u + 0.3f) - hardclip(0.3f); y = softclip(y * 3.0f); } break;
            case 3: { float u = h + (op_lp(&s->op[ch], h, 0.05f) - h) * (p1 - 0.5f); y = softclip(u + (p2 - 0.5f) * 0.6f * u * u); y -= op_lp(&s->op[2 + ch], y, 0.002f); } break;
            case 4: { float t = softclip(h * (0.5f + p2)); y = op_lp(&s->op[ch], t + 0.1f * t * t, op_coef(hz_log(p1, 2000.0f, 16000.0f))); } break;
            case 5: { dl_t *d = &s->sh[ch]; float fb = op_lp(&s->op[2 + ch], dl_read(d, fbd), fbf); y = softclip(h + fb * (0.6f + 0.35f * dmg)); dl_push(d, y); } break;
            case 6: { float u = softclip(h); y = u * (1.0f - p1) + u * car * p1 * 1.4f; } break;
            case 7: { float u = softclip(h * 0.5f); y = fold(u * (1.0f + 3.0f * p1) + (p2 - 0.5f)); } break;
            case 8: { if (++s->ist[ch] >= (int)hold) { s->ist[ch] = 0; s->st[ch] = ffloor(softclip(h) * bitsq + 0.5f) / bitsq; } y = s->st[ch]; } break;
            default: { float u = hardclip(softclip(h) * 3.0f); y = bq_run(&s->bc[3], &s->bs[3][ch], u) * 2.5f; y = softclip(y * 2.0f); } break;
            }
            if (type <= 2) y = bq_run(&s->bc[3], &s->bs[3][ch], y);
            y *= post;
            if (body > 0.0f) {
                float r1 = bq_run(&s->bc[4], &s->bs[4][ch], y), r2 = bq_run(&s->bc[5], &s->bs[5][ch], y);
                dl_push(&s->sh[2 + ch], y + dl_read(&s->sh[2 + ch], comb) * 0.55f * body);
                float cm = dl_read(&s->sh[2 + ch], comb);
                y = y * (1.0f - body * 0.6f) + (r1 * 2.0f + r2 * 1.4f + cm * 0.5f) * body;
            }
            for (int b = 0; b < 3; b++) y = bq_run(&s->bc[b], &s->bs[b][ch], y);
            in[ch] = y * lev;
        }
        L[i] = in[0]; R[i] = in[1];
    }
}

/* ================================================================== FDN tail (IR reverb, rig blooms): 8 lines, Householder */
static const uint16_t FDN8_LEN[8] = {1171, 1301, 1493, 1621, 1801, 1949, 2129, 2297};
static void fdn8(slot_t *s, const float *in, float *ol, float *or_, int n, float rt60, float size, float damp, float mod, int base) {
    /* base: st[] index for its 8 damping states (8 floats) and the LFO phase */
    float gl[8];
    for (int k = 0; k < 8; k++) { float d = FDN8_LEN[k] * size; gl[k] = db2g(-60.0f * d / (rt60 * SR)); }
    float dc = op_coef(damp);
    for (int i = 0; i < n; i++) {
        float y[8], sum = 0.0f;
        float lm = mod > 0.0f ? lfo_run(&s->lfo[3], 0.31f, W_SINE) * mod : 0.0f;
        for (int k = 0; k < 8; k++) {
            float d = FDN8_LEN[k] * size + (k & 1 ? lm : -lm);
            float v = dl_read(&s->fdn[k], d);
            s->st[base + k] += dc * (v - s->st[base + k]);   /* damping */
            y[k] = s->st[base + k] * gl[k];
            sum += y[k];
        }
        sum *= 0.25f;
        float x = in[i];
        for (int k = 0; k < 8; k++) dl_push(&s->fdn[k], y[k] - sum + x * 0.35f);
        ol[i] = y[0] - y[2] + y[4] - y[6] + 0.5f * (y[1] - y[5]);
        or_[i] = y[1] - y[3] + y[5] - y[7] + 0.5f * (y[2] - y[6]);
    }
}

/* ================================================================== IR reverb: convolution early part + matched tail */
#define IRV_TAPS 8192
#define IRV_TAIL_K 160.0f   /* the FDN's gain against the IR's level where it hands over (measured: tests/irvtest.c) */
static void run_irverb(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    float mix = rv(s, R_MIX, 0.35f), lev = p_level(s), pred = rv(s, R_PRED, 1.0f), len = rv(s, R_SIZE, 1.0f), wid = rv(s, R_WIDTH, 1.0f);
    float hpf = rv(s, R_HPF, 20.0f), lpf = rv(s, R_LPF, 20000.0f);
    bq_design(&s->bc[0], BQ_HP, hpf, 0.707f, 0); bq_design(&s->bc[1], BQ_LP, lpf, 0.707f, 0);
    const ir_kernel_t *kl = s->irk[0], *kr = s->irk[1] ? s->irk[1] : s->irk[0];
    int ok = kl != NULL && s->ir_have == s->ir_want;
    float rt = s->ir_rt60 > 0.0f ? s->ir_rt60 * len : 1.8f * len, tailg = ok ? s->ir_tail_g : 0.0f;
    float damp = 2500.0f + 12000.0f * clampf(s->ir_bright, 0.0f, 1.0f);
    float mono[128], wl[128], wr[128], tl[128], tr[128], tin[128];
    for (int off = 0; off < n; off += 128) {
        int m = n - off < 128 ? n - off : 128;
        for (int i = 0; i < m; i++) {
            float x = 0.5f * (L[off + i] + R[off + i]);
            dl_push(&s->aux[0], x);
            mono[i] = dl_read(&s->aux[0], pred * 44.1f);                                  /* pre-delay */
            dl_push(&s->aux[1], mono[i]);
            tin[i] = dl_tap(&s->aux[1], ok ? IRV_TAPS - 1171 - 1764 - 2000 : 400) * (ok ? tailg * IRV_TAIL_K : 0.25f);   /* the tail starts where the IR stops */
        }
        if (ok) ir_process2((ir_kernel_t *)kl, (ir_kernel_t *)kr, mono, wl, wr, m);   /* 4.0: one input transform for both channels */
        else for (int i = 0; i < m; i++) wl[i] = wr[i] = 0.0f;
        if (ok) for (int i = 0; i < m; i++) {   /* diffuse the tail's input first: no burst when the FDN's first round comes out */
            static const uint16_t AP[4] = {557, 829, 1201, 1663};
            float x = tin[i];
            for (int k = 0; k < 4; k++) { float z = dl_tap(&s->sh[k], AP[k] - 1), v = x + 0.62f * z; dl_push(&s->sh[k], v); x = z - 0.62f * v; }
            tin[i] = x;
        }
        fdn8(s, tin, tl, tr, m, rt, 1.0f + 0.4f * (len - 1.0f), damp, 6.0f, 0);
        for (int i = 0; i < m; i++) {
            float a = wl[i] + tl[i], b = wr[i] + tr[i];
            float md = 0.5f * (a + b), sd = 0.5f * (a - b) * wid;
            a = md + sd; b = md - sd;
            a = bq_run(&s->bc[1], &s->bs[1][0], bq_run(&s->bc[0], &s->bs[0][0], a));
            b = bq_run(&s->bc[1], &s->bs[1][1], bq_run(&s->bc[0], &s->bs[0][1], b));
            L[off + i] = (L[off + i] * (1.0f - mix * 0.5f) + a * mix) * lev;
            R[off + i] = (R[off + i] * (1.0f - mix * 0.5f) + b * mix) * lev;
        }
    }
}

/* ================================================================== FILTER2: synth filters */
static inline float tanh_a(float x) { return softclip(x); }
static void run_filter2(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    const float *vx = VOX(s);
    int model = (int)vx[0], type = ro(s, R_STYLE, 0);
    float cut = rv(s, R_FREQ, 1000.0f), reso = rv(s, R_RESO, 0.3f), drive = rv(s, R_SAT, 0.2f), envamt = rv(s, R_ENVAMT, 0.0f) / 100.0f;
    float lfohz = rv(s, R_RATE, 0.5f), depth = rv(s, R_DEPTH, 0.0f), mix = rv(s, R_MIX, 1.0f), lev = p_level(s);
    float ea = ms_coef(VV(vx, 1, 4.0f)), er = ms_coef(VV(vx, 2, 200.0f));
    float dg = 1.0f + 5.0f * drive, dcomp = 1.0f / (0.5f + 0.5f * dg);
    float bpm = c->bpm > 20 ? c->bpm : 120.0f;
    if (model == 7) {   /* step: the LFO knob picks a beat division */
        static const float DV[8] = {4.0f, 2.0f, 1.0f, 0.5f, 0.3333f, 0.25f, 0.1667f, 0.125f};
        int di = (int)(clampf(fast_log2(lfohz / 0.05f) / fast_log2(400.0f), 0.0f, 0.999f) * 8.0f);
        lfohz = bpm / 60.0f / DV[di];
    }
    for (int i0 = 0; i0 < n; i0 += 16) {
        int m = n - i0 < 16 ? n - i0 : 16;
        /* the cutoff for this little block: knob, envelope, LFO (or step) */
        float e = 0.0f;
        for (int i = 0; i < m; i++) e = env_run(&s->env[0], 0.5f * (L[i0 + i] + R[i0 + i]), ea, er);
        float lfo;
        if (model == 7) { s->st[40] += lfohz * m * INV_SR; if (s->st[40] >= 1.0f) { s->st[40] -= 1.0f; s->st[41] = rnd(&s->seed); } lfo = s->st[41]; s->lfo[0].ph = 0; }
        else lfo = lfo_run(&s->lfo[0], lfohz * m, W_SINE);   /* advanced once per 16 samples: rate x16 */
        float oct = envamt * 5.0f * clampf(e * 4.0f, 0.0f, 1.0f) + lfo * depth * (model == 7 ? 4.0f : 3.0f);
        float fc = clampf(sm_run(&s->sm[0], cut * fast_exp2(oct), 0.35f), 30.0f, 18000.0f);
        float g = tan_small(fminf((float)M_PI * fc * INV_SR, 1.2f));
        float G = g / (1.0f + g);
        for (int i = 0; i < m; i++) {
            float in[2] = {L[i0 + i], R[i0 + i]};
            for (int ch = 0; ch < 2; ch++) {
                float x = in[ch] * dg, y;
                float *z = &s->st[ch * 8];
                switch (model) {
                case 1: case 2: {   /* transistor / diode ladder: four TPT one-poles, tanh feedback */
                    float k = reso * (model == 2 ? 3.6f : 4.1f) * (type == 2 && model == 2 ? 1.15f : 1.0f);
                    float u = tanh_a(x - k * z[4]);
                    float s1 = z[0], s2 = z[1], s3 = z[2], s4 = z[3];
                    float v1 = (u - s1) * G, y1 = v1 + s1; z[0] = y1 + v1;
                    float v2 = (y1 - s2) * G, y2 = v2 + s2; z[1] = y2 + v2;
                    float v3 = (y2 - s3) * G, y3 = v3 + s3; z[2] = y3 + v3;
                    float v4 = (y3 - s4) * G, y4 = v4 + s4; z[3] = y4 + v4;
                    z[4] = model == 2 ? y3 : y4;
                    if (model == 2) y = type == 1 ? y2 : y3;
                    else y = type == 0 ? y4 : type == 1 ? y2 : type == 2 ? (y2 - y4) * 2.0f : x - y4;
                    y *= 1.0f + k * 0.25f;
                } break;
                case 3: case 6: default: {   /* TPT state variable (SEM), formant bank, comb */
                    if (model == 6) {
                        float d = clampf(SR / fc, 2.0f, 4000.0f);
                        if (type == 2) d *= 1.0f + 0.5f * lfo;
                        float fb = reso * 0.95f * (type == 1 ? -1.0f : 1.0f);
                        float v = dl_read(&s->sh[ch], d);
                        dl_push(&s->sh[ch], tanh_a(x + v * fb));
                        y = 0.5f * (x + v);
                        break;
                    }
                    float Rr = 1.0f - reso * 0.98f;
                    float hp = (x - (2.0f * Rr + g) * z[0] - z[1]) / (1.0f + 2.0f * Rr * g + g * g);
                    float bp = g * hp + z[0]; z[0] = g * hp + bp;
                    float lp = g * bp + z[1]; z[1] = g * bp + lp;
                    if (model == 3) y = type == 0 ? lp : type == 1 ? lp + hp : type == 2 ? hp : bp * 2.0f * Rr;
                    else y = type == 0 ? lp : type == 1 ? bp * 2.0f * Rr : hp;
                } break;
                case 4: {   /* Sallen-Key 35: two one-poles with saturating feedback */
                    float k = reso * 2.0f;
                    float u = x + tanh_a(k * z[2]) * 1.0f;
                    float v1 = (u - z[0]) * G, y1 = v1 + z[0]; z[0] = y1 + v1;
                    float v2 = (y1 - z[1]) * G, y2 = v2 + z[1]; z[1] = y2 + v2;
                    z[2] = (y2 - y1 * 0.5f) * 0.9f;
                    y = type == 0 ? y2 : type == 1 ? x - y2 : 0.5f * (y2 + (x - y1));
                    y = tanh_a(y * 1.2f);
                } break;
                case 5: {   /* formant: three bands that morph through the vowels with the cutoff */
                    static const float VF[5][3] = {{800, 1150, 2900}, {400, 1600, 2700}, {350, 2000, 2800}, {450, 800, 2830}, {325, 700, 2530}};
                    float pos = clampf(fast_log2(fc / 40.0f) / 8.6f, 0.0f, 0.999f);
                    float v0 = type == 0 ? pos * 2.0f : type == 1 ? 3.0f + pos : pos * 4.0f;
                    int a = (int)v0; float t = v0 - a; if (a > 3) { a = 3; t = 1.0f; }
                    y = 0.0f;
                    for (int f = 0; f < 3; f++) {
                        float hzf = VF[a][f] + (VF[a + 1][f] - VF[a][f]) * t;
                        float gg = tan_small(fminf((float)M_PI * hzf * INV_SR, 1.2f)), Rr = 0.12f - reso * 0.1f + f * 0.02f;
                        float *w = &z[f * 2];
                        float hp = (x - (2.0f * Rr + gg) * w[0] - w[1]) / (1.0f + 2.0f * Rr * gg + gg * gg);
                        float bp = gg * hp + w[0]; w[0] = gg * hp + bp; w[1] = gg * bp + (gg * bp + w[1]);
                        y += bp * (f == 0 ? 1.0f : f == 1 ? 0.7f : 0.4f);
                    }
                    y *= 0.8f;
                } break;
                }
                y *= dcomp;
                in[ch] = (in[ch] * (1.0f - mix) + y * mix) * lev;
            }
            L[i0 + i] = in[0]; R[i0 + i] = in[1];
        }
    }
}

/* ================================================================== CHROMA (Tetrachrome) and COSMOS (Terrarium) */
static void run_chroma(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    int fl = FX[s->type].flav;
    void *u = s->mem;
    if (!s->ist[15]) { uchroma_init(u); s->ist[15] = 1; }
    float amt = rv(s, R_AMT, 0.5f), lev = p_level(s), mix = rv(s, R_MIX, fl == CR_FULL || fl == CR_DIFF ? 0.5f : 1.0f);
    float tilt = rv(s, R_TONE, 0.5f), rate = rv(s, R_RATE, 0.4f), tme = rv(s, R_TIME, 0.45f), sec = rv(s, R_DEPTH, 0.3f);
    int sel[4] = {-1, -1, -1, -1};
    if (fl == CR_FULL) for (int m = 0; m < 4; m++) sel[m] = ro(s, R_MSEL1 + m, 0) - 1;
    else { int m = fl == CR_CHAR ? 0 : fl == CR_MOVE ? 1 : fl == CR_DIFF ? 2 : 3; sel[m] = ro(s, R_MSEL1 + m, 0); }
    float knob[4] = {tilt, rate, tme, 0.5f};
    for (int m = 0; m < 4; m++) uchroma_set(u, m, sel[m], knob[m], amt, fl == CR_FULL ? 0.3f : sec, 0.5f);
    float dl[128], dr[128];
    for (int off = 0; off < n; off += 128) {
        int m = n - off < 128 ? n - off : 128;
        memcpy(dl, L + off, sizeof(float) * m); memcpy(dr, R + off, sizeof(float) * m);
        uchroma_process(u, L + off, R + off, m);
        for (int i = 0; i < m; i++) { L[off + i] = (dl[i] * (1.0f - mix) + L[off + i] * mix) * lev; R[off + i] = (dr[i] * (1.0f - mix) + R[off + i] * mix) * lev; }
    }
}
static void run_cosmos(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    void *u = s->mem;
    if (!s->ist[15]) { uterra_init(u); s->ist[15] = 1; s->ist[14] = -1; }
    int mode = ro(s, R_MODE, 0);
    if (mode != s->ist[14]) { uterra_set_fx(u, mode / 4, mode % 4); s->ist[14] = mode; }
    float mix = rv(s, R_MIX, 0.5f);
    uterra_set(u, rv(s, R_AMT, 0.5f), rv(s, R_FB, 0.35f), rv(s, R_SHAPE, 0.5f), (ro(s, R_DIV, 7) + 0.5f) / 12.0f,
               rv(s, R_TONE, 0.5f), rv(s, R_DEPTH, 0.3f), ro(s, R_TRIG, 0), c->bpm > 20 ? c->bpm : 120.0f);
    float wl[128], wr[128];
    for (int off = 0; off < n; off += 128) {
        int m = n - off < 128 ? n - off : 128;
        uterra_process(u, L + off, R + off, wl, wr, m);
        for (int i = 0; i < m; i++) { L[off + i] = L[off + i] * (1.0f - mix) + wl[i] * mix; R[off + i] = R[off + i] * (1.0f - mix) + wr[i] * mix; }
    }
}

/* ================================================================== RIG: the artist series */
static void run_rig(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    const float *vx = VOX(s);
    int kind = (int)vx[0];
    float maxdb = VV(vx, 1, 50.0f), midf = VV(vx, 4, 800.0f), middb = vx[5];
    int era = has(s, R_ERA) ? ro(s, R_ERA, 0) : 0;
    if (era > 0 && era <= 3 && vx[20 + 4 * (era - 1)] != 0.0f) {
        const float *e = &vx[20 + 4 * (era - 1)];
        kind = (int)e[0]; maxdb = e[1]; midf = e[2]; middb = e[3];
    }
    float gain = rv(s, R_GAIN, 0.65f), lev = p_level(s);
    float sus = rv(s, R_SUST, 0.0f), squash = has(s, R_SQUASH) ? rv(s, R_SQUASH, 0.2f) : 0.15f * vx[13];
    int amp = (int)vx[6];
    float pre = db2g(gain * maxdb + sus * 10.0f);
    float gate = rv(s, R_THRESH, 0.0f), oct = has(s, R_OCT) ? rv(s, R_OCT, 0) : vx[8], sub = has(s, R_SUB) ? rv(s, R_SUB, 0) : vx[9];
    float tone = rv(s, R_TONE, -1.0f);
    float modd = has(s, R_DEPTH) ? rv(s, R_DEPTH, 0) : vx[14], verb = has(s, R_MIX) ? rv(s, R_MIX, 0) : vx[15];
    int modt = (int)vx[19];
    float pres = vx[12] + (has(s, R_PRES) ? rv(s, R_PRES, 0.5f) * 8.0f - 2.0f : 0.0f);
    int bits = has(s, R_BITS) ? ro(s, R_BITS, 0) : 0;
    /* filters (mono): 0 tight HP, 1 pre-LP, 2 pre-mid, 3 front pedal tone, 4..6 tone stack, 7 presence, 8..12 cab, 13 post tone */
    bq_design(&s->bc[0], BQ_HP, VV(vx, 2, 80.0f), 0.7f, 0);
    bq_design(&s->bc[1], BQ_LP, VV(vx, 3, 7000.0f), 0.7f, 0);
    bq_design(&s->bc[2], BQ_PEAK, midf, 0.8f, middb);
    bq_design(&s->bc[4], BQ_LS, 120.0f, 0.7f, rv(s, R_BASS, 0));
    bq_design(&s->bc[5], BQ_PEAK, VV(vx, 11, 700.0f), 0.7f, rv(s, R_MID, 0) + (amp == 3 ? -3.0f : amp == 2 ? -2.0f : 0.0f));
    bq_design(&s->bc[6], BQ_HS, 2800.0f, 0.7f, rv(s, R_TREB, 0));
    bq_design(&s->bc[7], BQ_HS, 4500.0f, 0.7f, pres);
    bq_design(&s->bc[8], BQ_HP, amp == 0 ? 60.0f : 75.0f, 0.7f, 0);
    bq_design(&s->bc[9], BQ_PEAK, VV(vx, 17, 105.0f), 1.2f, 4.0f);
    bq_design(&s->bc[10], BQ_LP, VV(vx, 7, 4800.0f), 0.8f, 0);
    bq_design(&s->bc[11], BQ_LP, VV(vx, 7, 4800.0f) * 1.3f, 0.6f, 0);
    bq_design(&s->bc[12], BQ_PEAK, 2300.0f, 1.4f, 2.0f);
    if (tone >= 0.0f) bq_design(&s->bc[13], BQ_LP, hz_log(tone, 900.0f, 9000.0f), 0.6f, 0);
    float irvol = db2g(rv(s, R_IRVOL, 0.0f));
    const ir_kernel_t *ir = s->irk[0];
    int use_ir = ir && s->ir_want > 0 && s->ir_have == s->ir_want;
    int front = (int)vx[16];
    float fgain = db2g(VV(vx, 18, 0.5f) * 30.0f);
    float ca = ms_coef(vx[13] >= 2 ? 1.0f : 8.0f), cr = ms_coef(140.0f), cthr = -12.0f - 26.0f * squash, crat = 2.0f + 8.0f * squash;
    float post = (amp == 0 || amp == 3 ? 0.55f : 0.32f) * db2g(vx[10]);
    float pw = 1.0f + (amp == 2 ? 4.0f : amp == 4 ? 2.0f : 3.0f) * gain;
    float q = bits ? fast_exp2(optnum(pp(s, R_BITS)->opts, bits) - 1.0f) : 0.0f;
    float det[128], gg[128], mono[128], cab[128];
    for (int off = 0; off < n; off += 128) {
        int m = n - off < 128 ? n - off : 128;
        for (int i = 0; i < m; i++) det[i] = mono[i] = 0.5f * (L[off + i] + R[off + i]);
        gate_gain(s, det, gg, m, gate, 50);
        for (int i = 0; i < m; i++) {
            float x = mono[i];
            if (squash > 0.001f || sus > 0.0f) {   /* the comp in front: evens the pick, adds sustain */
                float e = env_run(&s->env[0], x, ca, cr);
                float gr = gr_soft(g2db(e + 1e-9f) - (cthr - sus * 12.0f), crat + sus * 6.0f, 6.0f);
                x *= db2g(-gr * 0.9f + (-cthr) * 0.35f * (squash + sus));
            }
            x = bq_run(&s->bc[0], &s->bs[0][0], x);
            if (front) { float f = clip_kind(front, x * fgain, 0.4f, s, 1, 0.5f); x = f * 0.4f; }
            float h = bq_run(&s->bc[2], &s->bs[2][0], bq_run(&s->bc[1], &s->bs[1][0], x)) * pre;
            float y = clip_kind(kind ? kind : 3, h, 0.3f, s, 0, gain);
            if (kind == 6 || kind == 7 || kind == 10 || kind == 12 || kind == 15 || kind == 18) y -= op_lp(&s->op[2], y, 0.0017f);
            if (oct > 0.0f) { float o = softclip(fabsf(h) * 1.5f); o -= op_lp(&s->op[3], o, 0.0017f); y += softclip(o * 2.0f) * oct * 0.6f; }
            if (sub > 0.0f) {   /* a flip-flop an octave below, shaped by the note's envelope */
                float sgn = h > 0.02f ? 1.0f : h < -0.02f ? -1.0f : s->st[30];
                if (sgn > 0.0f && s->st[30] <= 0.0f) s->st[31] = -s->st[31] + (s->st[31] == 0.0f ? 1.0f : 0.0f);
                s->st[30] = sgn;
                float ev = env_run(&s->env[1], y, ms_coef(2.0f), ms_coef(60.0f));
                y += op_lp(&s->op[4], s->st[31] * ev, 0.02f) * sub * 2.0f;
            }
            /* the amp */
            if (amp == 2) { y = op_hp(&s->op[5], y, 0.02f) * 5.0f; y = diode(y, 0.2f); }
            else if (amp == 1) { y = op_hp(&s->op[5], y, 0.02f) * 2.0f; y = diode(y, 0.3f); }
            for (int b = 4; b <= 6; b++) y = bq_run(&s->bc[b], &s->bs[b][0], y);
            y = amp == 4 ? hardclip(y * pw * 0.8f) / (pw * 0.6f) : softclip(y * pw) / pw * 1.4f;
            y = bq_run(&s->bc[7], &s->bs[7][0], y);
            if (tone >= 0.0f) { float lp = bq_run(&s->bc[13], &s->bs[13][0], y); y = lp + (y - lp) * tone * 0.5f; }
            if (q > 0.0f) y = ffloor(y * q + 0.5f) / q;
            mono[i] = y * post;
        }
        if (use_ir) ir_process((ir_kernel_t *)ir, s->index, mono, cab, m);
        else for (int i = 0; i < m; i++) { float y = mono[i]; for (int b = 8; b <= 12; b++) y = bq_run(&s->bc[b], &s->bs[b][0], y); cab[i] = y; }
        for (int i = 0; i < m; i++) {
            float y = cab[i] * irvol * gg[i];
            float l = y, r = y;
            if (modd > 0.0f) {   /* chorus, vibe, glide or phase after the cab */
                dl_push(&s->sh[0], y);
                if (modt == 2) {
                    float w = lfo_run(&s->lfo[0], 0.35f, W_SMOOTH) * 0.6f + lfo_run(&s->lfo[1], 4.5f, W_SINE) * 0.05f;
                    float d = 30.0f + w * 25.0f * modd;
                    l = dl_read3(&s->sh[0], d); r = dl_read3(&s->sh[0], d + 6.0f * modd);
                } else if (modt == 1 || modt == 3) {
                    float ph = lfo_run(&s->lfo[0], modt == 1 ? 1.6f : 0.5f, W_SINE);
                    float a = 0.4f + 0.45f * ph * modd, v = y;
                    for (int k = 0; k < 4; k++) { float z = s->st[34 + k]; float o = -a * v + z; s->st[34 + k] = v + a * o; v = o; }
                    l = r = 0.5f * (y + v) * 1.3f;
                    if (modt == 1) { l = y * (1.0f - 0.3f * modd) + v * 0.6f * modd; r = y * (1.0f - 0.3f * modd) - v * 0.3f * modd + v * 0.3f; }
                } else {
                    float p1 = lfo_run(&s->lfo[0], 0.8f, W_SINE), p2 = lfo_run(&s->lfo[1], 0.8f * 1.13f, W_SINE);
                    float d1 = 300.0f + 120.0f * p1 * modd, d2 = 330.0f + 120.0f * p2 * modd;
                    l = y + dl_read(&s->sh[0], d1) * 0.7f * modd; r = y + dl_read(&s->sh[0], d2) * 0.7f * modd;
                }
            }
            L[off + i] = l; R[off + i] = r;
        }
        if (verb > 0.0f) {
            float vin[128], vl[128], vr[128];
            for (int i = 0; i < m; i++) vin[i] = 0.5f * (L[off + i] + R[off + i]);
            fdn8(s, vin, vl, vr, m, 1.2f + 3.5f * verb, 1.3f, 5000.0f, 5.0f, 0);
            for (int i = 0; i < m; i++) { L[off + i] += vl[i] * verb * 0.5f; R[off + i] += vr[i] * verb * 0.5f; }
        }
        for (int i = 0; i < m; i++) { L[off + i] *= lev; R[off + i] *= lev; }
    }
}

/* ================================================================== NAM: a neural amp capture (4.0 beta 5)
 * Model knob = which .nam in NAM/ (the engine loads it into s->nam off the audio thread), Input drives it, a gate in
 * front, a three-band EQ after, mix and level. */
#include "nam.h"
static void run_nam(slot_t *s, float *L, float *R, int n, const fxctx_t *c) {
    (void)c;
    nam_model_t *m = (nam_model_t *)s->nam;
    int ok = m && s->ir_want > 0 && s->ir_have == s->ir_want;
    float ing = db2g((rv(s, R_GAIN, 0.5f) - 0.5f) * 24.0f), gate = rv(s, R_THRESH, 0.0f);
    float mix = rv(s, R_MIX, 1.0f), lev = p_level(s);
    bq_design(&s->bc[0], BQ_LS, 120.0f, 0.7f, rv(s, R_BASS, 0.0f));
    bq_design(&s->bc[1], BQ_PEAK, 750.0f, 0.7f, rv(s, R_MID, 0.0f));
    bq_design(&s->bc[2], BQ_HS, 3200.0f, 0.7f, rv(s, R_TREB, 0.0f));
    float x[128], y[128], gg[128];
    for (int off = 0; off < n; off += 128) {
        int k = n - off < 128 ? n - off : 128;
        for (int i = 0; i < k; i++) x[i] = 0.5f * (L[off + i] + R[off + i]) * ing;
        if (gate > 0.0f) gate_gain(s, x, gg, k, gate, 50); else for (int i = 0; i < k; i++) gg[i] = 1.0f;
        for (int i = 0; i < k; i++) x[i] *= gg[i];
        if (ok) nam_process(m, 0, x, y, k); else memcpy(y, x, sizeof(float) * k);
        for (int i = 0; i < k; i++) {
            float v = bq_run(&s->bc[2], &s->bs[2][0], bq_run(&s->bc[1], &s->bs[1][0], bq_run(&s->bc[0], &s->bs[0][0], y[i])));
            L[off + i] = (L[off + i] * (1.0f - mix) + v * mix) * lev;
            R[off + i] = (R[off + i] * (1.0f - mix) + v * mix) * lev;
        }
    }
}
