# German, Norwegian and Turkish for Fasih

Data-only RHVoice languages built from `de.py`, `nb.py` and `tr.py` by `build_lang.sh de|nb|tr OUT` (the trainer builds them the same way when a language pack is not installed, and `tools/make_lang_packs.py` packs them for Download voices). Each holds a pronunciation lexicon (`lex.fst`), letter-to-sound rules for other words (`g2p.fst`), compound and affix splitting (`compound.txt`, read by `engine/rhvoice-compounds.patch`), syllables with stress or tonal accent marks, numbers, spelling and key names. Text is prepared before it reaches the engine by `scripts/de_prep.py`, `nb_prep.py` and `tr_prep.py`.

## Sources

- German: [ipa-dict](https://github.com/open-dict-data/ipa-dict) (MIT) and [WikiPron](https://github.com/CUNY-CL/wikipron) (CC BY-SA 4.0, pronunciations from Wiktionary).
- Norwegian (Bokmål): [NB Uttale](https://www.nb.no/sprakbanken/en/resource-catalogue/oai-nb-no-sbr-79/), the National Library of Norway's pronunciation lexicon (CC0), in its Nofabet transcription with tonal accents 1 and 2.
- Turkish: rules written for Fasih from the standard descriptions of Turkish phonology (vowel length with soft g and circumflex, palatal k, g and l, final stress with the known exceptions and Sezer's rule for place names).

## Measured

`eval_engine.py LANGDIR HELDOUT N` reads words held out of the lexicon (2%, never seen when building) through the engine. German reads 73% of unseen words exactly right with a phone error rate of 4.3%, Norwegian 66% with 6.6%; words in the lexicon are read as the lexicon says.

Made by Riad Assoum (رياض أَسُّوم) for Fasih, with PlanetBlindTech.
