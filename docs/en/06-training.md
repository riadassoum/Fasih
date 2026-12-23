# Training voices

The easiest way is the voice trainer in NVDA: in the Tools menu, choose Fasih, then Train a voice. A few explained steps ask for the language (Arabic, English, French, Arabic and English in one bilingual voice, or German, Norwegian and Turkish once their language is installed from Download voices), the quality, the speaker's gender and the recordings. It finds out by itself which text belongs to which recording, runs on Windows itself with no WSL and no administrator rights, and the first time downloads its own copy of Python and the libraries (about 120 MB). It shows the stage, the progress and the time left, can be stopped and continued even days later, and goes on if you close NVDA; then you listen to the voice, install it, or send it to become an official voice. It runs the same steps explained in this chapter.

Anyone can also train a compact or a premium voice from the same recordings with the scripts, with one command for each kind. The scripts work from a fresh copy of the repository alone.

| | Compact | Premium |
|---|---|---|
| How it speaks | statistical models (HTS) and the WORLD vocoder | real recorded speech, chosen and joined |
| Size | a few megabytes (2.5 to 28) | about 20 MB per hour of recordings |
| Recordings needed | two hours or more | five hours or more, ten is better |
| Neural parts | none | none |
| Script | `train_compact_voice.sh` | `train_premium_voice.sh` |

## 1. The corpus

Both scripts take the same folder:

- `metadata.csv`: one line per recording, in the form `id|text`.
- `wavs/id.wav`: the recordings, mono, at any sample rate.

An example of `metadata.csv`:

```
0001|بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ.
0002|كَانَتِ الشَّمْسُ تَمِيلُ نَحْوَ الْغُرُوبِ.
```

Important conditions:

- One speaker, recorded consistently: the same microphone, the same room, the same level.
- Arabic text must be **fully diacritized**, and must match what was really said. Fasih's numbered recording script is already diacritized, and recordings of it work as they are. To diacritize a text that is not, use Diacritize text in Fasih and then check the result, because every mistake in the diacritics becomes a mistake in the voice.
- Avoid digits, symbols and unusual quotation marks in the text: write numbers as words.
- Each recording is one or two sentences, between about two and fifteen seconds, with no long silence at its start or end.

## 2. Setting up (once)

On Linux (Ubuntu or similar), with git, cmake, a C++ compiler and Python 3, install the Python libraries:

```
pip install numpy scipy scikit-learn numba pyworld pysptk soundfile soxr
```

Then, from the root of your copy of the repository:

```
git clone https://github.com/riadassoum/Fasih
cd Fasih
bash unit/build_engine.sh
```

This fetches RHVoice at the commit Fasih is built on, with the parts it needs, and the Opus 1.5.2 library, into the `build` folder inside the repository, and builds the engine, the label maker and the premium voice tools there. The training scripts find everything in that folder by themselves, so there is no path to set.

The scripts are for Linux. On Windows use the trainer in NVDA, which runs the same steps without WSL.

## 3. Training

```
./train_compact_voice.sh Name /path/to/corpus ~/work/name-compact Arabic male
./train_premium_voice.sh Name /path/to/corpus ~/work/name-premium Arabic male
```

- `Name`: the voice's name in Latin letters, as it will appear in NVDA.
- The second argument: the corpus folder.
- The third argument: a working folder, where everything is written.
- The language: `Arabic` (the default), `English` or `French`, and with the compact voice script also `EnglishGB` (British) and `ArabicEnglish` (a bilingual voice). German, Norwegian and Turkish are trained with NVDA's trainer.
- The gender: `male` (the default) or `female`.

Useful variables:

- `RHV_F0_MIN` and `RHV_F0_MAX`: the speaker's pitch range in hertz (60 to 400 by default). For a low male voice use 60 to 300, and for a female voice 100 to 500, for example.

Every stage can be resumed: if training is interrupted, run the same command again and it goes on where it stopped. A compact voice needs many hours of computing for a full corpus, and a premium voice of ten hours needs one to two hours on two cores.

### What happens in compact training

1. The recordings are converted to 24 kHz, and `text.tsv` is written.
2. Labels are made with Fasih's Arabic language, and features are extracted (WORLD's pitch, spectrum and breath, with 40 coefficients for the spectrum).
3. Alignment with five states and pauses, full-context labels, statistics and decision trees with the MDL criterion, then alignment again with context-dependent models, and larger trees.
4. A cap on durations, a separate tree for pauses, cleaned pitch statistics, pitch trees, and calibration of the spectral detail on held-out recordings.
5. The voice is written the way Fasih's voices ship: `variants/base.data` with the breath and consonant repair patches, `gain.txt`, and the modulation filter `ms_gain.txt` measured on the recordings. This filter does not touch the loudness, and training stops with an error if the voice being measured does not speak.

The voice comes out in `~/work/name-compact/voice/Name`. While it is written you can set `RHV_LEVEL_DB` (loudness in dB), `RHV_DUR_SCALE` (pace, below 1 is faster) and `RHV_EQ_MC` (a tone filter from `tools/eq_match.py`). After training, `tools/adjust_voice.py` changes the loudness and pace without training again.

### What happens in premium training

1. Conversion to 24 kHz, labels and features.
2. Alignment with Fasih's own aligner (`scripts/align.py`), and full-context labels.
3. The unit database (`unit/build_units.py`), the pitch marks, and the duration, pitch and spectrum models with the quality cost (`unit/build_models.py`).
4. The recordings are compressed with Opus at 48 kbit/s (`fasih-us-encode`), then made smaller without loss (`unit/compact_voice.py`).

The voice comes out in `~/work/name-premium/voice/Name`. The files `audio.pcm` and `unit_labels.txt` are needed only to build it again, and do not go into the packs.

## 4. Two optional steps for a premium voice

```
bash unit/prune_voice.sh ~/work/name-premium Name
python3 unit/match_voice.py premium.wav compact.wav ~/work/name-premium/voice/Name
```

- `prune_voice.sh`: the voice speaks every sentence of its corpus without that sentence's own recording, and then the units it never chooses and the audio no remaining unit reaches are removed, with no audible difference. The published voices became a quarter to a third smaller this way. It keeps a copy of the original as `units.bin.unpruned` and `audio.opa.unpruned`.
- `match_voice.py`: gives the premium voice the pace, loudness and tone of a compact voice, from two recordings of the two voices reading the same text with default settings. It writes `rate` and `level_db` in `weights.txt`, and the tone filter `eq.txt`.

## 5. Trying the voice in NVDA

Make a pack (next section), then in the Tools menu choose Fasih, Install a voice from a file, restart NVDA, and choose the voice in Speech settings.

To put a compact voice in the add-on itself, copy its folder to `voices/Name` and build the add-on (see [Building](07-building.md)).

## 6. Making a voice pack and publishing it

- A compact voice: `FASIH_ONLY=Name python3 tools/make_packs.py VERSION OUTDIR` (with the voice in `voices/Name`).
- A premium voice: `FASIH_ONLY="Name," FASIH_PREMIUM="$HOME/work/name-premium/voice/Name" python3 tools/make_packs.py VERSION OUTDIR`. For several voices, separate their folders with a colon `:`.

`make_packs.py` writes the packs and their list, `voices.json`. Upload everything in OUTDIR to the "voices" release of the repository, and the voice appears in Download voices. A premium voice's folder can hold an `about.txt` file (`name_ar=` and `description=` for the list) and a `NOTICE.md` file for its pack. The Arabic and French descriptions of the voices are in `tools/voice_descriptions_ar.json` and `tools/voice_descriptions_fr.json`. Put the sample in `samples_online/Name.wav` before making the pack, so that Listen works.

## 7. Other languages

Both scripts work with `English` (RHVoice's English language, as for Evan and Bdl) and `French` (Fasih's French language). For a bilingual voice see [BILINGUAL.md](../BILINGUAL.md); the bilingual recording script is in `tools/bilingual_script/`. German, Norwegian and Turkish are built with `lang_more/build_lang.sh`. The context features are read from each language's `labelling.xml`, so nothing else changes. With an Arabic premium voice and an English premium voice, RHVoice moves between them by script, as Fasih does.

## Solving training problems

- **"run unit/build_engine.sh first"**: the engine has not been built in `build/` yet. Run `bash unit/build_engine.sh`.
- **Errors in the labels, or the label maker stops**: usually unfamiliar symbols in the text (digits, « » quotation marks, Latin letters). Clean the text.
- **A voice that speaks wrongly or stutters**: check that the text matches the recording and that its diacritics are right; these matter most for quality.
- **Broken pitch or octave jumps**: set `RHV_F0_MIN` and `RHV_F0_MAX` to the speaker's range.
- **"was measured on a silent voice: delete it and calibrate again"**: a compact training folder started with an older version of the script. Delete `train/work/train2v2/vratio.npy` from the working folder and run the same command again.
- **The disk fills up**: the features take a lot of space during training, and are deleted at the end of compact training.
