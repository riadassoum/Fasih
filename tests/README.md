# Fasih's tests

Every file runs on its own with `python3 tests/NAME.py`, prints one line per check, and exits non-zero when a check fails. GitHub runs them all (`.github/workflows/tests.yml`); `windows_smoke.py` is run by hand on Windows.

Needing nothing built:

- `test_arabic.py`: the Arabic text pipeline (waqf, hamzat al-wasl, helping vowels, your own harakat, numbers and Latin islands, script splitting), the driver's text steps and parts of the download window. The full Rawi checks also need `RAWI_ORT_LIB` (an ONNX Runtime library) and `FASIH_ADDON_DIR` (a built driver folder).
- `test_language_data.py`: the shipped language data (numbers, spelling, keys, the Arabic and bilingual pronunciation, English words in bilingual voices) and no loop that reads nothing.
- `test_french.py`: the French front end against its lexicon.
- `test_more_langs.py`: German, Norwegian and Turkish front ends (engine readings when those languages are built).
- `test_audio_marks.py`: index marks never cut the wave.
- `test_trainer.py`: the voice trainer.
- `test_neural.py`: neural voices are offered only once downloaded.
- `test_cadence.py`: Cadence Pulse's catalogue and text (speaking needs `FASIH_TEST_CADENCE` and `FASIH_CADENCE_LIB`).
- `test_updates.py`: version order and the checks on a downloaded update.
- `test_sapi_elevated.py`: the administrator step of Fasih in other programs installs only what was checked.
- `test_catalogue.py`: the voice catalogue keeps every published voice and every entry has a SHA-256.
- `test_spoken_progress.py`: progress is said during downloads and conversions; Install asks first.
- `test_voice_patch.py`: a damaged voice pack patch is refused.

Needing the Linux engine (`bash unit/build_engine.sh`) and a built add-on (`bash addon_src/build_release.sh ci build/Fasih-ci.nvda-addon`, unzipped into `build/x`), with `FASIH_TEST_RHVOICE_LIB=$PWD/build/rhvoice/b/src/lib/libRHVoice.so FASIH_TEST_ADDON=$PWD/build/x`; without them they say they skip:

- `test_sapi.py`: speech through the SAPI5 host.
- `test_convert.py`: Convert text to audio (books, documents, WAV, MP3 and Opus with `libfasih_audio.so`).
- `test_neural_fallback.py`: a neural or Cadence Pulse voice that cannot start falls back to an installed voice.
- `test_cadence_driver.py`: the Cadence Pulse driver (also needs the Cadence variables above).
- `test_engine_safe.py build/x/synthDrivers/fasih`: nothing that silences the engine leaves the text pipeline.

Needing the Linux engine build and a premium voice's data folder (`FASIH_TEST_PREMIUM=path/to/voice/data`, the folder with `units.bin`); without it it says it skips:

- `test_premium_select.py`: no removed unit is offered as a candidate, a rare context keeps its own units next to the wide sample, and reading the recordings does not depend on what was read before.

On Windows: `python tests\windows_smoke.py "%APPDATA%\nvda\addons\fasih"` makes every installed voice speak through the shipped native files.
