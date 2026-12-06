/* zb.h -- what a Z-Boutique pedal model sees: its control values and footswitch states (zb_ctx_t), and the table of
 * models (one zb_impl_t per pedal, in pedals.py's order). A model's state is calloc'd when the pedal is picked and
 * freed when another is; run() filters one block of stereo float audio in place. */
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include "pedals_gen.h"

typedef struct {
    const zb_pedal_t *def;
    float t[ZB_NCTL];     /* each control as set, 0..1 */
    float s[ZB_NCTL];     /* ... smoothed per block (what knobs read) */
    int fs[ZB_NFS];       /* latching footswitches: 1 on */
    int tap;              /* tap-tempo presses not yet read */
    float host_bpm;       /* the MPC's tempo, 0 when unknown */
    uint32_t seed;
} zb_ctx_t;

/* a knob's value in its own unit (0..1 for dials and percentages; ms, Hz, dB, BPM, x as named) */
static inline float zv(const zb_ctx_t *c, int i) {
    const zb_ctl_t *d = &c->def->ctl[i];
    float x = c->s[i];
    if (d->kind <= CK_PCT) return x;
    if (d->log) return d->lo * powf(d->hi / d->lo, x);
    return d->lo + (d->hi - d->lo) * x;
}
/* a switch's or selector's position */
static inline int zo(const zb_ctx_t *c, int i) {
    int n = c->def->ctl[i].nopt;
    if (n < 2) return 0;
    int k = (int)(c->t[i] * (float)(n - 1) + 0.5f);
    return k < 0 ? 0 : k >= n ? n - 1 : k;
}

typedef struct {
    size_t size;
    void (*init)(void *st, zb_ctx_t *c);
    void (*run)(void *st, zb_ctx_t *c, float *L, float *R, int n);
} zb_impl_t;

#define ZB_DECL(name) extern const zb_impl_t ZBI_##name
