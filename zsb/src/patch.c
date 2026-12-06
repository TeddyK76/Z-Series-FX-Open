/* patch.c -- see patch.h. The bit map (PBITS) is the Patch Editor's, generated into fx_table.h. */
#include "patch.h"
#include "fx_table.h"
#include "json.h"
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const uint8_t EMPTY146[PATCH_BYTES] = {
    0xf0, 0x52, 0x00, 0x61, 0x28, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0x01, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0x01, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0x40, 0x05, 0x0f, 0x45, 0x00, 0x6d, 0x70, 0x74, 0x79, 0x20, 0x20,
    0x20, 0x00, 0x20, 0x20, 0x00, 0xf7};

static uint32_t get_field(const uint8_t *d, int slot, int k) {
    uint32_t v = 0;
    for (const pbit_t *b = &PBITS[PBIT_AT[slot * 11 + k]]; b->byte >= 0; b++) {
        if (b->shift == 999 || b->byte >= PATCH_BYTES) continue;
        uint32_t x = d[b->byte] & b->mask;
        v |= b->shift >= 0 ? (x << b->shift) : (x >> -b->shift);
    }
    return v;
}
static void set_field(uint8_t *d, int slot, int k, uint32_t val) {
    for (const pbit_t *b = &PBITS[PBIT_AT[slot * 11 + k]]; b->byte >= 0; b++) {
        if (b->byte >= PATCH_BYTES) continue;
        if (b->shift == 999) { d[b->byte] = (uint8_t)((d[b->byte] & ~b->mask) | (val ? b->mask : 0)); continue; }
        uint32_t x = b->shift >= 0 ? (val >> b->shift) : (val << -b->shift);
        d[b->byte] = (uint8_t)((d[b->byte] & ~b->mask) | (x & b->mask));
    }
}

/* 3.6: effects whose id has bits the pedal's effect-id field can't hold (mask 0x407E071F: the bass effects) are written as
 * an own-model-style id, 0x407E0000 + code 200.., and read back. Append-only: a code, once given, keeps its effect. */
#define ID_FIELD_MASK 0x407E071Fu
static const uint32_t EXT_IDS[] = {0x4040002cu, 0x00200028u, 0x40200028u, 0x00200128u, 0x00600128u, 0x40000128u, 0x0060002cu,
                                   0x00600028u, 0x00400028u, 0x4020002cu, 0x0020002cu, 0x0040002cu, 0x4000002cu, 0x00400128u};
#define N_EXT (int)(sizeof EXT_IDS / sizeof EXT_IDS[0])
static uint32_t code_id(uint32_t k) { return 0x407E0000u | (k & 0x1Fu) | ((k >> 5) << 8); }
static uint32_t id_to_field(uint32_t id) {
    if (!(id & ~ID_FIELD_MASK)) return id;
    for (int i = 0; i < N_EXT; i++) if (EXT_IDS[i] == id) return code_id(200u + (uint32_t)i);
    return id;   /* (unknown: written as is, as before) */
}
static uint32_t field_to_id(uint32_t v) {
    if ((v & 0xFFFF0000u) != 0x407E0000u) return v;
    uint32_t k = (v & 0x1Fu) | (((v >> 8) & 7u) << 5);
    return k >= 200 && k < 200u + (uint32_t)N_EXT ? EXT_IDS[k - 200] : v;
}

int patch_decode(const uint8_t *d, int len, zpatch_t *p) {
    if (len < PATCH_BYTES || d[0] != 0xF0 || d[1] != 0x52) return 0;
    memset(p, 0, sizeof *p);
    for (int i = 0; i < 10; i++) {
        uint8_t c = d[PATCH_NAME_IDX[i]];
        p->name[i] = (c >= 0x20 && c <= 0x7e) ? (char)c : ' ';
    }
    for (int i = 9; i >= 0 && p->name[i] == ' '; i--) p->name[i] = 0;
    for (int s = 0; s < 6; s++) {
        p->on[s] = (int)get_field(d, s, 0);
        p->id[s] = field_to_id(get_field(d, s, 1));
        for (int k = 0; k < 9; k++) p->v[s][k] = (int)get_field(d, s, 2 + k);
    }
    return 1;
}

void patch_encode(const zpatch_t *p, uint8_t d[PATCH_BYTES]) {
    memcpy(d, EMPTY146, PATCH_BYTES);
    char nm[11];
    snprintf(nm, sizeof nm, "%-10s", p->name);
    for (int i = 0; i < 10; i++) d[PATCH_NAME_IDX[i]] = (uint8_t)(nm[i] & 0x7f);
    int hi = -1;
    for (int s = 0; s < 6; s++) {
        set_field(d, s, 0, p->on[s] ? 1 : 0);
        set_field(d, s, 1, id_to_field(p->id[s]));
        for (int k = 0; k < 9; k++) set_field(d, s, 2 + k, (uint32_t)(p->v[s][k] < 0 ? 0 : p->v[s][k]));
        if (p->id[s]) hi = s;
    }
    int maxfx = hi + 1 < 1 ? 1 : hi + 1;
    d[130] = (uint8_t)((d[130] & ~0x1c) | (maxfx << 2));
    /* current effect = slot 1 (stored as 6 - cur over three scattered bits) */
    int c = 6;
    d[129] = (uint8_t)((d[129] & ~0x40) | ((c & 1) << 6));
    d[125] = (uint8_t)((d[125] & ~0x8) | ((c & 2) << 2));
    d[130] = (uint8_t)((d[130] & ~1) | ((c & 4) >> 2));
    for (int i = 0; i < PATCH_BYTES - 1; i++) if (i > 0) d[i] &= 0x7f;
    d[0] = 0xF0; d[PATCH_BYTES - 1] = 0xF7;
}

static int b64v(int c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+' || c == '-') return 62;
    if (c == '/' || c == '_') return 63;
    return -1;
}
static int b64dec(const char *s, uint8_t *out, int max) {
    int n = 0, bits = 0;
    uint32_t acc = 0;
    for (; *s && n < max; s++) {
        int v = b64v((unsigned char)*s);
        if (v < 0) continue;
        acc = ((acc << 6) | (uint32_t)v) & 0xffffffu; bits += 6;
        if (bits >= 8) { bits -= 8; out[n++] = (uint8_t)((acc >> bits) & 0xff); }
    }
    return n;
}

static int scan_sysex(const uint8_t *b, size_t len, void (*add)(void *, const zpatch_t *), void *ctx) {
    int found = 0;
    for (size_t i = 0; i < len; i++) {
        if (b[i] != 0xF0) continue;
        size_t j = i + 1;
        while (j < len && b[j] != 0xF7 && j - i < 400) j++;
        if (j < len && b[j] == 0xF7 && j - i + 1 == PATCH_BYTES) {
            zpatch_t p;
            if (patch_decode(b + i, PATCH_BYTES, &p)) { add(ctx, &p); found++; }
        }
        i = j;
    }
    return found;
}

static const char *ext_of(const char *path) { const char *e = strrchr(path, '.'); return e ? e : ""; }

int patch_read_file(const char *path, void (*add)(void *, const zpatch_t *), void *ctx) {
    size_t len;
    char *b = read_file(path, &len, 8u << 20);
    if (!b) return 0;
    int found = 0;
    const char *e = ext_of(path);
    if (!strcasecmp(e, ".zch")) {   /* 4.0: a user chain */
        zpatch_t p; memset(&p, 0, sizeof p);
        int slot = 0, ok = !strncmp(b, "ZCH1", 4);
        for (char *ln = b; ok && ln && *ln; ) {
            char *nl = strchr(ln, '\n'); if (nl) *nl = 0;
            if (!strncmp(ln, "name=", 5)) { snprintf(p.name, sizeof p.name, "%s", ln + 5); char *r = strchr(p.name, '\r'); if (r) *r = 0; }
            else if (!strncmp(ln, "fx=", 3) && slot < ZP_SLOTS) {
                unsigned id = 0; int x[9] = {0}, on = 0;
                sscanf(ln + 3, "%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", &id, &on, &x[0], &x[1], &x[2], &x[3], &x[4], &x[5], &x[6], &x[7], &x[8]);
                p.id[slot] = id; p.on[slot] = on; memcpy(p.v[slot], x, sizeof x); slot++;
            }
            ln = nl ? nl + 1 : NULL;
        }
        if (ok) { add(ctx, &p); found = 1; }
    } else if (!strcasecmp(e, ".syx")) {
        found = scan_sysex((const uint8_t *)b, len, add, ctx);
    } else if (!strcasecmp(e, ".json")) {
        jv_t *root = json_parse(b, len);
        const jv_t *folders = json_get(root, "folders");
        for (int f = 0; folders && f < folders->count; f++) {
            const jv_t *ps = json_get(json_at(folders, f), "patches");
            for (int k = 0; ps && k < ps->count; k++) {
                const char *raw = json_str(json_get(json_at(ps, k), "raw"), NULL);
                uint8_t d[PATCH_BYTES + 8];
                if (raw && b64dec(raw, d, sizeof d) >= PATCH_BYTES) {
                    zpatch_t p;
                    if (patch_decode(d, PATCH_BYTES, &p)) {
                        const char *nm = json_str(json_get(json_at(ps, k), "name"), NULL);
                        if (nm && *nm) snprintf(p.name, sizeof p.name, "%s", nm);
                        add(ctx, &p); found++;
                    }
                }
            }
        }
        json_free(root);
    } else {
        /* hex text: every pair of hex digits is a byte */
        uint8_t *d = malloc(len / 2 + 1);
        size_t n = 0;
        int hiv = -1;
        for (size_t i = 0; d && i < len; i++) {
            int c = tolower((unsigned char)b[i]), v = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
            if (c == 'x' && hiv == 0) { hiv = -1; continue; }   /* 0x prefixes */
            if (v < 0) { hiv = -1; continue; }
            if (hiv < 0) hiv = v; else { d[n++] = (uint8_t)(hiv * 16 + v); hiv = -1; }
        }
        if (d) found = scan_sysex(d, n, add, ctx);
        free(d);
    }
    free(b);
    return found;
}

int patch_write_syx(const char *path, const zpatch_t *p) {
    uint8_t d[PATCH_BYTES];
    patch_encode(p, d);
    FILE *f = fopen(path, "wb");
    if (!f) return 0;
    int ok = fwrite(d, 1, PATCH_BYTES, f) == PATCH_BYTES;
    return fclose(f) == 0 && ok;
}

int patch_write_zch(const char *path, const zpatch_t *p, int nslots) {
    FILE *f = fopen(path, "w");
    if (!f) return 0;
    fprintf(f, "ZCH1\nname=%s\n", p->name);
    for (int s = 0; s < nslots && s < ZP_SLOTS; s++)
        fprintf(f, "fx=%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", (unsigned)p->id[s], p->on[s], p->v[s][0], p->v[s][1], p->v[s][2],
                p->v[s][3], p->v[s][4], p->v[s][5], p->v[s][6], p->v[s][7], p->v[s][8]);
    return fclose(f) == 0;
}
