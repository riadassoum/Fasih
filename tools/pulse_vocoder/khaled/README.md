# Khaled: pulse vocoder models (work in progress)

Trained on Khaled's recordings with the scripts in the folder above.

- `khaled_pulse.pt`: first recipe (pulses only), log in `train_pulse.log`, samples in `samples_pulse/`.
- `khaled_mixed.pt`: second recipe (steady pulses plus measured noise, pulse instants from F0), log in `train_mixed.log`, samples in `samples_mixed/`.

Each sample comes three ways: `1-original` (the recording), `2-oracle` (the vocoder from the recording's own features) and `3-network` (the trained network). The recordings and the features made from them (about 2 GB) are not kept here.
