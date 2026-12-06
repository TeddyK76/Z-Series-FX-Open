/* patchtest.c -- every factory patch: encode to the pedal's 146 bytes, write .syx, decode back, compare. */
#include "patch.h"
#include "factory.h"
#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
    int bad = 0;
    FILE *all = fopen(argc > 1 ? argv[1] : "/dev/null", "wb");
    int skipped = 0;
    for (int i = 0; i < N_FACTORY; i++) {
        if (FACTORY[i].n > 6) { skipped++; continue; }   /* 4.0: the pedal's .syx holds six; eight-pedal chains save as .zch */
        zpatch_t p, q; memset(&p, 0, sizeof p);
        snprintf(p.name, sizeof p.name, "%s", FACTORY[i].name);
        for (int s = 0; s < FACTORY[i].n; s++) { p.id[s] = FACTORY[i].fx[s].id; p.on[s] = 1; memcpy(p.v[s], FACTORY[i].fx[s].v, sizeof p.v[s]); }
        uint8_t d[PATCH_BYTES];
        patch_encode(&p, d);
        fwrite(d, 1, PATCH_BYTES, all);
        if (!patch_decode(d, PATCH_BYTES, &q)) { printf("decode failed %d\n", i); bad++; continue; }
        if (strcmp(p.name, q.name) || memcmp(p.id, q.id, sizeof p.id) || memcmp(p.on, q.on, sizeof p.on) || memcmp(p.v, q.v, sizeof p.v)) {
            printf("MISMATCH %s\n", p.name); bad++;
            for (int s = 0; s < 6; s++) printf("  slot %d id %08x/%08x on %d/%d v0 %d/%d v5 %d/%d\n", s, p.id[s], q.id[s], p.on[s], q.on[s], p.v[s][0], q.v[s][0], p.v[s][5], q.v[s][5]);
        }
    }
    fclose(all);
    printf("%d of %d factory patches round-trip (%d longer than a .syx holds)%s\n", N_FACTORY - bad - skipped, N_FACTORY - skipped, skipped, bad ? " -- FAILED" : "");
    return bad != 0;
}
