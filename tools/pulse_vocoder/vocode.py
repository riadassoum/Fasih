"""Pulse vocoder prototype, step 3: copy-synthesis of held-out recordings. For each test recording it writes the
original, the oracle (its own pulses, the signal-processing ceiling) and the network's version (pulses made by the
network from the recording's features), with the log-spectral distance of each to the original and the speed.

vocode.py FEATURE_DIR MODEL OUT_DIR"""
import glob
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth
from train import PulseNet, pulse_inputs, load


def main():
    fdir, model, odir = sys.argv[1:4]
    os.makedirs(odir, exist_ok=True)
    ck = torch.load(model, weights_only=False)
    net = PulseNet(ck["d_in"]); net.load_state_dict(ck["net"]); net.eval()
    norm, sc = ck["norm"], ck["sc"]
    # the network's pulses come out a little quieter than the recordings' (L1 shrinks them towards zero): one level
    # correction, measured on training recordings, puts the excitation back at its level (the frame gain does the rest)
    num = den = 0.0
    for d in load(fdir, "train")[:12]:
        feats, fidx, extra, e = pulse_inputs(d, norm, sc)
        with torch.no_grad():
            p, _ = net(torch.from_numpy(feats)[None], torch.from_numpy(fidx)[None], torch.from_numpy(extra)[None])
        if ck.get("mixed"):
            from train import periodic_targets
            tg, vv = periodic_targets(d)
            g = tg[vv][:, 136:376]; pp = p[0].numpy()[vv][:, 136:376]
        else:
            g = np.stack([e[m + 136:m + 376] for m in d["marks"]]); pp = p[0].numpy()[:, 136:376]
        num += float((g ** 2).sum()); den += float(((pp / sc) ** 2).sum())
    level = np.sqrt(num / den)
    if ck.get("mixed"):
        from train import noise_calibration
        synth.NOISE_CAL = noise_calibration(load(fdir, "train")[:12])
        print("voiced noise calibration", np.round(synth.NOISE_CAL[0], 2), flush=True)
        from train import output_eq
        synth.OUT_EQ = output_eq(load(fdir, "train")[:12])
        print("output equalizer", np.round(synth.OUT_EQ[0], 2), flush=True)
    print("level correction %.2f (%+.1f dB)" % (level, 20 * np.log10(level)), flush=True)
    rows = []
    for d in load(fdir, "test"):
        x = d["x"].astype(np.float64) / 32767
        n = len(x)
        mk = d["marks"]
        oracle = synth.synthesize(d["feats"], d["a"], mk, synth.pulses_from(d["exc"], mk), n)
        if ck.get("mixed"):
            # instants from F0, as in text-to-speech; the oracle keeps the recording's own pulses and instants but
            # gets its steady part plus noise, so it shows this recipe's ceiling
            from train import periodic_targets, residual_aperiodicity
            tg, vv = periodic_targets(d)
            ap5 = residual_aperiodicity(d, tg, vv)
            oracle = synth.synthesize_mixed(d["feats"], d["a"], mk[vv], tg[vv].astype(np.float64), n, d["f0"], ap5)
            mk = synth.marks_from_f0(d["f0"], n)
            d = dict(d); d["marks"] = mk
        feats, fidx, extra, _e = pulse_inputs(d, norm, sc)
        t0 = time.time()
        with torch.no_grad():
            p, _ = net(torch.from_numpy(feats)[None], torch.from_numpy(fidx)[None], torch.from_numpy(extra)[None])
        pulses = p[0].numpy().astype(np.float64) / sc * level
        tn = time.time() - t0
        t1 = time.time()
        y = synth.synthesize_mixed(d["feats"], d["a"], mk, pulses, n, d["f0"], ap5) if ck.get("mixed") else synth.synthesize(d["feats"], d["a"], mk, pulses, n)
        td = time.time() - t1
        base = os.path.join(odir, d["name"])
        synth.write_wav(base + "-1-original.wav", x)
        synth.write_wav(base + "-2-oracle.wav", oracle)
        synth.write_wav(base + "-3-network.wav", y)
        rows.append((d["name"], n / synth.SR, synth.lsd(x, oracle), synth.lsd(x, y), tn, td))
        print("%s  %.1f s  oracle %.2f dB  network %.2f dB  network %.2f s + signal processing %.2f s" % rows[-1], flush=True)
    r = np.array([row[1:] for row in rows])
    print("mean: oracle %.2f dB, network %.2f dB; %.1fx faster than real time (network and signal processing in Python)"
          % (r[:, 1].mean(), r[:, 2].mean(), r[:, 0].sum() / (r[:, 3].sum() + r[:, 4].sum())))


if __name__ == "__main__":
    main()
