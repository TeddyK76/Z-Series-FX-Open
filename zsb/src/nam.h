/* nam.h -- Neural Amp Modeler inference for .nam captures.
 * Supported: WaveNet (the standard NAM layer-array format: nano / feather / lite / standard),
 * the A2 single-stack WaveNet (incl. the Lite submodel of a SlimmableContainer, as the Patch Editor's
 * NAM loader uses), and LSTM. A model owns one runtime state per chain slot, allocated at load time,
 * so nothing is allocated on the audio thread. */
#pragma once
#define NAM_SLOTS 1   /* 4.0 beta 5: every pedal loads its own model */

typedef struct nam_model nam_model_t;

nam_model_t *nam_load(const char *path, char *err, int errlen);
void nam_free(nam_model_t *m);
const char *nam_name(const nam_model_t *m);
const char *nam_kind(const nam_model_t *m);     /* "WaveNet", "A2", "LSTM" */
int nam_macs(const nam_model_t *m);             /* multiply-adds per sample, a cost hint */
void nam_reset(nam_model_t *m, int slot);
/* mono, in place is fine */
void nam_process(nam_model_t *m, int slot, const float *in, float *out, int n);
