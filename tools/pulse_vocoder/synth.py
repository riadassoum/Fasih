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


# --- 2nd recipe: steady pulses where voiced, noise from the measured aperiodicity, pulse instants from F0 -------------

def marks_from_f0(f0, n):
    """Pulse instants from the F0 track alone (as text-to-speech will have them): one per period inside each voiced
    stretch, the period following F0 sample by sample. No pulses where unvoiced (that is noise)."""
    T = len(f0)
    fs = np.interp(np.arange(n), np.arange(T) * HOP, f0)
    vs = np.interp(np.arange(n), np.arange(T) * HOP, (f0 > 0).astype(float)) > 0.5
    out = []
    t = 0.0
    while t < n - 1:
        i = int(t)
        if vs[i] and fs[i] > 40:
            out.append(i)
            t += SR / fs[i]
        else:
            t += 1
    return np.array(out, dtype=np.int64)


AP_BANDS = ((0, 1000), (1000, 2000), (2000, 4000), (4000, 6000), (6000, 12000))


OUT_EQ = None            # (amplitude per band, bands) from train.output_eq
NOISE_CAL = None         # (k per band, bands) from train.noise_calibration; scales the voiced noise


def mixed_excitation(pulse_exc, ap5, f0, n, seed=3):
    """The pulse excitation plus white noise scaled, band by band and frame by frame, to the measured energy of what is
    not periodic (ap5, relative to unit white noise). Mixed in the short-time spectrum."""
    from scipy.signal import stft, istft
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n)
    nper = 480
    f, _t, V = stft(pulse_exc, nperseg=nper, noverlap=nper - HOP, boundary="even", padded=True)
    _f, _t, N = stft(noise, nperseg=nper, noverlap=nper - HOP, boundary="even", padded=True)
    T = V.shape[1]
    a5 = np.asarray(ap5, dtype=np.float64)
    a5 = np.pad(a5, ((0, max(0, T - len(a5))), (0, 0)), mode="edge")[:T]
    centres = np.array([(lo + hi) / 2 for lo, hi in AP_BANDS])
    ap = np.array([np.interp(f, centres, row) for row in a5]).T          # [F, T]
    fv = np.pad(np.asarray(f0, float), (0, max(0, T - len(f0))), mode="edge")[:T] > 0
    V[:, ~fv] = 0
    if NOISE_CAL is not None:
        k, bands = NOISE_CAL
        kf = np.ones(len(f))
        for kb, (lo, hi) in zip(k, bands):
            kf[(f >= lo) & (f < hi)] = kb
        ap[:, fv] = ap[:, fv] * kf[:, None]
    M = V + N * np.sqrt(np.clip(ap, 0, 16))
    _t2, y = istft(M, nperseg=nper, noverlap=nper - HOP, boundary=True)
    return y[:n]


def synthesize_mixed(feats, a, marks, pulses, n, f0, ap5):
    gain = 2.0 ** feats[:, 0]
    pe = overlap_add(marks, pulses, n)
    exc = mixed_excitation(pe, ap5, f0, n)
    y = all_pole(exc, a.astype(np.float64), gain.astype(np.float64))
    if OUT_EQ is not None:
        g, bands = OUT_EQ
        f = np.fft.rfftfreq(n, 1 / SR)
        centres = np.array([(lo + hi) / 2 for lo, hi in bands])
        Y = np.fft.rfft(y) * np.interp(f, centres, g)
        y = np.fft.irfft(Y, n)
    return y
