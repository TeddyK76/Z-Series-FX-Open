# Vendored code in Z-Synth (src/synth/vendor)

Committed copies, not fetched at build time. Each keeps its own licence file.

| Folder | Upstream | Commit | Licence | Used by |
|---|---|---|---|---|
| `plaits/` | github.com/pichenettes/eurorack (`plaits/dsp`, `resources.*`, `user_data.h`) | f4cfa7697095a28d292bff758beb51deb49b5a86 | MIT | HYBRID |
| `stmlib/` | github.com/pichenettes/stmlib (`stmlib.h`, `dsp/`, `utils/`) | d18def816c51d1da0c108236928b2bbd25c17481 | MIT | HYBRID |
| `open303/` | github.com/RobinSchmidt/Open303 (`Source/DSPCode`) | 313bf0d9ade7c1dcb6b3a74f5ea1780a29d70074 | MIT | ACID |
| `msfa/` | github.com/google/music-synthesizer-for-android (`app/src/main/jni` core) | f67d41d313b7dc85f6fb99e79e515cc9d208cfff | Apache-2.0 | FM |

The sample ROM's orchestral sets come from github.com/sgossner/VSCO-2-CE (commit 440300901dfe9275fd84e0b7763af1f8443ae62e, CC0);
`tools/synth/build_rom.py` builds the bank from a checkout (not committed: synth/data is generated).

## Local changes (all marked "Z-Synth" in the source)

- plaits/dsp/dsp.h: `kSampleRate` and `kCorrectedSampleRate` 44100 (MPC's rate), `kBlockSize` 16 (8 per 128-frame block).
- plaits/resources.cc: the three DX7 sysex banks (Yamaha factory voices) replaced by an empty table; Z-Synth never selects
  the six-op models (2-4).
- plaits/user_data.h: `<cstdio>` for the TEST mocks (the whole Plaits build uses -DTEST: no flash, plain C maths).
- plaits/dsp/speech/lpc_speech_synth.h: the non-interpolating PlayFrame no longer reads one frame past the table (found by ASan).
- open303/rosic_Open303.h: `<climits>`; rosic_FunctionTemplates.h: `<cstring>` (newer compilers).
- open303/rosic_MipMappedWaveTable.h: `prototypeTable` sized `tableLength+4`, as `initPrototypeTable()` writes (upstream overrun, ASan).
- msfa/dx7note.{h,cc}: `pitch_offset` (glide, bend and vibrato from Z-Synth), a null `Controllers` allowed, no iostream.
- msfa/synth.h: the NEON assembly kernels only with -DZSYNTH_MSFA_NEON (the plain C kernels by default).
- msfa/aligned_buf.h: `<cstddef>`. MSFA is compiled with -fwrapv (its phase accumulators wrap by design).
