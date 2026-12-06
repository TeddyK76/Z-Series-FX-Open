/* enginetest.c -- Z Stomp MPC 2 end to end, with checks: scan a data folder, library rows and info, an amp + IR
 * patch, the pedal page proxies, footswitch, randomize (styles, locks), morph, undo, state round trip (and an old
 * 6-slot state with NAM), save + rescan. enginetest <writable data dir>; exit status = failures. */
#include "engine.h"
#include "fx_table.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static const mpc_engine_t *E;
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL %s:%d  ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static char *get(void *in, const char *k) { static char b[8][512]; static int r; r = (r + 1) & 7; b[r][0] = 0; E->get_param(in, k, b[r], 512); return b[r]; }
static void set(void *in, const char *k, const char *v) { E->set_param(in, k, v); }
static void seti(void *in, const char *k, int v) { char b[16]; snprintf(b, sizeof b, "%d", v); E->set_param(in, k, b); }
static double play(void *in, int blocks, int *bad) {
    int16_t i[256], o[256]; double s = 0;
    for (int b = 0; b < blocks; b++) {
        for (int j = 0; j < 128; j++) { float t = (b * 128 + j) / 44100.0f; float v = 0.3f * sinf(6.2832f * 110 * t) * expf(-fmodf(t, 0.5f) * 3); i[2 * j] = i[2 * j + 1] = (int16_t)(v * 32767); }
        E->process(in, i, o, 128);
        for (int j = 0; j < 256; j++) { s += (double)o[j] * o[j]; if (bad && (o[j] == 32767 || o[j] == -32768)) (*bad)++; }
    }
    return sqrt(s / (blocks * 256.0)) / 32768;
}
static void wait_status(void *in, const char *needle) {
    for (int k = 0; k < 100 && !strstr(get(in, "status"), needle); k++) { usleep(20000); play(in, 4, NULL); }
}
static int fam_of_slot(void *in, int s) { char k[16]; snprintf(k, sizeof k, "s%d_fx", s); int t = atoi(get(in, k)); return t > 0 && t < FX_VISIBLE ? FX[t].fam : -1; }

int main(int argc, char **argv) {
    E = mpc_engine();
    void *in = E->create(argv[1]);
    wait_status(in, "IR(s)");
    printf("scan: %s\n", get(in, "status"));
    CHECK(strstr(get(in, "status"), "IR(s)") || strstr(get(in, "status"), "Cab IR"), "scan status: %s", get(in, "status"));   /* 2.3: the boot CabIR may already have loaded its IR */
    printf("top: %s | lib_1: %s | lib_1_on %s | info: %s / %s / %s\n", get(in, "top_patch"), get(in, "lib_1"), get(in, "lib_1_on"),
           get(in, "info_name"), get(in, "info_src"), get(in, "info_meta"));
    CHECK(!strcmp(get(in, "lib_1_on"), "1"), "row 1 is the current patch");

    /* an amp + IR patch: find "Plexi IR" by name */
    int plexi = -1;
    for (int i = 0; i < 768; i++) { char k[16]; snprintf(k, sizeof k, "patch:%d", i); if (strstr(get(in, k), "Plexi IR")) { plexi = i; break; } }
    CHECK(plexi >= 0, "Plexi IR patch present");
    seti(in, "patch", plexi);
    for (int k = 0; k < 20; k++) { usleep(20000); play(in, 8, NULL); }
    printf("Plexi: %s | %s | %s | %s | %s | IR %s\n", get(in, "info_fx1"), get(in, "info_fx2"), get(in, "info_fx3"), get(in, "info_fx4"), get(in, "info_meta"), get(in, "ir_file_display"));
    CHECK(!strcmp(get(in, "s3_name"), "CabIR"), "pedal 3 is the cab: %s", get(in, "s3_name"));
    int bad = 0; double r = play(in, 344, &bad);
    printf("amp+IR rms %.4f, clipped samples %d\n", r, bad);
    CHECK(r > 0.01 && r < 0.9, "amp+IR level %.4f", r);
    CHECK(plexi >= 8 ? atoi(get(in, "patch")) == plexi : 1, "patch index");
    printf("library window: [%s] [%s] ... current row on: ", get(in, "lib_1"), get(in, "lib_8"));
    int on_row = 0; for (int rr = 1; rr <= 8; rr++) { char k[16]; snprintf(k, sizeof k, "lib_%d_on", rr); if (!strcmp(get(in, k), "1")) on_row = rr; }
    printf("%d\n", on_row);
    CHECK(on_row > 0, "the current patch is visible in the library window");

    /* pedal page: proxies, paging, screen text, footswitch, selector */
    printf("pedal 2: name %s | %s | %s=%s  %s=%s  %s=%s | led %s\n", get(in, "s2_name"), get(in, "s2_pg"), get(in, "s2_n1"), get(in, "s2_v1"),
           get(in, "s2_n2"), get(in, "s2_v2"), get(in, "s2_n3"), get(in, "s2_v3"), get(in, "s2_led"));
    char n1[64]; snprintf(n1, sizeof n1, "%s", get(in, "s2_n1"));
    set(in, "s2_page", "1");
    printf("after page: %s | %s=%s\n", get(in, "s2_pg"), get(in, "s2_n1"), get(in, "s2_v1"));
    CHECK(strstr(get(in, "s2_pg"), "PG 2/"), "page flip: %s", get(in, "s2_pg"));
    CHECK(strcmp(n1, get(in, "s2_n1")), "page 2 shows other knobs");
    set(in, "s2_k1", "0.25");
    CHECK(fabs(atof(get(in, "s2_k1")) - 0.25) < 0.05, "proxy knob set: %s", get(in, "s2_k1"));
    CHECK(fabs(atof(get(in, "s2_p4")) - 0.25) < 0.05, "proxy k1 on page 2 is param 4: %s", get(in, "s2_p4"));
    set(in, "s2_fsw", "1");
    CHECK(!strcmp(get(in, "s2_on"), "0") && !strcmp(get(in, "s2_led"), "0"), "footswitch turns pedal 2 off");
    set(in, "s2_fsw", "1");
    CHECK(!strcmp(get(in, "s2_on"), "1"), "and on again");
    seti(in, "s4_fx", 5);
    CHECK(atoi(get(in, "s4_fx")) == 5 && !strcmp(get(in, "s4_on"), "1"), "selector picks effect 5: %s on %s", get(in, "s4_fx"), get(in, "s4_on"));
    printf("pedal 4 now: %s (%s) cat %s\n", get(in, "s4_name"), get(in, "s4_info"), get(in, "s4_cat"));

    /* randomize: every style, many times; audio stays sane */
    const char *styles[] = {"ALL", "CLEAN", "DIRT", "AMBIENT", "WEIRD"};
    for (int st = 0; st < 5; st++) {
        seti(in, "style", st);
        int dirt_ok = 0, n = 0, worst_clip = 0;
        for (int k = 0; k < 12; k++) {
            set(in, "randomize", "1");
            int has_drive = 0;
            for (int s = 1; s <= 4; s++) { int f = fam_of_slot(in, s); if (f == FAM_DRIVE || f == FAM_AMP) has_drive = 1; CHECK(f != FAM_NAM, "no NAM"); }
            dirt_ok += has_drive; n++;
            int b2 = 0; double rr = play(in, 120, &b2);
            CHECK(rr == rr && rr < 0.95, "random patch level %.3f", rr);
            if (b2 > worst_clip) worst_clip = b2;
        }
        printf("style %-7s e.g. %s: %s > %s > %s > %s   (worst clipped samples in 1.4 s: %d)\n", styles[st], get(in, "info_name"),
               get(in, "s1_name"), get(in, "s2_name"), get(in, "s3_name"), get(in, "s4_name"), worst_clip);
        if (st == 2) CHECK(dirt_ok == n, "DIRT always has a drive or amp (%d/%d)", dirt_ok, n);
    }
    /* locks */
    seti(in, "style", 0);
    set(in, "s1_lock", "1");
    char keep[64]; snprintf(keep, sizeof keep, "%s|%s|%s", get(in, "s1_fx"), get(in, "s1_p1"), get(in, "s1_p2"));
    for (int k = 0; k < 10; k++) { set(in, "randomize", "1"); set(in, "morph", "1"); }
    char now[64]; snprintf(now, sizeof now, "%s|%s|%s", get(in, "s1_fx"), get(in, "s1_p1"), get(in, "s1_p2"));
    CHECK(!strcmp(keep, now), "locked pedal 1 untouched: %s vs %s", keep, now);
    set(in, "s1_lock", "0");

    /* morph + undo */
    char before[4096], after[4096], undone[4096];
    seti(in, "morph_amt", 60);
    E->get_param(in, "state", before, sizeof before);
    set(in, "morph", "1");
    E->get_param(in, "state", after, sizeof after);
    CHECK(strcmp(before, after), "morph changes something");
    printf("morph: %s\n", get(in, "status"));
    set(in, "undo", "1");
    E->get_param(in, "state", undone, sizeof undone);
    CHECK(!strcmp(before, undone), "undo restores the exact state\n  %.200s\n  %.200s", before, undone);
    for (int k = 0; k < 20; k++) set(in, "undo", "1");
    printf("after many undos: %s | %s\n", get(in, "status"), get(in, "info_name"));

    /* state round trip */
    set(in, "randomize", "1");
    char st1[4096], st2[4096];
    E->get_param(in, "state", st1, sizeof st1);
    void *b = E->create(argv[1]);
    set(b, "state", st1);
    wait_status(b, "IR(s)");
    E->get_param(b, "state", st2, sizeof st2);
    CHECK(!strcmp(st1, st2), "state round trip\n  %s\n  %s", st1, st2);
    /* an old 6-slot v1 state with a NAM slot */
    set(b, "state", "SC1|m=100|pd=1|pt=23|cur=1|pg=1|tp=0|pn=NAM + Cab|s=40400002,1,8,100,0,0,0,0,0,0,0;80710,1,50,25,0,50,50,50,0,0,0;180710,1,0,100,50,50,50,0,0,0,0;400012,1,8,8,25,4,100,0,0,0,0;0,0,0,0,0,0,0,0,0,0,0;0,0,0,0,0,0,0,0,0,0,0;");
    printf("old state: %s > %s > %s > %s\n", get(b, "s1_name"), get(b, "s2_name"), get(b, "s3_name"), get(b, "s4_name"));
    /* 4.0: positions keep -- the NAM slot comes back empty, the rest stay where they were */
    CHECK(!strcmp(get(b, "s2_name"), "EMPTY") && !strcmp(get(b, "s3_name"), "CabIR") && !strcmp(get(b, "s4_name"), "Room"), "v1 state: NAM dropped, positions kept");

    /* save + rescan + load the saved patch */
    int before_n = 0; for (int i = 0; i < 768; i++) { char k[16]; snprintf(k, sizeof k, "patch:%d", i); if (!strstr(get(b, k), "---")) before_n = i + 1; }
    set(b, "randomize", "1");
    char saved_name[32]; snprintf(saved_name, sizeof saved_name, "%s", get(b, "info_name"));
    set(b, "save", "1");
    wait_status(b, "Saved");
    printf("save: %s\n", get(b, "status"));
    int after_n = 0, found = -1;
    for (int k = 0; k < 50 && after_n <= before_n; k++) { usleep(20000); after_n = 0; for (int i = 0; i < 768; i++) { char kk[16]; snprintf(kk, sizeof kk, "patch:%d", i); char *t = get(b, kk); if (!strstr(t, "---")) after_n = i + 1; if (strstr(t, saved_name)) found = i; } }
    CHECK(after_n == before_n + 1 && found >= 0, "saved patch appears in the library (%d -> %d, at %d)", before_n, after_n, found);
    if (found >= 0) { seti(b, "patch", found); printf("loaded saved: %s | %s\n", get(b, "info_src"), get(b, "info_fx1")); CHECK(strstr(get(b, "info_src"), "FILE"), "source is the file"); }
    E->destroy(b);
    E->destroy(in);
    printf("\n%d checks, %d failed\n", checks, fails);
    return fails;
}
