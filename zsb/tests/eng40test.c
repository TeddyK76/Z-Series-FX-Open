/* eng40test.c <empty temp data dir> -- the rebuilt engine (4.0, 2026-11-07): pedals don't touch each other.
 *  1 bypass (the footswitch) flips only its own pedal: no patch change, no other pedal's on/off, no other pedal's knobs
 *  2 a pedal switched off (and one that keeps changing its effect) doesn't change what the others sound like
 *  3 each IR pedal loads its own IR: CabIR (Cab knob), an artist rig (Cab knob), the IR Verb (Space knob), named on
 *    its own readout; two IR Verbs on two spaces at once
 *  4 memory on demand: an empty engine is small; Tetrachrome / Terrarium get their arena and play
 *  5 state round trip (SC4), positions kept; a 3.x state (SC2) still loads
 *  6 SAVE writes User/NNN name.zch and the chain comes back from the patch list
 *  7 two NAM Amp pedals load their own models (needs NAM/ in the data dir)
 * Exit status = failed checks. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#ifndef NSLOT
#define NSLOT 8
#endif
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL: "); printf(__VA_ARGS__); printf("\n"); } else { printf("ok   "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const mpc_engine_t *E;
static void *in;
static int find(const char *n) { for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, n)) return i; return -1; }
static void setk(const char *k, const char *v) { E->set_param(in, k, v); }
static void seti(const char *fmt, int s, int v) { char k[32], b[16]; snprintf(k, 32, fmt, s); snprintf(b, 16, "%d", v); setk(k, b); }
static void sel(int s, const char *name) { seti("s%d_sel", s, find(name)); seti("s%d_on", s, 1); }
static int geti(const char *fmt, int s) { char k[32], b[64]; snprintf(k, 32, fmt, s); b[0] = 0; E->get_param(in, k, b, 64); return atoi(b); }
static void gets(const char *fmt, int s, char *b, int n) { char k[32]; snprintf(k, 32, fmt, s); b[0] = 0; E->get_param(in, k, b, n); }
static int16_t I[256], O[256];
static long tpos;
static void blocks(int nb, double *energy) {
    for (int b = 0; b < nb; b++) {
        for (int j = 0; j < 128; j++, tpos++) { double v = 0.25 * sin(tpos * 0.031) * exp(-fmod(tpos / 44100.0, 0.5) * 6); I[2 * j] = I[2 * j + 1] = (int16_t)(v * 32767); }
        E->process(in, I, O, 128);
        if (energy) for (int j = 0; j < 256; j++) *energy += (double)O[j] * O[j];
    }
}
static void settle(void) { for (int i = 0; i < 40; i++) { usleep(5000); blocks(2, NULL); } }
static void clear_chain(void) { for (int s = 1; s <= NSLOT; s++) seti("s%d_sel", s, 0); settle(); }
static long rss_kb(void) { FILE *f = fopen("/proc/self/status", "r"); char l[256]; long v = 0; while (f && fgets(l, sizeof l, f)) if (!strncmp(l, "VmRSS:", 6)) v = atol(l + 6); if (f) fclose(f); return v; }

int main(int argc, char **argv) {
    E = mpc_engine();
    long r0 = rss_kb();
    in = E->create(argc > 1 ? argv[1] : NULL);
    usleep(300000);
    long grow = rss_kb() - r0;
    CHECK(grow < 8000, "an engine costs %ld KB at start (3.x: ~25 MB)", grow);

    /* ---- 1 bypass */
    setk("patch", "5"); settle();
    int patch0 = geti("patch", 0);
    int on0[NSLOT + 1], type0[NSLOT + 1];
    for (int s = 1; s <= NSLOT; s++) { on0[s] = geti("s%d_on", s); type0[s] = geti("s%d_sel", s); }
    int tgt = 1; while (tgt < NSLOT && !type0[tgt]) tgt++;
    char k1[32]; snprintf(k1, 32, "s%d_p1", tgt == 1 ? 2 : 1);
    char before[64]; E->get_param(in, k1, before, 64);
    seti("s%d_fsw", tgt, 1); seti("s%d_fsw", tgt, 0); settle();
    CHECK(geti("patch", 0) == patch0, "bypass keeps the patch (%d)", geti("patch", 0));
    CHECK(geti("s%d_on", tgt) == !on0[tgt], "bypass flips pedal %d", tgt);
    int others = 1;
    for (int s = 1; s <= NSLOT; s++) if (s != tgt && (geti("s%d_on", s) != on0[s] || geti("s%d_sel", s) != type0[s])) others = 0;
    char after[64]; E->get_param(in, k1, after, 64);
    CHECK(others && !strcmp(before, after), "bypass touches no other pedal");
    seti("s%d_fsw", tgt, 1); settle();
    CHECK(geti("s%d_on", tgt) == on0[tgt], "a second press brings it back");

    /* ---- 2 a pedal off, or busy changing effects, leaves the others alone */
    clear_chain();
    sel(1, "Delay"); sel(2, "OverDrive"); settle();
    double ref = 0, test = 0;
    tpos = 0; blocks(600, &ref);
    double ref2 = 0;   /* the same twice: how repeatable the chain itself is */
    clear_chain(); sel(1, "Delay"); sel(2, "OverDrive"); settle();
    tpos = 0; blocks(600, &ref2);
    double rep = fabs(10 * log10((ref2 + 1) / (ref + 1)));
    clear_chain(); sel(1, "Delay"); sel(2, "OverDrive"); settle();
    seti("s%d_on", 5, 0);
    tpos = 0;
    for (int r = 0; r < 12; r++) {   /* pedal 5: switched off, its effect changing every 50 blocks */
        static const char *const W[] = {"Chorus", "IR Verb", "ChromaCon", "MicroCosm", "King Buzz", "TapeEcho"};
        seti("s%d_sel", 5, find(W[r % 6])); seti("s%d_on", 5, 0);
        blocks(50, &test);
    }
    CHECK(fabs(10 * log10((test + 1) / (ref + 1))) <= rep + 0.01, "pedals 1-2 sound the same while pedal 5 changes (%.3f dB; the chain repeats within %.3f dB)", 10 * log10((test + 1) / (ref + 1)), rep);

    /* ---- 3 own IRs */
    clear_chain();
    sel(2, "CabIR"); sel(4, "IR Verb"); sel(6, "IR Verb"); sel(8, "King Buzz");
    setk("s4_p1", "0.29");   /* space 30 */
    setk("s6_p1", "0.70");   /* space 70 */
    for (int i = 0; i < 60; i++) { usleep(10000); blocks(2, NULL); }
    char a[96], b[96], c[96], d[96];
    gets("s%d_ir", 2, a, 96); gets("s%d_ir", 4, b, 96); gets("s%d_ir", 6, c, 96); gets("s%d_ir", 8, d, 96);
    printf("     readouts: [%s] [%s] [%s] [%s]\n", a, b, c, d);
    CHECK(!strncmp(a, "CAB ", 4) && !strstr(a, "loading") && !strstr(a, "none"), "CabIR names its cab");
    CHECK(!strncmp(b, "SPACE ", 6) && !strstr(b, "loading") && !strstr(b, "none"), "IR Verb 4 names its space");
    CHECK(!strncmp(c, "SPACE ", 6) && strcmp(b, c), "IR Verb 6 has a different space");
    CHECK(!strncmp(d, "CAB ", 4) && !strstr(d, "loading"), "the rig loads its own cab");
    double e2 = 0; blocks(200, &e2);
    CHECK(e2 > 1e6, "the IR chain plays");

    /* ---- 4 Tetrachrome and Terrarium in pedals 7 and 8 */
    clear_chain();
    sel(7, "ChromaCon"); sel(8, "MicroCosm");
    for (int i = 0; i < 40; i++) { usleep(5000); blocks(2, NULL); }
    double e3 = 0; blocks(400, &e3);
    CHECK(e3 > 1e6, "Tetrachrome + Terrarium play in pedals 7-8");

    /* ---- 5 state */
    clear_chain();
    sel(1, "T Scream"); sel(4, "IR Verb"); sel(NSLOT, "Delay"); setk("s4_p1", "0.5"); seti("s%d_case", 2, 7);
    settle();
    char st[4096]; E->get_param(in, "state", st, sizeof st);
    clear_chain();
    setk("state", st); settle();
    char st2[4096]; E->get_param(in, "state", st2, sizeof st2);
    CHECK(!strcmp(st, st2), "state round trip (SC4)");
    CHECK(geti("s%d_sel", 2) == 0 && geti("s%d_sel", 4) == find("IR Verb") && geti("s%d_sel", NSLOT) == find("Delay"), "positions kept");
    CHECK(geti("s%d_case", 2) == 7, "colours kept");
    setk("state", "SC2|m=90|pd=1|pt=3|tp=0|st=0|ma=30|lk=0000|cs=1,0,8,5|pn=Old|ir=x|s=0;0;0;0;");
    settle();
    CHECK(geti("master", 0) == 90, "a 3.x state still loads");

    /* ---- 6 save */
    clear_chain();
    sel(1, "OverDrive"); sel(3, "Plate"); settle();
    int n0 = 0; { char t[64]; for (int i = 0; i < 768; i++) { char k[16]; snprintf(k, 16, "patch:%d", i); E->get_param(in, k, t, 64); if (!strstr(t, "---")) n0 = i + 1; } }
    setk("save", "1"); setk("save", "0");
    for (int i = 0; i < 100; i++) { usleep(10000); blocks(1, NULL); }
    int n1 = 0; { char t[64]; for (int i = 0; i < 768; i++) { char k[16]; snprintf(k, 16, "patch:%d", i); E->get_param(in, k, t, 64); if (!strstr(t, "---")) n1 = i + 1; } }
    CHECK(n1 == n0 + 1, "SAVE adds the chain to the patch list (%d -> %d)", n0, n1);
    char s1[64]; E->get_param(in, "status", s1, 64);
    printf("     status: %s\n", s1);

    /* ---- 7 NAM (4.0 beta 5): two NAM Amp pedals, each its own model, named on its readout, playing */
    clear_chain();
    sel(3, "NAM Amp"); sel(5, "NAM Amp");
    setk("s3_p1", "0.2"); setk("s5_p1", "0.45");
    for (int i = 0; i < 100; i++) { usleep(10000); blocks(2, NULL); }
    char na[96], nb[96]; gets("s%d_ir", 3, na, 96); gets("s%d_ir", 5, nb, 96);
    printf("     NAM readouts: [%s] [%s]\n", na, nb);
    CHECK(!strncmp(na, "AMP ", 4) && !strstr(na, "loading") && !strstr(na, "none") && !strstr(na, "unread") && !strstr(nb, "unread") && !strstr(nb, "empty") && !strstr(nb, "loading") && strcmp(na, nb), "two NAM pedals load their own models");
    double en = 0; blocks(300, &en);
    CHECK(en > 1e6, "the NAM chain plays");

    E->destroy(in);
    printf("%d of %d checks passed\n", checks - fails, checks);
    return fails;
}
