/* n4test.c <data dir> [--levels] -- Z-FX-Nano-4's engine (src/nano4.c):
 *  1 starts with no chain (number 0, Empty): audio passes untouched
 *  2 every chain: loads by number, shows its name / type, its slots hold the chain, plays a riff (finite, audible, no
 *    hard clipping); --levels prints one line per chain for tools/level_n4.py
 *  3 picking the chain that is picked changes nothing (an edit survives the host re-asserting the number)
 *  4 the type selector jumps to a type's first chain; the same type again changes nothing
 *  5 state round trip: chain number, edits and output come back; a restored state does not reload the chain
 *  6 no Loop on the selector; no bypass (on writes change nothing)
 *  7 2000 random steps against a model
 *  8 nothing was written into the data folder
 * Exit status = failures. */
#include "engine.h"
#include "fx_table.h"
#include "factory_n4.h"
#include <dirent.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
static const mpc_engine_t *E; static void *in;
static int fails, checks, quiet;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL  "); printf(__VA_ARGS__); printf("\n"); } else if (!quiet) { printf("ok    "); printf(__VA_ARGS__); printf("\n"); } } while (0)
static void setk(const char *k, const char *v) { E->set_param(in, k, v); }
static void seti(const char *k, int v) { char b[16]; snprintf(b, 16, "%d", v); setk(k, b); }
static void setf(const char *k, double v) { char b[24]; snprintf(b, 24, "%.5f", v); setk(k, b); }
static const char *gets_(const char *k) { static char b[4][2048]; static int r; char *o = b[r++ & 3]; o[0] = 0; E->get_param(in, k, o, 2048); return o; }
static int geti(const char *k) { return atoi(gets_(k)); }
static const char *sk(int s, const char *k) { static char b[4][24]; static int r; char *o = b[r++ & 3]; snprintf(o, 24, "s%d_%s", s + 1, k); return o; }
static long tpos;
static double play(int blocks, double *peak, int *clip, int *bad) {
    int16_t i[256], o[256]; double s = 0;
    for (int b = 0; b < blocks; b++) {
        for (int j = 0; j < 128; j++, tpos++) {
            double t = tpos / 44100.0, ph = fmod(t, 0.375); static const double f[4] = {82.4, 110, 146.8, 196};
            double fr = f[(int)(t / 0.375) % 4];
            double v = 0.3 * exp(-ph * 4) * ((2 * fmod(t * fr, 1.0) - 1) * 0.6 + 0.4 * sin(2 * M_PI * 3 * fr * t));
            i[2 * j] = i[2 * j + 1] = (int16_t)(v * 32767);
        }
        E->process(in, i, o, 128);
        for (int j = 0; j < 256; j++) {
            double a = o[j] / 32768.0; s += a * a;
            if (peak && fabs(a) > *peak) *peak = fabs(a);
            if (clip && abs(o[j]) >= 32700) (*clip)++;
            if (bad && !isfinite(a)) (*bad)++;
        }
    }
    return 10 * log10(s / (blocks * 256.0) + 1e-20);
}
static void settle(int ms) { for (int i = 0; i < ms / 5; i++) { usleep(5000); play(1, NULL, NULL, NULL); } }
static void tree(const char *d, long *n, long long *bytes, long *newest) {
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
static int LOOPT;
static int idx_of(uint32_t id) { for (int i = 1; i < FX_COUNT; i++) if (FX[i].id == id) return i; return 0; }
static int opt(int t) { return t > LOOPT ? t - 1 : t; }
static int chain_held(int p) {   /* the slots show chain p as built */
    for (int s = 0; s < 4; s++) {
        int t = s < N4P[p].n ? idx_of(N4P[p].fx[s].id) : 0;
        const char *nm = gets_(sk(s, "sel_display"));
        if (strcmp(nm, t ? FX[t].name : "EMPTY")) { printf("      slot %d shows %s, chain %d (%s) has %s\n", s + 1, nm, p, N4P[p].name, t ? FX[t].name : "EMPTY"); return 0; }
        for (int q = 0; t && q < FX[t].np; q++) {
            char k[16]; snprintf(k, 16, "p%d", q + 1);
            double v = atof(gets_(sk(s, k))); int mx = FX[t].p[q].max, want = N4P[p].fx[s].v[q];
            if (mx && (int)lround(v * mx) != want) { printf("      %s slot %d knob %d is %d, not %d\n", N4P[p].name, s + 1, q + 1, (int)lround(v * mx), want); return 0; }
        }
    }
    return 1;
}
int main(int argc, char **argv) {
    const char *dir = argc > 1 ? argv[1] : ".";
    int levels = argc > 2 && !strcmp(argv[2], "--levels");
    long n0 = 0, t0 = 0; long long b0 = 0; tree(dir, &n0, &b0, &t0);
    for (int i = 1; i < FX_VISIBLE; i++) if (FX[i].fam == FAM_LOOPER) LOOPT = i;
    E = mpc_engine(); in = E->create(dir);
    for (int w = 0; w < 200; w++) { if (strstr(gets_("status"), "IRs")) break; usleep(20000); }
    printf("%s\n", gets_("status"));
    CHECK(geti("preset") == 0 && !strcmp(gets_("pname"), N4P[0].name) && chain_held(0), "1 starts with no chain (%s, %s)", gets_("pname"), gets_("pinfo"));
    CHECK(!strncmp(gets_("state"), "ZN4|p=0|", 8), "1 state %.40s...", gets_("state"));

    quiet = 1;
    double lo = 1e9, hi = -1e9; int c0 = checks, f0 = fails;
    for (int p = 0; p < N4_PRESETS; p++) {
        seti("preset", p);
        CHECK(geti("preset") == p && !strcmp(gets_("pname"), N4P[p].name) && !strcmp(gets_("preset_display"), N4P[p].name), "chain %d shows %s, not %s", p, gets_("pname"), N4P[p].name);
        CHECK((!p || !strncmp(gets_("pinfo"), N4P[p].cat, strlen(N4P[p].cat))) && !strcmp(N4_CAT[geti("pcat")], N4P[p].cat), "chain %d type %s / %s", p, gets_("pinfo"), N4P[p].cat);
        CHECK(chain_held(p), "chain %d (%s) in the slots", p, N4P[p].name);
        usleep(30000);
        for (int k = 0; k < 8; k++) { usleep(10000); play(2, NULL, NULL, NULL); }
        int bad = 0, clip = 0; double pk = 0;
        play(80, NULL, NULL, &bad);
        double db = play(400, &pk, &clip, &bad);
        char ir[96] = ""; for (int s = 0; s < 4 && ir[0] <= ' '; s++) snprintf(ir, sizeof ir, "%s", gets_(sk(s, "ir")));
        if (levels) printf("%3d %-10s %-11s %6.1f dB  peak %.2f  clip %5d  %s\n", p + 1, N4P[p].name, N4P[p].cat, db, pk, clip, ir[0] > ' ' ? ir : "");
        CHECK(!bad, "%s: %d non-finite samples", N4P[p].name, bad);
        CHECK(db > -45, "%s: too quiet (%.1f dB)", N4P[p].name, db);
        CHECK(clip < 2000, "%s: clips %d samples", N4P[p].name, clip);
        CHECK(!strstr(ir, "empty") && !strstr(ir, "none") && !strstr(ir, "unreadable"), "%s: IR %s", N4P[p].name, ir);
        if (db < lo) lo = db;
        if (db > hi) hi = db;
    }
    quiet = 0;
    CHECK(fails == f0, "2 all %d chains load, show, and play (%d checks), levels %.1f .. %.1f dB", N4_PRESETS, checks - c0, lo, hi);

    /* 3 an edit survives the same number again */
    seti("preset", 7); settle(100);
    setf("s1_p1", 0.9); seti("s2_sel", 20);
    char st[2048]; snprintf(st, sizeof st, "%s", gets_("state"));
    CHECK(strstr(gets_("pname"), " *") != NULL, "3 an edited chain is marked (%s)", gets_("pname"));
    seti("preset", 7); seti("pcat", geti("pcat"));
    CHECK(!strcmp(st, gets_("state")), "3 the same chain / type again keeps the edits");
    seti("preset", 8); seti("preset", 7);
    CHECK(strcmp(st, gets_("state")) && !strstr(gets_("pname"), " *") && chain_held(7), "3 another chain and back: the chain as built");

    /* 4 the type selector */
    seti("preset", 299);
    for (int c = 0; c < N4_NCAT; c++) { seti("pcat", c); CHECK((c == N4_NCAT - 1 || geti("preset") == N4_FIRST[c]) && geti("pcat") == c, "4 type %s -> chain %d (%s)", N4_CAT[c], geti("preset"), gets_("pname")); }
    seti("preset", N4_FIRST[2] + 13); seti("pcat", 2);
    CHECK(geti("preset") == N4_FIRST[2] + 13, "4 the same type again stays on the chain");
    seti("preset", 9999); CHECK(geti("preset") == N4_PRESETS - 1, "4 past the end: the last chain");
    seti("preset", -5); CHECK(geti("preset") == 0, "4 before the start: the first");

    /* 5 state */
    seti("preset", 123); setf("s1_p2", 0.25); seti("s4_sel", 77); seti("master", 80);
    snprintf(st, sizeof st, "%s", gets_("state"));
    E->destroy(in); in = E->create(dir); settle(200);
    setk("state", st);
    CHECK(!strcmp(st, gets_("state")) && geti("preset") == 123 && geti("master") == 80 && geti("s4_sel") == 77, "5 a new instance takes the state: chain %d, edits, output", geti("preset"));
    CHECK(strstr(gets_("pname"), " *") != NULL, "5 ... and still shows it as edited (%s)", gets_("pname"));
    seti("preset", 123);
    CHECK(!strcmp(st, gets_("state")), "5 the host re-asserting chain 124 after the restore changes nothing");
    setk("state", "garbage"); setk("state", "ZN4|p=99999|m=100|s=zz;");
    CHECK(geti("preset") == N4_PRESETS - 1, "5 a broken state is survived");
    settle(100);

    /* 6 no Loop, no bypass */
    int nv = 0; for (int o = 1; o < FX_VISIBLE; o++) { seti("s1_sel", o); if (!strcmp(gets_("s1_sel_display"), "Loop")) nv++; }
    CHECK(nv == 0 && LOOPT > 0, "6 no Loop on the selector");
    seti("s1_sel", opt(10)); snprintf(st, sizeof st, "%s", gets_("state"));
    setk("s1_on", "0"); setk("s1_fsw", "1"); setk("pedal", "0");
    CHECK(!strcmp(st, gets_("state")), "6 on / footswitch writes change nothing");

    /* 7 random steps */
    srand(4);
    int model = geti("preset"), bad = 0, wrong = 0;
    for (int i = 0; i < 2000; i++) {
        int r = rand() % 10;
        if (r < 3) { model = rand() % N4_PRESETS; seti("preset", model); }
        else if (r < 4) { int c = rand() % N4_NCAT; int cur = 0; while (cur < N4_NCAT - 1 && model >= N4_FIRST[cur + 1]) cur++; if (c != cur) model = N4_FIRST[c]; seti("pcat", c); }
        else if (r < 6) seti(sk(rand() % 4, "sel"), rand() % (FX_VISIBLE - 1));
        else if (r < 9) { char k[8]; snprintf(k, 8, "p%d", 1 + rand() % 9); setf(sk(rand() % 4, k), rand() / (double)RAND_MAX); }
        else { snprintf(st, sizeof st, "%s", gets_("state")); setk("state", st); if (strcmp(st, gets_("state"))) wrong++; }
        if (geti("preset") != model) wrong++;
        if (i % 4 == 0) usleep(500);
        play(2, NULL, NULL, &bad);
    }
    CHECK(!wrong && !bad, "7 2000 random steps: the chain number always the one picked, audio finite (%d wrong, %d bad)", wrong, bad);
    E->destroy(in);
    long n1 = 0, t1 = 0; long long b1 = 0; tree(dir, &n1, &b1, &t1);
    CHECK(n1 == n0 && b1 == b0 && t1 == t0, "8 nothing written to the data folder (%ld entries, %lld bytes)", n1, b1);
    printf("%d checks, %d failed\n", checks, fails);
    return fails != 0;
}
