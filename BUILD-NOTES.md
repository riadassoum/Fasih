# Build notes

How Fasih is put together, for anyone rebuilding or retraining it. The README explains what the add-on does; this file explains how its parts are made.

## Building the add-on

`addon_src/build_release.sh VERSION OUT.nvda-addon` builds the add-on from this repository alone: the built-in voices in `voices/`, the languages in `lang/Arabic` and `lang_fr/French`, the engine DLLs in `third_party/rhvoice-win-x64`, Rawi, the driver and the documentation (help pages generated from the READMEs). Set `FASIH_SHARP=1` to keep Sharpening patches when the voices have them. `tools/make_packs.py VERSION OUT` builds the downloadable packs of the voices present in `voices/` and writes `voices.json` for the whole catalogue: it starts from `tools/voices_catalogue.json` (the published catalogue), replaces the entries of the packs it built and carries every other voice forward, stops if a voice would leave the catalogue (`FASIH_DROP=Name` removes one on purpose) or an entry has no SHA-256, and a voice's version changes only when its files change. Commit `tools/voices_catalogue.json` and `tools/voice_versions.json` with each upload; `FASIH_DRY=1` leaves them as they are.

`tests/README.md` lists the tests: most need nothing built; the engine-dependent ones need `FASIH_TEST_RHVOICE_LIB` and `FASIH_TEST_ADDON`, and the full Rawi tests `RAWI_ORT_LIB` and `FASIH_ADDON_DIR`.

## Engine

RHVoice at the commit in `engine/RHVOICE_BASE_COMMIT` with seven patches, applied in this order by `unit/build_engine.sh` (each is made against the ones before it; CI applies them to a fresh checkout):

1. `rhvoice-portability.patch`: the old tclap headers' copy constructors written without `<T>`, which recent compilers refuse.
2. `rhvoice-world-vocoder.patch` (plus `engine/world`, copied to `src/core/world`): the WORLD vocoder, used by voices whose label format contains `WORLD`, and the modulation spectrum postfilter (when a voice has `ms_gain.txt` next to its `voice.data`, each mel-cepstral trajectory of a generation window is filtered in the modulation-frequency domain with those gains; `tools/ms_estimate.py` measures them).
3. `rhvoice-language-features.patch`: every phoneme property can be asked about as `ext_<property>` in a data-only language's labels.
4. `rhvoice-skip-bad-words.patch`: a word the rules cannot tokenize, pronounce or divide into syllables is left out instead of silencing the sentence, a sentence with no readable word is left out instead of silencing the message, and an invalid question pattern keeps the default sentence type.
5. `rhvoice-bilingual.patch`: a data-only language whose folder holds `en/cmulex.fst` reads Latin words with that English dictionary (Fasih's bilingual voices).
6. `rhvoice-question-intonation.patch`: question intonation for voices without a pitch key.
7. `rhvoice-compounds.patch`: a data-only language with `compound.txt` (German, Norwegian) reads a word missing from its lexicon as a compound when it can: prefixes, then lexicon words longest first joined by the listed linking letters, then a suffix, each piece with its lexicon pronunciation and stress.

`build_engine.sh` reapplies the patches on a clean tree whenever one of them changes, and stops when one does not apply.

The Windows DLLs are cross-compiled with zig 0.13 (clang for x86_64-windows-gnu, `pip install ziglang==0.13.0`), using small wrapper scripts as CMAKE_C_COMPILER and CMAKE_CXX_COMPILER (`tools/zig/zcc`, `zc++`), `-DWITH_DATA=OFF`, `-std=gnu++17` with the Boost submodules' include folders, and these libc++ switches for removed C++17/20 features: `-D_LIBCPP_ENABLE_CXX17_REMOVED_FEATURES -D_LIBCPP_ENABLE_CXX20_REMOVED_FEATURES -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION -D_LIBCPP_ENABLE_CXX20_REMOVED_NEGATORS -D_LIBCPP_ENABLE_CXX17_REMOVED_BINDERS -D_LIBCPP_ENABLE_CXX17_REMOVED_AUTO_PTR`. A Linux build of the same tree is what the training tools load (`RHVOICE_LIB`, `RHVOICE_LABELS`).

Every other native program the add-on ships has its recipe in the repository, all with zig 0.13: `unit/build_engine.sh "" windows` (RHVoice.dll, libRHVoice_core.dll, into `third_party/rhvoice-win-x64` by hand), `tools/build_trainer_tools.sh` (the trainer's label maker, encoder and usage tool, needs the Windows engine build and Opus), `addon_src/sapi/src/build.sh` (the SAPI5 DLLs), `addon_src/rawi_host/build.sh` (Rawi's native host) and `third_party/tashkeel_engine/scripts/build_windows_zig.sh` (Barq, an AVX2 build and a baseline build). `tools/release_manifest.py` writes the hashes of everything native into the add-on's `manifest-native.json`.

The Phonon runtime (`ptts_ffi.dll`) is Gradium's xn-ptts, MIT or Apache-2.0, and is built with Rust rather than zig: `addon_src/phonon_host/build_runtime.sh [WORK_DIR]` (Git Bash on Windows, rustup with the MSVC toolchain) checks out the pinned commit, builds it with the flags of Gradium's own Windows release (x86-64-v3, static C runtime) and writes the DLL with its SHA-256 for the catalogue. The commit is pinned so every build is the same engine; builds older than 2026-12 hand over the first frames one by one and then in batches, which breaks short words at a fast rate. The DLL needs a processor with AVX2.

- the unit-selection backend for premium (concatenative) voices, in `unit/src` and applied by `unit/build_engine.sh`, which also builds sonic and Opus into the core: a voice folder with `units.bin` is a unit voice. See `unit/README.md` for how they are trained and packed.

## Languages

- `lang/`: the Arabic data-only language. `gen_foma.py` and `gen_rest.py` write the foma sources; `build_lang.sh` compiles them with foma and RHVoice's `att2bin` and `dtree2bin` (set `RH` to an RHVoice source checkout).
- `lang/pitch-mod-ar.tree`: the intonation rules of the compact voices (a question rises on its last syllable; an exclamation peaks on its last stressed vowel and falls to the end). `lang/build_pitch_mod.sh` compiles it with `dtree2bin` into `pitch-mod.dt` for Arabic, ArabicEnglish and English (`lang/English/pitch-mod.dt`, which `build_release.sh` adds to RHVoice's English); set `RH` as above.
- `lang_fr/`: the French language. `gen_fr.py` turns the ipa-dict lexicon (fetched by `build_lang.sh` when missing) and the letter-to-sound rules into foma sources; `build_lang.sh` compiles them the same way.
- `scripts/ar_prep.py` and `scripts/fr_prep.py` prepare text identically in training and in the add-on (wasl marks for Arabic; liaison, numbers and abbreviations for French).

## Training a voice

`tools/new_voice.sh ROOT CORPUS` trains one voice. `CORPUS` holds `wav/` (24 kHz) and `text.tsv` (id, duration, text). Every stage is resumable; run the same command again after an interruption.

1. Labels (`make_ssml.py`, RHVoice's label maker), features (`feats.py`: WORLD F0, mel-cepstrum, aperiodicity; `feats2.py`: 40 coefficients).
2. Alignment (`align.py`), full-context labels (`full_labels.py`), statistics and decision trees (`train.py stats`, `train.py trees`), realignment, larger trees.
3. Duration cap, separate pause tree, cleaned pitch statistics, pitch trees, and a calibration of spectral detail against held-out recordings (`calib.sh`).
4. `train.py write OUT/voice.data` writes the voice. Options (environment variables) set the speaking rate, level, tone filter, the heavy lam of الله and other corrections; `tools/VOICE-SETTINGS.md` lists the values used for each voice.

For another language set `RHV_LANG`, `RHV_LANG_DIR`, `RHV_DATA`, and `RHV_F0_MIN`/`RHV_F0_MAX` for the voice's pitch range.

`tools/freeze_stats.py` keeps only the statistics a finished voice needs to be written again. `tools/hts_edit.py` and `tools/prebuilt.py` match a voice delivered already built (rate, level, tone) without its training data.

## German, Norwegian and Turkish (2.2)

`lang_more/build_lang.sh de|nb|tr OUT` builds one of these data-only languages (lexicon, rules, compounds, syllables, numbers) from `lang_more/<code>.py`, fetching its pronunciation sources into `build/lexsrc`; `lang_more/README.md` lists them with their licences. `tools/make_lang_packs.py OUT` builds the three as downloads (`Fasih-language-<Name>.zip`) and keeps their catalogue entries in `tools/voice_versions.json`, so `make_packs.py` lists them in `voices.json`. Their text front ends are `scripts/de_prep.py`, `nb_prep.py` and `tr_prep.py`. `lang_more/eval_engine.py LANGDIR HELDOUT N` measures the engine's reading of held-out lexicon words.
