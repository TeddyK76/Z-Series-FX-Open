#!/usr/bin/env python3
"""curate_irs.py <out IR folder> <source folder>... -- pick Z Stomp's 100 cab IRs.

Every .wav under the sources is read (16/24/32-bit PCM or 32-bit float, any rate), resampled to 44.1 kHz mono and
measured: peak, DC, energy in the first 93 ms (the plugin's limit), the response in 1/3-octave bands from 63 Hz to
12.5 kHz. An IR is rejected when it is silent, clipped, DC-heavy, has almost nothing above 3 kHz or below 150 Hz, or is
mostly tail. The rest are compared by their band response (normalised, in dB): an IR within DUP_DB of one already kept
is a near-duplicate and skipped. Selection fills per-group quotas (so no one pack -- e.g. the 86 M212 mic variants --
crowds the list) in order of a quality score, then tops up to 100 from whatever is most different from what is kept.
Writes the chosen IRs as 44.1 kHz 24-bit mono, trimmed to 93 ms with a 3 ms fade, into numbered group folders
("01 British 4x12/...") so the plugin lists them grouped and in order, plus REPORT.txt with every decision."""
import os, re, sys, wave, struct
import numpy as np

SR = 44100
MAXN = int(0.093 * SR)
TARGET = 100
DUP_DB = 1.2      # mean absolute band difference (dB) under which two IRs count as the same sound

def read_wav(p):
    with open(p, "rb") as f: data = f.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE": raise ValueError("not a wav")
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        cid, sz = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + sz]
        if cid == b"fmt ": fmt = struct.unpack("<HHIIHH", body[:16])
        elif cid == b"data": raw = body
        pos += 8 + sz + (sz & 1)
    tag, ch, rate, _, _, bits = fmt
    if tag == 0xFFFE: tag = 3 if bits == 32 and len(raw) % 4 == 0 and _is_float(raw) else 1
    if tag == 3: x = np.frombuffer(raw[: len(raw) // 4 * 4], "<f4").astype(np.float64)
    elif bits == 16: x = np.frombuffer(raw[: len(raw) // 2 * 2], "<i2") / 32768.0
    elif bits == 24:
        b = np.frombuffer(raw[: len(raw) // 3 * 3], np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16); v = np.where(v >= 1 << 23, v - (1 << 24), v); x = v / 8388608.0
    elif bits == 32: x = np.frombuffer(raw[: len(raw) // 4 * 4], "<i4") / 2147483648.0
    else: raise ValueError("bits %d" % bits)
    x = x.reshape(-1, ch).mean(axis=1)
    if rate != SR:
        n = int(round(len(x) * SR / rate)); t = np.arange(n) * rate / SR
        x = np.interp(t, np.arange(len(x)), x)
    return x

def _is_float(raw):
    v = np.frombuffer(raw[: min(len(raw), 4000) // 4 * 4], "<f4")
    return np.all(np.isfinite(v)) and np.abs(v).max() <= 4.0

BANDS = [63 * 2 ** (k / 3) for k in range(24)]   # 63 Hz .. 12.5 kHz
def bands(x):
    X = np.abs(np.fft.rfft(x, 16384)); f = np.fft.rfftfreq(16384, 1 / SR)
    out = []
    for c in BANDS:
        m = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        out.append(20 * np.log10(np.sqrt(np.mean(X[m] ** 2)) + 1e-9))
    b = np.array(out); return b - b[8:16].mean()   # level-free: relative to 250 Hz..1.6 kHz

def group_of(path):
    s = path.lower()
    for key, g in (("m212", "Overdriven M212"), ("fender combos", "Fender Combos"), ("british 4x12", "British 4x12"),
                   ("more cabs", "More Cabs"), ("sunn 2x15 and 2x12", "Sunn 2x15 and 2x12"), ("putney", "Album Cabs"), ("sunn", "Sunn 2x15 and 2x12"), ("mesa", "Mesa and Recto"),
                   ("recto", "Mesa and Recto"), ("engl", "Engl Style"), ("orange", "Orange Style"), ("green", "Green Style"),
                   ("fender", "Fender Combos"), ("jcm", "British 4x12"), ("marshall", "British 4x12"), ("british", "British 4x12"),
                   ("doom", "Doom and Death"), ("death", "Doom and Death"), ("chug", "Doom and Death"), ("brutal", "Doom and Death")):
        if key in s: return g
    return "More Cabs"
ORDER = ["British 4x12", "Mesa and Recto", "Engl Style", "Orange Style", "Green Style", "Sunn 2x15 and 2x12", "Fender Combos",
         "Doom and Death", "Overdriven M212", "Album Cabs", "More Cabs"]
QUOTA = {"Overdriven M212": 10, "Album Cabs": 40}
CAP = {"Overdriven M212": 10}   # never more than this, even when topping up

def main():
    out, srcs = sys.argv[1], sys.argv[2:]
    cands, report = [], []
    for src in srcs:
        for root, _, files in os.walk(src):
            for fn in sorted(files):
                if not fn.lower().endswith(".wav"): continue
                p = os.path.join(root, fn)
                try: x = read_wav(p)
                except Exception as e: report.append("REJECT %-50s unreadable (%s)" % (fn, e)); continue
                pk = np.abs(x).max() if len(x) else 0
                if pk < 1e-4: report.append("REJECT %-50s silent" % fn); continue
                x = x / pk
                i0 = int(np.argmax(np.abs(x) > 0.05)); x = x[max(0, i0 - 16):]   # lose leading silence
                head, e_all = x[:MAXN], np.sum(x ** 2)
                keep = np.sum(head ** 2) / e_all
                dc = abs(head.mean()) * len(head) / (np.sum(np.abs(head)) + 1e-9)
                b = bands(head)
                hi, lo = b[-6:].mean(), b[:4].mean()   # 4-12.5 kHz and 63-125 Hz relative to the mids
                clip = np.mean(np.abs(x) > 0.999) > 0.002
                why = []
                if clip: why.append("clipped")
                if dc > 0.25: why.append("DC")
                if keep < 0.85: why.append("%.0f%% of it past 93 ms" % (100 - 100 * keep))
                if hi < -38: why.append("no top end")
                if lo < -30: why.append("no low end")
                if hi > 6: why.append("harsh")
                if why: report.append("REJECT %-50s %s" % (fn, ", ".join(why))); continue
                g = group_of(p)
                # quality: smooth response, sensible tilt, a little low end and a controlled top
                rough = np.mean(np.abs(np.diff(b, 2)))
                score = -rough - 0.08 * abs(hi + 14) - 0.05 * abs(lo + 6)
                cands.append(dict(path=p, name=os.path.splitext(fn)[0], x=head, b=b, g=g, score=score))
    cands.sort(key=lambda c: -c["score"])
    kept = []
    def dup(c):
        for k in kept:
            if np.mean(np.abs(c["b"] - k["b"])) < DUP_DB: return k
        return None
    count = {}
    for c in cands:   # pass 1: quotas
        q = QUOTA.get(c["g"], 99)
        if count.get(c["g"], 0) >= q: continue
        d = dup(c)
        if d: report.append("SKIP   %-50s near-duplicate of %s" % (c["name"], d["name"])); continue
        kept.append(c); count[c["g"]] = count.get(c["g"], 0) + 1
    if len(kept) > TARGET:   # too many: drop the lowest-scoring from the biggest groups first
        while len(kept) > TARGET:
            big = max(count, key=lambda g: count[g])
            worst = min((k for k in kept if k["g"] == big), key=lambda k: k["score"])
            kept.remove(worst); count[big] -= 1
            report.append("DROP   %-50s (trimming %s)" % (worst["name"], big))
    rest = [c for c in cands if c not in kept and count.get(c["g"], 0) < CAP.get(c["g"], 999)]
    while len(kept) < TARGET and rest:   # pass 2: the most different of the rest
        best = max(rest, key=lambda c: min(np.mean(np.abs(c["b"] - k["b"])) for k in kept))
        rest.remove(best); kept.append(best); count[best["g"]] = count.get(best["g"], 0) + 1
        rest = [c for c in rest if count.get(c["g"], 0) < CAP.get(c["g"], 999)]
    os.makedirs(out, exist_ok=True)
    kept.sort(key=lambda k: (ORDER.index(k["g"]) if k["g"] in ORDER else 99, k["name"].lower()))
    for k in kept:
        gi = ORDER.index(k["g"]) + 1 if k["g"] in ORDER else 99
        d = os.path.join(out, "%02d %s" % (gi, k["g"])); os.makedirs(d, exist_ok=True)
        x = k["x"][:MAXN].copy(); fade = int(0.003 * SR); x[-fade:] *= np.linspace(1, 0, fade)
        x = x / np.abs(x).max() * 0.9
        v = np.clip(np.round(x * 8388607), -8388608, 8388607).astype(np.int32)
        b = np.stack([(v & 255), (v >> 8) & 255, (v >> 16) & 255], 1).astype(np.uint8).tobytes()
        name = re.sub(r"[^\w .,()+'-]", "_", k["name"])[:60]
        with wave.open(os.path.join(d, name + ".wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(3); w.setframerate(SR); w.writeframes(b)
        report.append("KEEP   %-50s -> %02d %s   (score %.2f)" % (k["name"], gi, k["g"], k["score"]))
    by = {}
    for k in kept: by[k["g"]] = by.get(k["g"], 0) + 1
    head = ["Z Stomp MPC cab IRs: %d chosen from %d candidates (%d rejected or skipped)." % (len(kept), len(cands) + sum(1 for r in report if r.startswith("REJECT")), len(report) - len(kept)),
            "Per group: " + ", ".join("%s %d" % (g, by[g]) for g in ORDER if g in by), ""]
    open(os.path.join(out, "REPORT.txt"), "w").write("\n".join(head + report) + "\n")
    print("\n".join(head))

if __name__ == "__main__":
    main()
