/* terra.h -- Terrarium: a granular / looping / glitch / multi-delay effects unit. Stereo float at 44.1 kHz, blocks
 * of <= 128 frames. Everything reads one shared capture buffer (the last ~11.9 s of input plus feedback); HOLD turns
 * that buffer into a repeating loop, so every effect freezes the same way. A phrase looper sits after the effects.
 * Original DSP. */
#pragma once
#include <stdint.h>

enum { FX_MOSAIC, FX_SEQ, FX_GLIDE, FX_HAZE, FX_TUNNEL, FX_STRUM, FX_BLOCKS, FX_INTERRUPT, FX_ARP, FX_PATTERN, FX_WARP, FX_COUNT };
enum { LP_EMPTY, LP_REC, LP_PLAY, LP_DUB, LP_STOP };

#define CAP (1 << 18)          /* 5.9 s per channel (Z-Stomp: one pedal's arena) */
#define CMASK (CAP - 1)
#define NV 16                  /* grain / slice voices */
#define NLINES 8
#define LOOP_MAX (44100 * 40)  /* phrase looper: 40 s stereo, 16 bit */
#define NDIV 12

typedef struct { int on; double pos, rate, drate; float len, age, att, gain, pl, pr; } voice_t;

typedef struct {
    /* controls (0..1 unless noted) */
    float act, rep, shape, time, filt, space, mix, loop_lvl;
    int fx, var, hold, rev;
    float bpm;
    int lp_half, lp_rev;
    /* smoothed */
    float sm_mix, sm_filt, sm_space, sm_rep;
    /* capture */
    float cap[2][CAP];
    long long now;
    long long hold_len;        /* loop length while holding */
    float hold_x;              /* hold crossfade 0..1 */
    /* voices */
    voice_t v[NV];
    /* scheduler */
    long long next_ev, anchor;
    int step;
    double unit;               /* the TIME subdivision in samples */
    /* effect state */
    int blk_left; double blk_pos, blk_len; int blk_n;
    float igain, itarget;      /* INTERRUPT gate */
    float env_f, env_s; long long last_onset; int strum_left; long long strum_next; double strum_pos; int strum_i;
    double tap_d[5];           /* smoothed tap delays */
    float tlp[2];              /* tap tone */
    float ph_rev, ph_lfo;
    float ps[2][4096]; int psw; float ps_ph;   /* WARP feedback pitch shifter */
    /* filter + space */
    float fl[2][2];            /* SVF states */
    float rl[NLINES][4096]; int rw; float rdamp[NLINES]; float rph[2];
    float ap[4][1024]; int apw[4];
    float fbl, fbr;            /* last filtered wet, for repeats */
    uint32_t seed;
    /* phrase looper */
    int16_t *loop;             /* LOOP_MAX * 2 */
    int lp_state; long long lp_len, lp_pos_i; double lp_pos; float lp_g, lp_out_g;
    int lp_pending;            /* first-press stop of a recording waiting for the crossfade */
} terra_t;

int terra_init(terra_t *t);
void terra_free(terra_t *t);
void terra_process(terra_t *t, const float *inL, const float *inR, float *wl, float *wr, int n);   /* wet only */
void terra_loop(terra_t *t, float *L, float *R, int n);                                              /* looper, in place */
void terra_set_fx(terra_t *t, int fx, int var);
void terra_loop_cmd(terra_t *t, int cmd);   /* 0 rec/dub, 1 play/stop, 2 clear */
void terra_reset(terra_t *t);
double terra_unit(float time_knob, float bpm);
const char *terra_div_name(float time_knob);
const char *terra_fx_name(int fx);
float terra_tail(const terra_t *t);         /* rough wet energy, for stopping a bypassed unit */
