/* zfxtest.c <data dir> -- Z-Rack (the engine built with -DNSLOT=4 -DZFX): four units, THRU and on at start, every effect
 * selectable and finite, the cab IR picked by the CabIR knob, the state round-tripped, programs named. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static const mpc_engine_t *E; static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const char *get(void *in, const char *k) { static char b[512]; b[0] = 0; E->get_param(in, k, b, sizeof b); return b; }
int main(int argc, char **argv) {
    E = mpc_engine(); void *in = E->create(argc > 1 ? argv[1] : NULL);
    for (int w = 0; w < 100 && !strstr(get(in, "status"), "IR(s)"); w++) usleep(20000);
    CHECK(!strcmp(get(in, "s1_sel"), "0") && !strcmp(get(in, "s1_on"), "1"), "starts on THRU, on (%s, %s)", get(in, "s1_sel"), get(in, "s1_on"));
    CHECK(get(in, "s4_sel")[0] && get(in, "s5_sel")[0] == 0, "four units, no fifth (%s)", get(in, "s5_sel"));
    CHECK(get(in, "patch:72")[0] && !strstr(get(in, "patch:72"), "---"), "program name: %s", get(in, "patch:72"));
    int16_t i_[256], o[256]; int cab = -1, bad = 0;
    for (int t = 0; t < FX_VISIBLE; t++) {
        char v[8]; snprintf(v, sizeof v, "%d", t); E->set_param(in, "s1_sel", v);
        if (!strcmp(get(in, "s1_name"), "CabIR")) cab = t;
        if (t % 16 == 0) usleep(15000);   /* the worker attaches memory */
        for (int b = 0; b < 8; b++) {
            for (int j = 0; j < 256; j++) i_[j] = (int16_t)(8000 * sin(j * 0.07 + b));
            E->process(in, i_, o, 128);
        }
        for (int j = 0; j < 256; j++) if (o[j] == 32767 || o[j] == -32768) bad++;
    }
    CHECK(bad < 2000, "hard clipping across the effects: %d samples", bad);
    CHECK(cab > 0, "CabIR is selectable");
    char v[8]; snprintf(v, sizeof v, "%d", cab); E->set_param(in, "s1_sel", v);
    E->set_param(in, "s1_p1", "0.08");   /* the Cab knob */
    for (int w = 0; w < 50; w++) { E->process(in, i_, o, 128); usleep(10000); }
    char ir[128]; snprintf(ir, sizeof ir, "%s", get(in, "s1_ir"));
    CHECK(!strncmp(ir, "CAB ", 4) && !strstr(ir, "loading") && !strstr(ir, " 1/"), "the Cab knob picks an IR (%s)", ir);
    char st[512]; snprintf(st, sizeof st, "%s", get(in, "state"));
    void *in2 = E->create(argc > 1 ? argv[1] : NULL);
    for (int w = 0; w < 100 && !strstr(get(in2, "status"), "IR(s)"); w++) usleep(20000);
    E->set_param(in2, "state", st);
    for (int w = 0; w < 50; w++) { E->process(in2, i_, o, 128); usleep(10000); }
    CHECK(!strcmp(get(in2, "s1_name"), "CabIR"), "state brings the effect back (%s)", get(in2, "s1_name"));
    CHECK(!strcmp(get(in2, "s1_ir"), ir), "state brings the IR back (%s vs %s)", get(in2, "s1_ir"), ir);
    printf("%s\n%d checks, %d failed\n", get(in, "status"), checks, fails);
    E->destroy(in2); E->destroy(in);
    return fails != 0;
}
