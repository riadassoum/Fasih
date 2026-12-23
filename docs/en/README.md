# Fasih documentation

[العربية](../ar/README.md) | [Français](../fr/README.md)

This is Fasih's full documentation: what it is, how to install and use it, how its voices and engine are made, and how to train your own voices and build the add-on yourself from this repository. It is written for the NVDA user who wants to know what each setting does, and for the developer who wants to train a new voice or change the code. It describes version 3.1.

Fasih is developed by Riad Assoum ([github.com/riadassoum](https://github.com/riadassoum)). All its code is open source; some voice packs carry their own terms (see [Credits and licences](09-credits.md)).

## Contents

1. [What Fasih is, installing and updating](01-install.md): what it is, what it needs, installing it, downloading voices, updating and removing it.
2. [The voices](02-voices.md): compact and premium voices, the list of voices and where they come from, and measurements comparing the two kinds.
3. [Using it, and its settings](03-using.md): every setting in NVDA, mixed text, diacritization, the pronunciation dictionary, diacritizing text, converting text to audio, voice networks, the optional voices (neural, Cadence Pulse and Phonon), and Fasih in other programs (SAPI5).
4. [The repository and the code](04-code.md): where everything is, and how text travels from NVDA to sound.
5. [The engine, and how the voices speak](05-engine.md): RHVoice and Fasih's changes to it, compact voices (HTS and WORLD), premium voices (unit selection).
6. [Training voices](06-training.md): the voice trainer in NVDA, and from recordings to a finished compact or premium voice with the scripts, step by step.
7. [Building the add-on and the engine, and releasing](07-building.md): building the add-on file and the Windows libraries, the tests, publishing voices, translating.
8. [Questions and problems](08-faq.md).
9. [Credits and licences](09-credits.md).

## In short

- Fasih is Arabic text-to-speech for the NVDA screen reader and for other Windows programs, built on the RHVoice engine, with Arabic, bilingual, English and French voices.
- Two kinds of voices: **compact** (statistical models, 2.5 to 28 MB each, very fast and clear) and **premium** (pieces of real recordings, chosen and joined, 72 to 278 MB, closer to a human reader).
- No neural network generates the speech of Fasih's voices. It uses two neural networks: Rawi, the diacritizer that adds the harakat to the text and works by default together with Barq, and a small optional network that helps a premium voice choose its recorded pieces. Those who do want neural voices download them separately, and they never run inside NVDA.
- Everything is in this repository: the bundled voices, the language rules for RHVoice, the training scripts, the engine changes and the add-on itself.
