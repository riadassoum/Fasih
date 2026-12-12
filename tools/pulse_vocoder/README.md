# Pulse vocoder prototype

A test of the vocoder design described in PlanetBlindTech's G22 study, trained only on a Fasih voice's own recordings. Speech is rebuilt from a 40th-order all-pole filter, a frame gain and an excitation; the excitation is made of 512-sample pulses, one per glottal closure where the voice is voiced and one every 60 to 120 samples where it is not. The pulses are joined with half Hann windows. A small network (about 1.4 million weights) makes each pulse from the frame's features, running once per pulse rather than once per sample.

1. `extract.py VOICE_DIR OUT_DIR N_TRAIN N_TEST` measures the features (gain, 40 line spectral pairs, voicing, aperiodicity, F0), the LPC residual and the pulse instants of a Premium voice's recordings (run `unit/bin/fasih-us-decode VOICE_DIR` first).
2. `synth.py` holds the signal processing; run on one feature file, it is the copy-synthesis check: the recording rebuilt from its own pulses.
3. `train.py FEATURE_DIR MODEL [MINUTES]` trains the pulse network (Hann-weighted L1 plus a log-spectrum loss).
4. `vocode.py FEATURE_DIR MODEL OUT_DIR` writes original, oracle and network versions of the held-out recordings.

First result (Khaled, 300 recordings, about 1.2 hours; 45 minutes of training on two CPU cores): copy-synthesis 1.09 dB log-spectral distance from the recordings, the network 6.75 dB; band levels within 1.3 dB of the recordings, voiced harmonics a little noisier (spectral flatness 0.038 against 0.026); 33 times faster than real time in Python. The front end (durations, pitch and spectrum from text) is the next step.

## Second recipe (MIXED=1)

The first network's vowels were noisy above 3 kHz (spectral flatness 0.369 against 0.275 in the recordings): it was trying to reproduce noise that differs from one period to the next, and what it made sounded like hiss. The second recipe splits the excitation the way the G22 features suggest:

- the network learns only the steady pulse of voiced sounds: each target is the weighted mean of a pulse and its two neighbours on each side, so it no longer chases noise;
- the noise is added at synthesis, white noise scaled band by band (0-1, 1-2, 2-4, 4-6, 6-12 kHz) to the measured energy of what the steady pulse does not account for (`train.residual_aperiodicity`), all of the excitation where unvoiced;
- the pulse instants come from the F0 track, as they will in text-to-speech, not from the recording's glottal closures, so their spacing follows the pitch smoothly;
- two fixed calibrations measured on training recordings (`noise_calibration`, `output_eq`) put each band back at the recordings' level.

Khaled, same 300 recordings, 45 minutes of training: voiced flatness 3-8 kHz 0.288 (recordings 0.275, first recipe 0.369), 0-3 kHz 0.033 (0.026, first recipe 0.038); every band within 1.3 dB of the recordings; 28 times faster than real time in Python. (The log-spectral distance is no longer a fair measure here: random noise never matches the recording's noise sample by sample.)
