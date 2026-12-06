/* irvtest.c <data dir> <space 0..99> -- an impulse through the IR Verb (100 % wet): the decay in 20 ms steps, to check
 * the hand-over from the convolution to the matched tail at 186 ms (no gap, no bump) */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
int main(int argc, char **argv) {
    const mpc_engine_t *E = mpc_engine(); void *in = E->create(argv[1]);
    usleep(300000);
    for (int s = 2; s <= 8; s++) { char k[16]; snprintf(k, 16, "s%d_sel", s); E->set_param(in, k, "0"); }
    int t = 0; for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, "IR Verb")) t = i;
    char b[16]; snprintf(b, 16, "%d", t); E->set_param(in, "s1_sel", b); E->set_param(in, "s1_on", "1");
    int sp = atoi(argv[2]); char v[32]; snprintf(v, 32, "%.5f", sp / 99.0); E->set_param(in, "s1_p1", v);
    E->set_param(in, "s1_p7", "1.0");   /* mix */
    static int16_t I[256], O[256];
    for (int k = 0; k < 200; k++) { memset(I, 0, sizeof I); E->process(in, I, O, 128); usleep(2000); }
    double env[200] = {0}; long n = 0;
    for (int blk = 0; blk < 1100; blk++) {
        memset(I, 0, sizeof I); if (blk == 0) { I[0] = 30000; I[1] = 30000; }
        E->process(in, I, O, 128);
        for (int j = 0; j < 128; j++, n++) { int w = (int)(n / 882); if (w < 160) env[w] += (double)O[2 * j] * O[2 * j]; }
    }
    char nm[64]; E->get_param(in, "s1_v1", nm, sizeof nm);
    printf("%s:", nm);
    for (int w = 0; w < 80; w++) printf("%s%d", w % 20 ? " " : "\n ", (int)lrint(10 * log10(env[w] / 882 + 1e-9)));
    printf("\n");
    E->destroy(in);
    return 0;
}
