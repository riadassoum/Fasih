# Changelog

## 3.2

### Voices

- **Tiny-voca voices**: a new window in the Fasih menu downloads very small neural voices that people publish for free on Hugging Face: 39 models with 139 voices, in Arabic and 19 other languages, most of them about 21 MB. Arabic ones appear among Fasih's voices and read with Fasih's diacritizer, your harakat, your pronunciation dictionary and its numbers; Persian and Urdu ones can be your main voice too, read by their own language's rules; the others are secondary voices. All are as loud and as fast as Fasih's own voices and follow its rate, pitch and volume. Models published later show up in the window by themselves, marked as not tested. Nothing is downloaded until you ask for it. Tiny-voca is by n4ze3m, and each model by the author the window names.
- **Dialects and bilingual voices**: the Egyptian, Levantine and Saudi Tiny-voca voices speak their own dialect, and the bilingual ones read English themselves in the same sentence (the Levantine ones French too). A Settings button in the Tiny-voca window changes this, chooses where a dialect's harakat come from, and sets how lively the voices are. The harakat you type are always said, in every Tiny-voca voice. At fast rates and with Rate Boost, short harakat stay clear. The dialects are based on oddadmix's work, with about 148,000 Egyptian words, 149,000 Levantine ones made from Maknuune, the Palestinian Arabic lexicon of Shahd Dibas and the CAMeL Lab, and 145,000 formal ones.
- **Export voices**: a new item in the Fasih menu saves any Fasih voice on your computer, compact or premium, as a voice pack (.zip) or an add-on, where you choose: also voices you trained or installed from a file, which are not in the Download voices list.
- **RHVoice's voices as loud as Fasih's**: Jenny, Alan, Slt and the other RHVoice voices of every language were about 4 dB louder than Fasih's own, so going from Samar to Jenny jumped in volume. Each is now matched to them.

### Arabic

- **Questions with أهذا and its sisters**: أهذا، أهذه، أذلك، أهؤلاء، أهكذا and the like lost their long "aa", and some were given a wrong haraka («أهذه مدرستك؟» was read أَهَذُه). They are now read as they should be.
- **More words with a long "aa" that isn't written**: رحمن without its article, ههنا, هأنذا, يس, ثلثمائة, and the old spellings إسحق, إبرهيم, إسمعيل and سليمن.
- **An emoji on its own** is read with its harakat, as it was inside a sentence.
- **Abbreviations**: ج.م.ع is «جمهورية مصر العربية» and no longer an Egyptian pound; the news agencies أ.ش.أ and أ.ف.ب are spelled out and no longer begin with «أستاذ»; «سنة 11 هـ» is a Hijri year; ص. ب. and ق. م. are understood with a space between their letters; س.ت. before a number is a trade register; كلم is kilometres; and «7 م.» no longer becomes an engineer. The list of Arabic abbreviations in Musharraf Omer's TQSM (github.com/mush42/tqsm) helped find these.

### Updates

- **Restarting after an update**: after Fasih updated itself, NVDA never asked whether to restart, so the new version only came into use when you restarted NVDA yourself. It asks now.
- **Everything you missed**: Fasih always updates straight to the latest version, however old yours is, and the update window now shows what changed in every version since the one you have.

### Fixes

- **The first words when NVDA starts**: Fasih got its own default voices ready before yours, so the first sentence after NVDA started could wait about a second. Only your voices are got ready now, and it comes in about half that time or less.
- **Removing Fasih**: its voices no longer stay in the voice list of other programs after Fasih is removed. The question about also removing your downloaded voices and settings never appeared, because NVDA cannot ask at that moment; the help page now says how to remove everything.

## 3.1.2

### Responsiveness

- **No more late answers while arrowing quickly**: when you pressed a key while Fasih was still speaking, the next item often came 0.2 to 0.35 seconds late. It depended on the computer and on when the key was pressed, so some people met it all the time and others never. It had been there since 2.22, and it is gone. Many thanks to Fawaz Abdulrahman and Ikrami Ahmed, who uncovered it.
- **Quicker answer to every key**: while NVDA is still busy with the key you pressed, Fasih's first sound came late, because Python lets one thread run at a time and Fasih waited for its turn several times. It now gets its turns at once until the first sound is out. In tests that press keys quickly while NVDA is busy, English speech starts after about 16 ms instead of 40, and Arabic after about 19 ms instead of 52, or about 30 instead of 60 with a Premium voice.
- **Rawi inside NVDA**: Rawi, the diacritizer by TigreGotico in the version I fine-tuned for Fasih, now runs as a small library like Barq instead of a separate program, with exactly the same results. There is no second program to start, for an antivirus to check or for Windows to slow down, and stopping speech stops Rawi at once.
- **A quicker voice engine**: the parts of the engine that make the sound were reworked, so compact voices in every language make their first sound in about half the time, and Premium voices in about two thirds of it. The voices sound the same.
- **Less silence before the first sound**: 2 ms instead of 5.
- **Faster English for the fastest listeners**: with NVDA's rate at or near its maximum and rate boost on, Secondary voice speed could make the secondary voice slower but no faster. Now it can reach twice the fastest speed there was.

### Memory

- **Premium voices take less memory**, with the same sound: about 13 to 25% less in tests. With the voice network on the gain is larger: Khaled and Amy together, both with their networks on, take about 350 MB instead of 515 (suggested by code-with-maher).

### Fixes

- **Livelier sound** did nothing when the path of NVDA's settings folder had letters outside Windows' own language, for example an Arabic user name on an English Windows. It now works there too.

## 3.1.1

### Responsiveness

- **Arabic right after NVDA starts**: the first words no longer wait for Rawi to load (up to three seconds on a slow start); Barq adds their tashkeel until Rawi is ready. Pressing keys quickly while Rawi was loading, or slow to answer, also made it start over, and after five times Barq read alone for a minute, with a few more mistakes; Rawi now goes on.
- **Full processor speed on Windows 11**: Windows can run programs that have no window at reduced speed, to save power, on the slower cores of recent processors. Fasih now asks it not to do so with Rawi, the neural and Phonon voices and its own speech.
- **Memory**: a voice you no longer use is let go after a minute. Every voice you had heard used to stay in memory until Fasih closed, so going through the Premium voices could take NVDA past 1 GB (reported by code-with-maher).
- **Voice networks learn only when you say so**: a Premium voice learns when you check it in the Voice networks window or press Learn again, never by itself. A voice whose network was missing or learned by an older Fasih used to learn in the background while it spoke, which kept one processor core busy for about four minutes and started over if NVDA was closed. If you had turned a network on in an earlier version, look at that window: a voice shown as not learned, or learned by an older Fasih, speaks without its network until you check it.

## 3.1

### New

- **Fasih in French**: all of Fasih's menus, windows and messages, its Help and the voices' descriptions are in French when NVDA is in French. The full documentation on GitHub, until now in Arabic only, is up to date and also in English and French.
- **Choose the voice for numbers and for symbols**: two settings in NVDA's Speech settings and in the settings ring, «Numbers read by» and «Punctuation and symbol names read by», each with Automatic, Main voice or Secondary voice. The names NVDA gives symbols are said in the chosen voice's language: فاصلة by the Arabic voice, comma by an English one. A name you wrote yourself in NVDA's punctuation dialog is kept.
- **Automatic follows the text itself**: with NVDA in Arabic, www.google.com is read "www dot google dot com" by the secondary voice, not «www نقطة google نقطة com», and Arabic text gets Arabic names when NVDA is in English.
- **A speed of its own for the secondary voice**: «Secondary voice speed», in NVDA's Speech settings and in the settings ring, makes the voice that reads Latin text slower or faster than the main one. At 50, the default, both have the same speed; when you change NVDA's rate, both change together (suggested by husseinelrifai).
- **Filter the voices to download**: Download voices has a «Filter by» group with Gender, Quality (premium or compact) and Status (not installed, installed, update available), and a Sort by box: name, most downloaded, newest or smallest download. The list also shows each Fasih voice's download size and how many times it was downloaded.

### Voices

- **Smoother Premium voices**: fewer joins and a steadier melody. The pitch stored in the voice packs was not accurate enough, so pieces of different pitch could be joined; it is now measured again when the voice loads. There is nothing to download again. If you turned on a voice's network, Fasih learns it once more by itself.
- **Clean endings in Premium voices**: the crackle or buzz at the end of a letter or word such as سين and السلام, heard most in Khaled Premium with its network on or off, is gone, and so is the breath that could follow it.
- **Letters alone in Premium voices**: a letter or a very short word said alone is no longer hurried. Khaled Premium says أَلِفْ like the other voices (it said أَلِفٌ).
- **Intonation**: the compact voices give an exclamation its own tune, and the compact American English voices rise on a question and fall on an exclamation (contributed by a2hsh).
- **French voices speak vowels at their real length**: two vowels in a row (il a eu une fille, créer), and the last vowel or consonant of a phrase, were 15 to 35% shorter than in the recordings the voice was made from, so they sounded rushed. They now match them.

### Arabic reading

- **Newer Barq**: Barq is updated to Shamseddin's release of December 20, 2026 (PlanetBlindTech). It makes fewer mistakes, mostly in case endings: in tests on hand-vowelled news, about one word error in six fewer on its own, and one in twelve fewer with Rawi + Barq, the default. It knows about 17,600 more words and loads faster.
- **Text with its tashkeel**: a word you have fully vowelled is now read exactly as written. The diacritizer could change it before (مُبِينٌ، الصُّورِ، ثَمَّ).
- **The Qur'an**: all 6,236 verses were checked in the Uthmani script (Tanzil and King Fahd Complex texts), the script of the Indian and Pakistani mushafs, the mushaf of the reading of Warsh, and the ordinary spelling, and what Fasih misread was corrected. All of this also works with NVDA's Unicode normalization on.
  - The opening letters are said by name (الم، كهيعص، يس).
  - The special letters and signs are read as they should be (إِنَّ and هُدࣰى from the King Fahd text, أُو۟لَٰٓئِكَ، ٱلرِّبَوٰا۟، ٱلنَّبِىُّ، ٱلۡـَٰٔنَ).
  - A word before a pause sign is read as at a stop, and where the text marks it, مِّن رَّبِّهِمْ and مِنۢ بَعْدِ are joined as in recitation (mirrabbihim, mimbaʿdi).
  - In a Warsh mushaf, Warsh's own reading is followed: قَدَ اَفْلَحَ is qadaflaḥa, يُومِنُونَ has no hamza, and its signs (اَ۬لذِينَ، فِے، مُوس۪يٰ) are understood.
- **Tanween on alif maqsura**: معنًى، هدًى and مستشفًى inside a sentence are read with -an (ma'nan, hudan), wherever the tanween is typed; the ى was read as a ي (reported by mahmoudaboalkheer).
- **Pronunciation**: كُلَّهُ، لَعَلَّهُ and other words ending in ـلَّه no longer take the long a of the name of Allah; و، ف and ب before hamzat al-wasl are short (وَاسْتَمَعَ، بِاسْتِخْدَامِ); اُكْتُبْ and اُنْظُرْ start with u when speech starts on them; and قَالُوا before a colon or comma, مِائَة, بِيُوت and الْتَقَى are read correctly.
- **Letters and phrases**: a letter standing alone is named (المحور ص، ش.ق.ز), الى and ألى as typed are read إِلَى, and a built-in phrase such as لوحة المفاتيح takes its first word's case from the sentence (contributed by a2hsh). The fourth item of a lettered list (أ. ب. ج. د.) is read as دال instead of دكتور (reported by Abdulmajeed Almarzoqi).
- **Hijri dates**: a date written with numbers and هـ (15/3/1446هـ، 1447/09/01 هـ) is read with its Hijri month (ربيع الأول، رمضان، ذي الحجة); it was read with the Gregorian month of the same number (مارس، سبتمبر), and a date written year first was read as a division (contributed by RdyhALzbydy).
- **Dates with dashes or dots**: 15-3-2024 and 15-3-1446هـ are read as dates; they were read as a subtraction and a range (خمسة عشر ناقص ثلاثة إلى ...). After a preposition, يوم or بتاريخ, a day from the 20th on takes its right ending: في الخامس والعشرين من مارس, not والعشرون (contributed by RdyhALzbydy). A date with dashes or dots right before a full stop is read as a date too.
- **Time stamps**: 2026-12-19T10:30 inside Arabic text is read as a date and a time again when Mixed text is on automatic (reported by Abdulmajeed Almarzoqi).
- **Numbers in mixed text**: «Secondary voice first: numbers too», in Mixed Arabic and Latin text, now really gives the numbers in Arabic text to the secondary voice.
- **Text copied from some PDF files**: Arabic letters stored in their drawn forms (ﻣﺮﺣﺒﺎ) are read; such text was silent when nothing else was on the line.

### English and French reading

- **English words with two readings**: wind, lead, live, read, record, use, close, tear, buffet and about 130 others are now chosen from the sentence: on 1,615 test sentences the right reading went from 66% to 86%, against 69% for eSpeak.
- **English words**: about 26,000 words, most of them less common, were read with a vowel cut in two or without their r, among them covid, metadata, playable, placeholder, dragonfly and Avengers; they are corrected. The letter A inside letters is "ay", no longer "uh": 9:30 AM, NVDA, vitamin A.
- **English numbers**: $2.5 million, $50-$100, US$5, $20/month, 1939-1945, 15-20 people, 5pm-7pm, telephone numbers, July 4, 1920x1080, nvidia.com and street names (1428 Elm St.) are read as a person would say them.
- **French words with two readings**: they follow the sentence: je lis and un lis, je vis and une vis, je sens and le sens, le scanner and scanner un document.
- **French words**: about 9,000 more words, and corrections: peut-être, c'est-à-dire, quatre-vingts, euros, tiennent, 17, 18 and 22 to 29; exceptions, éditions, intentions and mentions no longer have a hard t. A word that is not in the dictionary is misread about six times less often.
- **French numbers**: -5 °C, 14:30, 06 12 34 56 78 with its zero, 02.03.2003, 1939-1945 and 2,5 M€ are read.
- **French letters**: a letter e by itself, or in letters spelled one by one (EDF), is no longer read like u.

### Neural and Phonon voices

- **English and spelling**: a capital letter is said higher, as with Fasih's own voices; in English text, Arabic punctuation is no longer voiced, and a dot inside a name such as package.json no longer makes a pause (contributed by a2hsh).
- **Letters in Phonon voices**: French, German, Spanish, Portuguese and Italian voices say letters in their own language; they were given the English names.
- **Phonon and memory**: when Fasih is closed or loaded again, the Phonon voice's helper now closes with it. Each time it stayed open with its model in memory, about 175 MB.
- **English neural voices**: Mixer English, Mixer English Lite and Mixer English Large can be downloaded again; the site they came from had closed its links (reported by PlanetBlindTech).

### Voice trainer

- **Steady volume**: a compact voice trained with the Linux script (train_compact_voice.sh) since 2.2 jumped in volume from one syllable to the next; it is steady again. New compact voices also no longer get suddenly louder at the end of a phrase, before a comma or a pause, on Windows too.
- **Labels**: hamzat al-wasl written with its vowel in a recording script (اُكْتُبْ، اِسْتَمِعْ) no longer gets a glottal stop (reported by Abdulmajeed Almarzoqi). A sentence the label maker cannot read is left out again instead of stopping the training.

## 3.0

- **Phonon voices**: a new window, Fasih > Phonon voices, downloads Gradium's Phonon voices in Arabic and other languages, with the runtime and language packs OnjLouis publishes for his Phonon add-on; new languages and voices show up there without a new Fasih. The Arabic voices (Bilal, Ammar, Suhaib, Asma, Zainab and Tala) are Fasih voices: they read Fasih's diacritics, your own harakat and the Qur'an exactly. The others are secondary voices, and also read passages in languages Fasih has no voice for. Every voice is matched to Fasih's own in loudness, speed and tone. On processors with AVX2, Fasih uses its own faster build of the Phonon engine with Gradium's smaller 8-bit Arabic model, so speech starts sooner (build proposed by a2hsh). Add voice file adds a voice of your own, such as one you cloned. Its Settings window has Phonon's own diacritics, the final haraka, variation, Wait before speaking so speech never breaks (a long sentence is spoken clause by clause, and each clause is heard only once it is fully made), making the next sentence while this one is spoken, letting the model speak faster at fast rates, the graphics card, and a log of what each voice is given (contributed by a2hsh).
- **Khaled Neural (beta)**: Riad Assoum's first trained neural voice, made from the same recordings of Khaled as the Premium and Compact voices. It is a beta: the hope is to train it on more data. Download it in Fasih > Neural voices.
- **Neural voice settings**: the Neural voices window has a Settings button with the vocoder to use (once both are downloaded), noise reduction, the fastest speed the model itself speaks at, and Wait before speaking so speech never breaks (on by default). A long sentence cut between two words no longer has a pause there.
- **Neural voices and Latin text**: a neural voice and the Fasih voice that reads its Latin text now follow each other without a stop; their sound used to come at two different rates, and NVDA's player waited for one to be heard before the other started.
- **Neural voices' pitch**: NVDA's pitch setting now raises and lowers their voice as it does Fasih's own voices; it used to change only how much their tune rose and fell.
- **Convert text to audio goes on where it stopped**: a conversion that was stopped or interrupted continues from where it stopped when you convert the same text again with the same settings. A part the voice cannot say is skipped with half a second of silence and listed in a text file beside the audio, instead of ending the conversion. The pauses you choose between sentences and paragraphs now follow the rate, and the conversion uses every processor core at below-normal priority, so NVDA and your other work still come first.
- **Progress you can hear**: downloads, updates, Convert text to audio and Diacritize text say their progress only while their window is in front, so working in another window you are not interrupted; when you come back, the next line says where it is.
- **Long sentences**: a new setting in NVDA's Speech settings, «Longest piece of a sentence», says how long a piece of a long sentence every voice is given at once, compact, premium and downloaded voices alike, when NVDA reads and in Convert text to audio (400 characters, as before); a sentence is cut only at a sentence end, a comma or a space. Set it to 0 and every sentence goes whole, however long, though speech may then take longer to start, and some compact voices lose a little pitch deep into a very long sentence.
- **The name of God**: it now joins the word before it as it is said: مِنَ ٱللَّه with its helping vowel instead of two consonants meeting, عَلَى ٱللَّه and فِي ٱللَّه with a short vowel, اللَّهُمَّ keeps its long a before a comma or a full stop, and تَاللَّهِ has one lam instead of three. Its vowels are fixed even right before a punctuation mark (اللهم. الله،), the case ending written on it is kept (اللَّهِ), and وَلِلَّه، فَلِلَّه، أَبِاللَّه and يَاللَّه are vowelled too, with one doubled lam each.
- **The name of God in Premium voices**: a Premium voice says the lam and long a of الله only from its own recordings of the name, so الله on its own or at the start of a sentence has its heavy lam, as والله and كالله already had; it was put together from other words (العلم and لله, whose lam is thin).
- **Qur'anic spelling**: words written the Uthmani way are read correctly: a madda over a long alif only lengthens it (ٱلسَّمَآءِ، ٱلضَّآلِّينَ، أُو۟لَٰٓئِكَ were read with a glottal stop), a dagger alif after a long vowel no longer doubles it (مُوسَىٰ، الصَّلَوٰة، الزَّكَوٰة، الْحَيَوٰة), and a final ya written as alif maqsura is read as a ya (فِى، ٱلَّذِى، هِىَ، ٱلنَّبِىّ), about 1,250 Qur'anic words in all.
- **Arabic numbers**: money with thousands, decimals or a currency name (1,500.75 دولار، $12.50) is read as money; «الساعة 13» and «الساعة 0» say their part of the day; phone numbers with a country or area code are read digit by digit; very long runs of digits are spelled out and can no longer freeze speech; and joined عبد names are split after و، ف، ب and ل too (وعبدالرحمن).
- **Arabic reading**: words written without their hamza, as in most chat and web text, keep their glottal stop (انا، احمد، الى), while the article and other wasl words still join. A wasl alif after the article is silent (الِاسْتِخْدَام), لِذَلِكَ and لِهَذَا keep their long a, and a sukun written on a long vowel keeps it long (يَقُوْلُ). A fully vowelled greeting from the dictionary no longer stops the rest of the sentence from being corrected. Dates written year first or in American order, ISO time stamps, 1,5 مليون, temperatures (12°C), times with AM or PM, and the titles د. and أ.د. are read correctly.
- **Faster everywhere, and much faster in Convert text to audio**: Aseel and Riad make their sound 30 to 45% faster and Elise about 15%, with exactly the same sound. Long sentences start sooner with every voice on Windows, and Premium voices choose their recordings sooner on slower computers. Fasih's final sound stage now runs in native code, about forty times faster. Convert text to audio is about 40% faster with one voice and more with each voice added, and uses up to 32 processor cores instead of 6 when there is memory for them.
- **Timing log**: to find where a delay comes from, put an empty file named profile in NVDA's Fasih-config folder and restart NVDA: Fasih then writes, in timing.log in that folder, when the text was ready, how long the voice took to choose and join each piece, and when the first sound reached NVDA. Remove the file and restart NVDA to stop it.
- **Premium voices at a pause**: a word ending in ة or ه said before a pause (نُقْطَة، مَدْرَسَة) dies away on its h like a breath instead of stopping short, which sounded like a hamza (نُقْطَأ), mostly in Khaled Premium.
- **Voice networks learn more from each voice**: a Premium voice's network now learns from all of the voice's joins four times over, so it picks the right recording more often (Khaled Premium: 95% instead of 92%). Networks learned before are learned again once, in the background. The Voice networks window shows, for each voice, whether its network is learned, how well it does, and whether it is on, and Learn again starts it afresh.
- **Rawi is smaller**: the diacritizer's weights take 2.5 MB instead of 9.7 MB, and it vowels just as well; its answers are the same on every processor.
- **English clock times**: a sentence that ends with a time in AM. or p.m. keeps its full stop, so it no longer runs into the next sentence (reported by Abdulmajeed Almarzoqi).
- **Ordinals in German, Norwegian and Turkish**: a sentence is no longer cut after an ordinal's dot, so «21. yüzyılın» and «3. Oktober» are read as ordinals and the sentence stays whole, while a sentence that ends with a number still ends there (reported by Abdulmajeed Almarzoqi).
- **Turkish voices**: a Fasih Turkish voice can be understood when RHVoice's own Turkish is installed too: while a Fasih Turkish voice is installed, RHVoice's Turkish language, which has the same name, and its Turkish voices are not loaded; once the Fasih Turkish voice is removed, they work again (reported by Abdulmajeed Almarzoqi).
- **Voice trainer**: a line with an ordinal, a thousands dot or a decimal (3. Oktober, 1.250, 1.5) is labelled as the reader says it, and an abbreviation (Mr., p.m.) is no longer taken for the end of a sentence; German decimals with a point (1.5 kg) are read. A recording you edit or replace is converted again, Stop is heard at once while the recordings are prepared, a job that was interrupted while writing its summary can resume, the free disk space is checked before training starts, and a user name in Arabic letters no longer stops the labelling (reported by Abdulmajeed Almarzoqi).
- **Smaller download**: the English dictionary is carried once instead of twice (once for the English voices and once for the bilingual ones), and the Breathiness settings of Aseel, Elise and Riad are made from each voice when you choose them, the same voice to the last byte, instead of being carried as nine extra files, and the voice samples are played from the voices page instead of being carried in the add-on: about 11 MB less in all. Fasih writes the bilingual voices' copy of the dictionary the first time it starts.
- **Neural voices**: a helper that does not answer is stopped after a time limit (when it starts, while it speaks and when it is stopped) instead of leaving NVDA silent; a damaged English model no longer turns NVDA's eSpeak off for every English neural voice; their text reader is checked before it runs; and they are closed when another synthesizer is chosen, even if speech was stuck.
- **Speech that stops and starts**: after you interrupt speech, the next sentence no longer waits for the interrupted one to finish preparing; a sentence that cannot be spoken still lets say all move on; Rawi and Barq are let go when you switch to another synthesizer; and pausing pauses everything that is playing.
- **Saved settings**: Fasih takes part in NVDA's settings like every synthesizer (saving and configuration profiles), Convert text to audio and other programs no longer save their rate and voice as yours, and a voice that was briefly missing (during an update) comes back at the next start instead of being replaced for good.
- **Fasih in other programs**: a Stop is taken even while the voices load the first time, a stop no longer garbles the sound that follows, and an odd-sized piece of sound no longer turns into noise.
- **Downloading voices**: a voice or language from RHVoice's catalogue with no checksum is refused, and so is one whose zip holds anything but voice data, which would have been installed as an NVDA add-on; a download is kept only once its checksum matches, an interrupted one leaves nothing behind, and the online sample is cached in Fasih's own folder. Free disk space is checked before a download starts, and a failed download says what to do: a file cut off can be tried again, while a file the voice list does not describe, or one no longer on the server, is reported to the developer instead.
- **Premium voices**: a damaged voice file is refused instead of crashing NVDA, and a voice that learns its network in the background stops cleanly when NVDA closes.
- **Accessibility**: progress bars say what they are for, the download window starts on Cancel instead of on a box that is read again every half second, and the credits name the source of Elise's recordings and Barq's author.
- **Neural voices at fast rates**: their speed is changed with Sonic, as Fasih's own voices are, so they stay smooth at a screen reader's faster rates instead of sounding choppy (reported by Abdulmajeed Almarzoqi).
- **Neural and Cadence Pulse voices**: NVDA's volume makes them as loud as Fasih's own voices at every setting, not only at 50; they were much quieter at low volumes and silent at 0 (contributed by a2hsh).

## 2.22

- **A main voice that cannot start**: when the neural or Cadence Pulse voice chosen as Fasih's main voice cannot start, an installed Arabic voice reads instead and Fasih says once which voice it is using, instead of NVDA staying silent.
- **Mixed Arabic and English text**: a long run of numbers next to other text can no longer freeze NVDA, Arabic-Indic numbers before English text are read, the Arabic percent sign (٪) is read, and a number sent alone right after English text is read in English.
- **Weekday names**: Monday to Sunday are said whole in the English voices and the bilingual voices; their last syllable, «day», came out as a strange sound, and the bilingual voices left the word out.
- **Diacritizer**: when Rawi does not answer (on a slow start, or when it keeps failing), Barq adds the harakat instead of the text being read without them, and a lasting failure is said once; when Barq cannot load, Fasih says once that Rawi is used.
- **English**: ordinals (21st), clock times (3:05 pm) and short weekday and month names in dates (Mon, 5 Jan; Mon-Fri) are said in full by the English and bilingual voices, and the English dictionary knows more words.
- **Convert text to audio**: you choose how much silence comes between sentences and between paragraphs, from the voice's own short pauses, as when NVDA reads, to 3 seconds.
- **Check for updates**: Fasih installs a downloaded update only when it is the version that was offered and its SHA-256 matches, a release without a SHA-256 is refused, the download goes to a folder of its own, and a second check while one is running says that Fasih is already checking.
- **Fasih in other programs**: the step Windows asks the administrator to approve installs only the files that were checked before it asked.
- **Voices**: every voice in the download list carries a SHA-256, so no voice is installed on a weaker check, and a damaged voice patch is left out instead of damaging the voice.
- **Progress you can hear**: downloads, updates, Convert text to audio and Diacritize text say how far they are every 10 percent, at most every 15 seconds, and an update says when it is downloaded and checked, before NVDA asks whether to install it.
- **Install voices**: Install now names the voices it will download, about how much that is, and asks before it starts.
- **Sound settings**: after you change a sound setting, Fasih says when it is applied.
- **Removing Fasih**: Fasih in other programs is removed with its language packs too, not only its voices.
- **Speech**: a message made only of punctuation is no longer emptied, and the speech log keeps only the length of the last text, never the text.
- **Voice trainer**: the status box can be read while a job runs, because it changes at most every 15 seconds.
- **Cadence Pulse voices**: their files are checked again each time a voice loads, so a file changed after it was installed is refused, and only the files named in Fasih's own list are ever loaded.
- **Premium voices without a stop after the first syllables**: a premium voice, Riad Premium most of all, no longer says the first two or three syllables of a sentence, stops, and goes on. The sound it already had waited for the next part of the sentence; it now goes to the speakers as soon as it is made. On a slower computer, a premium voice also waits until enough of the sentence is ready to carry on without a stop; on a fast computer it starts as soon as before, and the voice sounds exactly the same.
- **Smaller download**: the add-on carries each built-in voice once, about 33 MB less (78 MB instead of 110 MB, as Windows shows them); Fasih writes the voices' working files the first time it starts, which takes a moment once, and before the voices are offered to other programs.
- **Licences**: the add-on carries the licence texts of Fasih and of the work it includes, in its licenses folder, with a list of who wrote what (THIRD-PARTY.md).
- **Help**: the voice terms, the number of voices, the premium voice names and sizes, and the training page match what is released.

## 2.21

- **Cadence Pulse voices**: a new item in the Fasih menu, Cadence Pulse voices, downloads Cadence Pulse, a small offline speech engine by Zakaria Belhadi (Notex29), with its Arabic voices Tariq and Layla and its English voices Daniel and Claire (each also in its earlier «Legacy» tuning). A voice needs the engine (about 0.4 MB) and its language (Arabic about 0.15 MB, English about 2.8 MB), and the window adds the engine when it is missing. The files come from the author's own repository and each one is checked before it is installed; the engine's licence is saved beside them. Tariq and Layla appear in NVDA's voice list tagged Cadence Pulse and read Fasih's own text, with its diacritizer, numbers and pronunciation dictionary, at the speed and loudness of Aseel. Daniel and Claire are secondary voices for Latin text, at the speed and loudness of Bdl. Cadence Pulse is free to use but is not part of Fasih and is not open source.
- **A downloaded voice removed while in use**: when you remove the Cadence Pulse or neural voice you are speaking with, a Fasih voice reads instead of silence.
- **Hamzat al-wasl after two prefix letters**: words such as ووالله، وبالكتاب and فبالله are read, and the rest of their line is no longer lost; وَالِد and بَالِغ are read as before.
- **Premium voices start faster**: the first sound of a long sentence comes as quickly as with compact voices, and a slower computer no longer pauses shortly after a sentence starts. The next sentence is diacritized while the current one is spoken.
- **Voice networks**: a Premium voice with its network on chooses its recorded pieces faster, with the same result.
- **Light case**: the -an of a word ending in alif and hamza (بناءً، مساءً) is read, as it is on an alif (contributed by a2hsh), and so is the -an on a hamza over alif (خطأً، مبدأً).
- **English and French voices never read Arabic**: installing an English or French voice (Amy, Arthur, Evan, Gilles Premium) no longer offers to restart and speak with it, which made Arabic read by that voice or left Fasih unable to start. Only a new Arabic voice is offered, and if a voice for other languages was saved as Fasih's voice, Fasih goes back to an Arabic voice.
- **Neural voices**: after speech is stopped, the next sentence is no longer heard as the end of the one that was stopped (every sentence after it came one behind).
- **English neural voices**: when the chosen English neural voice cannot start, Fasih's own English voice reads the Latin text instead of leaving it out, and the neural voice is tried again a minute later; a word its text reader cannot handle no longer makes it hang. They use NVDA's own eSpeak NG when it can, so nothing more is downloaded for them. With only English neural voices installed, the Neural voices window says to choose one as the secondary voice.
- **Word documents**: Convert text to audio and Diacritize text no longer read a document's field codes (a table of contents was read as «TOC \o 1-3 \h», page numbers as «PAGE»), and Diacritize text leaves out text that tracked changes deleted.
- **Check for updates**: a newer German, Norwegian or Turkish language pack is found and offered too.
- **Report a problem**: when Fasih could not start, the copied description says why.

## 2.2

- **Getting started and help**: the help page now starts with the steps from the downloaded file to Arabic speech, what to do when something goes wrong, and what removing Fasih does. After Fasih is first installed it asks once whether to use it as NVDA's voice (No is the default). Tools > Fasih has Help, and Report a problem, which copies a short description of your setup, without any text you read, and opens the page where problems are reported.
- **Fasih says what went wrong**: when Fasih cannot start, the next start says so in plain words and names the synthesizer NVDA is using instead; it is no longer offered in NVDA's list where it cannot speak. When a voice you chose is no longer installed, Fasih names the voice it is using instead (it always said Aseel), for any voice and for the voice for other languages, not only for the voices that became downloads in 2.0. At most one such message appears per NVDA start.
- **Downloads**: a failed download says why, in one sentence: no internet, not enough space, a damaged file, or the server did not send it. Fasih's voices are checked with SHA-256. A voice file that is damaged, or that contains files that are not part of a voice, is refused before installing.
- **Removing Fasih**: Fasih asks once whether to remove the voices you downloaded and its settings and dictionary too (No keeps them), and removes Fasih in other programs from Windows' voices.
- **Zero**: 0 alone, and 0 in numbers, keys and spelling, is read as صفر (and zéro in French); the language data read it as nothing and could make the engine loop.
- **Speech that was refused**: a sentence the engine refuses is tried once more without its symbols, and if that fails too a short low tone marks it, so say all goes on and you know something was skipped. A stop now also interrupts the preparation of short text, and an error while preparing speech no longer leaves say all waiting. Text that was read never goes to the log.
- **Mixed Arabic and Latin text**: a web address is read whole (it was cut at = with the rest in Arabic), «iPhone 15 Pro» stays one English phrase, «الساعة 5 PM» is «الساعة الخامسة مساءً» and «الرسم 20 USD» is «عشرون دولار», a passage marked with its language reaches that language's voice even when it holds only a date or a price, a region is matched first (en-GB finds a British voice), and accented Latin words (café, à la livraison) stay whole. Text in a script no voice reads (Cyrillic, Chinese and so on) is announced as «نص بلغة أخرى» instead of being dropped.
- **The «la» rule**: an English or French «la» (LA, à la livraison) is no longer read as the Arabic negation «لَا»; that reading applies only inside Arabic text.
- **Pronunciation dictionary**: each entry applies once, to the text as written, so one entry no longer rewrites what another produced. A dictionary file that cannot be read is kept aside and said, instead of being replaced by an empty list when you press OK; an entry with an empty «Said as» is reported; Remove asks first.
- **Your own harakat win**: a word you vowelled is no longer changed by Fasih's table of names and places (عُمَان stays عُمَان, حَسُنَ stays حَسُنَ).
- **Amounts and dates**: $12.50 in Arabic text is «اثنا عشر دولار وخمسون سنت» (with the minor unit of each currency), $0.005 is no longer cut to zero, and 31 February is not read as a date (Arabic, English, French). In English, £0.00 and ¥0.50 are no longer read as nothing and 2,50 € is two euros fifty, not 250 euros.
- **Qur'anic text and full case endings**: a hamza written on a tatweel (سُـِٔلَ) is read as a hamza; Full case endings now keeps the vowel of the last word too, instead of applying the pausal ending.
- **French**: no more invented «v b» endings (Nous mentions), no liaison before an aspirated h (les haras, les héros), and a-t-elle without a second t.
- **Diacritizer**: when Barq cannot load, Rawi diacritizes instead of nothing, and Barq now also works on processors without AVX2. When Rawi fails repeatedly, NVDA's log says so.
- **Settings ring**: the sound-quality settings (Clarity, Breathiness, Sharpening, Consonant repair, Livelier sound) are no longer in the ring, where passing over them rewrote the voice files and reloaded the voice; they stay in NVDA's voice settings. The voice list shows each voice as «Riad, male, compact».
- **Spelling**: letter names spelled in one go are no longer joined into one word (أَلِفبَاء), and a letter read on its own keeps the vowel written on it (بَّ).
- **Premium voices: pitch and intonation**: raising or lowering the pitch of a Premium voice now changes only the pitch, period by period, and keeps the speaker's timbre (it used to make the voice sound like a smaller or bigger person). A question now rises at its end and a statement falls, and a pause inside a sentence rises a little, even when the recorded pieces chosen do not; only the end of the phrase is touched, and what the recordings already do is not doubled.
- **Voice networks (Premium voices)**: a new item in the Fasih menu, Voice networks, lists the installed Premium voices; checking one gives it a small neural network that has learned from that voice's own recordings how its sounds really follow one another, which Fasih then uses to choose the recorded pieces it joins, so joins follow the way the speaker talks. A voice learns once, when you first check it, in a window with a progress bar and a Cancel button (one to three minutes, while you go on using NVDA), and keeps what it learned with the voice (about 25 MB for a large voice); unchecking it switches the network off at once and keeps what was learned, and checking it again uses it from the very next sentence. The recordings themselves are played as they are.
- **Premium voices sound smoother**: two recorded pieces are joined without a seam only when they really follow each other in the same recording, and a fade is applied only on the side where a piece meets a different recording, not on both ends. Between the parts of a long text read in pieces, the last 10 ms is held back, so a join that continues the same recording plays as recorded instead of being faded. A sound the voice has no recording of is replaced by the closest similar sound, instead of being left out.
- **Premium voice files are checked**: a damaged or incomplete Premium voice is refused when it loads, instead of producing noise or stopping speech; voice folders with non-Latin names (an Arabic Windows user name) load.
- **English list items**: in a numbered list whose items are in English (web pages, Word, Outlook), the number is read in English with its item, instead of «واحد. Open file» (reported by a2hsh). When Arabic is chosen first for mixed text, numbers stay Arabic as before.
- **Downloading voices**: the dialog opens on Fasih's own voices, with the Language box first: those in NVDA's language when Fasih has some (English, French), otherwise its Arabic voices. Fasih's English and French voices are listed under English and French («English: Fasih voices», «French: Fasih voices») instead of under Arabic (contributed by islambenmebarekdz-collab). After you install a Fasih voice, it offers to restart NVDA and speak with it.
- **English dates**: with an American English voice, a date like 04/12/2026 is read month first (April twelfth); British and Arabic-accented English voices still read it day first.
- **English and French words no longer spelled or turned into Arabic**: «ai» in English and the «j'ai» of French are read as words, not spelled A, I, and the abbreviation AI is still spelled; French «la» and English words such as boy and earth are no longer read in Arabic letters. The days of the week end in «day», not «dee» (Monday, Friday), with English and bilingual voices alike.
- **Short texts get better harakat**: a word read on its own, a menu item or a short line (fewer than eight Arabic words) is now diacritized by Barq when Rawi or Rawi + Barq is chosen, because Rawi needs a sentence around a word to read it well: a word alone gets the right harakat 93% of the time instead of 58% with Rawi and 92% with Rawi + Barq. Longer text is read exactly as before.
- **Proofreading**: a new voice setting, «Proofreading: read the harakat exactly as written», for checking vowelled text (a lesson, a poem, the Qur'an in Uthmani script): Fasih changes none of the harakat you wrote and applies no pausal ending, the mushaf's pause signs are pauses and a verse number is read apart.
- **Lines that start with punctuation**: a line beginning with «:» or «...» is read instead of being silent.
- **Footnote marks**: superscript footnote numbers (word¹) are read apart from the word.
- **Update check**: the automatic check no longer opens a window over what you are doing; it says once that an update is available and where to find it.
- **Clearer names**: the synthesizer is listed as «Fasih (فصيح)», the voice download dialog no longer says RHVoice, and the help says what rate 50 means.
- **Emojis and versions**: keycap emojis (1️⃣, #️⃣) are named, and in English «v1.12.20» is read as a version.
- **Fasih in other programs**: the folder the SAPI5 voice is loaded from can now be changed only by administrators (every user could change it), and when an update brings a new version of it Windows asks once for permission; until then the voices are hidden rather than run against a different version. A program is told when speech failed, a stuck speech host no longer freezes the program, and the reading stays in step with the sound. The speech host other programs use is now kept in its own folder, installed, updated and removed with the add-on itself, so updating Fasih in NVDA no longer pulls files from under a program that is speaking.
- **Voice trainer**: a voice that says nothing is reported as failed instead of finished; a step that failed no longer counts as done when training continues; the prune and pack steps no longer run again on every resume; computers with more than 61 processor threads can train (one core is left for NVDA).
- **Digits in other forms**: fullwidth (０), superscript (⁰), subscript (₀), mathematical (𝟎) and circled (⓪) digits are now read as numbers, a fraction such as ½ or ⅕ on its own is read as a word, and «3½» is «ثلاثة ونصف». They used to reach the speech engine as they were, which has no rules for them; with a 0, that could make it freeze (thanks to Abdulmajeed, who found it in the Apple version).
- **Two of something, as WhatsApp writes it**: «2 رسالتان», «2 ساعتين» or «2 ملفين», where the noun is already a dual, is now read «رسالتان», «ساعتين», «ملفين», instead of being made dual a second time («رسالتانان»). «2 رسالة» is still read «رسالتان», and «1 رسالة واحدة» no longer says «واحدة» twice.
- **German, Norwegian and Turkish**: Fasih can now read these three languages, so anyone can train a German, Norwegian (Bokmål) or Turkish voice, compact or premium, with the voice trainer. Each language is a download in Download voices (German: Fasih language and voices, and the same for Norwegian and Turkish) and comes along when you install a voice in it. German and Norwegian read from large pronunciation lexicons (with Norwegian's tonal accents) and split long compounds such as Bundesverfassungsgericht into words they know; Turkish reads its spelling by rule, with its long vowels, soft g and word stress. Numbers, years, ordinals (3. Oktober, 17. mai, 3. sınıf), dates, times, prices, percentages and common abbreviations are read in words, and in Turkish a suffix after a number (2023'te) too. No voices exist in these languages yet.
- **NVDA 2027.1**: Fasih is ready for NVDA 2027.1 (its betas included) and still works with every NVDA from 2026.1, so NVDA 2027.1 no longer marks it as incompatible. It was checked against NVDA 2027.1's own code, its new Python and its new wxPython. When NVDA closes or changes synthesizer, Fasih now lets NVDA keep its settings the way NVDA expects.
- **Choose how Arabic numbers and abbreviations are read**: new checkboxes in the voice settings (NVDA's Speech settings, with Fasih chosen) let you turn off each of these: numbers agreeing with the word they count (switch it off to hear 2 رسالة as «اثنان رسالة» instead of «رسالتان»), dates in words, times in words, prices with their currency, abbreviations read in full (د. and ص 45), honorific signs read in full (ﷺ, (ص), (رض)), and codes and phone numbers read digit by digit. A new option adds the Hijri date after a date; it is off unless you turn it on. Everything else stays on by default, as before.
- **Convert text to audio**: a new item in the Fasih menu makes an MP3, Opus or WAV file of a book, a document or pasted text, with the Fasih voice, voice for other languages, rate, pitch and volume you choose in the window, saved where you choose. It reads plain text, Word, OpenDocument, RTF, EPUB, FictionBook, web pages and Markdown, and old Word files and PDF through Microsoft Word when it is installed. Several voices speak at once, one for each processor core but one, so a minute of speech takes about a second or two on a computer with four or more cores. Rate boost is there too. It works whatever synthesizer NVDA is using, NVDA keeps speaking while it runs, and a progress bar says how long is left.
- **Neural voices (optional)**: a new item in the Fasih menu, Neural voices, downloads neural Arabic voices by nipponjo: the MixerTTS models (full and Lite) and FastPitch, four speakers each, with the Vocos vocoder at 22 or 44 kHz. Nothing neural comes with Fasih: a neural voice appears in the voice list, tagged «neural» like «compact» and «premium», only once the neural engine, a model and a vocoder are all downloaded, and the window downloads whatever of the three is missing. Their Latin text is read by Fasih's English voice, as with the other Arabic voices, and every speaker is as loud as Fasih's other voices. Fasih reads for them what their own text reader gets wrong: the name of God after bi-, wa-, fa-, ta- and li-, hamzat al-wasl at the start of speech, the silent alif of ذَهَبُوا, and -an on alif maqsura; and they pause between sentences as the other voices do. They speak at the same rate as Fasih's other voices at every setting, Rate boost included, which speeds them up with WSOLA so they stay clear and keep their pitch. They run in a separate program, never inside NVDA, start speaking within a fraction of a second, never stop in the middle of a sentence (on a slower computer they start a little later instead), and stop at once when told to; compact and premium voices are untouched. They also work in Convert text to audio and in other programs. English neural voices (MixerTTS, LJ Speech, in three sizes) can be downloaded too, with the English text reader eSpeak NG, and chosen as the secondary voice for Latin text, of the neural voices and of Fasih's own; they are tagged neural, speak at the rate and volume of Fasih's English voice, and use the same Rate boost. In the Neural voices window, Space says whether an item is now checked or not checked. Only for the neural voices, Fasih also corrects what their text reader gets wrong: كان، كاتب، واحد with their long a, word-final -nā inside a sentence (لنا، إننا، يحدثنا، وطننا) no longer heard as -an, هذا، ذلك، لكن، أولئك، هؤلاء، الرحمن، إله، طه، داود، عمرو، مائة as they are said, -an at a pause read as -ā, shadda with nunation (جدًّا), a word starting with hamzat al-wasl and a doubled letter (اتَّصل), ta marbuta and a long a at a pause, the vowel of a final pronoun ha inside a sentence (سألتُهُ), and words such as نشرت that were read from the wrong entry of the irregular-word list. Checked with a speech recognizer on 45 sentences, the neural voices now come close to Aseel.

## 2.1

### Voices

New voices are published in the download window as they are ready, whatever the version of Fasih, so they are not listed here.

- **British English**: Fasih now comes with a British English language (Received Pronunciation), so British voices such as Arthur can be chosen as the English voice: London, schedule and car are said the British way.
- **Smoother premium voices**: the engine now builds each sentence from longer stretches of recording, with about a fifth fewer joins, so sentences sound less pieced together. This works for every premium voice, without downloading them again.

### Fasih everywhere

- **Fasih in other programs (SAPI5)**: Tools > Fasih > Fasih voices in other programs lists Fasih's voices among Windows' voices, so JAWS, Balabolka and other book readers, and any program that uses Windows voices can speak with them, in 64-bit and 32-bit programs alike. They speak through the add-on itself, with your Fasih settings, your pronunciation dictionary and everything Fasih knows about reading Arabic, so they read exactly as Fasih does in NVDA, and when Fasih is updated, or a voice is installed or removed, the other programs follow at the next NVDA start. Windows asks once for administrator permission, to register them; turning them off and on again afterwards needs none. The first time, it downloads python.org's small Python (11 MB, checked), unless the voice trainer has already brought one. Programs that follow the reading get the sentences and bookmarks.

### Download voices

- **Several voices at once**: in the download window, Space checks or unchecks a voice, and Install, Remove and the new Save button act on all the checked voices (or on the current one when none is checked). Several voices are downloaded one after the other, and removing them asks only once.
- **Save voices to a folder**: Save to a folder keeps voices as voice packs (.zip), to install later with Install a voice from a file or to share, or as ready add-ons (.nvda-addon), which install by opening them. A voice already installed is exported from your computer; the others are downloaded.

### Make your own voices

- **The voice trainer**: Tools > Fasih > Train a voice makes a new Fasih voice from your own recordings, on your computer, the same way Fasih's voices are made. It walks you through a few steps, each explained: the language (Arabic, English, French, or Arabic and English in one bilingual voice), the quality (compact or premium), the speaker's gender, and the recordings. Pick a folder, a zip file or the files themselves, and the trainer works out on its own which text goes with which recording: a metadata.csv or other table of names and texts (LJSpeech, Fasih's numbered recording script, Hugging Face audio folders), a JSON file, a text file next to each recording, or a numbered list of sentences. WAV, FLAC, MP3, OGG and Opus all work, and Arabic texts without harakat can be diacritized with Rawi and Barq first. Give the voice a name in Latin letters and in Arabic, and it records a sample in which it introduces itself by that name. While it trains, the window shows the stage, how much is done, the time so far and the time left, and says each new stage. Stop keeps what is done and Continue goes on from there, even days later. The training carries on if you close the window or NVDA, the computer is kept awake meanwhile, and Fasih tells you when the voice is ready. Then you can listen to it, install it, or submit it to become an official Fasih voice, with its source and licence. It runs on Windows itself: the first time, it downloads its own copy of Python and the libraries it needs (about 120 MB, each file checked), with no administrator rights, no restart and nothing else to install.
- **Install a voice from a file**: Tools > Fasih > Install a voice from a file installs a voice pack from the trainer or from anyone else, official or not, as well as RHVoice voice add-ons and zipped voice folders.
- **Bilingual voices built in**: the Arabic and English language that bilingual voices speak now comes with the add-on.

### Reading

- **Rawi + Barq, the new default diacritizer**: Rawi reads the text, and wherever it is unsure of a word, the whole word is taken from Barq, since the two make different mistakes. It makes fewer mistakes than either one alone: in a test of Modern Standard Arabic news and articles, about one word error in seven fewer than Rawi. If you used Rawi, the default of 2.0, Fasih switches you to Rawi + Barq once; you can pick Rawi again in the Diacritizer setting, and Fasih keeps your choice. Rawi and Barq remain available on their own there.
- **Rawi without onnxruntime**: Rawi now runs on Fasih's own small engine, with exactly the same results, a faster start, and a smaller add-on.
- **Newer Barq**: Barq, the diacritizer you can choose instead of Rawi, is updated to Shamseddin's release of December 2, 2026. It makes fewer diacritic mistakes, especially in case endings, and knows about 4,400 more words.
- **صلى الله and similar phrases**: a long vowel before the article is now shortened even when its letter carries a shadda, so «صَلَّى ٱللَّهُ» is read ṣalla-llāhu, not ṣallā-llāhu.
- **Better English**: the English voices now read what a screen reader meets every day the way a person would: money ($12.50 is twelve dollars and fifty cents, £5, €20), dates (2026-12-04 is the fourth of December twenty twenty-six), decades (the 1990s), percentages, units (10 km), keyboard shortcuts (Ctrl+Alt+Del is Control Alt Delete, Alt+F4), web and e-mail addresses, file names, Windows paths, abbreviations such as e.g., i.e., etc. and Dr., Roman numerals such as World War II and Henry VIII, and camelCase or snake_case names. Before, many of these were dropped or garbled. This also helps bilingual voices.
- **Better French**: single letters are now named properly when you move by character or spell (A, É accent aigu, Ç cédille, W double vé), where Elise used to say «caractère soixante-cinq». Acronyms such as PDF and SNCF are spelled with French letter names, and dates, units, °C, keyboard shortcuts, web and e-mail addresses, Roman numerals (Louis XIV, XXIe siècle) and common English words such as week-end, e-mail and Windows are read correctly.
- **Larger English and French dictionaries**: the English dictionary grows from about 118,000 to about 249,000 words and the French one from about 246,000 to about 360,000, with corrections, so far fewer words are guessed from their spelling. English now knows words like hotkey, readme, emoji, GitHub's neighbours and many Arabic names (Khaled, Haytham, Aseel); French now says weekend, YouTube, Google, Windows, bug, podcast, inférence and authentiquement correctly, and no longer misreads common words such as fasse, tir and viennent. In a test of 20 everyday French sentences, the words Whisper misheard fell from 19% to 9%. The words the voices were trained with keep their pronunciation, and speech starts just as fast.
- **Words spelled alike**: English and French now look at the words around a word spelled like another to choose its reading. In English, "Read more" is no longer heard "red more", a Close button says close as in closing, and "I use", "excuse me", "record the record", "where they live" and "a live stream" are each read the right way, as are about 60 more words such as present, update, object, separate and bass. In French, «ils président» and «les poules couvent» drop their ending, «nous portions» is said with a t, «six livres» and «dix jours» lose their final consonant, «ils sont tous là» and «en plus» keep their s, and «à l'est» means the east.
- **Questions sound like questions**: a sentence ending in ؟ now rises at the end, so «هل أنت بخير؟» is no longer read like a statement. This works for every compact voice already installed, without downloading them again.
- **The Qur'an in the Uthmani script**: the Mushaf's own marks are now read properly. The dagger alif is a long a (مَٰلِكِ is māliki, not maliki; ذَٰلِكَ, ٱلصَّلَوٰة), the small waw and ya after a pronoun are long vowels (إِنَّهُۥ، بِهِۦ), letters marked as silent are left out (أُو۟لَٰٓئِكَ), the Mushaf's forms of sukun and tanween are understood, and the signs where stopping is required or preferred give a pause.
- **Written case endings are kept**: in fully vowelled text, such as the Qur'an, poetry, hadith and school books, every ending the author wrote is now read, instead of being dropped mid-phrase as in everyday reading.
- **Names, places and dialect**: about 480 names, places, brands and common dialect words now have fixed vowels, among them about 160 classical and modern names found automatically in large vowelled corpora, where the diacritizers, trained on Modern Standard Arabic, often guessed wrong: رِيَاض، بَيْرُوت، طَرَابُلُس، يُوتْيُوب، ٱلْكُمْبْيُوتَر, and Levantine, Egyptian, Gulf and Iraqi words such as شُو، هَيْك، كْتِير، هَلَّق، بَدِّي، إِزَّيَّك، دِلْوَقْتِي، وَايِد، مَاكُو.
- **Breathing in long sentences**: a long stretch without punctuation now gets a short pause where a reader would take one. A small model, trained on millions of words of punctuated Arabic, decides where: 87% of the pauses it adds fall where a writer would have put a comma or a full stop. It adds less than a millisecond per sentence.
- **Ordinals**: «الفصل 3» is now «الفصل الثالث», «الصفحة 12» «الصفحة الثانية عشرة» and «الحرب العالمية 2» «الحرب العالمية الثانية»; counts such as «الصفحة 12 من 340» and room or bus numbers keep the plain number.
- **Times**: one o'clock is now «الساعة الواحدة», not «الأولى», so 01:05 م is «الساعة الواحدة وخمس دقائق مساء». A quarter or twenty to the hour counts from the next hour, so 12:45 is «الواحدة إلا ربعا», not «الثانية عشرة إلا ربعا». «الساعة» is no longer said twice in «الساعة الآن 1:00», and twenty past is «والثلث».
- **Durations are durations**: 0:05 after a voice message, a call, a video or a word such as المدة is now read «خمس ثوان», not «الثانية عشرة صباحا وخمس ثوان». A time is read as a time of day only when it is one: after الساعة, with ص or م, or in a range such as من 9:00 إلى 5:00.
- **One and two before a word**: «1 رسالة» is «رسالة واحدة» and «2 رسالة» «رسالتان», as Arabic says them, instead of the bare numbers.
- **Dates, codes and other numbers**: ISO and dotted dates (2026-12-06, 6.12.2026), verification codes and PINs (read digit by digit), phone numbers, °C and °F, fractions such as ½ and ¾, and thousands written with dots are now read properly.
- **Words no longer run together**: what NVDA says in separate pieces, such as a file name and its position in a list, is kept apart, so «Fasih.nvda-addon 1 of 4249» is no longer heard «addonone of», nor «file.pdf 4 of 10» «pdffour». Long file extensions are read as words (nvda-addon is N V D A addon, not spelled out letter by letter).
- **No more clicks during say all**: NVDA marks its place in the text as it reads, and when a mark came before Fasih had sound ready, Fasih sent it along with a millisecond of silence. In the middle of a word, that cut the voice to nothing and back, which was heard as a click. The mark now waits for the next sound, so the voice is never interrupted.
- **No more silent sentences**: a sentence that began with punctuation was not spoken at all, often along with what came after it. This happened with text like «: "كان»، «... السلام عليكم», and when reading continuously, where a line could start with leftover punctuation such as «». يا» or «). قال», or numbers following «))].». Every word is now spoken, and the pause the punctuation stands for is kept. This affected the English voice too.

## 2.0

### Voices

- **Premium voices**: a new kind of voice to download, Aseel Premium, Haytham Premium, Jamal Premium, Leen Premium and Zayd Premium, made of real recorded speech chosen and joined unit by unit rather than generated, so they sound like the person. The download window marks each voice as premium or compact.
- **Haytham (هيثم), a new voice to download**: trained on seven and a half hours of natural, expressive speech, with breaths and the wide pitch range of a human reader. He is the most natural Fasih voice.
- **Leen (لين)**: a female voice trained on the Leen Arabic Dataset from PlanetBlindTech's BayanTTS, also available as a premium voice.
- **Bassel (باسل) and Rana (رنا)**: a male and a female voice from the same family as Sami and Nour, each trained on six to seven hours.
- **Hadi (هادي)**: a male voice from a professional speaker's recordings, the smallest Fasih voice (2.5 MB).
- **Listen from the internet**: voices added after your copy of Fasih was built play their sample from the internet in the download window, so every voice can be heard before you install it.
- **Only updated voices are offered as updates**: "Check for updates" no longer offers voices that have not changed.
- **Voice descriptions in your language**: the download window shows a description of the selected voice, in Arabic when NVDA is in Arabic, and downloaded voices are described in Arabic in NVDA's add-on manager too.

### Reading

- **Normal voices with NVDA in French**: with NVDA's interface in French, and other languages that write decimals with a comma, every voice sounded high-pitched and fast. They now sound as they should.
- **No more silent sentences**: a sentence that contained a word the voices could not pronounce (for example one with a rarely used letter) was not spoken at all. Now such a word is left out and the rest of the sentence is read; پ چ ژ ڤ ڨ گ ک ی are read as letters, with their vowels.
- **Barq 3**: Fasih now uses Barq 3, the newest version of PlanetBlindTech's engine by Shamseddin. In my tests it makes fewer mistakes than 1.3.1's Barq on classical text, Rawi's own test, news and the independent SadeedDiac-25 benchmark, and about as many on modern sentences.

### Help

- **Up-to-date help**: the English and Arabic help pages now always match the current version.
- **Full documentation in Arabic**: I wrote complete documentation in Arabic, in the docs/ar folder of the repository: installing and updating, every voice and where it comes from, with measurements comparing premium and compact voices, every setting, how the code and the engine work, training your own voices, and building the add-on.

### Training your own voices

- **Train from a fresh copy of the repository**: one command (`bash unit/build_engine.sh`) fetches and builds everything training needs, and both training scripts find it on their own. Compact training now finishes a voice exactly like Fasih's own, with its quality settings and modulation postfilter, and works with recordings whose names are not zero-padded. A new script, `unit/prune_voice.sh`, makes a premium voice smaller without an audible difference.

## 1.3.1

- **Barq is more accurate and faster**: Fasih now uses the newest version of Barq, PlanetBlindTech's engine by Shamseddin, with tighter grammar rules and wider word context. In my tests it makes about a third fewer mistakes than 1.3's Barq on modern sentences and news, and fewer on classical text, where it now does better than Rawi; it is also several times faster than 1.3's Barq. Choose it under Diacritizer in NVDA's voice settings.
- **Aisha (عائشة), a new voice to download**: a female voice trained by PlanetBlindTech with Fasih's recipe, matched to the other voices' pace and loudness. Find her in Tools > Fasih > Download voices > "Arabic: Fasih voices".

## 1.3

### Voices

- **Smaller add-on, voices on demand.** The add-on now carries Aseel (the new default voice), Riad, the English voice Bdl and the French voice Elise. Every other Fasih voice is installed from Tools > Fasih > Download voices > "Arabic: Fasih voices", each as its own small add-on that NVDA keeps across Fasih updates and that follows Fasih's settings. Each one can be heard first with the Listen button, and an installed voice with a newer version shows "Update available".
- **Updating from 1.2.** Jamal, Nour, Sami, Faris, Huda, Karim, Rima, Lamees, Zayd and Reem are now downloads. If you used one of them, Fasih speaks with Aseel and tells you once where to get your voice back, with a button that opens Download voices. A secondary voice that is no longer there is replaced by Bdl.
- **Four new voices to download:**
  - **Nabil (نبيل)**, a clear male voice in Modern Standard Arabic, for non-commercial use.
  - **Amjad (أمجد)**, a male voice in Modern Standard Arabic.
  - **Shahrazad (شهرزاد)**, a female storyteller's voice made from a real reader's audiobook, Aïda Boumaza's LibriVox recording of Alf Layla wa Layla.
  - **Evan**, a male English voice you can choose as Fasih's English voice instead of Bdl. Evan was trained on speech from OpenEVV's Adult Male 1, so his voice data is IBM's, and he is for personal, non-commercial use only; the notice in his pack explains why.

  Nabil, Amjad and Shahrazad read الله with the heavy lam after a or u and the light lam after i.
- **A clearer English voice.** Bdl replaces SLT. In my tests with speech recognition at the same speaking rate, Bdl was understood with about half of SLT's errors at normal speed, and with fewer errors at fast rates. SLT can still be downloaded from Download voices.
- **English as loud as Arabic.** Bdl is matched to Aseel's loudness, so switching between Arabic and English no longer jumps in volume.
- **Modulation postfilter** (on by default; a new setting turns it off). HMM voices change their sound too smoothly from moment to moment, which makes them a little muffled. Fasih now restores part of the natural movement measured in each voice's recordings (the time-invariant modulation spectrum postfilter of Takamichi et al., at half strength). Pitch, timing and loudness are unchanged.
- **Riad** now has the same gentle tone correction as the other voices, with his pitch unchanged.

### Speech

- **Faster response.** Speech starts about 40 ms sooner after each key press, because the silence the voices put before their first sound is trimmed to 5 ms. To get the old behaviour, turn off "Start speaking without leading silence" in NVDA's voice settings.
- **Steadier speech in long passages.** Each sentence is spoken as its own utterance, so a voice no longer turns rough or shaky partway through a long paragraph.
- **Everyday reading by default.** In the middle of a phrase, case endings (tanween and a final damma or kasra) are no longer pronounced, as most people read, and a comma is a pause like a full stop. Endings that carry meaning stay (قرأتُ، أنتِ، لكِ), as does the vowel that joins a word to a following ال. Turn on "Full case endings (classical reading)" in the voice settings for full i'rab.
- **Arabic questions sound like questions.** ؟ and ؛ only got a comma's pause; they now end the sentence like ? and ;, with question intonation.
- **Text in a marked language goes to a voice of that language.** When a web page or document marks a passage as French, English or another language (and NVDA's automatic language switching is on), an installed voice of that language reads it. Without such a mark, or without such a voice, the secondary voice reads it as before.

### Diacritization

- **Rawi is more accurate and twice as fast.** Fasih now uses its own fine-tuned Rawi: Rawi v3, trained further on modern Arabic sentences, fully vowelled books from Shamela and QCRI's diacritized Arabic Wikipedia. Against 1.2's Rawi, measured by the share of words with a wrong vowel:
  - modern news (WikiNews): 12.9%, down from 17.3%
  - other modern sentences: 16.6%, down from 20.4%
  - classical book text: 19.7%, down from 22.2%

  The training scripts and results are in tools/rawi_ft.
- **A second diacritizer to choose from: Barq (برق)**, PlanetBlindTech's tashkeel engine by Shamseddin, fine-tuned for Fasih on 9.5 million vowelled sentences. It is about thirty times faster than Rawi, nearly as accurate on modern news and a little more accurate on classical text. Rawi stays the default. Choose under Diacritizer in NVDA's voice settings or in the synth settings ring.
- **Diacritize text** in Tools > Fasih adds harakat to Arabic text of any length, typed, pasted or opened from a text or Word file. You choose Rawi or Barq in the window itself. Long texts show their progress and can be stopped, and the result can be copied or saved.
- **No invented hamza.** The diacritizer sometimes put a hamza on a plain و or ي (البور read as البؤر, كاين as كائن, الوادي as الوادئ); the letters are now spoken as written. Impossible vowels on أ and إ, and a doubled ئ in مئة, are corrected.

### Arabic text

- **Screen-reader text reads better:**
  - زر، ملف، مجلد and مربع (button, file, folder, check box) are vowelled correctly on their own.
  - لديك is no longer read as feminine.
  - "..." is a pause, instead of being named in the middle of a sentence.
  - Durations are read as durations: in رسالة صوتية، 0:45 is خمس وأربعون ثانية, and a video's 12:34 is minutes and seconds.
  - "1 - 20 من 350" is a range, read with the right case.
  - Prices take the genitive (بدلا من أربعين دولار).
  - Version numbers (الإصدار 2026.3), units (كم/س، كغ، GB), list letters (أ) ب)), file names with underscores, "رقم #" and © next to "محفوظة" are read naturally.
  - Digits in phone numbers are spoken cleanly.
- **Numbers read the way Arabic says them.** The number agrees with the counted noun (ثلاث سيارات، خمس دقائق، إحدى وعشرون طالبة، ثلاثة كتب), takes the genitive after prepositions and words like عام (خلال عشرين دقيقة، عام ألفين وستة وعشرين), and و is joined to the next number. Also new:
  - thousands separators (1,250,000) and negative numbers (سالب خمس درجات)
  - ranges (3-5 أيام) and simple fractions (نصف كوب)
  - version numbers (2.5.1)
  - ordinals up to 99 (الدرس الـ5، القرن الـ21), feminine after a feminine noun
  - dates with month names (2 مايو، 15 كانون الثاني 1990)
  - page and volume numbers (ص 45، ج 2)
  - times, which say صباحا or مساء once, with minutes counted properly
- **No more words glued to abbreviations.** A word ending in م or د before a full stop was read as an abbreviation (الرحيم. became الرحيمهندس, 632م. became …مهندس). Abbreviations now expand only as whole words, a one-letter title (د. م. أ.) only before a name, and a year followed by م or هـ is read ميلادي or هجري.
- **Honorific signs** (ﷺ, (ص), (رض), (ع)) are read in full, and emoji no longer leave stray symbols behind.
- **Spelling.** Moving by character over a letter with marks names the marks too (بَّ is باء شدة فتحة), and Persian letters (پ چ ڤ گ ی) and the lam-alef ligature have names.
- **Pronunciation dictionary** in Tools > Fasih: add, edit, listen to and remove your own pronunciations, applied at once. Entries also match with و ف ب ل ك attached.

### English and French

- **English words read correctly.** Every English voice (Bdl, Evan and any other RHVoice English voice) knows about 12,000 more words from the current CMU Pronouncing Dictionary, about half of which used to be guessed wrongly. "changer" no longer loses a sound, and "Nabil" keeps its l.
- **French numbers read correctly in more cases.** The zeros after the decimal comma are read (3,05 is trois virgule zéro cinq, no longer trois virgule cinq). Very long numbers and fractions are read digit by digit instead of being skipped. une is used after numbers ending in un before a feminine noun (quatre-vingt-une heures).
- **French liaison** is no longer made before plural or feminine forms of words that refuse it (les handicaps, les hautes).

### Add-on

- **Check for updates** in Tools > Fasih, and once a day automatically. It shows what is new, then downloads, verifies and installs the new version, or skips it. It also finds newer versions of your downloaded voices. Beta versions are offered only if you ask for them.
- **Cancelling a voice download** closes the window at once, even when the server has stopped answering, and a stalled download now gives up after a short time instead of waiting indefinitely.

## 1.2

### Voices

Fasih now has twelve Arabic voices and its first French one.

- **Karim (male) and Rima (female)**, trained on about 4.8 hours each of the synthetic part of ArVoice (MBZUAI, CC BY 4.0), from Google's ar-XA-Wavenet-C and ar-XA-Wavenet-D voices.
- **Lamees (female)**, a young voice trained on about 4.7 hours generated with Nabra-82M (oddadmix, Apache-2.0, a fine-tune of Kokoro-82M).
- **Zayd (male)**, PlanetBlindTech's voice, adapted at their request: retrained with Fasih's recipe on their whole corpus of 10,023 clips (12.5 hours).
- **Riad (male)**, my own voice. I gave a clip of my voice as the reference, and about 3.5 hours of my voice were generated from it with SILMA TTS (Apache-2.0) and trained like the other voices.
- **Reem (female) and Aseel (male)**, trained by PlanetBlindTech with Fasih's recipe and added at their request: Reem on about 6.1 hours of synthetic speech from SILMA TTS, Aseel on about 12 hours made from the voice of Mr. Aseel Bashir, with his consent.
- **Elise (female, French)**, the first French RHVoice voice, trained on the SIWIS French Speech Synthesis Database (9.2 hours of studio recordings, CC BY 4.0). It is a secondary voice: choose it under Secondary voice and Latin-script text is read in French.
- **Every voice speaks at the same rate.** Sami, for example, spoke much more slowly than the others; all voices now speak at Jamal's pace, with pauses left as they were. NVDA's rate setting therefore means the same thing on every voice.
- **Bass and tone brought closer together.** Each voice except Riad gets a gentle correction (at most about 4 dB) towards the average of the voices of its gender, so switching voices no longer changes the sound so much, and the loudness of every voice is matched again afterwards.
- **The name of God (الله) is pronounced with a heavy lam** after a or u (وَاللَّهُ، قَالَ اللَّهُ) and a light one after i (بِسْمِ اللَّهِ) in every voice.
- **Sharpening is no longer in the add-on,** to keep it small. The setting comes back when the voices are written again from their training output with `FASIH_SHARP=1` (`addon_src/build_addon.sh`).

### French

- **A French language for RHVoice**: a pronunciation lexicon of about 241,000 words (ipa-dict, MIT) with spelling rules for words it lacks, elided words joined to the next word (l'ami, jusqu'à), numbers read in full up to the billions (soixante-dix, quatre-vingts, vingt et un), syllables and stress. It works in RHVoice itself, outside Fasih too.
- **Liaison** when Elise reads inside Fasih: after determiners, pronouns, prepositions and common adverbs (les‿amis, mon‿ami, chez‿eux, très‿important), in chains (c'est‿un‿honneur), before a mute h (un‿honneur, deux‿hommes), after plural adjectives (de petits‿enfants), in inversions (dit-‿il, vont-‿ils, allons-‿y) and in numbers (vingt‿et‿un, vingt-‿et-une heures, cent‿ans, neuf heures read with a v); never before an aspirated h (les héros) or after et.
- **Numbers, times and ordinals in words** for Elise: 21 heures and 21h30 (vingt et une heures, with une before feminine nouns), 1er, 2e, 21e (premier, deuxième, vingt et unième), decimals (3,5) and 1 000; common abbreviations (M., Mme, etc.) too.
- **Automatic secondary voice follows NVDA's language**: with NVDA in French, Latin text is read by Elise instead of the English voice (in 1.1 French menus and messages were read by the English voice, or by the Arabic voice when the secondary voice was off, and were unintelligible); otherwise an English voice is preferred.
- **The secondary voice can no longer be turned off.** A saved None becomes Automatic. If no other voice is installed at all, the Arabic voice reads Latin text in a rough Arabic transliteration, with acronyms spelled out (NVDA, PDF), instead of falling silent or garbling it.

### Arabic text

- **Tatweel** (ـ) is dropped inside a word before diacritization, so مـحـمـد is read محمد, and named تَطْوِيل when it is alone.
- **Invisible characters no longer freeze the voice.** The zero-width non-joiner, zero-width joiner, zero-width space, direction marks, BOM and soft hyphen sent alone to the engine made it hang for about 20 seconds while moving by character. Inside text they are removed; alone they are named (مَانِعُ ٱلْوَصْل، عَلَامَةُ ٱلْيَمِين...).
- **A haraka written on a bare alif or on آ** (اُ، اِ، اْ، آَ) is dropped, so it is no longer read as an extra vowel or a stutter. The fathatan of كِتَاباً is kept.
- **A final ي after an unvowelled letter** gets its kasra (في الدانمارك is read فِي ٱلدَّانِمَارْك, not as if the ي were a consonant).

### Add-on

- **Download more voices from NVDA's Tools menu** (Fasih > Download voices): every RHVoice voice published for Alexander Linkov's RHVoice Voice Manager, by language, with a real progress window (size, speed, time elapsed and remaining, Cancel) and a checksum check. Voices are installed as standard RHVoice voice add-ons, the same ones the Voice Manager installs, and become available as secondary voices after NVDA restarts.

## 1.1

### Voices

- **Two new voices: Faris (male) and Huda (female)**, trained on the synthetic part of ArVoice (MBZUAI, CC BY 4.0).
- **Clearer sound in all voices.** The spectrum models are about 2.5 times larger, and variance scaling restores the natural liveliness of the spectrum that statistical voices tend to flatten. Unlike the old global variance option, it cannot click.
- **ه and the hamza no longer sound like a dry cough.** They were forced to be voiceless, so they were synthesized as a burst of noise. They are now voiced where the speaker voiced them.
- **No more dragged sounds.** The last word of a long sentence could be stretched to 0.6 s per sound in Faris and Huda, and some sounds in rare contexts (such as the ه of يَهْوَاهُ in Jamal) were held far too long. No speech sound now lasts longer than twice its usual length, or than it ever does in nearly all of the recordings.
- **New setting, Consonant repair (off by default).** It turns down the vowel-like low frequencies that the edges of ق ط ش sometimes keep, gives Huda's ق a crisper release and rebuilds Faris's and Huda's voiceless consonants from their own noise, which removes the breathy cough on those letters. It also makes the voices sound somewhat muffled, so it is off by default and the voices sound as they did before; turn it on in the voice settings or the settings ring if the cough bothers you more than the muffling.
- **Long texts start speaking sooner and stop at once.** A long text (say all, a whole page) is now prepared and spoken a few hundred characters at a time, cut after a sentence or a line break, or at a comma or space when there is none, instead of all at once. Speech starts after the first piece, and pressing Control also stops the diacritizer between sentences instead of waiting for it to finish.
- **Louder.** Fasih now plays about 6 dB louder, so volume 100 matches other screen-reader voices. A look-ahead limiter turns the gain down on the loudest peaks instead of clipping them.

### Arabic text

- **Shadda:** a shadda you type without its vowel no longer removes the vowel (شدّ is read شَدَّ, محمّد is read مُحَمَّد).
- **Punctuation no longer breaks the reading of a sentence.** A colon, full stop, bracket or quotation mark used to cut the sentence into pieces that were diacritized separately, so the word before it was vowelled as if the text ended there (جَمِيلَا: instead of جَمِيلًا:، حَقْ. instead of حَقّ.). Measured on 400 human-vowelled sentences, accuracy is now the same with or without punctuation.
- **A word you vowelled partly keeps the rest of its harakat before punctuation** (الإسلامية before a comma lost its ة).
- **PlanetBlindTech's dictionary adapted to Fasih:** single ordinary words are now read from the sentence (they forced one reading: سجل، فعل، علم، قبل، تعالى...), half-vowelled hints are dropped, and a sukun written on the lam of the article before a sun letter is no longer pronounced (الْسَّلَام was read with an L). Names and phrases are kept.
- **Waqf on a word ending in shadda** (حَقّ، ثُمّ) now works whatever order the marks are in.
- **Joined names** such as عبدالله and عبدالرحمن are read as two words.
- **Long vowels before hamzat al-wasl** are shortened as in real speech: بِهَذَا ٱلصَّوْتِ is read bihādha-ṣṣawt, فِي ٱلْبَيْتِ fi-lbayt, عَلَى ٱلْأَرْضِ ʿala-lʾarḍ.
- **Letter names:** ل is read لَام, not لَآم (a fatha written on the alif was read as a hamza).
- **Waqf:** فَتًى becomes فَتَى at a pause, and the names of single characters are said in pausal form (شَدَّة).
- **Mixed Arabic and English:** Latin text is passed to the secondary voice exactly as written (I like playing is no longer read with I as a Roman numeral, and Ctrl+C stays Ctrl+C). A number just before a Latin word goes with it (5 PM). A new setting chooses the priority.

### Speech and responsiveness

- **Diacritizer time limit:** once the Rawi helper is running, speech waits at most 1 s for it instead of 3 s.
- **Faster start:** speech begins on the first finished part of an utterance; the silence before each utterance is trimmed from about 40 ms to 8 ms; the gap between the Arabic and English parts of one utterance is shortened; voices are loaded in the background before their first use.
- **Interrupting** stops the text preparation as well as the sound.
- **Say All and index marks** stay in step across Arabic and English parts, and NVDA is told speech is finished only once, at the end.

### Settings

- **New: Mixed Arabic and Latin text** chooses which voice reads numbers, symbols and Roman numerals next to Latin text.
- **Settings ring:** Mixed text is in it too.
- **Quality settings** are written once, 1.5 s after the last change, and never switch you back to Fasih if you chose another synthesizer meanwhile.
- **Sharpening** is now clearly stronger than the default and no longer clicks.
- **No clipping at the start of an utterance.** The limiter started each utterance at full gain, so a loud first sound could clip; it now starts at a safe gain.
- **Very long sentences** (no full stop for more than 800 characters) are cut for the diacritizer without losing the spaces at the cuts, and a single extremely long word is cut too instead of being sent whole.
- **Secondary voice first** now leaves a number on its own (123) to the secondary voice, as the setting says, instead of reading it in Arabic.
- **Changing Clarity, Breathiness, Sharpening or Consonant repair** no longer freezes NVDA for a moment. The voice files are prepared by one background worker and each is replaced in one step, so a voice is never left half written, and changing several settings quickly never loses one of them.
- **Fasih always uses its own Rawi model,** even when ClaritySynth is installed with its own downloaded models.

### Add-on

- **Arabic translation** of the add-on.
- **Requires NVDA 2026.1 or later** (64-bit).
- **Rebuilding:** `addon_src/build_release.sh` builds the add-on from a clean checkout of the repository.
- **Tests:** Arabic regression tests in `tests/test_arabic.py`.

## 1.0

First release: Jamal, Nour and Sami, with Rawi diacritization (in a separate helper process), the WORLD vocoder, and primary and secondary voices for Arabic and English.
