/* rom.cc -- see rom.h. File: "ZROM1\0\0\0", u32 nsets, u32 nsamples; per set: char name[24], u32 nzones, then the zones
 * (u8 root, lo, hi, loop; u32 rate, off, len, ls, le; f32 gain); then nsamples int16 (little-endian). */
#include "rom.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static RomBank BANK = {0, 0, 0, 0, 0};
static pthread_mutex_t M = PTHREAD_MUTEX_INITIALIZER;
static int started = 0;
static char path[1024];

static void *loader(void *) {
    nice(10);
    FILE *f = fopen(path, "rb");
    RomBank b = {0, 0, 0, 0, 0};
    char magic[8]; uint32_t ns = 0, nsamp = 0;
    if (!f || fread(magic, 1, 8, f) != 8 || memcmp(magic, "ZROM1", 5) || fread(&ns, 4, 1, f) != 1 || fread(&nsamp, 4, 1, f) != 1 || ns > 4096) {
        if (f) fclose(f);
        __atomic_store_n(&BANK.ready, -1, __ATOMIC_RELEASE);
        return 0;
    }
    b.nsets = (int)ns; b.nsamples = nsamp;
    b.sets = (RomSet *)calloc(ns, sizeof(RomSet));
    bool ok = true;
    for (uint32_t i = 0; i < ns && ok; i++) {
        RomSet &s = b.sets[i];
        ok = fread(s.name, 1, 24, f) == 24 && fread(&s.nz, 4, 1, f) == 1 && s.nz < 256;
        if (!ok) break;
        s.name[23] = 0;
        s.z = (RomZone *)calloc(s.nz ? s.nz : 1, sizeof(RomZone));
        for (uint32_t z = 0; z < s.nz && ok; z++) {
            uint8_t h[4]; uint32_t u[5]; float g;
            ok = fread(h, 1, 4, f) == 4 && fread(u, 4, 5, f) == 5 && fread(&g, 4, 1, f) == 1;
            RomZone &zz = s.z[z];
            zz.root = h[0]; zz.lo = h[1]; zz.hi = h[2]; zz.loop = h[3];
            zz.rate = u[0]; zz.off = u[1]; zz.len = u[2]; zz.ls = u[3]; zz.le = u[4]; zz.gain = g;
            if (zz.off + zz.len > nsamp || zz.len < 4) ok = false;
            if (zz.loop && (zz.le > zz.len || zz.ls + 4 > zz.le)) zz.loop = 0;
        }
    }
    if (ok) {
        b.data = (int16_t *)malloc((size_t)nsamp * 2 + 64);
        ok = b.data && fread(b.data, 2, nsamp, f) == nsamp;
        if (ok) memset(b.data + nsamp, 0, 64);
    }
    fclose(f);
    if (!ok) { __atomic_store_n(&BANK.ready, -1, __ATOMIC_RELEASE); return 0; }   /* (the partial bank leaks once, on a broken file) */
    BANK.nsets = b.nsets; BANK.sets = b.sets; BANK.data = b.data; BANK.nsamples = b.nsamples;
    __atomic_store_n(&BANK.ready, 1, __ATOMIC_RELEASE);
    return 0;
}

const RomBank *rom_bank(const char *dir) {
    pthread_mutex_lock(&M);
    if (!started) {
        started = 1;
        snprintf(path, sizeof path, "%s/ROM/zrom.bin", dir ? dir : ".");
        pthread_t t; pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
        if (pthread_create(&t, &a, loader, 0) != 0) BANK.ready = -1;
        pthread_attr_destroy(&a);
    }
    pthread_mutex_unlock(&M);
    return &BANK;
}

const RomZone *rom_zone(const RomBank *b, int set, int note) {
    if (__atomic_load_n(&b->ready, __ATOMIC_ACQUIRE) != 1 || set < 0 || set >= b->nsets) return 0;
    const RomSet &s = b->sets[set];
    const RomZone *best = 0; int bd = 999;
    for (uint32_t i = 0; i < s.nz; i++) {
        const RomZone &z = s.z[i];
        if (note >= z.lo && note <= z.hi) return &z;
        int d = abs(note - z.root); if (d < bd) { bd = d; best = &z; }
    }
    return best;
}
