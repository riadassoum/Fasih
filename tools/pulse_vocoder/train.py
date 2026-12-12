"""Pulse vocoder prototype, step 2: a network that makes each excitation pulse from the frame's features, after the
G22 design: frame network (2 convolutions with a skip, then 3 convolutions to 256), then per pulse a GRU over the
pulse sequence and a 128 -> 1024 -> 512 output. Trained on the recordings' own pulses with a Hann-weighted L1 and a
log-magnitude spectrum loss (so noisy pulses keep their energy instead of averaging out to silence).

train.py FEATURE_DIR MODEL_OUT [MINUTES]"""
import glob
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HOP = 120
PULSE = 512
CHUNK = 64
torch.set_num_threads(max(1, os.cpu_count() or 1))


class EdgeConv(nn.Conv1d):
    def forward(self, x):
        p = self.kernel_size[0] // 2
        return super().forward(F.pad(x, (p, p), mode="replicate"))


class PulseNet(nn.Module):
    def __init__(self, d_in):
        super().__init__()
        self.refine = nn.Sequential(EdgeConv(d_in, d_in, 3), nn.ReLU(), EdgeConv(d_in, d_in, 3))
        self.cond = nn.Sequential(EdgeConv(d_in, 256, 3), nn.ReLU(), EdgeConv(256, 256, 3), nn.ReLU(), EdgeConv(256, 256, 3), nn.ReLU())
        self.gru = nn.GRU(256 + 3, 128, batch_first=True)
        self.out = nn.Sequential(nn.Linear(128, 1024), nn.ReLU(), nn.Linear(1024, PULSE))

    def frames(self, feats):                     # [B, T, D] -> [B, T, 256]
        x = feats.transpose(1, 2)
        x = self.refine(x) + x
        return self.cond(x).transpose(1, 2)

    def forward(self, feats, fidx, extra, h=None):
        """feats [B, T, D]; fidx [B, M] frame of each pulse; extra [B, M, 3] (log F0, position in frame, voicing)."""
        c = self.frames(feats)
        c = torch.gather(c, 1, fidx[..., None].expand(-1, -1, c.shape[-1]))
        y, h = self.gru(torch.cat([c, extra], -1), h)
        return torch.tanh(self.out(y)), h


def load(fdir, split):
    data = []
    for p in sorted(glob.glob(os.path.join(fdir, split + "_*.npz"))):
        d = np.load(p)
        data.append({k: d[k] for k in ("feats", "exc", "marks", "a", "x", "f0")} | {"name": os.path.basename(p)[:-4]})
    return data


def periodic_targets(d):
    """2nd recipe: the periodic part of each voiced pulse, the weighted mean of it and its two neighbours on each side
    (all centred on their glottal closures), so the network learns a steady pulse and not the noise that differs from
    one period to the next; that noise is added at synthesis from the measured aperiodicity instead."""
    mk = d["marks"]
    e = np.pad(d["exc"].astype(np.float32), (PULSE // 2, PULSE // 2))
    P = np.stack([e[m:m + PULSE] for m in mk])
    T = len(d["feats"])
    v = d["feats"][np.clip(np.round(mk / HOP).astype(int), 0, T - 1), 41] > 0.5
    w = np.array([0.1, 0.2, 0.4, 0.2, 0.1], np.float32)
    out = P.copy()
    for i in np.where(v)[0]:
        acc, ws = 0, 0
        for k, wk in zip(range(i - 2, i + 3), w):
            if 0 <= k < len(P) and v[k]:
                acc = acc + wk * P[k]; ws += wk
        out[i] = acc / ws
    return out, v


AP_BANDS = ((0, 1000), (1000, 2000), (2000, 4000), (4000, 6000), (6000, 12000))


def residual_aperiodicity(d, tg=None, v=None):
    """Per frame and band, the energy of the excitation that is not the steady pulse (the pulse minus its neighbour
    average; all of it where unvoiced), relative to unit white noise. This is the aperiodicity the G22 design carries in
    its features, measured so that the noise added at synthesis matches the recording's excitation exactly."""
    if tg is None:
        tg, v = periodic_targets(d)
    mk = d["marks"]
    e = np.pad(d["exc"].astype(np.float32), (PULSE // 2, PULSE // 2))
    P = np.stack([e[m:m + PULSE] for m in mk])
    w = np.hanning(PULSE)
    fq = np.fft.rfftfreq(PULSE, 1 / 24000)
    # the energy of what is not periodic (the whole pulse where unvoiced), per frequency bin, relative to unit white
    # noise under the same window: the noise added at synthesis is white noise scaled by its square root, so it has
    # exactly the energy, band by band, that the recording's excitation had
    EP = np.abs(np.fft.rfft(P * w)) ** 2
    ET = np.abs(np.fft.rfft(tg * w)) ** 2
    EN = np.where(v[:, None], np.maximum(EP - ET, 0), EP)        # what the steady pulse does not account for
    ref = np.sum(w ** 2)
    r = np.ones((len(mk), len(AP_BANDS)))
    for b, (lo, hi) in enumerate(AP_BANDS):
        k = (fq >= lo) & (fq < hi)
        r[:, b] = EN[:, k].mean(1) / ref
    T = len(d["feats"])
    fi = np.clip(np.round(mk / HOP).astype(int), 0, T - 1)
    ap = np.ones((T, len(AP_BANDS)))
    cnt = np.zeros(T)
    acc = np.zeros((T, len(AP_BANDS)))
    np.add.at(acc, fi, r); np.add.at(cnt, fi, 1)
    have = cnt > 0
    for b in range(len(AP_BANDS)):
        ap[:, b] = np.interp(np.arange(T), np.where(have)[0], acc[have, b] / cnt[have]) if have.any() else 1.0
    ap = np.clip(ap, 0, 8)
    k = np.array([0.25, 0.5, 0.25])            # light smoothing across frames
    for b in range(len(AP_BANDS)):
        ap[:, b] = np.convolve(np.pad(ap[:, b], 1, mode="edge"), k, mode="valid")
    return ap


def pulse_inputs(d, norm, sc):
    feats = (d["feats"] - norm[0]) / norm[1]
    T = len(feats)
    mk = d["marks"]
    fidx = np.clip(np.round(mk / HOP).astype(np.int64), 0, T - 1)
    pos = (mk - fidx * HOP) / HOP
    lf0 = (d["feats"][fidx, -1] - 7.0)
    vuv = d["feats"][fidx, 41]
    extra = np.stack([lf0, pos, vuv], -1).astype(np.float32)
    e = np.pad(d["exc"].astype(np.float32), (PULSE // 2, PULSE // 2))
    return feats.astype(np.float32), fidx, extra, e


def main():
    fdir, out = sys.argv[1], sys.argv[2]
    minutes = float(sys.argv[3]) if len(sys.argv) > 3 else 30
    train = load(fdir, "train")
    allf = np.concatenate([d["feats"] for d in train])
    norm = (allf.mean(0), allf.std(0) + 1e-3)
    alle = np.concatenate([d["exc"][::7].astype(np.float32) for d in train])
    sc = 0.9 / np.percentile(np.abs(alle), 99.9)
    print("utterances", len(train), "pulses", sum(len(d["marks"]) for d in train), "scale %.4f" % sc, flush=True)
    prep = [pulse_inputs(d, norm, sc) for d in train]
    MIXED = os.environ.get("MIXED") == "1"
    if MIXED:
        targ = [periodic_targets(d) for d in train]
    net = PulseNet(allf.shape[1])
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3)
    win = torch.hann_window(PULSE) * 0.8 + 0.2
    rng = np.random.default_rng(1)
    B = 12
    t0, step = time.time(), 0
    total = minutes * 60
    while time.time() - t0 < total:
        fb, ib, xb, yb, vb = [], [], [], [], []
        for _ in range(B):
            k = rng.integers(len(prep))
            feats, fidx, extra, e = prep[k]
            M = len(fidx)
            i0 = int(rng.integers(0, max(1, M - CHUNK)))
            sl = slice(i0, i0 + CHUNK)
            f_lo = max(0, fidx[sl].min() - 6); f_hi = min(len(feats), fidx[sl].max() + 7)
            fwin = feats[f_lo:f_hi]
            fi = fidx[sl] - f_lo
            mk = train[k]["marks"][sl]
            tg = (targ[k][0][sl] if MIXED else np.stack([e[m:m + PULSE] for m in mk])) * sc
            n = len(fi)
            if n < CHUNK:                                   # short recordings: repeat the last pulse
                fi = np.pad(fi, (0, CHUNK - n), mode="edge"); tg = np.pad(tg, ((0, CHUNK - n), (0, 0)), mode="edge")
                ex = np.pad(extra[sl], ((0, CHUNK - n), (0, 0)), mode="edge")
            else:
                ex = extra[sl]
            vv = targ[k][1][sl] if MIXED else np.ones(len(mk), bool)
            if len(vv) < CHUNK:
                vv = np.pad(vv, (0, CHUNK - len(vv)))
            vb.append(vv)
            fb.append(fwin); ib.append(fi); xb.append(ex); yb.append(np.clip(tg, -0.999, 0.999))
        L = max(len(f) for f in fb)
        fb = np.stack([np.pad(f, ((0, L - len(f)), (0, 0)), mode="edge") for f in fb])
        feats = torch.from_numpy(fb); fidx = torch.from_numpy(np.stack(ib)); extra = torch.from_numpy(np.stack(xb))
        tgt = torch.from_numpy(np.stack(yb).astype(np.float32))
        pred, _ = net(feats, fidx, extra)
        l1 = ((pred - tgt).abs() * win).mean()
        P = torch.fft.rfft(pred * torch.hann_window(PULSE)); Tg = torch.fft.rfft(tgt * torch.hann_window(PULSE))
        spec = (torch.log(P.abs() + 1e-3) - torch.log(Tg.abs() + 1e-3)).abs().mean()
        if MIXED:                       # only voiced pulses are learned; unvoiced sound is noise at synthesis
            vm = torch.from_numpy(np.stack(vb)).float()[..., None]
            l1 = ((pred - tgt).abs() * win * vm).sum() / (vm.sum() * PULSE + 1)
            spec = ((torch.log(P.abs() + 1e-3) - torch.log(Tg.abs() + 1e-3)).abs() * vm).sum() / (vm.sum() * P.shape[-1] + 1)
        loss = l1 + 0.1 * spec
        opt.zero_grad(); loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        for g_ in opt.param_groups:
            g_["lr"] = 1e-3 * (0.5 + 0.5 * np.cos(np.pi * min(1.0, (time.time() - t0) / total)))
        opt.step()
        step += 1
        if step % 200 == 0:
            print("step %d  %.0f s  l1 %.4f  spec %.3f" % (step, time.time() - t0, l1.item(), spec.item()), flush=True)
            torch.save({"net": net.state_dict(), "norm": norm, "sc": sc, "d_in": allf.shape[1], "mixed": MIXED}, out)
    torch.save({"net": net.state_dict(), "norm": norm, "sc": sc, "d_in": allf.shape[1], "mixed": MIXED}, out)
    print("saved", out, "after", step, "steps")




def noise_calibration(data):
    """Overlap-adding neighbouring pulses with half Hann windows loses up to 1.8 dB of whatever in them is not shared
    (fades of unrelated signals add in energy as w^2 + (1-w)^2). Per band, the factor on the voiced noise that puts
    the voiced excitation back at the recording's level, measured on training recordings."""
    import synth
    bands = ((0, 1000), (1000, 3000), (3000, 6000), (6000, 12000))
    EO = np.zeros(4); EV = np.zeros(4); EN = np.zeros(4)
    for d in data:
        n = len(d["x"]); tg, v = periodic_targets(d); ap5 = residual_aperiodicity(d, tg, v)
        vs = np.repeat(d["f0"] > 0, HOP)[:n]
        if vs.sum() < 1000:
            continue
        pe = synth.overlap_add(d["marks"][v], tg[v].astype(float), n)
        nz = synth.mixed_excitation(np.zeros(n), ap5, d["f0"], n) - synth.mixed_excitation(np.zeros(n), ap5 * 0, d["f0"], n)
        o = d["exc"].astype(float)
        f = np.fft.rfftfreq(n, 1 / 24000)
        for b, (lo, hi) in enumerate(bands):
            def band(x):
                X = np.fft.rfft(x); X[(f < lo) | (f >= hi)] = 0; return np.fft.irfft(X, n)[vs]
            EO[b] += (band(o) ** 2).sum(); EV[b] += (band(pe) ** 2).sum(); EN[b] += (band(nz) ** 2).sum()
    k = np.clip((EO - EV) / np.maximum(EN, 1e-9), 0.5, 4.0)
    return k, bands


def output_eq(data):
    """A fixed equalizer for the mixed-excitation output: per band, the recordings' energy over the copy-synthesis'
    (the noise is white within a band, the recorded excitation is not, so the filter lifts them differently)."""
    import synth
    bands = ((0, 1000), (1000, 3000), (3000, 6000), (6000, 12000))
    EO = np.zeros(4); EY = np.zeros(4)
    for d in data:
        n = len(d["x"]); tg, v = periodic_targets(d); ap5 = residual_aperiodicity(d, tg, v)
        y = synth.synthesize_mixed(d["feats"], d["a"], d["marks"][v], tg[v].astype(float), n, d["f0"], ap5)
        x = d["x"].astype(float) / 32767
        f = np.fft.rfftfreq(n, 1 / 24000)
        X = np.abs(np.fft.rfft(x)) ** 2; Y = np.abs(np.fft.rfft(y)) ** 2
        for b, (lo, hi) in enumerate(bands):
            k = (f >= lo) & (f < hi); EO[b] += X[k].sum(); EY[b] += Y[k].sum()
    return np.sqrt(EO / EY), bands


if __name__ == "__main__":
    main()
