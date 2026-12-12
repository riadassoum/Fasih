# Pulse vocoder prototype

A test of the vocoder design described in PlanetBlindTech's G22 study, trained only on a Fasih voice's own recordings. Speech is rebuilt from a 40th-order all-pole filter, a frame gain and an excitation; the excitation is made of 512-sample pulses, one per glottal closure where the voice is voiced and one every 60 to 120 samples where it is not. The pulses are joined with half Hann windows. A small network (about 1.4 million weights) makes each pulse from the frame's features, running once per pulse rather than once per sample.

1. `extract.py VOICE_DIR OUT_DIR N_TRAIN N_TEST` measures the features (gain, 40 line spectral pairs, voicing, aperiodicity, F0), the LPC residual and the pulse instants of a Premium voice's recordings (run `unit/bin/fasih-us-decode VOICE_DIR` first).
2. `synth.py` holds the signal processing; run on one feature file, it is the copy-synthesis check: the recording rebuilt from its own pulses.
3. `train.py FEATURE_DIR MODEL [MINUTES]` trains the pulse network (Hann-weighted L1 plus a log-spectrum loss).
4. `vocode.py FEATURE_DIR MODEL OUT_DIR` writes original, oracle and network versions of the held-out recordings.

First result (Khaled, 300 recordings, about 1.2 hours; 45 minutes of training on two CPU cores): copy-synthesis 1.09 dB log-spectral distance from the recordings, the network 6.75 dB; band levels within 1.3 dB of the recordings, voiced harmonics a little noisier (spectral flatness 0.038 against 0.026); 33 times faster than real time in Python. The front end (durations, pitch and spectrum from text) is the next step.
