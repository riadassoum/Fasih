"""Pulse vocoder prototype: how each version differs from the recordings. Band levels (network minus original) in
voiced and unvoiced frames, and the spectral flatness of voiced frames below 3 kHz (higher means noisier harmonics:
hiss, breathiness) and between 3 and 8 kHz.  measure.py OUT_DIR"""
import glob
import sys
import wave

import numpy as np


def rd(p):
    w = wave.open(p)
    return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768


def spec(s):
    T = len(s) // 120 - 5
    idx = np.arange(T)[:, None] * 120 + np.arange(512)[None, :]
    return np.abs(np.fft.rfft(np.pad(s, (0, 600))[idx] * np.hanning(512), axis=1)) ** 2


f = np.fft.rfftfreq(512, 1 / 24000)
bands = [(0, 1000), (1000, 3000), (3000, 6000), (6000, 12000)]
for kind in ("2-oracle", "3-network"):
    acc = {"voiced": [], "unvoiced": []}
    fl = []
    for b in sorted(glob.glob(sys.argv[1] + "/*-1-original.wav")):
        X = spec(rd(b)); Y = spec(rd(b.replace("1-original", kind)))
        T = min(len(X), len(Y)); X, Y = X[:T], Y[:T]
        loud = 10 * np.log10(X.sum(1) + 1e-12); loud = loud > loud.max() - 45
        lowr = X[:, f < 1000].sum(1) / (X.sum(1) + 1e-12)
        for lab, m in (("voiced", loud & (lowr > 0.5)), ("unvoiced", loud & (lowr < 0.2))):
            acc[lab].append([10 * np.log10(Y[m][:, (f >= lo) & (f < hi)].sum() / X[m][:, (f >= lo) & (f < hi)].sum()) for lo, hi in bands])
        vo = loud & (lowr > 0.5)
        def flat(S, lo, hi):
            k = (f > lo) & (f < hi)
            return (np.exp(np.mean(np.log(S[vo][:, k] + 1e-12), 1)) / np.mean(S[vo][:, k], 1)).mean()
        fl.append((flat(X, 80, 3000), flat(Y, 80, 3000), flat(X, 3000, 8000), flat(Y, 3000, 8000)))
    fl = np.array(fl).mean(0)
    print(kind, "| band levels minus original (0-1, 1-3, 3-6, 6-12 kHz) voiced", " ".join("%+.1f" % v for v in np.mean(acc["voiced"], 0)),
          "unvoiced", " ".join("%+.1f" % v for v in np.mean(acc["unvoiced"], 0)),
          "| voiced flatness 0-3 kHz %.3f (original %.3f), 3-8 kHz %.3f (original %.3f)" % (fl[1], fl[0], fl[3], fl[2]))
