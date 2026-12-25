# Questions and problems

## Which should I choose, a compact or a premium voice?

A compact voice is clearer, faster and smaller, and suits long, fast reading with a screen reader best. A premium voice is closer to a person's voice and intonation, and suits comfortable listening and unhurried reading. Try both with the Listen button of the download window, and see the measurements in [The voices](02-voices.md).

## I installed a voice and cannot find it in the settings.

Voices become available after NVDA restarts.

## A voice gets the vowels of a word wrong.

Add your own harakat in the text, or add the word to the pronunciation dictionary with the right diacritics, or try the other diacritizer (Rawi or Barq) in the voice settings.

## English text is read with a strange Arabic pronunciation.

No secondary voice is installed. Fasih comes with Bdl, so check that Secondary voice is set to Automatic or to an English voice.

## The voice sounds muffled.

Check that "Livelier sound (modulation postfilter)" is on, raise Clarity, and turn Consonant repair off if it is on.

## I hear breath or a cough on ق, ط and ش.

In a compact voice: lower Breathiness, or turn on Consonant repair.

## How do I have numbers or symbol names always read in Arabic, or in English?

With "Numbers read by" and "Punctuation and symbol names read by" in Speech settings: the main voice or the secondary voice. Automatic follows the text itself.

## NVDA is slow or freezes when it speaks.

Rawi runs in a separate program so that it does not clash with other add-ons, and NVDA waits for it one second at most after the first time. If delays keep happening, try Barq alone, which is much faster. With Phonon or neural voices on a slow computer, turn on "Wait before speaking so speech never breaks" in their settings.

## I hear nothing after choosing Fasih.

Restart NVDA. If it comes back with another voice, Fasih could not start; Fasih tells you so at the next start and names the voice NVDA uses instead, and NVDA's log has the reason. Reinstalling Fasih usually solves it.

## NVDA has gone back to speaking with another voice.

Either Fasih did not start (see the previous question), or the voice you chose is no longer installed; Fasih then tells you once which voice it uses instead. Download the voice again from Tools, Fasih, Download voices.

## A voice failed to download.

Fasih gives the reason in one sentence: the internet could not be reached, there is not enough space on the disk, the file arrived damaged, or the server did not send it. Try again once the cause is fixed.

## How do I remove Fasih?

In NVDA's Add-on Store, among the installed add-ons. The voices you downloaded, your settings and your dictionary stay, so that they are there if you reinstall it. To remove everything, first remove the voices in Fasih > Download voices, and turn off Fasih's voices in other programs if they are on, letting Fasih remove them from Windows; then remove Fasih, and delete the `Fasih-config` folder in NVDA's settings folder.

## How do I report a problem?

Tools, Fasih, Report a problem copies a short description of your setup (the versions, the voice and the installed voices, with no text you read) and opens the Issues page on GitHub. Paste the description there, say what you did and what happened, and attach NVDA's log (NVDA menu, Tools, View log) if you can.

## Can I use the voices in a commercial project?

It depends on the voice: Fasih's licence is GPL-3.0, but some voices carry the terms of their sources (Nabil, Evan and Ahmed are for non-commercial use only, and so are the optional Phonon voices). See [Credits and licences](09-credits.md) and the `licenses/` folder.

## Can I train my own voice?

Yes: in the Tools menu choose Fasih, Train a voice, or use one command from the repository. See [Training voices](06-training.md).

## Can I use Fasih's voices in JAWS or in a book reader?

Yes: turn on "Fasih voices in other programs (SAPI5)" in the Fasih menu. See [Using it, and its settings](03-using.md).

## How do I make an audiobook?

In the Tools menu choose Fasih, Convert text to audio, and open the book. See [Using it, and its settings](03-using.md).

## Does Fasih work on iPhone or Android?

Yes, in two versions made by others with my blessing. See [Installing](01-install.md).

## In which language do Fasih's menus appear?

In NVDA's language when it is Arabic or French, otherwise in English.
