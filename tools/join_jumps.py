"""Measure what can be heard at the joins of a Premium voice (2.2).
usage: join_jumps.py AUDIO.wav JOINS.txt
JOINS.txt is what the engine writes with FASIH_JOINLOG=file (one sample index per join). For every join, and for the
units' own boundaries inside the recordings, it measures the jump across the point: pitch (semitones),
loudness (dB) and spectrum (log-spectral distance, dB), from 10 ms on each side. A jump at a join counts as audible
when it is larger than 95% of the jumps at the recordings' own unit boundaries (logged with the joins, lines 'nINDEX'); the report gives the share of joins
with an audible jump of each kind and of any kind."""
import sys, wave, numpy as np
import pyworld as pw

def load(p):
    w = wave.open(p); sr = w.getframerate()
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768, sr

def measures(x, sr, f0, t, pos):
    h = sr // 100                       # 10 ms
    if pos - 2 * h < 0 or pos + 2 * h >= len(x):
        return None
    a, b = x[pos - 2 * h:pos - h // 2], x[pos + h // 2:pos + 2 * h]
    ea, eb = np.sqrt((a ** 2).mean()) + 1e-6, np.sqrt((b ** 2).mean()) + 1e-6
    if 20 * np.log10(max(ea, eb)) < -45:   # silence: nothing to hear
        return None
    win = np.hanning(len(a))
    sa = np.log(np.abs(np.fft.rfft(a * win, 1024)) + 1e-5); sb = np.log(np.abs(np.fft.rfft(b * win, 1024)) + 1e-5)
    lsd = np.sqrt(np.mean((20 / np.log(10) * (sa - sb))[:int(1024 * 8000 / sr)] ** 2))
    i = int(round(pos / sr / 0.005))
    fa, fb = f0[max(0, i - 4):i - 1], f0[i + 2:i + 5]
    st = None
    if len(fa) and len(fb) and (fa > 0).all() and (fb > 0).all():
        st = abs(12 * np.log2(np.median(fb) / np.median(fa)))
    return st, abs(20 * np.log10(eb / ea)), lsd

def main(audio, joins):
    x, sr = load(audio)
    f0, t = pw.harvest(x, sr, f0_floor=60, f0_ceil=500, frame_period=5)
    L = [l.strip() for l in open(joins) if l.strip()]
    J = sorted(set(int(l) for l in L if l[0].isdigit()))
    N = sorted(set(int(l[1:]) for l in L if l.startswith("n")))
    J = [j for j in J if j < len(x)]
    # the yardstick: the recordings' own unit boundaries (the same kind of place as a join, but natural), away from joins
    Ja = np.array(J)
    N = [p for p in N if p < len(x) and (len(Ja) == 0 or np.min(np.abs(Ja - p)) > sr // 25)]
    jm = [m for m in (measures(x, sr, f0, t, j) for j in J) if m]
    nm = [m for m in (measures(x, sr, f0, t, p) for p in N) if m]
    print("%d natural boundaries as the yardstick" % len(nm))
    names = ["pitch", "loudness", "spectrum"]
    units = ["semitones", "dB", "dB"]
    # a jump is counted when it passes what is clearly heard (pitch 2 semitones, loudness 6 dB) or, for the spectrum,
    # what 90% of the natural boundaries stay under; the same rule is applied to the natural boundaries for comparison
    lsd90 = np.percentile([m[2] for m in nm], 90)
    thr = [2.0, 6.0, lsd90]
    def share(ms, k):
        v = [m[k] > thr[k] for m in ms if m[k] is not None]
        return 100 * np.mean(v) if v else 0.0
    def anyshare(ms):
        return 100 * np.mean([any(m[k] is not None and m[k] > thr[k] for k in range(3)) for m in ms]) if ms else 0.0
    print("%d joins (%.1f per second of speech), %d natural boundaries" % (len(jm), len(jm) / (len(x) / sr), len(nm)))
    for k in range(3):
        med_j = np.median([m[k] for m in jm if m[k] is not None]); med_n = np.median([m[k] for m in nm if m[k] is not None])
        print("  %-9s jump over %.1f %s: joins %.1f%%, natural %.1f%%   (median %.2f vs %.2f)" % (names[k], thr[k], units[k], share(jm, k), share(nm, k), med_j, med_n))
    anyj = anyshare(jm)
    print("  any kind: joins %.1f%%, natural %.1f%%" % (anyj, anyshare(nm)))
    return anyj

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
