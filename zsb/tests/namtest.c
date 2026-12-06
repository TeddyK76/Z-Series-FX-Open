/* namtest.c -- run a .nam capture over raw float32 mono: namtest model.nam in.f32 out.f32 */
#include "nam.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    char err[128];
    nam_model_t *m = nam_load(argv[1], err, sizeof err);
    if (!m) { fprintf(stderr, "load failed: %s\n", err); return 1; }
    fprintf(stderr, "%s %s macs/sample %d\n", nam_kind(m), nam_name(m), nam_macs(m));
    FILE *fi = fopen(argv[2], "rb"), *fo = fopen(argv[3], "wb");
    float x[100], y[100]; size_t n;
    while ((n = fread(x, 4, 100, fi)) > 0) { nam_process(m, 0, x, y, (int)n); fwrite(y, 4, n, fo); }
    fclose(fi); fclose(fo); nam_free(m);
    return 0;
}
