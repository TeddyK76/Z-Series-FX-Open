/* ir.h -- speaker-cabinet impulse responses: WAV loading and uniformly partitioned FFT convolution
 * (block 128 = MPC's period, so no latency on MPC). An IR owns one convolution state per chain slot. */
#pragma once
#define IR_SLOTS 1   /* 4.0 rebuild: every pedal loads its own kernel, so one convolution state each */
#define IR_MAX_TAPS 4096   /* 93 ms at 44.1 kHz: plenty for a cab */

typedef struct ir_kernel ir_kernel_t;
ir_kernel_t *ir_load(const char *path, char *err, int errlen);
/* 4.0: one channel of a (stereo) reverb impulse response, cut to max_taps, scaled by energy (not peak);
 * info (may be NULL) gets [0] the RT60 in seconds, [1] the level of the cut-off tail (rms), [2] brightness 0..1 */
ir_kernel_t *ir_load_rev(const char *path, int channel, int max_taps, float *info, char *err, int errlen);
void ir_free(ir_kernel_t *k);
const char *ir_name(const ir_kernel_t *k);
int ir_taps(const ir_kernel_t *k);
void ir_reset(ir_kernel_t *k, int slot);
void ir_process(ir_kernel_t *k, int slot, const float *in, float *out, int n);   /* mono */
/* 4.0: one mono input through two kernels (a stereo IR's channels) sharing one input transform and delay line (the
 * left kernel's); kernels of different lengths fall back to two ir_process calls */
void ir_process2(ir_kernel_t *kl, ir_kernel_t *kr, const float *in, float *outl, float *outr, int n);
