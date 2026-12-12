"""Pulse vocoder prototype: the signal processing of synthesis, and the copy-synthesis check.

The excitation is built by overlap-add of 512-sample pulses centred on their instants, each faded in from the
previous instant and out to the next with half Hann windows (so two neighbouring windows always sum to one); it is
scaled by the frame gain and shaped by the frame's 40th-order all-pole filter.

copy-synthesis: synth.py FEATURE_FILE OUT_PREFIX  ->  OUT_PREFIX-original.wav, OUT_PREFIX-oracle.wav (the excitation
rebuilt from the recording's own pulses), and the log-spectral distance between them."""
import sys
import wave

import numpy as np
from scipy.signal import lfilter, lfiltic

SR, HOP, ORDER = 24000, 120, 40


def overlap_add(marks, pulses, n):
    """pulses[i] is 512 samples centred on marks[i] (sample 256)."""
    out = np.zeros(n + 600)
    M = len(marks)
    for i, m in enumerate(marks):
        p = pulses[i]
        left = m - marks[i - 1] if i > 0 else 256
        right = marks[i + 1] - m if i + 1 < M else 256
        left, right = int(min(max(left, 1), 256)), int(min(max(right, 1), 256))
        # rising half window over [m-left, m), falling over [m, m+right)
        k = np.arange(left)
        wl = 0.5 - 0.5 * np.cos(np.pi * (k + 1) / (left + 1)) if left > 1 else np.ones(1)
        k = np.arange(right)
        wr = 0.5 + 0.5 * np.cos(np.pi * k / right)
        s0 = m - left
        seg = np.concatenate([p[256 - left:256] * wl, p[256:256 + right] * wr])
        if s0 < 0:
            seg = seg[-s0:]
            s0 = 0
        out[s0:s0 + len(seg)] += seg
    return out[:n]


def all_pole(exc, a, gain):
    """y = gain * exc through 1/A(z), A from the frame each sample belongs to (state carried across frames)."""
    T = len(a)
    n = len(exc)
    gs = np.interp(np.arange(n), np.arange(T) * HOP, gain)
    u = exc * gs
    y = np.zeros(n)
    hist = np.zeros(ORDER)            # past outputs, most recent first
    for t in range(T):
        s, e = max(0, t * HOP - HOP // 2), min(n, t * HOP + HOP // 2)
        if s >= e:
            continue
        zi = lfiltic([1.0], a[t], hist)
        seg, _ = lfilter([1.0], a[t], u[s:e], zi=zi)
        y[s:e] = seg
        last = y[max(0, e - ORDER):e][::-1]
        hist = np.concatenate([last, np.zeros(ORDER - len(last))])
    return y


def synthesize(feats, a, marks, pulses, n):
    gain = 2.0 ** feats[:, 0]
    exc = overlap_add(marks, pulses, n)
    return all_pole(exc, a.astype(np.float64), gain.astype(np.float64))


def lsd(x, y):
    """Mean log-spectral distance in dB over frames with speech."""
    def spec(s):
        T = len(s) // HOP - 4
        idx = np.arange(T)[:, None] * HOP + np.arange(512)[None, :]
        s = np.pad(s, (0, 600))
        return 20 * np.log10(np.abs(np.fft.rfft(s[idx] * np.hanning(512), axis=1)) + 1e-5)
    X, Y = spec(x), spec(y)
    T = min(len(X), len(Y))
    X, Y = X[:T], Y[:T]
    loud = X.max(axis=1) > X.max() - 50
    return float(np.sqrt(((X - Y) ** 2).mean(axis=1))[loud].mean())


def write_wav(path, y):
    y = np.clip(y, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())


def pulses_from(exc, marks):
    e = np.pad(exc.astype(np.float64), (256, 256))
    return np.stack([e[m:m + 512] for m in marks])


if __name__ == "__main__":
    d = np.load(sys.argv[1])
    x = d["x"].astype(np.float64) / 32767
    mk = d["marks"]
    y = synthesize(d["feats"], d["a"], mk, pulses_from(d["exc"], mk), len(x))
    write_wav(sys.argv[2] + "-original.wav", x)
    write_wav(sys.argv[2] + "-oracle.wav", y)
    print("copy-synthesis with the recording's own pulses: log-spectral distance %.2f dB" % lsd(x, y))
