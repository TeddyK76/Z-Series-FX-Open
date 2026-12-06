/* namdistill.c -- 4.0: train a NAM "Feather" WaveNet (the light standard architecture: 8/4 channels, 20 layers, ~2.8k
 * multiply-adds a sample) to sound like another capture, so captures made at Standard size run on the MPC.
 *
 *   namdistill in.f32 target.f32 init.nam out.nam steps name [lr]
 *
 * in.f32 / target.f32: the DI and the teacher's output (float32 mono, 44.1 kHz, same length; the teacher is run with
 * tests/namtest.c). init.nam: a Feather model to start from (its architecture is the one trained). Trains with Adam on
 * random 8192-sample windows (after a receptive-field warm-up) against the error-to-signal ratio with a light
 * pre-emphasis, holds out the last 10 % of the audio and reports its ESR. The math is NAM's WaveNet (see src/nam.c):
 * per array a 1x1 rechannel, per layer a dilated conv + bias + condition mixin, tanh, head += a, x += 1x1(a) + bias,
 * then the head rechannel (+ bias); array 2 takes array 1's layer output and its head; output = head_scale * head. */
#include "json.h"
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define MAXL 16
#define T_OUT 8192
#define WARM 4096
#define S (T_OUT + WARM)
#define BATCH 6

typedef struct {
    int in, C, H, K, nl, dil[MAXL], head_bias;
    int o_rech, o_W[MAXL], o_b[MAXL], o_mix[MAXL], o_W1[MAXL], o_b1[MAXL], o_hw, o_hb;
} arr_t;
static arr_t A[2];
static int NP;          /* trainable floats (everything but head_scale) */
static float head_scale;
static float *P, *G, *M1, *M2;
static char cfg_json[8192];

/* activations: per array, per layer the input x [C][S] and the activation a [C][S]; the final x; the head [H][S] */
static float *X[2][MAXL + 1], *Aa[2][MAXL], *HD[2], *HIN[2];
static float *dX, *dXn, *dA, *dHacc[2], *dHout[2], *tmp;

static int read_f32(const char *p, float **out) {
    FILE *f = fopen(p, "rb"); if (!f) return -1;
    fseek(f, 0, SEEK_END); long n = ftell(f) / 4; fseek(f, 0, SEEK_SET);
    *out = malloc(n * 4); if (fread(*out, 4, n, f) != (size_t)n) n = -1; fclose(f); return (int)n;
}
static uint32_t rs = 12345;
static inline uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return rs; }

/* ---------------------------------------------------------------- forward over one window (zeros before it) */
static void forward(const float *in, float *y) {
    for (int a = 0; a < 2; a++) {
        arr_t *R = &A[a]; int C = R->C;
        const float *src = a == 0 ? in : X[0][A[0].nl];
        /* rechannel */
        for (int c = 0; c < C; c++) {
            float *x = X[a][0] + c * S; memset(x, 0, sizeof(float) * S);
            for (int i = 0; i < R->in; i++) { float w = P[R->o_rech + c * R->in + i]; const float *s = src + i * S; for (int t = 0; t < S; t++) x[t] += w * s[t]; }
        }
        /* head accumulator starts from array 1's head output */
        if (a == 0) memset(HIN[a], 0, sizeof(float) * C * S); else memcpy(HIN[a], HD[0], sizeof(float) * C * S);
        for (int l = 0; l < R->nl; l++) {
            int d = R->dil[l], K = R->K;
            float *x = X[a][l], *xn = X[a][l + 1], *ac = Aa[a][l];
            for (int o = 0; o < C; o++) {
                float *z = ac + o * S, b = P[R->o_b[l] + o], mx = P[R->o_mix[l] + o];
                for (int t = 0; t < S; t++) z[t] = b + mx * in[t];
                for (int i = 0; i < C; i++)
                    for (int k = 0; k < K; k++) {
                        float w = P[R->o_W[l] + (o * C + i) * K + k]; int sh = (K - 1 - k) * d;
                        const float *xi = x + i * S;
                        for (int t = sh; t < S; t++) z[t] += w * xi[t - sh];
                    }
                for (int t = 0; t < S; t++) z[t] = tanhf(z[t]);
                float *h = HIN[a] + o * S; for (int t = 0; t < S; t++) h[t] += z[t];
            }
            for (int o = 0; o < C; o++) {
                float *xo = xn + o * S, b1 = P[R->o_b1[l] + o];
                const float *xr = x + o * S; for (int t = 0; t < S; t++) xo[t] = xr[t] + b1;
                for (int i = 0; i < C; i++) { float w = P[R->o_W1[l] + o * C + i]; const float *ai = ac + i * S; for (int t = 0; t < S; t++) xo[t] += w * ai[t]; }
            }
        }
        for (int h = 0; h < R->H; h++) {
            float *ho = HD[a] + h * S, b = R->head_bias ? P[R->o_hb + h] : 0.0f;
            for (int t = 0; t < S; t++) ho[t] = b;
            for (int c = 0; c < C; c++) { float w = P[R->o_hw + h * C + c]; const float *hi = HIN[a] + c * S; for (int t = 0; t < S; t++) ho[t] += w * hi[t]; }
        }
    }
    for (int t = 0; t < S; t++) y[t] = head_scale * HD[1][t];
}

/* ---------------------------------------------------------------- backward: dy -> G (accumulated) */
static void backward(const float *in, const float *dy) {
    /* d head output of array 2 */
    for (int t = 0; t < S; t++) dHout[1][t] = head_scale * dy[t];
    float *dXin_next = NULL;   /* gradient into array 1's final x (array 2's input) */
    static float *dX1final;
    if (!dX1final) dX1final = calloc((size_t)A[0].C * S, sizeof(float));
    for (int a = 1; a >= 0; a--) {
        arr_t *R = &A[a]; int C = R->C;
        /* head rechannel */
        memset(dHacc[a], 0, sizeof(float) * C * S);
        for (int h = 0; h < R->H; h++) {
            const float *dh = dHout[a] + h * S;
            if (R->head_bias) { double s = 0; for (int t = 0; t < S; t++) s += dh[t]; G[R->o_hb + h] += (float)s; }
            for (int c = 0; c < C; c++) {
                const float *hi = HIN[a] + c * S; float *dc = dHacc[a] + c * S; float w = P[R->o_hw + h * C + c];
                double s = 0; for (int t = 0; t < S; t++) { s += dh[t] * hi[t]; dc[t] += w * dh[t]; }
                G[R->o_hw + h * C + c] += (float)s;
            }
        }
        if (a == 1) memcpy(dHout[0], dHacc[1], sizeof(float) * C * S);   /* array 1's head output fed array 2's accumulator */
        /* layers, last to first; dX holds d(x after layer l) */
        if (a == 1) memset(dX, 0, sizeof(float) * C * S); else memcpy(dX, dX1final, sizeof(float) * C * S);
        for (int l = R->nl - 1; l >= 0; l--) {
            int d = R->dil[l], K = R->K;
            const float *x = X[a][l], *ac = Aa[a][l];
            /* da = W1^T dX + dHacc; residual: d x_in = dX */
            for (int i = 0; i < C; i++) {
                float *da = dA + i * S; memcpy(da, dHacc[a] + i * S, sizeof(float) * S);
                for (int o = 0; o < C; o++) { float w = P[R->o_W1[l] + o * C + i]; const float *g = dX + o * S; for (int t = 0; t < S; t++) da[t] += w * g[t]; }
            }
            for (int o = 0; o < C; o++) {
                const float *g = dX + o * S; double sb = 0; for (int t = 0; t < S; t++) sb += g[t]; G[R->o_b1[l] + o] += (float)sb;
                for (int i = 0; i < C; i++) { const float *ai = ac + i * S; double s = 0; for (int t = 0; t < S; t++) s += g[t] * ai[t]; G[R->o_W1[l] + o * C + i] += (float)s; }
            }
            /* dz = da * (1 - a^2) */
            for (int i = 0; i < C * S; i++) dA[i] *= 1.0f - ac[i] * ac[i];
            memcpy(dXn, dX, sizeof(float) * C * S);   /* the residual path */
            for (int o = 0; o < C; o++) {
                const float *dz = dA + o * S;
                double sb = 0, sm = 0; for (int t = 0; t < S; t++) { sb += dz[t]; sm += dz[t] * in[t]; }
                G[R->o_b[l] + o] += (float)sb; G[R->o_mix[l] + o] += (float)sm;
                for (int i = 0; i < C; i++)
                    for (int k = 0; k < K; k++) {
                        int sh = (K - 1 - k) * d, wi = R->o_W[l] + (o * C + i) * K + k; float w = P[wi];
                        const float *xi = x + i * S; float *dxi = dXn + i * S;
                        double s = 0;
                        for (int t = sh; t < S; t++) { s += dz[t] * xi[t - sh]; dxi[t - sh] += w * dz[t]; }
                        G[wi] += (float)s;
                    }
            }
            memcpy(dX, dXn, sizeof(float) * C * S);
        }
        /* rechannel: x0 = rech . src */
        const float *src = a == 0 ? in : X[0][A[0].nl];
        if (a == 1) memset(dX1final, 0, sizeof(float) * A[0].C * S);
        for (int c = 0; c < C; c++) {
            const float *g = dX + c * S;
            for (int i = 0; i < R->in; i++) {
                const float *s = src + i * S; double acc = 0; for (int t = 0; t < S; t++) acc += g[t] * s[t];
                G[R->o_rech + c * R->in + i] += (float)acc;
                if (a == 1) { float w = P[R->o_rech + c * R->in + i]; float *d1 = dX1final + i * S; for (int t = 0; t < S; t++) d1[t] += w * g[t]; }
            }
        }
        (void)dXin_next;
    }
}

/* ---------------------------------------------------------------- the model file */
static int load_init(const char *path, int *npw) {
    size_t len; char *txt = read_file(path, &len, 64u << 20); if (!txt) return 0;
    jv_t *root = json_parse(txt, len); free(txt); if (!root) return 0;
    const jv_t *cfg = json_get(root, "config"), *layers = json_get(cfg, "layers"), *w = json_get(root, "weights");
    if (!layers || layers->count != 2 || !w) return 0;
    int off = 0;
    for (int a = 0; a < 2; a++) {
        const jv_t *l = json_at(layers, a); arr_t *R = &A[a];
        R->in = (int)json_num(json_get(l, "input_size"), 1); R->C = (int)json_num(json_get(l, "channels"), 0);
        R->H = (int)json_num(json_get(l, "head_size"), 1); R->K = (int)json_num(json_get(l, "kernel_size"), 3);
        R->head_bias = (int)json_num(json_get(l, "head_bias"), 0);
        const jv_t *dl = json_get(l, "dilations"); R->nl = dl->count; if (R->nl > MAXL) return 0;
        if (json_num(json_get(l, "gated"), 0)) return 0;
        for (int i = 0; i < R->nl; i++) R->dil[i] = (int)json_num(json_at(dl, i), 1);
        R->o_rech = off; off += R->C * R->in;
        for (int i = 0; i < R->nl; i++) {
            R->o_W[i] = off; off += R->C * R->C * R->K; R->o_b[i] = off; off += R->C; R->o_mix[i] = off; off += R->C;
            R->o_W1[i] = off; off += R->C * R->C; R->o_b1[i] = off; off += R->C;
        }
        R->o_hw = off; off += R->H * R->C; if (R->head_bias) { R->o_hb = off; off += R->H; }
    }
    NP = off;
    if (w->count != NP + 1) { fprintf(stderr, "init: %d weights, expected %d\n", w->count, NP + 1); return 0; }
    P = calloc(NP, 4); int i = 0;
    for (const jv_t *v = w->child; v; v = v->next, i++) { if (i < NP) P[i] = (float)json_num(v, 0); else head_scale = (float)json_num(v, 0.02); }
    json_free(root);
    *npw = NP;
    return 1;
}

static void save(const char *path, const char *name, double esr) {
    FILE *f = fopen(path, "w");
    fprintf(f, "{\"version\": \"0.5.4\", \"architecture\": \"WaveNet\", \"config\": {\"layers\": [");
    for (int a = 0; a < 2; a++) {
        arr_t *R = &A[a];
        fprintf(f, "%s{\"input_size\": %d, \"condition_size\": 1, \"head_size\": %d, \"channels\": %d, \"kernel_size\": %d, \"dilations\": [", a ? ", " : "", R->in, R->H, R->C, R->K);
        for (int i = 0; i < R->nl; i++) fprintf(f, "%s%d", i ? ", " : "", R->dil[i]);
        fprintf(f, "], \"activation\": \"Tanh\", \"gated\": false, \"head_bias\": %s}", R->head_bias ? "true" : "false");
    }
    fprintf(f, "], \"head\": null, \"head_scale\": %.9g}, \"metadata\": {\"name\": \"%s\", \"modeled_by\": \"Z-Stomp distillation\", "
               "\"gear_type\": \"amp\", \"training\": {\"architecture\": \"feather\", \"validation_esr\": %.5f}}, \"sample_rate\": 44100, \"weights\": [", head_scale, name, esr);
    for (int i = 0; i < NP; i++) fprintf(f, "%.9g, ", P[i]);
    fprintf(f, "%.9g]}\n", head_scale);
    fclose(f);
}

int main(int argc, char **argv) {
    if (argc < 7) { fprintf(stderr, "namdistill in.f32 target.f32 init.nam out.nam steps name [lr]\n"); return 2; }
    float *in, *tg; int n = read_f32(argv[1], &in), n2 = read_f32(argv[2], &tg);
    if (n < S * 4 || n2 != n) { fprintf(stderr, "bad audio\n"); return 1; }
    int npw; if (!load_init(argv[3], &npw)) { fprintf(stderr, "bad init model\n"); return 1; }
    int steps = atoi(argv[5]); float lr0 = argc > 7 ? (float)atof(argv[7]) : 0.004f;
    G = calloc(NP, 4); M1 = calloc(NP, 4); M2 = calloc(NP, 4);
    for (int a = 0; a < 2; a++) {
        for (int l = 0; l <= A[a].nl; l++) X[a][l] = calloc((size_t)A[a].C * S, 4);
        for (int l = 0; l < A[a].nl; l++) Aa[a][l] = calloc((size_t)A[a].C * S, 4);
        HD[a] = calloc((size_t)A[a].H * S, 4); HIN[a] = calloc((size_t)A[a].C * S, 4);
        dHacc[a] = calloc((size_t)A[a].C * S, 4); dHout[a] = calloc((size_t)A[a].H * S, 4);
    }
    int CM = A[0].C > A[1].C ? A[0].C : A[1].C;
    dX = calloc((size_t)CM * S, 4); dXn = calloc((size_t)CM * S, 4); dA = calloc((size_t)CM * S, 4); tmp = calloc(S, 4);
    float *y = calloc(S, 4), *dy = calloc(S, 4);
    int ntrain = (int)(n * 0.9) - S;
    /* the held-out ESR over the last 10 % */
    #define VALID() ({ double e = 0, p = 0; for (int st = (int)(n * 0.9); st + S <= n; st += T_OUT) { forward(in + st, y); \
        for (int t = WARM; t < S; t++) { double q = y[t] - tg[st + t]; e += q * q; p += (double)tg[st + t] * tg[st + t]; } } e / (p + 1e-12); })
    double esr0 = VALID();
    fprintf(stderr, "%s: %d params, start ESR %.4f\n", argv[6], NP, esr0);
    double best = esr0; float *bestP = malloc(NP * 4); memcpy(bestP, P, NP * 4);
    clock_t c0 = clock();
    for (int it = 1; it <= steps; it++) {
        memset(G, 0, NP * 4);
        double lsum = 0;
        for (int b = 0; b < BATCH; b++) {
            int st = (int)(rnd() % (uint32_t)ntrain);
            forward(in + st, y);
            double p = 0; for (int t = WARM; t < S; t++) p += (double)tg[st + t] * tg[st + t];
            p = p / T_OUT + 1e-5;
            memset(dy, 0, S * 4);
            /* ESR with a light pre-emphasis (1 - 0.85 z^-1) on top of the plain error */
            for (int t = WARM; t < S; t++) {
                float e = y[t] - tg[st + t], ep = e - 0.85f * (y[t - 1] - tg[st + t - 1]);
                lsum += (e * e + 0.5 * ep * ep) / p / T_OUT;
                float g = (float)(2.0 / (p * T_OUT * BATCH));
                dy[t] += g * e; dy[t] += g * 0.5f * ep; dy[t - 1] -= g * 0.5f * 0.85f * ep;
            }
            backward(in + st, dy);
        }
        /* Adam, cosine decay */
        float lr = lr0 * (0.02f + 0.98f * 0.5f * (1.0f + cosf((float)M_PI * it / steps)));
        float b1 = 0.9f, b2 = 0.999f, c1 = 1 - powf(b1, it), c2 = 1 - powf(b2, it);
        double gn = 0; for (int i = 0; i < NP; i++) gn += (double)G[i] * G[i]; gn = sqrt(gn);
        float clip = gn > 1.0 ? (float)(1.0 / gn) : 1.0f;
        for (int i = 0; i < NP; i++) {
            float g = G[i] * clip;
            M1[i] = b1 * M1[i] + (1 - b1) * g; M2[i] = b2 * M2[i] + (1 - b2) * g * g;
            P[i] -= lr * (M1[i] / c1) / (sqrtf(M2[i] / c2) + 1e-8f);
        }
        if (it % 100 == 0 || it == steps) {
            double v = VALID();
            if (v < best) { best = v; memcpy(bestP, P, NP * 4); }
            fprintf(stderr, "  step %d  train %.4f  valid ESR %.4f  (%.0f s)\n", it, lsum / BATCH, v, (double)(clock() - c0) / CLOCKS_PER_SEC);
        }
    }
    memcpy(P, bestP, NP * 4);
    save(argv[4], argv[6], best);
    printf("%s ESR %.4f\n", argv[6], best);
    return 0;
}
