#!/usr/bin/env python3
"""sdk_build.py -- turn one of our built ports into an inMusic MPC Plugin SDK plugin (MPC OS 3.10.1+, "VST2 Plugins").

    tools/sdk_build.py <port>/vst.json --version 1.2.0 --desc "..." [--category Effect] [--data SRC]

Run the port's own build script first (it generates params.h, the skin and the arm32 .so). This then:
  1. builds the arm64 .so (clang + an AArch64 glibc 2.28 sysroot) and a native .so (for the SDK's host_sim)
  2. writes the SDK project sdk/<Name>/ (plugin.json, README.md) and its build folder
     sdk/<Name>/build/"RB - VST - <Name>"/ : plugin.json, version.xml (uiversion 0.1.0.0),
     VST/<slug>-arm32.so, VST/<slug>-arm64.so, VST/<data subdir> (if any), Plugin Skins/
  3. runs the SDK's host_sim (dump + test) and validate.py, then package.py (sdk/<Name>/dist/<slug>-<ver>-mpc.zip)
The wrapper (mpc-vst-plugins/wrapper/vst2_wrap.c) is our VST 2.4 ABI layer, the same contract as the SDK's
framework/mpc_plugin.h: VSTPluginMain only, parameter 0 harmless, in-place processing, chunk state."""
import argparse, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MV = os.environ.get("MPC_VST", "/root/mpc-vst-plugins")
SDK = os.environ.get("MPC_SDK", "/home/claude/inmusic-software/mpc-plugin-builder-sdk")
XT = "/opt/xt/x-tools/armv7-neon-linux-gnueabihf/bin/armv7-neon-linux-gnueabihf-"
A64 = os.environ.get("A64_SYSROOT", "/tmp/claude-0/chsys/linux-aarch64")
VENDOR = "RB"

def sh(cmd, ok_fail=False, cwd=None):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), cwd=cwd or ROOT, text=True, capture_output=True)
    if r.returncode and not ok_fail:
        sys.stdout.write(r.stdout[-4000:]); sys.stderr.write(r.stderr[-4000:])
        raise SystemExit("failed: %s" % (cmd if isinstance(cmd, str) else " ".join(cmd)))
    return r

def slug(name): return re.sub(r"[^a-z0-9]", "-", name.lower())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vst"); ap.add_argument("--version", required=True); ap.add_argument("--desc", required=True)
    ap.add_argument("--category", default="Effect"); ap.add_argument("--data", default=None, help="folder copied to VST/<MODULE_SUBDIR>")
    ap.add_argument("--readme", default=None)
    ap.add_argument("--root", default=None, help="the project folder the vst.json path is relative to (default: zstomp)")
    ap.add_argument("--names", nargs=2, metavar=("SHELL", "DATA"), help="engine shell (tests/zshell.c) and data dir: lists every "
                    "step of the long whole-number lists (nudge_pct params) by name, for the skin's replacementStrings")
    a = ap.parse_args()
    global ROOT
    if a.root: ROOT = os.path.abspath(a.root)
    vst = json.load(open(os.path.join(ROOT, a.vst)))
    port = os.path.dirname(a.vst)
    env = dict(l.split("=", 1) for l in sh([sys.executable, MV + "/tools/gen_vst.py", a.vst, "--shell"]).stdout.splitlines() if "=" in l)
    unq = lambda v: v.strip().strip("'")
    name, so = unq(env["NAME"]), unq(env["SO"])
    sources, cflags, libs = unq(env["SOURCES"]), unq(env["CFLAGS"]), unq(env["LIBS"])
    build = os.path.join(port, "build")
    folder = "%s - VST - %s" % (VENDOR, name)
    proj = os.path.join(ROOT, "sdk", name)
    out = os.path.join(proj, "build", folder)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(os.path.join(out, "VST"))
    s = slug(name)
    inc = "%s -I%s -I%s/wrapper" % (cflags, build, MV)
    # RESTART_AFTER_S: the wrapper treats a re-prepare as the MPC's bypass (and keeps the user's edits) only once the
    # instance has played this long; 10 s keeps a host that re-prepares while loading (the SDK's host_sim) out of it
    common = "-fPIC -shared -fvisibility=hidden -std=gnu11 -w -DRESTART_AFTER_S=10 -DSDK_STEPS %s %s %s/wrapper/vst2_wrap.c" % (inc, sources, MV)
    if not os.path.exists(os.path.join(ROOT, build, "params.h")): raise SystemExit("build the port first: no params.h")
    # arm32: armv7-a NEON, cortex-a17 (the port's toolchain, glibc <= 2.31 symbols), libgcc static
    a32 = os.path.join(out, "VST", "%s-arm32.so" % s)
    sh("%sgcc -O2 %s %s -Wl,--version-script=%s/tools/exports.map -Wl,--no-undefined -static-libgcc %s -lpthread -o '%s'"
       % (XT, unq(env["CFLAGS_ARM"]), common, SDK, libs, a32))
    sh("%sstrip '%s'" % (XT, a32))
    # arm64: cortex-a55 baseline, glibc 2.28, libgcc static, only VSTPluginMain exported
    g = A64 + "/lib/gcc/aarch64-linux-gnu/8.3.0"; L = A64 + "/aarch64-linux-gnu/libc"
    sh("clang --target=aarch64-linux-gnu --sysroot=%s -B%s -L%s -L%s/usr/lib64 -L%s/lib64 -fuse-ld=lld -mcpu=cortex-a55 -O2 %s "
       "-nodefaultlibs -Wl,--version-script=%s/tools/exports.map -Wl,-s -Wl,--no-undefined %s -lpthread -ldl -lm -lc %s/libgcc.a -o '%s'"
       % (L, g, g, L, L, common, SDK, libs, g, os.path.join(out, "VST", "%s-arm64.so" % s)))
    # native, for host_sim
    nat = os.path.join(proj, "build", "native", "%s.so" % s); os.makedirs(os.path.dirname(nat), exist_ok=True)
    sh("gcc -O2 %s %s -lpthread -ldl -o '%s'" % (common, libs, nat))
    if a.data:
        sub = vst["defines"].get("MODULE_SUBDIR", "").strip('"')
        shutil.copytree(os.path.join(ROOT, a.data), os.path.join(out, "VST", sub), ignore=shutil.ignore_patterns("hostlog*", ".live", "*.tmp"))
    skin = os.path.join(ROOT, build, "skin", folder)
    shutil.copytree(os.path.join(skin, "Plugin Skins"), os.path.join(out, "Plugin Skins"))
    ex = os.path.join(ROOT, port, "sdk_extra.json")
    extra = json.load(open(ex)) if os.path.exists(ex) else {}
    if a.names:
        P = json.load(open(os.path.join(ROOT, port, "params.json"))); P = P["params"] if isinstance(P, dict) else P
        for p in P:
            if not p.get("nudge_pct") or p.get("options") or p["key"] in extra.get("steps", {}): continue
            vals = range(int(p.get("min", 0)), int(p["max"]) + 1)
            cmd = "".join("set %s %d\nget %s_display\n" % (p["key"], v, p["key"]) for v in vals)
            r = subprocess.run([os.path.join(ROOT, a.names[0]), os.path.join(ROOT, a.names[1])], input=cmd, text=True, capture_output=True)
            names = r.stdout.splitlines()
            if len(names) != len(vals) or not all(n.strip() for n in names): raise SystemExit("names for %s: %d of %d" % (p["key"], len(names), len(vals)))
            extra.setdefault("steps", {})[p["key"]] = names
    exf = os.path.join(proj, "build", "sdk_extra.json"); json.dump(extra, open(exf, "w"))
    sk = sh([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdk_skin.py"), out, os.path.join(ROOT, port, "params.json"), exf])
    print(sk.stdout.strip())
    if os.path.isdir(os.path.join(skin, "Presets")): shutil.copytree(os.path.join(skin, "Presets"), os.path.join(out, "Presets"))
    ver4 = ".".join((a.version.split(".") + ["0"] * 4)[:4])
    open(os.path.join(out, "version.xml"), "w").write('<?xml version="1.0" encoding="utf-8"?>\n<plugincontent version="1.0">\n'
                                                      '    <version>%s</version>\n    <uiversion>0.1.0.0</uiversion>\n</plugincontent>\n' % ver4)
    pj = {"name": name, "manufacturer": VENDOR, "version": a.version, "format": "vst2", "kind": "effect", "uid": vst["uid"],
          "category": a.category, "numInputs": 2, "numOutputs": 2, "file32": "VST/%s-arm32.so" % s, "file64": "VST/%s-arm64.so" % s,
          "description": a.desc}
    kf = os.path.join(ROOT, port, "knobfx.json")   # SDK 1.1: the MPC Sample's Knob FX mapping (shortName, knobs, shiftKnobs)
    if os.path.exists(kf):
        pj.update({k: v for k, v in json.load(open(kf)).items() if k in ("shortName", "knobs", "shiftKnobs")})
    for p in (out, proj): json.dump(pj, open(os.path.join(p, "plugin.json"), "w"), indent=2)
    if a.readme: shutil.copy(os.path.join(ROOT, a.readme), os.path.join(proj, "README.md"))
    # the SDK's checks
    hs = SDK + "/.sdk-tools/host_sim"
    r = sh([hs, nat, "dump"]); open(os.path.join(proj, "build", "params.json"), "w").write(r.stdout)
    t = sh([hs, nat, "test", "--seconds", "3", "--wav", os.path.join(proj, "build", "test.wav")], ok_fail=True)
    print("\n".join(l for l in t.stdout.splitlines() if not l.startswith("PASS")) or "host_sim: all PASS")
    print("host_sim exit %d" % t.returncode)
    v = sh([sys.executable, SDK + "/tools/validate.py", out, "--params", os.path.join(proj, "build", "params.json")], ok_fail=True)
    print("\n".join(l for l in v.stdout.splitlines() if not l.startswith("OK")))
    print("validate exit %d" % v.returncode)
    if t.returncode or v.returncode: raise SystemExit(1)
    p = sh([sys.executable, SDK + "/tools/package.py", proj])
    print(p.stdout.strip().splitlines()[-1])

if __name__ == "__main__":
    main()
