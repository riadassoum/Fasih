# What Fasih is, installing and updating

## What Fasih is

Fasih is Arabic text-to-speech for the NVDA screen reader, and for other Windows programs that use Windows' voices, with English and French companion voices, built on the RHVoice engine. I made it because I wanted Arabic speech that is clear, responsive and light on the computer, without a neural model generating every sound and without relying on Festival.

Fasih is made of four parts that work together:

- **The RHVoice engine**, built from source with Fasih's changes: the WORLD vocoder for compact voices, the unit-selection engine for premium voices, and other improvements (see [The engine](05-engine.md)).
- **Languages for RHVoice** that I wrote for Fasih: Arabic from scratch (pronunciation, shadda, sun and moon letters, hamzat al-wasl, tanween and more), Arabic and English together for the bilingual voices, French, British English, and German, Norwegian and Turkish for community voices.
- **The text processing**: numbers, dates, currencies and symbols, diacritization with Rawi and Barq, the pronunciation dictionary, and splitting the text between the voices by script.
- **The NVDA add-on**: the synthesizer driver, and the Fasih menu in NVDA's Tools with its windows.

## What it needs

- NVDA 2026.1 or later, 64-bit. Fasih contains only 64-bit libraries.
- About 230 MB for the installed add-on (the download is about 65 MB), and more for each voice you download: 2.5 to 28 MB for a compact voice, 72 to 278 MB for a premium one.

## Installing

1. Download `Fasih-<version>.nvda-addon` from the Releases page of the GitHub repository.
2. Open it while NVDA is running, and answer Yes when NVDA asks whether to install it.
3. Let NVDA restart when it asks.
4. After the restart, Fasih asks once whether to use it as NVDA's voice. You can also choose it yourself: press NVDA+Control+S, choose Fasih in the list of synthesizers, then OK.

The add-on comes with two Arabic voices, Riad and Aseel, the English voice Bdl and the French voice Elise. The other voices are downloaded from inside NVDA.

## Downloading other voices

In NVDA's Tools menu, choose Fasih, then Download voices. Choose the language, then the voice, then Install. Fasih's own voices come first: "Arabic: Fasih voices" (with the bilingual voices), then the English and the French ones. After them come the RHVoice voices of every language published for the RHVoice Voice Manager by Alexander Linkov (kvark128), so you can download a voice in another language to be Fasih's secondary voice.

For each of Fasih's voices the list shows its gender, its kind (compact or premium), its status (not installed, installed, update available), its download size and how many times it was downloaded, with its description below. The "Filter by" group shows voices by gender, quality and status, and the "Sort by" box orders them by name, most downloaded, newest or smallest download. Listen plays a short sample of the voice before you download it. The progress window shows the size, the speed and the time elapsed and remaining, and Cancel stops the download at once. The voice is available after NVDA restarts.

Every voice is installed as an ordinary RHVoice voice add-on (named `RHVoice-voice-fasih-...`), so it also appears among NVDA's installed add-ons and can be removed there or with the Remove button of the download window. To check several voices at once or save them to a folder, see [Using it, and its settings](03-using.md).

## Updating

In the Tools menu, choose Fasih, then Check for updates. Fasih looks on GitHub for a newer version and shows what is new; you can download and install it, skip that version, or be reminded later. Before NVDA installs the downloaded file, Fasih checks its size and its SHA-256 checksum against what GitHub gives. The same check looks for newer versions of the voices you downloaded, and offers only voices whose files really changed.

Fasih checks by itself once a day when NVDA starts. You can turn that off with "Check for updates automatically" in the same menu. "Include beta versions" offers you test versions too.

## Removing Fasih

In NVDA's Add-on Store, among the installed add-ons, choose Fasih, then Remove. Fasih asks once whether to remove the voices you downloaded and its settings and dictionary as well; No keeps them, so that they are there if you reinstall it. If Fasih's voices were turned on in other programs, Windows asks for administrator permission to remove them from its voices. Fasih's settings and pronunciation dictionary are kept in `%APPDATA%\nvda\Fasih-config`.

## Fasih on other systems

Others have brought Fasih to other systems with my blessing. I have no part in making or maintaining these versions, so questions about them go to their authors.

- **iPhone, iPad and Mac**: Abdulmajeed Almarzoqi's version, a free and open-source system voice: [on the App Store](https://apps.apple.com/app/id6839130639), source at [github.com/AbdulmajeedAlmarzoqi/fasih-apple](https://github.com/AbdulmajeedAlmarzoqi/fasih-apple).
- **Android**: PlanetBlindTech's version, at [github.com/PlanetBlindTech/fasih-Android](https://github.com/PlanetBlindTech/fasih-Android).
