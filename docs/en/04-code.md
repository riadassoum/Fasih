# The repository and the code

## Map of the repository

| Folder or file | What it holds |
|---|---|
| `addon_src/` | The source of the NVDA add-on: the synthesizer driver, the tool windows, the Arabic text path, the helper programs, the voice trainer, the translations and the script that builds the add-on |
| `voices/` | The voices bundled with the add-on (Aseel, Riad and Elise), each with its base file and patches |
| `samples_online/` | The voice samples that are uploaded to the releases page |
| `lang/` | The Arabic language for RHVoice and the Arabic-English language of the bilingual voices, their generators, and the additions to English |
| `lang_fr/` | The French language for RHVoice and its generators |
| `lang_en_gb/` | British English (for Arthur) |
| `lang_more/` | German, Norwegian and Turkish |
| `engine/` | Fasih's changes to RHVoice (patches and the WORLD sources) and the commit they are made on |
| `unit/` | The premium voices' engine (unit selection), the tools that train and shrink them, and the script that builds the engine |
| `scripts/` | The stages of compact voice training: feature extraction, alignment, labels and training; also the text front end of each language (`ar_prep.py`, `fr_prep.py`, `en_prep.py` and others) and `quran_prep.py` |
| `tools/` | Helper tools: the full training stages, calibration, making voice packs, adjusting voices, measuring |
| `third_party/` | What is packaged from other projects: RHVoice's Windows libraries, Bdl, the Rawi model, Barq, the MP3 and Opus encoder, and the trainer's Windows tools |
| `tests/` | All the tests, listed in `tests/README.md` |
| `docs/` | This documentation in English, Arabic and French, and `BILINGUAL.md` about bilingual voices |
| `train_compact_voice.sh` | Trains a compact voice with one command |
| `train_premium_voice.sh` | Trains a premium voice with one command |
| `TRAINING.md`, `BUILD-NOTES.md`, `unit/README.md`, `tools/VOICE-SETTINGS.md` | Detailed technical notes, in English |
| `CHANGELOG.md` | What changed in each version |

## The add-on (`addon_src/`)

- `synthDrivers/fasih/__init__.py`: the synthesizer driver. It loads RHVoice's libraries (`RHVoice.dll` and `libRHVoice_core.dll`) through ctypes, defines the voice settings, splits the text by script, sends each part to the right voice, and plays the sound through NVDA's player. It also writes the compact voices' files when NVDA starts: each voice comes with a base file `base.data` and small patches, from which the driver writes the `voice.data` that matches the Breathiness and Consonant repair settings you chose (`_apply_quality` and `_write_voice`).
- `synthDrivers/fasih/` also holds: `convert.py` and `book_text.py` (turning books and text into audio), `neural.py`, `phonon.py` and `cadence.py` (the optional voices), `symbol_names.py` (symbol names in the voice's language) and `audio_out.py`.
- `arabic_pipeline.py`: the Arabic text path: numbers, dates and currencies, the pronunciation dictionary, diacritization, hamzat al-wasl marks, pausal endings, and merging the user's own harakat.
- `arabic/ar_tashkeel.py` and `arabic/ar_g2p.py`: Arabic modules from ClaritySynth (diacritization, and letters to sounds).
- `pbt/`: what I took from PlanetBlindTech's rhvoice-arabic with their blessing: the default pronunciation dictionary, the user dictionary, emoji names, text normalization and the audio filter.
- `loudness.py`: loudness balancing and the look-ahead limiter.
- `rawi_host/`: Rawi's native engine, which I wrote in C, without onnxruntime (`rawi_native.c`): the library NVDA loads (`rawi.dll`) and, for when it cannot be loaded, the same engine as a helper program (`rawi_host.exe`).
- `neural_host/`, `phonon_host/` and `tiny_host/`: the helper programs for neural, Phonon and Tiny-voca voices. The engines and models themselves are optional downloads.
- `sapi/`: Fasih's voices in other programs: the SAPI5 libraries (64-bit and 32-bit) and the program that runs the synthesizer for them.
- `trainer/`: the voice trainer on Windows.
- `audio/` and `sonic/`: the MP3 and Opus encoder for Convert text to audio, and the sonic library.
- `globalPlugins/fasihVoices.py`: the Fasih menu in NVDA's Tools: downloading and installing voices (rebuilding the unit table of premium voices at install), voice networks, the pronunciation dictionary, diacritizing text, converting text to audio, the windows of the optional voices, and checking for updates.
- `installTasks.py`: what happens at install and removal.
- `eq/` and `ms/`: the tone filters and modulation filters of each voice.
- `samples/`: samples of the older voices. They no longer ship with the add-on: Listen plays the sample from the releases page (`sampleUrl` in `voices.json`).
- `locale/`: the translations of the interface (Arabic and French).
- `doc/ar/readme.md` and `doc/fr/readme.md`: the Arabic and French help pages inside the add-on; the English one is made from the `README.md` at the root of the repository.
- `build_release.sh`: builds the add-on file from the repository alone (see [Building](07-building.md)).

## The journey of a text from NVDA to sound

1. NVDA sends the driver a speech sequence: text, marks, and changes of language and pitch.
2. The driver splits the text into sentences and groups, then by script: Arabic on one side, everything else on the other.
3. The Arabic part goes through the Arabic text path: normalization, then the pronunciation dictionary, then diacritization with the chosen diacritizer (Rawi in its helper program, Barq inside NVDA, or both), keeping the user's harakat, then the rules for pauses and case endings.
4. The driver sends each part to RHVoice with the name of the voice (Arabic or secondary) and the rate, pitch and volume.
5. Inside RHVoice, the language rules turn the text into sounds with their full context (HTS labels), and the compact or premium voice then generates the wave (see [The engine](05-engine.md)).
6. The wave comes back to the driver piece by piece; it trims the first silence, balances the loudness and plays it at once, so speech starts before the utterance is complete.

## The Arabic language for RHVoice (`lang/`)

It is a "data-only" language: no code, only foma rules and tables that RHVoice reads. `gen_foma.py` and `gen_rest.py` write the foma sources, and `build_lang.sh` compiles them with foma and RHVoice's own tools `att2bin` and `dtree2bin`. The rules cover the shadda, sun and moon letters, hamzat al-wasl in connected speech, tanween, ta marbuta, long vowels including the hidden ones, Classical stress, and word classes. `labelling.xml` defines the context features the models see.

The language of the bilingual voices (ArabicEnglish) is the same Arabic with the English sounds and dictionary added, so the voice reads a mixed sentence in one breath. It is described in [BILINGUAL.md](../BILINGUAL.md).

The French language (`lang_fr/`) is built the same way around a pronunciation lexicon of about 369,000 words, with spelling rules for the words it lacks, elision, numbers, syllables and stress. `scripts/ar_prep.py` and `scripts/fr_prep.py` prepare the text in the same way in training and in the add-on.

## The tests

`tests/test_arabic.py` tests pausal endings, hamzat al-wasl, helping vowels, merging the user's harakat, splitting text by script, and the full path when Rawi is available. To run it:

```
python3 tests/test_arabic.py
```

The full Rawi tests also need `RAWI_ORT_LIB` (an ONNX Runtime library, only to compare against in the test) and `FASIH_ADDON_DIR` (a built driver folder). This is one of the test files; `tests/README.md` lists them all with what each needs.
