# Using it, and its settings

## Voice settings

They are in NVDA's Speech settings (NVDA+Control+V) once Fasih is chosen. The secondary voice and its speed, Full case endings, Proofreading, Mixed text, the voices for numbers and symbols and the diacritizer are also in the synth settings ring (NVDA+Control with the arrows). The sound-quality settings (Clarity, Breathiness, Sharpening, Consonant repair and the modulation postfilter) rewrite the voice files, so they are only in the dialog.

- **Voice**: the main Arabic voice.
- **Secondary voice (for non-Arabic text)**: the voice that reads text that is not Arabic. Automatic chooses a voice in the language of NVDA's interface if there is one (Elise when NVDA is in French), otherwise an English voice (the bundled Bdl), otherwise the first RHVoice voice that is not Arabic. It cannot be turned off: if there is no other voice at all, the Arabic voice reads Latin text in an approximate Arabic transliteration instead of staying silent.
- **Secondary voice speed**: 50, the default, is the main voice's speed. Lower it if the secondary voice sounds faster than the Arabic one, raise it if it sounds slower: 0 is half the main voice's speed and 100 twice. It follows the main speed when you change it, and Convert text to audio uses it too.
- **Clarity**: how strongly the postfilter sharpens the voice. A higher value is clearer and sharper, a lower one softer.
- **Breathiness**: from "Natural (recommended)" to "Very low". It reduces the breath noise of a compact voice.
- **Sharpening (crisper sound)**: a more detailed spectrum. It appears only when the voices are written again from their training output with `FASIH_SHARP=1`, so it is not in the published versions, to keep them small.
- **Livelier sound (modulation postfilter)**: on by default. It gives back part of the voice's natural movement from moment to moment, as measured on each voice's recordings, so the voices are livelier and less muffled. Turn it off to hear the voices as they were trained.
- **Consonant repair (crisper ق ط ش, may sound muffled)**: removes the breathy cough some voices make on ق, ط and ش, at the cost of a slightly more muffled sound. Off by default.
- **Diacritizer**: "Rawi + Barq (most accurate)", the default, "Rawi", or "Barq (fastest)". See Diacritization below.
- **Read emojis and symbols by name**.
- **Pausal ending (waqf) at end of sentences**: the last word of a sentence is read in its pausal form.
- **Proofreading: read the harakat exactly as written**: for checking a vowelled text (a lesson, a poem, the Qur'an in Uthmani script): Fasih changes none of the writer's harakat, does not drop the ending of the last word, treats the mushaf's pause signs as pauses and reads the verse number apart. Fasih does not claim to recite. Off by default.
- **Full case endings (classical reading)**: off by default, so case endings are dropped in the middle of a phrase as most people read (a comma is a pause too). Turn it on for full i'rab, the last word of the sentence included (the pausal ending is not applied then).
- **Mixed Arabic and Latin text**: Automatic (Latin text goes to the secondary voice as written, with a number that comes just before a Latin word, as in 5 PM), Arabic first (numbers, symbols and Roman numerals in Arabic), or Secondary voice first (numbers too).
- **Numbers read by** and **Punctuation and symbol names read by**: Automatic (each goes with the text around it), Main voice, or Secondary voice. A symbol's name is said in the language of the voice you choose (فاصلة or comma), from NVDA's list for that language. A number inside a word, a version or a web address (mp3, v2.5) stays with it.
- **Start speaking without leading silence**: on by default. The voices put 40 to 50 thousandths of a second of silence before their first sound; Fasih trims it to 5, so speech starts sooner after a key press.
- **Longest piece of a sentence**: how many characters of a long sentence the voice is given at once (400 by default; a sentence is cut only at its end, a comma or a space). 0 gives it every sentence whole, however long, though speech may then take longer to start. It applies to all of Fasih's voices, the optional ones included, and in Convert text to audio.

### How numbers and signs are read in Arabic

Each of these has its own check box in Speech settings, and all are on by default except the Hijri date:

- **Make numbers agree with the counted noun**: "2 رسالة" is read رسالتان.
- **Read dates in words**, including Hijri dates written in numbers (15/3/1446هـ).
- **Add the Hijri date after a date** (off by default).
- **Read times in words** (14:30 as the time of day).
- **Read prices with their currency in words**.
- **Read abbreviations in full** (د. as دكتور, ص 45 as صفحة).
- **Read honorific signs in full** (ﷺ, (ص), (رض)).
- **Read codes and phone numbers digit by digit**.

Rate, pitch, volume and rate boost are NVDA's usual settings, and work with every voice. Rate 50 is the voice's own speed.

## Arabic with English or French

Every text is split by script: Arabic goes to the Arabic voice you chose, and everything else to the secondary voice. When a web page or document marks a passage with its language, and automatic language switching is on in NVDA, that passage is read by an installed voice of that language, even with a bilingual voice, and by a voice of the same region first if there is one (en-GB finds a British voice before an American one). English text that is not marked stays with the bilingual voice itself. Choose Elise as the secondary voice to have Latin text read in French; Fasih then adds the French liaisons (les‿amis) and expands common abbreviations. Text in a script no voice reads (Cyrillic or Chinese, for example) is announced with «نص بلغة أخرى» (text in another language) instead of being skipped in silence. The Arabic and English voices are balanced in loudness, so the sound does not jump when moving between them, and a look-ahead limiter lowers loud peaks instead of clipping them.

## Diacritization

Text is diacritized before it is spoken, and the harakat you wrote yourself stay as they are; a word you have fully vowelled is read exactly as you wrote it. The default diacritizer since version 2.1 is Rawi + Barq: Rawi reads the text, and where it is unsure of a word, the whole word is taken from Barq, because their mistakes are different; together they make fewer mistakes than either alone: in a test on news and articles in Modern Standard Arabic, about one error in seven fewer than Rawi. Anyone who used Rawi in version 2.0 is moved to Rawi + Barq once, and Fasih respects their choice if they go back to Rawi.

- **Rawi** (Rawi v3, Apache-2.0) is a small neural model trained on varied texts, which I then tuned for Fasih. It runs inside NVDA as a small library in plain C (`rawi.dll`), as Barq does, without numpy or onnxruntime, because loading two copies of those libraries from different add-ons can freeze NVDA. If the library cannot be loaded, the same engine runs as a small helper program (`rawi_host.exe`) instead.
- **Barq** (GPL-3.0; Fasih has its release of December 20, 2026) is PlanetBlindTech's diacritizer, written by Shamseddin. It runs inside NVDA as a small library with no numpy or onnxruntime, and is many times faster than Rawi. In my tests it makes fewer mistakes than Rawi on modern sentences, news and classical texts, while Rawi stays better on its own kind of text, which is why the default combines them.

Speech starts with the first part of an utterance that is ready while the rest is prepared, and pressing Control stops the preparation along with the sound.

## The pronunciation dictionary

In the Tools menu, choose Fasih, then Pronunciation dictionary. It lists the words you want Fasih to say differently. Add the word as it is written and how it is said (diacritize it as much as you need), press Listen to hear it, and OK applies it at once. A word matches whatever its diacritics, and with the letters و ف ب ل ك attached to it (an entry for جبران also corrects لجبران), but never inside a longer word. The entries are kept in `%APPDATA%\nvda\Fasih-config\user-dic.json`.

## Diacritizing text

In the Tools menu, choose Fasih, then Diacritize text. This tool adds harakat to Arabic text of any length, whichever synthesizer NVDA uses. Type or paste the text, or open a text file or a Word file (.docx), choose Rawi or Barq, and press Diacritize. You can keep the harakat already in the text or have it diacritized afresh. Long texts are done paragraph by paragraph with a progress bar, Stop keeps what is done, and the result can be copied or saved as a text file. The window remembers its choice of diacritizer, separately from the one Fasih speaks with.

### The Qur'an

Fasih reads the text of the mushaf in the Uthmani script (the Tanzil and King Fahd Complex texts), in the script of the mushafs of India and Pakistan, in the reading of Warsh, and in ordinary spelling: the opening letters by their names, the special signs and letters as they should be, a word before a pause sign as one stops on it, and what the text marks as assimilated or changed is read so (مِّن رَّبِّهِمْ, مِنۢ بَعْدِ). For this I went through all the verses of the mushaf, 6,236 of them. For close checking, turn on "Proofreading: read the harakat exactly as written".

## Converting text to audio

In the Tools menu, choose Fasih, then Convert text to audio. It makes an audio file of a book, a document or a text you paste, whichever synthesizer NVDA uses: NVDA goes on speaking during the conversion, and your Fasih settings do not change. Plain text, Word (.docx), OpenDocument (.odt), RTF, EPUB, FictionBook (.fb2), web pages and Markdown are read directly; old Word files (.doc), PDF and other formats Word can open are read through Microsoft Word if it is installed.

Choose the voice, the voice for other languages, the rate (with rate boost), pitch and volume, the format (MP3, Opus or WAV) and its quality, and where to save, then press Convert. Several voices speak at once, one for each processor core (up to 32, as memory allows), at a priority below normal so NVDA stays first; a minute of speech takes about a second or two on a computer with four cores or more. Two settings give the length of silence between sentences and between paragraphs: as the voice pauses when it speaks, or a number of thousandths of a second (100 to 3000); by default the voice's own pauses between sentences and 600 between paragraphs. If you stop a conversion and then convert the same text with the same settings, it offers to go on where it stopped.

## Downloading and saving voices

The Download voices window is explained in [Installing](01-install.md). Space checks or unchecks a voice, and Install, Remove and Save to a folder then act on all the checked voices, or on the current one if none is checked. "Save to a folder" keeps the voices as voice packs (zip) or as ready add-ons (nvda-addon) that install by opening them, and a voice you have installed is exported from your computer instead of downloaded again. "Install a voice from a file" in the Fasih menu installs a voice pack from the trainer or from anyone, official or not, as well as RHVoice voice add-ons and zipped voice folders. "Export voices" saves any Fasih voice on your computer, trained ones included, as a pack or an add-on where you choose.

## Voice networks (premium voices)

In the Tools menu, choose Fasih, then Voice networks, which lists the installed premium voices. Check a voice to give it a small neural network that has learned from its recordings how its sounds really follow one another; Fasih uses it to choose which recorded pieces to join, and the recordings themselves stay as they are. A voice learns once, when you first check it (one to three minutes, while you can go on using NVDA), and keeps what it learned in its folder (`join.fasihnet`, about 25 MB for a large voice). Unchecking it stops the network within two seconds and keeps what was learned, so checking it again is immediate. Updating a voice pack replaces its folder; check the voice again to have it learn again. A voice never learns by itself: only when you check it or press Learn again.

## Optional voices

None of these voices comes with Fasih, and neural, Phonon and Tiny-voca voices do not run inside NVDA but in a separate program. Each kind has a window in the Fasih menu: check what you want with Space and press Download checked, and the window adds whatever is missing; Remove checked deletes what you no longer want. They are kept in `Fasih-config`, so updating Fasih does not touch them. The Arabic voices among them read Fasih's own text: diacritized by its diacritizer, with its numbers, its dates and your pronunciation dictionary, and Fasih's secondary voice reads the Latin text in their speech.

- **Neural voices**: nipponjo's MixerTTS (full and Lite) and FastPitch models, with four speakers each, and Khaled Neural, which I made, with the Vocos vocoder at 22 or 44 kHz. A voice needs three downloads: the neural engine, a model and a vocoder (about 90 MB for MixerTTS with Vocos 22). There are also English MixerTTS voices, to choose as the secondary voice. Their settings: the vocoder, noise reduction, the fastest the model itself speaks, and waiting before speaking so speech never breaks.
- **Cadence Pulse voices**: a very small offline engine by Zakaria Belhadi (Notex29), with two Arabic voices (Tariq and Layla) and two English ones (Daniel and Claire). The engine is about 0.4 MB, Arabic 0.15 and English 2.8. Free to use, but not open source.
- **Phonon voices**: Gradium's Phonon model, with the Windows runtime and the language packs that OnjLouis publishes. Six Arabic voices (Bilal, Ammar, Suhaib, Asma, Zainab and Tala) that read every haraka they are given, and voices in many languages to choose as secondary voices. The engine is about 126 MB and each language pack about 100. It needs a processor with AVX2, and is for non-commercial use only (CC BY-NC 4.0). Its settings include using Phonon's own diacritics, saying the final haraka, variation, waiting before speaking, making the next sentence while this one is spoken, and the graphics card.
- **Tiny-voca voices**: very small neural voices (most models are about 21 MB) that many people have published on Hugging Face: 39 models with 139 voices, in Arabic and 19 other languages, and those published later as they appear. Arabic, Persian and Urdu ones are main voices, each read by its own language's rules, the others secondary voices. The Egyptian, Levantine and Saudi ones speak their dialect, and bilingual ones read English themselves; both can be changed in the window's Settings. They use the neural engine, and each model has its author's licence, shown in the window.

Every setting is explained in the Help page inside the add-on (Tools, Fasih, Help).

## Fasih in other programs (SAPI5)

In the Tools menu, choose Fasih, then turn on "Fasih voices in other programs (SAPI5)", and Fasih's voices appear among Windows' voices in JAWS, book readers and every program that uses Windows' voices, 64-bit and 32-bit. There is no second Fasih: a small library (`fasih_sapi_x64.dll`, and `fasih_sapi_x86.dll` for 32-bit programs) hands the text to a helper program that runs Fasih's synthesizer from the add-on's own folder, with your NVDA settings and your pronunciation dictionary, and then returns the sound to the program, with sentence boundaries and marks for programs that follow the reading. So every update of the add-on, and every voice you install or remove, reaches the other programs the next time NVDA starts. Windows asks once for administrator permission to register them; after that, turning them off and on is instant, and when you turn them off Fasih offers to remove them from Windows completely. The first time, it downloads python.org's small Python (11 MB, checked), unless the trainer has already downloaded it. Programs that are open must be restarted to see the voices, and the first sentence in each program takes a few seconds while Fasih starts. If a voice does not speak in some program, `%LOCALAPPDATA%\Fasih\sapi\host.log` has details that help find out why.

## Where settings are kept

- Voice settings: in NVDA's ordinary settings (nvda.ini).
- The pronunciation dictionary, the optional voices and Fasih's own files: `%APPDATA%\nvda\Fasih-config`.
- Downloaded voices: NVDA add-ons named `RHVoice-voice-fasih-<id>` in `%APPDATA%\nvda\addons`.
