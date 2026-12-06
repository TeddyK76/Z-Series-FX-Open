/* sampler.h -- one playing zone of the bank: cubic (Hermite) interpolation, the zone's sustain loop, a start offset. */
#pragma once
#include "common.h"
#include "rom.h"

struct SPlay {
    const RomBank *bk = 0; const RomZone *z = 0;
    double pos = 0; bool on = false;
    void start(const RomBank *b, int set, int note, float startk) {
        bk = b; z = rom_zone(b, set, note); on = z != 0; pos = 0;
        if (!z) return;
        uint32_t span = z->loop ? z->ls : z->len / 2;
        pos = (double)span * 0.4 * clampf(startk, 0, 1);
    }
    void stop() { on = false; }
    /* pitch: the note played, semitones (fractional) */
    void render(float *out, int n, float pitch) {
        if (!on) { memset(out, 0, sizeof(float) * n); return; }
        const int16_t *d = bk->data + z->off;
        double inc = exp2((pitch - z->root) / 12.0) * (double)z->rate / SR;
        float g = z->gain * (1.0f / 32768.0f);
        double end = z->loop ? (double)z->le : (double)(z->len - 2);
        for (int j = 0; j < n; j++) {
            if (pos >= end) {
                if (z->loop) { pos -= (double)(z->le - z->ls); if (pos < z->ls) pos = z->ls; }
                else { on = false; for (; j < n; j++) out[j] = 0; return; }
            }
            int ip = (int)pos; float fr = (float)(pos - ip);
            int i0 = ip > 0 ? ip - 1 : 0, i2 = ip + 1, i3 = ip + 2;
            if (z->loop) { if (i2 >= (int)z->le) i2 -= z->le - z->ls; if (i3 >= (int)z->le) i3 -= z->le - z->ls; }
            float y0 = d[i0], y1 = d[ip], y2 = d[i2], y3 = d[i3];
            float c1 = 0.5f * (y2 - y0), c2 = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3, c3 = 0.5f * (y3 - y0) + 1.5f * (y1 - y2);
            out[j] = (((c3 * fr + c2) * fr + c1) * fr + y1) * g;
            pos += inc;
        }
    }
};
