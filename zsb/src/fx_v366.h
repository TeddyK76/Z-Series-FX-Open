/* fx.h -- one effect slot of the chain: its type, knobs and DSP state. */
#pragma once
#include <stdint.h>
#include "dsp.h"
#include "fx_table.h"

#define DL_MAIN (1u << 18)   /* 5.9 s per channel: delays, looper, reverse, grains */
#define DL_FDN (1u << 14)    /* reverb lines */
#define DL_SHORT (1u << 12)  /* diffusers, chorus lines */
#define DL_AUX (1u << 15)    /* pre-delay, pitch windows */
#define ARENA_FLOATS (2 * DL_MAIN + 8 * DL_FDN + 8 * DL_SHORT + 2 * DL_AUX)   /* 3.0: two aux lines (only two were ever used) */

struct nam_model;
struct ir_kernel;

typedef struct {
    float bpm;                        /* host or patch tempo */
    const struct nam_model *nam;      /* the loaded NAM capture (or NULL) */
    const struct ir_kernel *ir;       /* the loaded cab IR (or NULL) */
    int fsw_event;                    /* footswitch pressed this block (looper) */
} fxctx_t;

typedef struct {
    int index;              /* position in the chain, 0..5 */
    int type;               /* index into FX[] (0 = THRU) */
    int on;
    int raw[9];             /* knob values, pedal units */
    float fine[9];          /* the knob's exact 0..1 position when the host set it (else < 0): continuous knobs follow it */
    float sv[9];            /* knob values smoothed (0..1) so turning a knob never zips; switches snap */
    uint16_t disc;          /* bit k: knob k is a switch / stepped choice (no smoothing) */
    int sv_ok;
    int8_t ri[R_COUNT];     /* role -> knob index, -1 when the effect has no such knob */
    int need_reset;
    uint8_t dirty;          /* 2.5: the buffer groups this slot has written since they were last cleared (BUF_*) */
    uint8_t clr;            /* 2.5: groups still to clear after an effect change (a little per block, no spike) */
    uint32_t clr_pos;       /* floats of the current group already cleared */
    int tail_left;          /* frames of tail still to run after the slot was switched off */

    float *mem;
    dl_t dl[2], fdn[8], sh[8], aux[2];
    lfo_t lfo[4];
    op_t op[12];
    bqc_t bc[12];
    bqs_t bs[12][2];
    svf_t svf[4];
    envf_t env[2];
    psh_t psh[4];
    sm_t sm[8];
    float st[48];            /* family-specific scalars */
    int ist[16];             /* family-specific ints */
    uint32_t seed;
    struct nam_state *nam;   /* NAM runtime state (owned, lazily sized) */
    struct conv_state *conv; /* cab convolution state (owned) */
} slot_t;

void fx_slot_init(slot_t *s, float *arena);
void fx_set_type(slot_t *s, int type);          /* resets knobs to defaults */
void fx_bind(slot_t *s);                        /* rebuild the role table after a type change */
void fx_reset(slot_t *s);                       /* clear DSP state (audio thread) */
void fx_run(slot_t *s, float *L, float *R, int n, const fxctx_t *c);
/* 2.5: after an effect change, the old effect's buffers are cleared a slice per call; 1 while that is still going on
 * (the slot must stay silent until then), 0 once the slot is ready to run */
int fx_settle(slot_t *s, uint32_t budget_floats);
int fx_has_tail(const slot_t *s);
/* pedal-style value text for knob k ("359ms", "-3dB", "1/8") */
void fx_knob_text(const slot_t *s, int k, float bpm, char *out, int len);
