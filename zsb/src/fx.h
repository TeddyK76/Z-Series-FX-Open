/* fx.h -- one effect slot of the chain: its type, knobs and DSP state. */
#pragma once
#include <stddef.h>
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
    uint8_t have;           /* 4.0: the buffer groups attached (BUF_*) */
    uint8_t dirty;          /* 2.5: the buffer groups this slot has written since they were last cleared (BUF_*) */
    uint8_t clr;            /* 2.5: groups still to clear after an effect change (a little per block, no spike) */
    uint32_t clr_pos;       /* floats of the current group already cleared */
    int tail_left;          /* frames of tail still to run after the slot was switched off */

    float *mem;
    dl_t dl[2], fdn[8], sh[8], aux[2];
    lfo_t lfo[4];
    op_t op[16];
    bqc_t bc[20];
    bqs_t bs[20][2];
    svf_t svf[4];
    envf_t env[4];
    psh_t psh[4];
    sm_t sm[8];
    float st[64];            /* family-specific scalars */
    int ist[16];             /* family-specific ints */
    uint32_t seed;
    /* 4.0: the engine's own extra controls around every effect (gate, low cut, high cut, body, air, width, dry) */
    bqc_t xc[4]; bqs_t xs[4][2];   /* 0 low cut, 1 high cut, 2 body, 3 air */
    float xenv, xg;                /* the gate's detector and gain */
    /* 4.0: a slot's own impulse response (artist cabs, the IR reverb), loaded off the audio thread by the engine:
     * irk[0..1] = the left/right (or mono) kernel, ir_want = the IR the knob asks for (-1 none), ir_have = loaded one */
    const struct ir_kernel *irk[2];
    int ir_want, ir_have, ir_kind;
    int line_out;                    /* 4.0: a cab IR pedal follows: an amp without an OUT knob drops its own cab */   /* kind: 1 cab (IR folder), 2 reverb (RevIR folder) */
    float ir_rt60, ir_tail_g, ir_bright;
    struct nam_model *nam;   /* 4.0 beta 5: the NAM effect's model (loaded by the engine's worker; ir_have = its code) */
    struct conv_state *conv; /* cab convolution state (owned) */
} slot_t;

/* 4.0 rebuild: memory per slot, on demand. A slot needs the buffer groups fx_need() names for its effect (BUF_WHOLE:
 * one contiguous arena of ARENA_FLOATS); the engine allocates them off the audio thread and attaches them. */
enum { BUF_DL0 = 1, BUF_DL1 = 2, BUF_FDN = 4, BUF_SH = 8, BUF_AUX0 = 16, BUF_AUX1 = 32, BUF_WHOLE = 64 };
void fx_slot_init(slot_t *s);
size_t fx_group_floats(int group);
void fx_attach(slot_t *s, int group, float *mem);
void fx_attach_whole(slot_t *s, float *arena);
uint8_t fx_need(int type);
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
