# Z-Series FX (open edition)

Source for two audio-effect plugins for Akai MPC standalone hardware (MPC OS 3.10.1 or later), and their releases for the
[Open MPC - Plugin Catalog](https://open-mpc.github.io/):

| Plugin | What it is | Release tags |
|---|---|---|
| **Z-Rack** | A four-unit effects rack: 454 effects (125 of them boutique-style pedals), amps, NAM amp models, cab IRs, reverbs, and 324 factory chains for guitar, bass, drums, samples, vocals and recording. | `z-rack-v*` |
| **Z-FX-Nano** | One effect per instance, picked from the same 453 effects by name in MPC's preset list. | `z-fx-nano-v*` |

Both run on the MPC Sample too, as Knob FX (3 knobs, 3 more with SHIFT).

## Install
1. MPC OS 3.10.1 or later.
2. Preferences → Enhancements (Beta) → turn on **Enable Enhancements** and **External Plugin Support**.
3. From a release, unzip `<Name>-<version>-mpc-sdk.zip` and copy its `RB - VST - <Name>` folder into **VST2 Plugins** at the
   root of a drive. (The catalog's Plugin Manager and installers use the `-mpc-armv7` / `-mpc-aarch64` zips.)

## This edition
The cab IR library holds this project's own 33 cab voicings (`zsb/data/cab_ir_open`); the factory chains use them. Add any
`.wav` cab IR to the plugin's `IR` folder and press RESCAN to use your own. The effect descriptions name the pedals and amps
the models are styled after; no maker's logos or artwork are used.

## Building
Linux, Python 3 with Pillow and NumPy, Playwright with Chromium, the fonts in `resources/` (`resources/install_fonts.sh`),
an armv7 hard-float cross compiler, clang with an AArch64 glibc sysroot, and the MPC Plugin Builder SDK
(`third_party/mpc-plugin-builder-sdk`). See `resources/TOOLCHAINS.md`.

```sh
export MPC_VST=$PWD/mpc-vst-plugins MPC_SDK=$PWD/third_party/mpc-plugin-builder-sdk ZS_KIT=z-purple
cd zsb
./build.sh && ./build_zfx.sh && ./build_nano.sh
```
`zsb/README.md`-style details (packages, tests, level matching) are in the tool docstrings: `tools/sdk_build.py`,
`tools/level_presets.py`, `tests/run_all.sh`.

## Licence
GPL-3.0-or-later (`LICENSE`), the licence of the bundled NAM amp models (`zsb/data/NAM/CREDITS.txt`). Parts carry their own
compatible licences: `mpc-vst-plugins/` and `third_party/mpc-plugin-builder-sdk/` are MIT, the effect list metadata in
`zsb/data/ref/` comes from the MIT-licensed ZoomMultistompZDL project, and the fonts are SIL OFL.
