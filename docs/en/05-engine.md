# The engine, and how the voices speak

## RHVoice and Fasih's changes

Fasih is built on RHVoice (by Olga Yakovleva and contributors, LGPL) at the commit recorded in `engine/RHVOICE_BASE_COMMIT`, with these changes:

- **The WORLD vocoder** (by Masanori Morise, BSD), in `engine/rhvoice-world-vocoder.patch` with its sources in `engine/world`. It is used by voices whose label format contains `WORLD`. It generates breath noise pulse by pulse, as in a real voice.
- **The modulation spectrum postfilter**: when a voice has an `ms_gain.txt` file next to its `voice.data`, the trajectories of the spectral coefficients are filtered in the modulation-frequency domain with those gains, so the voice gets back part of its natural movement. `tools/ms_estimate.py` measures them from the voice's recordings.
- **Language features** (`rhvoice-language-features.patch`): every phonetic property of a data-only language can be asked about in the labels.
- **Skipping words that cannot be pronounced** (`engine/rhvoice-skip-bad-words.patch`, since 2.0): a word the rules cannot divide or pronounce is left out, instead of silencing the whole sentence.
- **Bilingual voices** (`rhvoice-bilingual.patch`): a language with an `en/` folder reads Latin words with its English dictionary.
- **Question and exclamation intonation** (`rhvoice-question-intonation.patch` and the rules in `lang/pitch-mod-ar.tree`): questions rise at the end in all the compact voices, exclamations have had their own tune since 3.1, and the compact American English voices do the same.
- **Compound words** (`rhvoice-compounds.patch`): German and Norwegian read a word missing from the lexicon from its parts.
- **Speed** (`rhvoice-fast-vocoder.patch` and `rhvoice-fast-labels.patch`): the same output in less time.
- **Portability** (`rhvoice-portability.patch`): for recent compilers.
- **The unit-selection engine for premium voices** (`unit/src`), with the libraries sonic (to change rate and pitch) and Opus (to compress the recordings) inside the core.

`unit/build_engine.sh` applies all this to a copy of RHVoice and builds it (see [Building](07-building.md)).

## Compact voices: HTS and WORLD

A compact voice is a set of statistical decision trees. For every state of every sound in its context, the trees give the duration, the pitch, 40 coefficients of the voice's spectrum (mel-cepstrum), and the amount of breath in seven frequency bands. When speaking:

1. The language turns the text into full-context labels.
2. The trees choose a statistical distribution for each state, from which smooth trajectories of spectrum, pitch and breath are generated.
3. "Variance scaling" moves the spectrum away from the average by a measured amount for each coefficient, against the muffled sound that HMM voices suffer from. The loudness itself is left as it is.
4. The WORLD vocoder makes the wave from these trajectories.

The voice file `voice.data` is written by `scripts/train.py write` from the training output, and environment variables control the pace, loudness, tone filter, the heavy lam in the name of Allah and other corrections (the values used for each voice are in `tools/VOICE-SETTINGS.md`). Bundled and downloaded voices have variants stored as small patches of the base file (`addon_src/mkpatch.py`):

- `b6`, `b12` and `b20`: breath lower by 6, 12 and 20 dB (the Breathiness setting).
- `repair`: Consonant repair.
- `sharp`: Sharpening, only with `FASIH_SHARP=1`.

## Premium voices: unit selection

A premium voice speaks with pieces of real recordings, in the same family as Vocalizer and Acapela. Every sound of the corpus is cut into two halves (half-phones), and for each sentence a Viterbi search chooses the sequence of halves that best fits the context (the target cost) and joins most smoothly (the join cost). Pieces that were next to each other in a recording join for free, so whole syllables and words often come from one recording.

### How a sentence is spoken

1. RHVoice turns the text into full-context labels, exactly as for compact voices.
2. `select_units` (in `unit/src/us_core.cpp`) finds candidates for each half-phone: units of the same sound with a matching neighbour, scored on their context (neighbours two sounds away, stress, position in the syllable, word and phrase, question and exclamation). The search is hybrid: regression trees trained on the voice's own units predict the duration, pitch and spectrum of each half-phone, and candidates are scored by how close they are to these predictions. Each unit also has a quality cost (how far it is from what its context predicts, and an acoustic check that the vowel really sounds like its label), so theatrical lengthening, misreadings and alignment errors are avoided. When a unit's neighbour in the recording differs from the target's neighbour, the cost depends on how differently they colour the sound (`phonesim.txt`), with the greatest weight on the spread of emphasis from ص ض ط ظ.
3. `concatenate` joins the chosen pieces. For a join inside a sound it first tries both sides up to 12 thousandths of a second either way and takes the point where the spectra are closest; it then looks within ±5 thousandths for the best match of the wave, and blends the two sides over 20 thousandths inside a sound and 8 between two sounds. When the pitch differs on the two sides, they are bent towards each other over 45 thousandths with TD-PSOLA, using the pitch marks stored with the voice. Joins inside a sound are smoothed with a gradual slide of the spectral envelope.
4. Pauses cut the search, and a long phrase is also cut where the closure of a stop consonant begins: a short first piece, then longer ones, each chosen by looking at what comes after it and continuing from the last unit spoken. That is why speech starts quickly. Inside a stop (closure, then burst) the engine does not join two recordings, so the letter is never doubled or lost.
5. Rate and pitch are changed with the sonic library, and rate boost works as in the rest of Fasih. Each voice has its own pace factor in `weights.txt` that gives it the pace of the compact voices, and a tone filter in `eq.txt` that brings its general tone close to theirs.
6. Since 3.1 the pitch is measured again from the recordings when the voice loads, because what the packs stored was not accurate enough. A phrase ends where its last sound ends, so neither the recording's breath nor a crackle is heard after it, and a letter read alone is not hurried.
7. If the voice's network is turned on in Voice networks, two small networks that learned from the voice's own recordings judge how natural each join is, and this is added to the join cost.

### The files of a premium voice

| File | What it holds |
|---|---|
| `voice.info` | The name, language and gender (`format=3`) |
| `units.bin` | The units: sound, recording, position, context and join features |
| `audio.opa` | The recordings compressed with Opus at 48 kbit/s (CELT mode), each recording an independent stream with a frame table for random access |
| `marks.bin` | The pitch marks of each recording |
| `layout.txt`, `context.txt`, `phones.txt` | How to read RHVoice's labels, and the context vocabulary |
| `models.bin` | The duration, pitch and spectrum trees for the hybrid cost |
| `phonesim.txt` | The phonetic substitution costs between context sounds |
| `weights.txt` | Optional cost weights (`max_cands`, `rate`, `level_db`...) |
| `eq.txt` | The tone filter (RHVoice's biquad filters) |
| `join.fasihnet` | The join network, once the voice has learned it on the user's computer (not in the pack) |

### Size, without audible loss

- `unit/compact_voice.py`, the last step of training, stores each boundary between two adjacent units once (99% of unit boundaries are shared), and the audio frame table in 16-bit sizes, with no change at all in the resulting sound.
- `unit/prune_voice.sh` marks as removed the units the voice never chooses (and that are not next to a chosen one), and `unit/prune_audio.py` drops the audio no remaining unit reaches. The remaining audio is the same bit for bit. The published voices became a quarter to a third smaller this way.
- In the download packs the unit table is stored column by column, with the join features vector-quantized (4 bytes per boundary), and the add-on rebuilds `units.bin` at install. This saves about 30 MB per pack, and the joins stayed smooth when measured.

### Speed

A premium voice starts speaking with a short first piece of the sentence while the rest is being chosen, and generates speech many times faster than real time (see the measurements in [The voices](02-voices.md)). The environment variable `FASIH_PROFILE` prints the time of each stage when testing outside NVDA.
