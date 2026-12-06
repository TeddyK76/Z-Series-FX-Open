/* quadtest.c <data dir> -- Z-Quad's engine (src/quad.c):
 *  1 an empty plugin is small; the four slots start empty and on
 *  2 every module on every slot: picked, played (finite, below clipping), knobs at random
 *  3 bypass flips only that slot; the module stays; a module changed while bypassed stays when it comes back on
 *  4 bypass passes the signal untouched (a slot off = an empty slot)
 *  5 IRs and NAM per slot: CabIR, IR Verb and NAM Amp each name their own file
 *  6 state round trip; a host putting back an older copy of the state gets the live (latest) one
 *  7 2000 random steps (module changes, bypass presses, on writes, states) against a model of what the user did
 * Exit status = failures. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static const mpc_engine_t *E; static void *in;
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); } else printf("ok    "); printf(__VA_ARGS__); printf("\n"); } while (0)
static void setk(const char *k, const char *v) { E->set_param(in, k, v); }
static void seti(const char *fmt, int s, int v) { char k[32], b[16]; snprintf(k, 32, fmt, s); snprintf(b, 16, "%d", v); setk(k, b); }
static int geti(const char *fmt, int s) { char k[32], b[64]; snprintf(k, 32, fmt, s); b[0] = 0; E->get_param(in, k, b, 64); return atoi(b); }
static void gets(const char *fmt, int s, char *b, int n) { char k[32]; snprintf(k, 32, fmt, s); b[0] = 0; E->get_param(in, k, b, n); }
static int find(const char *n) { for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, n)) return i; return -1; }
static int16_t I[256], O[256]; static long tpos;
static double blocks(int nb, double *peak, int *bad) {
    double e = 0;
    for (int b = 0; b < nb; b++) {
        for (int j = 0; j < 128; j++, tpos++) { double v = 0.25 * sin(tpos * 0.031) * exp(-fmod(tpos / 44100.0, 0.5) * 6); I[2 * j] = I[2 * j + 1] = (int16_t)(v * 32767); }
        E->process(in, I, O, 128);
        for (int j = 0; j < 256; j++) { e += (double)O[j] * O[j]; if (peak && fabs(O[j]) > *peak) *peak = fabs(O[j]); if (bad && (O[j] == 32767 || O[j] == -32768)) (*bad)++; }
    }
    return e;
}
static void settle(int ms) { for (int i = 0; i < ms / 5; i++) { usleep(5000); blocks(1, NULL, NULL); } }
static long rss_kb(void) { FILE *f = fopen("/proc/self/status", "r"); char l[256]; long v = 0; while (f && fgets(l, sizeof l, f)) if (!strncmp(l, "VmRSS:", 6)) v = atol(l + 6); if (f) fclose(f); return v; }
int main(int argc, char **argv) {
    E = mpc_engine();
    long r0 = rss_kb();
    in = E->create(argc > 1 ? argv[1] : NULL);
    settle(300);
    CHECK(rss_kb() - r0 < 6000, "an empty Z-Quad costs %ld KB", rss_kb() - r0);
    int empty = 1; for (int s = 1; s <= 4; s++) if (geti("s%d_sel", s) || !geti("s%d_on", s)) empty = 0;
    CHECK(empty, "four empty slots, on");
    char b[128]; E->get_param(in, "s5_sel", b, sizeof b);
    CHECK(!b[0], "no fifth slot");

    /* 2 every module on every slot */
    int bad = 0, nmod = 0; uint32_t rng = 9;
    for (int t = 1; t < FX_VISIBLE; t++) {
        int s = 1 + t % 4;
        seti("s%d_sel", s, t);
        if (geti("s%d_sel", s) != t) { printf("     %s: picked %d, shows %d\n", FX[t].name, t, geti("s%d_sel", s)); bad++; }
        for (int k = 1; k <= 9; k++) { rng = rng * 1664525u + 1013904223u; char key[16], v[16]; snprintf(key, 16, "s%d_p%d", s, k); snprintf(v, 16, "%.3f", (rng >> 8) / 16777216.0); setk(key, v); }
        int clip = 0; double pk = 0;
        settle(10); blocks(30, &pk, &clip);
        if (clip > 5000) { printf("     %s stuck at the rails (%d samples)\n", FX[t].name, clip); bad++; }
        seti("s%d_sel", s, 0);
        nmod++;
    }
    CHECK(!bad, "all %d modules pick and play on all four slots (none stuck at the rails, random knobs)", nmod);
    for (int s = 1; s <= 4; s++) seti("s%d_sel", s, 0);
    settle(100);

    /* 3 bypass */
    int OD = find("OverDrive"), DLY = find("Delay"), CHO = find("Chorus"), FUZ = find("Noir Sunn");
    seti("s%d_sel", 1, OD); seti("s%d_sel", 2, DLY); settle(100);
    setk("s1_fsw", "1"); setk("s1_fsw", "0");
    CHECK(geti("s%d_sel", 1) == OD && !geti("s%d_on", 1) && geti("s%d_sel", 2) == DLY && geti("s%d_on", 2), "bypass turns slot 1 off and touches nothing else");
    seti("s%d_sel", 1, CHO);
    setk("s1_fsw", "1"); setk("s1_fsw", "0");
    CHECK(geti("s%d_sel", 1) == CHO && geti("s%d_on", 1), "changed while bypassed, back on: the new module stays");

    /* 4 bypass passes the signal */
    for (int s = 1; s <= 4; s++) seti("s%d_sel", s, 0);
    settle(100); blocks(100, NULL, NULL);
    double thru = blocks(689, NULL, NULL);
    seti("s%d_sel", 3, FUZ); settle(100); blocks(100, NULL, NULL);
    double wet = blocks(689, NULL, NULL);
    setk("s3_fsw", "1"); setk("s3_fsw", "0"); blocks(100, NULL, NULL);
    double off = blocks(689, NULL, NULL);
    CHECK(fabs(10 * log10(off / thru)) < 0.05 && fabs(10 * log10(wet / thru)) > 1, "a bypassed slot = an empty slot (%.3f dB; on: %.1f dB)", 10 * log10(off / thru), 10 * log10(wet / thru));

    /* 5 own IRs and NAM models */
    seti("s%d_sel", 1, find("CabIR")); seti("s%d_sel", 2, find("IR Verb")); seti("s%d_sel", 3, find("NAM Amp")); seti("s%d_sel", 4, find("NAM Amp"));
    setk("s2_p1", "0.4"); setk("s3_p1", "0.1"); setk("s4_p1", "0.3");
    settle(800);
    char a[96], c[96], d[96], f[96];
    gets("s%d_ir", 1, a, 96); gets("s%d_ir", 2, c, 96); gets("s%d_ir", 3, d, 96); gets("s%d_ir", 4, f, 96);
    printf("     [%s] [%s] [%s] [%s]\n", a, c, d, f);
    CHECK(!strncmp(a, "CAB ", 4) && !strncmp(c, "SPACE ", 6) && !strncmp(d, "AMP ", 4) && !strncmp(f, "AMP ", 4) && strcmp(d, f) &&
          !strstr(a, "loading") && !strstr(c, "loading") && !strstr(d, "loading") && !strstr(f, "loading") && !strstr(d, "none"), "each slot loads and names its own IR / model");
    double e5 = blocks(200, NULL, NULL);
    CHECK(e5 > 1e6, "the IR / NAM chain plays");

    /* 6 state, and an older copy put back */
    char st[4096], st2[4096], old[4096];
    E->get_param(in, "state", old, sizeof old);
    seti("s%d_sel", 1, DLY); seti("s%d_sel", 4, OD); setk("s4_on", "0"); settle(900);
    E->get_param(in, "state", st, sizeof st);
    setk("state", st); settle(20);
    E->get_param(in, "state", st2, sizeof st2);
    CHECK(!strcmp(st, st2), "state round trip");
    setk("state", old); settle(20);
    CHECK(geti("s%d_sel", 1) == DLY && geti("s%d_sel", 4) == OD && !geti("s%d_on", 4), "an older copy of the state put back: the latest stays (live state)");

    /* 7 random steps */
    int want[5], won[5]; for (int s = 1; s <= 4; s++) { want[s] = geti("s%d_sel", s); won[s] = geti("s%d_on", s); }
    srand(4); int fail7 = 0; int LOOP = find("Loop");
    for (int st7 = 0; st7 < 2000 && !fail7; st7++) {
        int s = 1 + rand() % 4, r = rand() % 100;
        if (r < 40) { int v = rand() % FX_VISIBLE; seti("s%d_sel", s, v); want[s] = v; }
        else if (r < 75) { char k[16]; snprintf(k, 16, "s%d_fsw", s); setk(k, "1"); setk(k, "0"); if (!(want[s] == LOOP && won[s])) won[s] = !won[s]; }
        else if (r < 90) { int v = rand() % 2; seti("s%d_on", s, v); won[s] = v; }
        else { E->get_param(in, "state", st, sizeof st); setk("state", st); }
        blocks(1 + rand() % 3, NULL, NULL);
        for (int q = 1; q <= 4; q++) if (geti("s%d_sel", q) != want[q] || geti("s%d_on", q) != won[q]) { printf("     step %d: slot %d sel %d/%d on %d/%d\n", st7, q, geti("s%d_sel", q), want[q], geti("s%d_on", q), won[q]); fail7 = 1; break; }
    }
    CHECK(!fail7, "2000 random steps: every slot keeps the user's module and on/off");
    E->destroy(in);
    printf("%d of %d checks passed\n", checks - fails, checks);
    return fails;
}
