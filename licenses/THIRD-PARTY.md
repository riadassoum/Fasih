# Third-party components in Fasih

Fasih itself is under the GNU General Public License, version 3 or later (LICENSE, beside this folder in the source, and licenses/LICENSE in the add-on). The add-on also carries the work of others, listed here with the licence each comes under. Where a licence asks for its text to travel with the program, that text is in this folder.

## Speech engine

- **RHVoice** (Olga Yakovleva and contributors): the speech engine, RHVoice.dll and libRHVoice_core.dll. The library is under the GNU Lesser General Public License 2.1 or later (LGPL-2.1.txt); built with MAGE, as it is here, the combination is under the GNU General Public License 3 or later (licenses/LICENSE).
- **hts_engine API** (HTS Working Group, Nagoya Institute of Technology and Tokyo Institute of Technology), in the modified form RHVoice uses: modified BSD licence, hts_engine-BSD.txt.
- **Sonic** (Bill Cox), which changes the speed of Fasih's voices, also built into phonon_host.exe, neural_host.exe and tiny_host.exe for the Phonon, neural and Tiny-voca voices: Apache License 2.0, Apache-2.0.txt.
- **WORLD** (Masanori Morise): the vocoder added to the engine for Fasih's voices, modified BSD licence, WORLD-BSD.txt.
- **Bdl**, the English voice, and its recordings (the CMU ARCTIC "bdl" speaker, Carnegie Mellon University): the CMU licence published with CMU ARCTIC and Festvox (festvox.org).
- **Nadine** and **Nadine Premium** (voice packs), from Nadine Eckert-Boulet's LibriVox readings (public domain), in the French data of the Blizzard Challenge 2023 prepared by GIPSA-lab (zenodo.org/records/7560290 and 13918615): CC BY 4.0.
- **Saleh** and **Saleh Premium** (voice packs), from the Modern Standard Arabic part of the Iraqi Dialect TTS Corpus (Hayder Kharrufa, Adam Taha and Mohammed Baraq, read by Hayder; DOI 10.5281/zenodo.11170567): CC BY 4.0.
- **Tameem** and **Tameem Premium** (voice packs), from narrator 7001 of abdullah's tiny-voca-ar-v2-r3 dataset (huggingface.co/datasets/abdullah/tiny-voca-ar-v2-r3), only its rows marked Apache-2.0; the voice was designed with VoxCPM2 (OpenBMB, Apache-2.0).
- **Elise**, the French voice (and the voice pack Elise Premium), trained on the SIWIS French Speech Synthesis Database (Pierre-Edouard Honnet, Alexandros Lazaridis, Philip N. Garner and Junichi Yamagishi, Idiap Research Institute and the University of Edinburgh): Creative Commons Attribution 4.0 (CC BY 4.0).

## Diacritizers and Arabic text

- **Rawi v3** (TigreGotico), fine-tuned for Fasih: Apache License 2.0, Apache-2.0.txt.
- **Barq** (Shamseddin, PlanetBlindTech): GNU General Public License 3 (licenses/LICENSE).
- **PlanetBlindTech's rhvoice-arabic** (dictionaries, symbol names and text fixes): GNU General Public License 3 (licenses/LICENSE).
- **ClaritySynth's pure-Python libraries** in synthDrivers/fasih/arabic/lib_pure: **num2words** (Taro Ogawa, Savoir-faire Linux and contributors), GNU Lesser General Public License 2.1 or later, LGPL-2.1.txt; **pyarabic** (Taha Zerrouki), GNU General Public License (licenses/LICENSE); **docopt** (Vladimir Keleshev), MIT licence, docopt-MIT.txt; **hijridate**, MIT licence.

## Dictionaries

- **English lexicon**: built from RHVoice's own, the CMU Pronouncing Dictionary (Carnegie Mellon University, BSD licence), Wiktionary pronunciations gathered by WikiPron (Wiktionary's text under Creative Commons Attribution-ShareAlike, CC-BY-SA-4.0.txt) and espeak-ng (GNU General Public License 3 or later, licenses/LICENSE).
- **English words with two readings** (en_homograph_model.tsv): learnt from Google's Wikipedia homograph data (github.com/google-research-datasets/WikipediaHomographData), Apache License 2.0 (Apache-2.0.txt).
- **French lexicon**: ipa-dict (open-dict-data, MIT licence), corrected and extended from Wiktionary and Lexique 3 (Boris New and Christophe Pallier, lexique.org), both CC-BY-SA-4.0.txt, and espeak-ng.
- **British English pronunciations**: espeak-ng's en-GB data (GNU General Public License 3 or later).

## Convert text to audio

- **shine** (Gabriel Bouvigne, Pete Everett and contributors): the MP3 encoder, GNU Library General Public License 2, shine-LGPL-2.0.txt (also beside fasih_audio.dll).
- **Opus** (Xiph.Org and contributors): the Opus encoder, BSD licence, Opus-BSD.txt.

## Train a voice

- **miniz** (Rich Geldreich, RAD Game Tools and Valve Software), used by the training tools: MIT licence, miniz-MIT.txt.

## Not part of Fasih

Evan's voice data is IBM's and is not covered by any licence here: see Evan-NOTICE.md. The neural voices, the Cadence Pulse voices and the Phonon voices are separate downloads, each with its own licence, which the download keeps beside the files. So are the Tiny-voca voices: each model has the licence its author gives it, shown in the window before the download. The dialects of Tiny-voca voices (tinyvoca_dialects.json, tinyvoca_arz.dat) come from oddadmix's models: the Levantine and Saudi word lists of tiny-voca-neural-levantine-code-switching and tiny-voca-neural-saudi-code-switching (Apache-2.0), and an Egyptian pronunciation dictionary made from the corpus and word lists of the Egyptian voice of eSpeak NG published in tiny-voca-neural-egyptian-code-switching (GPL-3.0). Phonon's models and voices are Gradium's, under CC BY-NC 4.0 (non-commercial use); its runtime is MIT or Apache 2.0, both the build in OnjLouis's Phonon add-on and Fasih's own build of Gradium's xn-ptts.
