/* irtest.c -- convolve raw float32 mono with a WAV IR: irtest ir.wav in.f32 out.f32 [block] */
#include "ir.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    char err[128];
    ir_kernel_t *k = ir_load(argv[1], err, sizeof err);
    if (!k) { fprintf(stderr, "load failed: %s\n", err); return 1; }
    int blk = argc > 4 ? atoi(argv[4]) : 128;
    fprintf(stderr, "%s taps %d\n", ir_name(k), ir_taps(k));
    FILE *fi = fopen(argv[2], "rb"), *fo = fopen(argv[3], "wb");
    float x[512], y[512]; size_t n;
    while ((n = fread(x, 4, blk, fi)) > 0) { ir_process(k, 0, x, y, (int)n); fwrite(y, 4, n, fo); }
    fclose(fi); fclose(fo); ir_free(k);
    return 0;
}
