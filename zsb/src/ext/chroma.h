/* chroma.h -- Tetrachrome: four colour-coded effect modules in series (CHARACTER -> MOVEMENT -> DIFFUSION -> TEXTURE),
 * five effects each, stereo float at 44.1 kHz, blocks of <= 128 frames. Original DSP. */
#pragma once
#include <stdint.h>

enum { M_CHAR, M_MOVE, M_DIFF, M_TEX, M_COUNT };
enum { NFX = 5 };
/* CHARACTER */ enum { FX_DRIVE, FX_SWEETEN, FX_FUZZ, FX_HOWL, FX_SWELL };
/* MOVEMENT  */ enum { FX_DOUBLER, FX_VIBRATO, FX_PHASER, FX_TREMOLO, FX_PITCH };
/* DIFFUSION */ enum { FX_CASCADE, FX_REELS, FX_SPACE, FX_COLLAGE, FX_REVERSE };
/* TEXTURE   */ enum { FX_FILTER, FX_SQUASH, FX_CASSETTE, FX_BROKEN, FX_INTERFERENCE };

#define DBUF 131072            /* diffusion delay memory per channel: 2.97 s */
#define PBUF 4096              /* pitch / vibrato / doubler memory per channel */
#define NLINES 8               /* SPACE reverb lines */
#define NGRAIN 6

typedef struct {               /* knobs, all 0..1 (panel 0..10 / 10) */
    float knob, amount, second, vol;   /* knob = TILT / RATE / TIME (texture: unused); second = SENSITIVITY / DRIFT / DRIFT */
} modk_t;

typedef struct { float lp, bp; } svf_t;
typedef struct { float z1, z2; } ap2_t;

typedef struct {
    int fx, pend, on;
    float xf;                  /* module fade 0..1 (switching effects, module on/off) */
    float sm[4];               /* smoothed knob, amount, second, vol */
    /* generic state, reused by whichever effect runs (cleared on a switch) */
    float s[16];
    svf_t f[4];
    float ph, ph2;             /* LFO phases */
    float rnd, rnd_t, rnd_c;   /* slow random */
    uint32_t seed;
} mod_t;

typedef struct { int on; float pos, inc, len, age, gain, pan; } grain_t;

typedef struct {
    mod_t m[M_COUNT];
    modk_t k[M_COUNT];
    float delay_s;             /* resolved DIFFUSION time in seconds (tap / sync / knob) */
    /* buffers */
    float pb[2][PBUF]; int pw;                 /* MOVEMENT */
    float db[2][DBUF]; int dw;                 /* DIFFUSION delays / collage / reverse */
    float rl[NLINES][4096]; int rlen[NLINES]; int rw;   /* SPACE */
    float tb[2][2048]; int tw;                 /* TEXTURE cassette wow */
    grain_t gr[NGRAIN];
    float apb[4][1024]; int apw[4];            /* diffuser allpasses */
    float dsm;                 /* smoothed delay time in samples */
} chroma_t;

void chroma_init(chroma_t *c);
void chroma_reset_mod(chroma_t *c, int m);
void chroma_process(chroma_t *c, float *L, float *R, int n);
int chroma_active(const chroma_t *c);  /* any module still running */
const char *chroma_fx_name(int m, int fx);
const char *chroma_mod_name(int m);
