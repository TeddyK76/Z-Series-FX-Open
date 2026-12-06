#!/usr/bin/env python3
"""Reference NAM math in numpy for the plugin's NAM test: builds random models (A2 Lite layout, a 2-array
standard WaveNet, an LSTM), runs them here and through tests/namtest, and compares."""
import json, os, subprocess, sys
import numpy as np
rng = np.random.default_rng(7)
D = [1,3,7,17,41,101,239,1,3,7,17,41,101,239,1,13,1,3,7,17,41,101,239]
K = [6]*14+[15,15]+[6]*7

def a2_model():
    n = 3 + sum(9*k+3+3+9+3 for k in K) + 48 + 1 + 1
    w = (rng.standard_normal(n) * 0.3).astype(np.float32)
    layer = dict(channels=3, bottleneck=3, input_size=1, condition_size=1, kernel_sizes=K, dilations=D,
                 head=dict(out_channels=1, kernel_size=16, bias=True), layer1x1=dict(active=True, groups=1),
                 head1x1=dict(active=False), groups_input=1, groups_input_mixin=1,
                 activation=[dict(type="LeakyReLU", negative_slope=0.01)]*23, gating_mode=["none"]*23)
    return dict(version="0.6.0", architecture="WaveNet", sample_rate=48000, config=dict(layers=[layer], head=None), weights=w.tolist())

def a2_run(m, x):
    w = np.asarray(m["weights"], np.float32); at = 0
    def take(shape):
        nonlocal at
        n = int(np.prod(shape)); v = w[at:at+n].reshape(shape); at += n; return v
    pre = take((3,)); L = []
    for k in K: L.append((take((3,3,k)), take((3,)), take((3,)), take((3,3)), take((3,))))
    head = take((3,16)); bias = take((1,))[0]; scale = take((1,))[0]
    T = len(x); hist = [np.zeros((T, 3), np.float32) for _ in K]; hh = np.zeros((T, 3), np.float32); y = np.zeros(T, np.float32)
    for t in range(T):
        v = pre * x[t]; h = np.zeros(3, np.float32)
        for li, (cw, b, mix, rw, rb) in enumerate(L):
            hist[li][t] = v
            z = b.copy()
            for tap in range(K[li]):
                q = t - (K[li]-1-tap)*D[li]
                if q >= 0: z += cw[:, :, tap] @ hist[li][q]
            z += mix * x[t]
            z = np.where(z < 0, z*0.01, z)
            h += z
            v = v + rb + rw @ z
        hh[t] = h
        acc = bias
        for k in range(16):
            q = t-(15-k)
            if q >= 0: acc += head[:, k] @ hh[q]
        y[t] = acc*scale
    return y

def wn_model():
    arrays = [dict(input_size=1, condition_size=1, head_size=2, channels=4, kernel_size=3, dilations=[1,2,4,8,16],
                   activation="Tanh", gated=False, head_bias=False),
              dict(input_size=4, condition_size=1, head_size=1, channels=2, kernel_size=3, dilations=[1,2,4,8,16],
                   activation="Tanh", gated=True, head_bias=True)]
    n = 0
    for a in arrays:
        C = a["channels"]; Cz = 2*C if a["gated"] else C
        n += C*a["input_size"] + len(a["dilations"])*(Cz*C*a["kernel_size"] + Cz + Cz + C*C + C) + a["head_size"]*C + (a["head_size"] if a["head_bias"] else 0)
    n += 1
    w = (rng.standard_normal(n) * 0.4).astype(np.float32)
    return dict(version="0.5.4", architecture="WaveNet", sample_rate=48000, config=dict(layers=arrays, head=None, head_scale=0.02), weights=w.tolist())

def wn_run(m, x):
    w = np.asarray(m["weights"], np.float32); at = 0
    def take(n):
        nonlocal at
        v = w[at:at+n]; at += n; return v
    arrs = []
    for a in m["config"]["layers"]:
        C = a["channels"]; Cz = 2*C if a["gated"] else C; Kk = a["kernel_size"]
        rech = take(C*a["input_size"]).reshape(C, a["input_size"])
        layers = []
        for d in a["dilations"]:
            conv = take(Cz*C*Kk).reshape(Cz, C, Kk); b = take(Cz); mix = take(Cz).reshape(Cz, 1)
            w1 = take(C*C).reshape(C, C); b1 = take(C)
            layers.append((d, conv, b, mix, w1, b1))
        hw = take(a["head_size"]*C).reshape(a["head_size"], C)
        hb = take(a["head_size"]) if a["head_bias"] else np.zeros(a["head_size"], np.float32)
        arrs.append((a, rech, layers, hw, hb))
    scale = take(1)[0]
    assert at == len(w)
    T = len(x)
    hist = [[np.zeros((T, a["channels"]), np.float32) for _ in layers] for (a, rech, layers, hw, hb) in arrs]
    y = np.zeros(T, np.float32)
    for t in range(T):
        prev = np.array([x[t]], np.float32); head_prev = None
        for ai, (a, rech, layers, hw, hb) in enumerate(arrs):
            C = a["channels"]; Kk = a["kernel_size"]
            r = rech @ prev
            hacc = np.zeros(C, np.float32) if head_prev is None else head_prev.copy()
            for li, (d, conv, b, mix, w1, b1) in enumerate(layers):
                hist[ai][li][t] = r
                z = b.copy()
                for k in range(Kk):
                    q = t - (Kk-1-k)*d
                    if q >= 0: z += conv[:, :, k] @ hist[ai][li][q]
                z += (mix @ np.array([x[t]], np.float32))
                if a["gated"]: z = np.tanh(z[:C]) * (1/(1+np.exp(-z[C:])))
                else: z = np.tanh(z)
                hacc += z
                r = r + w1 @ z + b1
            head_prev = hw @ hacc + hb
            prev = r
        y[t] = scale * head_prev[0]
    return y

def lstm_model():
    H = 8; n = 4*H*(1+H) + 4*H + H + H + H + 1
    w = (rng.standard_normal(n) * 0.4).astype(np.float32)
    return dict(version="0.5.4", architecture="LSTM", sample_rate=48000, config=dict(num_layers=1, input_size=1, hidden_size=H), weights=w.tolist())

def lstm_run(m, x):
    H = m["config"]["hidden_size"]; w = np.asarray(m["weights"], np.float32); at = 0
    def take(n):
        nonlocal at
        v = w[at:at+n]; at += n; return v
    W = take(4*H*(1+H)).reshape(4*H, 1+H); b = take(4*H); h = take(H).copy(); c = take(H).copy(); hw = take(H); hb = take(1)[0]
    sg = lambda v: 1/(1+np.exp(-v)); y = np.zeros(len(x), np.float32)
    for t in range(len(x)):
        g = W @ np.concatenate([[x[t]], h]) + b
        i, f, gg, o = sg(g[:H]), sg(g[H:2*H]), np.tanh(g[2*H:3*H]), sg(g[3*H:])
        c = f*c + i*gg; h = o*np.tanh(c); y[t] = hw @ h + hb
    return y

exe, tmp = sys.argv[1], sys.argv[2]
x = (np.sin(np.arange(1200)*0.05)*0.5 + rng.standard_normal(1200)*0.1).astype(np.float32)
x[300:340] = 0; x[500] = 1.0
x.tofile(os.path.join(tmp, "in.f32"))
ok = True
for name, mk, run in (("a2lite", a2_model, a2_run), ("wavenet", wn_model, wn_run), ("lstm", lstm_model, lstm_run)):
    m = mk(); p = os.path.join(tmp, name + ".nam")
    if name == "a2lite":   # wrapped in a container, as A2 releases ship
        json.dump(dict(version="0.6.0", architecture="SlimmableContainer", sample_rate=48000, config=dict(submodels=[dict(max_value=0.3, model=m)])), open(p, "w"))
    else: json.dump(m, open(p, "w"))
    r = subprocess.run([exe, p, os.path.join(tmp, "in.f32"), os.path.join(tmp, "out.f32")], capture_output=True, text=True)
    if r.returncode: print(name, "FAILED to run:", r.stderr); ok = False; continue
    got = np.fromfile(os.path.join(tmp, "out.f32"), np.float32)
    # NAM Core prewarms on silence for the receptive field before audio; do the same here
    if name == "a2lite": R = 1 + sum((k-1)*d for k, d in zip(K, D)) + 15
    elif name == "wavenet": R = 1 + sum(sum((a["kernel_size"]-1)*d for d in a["dilations"]) for a in m["config"]["layers"])
    else: R = 0
    want = run(m, np.concatenate([np.zeros(R, np.float32), x]))[R:]
    err = np.max(np.abs(got - want)); scale = np.max(np.abs(want))
    print("%-8s %s  max|err| %.2e (peak %.3f)  %s" % (name, r.stderr.strip(), err, scale, "ok" if err < 1e-4 * max(1, scale) else "MISMATCH"))
    ok &= err < 1e-4 * max(1, scale)
sys.exit(0 if ok else 1)
