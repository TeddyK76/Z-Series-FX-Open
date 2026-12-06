/* infotest.c -- 2.4: every browsable effect has its description on its PEDAL page (s<n>_e1/e2), the empty pedal its
 * hint; the STOMP screen is unchanged: picking an effect shows page 1 of its knobs, tapping cycles the knob pages. */
#include "engine.h"
#include "fx_table.h"
#include <stdio.h>
#include <string.h>
static const mpc_engine_t *E;
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static char *get(void *in, const char *k) { static char b[8][256]; static int r; r = (r + 1) & 7; b[r][0] = 0; E->get_param(in, k, b[r], 256); return b[r]; }
static void set(void *in, const char *k, const char *v) { E->set_param(in, k, v); }
int main(int argc, char **argv) {
    E = mpc_engine();
    void *in = E->create(argc > 1 ? argv[1] : NULL);
    for (int t = 1; t < FX_VISIBLE; t++) {
        char v[16]; snprintf(v, 16, "%d", t); set(in, "s2_sel", v);
        const char *nm = FX[t].name;
        CHECK(strlen(get(in, "s2_e1")) > 3, "%s: no description", nm);
        CHECK(get(in, "s2_e3")[0] != 0, "%s: line 3 answers", nm);
        int np = FX[t].np <= 3 ? 1 : (FX[t].np + 2) / 3;
        char want[16]; snprintf(want, 16, "PG 1/%d", np);
        CHECK(!strcmp(get(in, "s2_pg"), want), "%s: picking it shows %s (got %s)", nm, want, get(in, "s2_pg"));
        if (FX[t].np) CHECK(strcmp(get(in, "s2_n1"), " "), "%s: knob 1's name on the pedal screen", nm);
        for (int k = 0; k < np; k++) { set(in, "s2_page", "1"); set(in, "s2_page", "0"); }
        CHECK(!strcmp(get(in, "s2_pg"), want), "%s: %d taps come back to page 1 (%s)", nm, np, get(in, "s2_pg"));
    }
    set(in, "s2_sel", "0");
    CHECK(strlen(get(in, "s2_e1")) > 3, "empty pedal shows its hint");
    printf("%d effects; %d checks, %d failed\n", FX_VISIBLE - 1, checks, fails);
    return fails;
}
