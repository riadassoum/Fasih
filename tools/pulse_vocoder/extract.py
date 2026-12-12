"""Pulse vocoder prototype (after PlanetBlindTech's G22 study), step 1: features from a Fasih Premium voice's recordings.

extract.py VOICE_DIR OUT_DIR N_TRAIN N_TEST
VOICE_DIR holds units.bin and audio.pcm (unit/bin/fasih-us-decode VOICE_DIR makes audio.pcm from audio.opa).
Per recording, at 24 kHz with a 120-sample hop (200 frames a second):
  feats  [T, 46]  log2 gain, 40 line spectral pairs (radians), voicing, 3 aperiodicity bands, log2 F0 (interpolated)
  exc    [N]      the residual of the 40th-order LPC inverse filter divided by the frame gain (float16)
  marks  [M]      excitation instants: glottal closures where voiced (polarity locked), jittered 60-120 samples where not
  a      [T, 41]  the LPC filters themselves (for the copy-synthesis check)
"""
import os
import struct
import sys

import numpy as np
import pyworld

SR, HOP, WIN, ORDER = 24000, 120, 512, 40
BW = 0.995 ** np.arange(ORDER + 1)          # bandwidth expansion, applied in analysis and synthesis alike


def utterances(vdir):
    ub = open(os.path.join(vdir, "units.bin"), "rb").read()
    hdr = struct.unpack("<5I", ub[8:28])
    nutt, jd = hdr[1], hdr[2]
    p = 28 + 4 * jd
    out = []
    for _ in range(nutt):
        s, n = struct.unpack("<QI", ub[p:p + 12])
        out.append((s, n))
        p += 20
    return out


def lpc_frames(x):
    """LPC per frame by autocorrelation and Levinson-Durbin, vectorized over frames. Returns a [T, 41] and gain [T]."""
    T = len(x) // HOP + 1
    pad = np.pad(x, (WIN // 2, WIN // 2 + HOP))
    idx = np.arange(T)[:, None] * HOP + np.arange(WIN)[None, :]
    fr = pad[idx] * np.hanning(WIN)[None, :]
    F = np.fft.rfft(fr, 1024)
    R = np.fft.irfft(np.abs(F) ** 2)[:, :ORDER + 1]
    lag = np.exp(-0.5 * (2 * np.pi * 60.0 * np.arange(ORDER + 1) / SR) ** 2)   # 60 Hz lag window
    R = R * lag
    R[:, 0] = R[:, 0] * (1 + 1e-6) + 1e-9
    a = np.zeros((T, ORDER + 1)); a[:, 0] = 1
    E = R[:, 0].copy()
    for i in range(1, ORDER + 1):
        k = -(R[:, i] + np.sum(a[:, 1:i] * R[:, i - 1:0:-1], axis=1)) / E
        a_new = a.copy()
        a_new[:, 1:i] = a[:, 1:i] + k[:, None] * a[:, i - 1:0:-1]
        a_new[:, i] = k
        a = a_new
        E = E * (1 - k * k)
    a = a * BW[None, :]
    gain = np.sqrt(np.maximum(E, 1e-12) / np.sum(np.hanning(WIN) ** 2))
    return a, gain


def lsp(a):
    """Line spectral pairs of each filter (40 angles in (0, pi), increasing)."""
    out = np.zeros((len(a), ORDER))
    for t in range(len(a)):
        A = a[t]
        P = np.concatenate([A, [0]]) + np.concatenate([[0], A[::-1]])
        Q = np.concatenate([A, [0]]) - np.concatenate([[0], A[::-1]])
        w = []
        for poly in (P, Q):
            r = np.roots(poly)
            ang = np.angle(r)
            w.extend(ang[(ang > 1e-4) & (ang < np.pi - 1e-4)])
        w = np.sort(w)[:ORDER]
        if len(w) < ORDER:
            w = np.concatenate([w, np.linspace(np.pi * 0.99, np.pi * 0.999, ORDER - len(w))])
        out[t] = w
    return out


def residual(x, a):
    """e[n] = sum a_k x[n-k], with the filter of the frame each sample belongs to."""
    T = len(a)
    xp = np.concatenate([np.zeros(ORDER), x])
    e = np.zeros(len(x))
    n = np.arange(len(x))
    t = np.minimum((n + HOP // 2) // HOP, T - 1)
    for k in range(ORDER + 1):
        e += a[t, k] * xp[ORDER + n - k]
    return e


def marks(exc, f0, rng, polarity):
    """Glottal closure instants where voiced (the residual's peak of the corpus' polarity near each expected period),
    jittered instants 60-120 samples apart where not."""
    s = exc * polarity
    out = []
    n = 0
    N = len(exc)
    T = len(f0)
    while n < N - 1:
        t = min(n // HOP, T - 1)
        if f0[t] > 0:
            P = SR / f0[t]
            lo, hi = int(n + 0.7 * P), int(n + 1.3 * P)
            if not out or out[-1] < n - 2 * P:
                lo, hi = n, int(n + P)
            lo, hi = max(lo, n + 20), min(hi, N - 1)
            if hi <= lo:
                break
            m = lo + int(np.argmax(s[lo:hi]))
        else:
            m = n + int(rng.integers(60, 121))
            if m >= N:
                break
        out.append(m)
        n = m
    return np.array(out, dtype=np.int64)


def main():
    vdir, odir, ntr, nte = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    os.makedirs(odir, exist_ok=True)
    utts = utterances(vdir)
    pcm = np.memmap(os.path.join(vdir, "audio.pcm"), dtype=np.int16, mode="r")
    rng = np.random.default_rng(7)
    order = rng.permutation(len(utts))
    pick = [("test", i) for i in order[:nte]] + [("train", i) for i in order[nte:nte + ntr]]
    shard, shards = (int(v) for v in os.environ.get("SHARD", "0/1").split("/"))
    polarity = float(os.environ["POLARITY"]) if os.environ.get("POLARITY") else None
    for k, (split, i) in enumerate(pick):
        if k % shards != shard:
            continue
        s, n = utts[i]
        x = np.asarray(pcm[s:s + n], dtype=np.float64) / 32768.0
        if len(x) < SR // 2:
            continue
        a, g = lpc_frames(x)
        T = len(a)
        f0, tt = pyworld.dio(x, SR, frame_period=1000.0 * HOP / SR, f0_floor=60, f0_ceil=400)
        f0 = pyworld.stonemask(x, f0, tt, SR)
        ap = pyworld.d4c(x, f0, tt, SR)
        bap = pyworld.code_aperiodicity(ap, SR)
        f0, bap = f0[:T], bap[:T]
        if len(f0) < T:
            f0 = np.pad(f0, (0, T - len(f0)))
            bap = np.pad(bap, ((0, T - len(bap)), (0, 0)), mode="edge")
        e = residual(x, a)
        gs = np.interp(np.arange(len(x)), np.arange(T) * HOP, g)
        exc = e / np.maximum(gs, 1e-5)
        if polarity is None:
            v = np.repeat(f0 > 0, HOP)[:len(exc)]
            polarity = 1.0 if np.percentile(exc[v], 99.9) >= -np.percentile(exc[v], 0.1) else -1.0
            print("polarity", polarity)
        mk = marks(exc, f0, rng, polarity)
        vuv = (f0 > 0).astype(np.float64)
        lf0 = np.log2(np.maximum(f0, 1.0))
        vi = np.where(f0 > 0)[0]
        lf0i = np.interp(np.arange(T), vi, lf0[vi]) if len(vi) else np.full(T, 7.0)
        L = lsp(a)
        feats = np.concatenate([np.log2(np.maximum(g, 1e-6))[:, None], L, vuv[:, None], bap, lf0i[:, None]], axis=1)
        np.savez(os.path.join(odir, "%s_%04d.npz" % (split, i)), feats=feats.astype(np.float32), exc=exc.astype(np.float16),
                 marks=mk, a=a.astype(np.float32), x=(x * 32767).astype(np.int16), f0=f0.astype(np.float32))
        if k % 20 == 0:
            print(k, split, i, "%.1f s" % (len(x) / SR), "frames", T, "marks", len(mk), flush=True)
    np.save(os.path.join(odir, "polarity.npy"), np.array([polarity]))


if __name__ == "__main__":
    main()
