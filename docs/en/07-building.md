# Building the add-on and the engine, and releasing

## Building the add-on file

```
bash addon_src/build_release.sh 3.1 Fasih-3.1.nvda-addon
```

This builds the add-on from the repository alone, with nothing installed but bash, python3 and zip: the bundled voices in `voices/`, the languages in `lang/Arabic`, `lang/ArabicEnglish`, `lang_fr/French` and `lang_en_gb/EnglishGB`, the engine libraries in `third_party/rhvoice-win-x64`, Rawi and Barq, the driver, the trainer, the translations, and the help pages (made from `README.md` for English and from `addon_src/doc/ar/readme.md` and `addon_src/doc/fr/readme.md`). Set `FASIH_SHARP=1` to keep the Sharpening patches when the voices have them.

The version number is the first argument, and is written in `manifest.ini`.

## Building the engine

### For Linux (for training and testing)

```
bash unit/build_engine.sh
```

It fetches RHVoice at `engine/RHVOICE_BASE_COMMIT` with the submodules it needs (Boost, Sonic and the CMake tools), and Opus 1.5.2, into `build/`, applies Fasih's changes, and builds:

- `build/rhvoice/b/src/lib/libRHVoice.so` and the core library: the engine that the training and measuring tools load.
- `build/rhvoice/b/src/utils/RHVoice-make-hts-labels`: the label maker.
- `unit/bin/`: the premium voice tools: `fasih-us-cli` (a test client), `fasih-us-encode` and `fasih-us-decode` (compressing with Opus and back), `fasih-us-usage` (for making a voice smaller) and `fasih-us-learn` (for learning the join network).

Another copy of RHVoice can be used by giving its path: `bash unit/build_engine.sh /path/to/rhvoice linux`.

### For Windows (for the add-on's libraries)

```
pip install ziglang==0.13.0
bash unit/build_engine.sh "" windows
cp build/rhvoice/bw/src/lib/libRHVoice.dll third_party/rhvoice-win-x64/RHVoice.dll
cp build/rhvoice/bw/src/core/libRHVoice_core.dll third_party/rhvoice-win-x64/
```

The Windows libraries are cross-compiled from Linux with the zig compiler (clang for x86_64-windows-gnu). Because zig's linker ignores exporting all symbols, the script writes a `core.def` file with all the core's symbols: functions as functions, and data (virtual function tables and static variables) marked DATA. This distinction is necessary: when data was exported as functions, all speech on Windows failed in the first 2.0 build before it was published, so do not change it.

### Testing the Windows libraries without Windows

The libraries can run under Wine 11 (from WineHQ's repository; Wine 9 in Ubuntu 24.04 does not work in some environments): build a small C program that calls `RHVoice_new_tts_engine`, then `RHVoice_new_message`, then `RHVoice_speak`, with zig's compiler (`python3 -m ziglang cc -target x86_64-windows-gnu`), and run it with `wine`. Pass the Arabic text in a file, not on the command line, because command-line arguments on Windows are not UTF-8. This is how I checked that the Windows sound matches the Linux sound sample by sample.

### The helper programs

Every native program the add-on ships has its recipe in the repository, all with zig 0.13: `tools/build_trainer_tools.sh` (the trainer's tools; it needs the Windows engine build and Opus), `addon_src/sapi/src/build.sh` (the SAPI5 libraries), `addon_src/rawi_host/build.sh`, `addon_src/neural_host/build.sh` and `addon_src/phonon_host/build.sh`, `addon_src/audio/src/build.sh` (MP3 and Opus), and `third_party/tashkeel_engine/scripts/build_windows_zig.sh` (Barq). `tools/release_manifest.py` writes the checksums of all the native files in `manifest-native.json` inside the add-on. The details are in `BUILD-NOTES.md`.

## The languages

- Arabic: `lang/build_lang.sh` generates the language again from its generators. It needs foma, RHVoice's tools `att2bin` and `dtree2bin`, and a copy of RHVoice (by default `build/rhvoice`, which `build_engine.sh` fetches).
- French: `lang_fr/build_lang.sh` in the same way; it fetches the sources of its lexicon when they are missing.
- Bilingual voices: `lang/build_bilingual.sh`.
- German, Norwegian and Turkish: `lang_more/build_lang.sh de|nb|tr OUT`, then `tools/make_lang_packs.py OUT` for their packs.
- The English lexicon, the French lexicon and the model for words with two readings: `tools/lexicons`.

## The tests

```
python3 tests/test_arabic.py
```

This is one of the test files; `tests/README.md` lists them all, and each is run with `python3 tests/NAME.py`. Most need nothing built; those that need the engine need `FASIH_TEST_RHVOICE_LIB` and `FASIH_TEST_ADDON`, and the full Rawi tests need `RAWI_ORT_LIB` and `FASIH_ADDON_DIR`.

## Translating the add-on

The interface is available in English, Arabic and French. To add a language: copy `addon_src/locale/fr/LC_MESSAGES/nvda.po` to your language's folder and translate it, make `nvda.mo` from it (with msgfmt or Babel), translate the `manifest.ini` beside it, translate the help page into `addon_src/doc/<language>/readme.md`, and add its line to `build_release.sh`. `tests/test_translations.py` checks that every text is translated, that the variables between braces are still there, and that the keyboard shortcuts are kept. The descriptions of the voices in each language are in `tools/voice_descriptions_<language>.json`.

## Publishing a version

1. Update `CHANGELOG.md`: only the changes a user notices, since the last public version.
2. Build the add-on with `build_release.sh` and the new number.
3. Create a release on GitHub with the tag `v` and the number (such as `v3.1`) and upload the `.nvda-addon` file. Check for updates in Fasih reads the latest release there, and checks the size and the checksum.
4. For voices: upload the packs and samples to the "voices" release, then `voices.json` last, so that no voice is offered before it is there. `make_packs.py` starts from the published catalogue (`tools/voices_catalogue.json`) and keeps every voice it did not build; it stops if a voice would disappear from the catalogue or an entry has no SHA-256. A voice's version number changes only when its files change, so no update is offered for a voice that did not change. Commit `tools/voices_catalogue.json` and `tools/voice_versions.json` with every upload.

## Other helper files in `tools/`

| Tool | What it does |
|---|---|
| `new_voice.sh`, `pipeline.sh` | The full stages of compact voice training (called by `train_compact_voice.sh`) |
| `calib.sh` | Calibrates the spectral detail on held-out recordings |
| `ms_estimate.py` | Measures a voice's modulation filter |
| `eq_match.py` | A tone filter that brings a voice closer to reference voices |
| `adjust_voice.py` | Changes a compact voice's loudness and pace after training |
| `eval_voice.py`, `latency.py` | Generate the same passage with each voice, and measure the time before speech starts |
| `make_packs.py` | Makes the voice packs and `voices.json` |
| `freeze_stats.py` | Keeps only the statistics needed to write a voice again |
| `hts_edit.py`, `prebuilt.py` | Match a finished voice (pace, loudness, tone) without its training data |
| `rawi_ft/` | Tunes Rawi on Fasih's texts (`RAWI_FT_DIR` sets the working folder) |
| `lexicons/` | Builds the English and French lexicons and the model for words with two readings |
| `build_trainer_tools.sh` | The trainer's Windows tools |
| `make_lang_packs.py` | The language packs (German, Norwegian and Turkish) |
| `bi_corpus.py`, `bilingual_script/` | The bilingual recording script and its tools |
| `release_manifest.py` | The checksums of the add-on's native files |
