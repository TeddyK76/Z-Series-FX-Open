/* nanotest.c <data dir> -- Z-FX-Nano's engine (src/nano.c):
 *  1 an empty plugin is small; it starts empty and on
 *  2 every module: picked, played (finite, not stuck at the rails), knobs at random
 *  3 no bypass (1.0.1): the footswitch and on/off writes change nothing; the effect keeps playing
 *  4 no Loop module (1.0.2)
 *  5 CabIR, IR Verb and NAM Amp load and name their file
 *  6 state round trip
 *  7 3000 random steps (module changes, bypass presses, on writes, state put back) against a model of what the user did
 *  8 nothing was written into the data folder
 * Exit status = failures. */
#include "engine.h"
#include "fx_table.h"
#include <dirent.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
static const mpc_engine_t *E; static void *in;
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); } else printf("ok    "); printf(__VA_ARGS__); printf("\n"); } while (0)
static void setk(const char *k, const char *v) { E->set_param(in, k, v); }
static void seti(const char *k, int v) { char b[16]; snprintf(b, 16, "%d", v); setk(k, b); }
static int geti(const char *k) { char b[64]; b[0] = 0; E->get_param(in, k, b, 64); return atoi(b); }
/* the selector's option for an effect: the table index, less one after Loop (not on the selector) */
static int LOOPT;
static int opt(int t) { return t > LOOPT ? t - 1 : t; }
static int find(const char *n) { for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, n)) return opt(i); return -1; }
static int16_t I[256], O[256]; static long tpos;
static double blocks(int nb, int *bad) {
    double e = 0;
    for (int b = 0; b < nb; b++) {
        for (int j = 0; j < 128; j++, tpos++) { double v = 0.25 * sin(tpos * 0.031) * exp(-fmod(tpos / 44100.0, 0.5) * 6); I[2 * j] = I[2 * j + 1] = (int16_t)(v * 32767); }
        E->process(in, I, O, 128);
        for (int j = 0; j < 256; j++) { e += (double)O[j] * O[j]; if (bad && (O[j] == 32767 || O[j] == -32768)) (*bad)++; }
    }
    return e;
}
static void settle(int ms) { for (int i = 0; i < ms / 5; i++) { usleep(5000); blocks(1, NULL); } }
static long rss_kb(void) { FILE *f = fopen("/proc/self/status", "r"); char l[256]; long v = 0; while (f && fgets(l, sizeof l, f)) if (!strncmp(l, "VmRSS:", 6)) v = atol(l + 6); if (f) fclose(f); return v; }
static void tree(const char *d, long *n, long long *bytes, long *newest) {   /* every entry, hidden ones too */
    DIR *D = opendir(d); struct dirent *de; if (!D) return;
    while ((de = readdir(D))) {
        if (!strcmp(de->d_name, ".") || !strcmp(de->d_name, "..")) continue;
        char p[1024]; snprintf(p, sizeof p, "%s/%s", d, de->d_name); struct stat st;
        if (lstat(p, &st)) continue;
        (*n)++; if (st.st_mtime > *newest) *newest = st.st_mtime;
        if (S_ISDIR(st.st_mode)) tree(p, n, bytes, newest); else *bytes += st.st_size;
    }
    closedir(D);
}
int main(int argc, char **argv) {
    const char *dir = argc > 1 ? argv[1] : ".";
    long n0 = 0, t0 = 0; long long b0 = 0; tree(dir, &n0, &b0, &t0);
    for (int i = 1; i < FX_VISIBLE; i++) if (FX[i].fam == FAM_LOOPER) LOOPT = i;
    E = mpc_engine();
    long r0 = rss_kb();
    in = E->create(dir);
    settle(300);
    CHECK(rss_kb() - r0 < 3000, "an empty Z-FX-Nano costs %ld KB", rss_kb() - r0);
    CHECK(geti("s1_sel") == 0 && geti("s1_lp") == 0, "starts empty");
    char b[4096]; b[0] = 0; E->get_param(in, "s2_sel", b, sizeof b);
    CHECK(!b[0], "one unit only");

    int bad = 0, nmod = 0; uint32_t rng = 9;
    for (int t = 1; t < FX_VISIBLE; t++) {
        if (t == LOOPT) continue;
        char dn[64]; dn[0] = 0;
        seti("s1_sel", opt(t)); E->get_param(in, "s1_sel_display", dn, sizeof dn);
        if (geti("s1_sel") != opt(t) || strcmp(dn, FX[t].name)) { printf("     %s: picked %d, shows %d %s\n", FX[t].name, opt(t), geti("s1_sel"), dn); bad++; }
        for (int k = 1; k <= 9; k++) { rng = rng * 1664525u + 1013904223u; char key[16], v[16]; snprintf(key, 16, "s1_p%d", k); snprintf(v, 16, "%.3f", (rng >> 8) / 16777216.0); setk(key, v); }
        int clip = 0; settle(10); blocks(30, &clip);
        if (clip > 5000) { printf("     %s stuck at the rails (%d samples)\n", FX[t].name, clip); bad++; }
        nmod++;
    }
    CHECK(!bad, "all %d modules pick and play (random knobs)", nmod);
    seti("s1_sel", 0); settle(100);

    int OD = find("Z Scream"), CHO = find("StereoCho"), FUZ = find("Bon-Fire");
    seti("s1_sel", OD); settle(100);
    setk("s1_fsw", "1"); setk("s1_fsw", "0"); setk("s1_on", "0");
    b[0] = 0; E->get_param(in, "s1_on", b, sizeof b);
    CHECK(geti("s1_sel") == OD && geti("s1_led") == 1 && !b[0], "no bypass: the footswitch and an on/off write change nothing");
    seti("s1_sel", 0); settle(100); blocks(100, NULL);
    double thru = blocks(689, NULL);
    seti("s1_sel", FUZ); settle(100); blocks(100, NULL);
    double wet = blocks(689, NULL);
    setk("s1_fsw", "1"); setk("s1_fsw", "0"); blocks(100, NULL);
    double still = blocks(689, NULL);
    CHECK(fabs(10 * log10(still / wet)) < 0.5 && fabs(10 * log10(wet / thru)) > 1, "the effect keeps playing (%.2f dB; effect vs empty %.1f dB)", 10 * log10(still / wet), 10 * log10(wet / thru));
    int loops = 0; char nm[64];
    for (int o = 0; o <= 460; o++) { seti("s1_sel", o); nm[0] = 0; E->get_param(in, "s1_sel_display", nm, sizeof nm); if (!strcmp(nm, "Loop")) loops++; }
    setk("state", "ZN1|m=100|s=40260310,1,100,100,100,0,0,120,0,50,0;"); settle(20);   /* a state holding Loop */
    CHECK(!loops && geti("s1_sel") == 0, "no Loop on the selector; a saved Loop loads as empty");

    const char *irs[3] = {"CabIR", "IR Verb", "NAM Amp"}, *tag[3] = {"CAB ", "SPACE ", "AMP "}; int irok = 1;
    for (int k = 0; k < 3; k++) {
        seti("s1_sel", find(irs[k])); setk("s1_p1", "0.3"); settle(900);
        char a[96]; a[0] = 0; E->get_param(in, "s1_ir", a, 96); printf("     [%s]\n", a);
        if (strncmp(a, tag[k], strlen(tag[k])) || strstr(a, "loading") || strstr(a, "none") || blocks(100, NULL) < 1e5) irok = 0;
    }
    CHECK(irok, "CabIR, IR Verb and NAM Amp load, name their file and play");

    char st[4096], st2[4096];
    seti("s1_sel", OD); setk("s1_p1", "0.7"); setk("master", "80"); settle(50);
    E->get_param(in, "state", st, sizeof st);
    seti("s1_sel", CHO); setk("master", "100");
    setk("state", st); settle(20);
    E->get_param(in, "state", st2, sizeof st2);
    CHECK(!strcmp(st, st2) && geti("s1_sel") == OD, "state round trip (%s)", st);
    { int ti = 0; for (int i = 1; i < FX_VISIBLE; i++) if (!strcmp(FX[i].name, "Z Scream")) ti = i;   /* (Boutique: OverDrive's slot is a pedal now) */
      char old[96]; snprintf(old, sizeof old, "ZN1|m=100|s=%x,0,70,50,100,0,0,0,0,0,0;", (unsigned)FX[ti].id);
      setk("state", old); settle(20); }   /* a 1.0.0 state saved bypassed */
    CHECK(geti("s1_sel") == OD && geti("s1_led") == 1, "a 1.0.0 state saved bypassed loads, on");

    int want = geti("s1_sel"), fail7 = 0; srand(4);
    for (int i = 0; i < 3000 && !fail7; i++) {
        int r = rand() % 100;
        if (r < 50) { int v = rand() % (FX_VISIBLE - 1); seti("s1_sel", v); want = v; }
        else if (r < 80) { setk("s1_fsw", "1"); setk("s1_fsw", "0"); }
        else { E->get_param(in, "state", st, sizeof st); setk("state", st); }
        blocks(1 + rand() % 3, NULL);
        if (geti("s1_sel") != want || geti("s1_led") != (want != 0)) { printf("     step %d: sel %d/%d\n", i, geti("s1_sel"), want); fail7 = 1; }
    }
    CHECK(!fail7, "3000 random steps: the module is always the user's, and on");
    E->destroy(in);
    long n1 = 0, t1 = 0; long long b1 = 0; tree(dir, &n1, &b1, &t1);
    CHECK(n1 == n0 && b1 == b0 && t1 == t0, "nothing written to the data folder (%ld entries, %lld bytes before and after)", n1, b1);
    printf("%d of %d checks passed\n", checks - fails, checks);
    return fails;
}
