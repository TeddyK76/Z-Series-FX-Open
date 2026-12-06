/* u_terra.c -- Terrarium (src/ext/terra.c) behind u_units.h, without its phrase looper */
#include "u_units.h"
#include "ext/terra.h"
void terra_init_nz(terra_t *t);
size_t uterra_size(void) { return sizeof(terra_t); }
void uterra_init(void *mem) { terra_init_nz((terra_t *)mem); }
void uterra_set_fx(void *mem, int fx, int var) { terra_set_fx((terra_t *)mem, fx, var); }
void uterra_set(void *mem, float act, float rep, float shape, float time, float filt, float space, int hold, float bpm) {
    terra_t *t = mem;
    t->act = act; t->rep = rep; t->shape = shape; t->time = time; t->filt = filt; t->space = space; t->hold = hold; t->bpm = bpm;
    t->mix = 1.0f;   /* the pedal blends dry and wet itself */
}
void uterra_process(void *mem, const float *L, const float *R, float *wl, float *wr, int n) { terra_process((terra_t *)mem, L, R, wl, wr, n); }
