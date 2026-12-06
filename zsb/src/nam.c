/* nam.c -- see nam.h.
 *
 * WaveNet math follows NeuralAmpModelerCore (wavenet.cpp): per layer array a 1x1 "rechannel", then per layer a
 * dilated conv + input mixin of the condition (the dry input), activation (or tanh*sigmoid gating), the head
 * accumulator += z, and the residual += 1x1(z); the array's head rechannel feeds the next array; output =
 * head_scale * last head. Weight order: Conv1D [out][in][tap] then bias; Conv1x1 [out][in] then bias.
 * The A2 single-stack layout is the one checked bit-exact against NAM Core in the ZoomMultistompZDL A2 Lite
 * prototype (tools/nam_prototype/generate.py): pre 1x1, layers (conv + bias, mixin, layer1x1 + bias), then a
 * kernel-16 head conv over the head accumulator, its bias, and a final scale. */
#include "nam.h"
#include "json.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { ACT_TANH, ACT_RELU, ACT_LEAKY, ACT_SIGMOID, ACT_HARDTANH, ACT_NONE };
#define MAXC 64
#define NAM_MAX_MACS 12000   /* per sample; ~530 M multiply-adds a second at 44.1 kHz */

typedef struct {
    int K, d, gated, act;
    float slope;
    float *W;     /* [K][Cz][C] */
    float *b;     /* [Cz] */
    float *mix;   /* [Cz] (condition size 1) */
    float *W1;    /* [C][C] */
    float *b1;    /* [C] */
    int ring_len; /* (parse-time, unused by the block path) */
    int off;      /* state offset (floats): C channels x stride S, channel-major */
    int H, S;     /* history length (K-1)*d, stride H + NB */
} wl_t;

typedef struct {
    int in, C, head, headK;
    float *rech;   /* [C][in] */
    float *headW;  /* [headK][head][C] */
    float *headB;  /* [head] or NULL */
    int nl;
    wl_t *L;
    int head_ring, head_off;   /* head accumulator history: C channels x hS, hH = headK - 1 */
    int hH, hS;
} wa_t;

typedef struct { int in, H; float *W, *b, *h0, *c0; } ll_t;   /* W: [4H][in+H] */

struct nam_model {
    char name[64], kind[16];
    int is_lstm;
    int na; wa_t *A;
    float head_scale;
    int nll; ll_t *LL; float *lw; float lb;
    float *weights; int nweights;
    int state_floats;
    float *state[NAM_SLOTS];
    unsigned pos[NAM_SLOTS];
    int macs;
    float *scratch;   /* block work buffers, shared by the slots (one audio thread) */
};
#define NB 128   /* block size of the block-wise WaveNet (the engine never runs more than 128 frames) */
static int wavenet_layout(struct nam_model *m);

static int pow2ge(int n) { int p = 1; while (p < n) p <<= 1; return p; }

static int act_of(const jv_t *a, float *slope) {
    *slope = 0.01f;
    const char *s = NULL;
    if (a && a->type == J_STR) s = a->str;
    else if (a && a->type == J_OBJ) { s = json_str(json_get(a, "type"), NULL); *slope = (float)json_num(json_get(a, "negative_slope"), 0.01); }
    if (!s) return ACT_TANH;
    if (!strcmp(s, "Tanh") || !strcmp(s, "Fasttanh")) return ACT_TANH;
    if (!strcmp(s, "ReLU")) return ACT_RELU;
    if (!strcmp(s, "LeakyReLU")) return ACT_LEAKY;
    if (!strcmp(s, "Sigmoid")) return ACT_SIGMOID;
    if (!strcmp(s, "Hardtanh")) return ACT_HARDTANH;
    if (!strcmp(s, "None") || !strcmp(s, "Identity")) return ACT_NONE;
    return -1;
}

static inline float act(float x, int a, float slope) {
    switch (a) {
    case ACT_TANH: return tanhf(x);
    case ACT_RELU: return x > 0 ? x : 0;
    case ACT_LEAKY: return x > 0 ? x : x * slope;
    case ACT_SIGMOID: return 1.0f / (1.0f + expf(-x));
    case ACT_HARDTANH: return x > 1 ? 1 : x < -1 ? -1 : x;
    default: return x;
    }
}
static inline float sigm(float x) { return 1.0f / (1.0f + expf(-x)); }

/* weight cursor */
typedef struct { const float *w; int n, at, bad; } wc_t;
static float *take(wc_t *c, int n) {
    if (c->at + n > c->n) { c->bad = 1; return NULL; }
    float *p = (float *)c->w + c->at;
    c->at += n;
    return p;
}
/* copy a [out][in][tap] block into [tap][out][in] */
static float *take_conv(wc_t *c, int out, int in, int K) {
    float *src = take(c, out * in * K);
    if (!src) return NULL;
    float *dst = malloc(sizeof(float) * out * in * K);
    if (!dst) { c->bad = 1; return NULL; }
    for (int o = 0; o < out; o++)
        for (int i = 0; i < in; i++)
            for (int k = 0; k < K; k++) dst[(k * out + o) * in + i] = src[(o * in + i) * K + k];
    return dst;
}

static int fail(char *err, int len, const char *msg) { if (err) snprintf(err, len, "%s", msg); return 0; }

/* the standard NAM WaveNet (config.layers = layer arrays) */
static int parse_wavenet(nam_model_t *m, const jv_t *cfg, wc_t *c, char *err, int el) {
    const jv_t *layers = json_get(cfg, "layers");
    if (!layers || layers->type != J_ARR || layers->count < 1 || layers->count > 8) return fail(err, el, "no layer arrays");
    m->na = layers->count;
    m->A = calloc(m->na, sizeof(wa_t));
    int state = 0;
    for (int a = 0; a < m->na; a++) {
        const jv_t *l = json_at(layers, a);
        wa_t *A = &m->A[a];
        A->in = (int)json_num(json_get(l, "input_size"), 1);
        A->C = (int)json_num(json_get(l, "channels"), 0);
        A->head = (int)json_num(json_get(l, "head_size"), 1);
        A->headK = 1;
        int K = (int)json_num(json_get(l, "kernel_size"), 0);
        int gated = (int)json_num(json_get(l, "gated"), 0);
        int head_bias = (int)json_num(json_get(l, "head_bias"), 0);
        int cond = (int)json_num(json_get(l, "condition_size"), 1);
        float slope; int ac = act_of(json_get(l, "activation"), &slope);
        const jv_t *dil = json_get(l, "dilations");
        const jv_t *sl = json_get(l, "slimmable");
        if (sl && sl->type != J_NULL && !(sl->type == J_BOOL && !sl->num)) return fail(err, el, "slimmable WaveNet layers are not supported");
        if (A->C < 1 || A->C > MAXC || K < 1 || K > 32 || cond != 1 || ac < 0 || !dil || dil->type != J_ARR || A->in > MAXC || A->head > MAXC)
            return fail(err, el, "unsupported WaveNet layer array");
        if (a > 0 && (A->in != m->A[a - 1].C || A->C != m->A[a - 1].head)) return fail(err, el, "layer arrays do not chain");
        if (a == 0 && A->in != 1) return fail(err, el, "first array must take 1 input");
        A->rech = take(c, A->C * A->in);
        A->nl = dil->count;
        A->L = calloc(A->nl, sizeof(wl_t));
        int Cz = gated ? 2 * A->C : A->C;
        for (int i = 0; i < A->nl; i++) {
            wl_t *L = &A->L[i];
            L->K = K; L->d = (int)json_num(json_at(dil, i), 1); L->gated = gated; L->act = ac; L->slope = slope;
            L->W = take_conv(c, Cz, A->C, K);
            L->b = take(c, Cz);
            L->mix = take(c, Cz);
            L->W1 = take(c, A->C * A->C);
            L->b1 = take(c, A->C);
            L->ring_len = pow2ge((K - 1) * L->d + 1);
            L->off = state; state += L->ring_len * A->C;
            m->macs += K * Cz * A->C + Cz + A->C * A->C;
        }
        float *hw = take(c, A->head * A->C);
        if (hw) { A->headW = malloc(sizeof(float) * A->head * A->C); if (A->headW) memcpy(A->headW, hw, sizeof(float) * A->head * A->C); }
        A->headB = head_bias ? take(c, A->head) : NULL;
        A->head_ring = 1; A->head_off = state; state += A->C;
        m->macs += A->head * A->C + A->C * A->in;
    }
    float *hs = take(c, 1);
    m->head_scale = hs ? *hs : (float)json_num(json_get(cfg, "head_scale"), 1.0);
    m->state_floats = state;
    snprintf(m->kind, sizeof m->kind, "WaveNet");
    return !c->bad;
}

/* the A2 single-stack layout */
static int parse_a2(nam_model_t *m, const jv_t *cfg, wc_t *c, char *err, int el) {
    const jv_t *layers = json_get(cfg, "layers");
    if (!layers || layers->type != J_ARR || layers->count != 1) return fail(err, el, "A2: expected one layer stack");
    const jv_t *l = json_at(layers, 0);
    int C = (int)json_num(json_get(l, "channels"), 0);
    int bott = (int)json_num(json_get(l, "bottleneck"), C);
    const jv_t *ks = json_get(l, "kernel_sizes"), *ds = json_get(l, "dilations"), *acts = json_get(l, "activation");
    const jv_t *gm = json_get(l, "gating_mode"), *hd = json_get(l, "head"), *l1 = json_get(l, "layer1x1"), *h1 = json_get(l, "head1x1");
    if (C < 1 || C > MAXC || bott != C || !ks || !ds || ks->count != ds->count || ks->count < 1) return fail(err, el, "A2: unsupported channel layout");
    if ((int)json_num(json_get(l, "input_size"), 1) != 1 || (int)json_num(json_get(l, "condition_size"), 1) != 1) return fail(err, el, "A2: unsupported input");
    if (!l1 || !json_num(json_get(l1, "active"), 1) || json_num(json_get(l1, "groups"), 1) != 1) return fail(err, el, "A2: unsupported 1x1 layer");
    if (h1 && json_num(json_get(h1, "active"), 0)) return fail(err, el, "A2: head 1x1 not supported");
    if (json_num(json_get(l, "groups_input"), 1) != 1 || json_num(json_get(l, "groups_input_mixin"), 1) != 1) return fail(err, el, "A2: grouped convs not supported");
    for (const jv_t *k = l->child; k; k = k->next)
        if (k->key && strstr(k->key, "film") && k->type == J_OBJ && json_num(json_get(k, "active"), 0)) return fail(err, el, "A2: FiLM layers not supported");
    if (json_get(l, "slimmable") && json_get(l, "slimmable")->type != J_NULL && json_num(json_get(l, "slimmable"), 0)) return fail(err, el, "A2: nested slimmable not supported");
    if (!hd || (int)json_num(json_get(hd, "out_channels"), 1) != 1) return fail(err, el, "A2: unsupported head");
    if (gm) for (const jv_t *g = gm->child; g; g = g->next) if (g->type == J_STR && strcmp(g->str, "none")) return fail(err, el, "A2: gated layers not supported");
    m->na = 1;
    m->A = calloc(1, sizeof(wa_t));
    wa_t *A = &m->A[0];
    A->in = 1; A->C = C; A->head = 1; A->headK = (int)json_num(json_get(hd, "kernel_size"), 1);
    if (A->headK < 1 || A->headK > 64) return fail(err, el, "A2: head kernel too large");
    A->rech = take(c, C);
    A->nl = ks->count;
    A->L = calloc(A->nl, sizeof(wl_t));
    int state = 0;
    for (int i = 0; i < A->nl; i++) {
        wl_t *L = &A->L[i];
        L->K = (int)json_num(json_at(ks, i), 1); L->d = (int)json_num(json_at(ds, i), 1);
        if (L->K < 1 || L->K > 64 || L->d < 1 || L->d > 4096) return fail(err, el, "A2: unsupported kernel/dilation");
        const jv_t *ai = acts && acts->type == J_ARR ? json_at(acts, i) : acts;
        L->act = act_of(ai, &L->slope);
        if (L->act < 0) return fail(err, el, "A2: unsupported activation");
        L->W = take_conv(c, C, C, L->K);
        L->b = take(c, C);
        L->mix = take(c, C);
        L->W1 = take(c, C * C);
        L->b1 = take(c, C);
        L->ring_len = pow2ge((L->K - 1) * L->d + 1);
        L->off = state; state += L->ring_len * C;
        m->macs += L->K * C * C + C + C * C;
    }
    /* head conv: stored [in j][tap k] for out 1 -> [k][0][j] */
    float *hw = take(c, C * A->headK);
    if (hw) {
        A->headW = malloc(sizeof(float) * C * A->headK);
        if (A->headW) for (int j = 0; j < C; j++) for (int k = 0; k < A->headK; k++) A->headW[k * C + j] = hw[j * A->headK + k];
    }
    A->headB = json_num(json_get(hd, "bias"), 1) ? take(c, 1) : NULL;
    float *sc = take(c, 1);
    m->head_scale = sc ? *sc : 1.0f;
    A->head_ring = pow2ge(A->headK);
    A->head_off = state; state += A->head_ring * C;
    m->macs += C * A->headK + C;
    m->state_floats = state;
    snprintf(m->kind, sizeof m->kind, "A2");
    return !c->bad;
}

static int parse_lstm(nam_model_t *m, const jv_t *cfg, wc_t *c, char *err, int el) {
    int nl = (int)json_num(json_get(cfg, "num_layers"), 0), in = (int)json_num(json_get(cfg, "input_size"), 1);
    int H = (int)json_num(json_get(cfg, "hidden_size"), 0);
    if (nl < 1 || nl > 4 || H < 1 || H > 64 || in != 1) return fail(err, el, "unsupported LSTM");
    m->is_lstm = 1; m->nll = nl;
    m->LL = calloc(nl, sizeof(ll_t));
    int state = 0;
    for (int i = 0; i < nl; i++) {
        ll_t *L = &m->LL[i];
        L->in = i == 0 ? in : H; L->H = H;
        L->W = take(c, 4 * H * (L->in + H));
        L->b = take(c, 4 * H);
        L->h0 = take(c, H);
        L->c0 = take(c, H);
        state += 2 * H;
        m->macs += 4 * H * (L->in + H);
    }
    m->lw = take(c, H);
    float *b = take(c, 1);
    m->lb = b ? *b : 0;
    m->state_floats = state;
    snprintf(m->kind, sizeof m->kind, "LSTM");
    return !c->bad;
}

static int parse_model(nam_model_t *m, const jv_t *root, char *err, int el) {
    const char *arch = json_str(json_get(root, "architecture"), "");
    const jv_t *cfg = json_get(root, "config");
    if (!strcmp(arch, "SlimmableContainer")) {
        /* NAM picks the last (fullest) submodel; on this CPU take the fullest one within the budget,
         * else the lightest that loads */
        const jv_t *subs = json_get(cfg, "submodels");
        for (int pass = 0; pass < 2; pass++)
            for (int i = subs ? subs->count - 1 : -1; i >= 0; i--) {
                const jv_t *sm = json_get(json_at(subs, pass ? subs->count - 1 - i : i), "model");
                if (sm && parse_model(m, sm, err, el) && (pass || m->macs <= NAM_MAX_MACS)) return 1;
                /* reset partially parsed state and try the next submodel */
                for (int a = 0; a < m->na; a++) { for (int k = 0; k < m->A[a].nl; k++) free(m->A[a].L[k].W); free(m->A[a].L); free(m->A[a].headW); }
                free(m->A); m->A = NULL; m->na = 0; m->macs = 0; free(m->LL); m->LL = NULL; m->is_lstm = 0;
            }
        return fail(err, el, "no supported submodel in this container");
    }
    const jv_t *w = json_get(root, "weights");
    if (!w || w->type != J_ARR || w->count < 4) return fail(err, el, "no weights");
    free(m->weights);
    m->nweights = w->count;
    m->weights = malloc(sizeof(float) * w->count);
    if (!m->weights) return fail(err, el, "out of memory");
    int i = 0;
    for (const jv_t *v = w->child; v; v = v->next) m->weights[i++] = (float)json_num(v, 0);
    wc_t c = {m->weights, m->nweights, 0, 0};
    int ok;
    if (!strcmp(arch, "WaveNet")) {
        const jv_t *l0 = json_at(json_get(cfg, "layers"), 0);
        ok = json_get(l0, "kernel_sizes") ? parse_a2(m, cfg, &c, err, el) : parse_wavenet(m, cfg, &c, err, el);
    } else if (!strcmp(arch, "LSTM")) ok = parse_lstm(m, cfg, &c, err, el);
    else return fail(err, el, "unsupported architecture (WaveNet, A2 or LSTM only)");
    if (ok && c.at != c.n) return fail(err, el, "weight count does not match the architecture");
    if (!ok && err && !err[0]) snprintf(err, el, "too few weights for this architecture");
    return ok;
}

nam_model_t *nam_load(const char *path, char *err, int el) {
    if (err) err[0] = 0;
    size_t len;
    char *txt = read_file(path, &len, 64u << 20);
    if (!txt) { fail(err, el, "cannot read file"); return NULL; }
    jv_t *root = json_parse(txt, len);
    free(txt);
    if (!root) { fail(err, el, "not valid JSON"); return NULL; }
    nam_model_t *m = calloc(1, sizeof *m);
    int ok = m && parse_model(m, root, err, el);
    if (ok) {
        const jv_t *md = json_get(root, "metadata");
        const char *nm = json_str(json_get(md, "name"), NULL);
        if (!nm || !nm[0]) { nm = strrchr(path, '/'); nm = nm ? nm + 1 : path; }
        snprintf(m->name, sizeof m->name, "%s", nm);
        char *dot = strrchr(m->name, '.');
        if (dot && !strcmp(dot, ".nam")) *dot = 0;
        if (!m->is_lstm && !wavenet_layout(m)) { ok = 0; fail(err, el, "out of memory"); }
        for (int s = 0; s < NAM_SLOTS && ok; s++) {
            m->state[s] = calloc((size_t)m->state_floats + 4, sizeof(float));
            if (!m->state[s]) { ok = 0; fail(err, el, "out of memory"); }
        }
        for (int s = 0; s < NAM_SLOTS && ok; s++) nam_reset(m, s);
    }
    json_free(root);
    if (!ok) { nam_free(m); return NULL; }
    return m;
}

void nam_free(nam_model_t *m) {
    if (!m) return;
    for (int a = 0; a < m->na; a++) {
        for (int k = 0; k < m->A[a].nl; k++) free(m->A[a].L[k].W);
        free(m->A[a].L);
        free(m->A[a].headW);
    }
    free(m->A);
    free(m->LL);
    for (int s = 0; s < NAM_SLOTS; s++) free(m->state[s]);
    free(m->weights);
    free(m->scratch);
    free(m);
}

const char *nam_name(const nam_model_t *m) { return m ? m->name : ""; }
const char *nam_kind(const nam_model_t *m) { return m ? m->kind : ""; }
int nam_macs(const nam_model_t *m) { return m ? m->macs : 0; }

static void wavenet_block(nam_model_t *m, float *st, const float *x, float *y, int n);
static int receptive_field(const nam_model_t *m) {
    int r = 1;
    for (int a = 0; a < m->na; a++) {
        for (int l = 0; l < m->A[a].nl; l++) r += (m->A[a].L[l].K - 1) * m->A[a].L[l].d;
        r += m->A[a].headK - 1;
    }
    return r;
}

/* state layout for the block path: every layer keeps (K-1)*d frames of its input per channel, channel-major
 * with room for one block after it; every layer array keeps headK-1 frames of its head accumulator */
static int wavenet_layout(nam_model_t *m) {
    int st = 0;
    for (int a = 0; a < m->na; a++) {
        wa_t *A = &m->A[a];
        for (int l = 0; l < A->nl; l++) {
            wl_t *L = &A->L[l];
            L->H = (L->K - 1) * L->d; L->S = L->H + NB; L->off = st; st += A->C * L->S;
        }
        A->hH = A->headK - 1; A->hS = A->hH + NB; A->head_off = st; st += A->C * A->hS;
    }
    m->state_floats = st;
    m->scratch = calloc((size_t)(2 * MAXC + 4 * MAXC) * NB, sizeof(float));
    if (m->scratch) memset(m->scratch, 0, sizeof(float) * (2 * MAXC + 4 * MAXC) * NB);   /* fault pages in off the audio thread */
    return m->scratch != NULL;
}

/* settle a state on silence for the receptive field, as NAM Core's prewarm does */
static void prewarm(nam_model_t *m, float *st) {
    float z[NB] = {0}, o[NB];
    for (int left = receptive_field(m); left > 0; left -= NB) wavenet_block(m, st, z, o, left < NB ? left : NB);
}

void nam_reset(nam_model_t *m, int s) {
    if (!m || s < 0 || s >= NAM_SLOTS || !m->state[s]) return;
    memset(m->state[s], 0, sizeof(float) * m->state_floats);
    m->pos[s] = 0;
    if (!m->is_lstm) {
        if (s > 0 && m->state[0]) memcpy(m->state[s], m->state[0], sizeof(float) * m->state_floats);   /* slot 0 is warmed first */
        else prewarm(m, m->state[s]);
    }
    if (m->is_lstm) {
        float *st = m->state[s];
        for (int i = 0; i < m->nll; i++) {
            ll_t *L = &m->LL[i];
            memcpy(st, L->h0, sizeof(float) * L->H); memcpy(st + L->H, L->c0, sizeof(float) * L->H);
            st += 2 * L->H;
        }
    }
}

/* tanh as the depth-10 continued-fraction convergent, clamped at 7.5: |error| < 7e-7 in float, and vectorisable
 * (libm tanhf is neither cheap nor inlinable) */
static inline float ftanh(float x) {
    x = x > 7.5f ? 7.5f : x < -7.5f ? -7.5f : x;
    float y = x * x;
    float p = 1.0f + y * (1.428571429e-01f + y * (4.678362573e-03f + y * (4.914246400e-05f + y * (1.560078222e-07f + y * 7.273091946e-11f))));
    float q = 1.0f + y * (4.761904762e-01f + y * (3.007518797e-02f + y * (5.503955968e-04f + y * (3.276164267e-06f + y * 4.800240684e-09f))));
    float r = x * p / q;
    return r > 1.0f ? 1.0f : r < -1.0f ? -1.0f : r;
}

static void act_block(float *restrict z, int n, int a, float slope) {
    switch (a) {
    case ACT_TANH: for (int t = 0; t < n; t++) z[t] = ftanh(z[t]); break;
    case ACT_RELU: for (int t = 0; t < n; t++) z[t] = z[t] > 0 ? z[t] : 0; break;
    case ACT_LEAKY: for (int t = 0; t < n; t++) z[t] = z[t] > 0 ? z[t] : z[t] * slope; break;
    case ACT_SIGMOID: for (int t = 0; t < n; t++) z[t] = 0.5f + 0.5f * ftanh(0.5f * z[t]); break;
    case ACT_HARDTANH: for (int t = 0; t < n; t++) z[t] = z[t] > 1 ? 1 : z[t] < -1 ? -1 : z[t]; break;
    default: break;
    }
}

/* one block through the WaveNet, layer by layer: every inner loop runs over time, contiguous, so the
 * compiler vectorises it (NEON on the MPC) -- the same arithmetic as the per-sample form, reordered */
static void wavenet_block(nam_model_t *m, float *st, const float *x, float *y, int n) {
    float *zb = m->scratch;                 /* [2*MAXC][NB] layer pre-activations */
    float *rout = zb + 2 * MAXC * NB;       /* [MAXC][NB] last layer's residual out */
    float *prev = rout + MAXC * NB;         /* [MAXC][NB] array input */
    float *hout = prev + MAXC * NB;         /* [MAXC][NB] head out of the previous array */
    float *hnext = hout + MAXC * NB;        /* [MAXC][NB] */
    int prevC = 1;
    memcpy(prev, x, sizeof(float) * n);
    for (int a = 0; a < m->na; a++) {
        wa_t *A = &m->A[a];
        int C = A->C;
        float *hst = st + A->head_off;
        /* rechannel into layer 0's input slot; head accumulator starts at 0 or at the previous array's head */
        {
            wl_t *L0 = &A->L[0];
            for (int o = 0; o < C; o++) {
                float *restrict d = st + L0->off + o * L0->S + L0->H;
                for (int t = 0; t < n; t++) d[t] = 0;
                for (int i = 0; i < A->in && i < prevC; i++) {
                    float w = A->rech[o * A->in + i];
                    const float *restrict p = prev + i * NB;
                    for (int t = 0; t < n; t++) d[t] += w * p[t];
                }
                float *restrict h = hst + o * A->hS + A->hH;
                if (a == 0) for (int t = 0; t < n; t++) h[t] = 0;
                else memcpy(h, hout + o * NB, sizeof(float) * n);
            }
        }
        for (int l = 0; l < A->nl; l++) {
            wl_t *L = &A->L[l];
            int Cz = L->gated ? 2 * C : C;
            float *R = st + L->off;
            for (int o = 0; o < Cz; o++) {
                float *restrict z = zb + o * NB;
                float b = L->b[o], mx = L->mix[o];
                for (int t = 0; t < n; t++) z[t] = b + mx * x[t];
            }
            for (int k = 0; k < L->K; k++) {
                int off = L->H - (L->K - 1 - k) * L->d;
                const float *W = L->W + k * Cz * C;
                for (int o = 0; o < Cz; o++) {
                    float *restrict z = zb + o * NB;
                    for (int i = 0; i < C; i++) {
                        float w = W[o * C + i];
                        const float *restrict r = R + i * L->S + off;
                        for (int t = 0; t < n; t++) z[t] += w * r[t];
                    }
                }
            }
            if (L->gated) {
                for (int o = 0; o < C; o++) {
                    float *restrict z = zb + o * NB, *restrict g = zb + (o + C) * NB;
                    act_block(z, n, L->act, L->slope);
                    for (int t = 0; t < n; t++) z[t] *= 0.5f + 0.5f * ftanh(0.5f * g[t]);
                }
            } else for (int o = 0; o < C; o++) act_block(zb + o * NB, n, L->act, L->slope);
            for (int o = 0; o < C; o++) {
                float *restrict h = hst + o * A->hS + A->hH;
                const float *restrict z = zb + o * NB;
                for (int t = 0; t < n; t++) h[t] += z[t];
            }
            /* residual: next layer's input slot (or rout after the last layer) */
            wl_t *Ln = l + 1 < A->nl ? &A->L[l + 1] : NULL;
            for (int o = 0; o < C; o++) {
                float *restrict d = Ln ? st + Ln->off + o * Ln->S + Ln->H : rout + o * NB;
                const float *restrict r = R + o * L->S + L->H;
                float b1 = L->b1[o];
                for (int t = 0; t < n; t++) d[t] = r[t] + b1;
                for (int i = 0; i < C; i++) {
                    float w = L->W1[o * C + i];
                    const float *restrict z = zb + i * NB;
                    for (int t = 0; t < n; t++) d[t] += w * z[t];
                }
            }
            /* slide this layer's history by n */
            if (L->H) for (int c = 0; c < C; c++) memmove(R + c * L->S, R + c * L->S + n, sizeof(float) * L->H);
        }
        /* head: 1x1 rechannel (standard) or the A2 kernel-headK conv over the accumulator history */
        for (int o = 0; o < A->head; o++) {
            float *restrict d = hnext + o * NB;
            float b = A->headB ? A->headB[o] : 0;
            for (int t = 0; t < n; t++) d[t] = b;
            for (int k = 0; k < A->headK; k++) {
                const float *w = A->headW + (k * A->head + o) * C;
                int off = A->hH - (A->headK - 1 - k);
                for (int i = 0; i < C; i++) {
                    float wi = w[i];
                    const float *restrict h = hst + i * A->hS + off;
                    for (int t = 0; t < n; t++) d[t] += wi * h[t];
                }
            }
        }
        if (A->hH) for (int c = 0; c < C; c++) memmove(hst + c * A->hS, hst + c * A->hS + n, sizeof(float) * A->hH);
        memcpy(hout, hnext, sizeof(float) * A->head * NB);
        memcpy(prev, rout, sizeof(float) * C * NB);
        prevC = C;
    }
    for (int t = 0; t < n; t++) y[t] = m->head_scale * hout[t];
}

static float lstm_sample(nam_model_t *m, float *st, float x) {
    float xh[2 * MAXC + 1], g[4 * MAXC];
    float in0 = x;
    const float *inp = &in0;
    int nin = 1;
    for (int i = 0; i < m->nll; i++) {
        ll_t *L = &m->LL[i];
        int H = L->H, ncol = L->in + H;
        float *h = st, *c = st + H;
        memcpy(xh, inp, sizeof(float) * nin);
        memcpy(xh + nin, h, sizeof(float) * H);
        for (int r = 0; r < 4 * H; r++) {
            const float *w = L->W + r * ncol;
            float s = L->b[r];
            for (int j = 0; j < ncol; j++) s += w[j] * xh[j];
            g[r] = s;
        }
        for (int k = 0; k < H; k++) {
            float ig = sigm(g[k]), fg = sigm(g[H + k]), gg = tanhf(g[2 * H + k]), og = sigm(g[3 * H + k]);
            c[k] = fg * c[k] + ig * gg;
            h[k] = og * tanhf(c[k]);
        }
        inp = h; nin = H;
        st += 2 * H;
    }
    float y = m->lb;
    for (int k = 0; k < nin; k++) y += m->lw[k] * inp[k];
    return y;
}

void nam_process(nam_model_t *m, int s, const float *in, float *out, int n) {
    if (!m || s < 0 || s >= NAM_SLOTS || !m->state[s]) { if (out != in) memcpy(out, in, sizeof(float) * n); return; }
    float *st = m->state[s];
    if (m->is_lstm) for (int i = 0; i < n; i++) out[i] = lstm_sample(m, st, in[i]);
    else for (int off = 0; off < n; off += NB) wavenet_block(m, st, in + off, out + off, n - off < NB ? n - off : NB);
    for (int i = 0; i < n; i++) if (!(out[i] == out[i]) || out[i] > 8.0f || out[i] < -8.0f) out[i] = 0;   /* a model that blows up must not take the mix with it */
}
