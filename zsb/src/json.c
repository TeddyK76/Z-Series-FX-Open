/* json.c -- see json.h. Iterative-enough recursive descent with a depth limit; no allocation per number. */
#include "json.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { const char *p, *e; int depth; } jp_t;

static void ws(jp_t *j) { while (j->p < j->e && (*j->p == ' ' || *j->p == '\n' || *j->p == '\r' || *j->p == '\t')) j->p++; }

static jv_t *newv(int type) {
    jv_t *v = calloc(1, sizeof *v);
    if (v) v->type = type;
    return v;
}

static char *pstr(jp_t *j) {
    /* at the opening quote */
    j->p++;
    const char *s = j->p;
    size_t n = 0;
    while (j->p < j->e && *j->p != '"') { if (*j->p == '\\') j->p++; j->p++; n++; }
    if (j->p >= j->e) return NULL;
    char *o = malloc(n + 1), *w = o;
    if (!o) return NULL;
    for (const char *r = s; r < j->p; r++) {
        if (*r == '\\' && r + 1 < j->p) {
            r++;
            switch (*r) {
            case 'n': *w++ = '\n'; break;
            case 't': *w++ = '\t'; break;
            case 'r': *w++ = '\r'; break;
            case 'b': *w++ = '\b'; break;
            case 'f': *w++ = '\f'; break;
            case 'u': /* keep ASCII only; others become '?' */
                if (r + 4 < j->p) {
                    unsigned c = 0;
                    for (int k = 1; k <= 4; k++) { char h = r[k]; c = c * 16 + (h >= '0' && h <= '9' ? h - '0' : h >= 'a' && h <= 'f' ? h - 'a' + 10 : h >= 'A' && h <= 'F' ? h - 'A' + 10 : 0); }
                    *w++ = c < 128 ? (char)c : '?';
                    r += 4;
                }
                break;
            default: *w++ = *r;
            }
        } else *w++ = *r;
    }
    *w = 0;
    j->p++;
    return o;
}

static jv_t *pval(jp_t *j);

static jv_t *parr(jp_t *j, int obj) {
    jv_t *v = newv(obj ? J_OBJ : J_ARR), *last = NULL;
    if (!v) return NULL;
    j->p++;
    ws(j);
    if (j->p < j->e && *j->p == (obj ? '}' : ']')) { j->p++; return v; }
    while (j->p < j->e) {
        char *key = NULL;
        if (obj) {
            ws(j);
            if (j->p >= j->e || *j->p != '"') goto bad;
            key = pstr(j);
            if (!key) goto bad;
            ws(j);
            if (j->p >= j->e || *j->p != ':') { free(key); goto bad; }
            j->p++;
        }
        jv_t *c = pval(j);
        if (!c) { free(key); goto bad; }
        c->key = key;
        if (last) last->next = c; else v->child = c;
        last = c;
        v->count++;
        ws(j);
        if (j->p < j->e && *j->p == ',') { j->p++; continue; }
        if (j->p < j->e && *j->p == (obj ? '}' : ']')) { j->p++; return v; }
        goto bad;
    }
bad:
    json_free(v);
    return NULL;
}

static jv_t *pval(jp_t *j) {
    ws(j);
    if (j->p >= j->e || ++j->depth > 64) return NULL;
    jv_t *v = NULL;
    char c = *j->p;
    if (c == '{' || c == '[') v = parr(j, c == '{');
    else if (c == '"') { v = newv(J_STR); if (v && !(v->str = pstr(j))) { free(v); v = NULL; } }
    else if (!strncmp(j->p, "true", 4)) { v = newv(J_BOOL); if (v) v->num = 1; j->p += 4; }
    else if (!strncmp(j->p, "false", 5)) { v = newv(J_BOOL); j->p += 5; }
    else if (!strncmp(j->p, "null", 4)) { v = newv(J_NULL); j->p += 4; }
    else if (!strncmp(j->p, "NaN", 3)) { v = newv(J_NUM); j->p += 3; }
    else {
        char *end;
        double d = strtod(j->p, &end);
        if (end == j->p) return NULL;
        v = newv(J_NUM);
        if (v) v->num = d;
        j->p = end;
    }
    j->depth--;
    return v;
}

jv_t *json_parse(const char *text, size_t len) {
    jp_t j = {text, text + len, 0};
    return pval(&j);
}

void json_free(jv_t *v) {
    while (v) {
        jv_t *n = v->next;
        json_free(v->child);
        free(v->str);
        free(v->key);
        free(v);
        v = n;
    }
}

const jv_t *json_get(const jv_t *o, const char *key) {
    if (!o || o->type != J_OBJ) return NULL;
    for (const jv_t *c = o->child; c; c = c->next) if (c->key && !strcmp(c->key, key)) return c;
    return NULL;
}
const jv_t *json_at(const jv_t *a, int i) {
    if (!a || (a->type != J_ARR && a->type != J_OBJ)) return NULL;
    const jv_t *c = a->child;
    while (c && i-- > 0) c = c->next;
    return c;
}
double json_num(const jv_t *v, double d) { return v && (v->type == J_NUM || v->type == J_BOOL) ? v->num : d; }
const char *json_str(const jv_t *v, const char *d) { return v && v->type == J_STR ? v->str : d; }

char *read_file(const char *path, size_t *len, size_t max_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (n < 0 || (size_t)n > max_len) { fclose(f); return NULL; }
    char *b = malloc((size_t)n + 1);
    if (!b) { fclose(f); return NULL; }
    size_t got = fread(b, 1, (size_t)n, f);
    fclose(f);
    b[got] = 0;
    if (len) *len = got;
    return b;
}
