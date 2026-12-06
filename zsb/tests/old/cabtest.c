/* cabtest.c <data dir> <out.f32> -- 2.3: every cab IR through the real engine: CabIR on pedal 1, each IR picked in
 * turn (on the LIBRARY knob for odd ones, on the pedal's Cab knob for even ones), a click played through it, 4096
 * samples of the response written out; tools/check_cabs.py compares them with the IR files. Also checks the Cab knob
 * and the LIBRARY knob stay in step. Prints "<n>\t<display>" per IR. */
#include "engine.h"
#include "fx_table.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static const mpc_engine_t *E;
static char *get(void *in, const char *k) { static char b[4][256]; static int r; r = (r + 1) & 3; b[r][0] = 0; E->get_param(in, k, b[r], 256); return b[r]; }
static void setf(void *in, const char *k, double v) { char b[32]; snprintf(b, sizeof b, "%.6g", v); E->set_param(in, k, b); }
static void run(void *in, int blocks, int impulse, float *out) {
    int16_t i[256], o[256];
    for (int b = 0; b < blocks; b++) {
        memset(i, 0, sizeof i);
        if (impulse && b == 0) i[0] = i[1] = 2000;   /* small: stays clear of the output limiter */
        E->process(in, i, o, 128);
        if (out) for (int j = 0; j < 128; j++) out[b * 128 + j] = o[2 * j] / 32768.0f;
    }
}
int main(int argc, char **argv) {
    E = mpc_engine();
    void *in = E->create(argv[1]);
    int cab = -1; for (int t = 1; t < FX_VISIBLE; t++) if (!strcmp(FX[t].name, "CabIR")) cab = t;
    setf(in, "s1_sel", cab); setf(in, "s1_on", 1);
    for (int s = 2; s <= 4; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); setf(in, k, 0); }
    run(in, 200, 0, NULL);   /* let the scan finish */
    int n = 0; sscanf(get(in, "ir_file_display"), "%*d/%d", &n);
    if (!n) { const char *d = get(in, "ir_file_display"); sscanf(d, "none  (%d", &n); }
    FILE *fo = fopen(argv[2], "wb");
    int bad_sync = 0;
    for (int i = 1; i <= 100 && i <= (n ? n : 100); i++) {
        if (i & 1) setf(in, "ir_file", i);
        else setf(in, "s1_p1", (i - 1) / 100.0);          /* the pedal's Cab knob: 0..100 -> IR 1..101 */
        for (int w = 0; w < 8; w++) { usleep(15000); run(in, 10, 0, NULL); }   /* real time for the loader thread to swap it in */
        if (atoi(get(in, "ir_file")) != i) bad_sync++;
        float r[4096];
        run(in, 32, 1, r);
        fwrite(r, 4, 4096, fo);
        printf("%d\t%s\t%s\n", i, get(in, "ir_file_display"), (i & 1) ? "library" : get(in, "s1_p1_display"));
    }
    fclose(fo);
    fprintf(stderr, "IRs found: %d   knob / library out of step: %d\n", n, bad_sync);
    E->destroy(in);
    return bad_sync != 0;
}
