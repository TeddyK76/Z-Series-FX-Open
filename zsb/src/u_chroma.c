/* u_chroma.c -- Tetrachrome (src/ext/chroma.c) behind u_units.h */
#include <math.h>
#include "u_units.h"
#include "ext/chroma.h"
void chroma_init_nz(chroma_t *c);
size_t uchroma_size(void) { return sizeof(chroma_t); }
void uchroma_init(void *mem) { chroma_init_nz((chroma_t *)mem); }
void uchroma_set(void *mem, int m, int fx, float knob, float amount, float second, float vol) {
    chroma_t *c = mem;
    if (m < 0 || m >= M_COUNT) return;
    c->k[m].knob = knob; c->k[m].amount = amount; c->k[m].second = second; c->k[m].vol = vol;
    if (fx >= 0) { c->m[m].pend = fx; c->m[m].on = 1; } else c->m[m].on = 0;
    if (m == M_DIFF) c->delay_s = 0.03f * exp2f(knob * 6.2f);   /* TIME: 30 ms .. 2.2 s */
}
void uchroma_process(void *mem, float *L, float *R, int n) { chroma_process((chroma_t *)mem, L, R, n); }
