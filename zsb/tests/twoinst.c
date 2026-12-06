/* twoinst.c <data dir> -- 4.1.5: two instances editing at the same time each write their OWN live state
 * (4.1.4 shared one buffer between instances, so one instance's file could hold the other's effects). */
#include "engine.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <pthread.h>
#include <dirent.h>
static const mpc_engine_t *E; static void *A, *B; static volatile int stop;
static int16_t I[256], O[256];
static void *run(void *p) { int16_t o[256]; while (!stop) { E->process(p, I, o, 128); usleep(500); } return NULL; }
static int sel(void *e, int s) { char k[16], b[32]; snprintf(k, 16, "s%d_sel", s); b[0] = 0; E->get_param(e, k, b, 32); return atoi(b); }
int main(int argc, char **argv) {
    E = mpc_engine(); A = E->create(argv[1]); B = E->create(argv[1]);
    pthread_t ta, tb; pthread_create(&ta, 0, run, A); pthread_create(&tb, 0, run, B);
    int fails = 0;
    for (int round = 0; round < 12; round++) {
        char v[16];
        for (int s = 1; s <= 4; s++) { snprintf(v, 16, "%d", 10 + round * 7 + s); char k[16]; snprintf(k, 16, "s%d_sel", s); E->set_param(A, k, v);
                                        snprintf(v, 16, "%d", 200 + round * 5 + s); E->set_param(B, k, v); }
        usleep(900000);
        char sa[8192], sb[8192], ca[8192], cb[8192];
        E->get_param(A, "state", sa, sizeof sa); E->get_param(B, "state", sb, sizeof sb);
        /* make each one again from its own state: each must come back with its own effects */
        void *A2 = E->create(argv[1]); E->set_param(A2, "state", sa); usleep(50000);
        int okA = 1; for (int s = 1; s <= 4; s++) if (sel(A2, s) != sel(A, s)) okA = 0;
        void *B2 = E->create(argv[1]); E->set_param(B2, "state", sb); usleep(50000);
        int okB = 1; for (int s = 1; s <= 4; s++) if (sel(B2, s) != sel(B, s)) okB = 0;
        E->get_param(A2, "state", ca, sizeof ca); E->get_param(B2, "state", cb, sizeof cb);
        E->destroy(A2); E->destroy(B2);
        if (!okA || !okB) { printf("round %d: A %s, B %s\n", round, okA ? "ok" : "WRONG", okB ? "ok" : "WRONG"); fails++; }
    }
    stop = 1; pthread_join(ta, 0); pthread_join(tb, 0);
    E->destroy(A); E->destroy(B);
    printf("%s  two instances editing together: each keeps its own effects through 12 restores\n", fails ? "FAIL" : "ok  ");
    return fails;
}
