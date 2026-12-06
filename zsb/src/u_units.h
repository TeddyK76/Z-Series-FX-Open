/* u_units.h -- the user's Tetrachrome and Terrarium units as Z-Stomp pedals (src/u_chroma.c, src/u_terra.c).
 * Their state lives in the pedal's arena (zeroed by the engine before a new effect runs). */
#pragma once
#include <stddef.h>
size_t uchroma_size(void);
void uchroma_init(void *mem);
/* module m 0..3: fx -1 = off, else 0..4; knob = TILT / RATE / TIME; second = SENSITIVITY / DRIFT */
void uchroma_set(void *mem, int m, int fx, float knob, float amount, float second, float vol);
void uchroma_process(void *mem, float *L, float *R, int n);
size_t uterra_size(void);
void uterra_init(void *mem);
void uterra_set_fx(void *mem, int fx, int var);
void uterra_set(void *mem, float act, float rep, float shape, float time, float filt, float space, int hold, float bpm);
void uterra_process(void *mem, const float *L, const float *R, float *wl, float *wr, int n);   /* wet only */
