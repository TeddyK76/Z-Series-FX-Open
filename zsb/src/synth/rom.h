/* rom.h -- the sample bank the ROM, GRAIN and HYBRID engines share: ZSynthData/ROM/zrom.bin, read once per process on a
 * worker thread (never on the audio thread), then read-only. Built by tools/synth/build_rom.py. */
#pragma once
#include <stdint.h>

struct RomZone {
    uint8_t root, lo, hi, loop;     /* root note, key range, 1 = sustain loop */
    uint32_t rate;                  /* sample rate of the zone */
    uint32_t off, len, ls, le;      /* in samples, into the data */
    float gain;
};
struct RomSet { char name[24]; uint32_t nz; RomZone *z; };
struct RomBank { int ready; int nsets; RomSet *sets; int16_t *data; uint32_t nsamples; };

/* starts the load (once per process); returns the bank, whose ready flag turns 1 when it is usable (or -1: missing) */
const RomBank *rom_bank(const char *data_dir);
const RomZone *rom_zone(const RomBank *b, int set, int note);
