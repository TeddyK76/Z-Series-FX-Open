/* json.h -- a small JSON reader (objects, arrays, numbers, strings, true/false/null) for .nam and patch files. */
#pragma once
#include <stddef.h>

enum { J_NULL, J_BOOL, J_NUM, J_STR, J_ARR, J_OBJ };
typedef struct jv {
    int type;
    double num;           /* J_NUM, J_BOOL (0/1) */
    char *str;            /* J_STR, and the key when this value is an object member */
    char *key;
    struct jv *child;     /* first element / member */
    struct jv *next;      /* next sibling */
    int count;            /* elements in an array / members in an object */
} jv_t;

jv_t *json_parse(const char *text, size_t len);   /* NULL on a syntax error */
void json_free(jv_t *v);
const jv_t *json_get(const jv_t *obj, const char *key);
const jv_t *json_at(const jv_t *arr, int i);
double json_num(const jv_t *v, double dflt);
const char *json_str(const jv_t *v, const char *dflt);
char *read_file(const char *path, size_t *len, size_t max_len);   /* malloc'd, NUL-terminated; NULL on failure */
