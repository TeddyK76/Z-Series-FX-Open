/* patch.h -- the pedal's 146-byte patch format (as read and written by the Patch Editor) and patch files. */
#pragma once
#include <stdint.h>

#define PATCH_BYTES 146
#define ZP_SLOTS 8      /* 4.0: a chain holds up to eight effects (a .syx patch dump holds six) */
typedef struct {
    char name[11];
    uint32_t id[ZP_SLOTS];     /* the effect id per slot (0 = empty) */
    int on[ZP_SLOTS];
    int v[ZP_SLOTS][9];        /* knob values, pedal units */
} zpatch_t;

int patch_decode(const uint8_t *d, int len, zpatch_t *p);   /* 1 on success */
void patch_encode(const zpatch_t *p, uint8_t out[PATCH_BYTES]);
/* read every patch in a file: .syx (one or more 146-byte dumps), Patch Editor library .json
 * ({"folders":[{"name","patches":[{"name","raw": base64}]}]}) or a hex text dump (.txt/.hex).
 * Calls add() for each; returns how many were found. */
int patch_read_file(const char *path, void (*add)(void *ctx, const zpatch_t *p), void *ctx);
int patch_write_syx(const char *path, const zpatch_t *p);
/* 4.0: a user chain file (.zch, text): "ZCH1", "name=<name>", then one "fx=<id hex>,<on>,<v0>..<v8>" line per slot
 * (empty slots too, so positions keep) */
int patch_write_zch(const char *path, const zpatch_t *p, int nslots);
