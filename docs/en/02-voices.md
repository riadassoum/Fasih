# The voices

## Two kinds of voices

**Compact voices** are statistical models (HTS) that predict, for every fraction of a second, the voice's spectrum, pitch and breath; the WORLD vocoder then makes the sound wave from those values, pulse by pulse. The download is 2.5 to 28 MB, speech starts in less than 10 thousandths of a second on an ordinary computer, and pronunciation is very clear. Their weakness is that the tone is flatter than a person's, because the model learns the average.

**Premium voices** are made of the real recordings themselves: every sound of the corpus is cut into two halves, and for each sentence the engine looks for the sequence of pieces that best fits the context and joins most smoothly, then joins them directly, with no neural vocoder. So the person's voice and intonation stay as they were recorded. The price is a larger size (72 to 278 MB), a slightly slower start, and slightly more mispronunciations when the corpus has no suitable piece. How they work is explained in [The engine](05-engine.md). "Voice networks" can improve the choice of pieces further (see [Using it](03-using.md)). Since version 3.1, Fasih measures a premium voice's pitch again when it loads, so there are fewer joins and the melody is steadier, with nothing to download again.

All the Arabic voices have the same pace and the same loudness, and I brought voices of the same gender close in bass and tone, so you can move between them without adjusting NVDA. Premium voices are matched to the pace, loudness and general tone of the compact ones. Both kinds run in the same engine, so either can be the main voice, with an English or French secondary voice.

## Premium voices

Eighteen Arabic voices: Ahmed, Amani, Aseel, Bassam, Haytham, Jamal, Jameel, Jameela, Jana, Khaled, Leen, Murad, Rawan, Riad, Saleh, Samar, Tameem and Zayd. Three of them are bilingual and read Arabic and English themselves: Ahmed, Bassam and Riad. Two English voices: Arthur (British) and Amy (American). Three French voices: Elise, Nadine and Gilles. All are downloaded from Download voices.

Each is built from the same recordings as the compact voice of its name, except these:

- **Riad Premium**: bilingual, from 7,681 recordings (about 10.5 hours) of Fasih's bilingual script, which I generated from my own voice with SILMA TTS.
- **Nadine Premium**: about 12 hours of Nadine Eckert-Boulet's readings; the compact voice uses about 8 of them.
- **Gilles Premium**: has no compact voice; from 8,649 recordings (19.15 hours) of Gilles G. Le Blanc reading Victor Hugo's Les Misérables and Maurice Leblanc's Arsène Lupin contre Herlock Sholmès, LibriVox audiobooks (public domain) in the CSS10 French dataset.

Jamal Premium (version 2.0.1) is best for classical and religious texts; for everyday reading, compact Jamal is clearer.

## Compact voices

- **Jamal**: a male voice in Classical Arabic, trained on the ClArTTS corpus (Mohamed bin Zayed University of Artificial Intelligence, MBZUAI), about 11 hours.
- **Nour**: a female voice, trained on the female part of NeoBoy/arabic-tts-wav-24k (MIT licence), about 5.5 hours, which is itself synthetic speech.
- **Sami**: a male voice in Modern Standard Arabic with a Damascene colour, trained on Nawar Halabi's Arabic Speech Corpus (CC BY 4.0), about 4 hours.
- **Faris**, **Huda**, **Karim** and **Rima**: voices in Modern Standard Arabic trained on the synthetic part of ArVoice (CC BY 4.0), about 4.7 to 4.8 hours each.
- **Lamees**: a young female voice, trained on about 4.7 hours that I generated with Nabra-82M (Apache-2.0).
- **Zayd**: PlanetBlindTech's voice, which I retrained with Fasih's recipe on their corpus (10,023 clips, 12.5 hours) at their request.
- **Riad**: my own voice. I generated about 3.5 hours of it with SILMA TTS from a clip of my voice, and left its timbre and range as they are.
- **Reem**: a female voice trained by PlanetBlindTech's team with Fasih's recipe.
- **Amjad**: a male voice in Modern Standard Arabic, trained on about 6.4 hours of Arabic MSA 25K Saudi Male (CC BY 4.0).
- **Nabil**: a very clear male voice, trained on about 7.7 hours read by the Piper voice Kareem. For non-commercial use only, because Kareem's original recordings have no stated licence.
- **Aisha**: a female voice trained by PlanetBlindTech's team with Fasih's recipe.
- **Hadi**: a male voice, the smallest of Fasih's voices (2.5 MB), trained on speech cloned from Yahya Alnwsany's professional voice dataset (CC0).
- **Bassel** and **Rana**: a male and a female voice from the same family as Sami and Nour, about 6 to 7 hours each.
- **Haytham**: a male voice trained on about 7.5 hours that I generated with Gemini's text-to-speech; the most natural and expressive of the compact voices, with its breaths and wide range.
- **Shahrazad**: a storyteller's voice, trained on about 2.4 hours of Aïda Boumaza's LibriVox reading of Alf Layla wa Layla (public domain). A real reader, but recorded at home, so she is softer and less crisp than the studio voices.
- **Aseel**: a male voice trained by PlanetBlindTech's team with Fasih's recipe, on about 12 hours made from the voice of Mr. Aseel Bashir, with his consent.
- **Leen**: a female voice from the Leen dataset (10,000 sentences) that PlanetBlindTech published for BayanTTS, with Shamseddin's permission. She also has a premium voice.
- **Rawan**: a young professional female voice, trained on about 7.2 hours that I generated for Fasih with Google's Gemini text-to-speech. She also has a premium voice.
- **Murad**: a male voice, trained on about 7.2 hours that I generated for Fasih with Google's Gemini text-to-speech. He also has a premium voice.
- **Jameel**: a warm male voice, trained on about 5.5 hours of speech that I generated and prepared for Fasih. He also has a premium voice.
- **Jameela**: a clear female voice, trained on about 6.9 hours of speech that I generated and prepared for Fasih. She also has a premium voice.
- **Jana**: a young female voice, trained on about 11.7 hours of oddadmix's MSA Duplex Assistant Turns (Apache-2.0). Its text came without harakat, so it was diacritized automatically, and only what Barq and Rawi agreed on in every word was kept. She also has a premium voice.
- **Samar**: a female voice, trained on about 7.7 hours of Fasih's numbered recording script, generated by Abdulmajeed Almarzoqi with a voice trained on Fish Audio's Drama3 model. She also has a premium voice.
- **Khaled**: a male voice, trained on about 7.6 hours of Fasih's numbered recording script, generated by Abdulmajeed Almarzoqi with a voice trained on Fish Audio's Drama3 model. He also has a premium voice.
- **Amani**: a female voice, trained on about 4.3 hours of Arabic speech generated with Google Translate's text-to-speech (1,045 fully diacritized sentences), prepared by Ali Mohamed. She also has a premium voice.
- **Bassam**: Fasih's first bilingual voice, a male voice that reads Arabic and English himself in the same voice, moving between them within a sentence with no second voice, trained on about 13.7 hours of Arabic and English speech generated for Fasih by Google's Gemini reading Fasih's bilingual script. He also has a premium voice.
- **Ahmed**: a bilingual male voice like Bassam, synthesized with SILMA TTS from a reference recording of Mr. Ahmed Al-Sharif, who gave permission to use his voice in Fasih, and trained on about 14.5 hours of Fasih's bilingual script. He also has a premium voice. For personal, non-commercial use.
- **Saleh**: a male voice, trained on about 3.8 hours of Modern Standard Arabic read by Hayder in the Iraqi Dialect TTS Corpus (Hayder Kharrufa, Adam Taha and Mohammed Baraq, CC BY 4.0). He also has a premium voice.
- **Tameem**: a calm male narrator's voice, trained on about 10.4 hours of Modern Standard Arabic from abdullah's tiny-voca-ar-v2-r3 dataset (Apache-2.0), spoken by a voice designed with VoxCPM2. He also has a premium voice.

### Voices that are not Arabic

- **Bdl** (English): RHVoice's well-known English voice; it comes with the add-on.
- **Evan** (English): a male voice trained on speech from OpenEVV (IBM's Embedded ViaVoice engine, known as Eloquence). His voice data belongs to IBM and is not covered by Fasih's licence, so he is a separate download for personal, non-commercial use.
- **Amy** (American English): a female voice, compact and premium, trained by PlanetBlindTech with Fasih's recipe on speech from the Piper voice of the same name.
- **Arthur** (British English): a male voice with Received Pronunciation (RP), compact and premium, trained on about 8.1 hours of British English speech generated for Fasih by Google's Gemini, reading public-domain British texts (Project Gutenberg). He can be chosen as Fasih's English voice, and uses Fasih's British English language, built on espeak-ng's British dictionary.
- **Elise** (French): the first French voice for RHVoice, trained on the SIWIS French database (CC BY 4.0), about 9.2 hours of studio recordings. She comes with the add-on, and has a premium voice from the same recordings.
- **Nadine** (French): a female voice, compact and premium, from Nadine Eckert-Boulet's LibriVox readings (public domain), in the French data of the Blizzard Challenge 2023 prepared by GIPSA-lab (CC BY 4.0).

The download window also has German, Norwegian and Turkish. These are not voices but languages (a pronunciation lexicon and reading rules), needed by community voices in those languages and by anyone who wants to train one.

## Measurements: premium against compact voices

I made these measurements on the voices of version 2.0, the five that existed in both kinds at the time, on 20 sentences none of them recorded, with default settings and on the same engine.

**Clarity**: each voice read the sentences after they went through all of Fasih's rules, as in the add-on; the speech recognition model Whisper (small) then turned the speech into text, and the difference from the original text was measured without the harakat. The number is the percentage of wrong letters; lower is better.

**Naturalness**: the UTMOS model (from the VoiceMOS Challenge 2022) estimated the naturalness of the speech from 1 to 5; higher is better. For comparison, real recordings of a modern synthetic voice get about 3.9, and UTMOS scores Arabic lower than English because it was trained on English speech; the comparison between voices is what matters, not the number alone.

| Voice | Clarity, compact | Clarity, premium | Naturalness, compact | Naturalness, premium |
|---|---|---|---|---|
| Jamal | 3.6% | 14.2% | 2.40 | 2.01 |
| Haytham | 2.9% | 4.1% | 2.37 | 2.48 |
| Zayd | 2.4% | 2.6% | 2.46 | 2.30 |
| Aseel | 2.5% | 3.1% | 2.61 | 2.40 |
| Leen | 4.7% | 4.7% | 1.93 | 2.13 |

**Liveliness of intonation**: how much the pitch moves within a sentence (standard deviation in semitones). Flat, monotonous speech has a low number. Leen's real recordings score 2.53.

| Voice | Compact | Premium |
|---|---|---|
| Jamal | 1.33 | 2.06 |
| Haytham | 2.54 | 3.89 |
| Zayd | 2.83 | 3.11 |
| Aseel | 2.77 | 3.70 |
| Leen | 1.89 | 2.58 |

**In short**: premium voices gain natural intonation (Leen Premium nearly matches Leen's real recordings, and the compact voice is much flatter) and lose a little clarity. UTMOS sees no consistent difference in naturalness between the two kinds: premium is higher for Haytham and Leen, compact for Jamal, Zayd and Aseel. Jamal Premium is a special case: it sometimes loses the emphatic letters (ص comes out as س, ط as ت, ض as د), most likely because of the recordings of its corpus. If clarity matters most to you, the compact voices are the clearest. If you want a voice close to a person, choose the premium ones.

**Speed and size**: in the same measurement a compact voice started speaking in 5 to 8 thousandths of a second and a premium one in 13 to 18, and both generated speech thirty to forty times faster than real time. The download of a compact voice is between 2.5 MB (Hadi) and 28 MB (Bassam), and of a premium one between 72 MB (Saleh) and 278 MB (Gilles).

## Known limits

- Jamal reads in a Classical style, and voices trained on synthetic speech inherit its character.
- Rawi may get the vowel of a word read alone wrong (such as the passive حُبِسَتِ). Add your own harakat, or an entry in the pronunciation dictionary, to correct a word.
- Reem and Aseel reached me already built, so the correction of the heavy lam in the name of Allah did not reach them.
