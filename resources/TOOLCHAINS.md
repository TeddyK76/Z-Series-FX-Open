# Build tools

These were used for the 2026-11-28 builds. They aren't stored in this repository: they're large, and they're
GCC/glibc binaries under the GPL/LGPL, which come with their own source-offer terms. Get them from their publishers.

| What | Version used | Where it comes from | Point the build at it with |
|---|---|---|---|
| armv7 cross GCC (`armv7-neon-linux-gnueabihf`, glibc ≤ 2.31) | GCC 12, crosstool-NG, from [tttapa/docker-arm-cross-toolchain](https://github.com/tttapa/docker-arm-cross-toolchain) (its Releases page: the `x-tools-armv7-neon-linux-gnueabihf` tarball) | unpack to e.g. `/opt/xt` | `XTOOLS=/opt/xt/x-tools/armv7-neon-linux-gnueabihf` |
| AArch64 glibc 2.28 sysroot (for the arm64 build with clang) | the `linux-aarch64` folder of [ClickHouse/sysroot](https://github.com/ClickHouse/sysroot) | clone it, use that folder | `A64_SYSROOT=/path/to/sysroot/linux-aarch64` |
| clang + lld | 18 (Ubuntu 24.04 packages) | `apt install clang lld` | (on PATH) |
| native GCC | 13 (Ubuntu 24.04) | `apt install build-essential` | (on PATH), for the tests and the SDK host simulator |
| inMusic MPC Plugin Builder SDK | as of 2026-11 | copied in `third_party/mpc-plugin-builder-sdk/` (MIT), upstream [inmusic-software/mpc-plugin-builder-sdk](https://github.com/inmusic-software/mpc-plugin-builder-sdk) | `MPC_SDK=$PWD/third_party/mpc-plugin-builder-sdk` |
| VST 2.4 wrapper and skin tools | as of 2026-11 | `mpc-vst-plugins/` (MIT) | `MPC_VST=$PWD/mpc-vst-plugins` |
| Python 3 packages | see `requirements.txt` | `pip install -r resources/requirements.txt` | then `python3 -m playwright install chromium` |
| Fonts | see `fonts/README.md` | `resources/fonts/` | `sudo resources/install_fonts.sh` |

The MPC builds have to link against glibc 2.31 or older on armv7, and 2.28 on arm64, so that they run on MPC OS
3.10+. `build.sh` prints the highest glibc symbol each library uses.
