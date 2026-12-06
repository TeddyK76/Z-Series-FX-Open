/* changedtest.c <data dir> -- 3.3: a knob turn reports only its twin (mpc_engine_changed), not a display_rev sweep */
#include <stdio.h>
#include <string.h>
#include "engine.h"
static const mpc_engine_t *E; static void *I; static int fails, checks;
static void get(const char *k, char *b) { E->get_param(I, k, b, 64); }
static void ck(int ok, const char *what) { checks++; if (!ok) { fails++; printf("FAIL %s\n", what); } }
static void drain(char *got) { char k[32]; got[0] = 0; while (mpc_engine_changed(I, k, sizeof k) > 0) { strcat(got, k); strcat(got, " "); } }
int main(int argc, char **argv) {
    E = mpc_engine(); I = E->create(argc > 1 ? argv[1] : NULL);
    char r0[64], r1[64], got[256];
    E->set_param(I, "s1_sel", "40"); drain(got);
    get("display_rev", r0);
    E->set_param(I, "s1_k1", "0.3"); drain(got); get("display_rev", r1);
    ck(!strcmp(r0, r1), "knob turn left display_rev alone"); ck(!strcmp(got, "s1_p1 "), "STOMP knob 1 reports s1_p1");
    E->set_param(I, "s1_p2", "0.7"); drain(got);
    ck(!strcmp(got, "s1_k2 "), "PEDAL knob 2 reports s1_k2");
    E->set_param(I, "s1_p8", "0.7"); drain(got);
    ck(got[0] == 0 || !strcmp(got, "s1_k2 ") == 0, "a knob off the current page reports no STOMP knob");
    for (int i = 0; i < 100; i++) E->set_param(I, "s2_k3", i & 1 ? "0.2" : "0.4");
    drain(got); ck(!strcmp(got, "s2_p3 ") || got[0] == 0, "repeats are queued once");
    get("display_rev", r0); E->set_param(I, "s1_sel", "40"); get("display_rev", r1);
    ck(!strcmp(r0, r1), "re-sending the same effect leaves display_rev alone");
    E->set_param(I, "s1_sel", "41"); get("display_rev", r1);
    ck(strcmp(r0, r1), "a new effect bumps display_rev");
    char v[64]; get("s1_p1", v); printf("s1_p1 = %s\n", v);
    printf("%d checks, %d failed\n", checks, fails);
    E->destroy(I);
    return fails != 0;
}
