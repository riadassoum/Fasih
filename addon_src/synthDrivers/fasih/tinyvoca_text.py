# -*- coding: utf-8 -*-
"""Text for Tiny-voca voices (3.2): Fasih's text -> the sounds and stress a Tiny-voca model reads.

A Tiny-voca model (github.com/n4ze3m/tiny-voca, Apache 2.0) speaks a list of sounds, not letters, and every model names
its own sounds in its metadata ("symbols"). Nothing here is tied to one model: the sounds are worked out once, then
written in whatever symbols the model has.

  Arabic   the text comes from Fasih's own pipeline (Rawi, Barq or both, the user's dictionary and harakat, the pause at
           the end, Full case endings), with hamzat al-wasl already joined. What is written is what is said: no second
           diacritizer, no guessing.
  others   eSpeak NG turns the text into IPA (in the helper process), which is written in the model's symbols here.

The rules of stress and of the back a near emphatic letters are the ones the Arabic models were trained with
(oddadmix/tiny-voca-arabic and abdullah/tiny-voca-ar, both Apache 2.0). Pure Python: it runs inside NVDA.

Riad Assoum (رياض أَسُّوم)."""

import re
import unicodedata

PAD, BOS, EOS, SP, UNK = "<pad>", "<bos>", "<eos>", "<sp>", "<unk>"
MAX_TOKENS = 480            # the models read at most 512 at once
_PAUSES = {"،": ",", ",": ",", "؛": ";", ";": ";", ":": ":", ".": ".", "۔": ".", "؟": "?", "?": "?", "!": "!", "…": "…"}

# --- Arabic -----------------------------------------------------------------------------------------------------------
FATHA, DAMMA, KASRA, SUKUN, SHADDA = "\u064e", "\u064f", "\u0650", "\u0652", "\u0651"
TANWEEN = {"\u064b": "a", "\u064c": "u", "\u064d": "i"}
DAGGER = "\u0670"
SHORT = {FATHA: "a", DAMMA: "u", KASRA: "i"}
_LONG = {"a": "aː", "i": "iː", "u": "uː"}
_MARKS = set(SHORT) | set(TANWEEN) | {SUKUN, SHADDA, DAGGER}
CONS = {
    "ء": "ʔ", "أ": "ʔ", "إ": "ʔ", "ؤ": "ʔ", "ئ": "ʔ", "ب": "b", "ت": "t", "ث": "θ", "ج": "dʒ", "ح": "ħ", "خ": "x",
    "د": "d", "ذ": "ð", "ر": "r", "ز": "z", "س": "s", "ش": "ʃ", "ص": "sˤ", "ض": "dˤ", "ط": "tˤ", "ظ": "ðˤ", "ع": "ʕ",
    "غ": "ɣ", "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "و": "w", "ي": "j", "ة": "t",
    # letters of borrowed words
    "پ": "p", "ڤ": "v", "ڨ": "ɡ", "گ": "ɡ", "چ": "tʃ", "ژ": "ʒ", "ک": "k", "ی": "j", "ھ": "h", "ہ": "h",
}
_SUN = set("تثدذرزسشصضطظلن")
_VOWELS = {"a", "i", "u", "aː", "iː", "uː"}
_EMPHATIC = {"sˤ", "dˤ", "tˤ", "ðˤ", "q", "lˤ"}
_BACK_AFTER = _EMPHATIC | {"x", "ɣ", "r"}
# words said with a long a that is not written: the letter it follows (counted without marks and proclitics)
_HIDDEN = {
    "هذا": 0, "هذ": 0, "هذه": 0, "هذي": 0, "هذان": 0, "هذين": 0, "هؤلاء": 0, "هؤلا": 0, "هكذا": 0, "ههنا": 0, "هأنذا": 0,
    "ذلك": 0, "ذلكم": 0, "ذلكما": 0, "لكن": 0, "لكنه": 0, "لكنها": 0, "لكني": 0, "لكنني": 0, "لكنهم": 0, "لكنك": 0,
    "لكننا": 0, "لكنا": 0, "لكنكم": 0, "لكنهما": 0, "أولئك": 2, "أولئكم": 2, "إله": 1, "إلهي": 1, "إلهنا": 1, "إلهك": 1,
    "إلهكم": 1, "إلههم": 1, "إلها": 1, "رحمن": 2, "طه": 0, "إسحق": 2, "إبرهيم": 2, "إسمعيل": 2,
}
_SILENT = {"أولئك": 1, "أولئكم": 1, "أولو": 1, "أولي": 1, "أولات": 1, "عمرو": 3, "مائة": 1, "مائتان": 1, "مائتين": 1}


def _letters(word):
    """[[letter, set of its marks]]"""
    out = []
    for c in word:
        if c in _MARKS:
            if out:
                out[-1][1].add(c)
        elif c in CONS or c in "اآٱى":
            out.append([c, set()])
    return out


def _bare(units):
    return "".join("ا" if c == "ٱ" else c for c, _m in units)


def _vowel(marks):
    return next((s for m, s in SHORT.items() if m in marks), None)


def _allah(units, k):
    """The letters of Allah's name begin at k (its first lam)."""
    return _bare(units[k:]) in ("لله", "للهم") or (_bare(units[k:k + 3]) == "لله" and len(units) - k == 3)


def arabic_word(word, initial=True):
    """One word as Fasih wrote it -> its sounds. initial: the first of a phrase (its hamzat al-wasl is said)."""
    u = _letters(word)
    if not u:
        return []
    out = []
    bare = _bare(u)
    # proclitics of a word with a hidden long a: و ف ب ك ل, and the article
    hidden = silent = None
    for skip in range(0, min(4, len(u))):
        rest = bare[skip:]
        if skip and not re.fullmatch("[وفأ]?[بكل]?(?:ال)?", bare[:skip]):
            continue
        if hidden is None and rest in _HIDDEN:
            hidden = skip + _HIDDEN[rest]
        if silent is None and rest in _SILENT:
            silent = skip + _SILENT[rest]
    i, n = 0, len(u)
    # hamzat al-wasl: ٱ, or a bare alif that opens the word
    if u[0][0] in "ٱا" and n == 1:
        return ["ʔ", _vowel(u[0][1]) or "a"]
    if u[0][0] in "ٱا":
        if initial:
            v = _vowel(u[0][1])
            if v is None:
                v = "a" if u[1][0] == "ل" and not _verb_lam(u, 1) else "i"
            out += ["ʔ", v]
        i = 1
        article = u[1][0] == "ل" if n > 2 else False
    elif n > 3 and u[0][0] in "وفبكل" and u[1][0] in "اٱ" and u[2][0] == "ل":
        # و ف ب ك before the article: the alif is silent
        out += [CONS[u[0][0]], _vowel(u[0][1]) or ("i" if u[0][0] in "بل" else "a")]
        i, article = 2, True
    elif n > 2 and u[0][0] == "ل" and u[1][0] == "ل":
        out += ["l", _vowel(u[0][1]) or "i"]
        i, article = 1, True
    else:
        article = False
    if article and i < n - 1 and u[i][0] == "ل" and not _verb_lam(u, i):
        if _allah(u, i) or (_bare(u[i:]) in ("له", "لهم") and (
                SHADDA in u[i][1] or bare in ("لله", "ولله", "فلله"))):
            # Allah: a dark l unless an i comes before it
            dark = not (out and out[-1] in ("i", "iː"))
            lam = "lˤ" if dark else "l"
            rest = u[i:]
            end = next(k for k, (c, _m) in enumerate(rest) if c == "ه")
            out += [lam, lam, "aː"]
            i += end
            hidden = None
        elif u[i + 1][0] in _SUN and (u[i + 1][0] != "ل" or SHADDA in u[i + 1][1]):
            i += 1
            u[i][1].add(SHADDA)
    while i < n:
        c, m = u[i]
        prev = out[-1] if out else ""
        if i == silent and not (m - {SUKUN}):
            i += 1
            continue
        if c in "اى":
            if DAGGER in m or not prev or prev not in _VOWELS:
                if any(t in m for t in TANWEEN):
                    out += ["a", "n"]
                elif i and any(t in u[i - 1][1] for t in TANWEEN):
                    pass
                elif c == "ا" and i == n - 1 and u[i - 1][0] == "و":
                    pass                              # the alif after a plural waw
                elif i and prev:
                    out.append("aː")
            elif prev in ("a", "aː"):
                if not any(t in m for t in TANWEEN):
                    out[-1] = "aː"
                else:
                    out.append("n")
            elif prev == "i" and c == "ى":
                out[-1] = "iː"
            elif c == "ا" and prev == "uː" or i and u[i - 1][0] == "و" and i == n - 1:
                pass
            i += 1
            continue
        if c == "آ":
            out += ["ʔ", "aː"]
            i += 1
            continue
        v = _vowel(m)
        tan = next((s for t, s in TANWEEN.items() if t in m), None)
        if c in "وي" and not (v or tan or SHADDA in m or DAGGER in m):
            want = "u" if c == "و" else "i"
            if prev == want:
                nxt = u[i + 1] if i + 1 < n else None
                out[-1] = _LONG[want]
                i += 1
                if nxt and nxt[0] == "ا" and i == n - 1 and c == "و":
                    i += 1
                continue
            if prev and prev not in _VOWELS and SUKUN not in m and i:
                out.append(_LONG[want])               # no haraka before it: read as a long vowel
                i += 1
                continue
        if c == "ة" and i == n - 1 and not v and not tan:
            if prev not in ("a", "aː"):
                out.append("a")
            i += 1
            continue
        s = CONS.get(c)
        if s is None:                                 # hamzat al-wasl after a prefix (وَٱشْتَرَى) is silent; so is a letter not known
            i += 1
            continue
        out.append(s)
        if SHADDA in m:
            out.append(s)
        if DAGGER in m:
            out.append("aː")
        elif tan:
            out += [tan, "n"]
        elif v:
            out.append(v)
        elif c == "إ" and SUKUN not in m:
            out.append("i")
        if i == hidden:
            if out[-1] == "a":
                out[-1] = "aː"
            elif out[-1] not in _VOWELS:
                out.append("aː")
        i += 1
    return out


def _verb_lam(u, k):
    """A lam that belongs to the word, not the article: الْتَقَى (a sukun on it and no shadda on a sun letter after)."""
    return (k + 1 < len(u) and SUKUN in u[k][1] and u[k + 1][0] in _SUN and u[k + 1][0] != "ل" and SHADDA not in u[k + 1][1])


def stress_at(phones):
    """The index of the stressed vowel of a word, by the weight of its syllables, or None."""
    at = [k for k, p in enumerate(phones) if p in _VOWELS]
    if not at:
        return None
    weight = []
    for j, k in enumerate(at):
        coda = (at[j + 1] - k - 2) if j + 1 < len(at) else (len(phones) - k - 1)
        coda = max(0, coda)
        long_ = phones[k].endswith("ː")
        weight.append(1 if not long_ and not coda else 2 if long_ + coda == 1 else 3)
    if len(at) == 1:
        return at[0]
    if weight[-1] == 3:
        return at[-1]
    if weight[-2] >= 2 or len(at) == 2:
        return at[-2]
    return at[-3]


_WORD = re.compile("[\u0621-\u064a\u0671\u067e\u0686\u0698\u06a4\u06a8\u06a9\u06af\u06be\u06c1\u06cc"
                   "\u064b-\u0652\u0670\u0640]+|[،؛؟۔,;:.?!…]")


def arabic_pieces(text):
    """Fasih's text -> [("mark", ",") or ("word", [(sound, stress)])]."""
    out, initial = [], True
    for t in _WORD.findall(unicodedata.normalize("NFC", text).replace("\u0640", "")):
        if t in _PAUSES:
            mark = _PAUSES[t]
            if out and out[-1][0] == "mark":
                if out[-1][1] in ",:;" and mark in ".?!":
                    out[-1] = ("mark", mark)
            elif out:
                out.append(("mark", mark))
            initial = True
            continue
        ph = arabic_word(t, initial)
        if not ph:
            continue
        if ph[0] == "lˤ" or "lˤ" in ph:
            # Allah's name after an i in the word before it (بِسْمِ ٱللَّهِ): a light l
            before = next((w for k, w in reversed(out) if k == "word"), None) if not initial else None
            if before and before[-1][0] in ("i", "iː") and ph[0] == "lˤ":
                ph = ["l" if p == "lˤ" else p for p in ph]
        s = stress_at(ph)
        out.append(("word", [(p, 1 if k == s else 0) for k, p in enumerate(ph)]))
        initial = False
    return out


# --- any language: a sound the model has no symbol for is said with the nearest it has ---------------------------------
_NEAR = {
    # consonants
    "ɹ": "r", "r": "ɹ ɾ ʁ", "ɾ": "r ɹ ʁ", "ʁ": "r ɹ", "ɻ": "ɹ r", "ʀ": "ʁ r", "ɽ": "ɾ r", "ɭ": "l", "ɫ": "l", "ʎ": "l+j",
    "g": "ɡ", "ɡ": "g k", "ɣ": "ɡ", "x": "χ h k", "χ": "x h", "ç": "x ʃ h", "ħ": "h", "ʕ": "ʔ", "ʔ": "",
    "θ": "s t", "ð": "z d", "β": "v b", "ʋ": "v w", "v": "ʋ f", "w": "ʋ v u", "ɥ": "j", "ɲ": "n+j", "ŋ": "n", "ɳ": "n", "ɱ": "m",
    "ʂ": "ʃ", "ʐ": "ʒ", "ɕ": "ʃ", "ʑ": "ʒ", "ʃ": "ʂ ɕ s", "ʒ": "ʐ ʑ ʃ z", "tʃ": "tɕ t+ʃ", "dʒ": "dʑ d+ʒ", "tɕ": "tʃ", "dʑ": "dʒ",
    "ts": "t+s", "dz": "d+z", "ɟ": "ɡʲ ɡ dʒ", "c": "kʲ k tʃ", "ʈ": "t", "ɖ": "d", "ɸ": "f", "ʝ": "j", "ʍ": "w", "ɬ": "l", "pf": "p+f",
    "q": "k", "sˤ": "s", "dˤ": "d", "tˤ": "t", "ðˤ": "zˤ ð z", "zˤ": "ðˤ z", "lˤ": "l", "p": "b", "tʃ:": "tʃ", "h": "x ɦ", "ɦ": "h",
    # vowels
    "a": "æ ɑ ɐ aː ɑː", "aː": "a ɑː", "ɑ": "a ɑː", "ɑː": "ɑ aː a", "ɐ": "ʌ ə a", "æ": "ɛ a", "ʌ": "ɐ a ə", "ə": "ɐ ʌ e", "ɚ": "ə+ɹ ə+r",
    "ɜː": "ɜ œ ə+ɹ ə", "ɜ": "ɜː ə ɛ", "ɝ": "ɜː ɚ", "e": "eː eɪ ɛ", "eː": "e eɪ", "ɛ": "e æ", "ɛː": "ɛ eː", "i": "iː ɪ", "iː": "i", "ɪ": "i", "ᵻ": "ɪ i",
    "o": "oː oʊ ɔ", "oː": "o oʊ ɔː", "ɔ": "ɔː o", "ɔː": "ɔ oː o", "ɒ": "ɔ ɑː ɑ", "u": "uː ʊ", "uː": "u", "ʊ": "u", "y": "yː uː u i", "yː": "y",
    "ʏ": "y ɪ", "ø": "øː œ ɜː ə", "øː": "ø", "œ": "ø ɜː ɛ", "ɯ": "ɨ ɯː i", "ɯː": "ɯ", "ɨ": "ɪ ɯ i", "ʉ": "uː u", "ɤ": "ə o", "ɵ": "ʊ ø",
    "eɪ": "e+ɪ e+j eː e", "aɪ": "a+ɪ a+j", "ɔɪ": "ɔ+ɪ ɔ+j o+j", "oʊ": "o+ʊ oː o", "aʊ": "a+ʊ a+w", "əʊ": "oʊ o", "iə": "i+ə", "ʊə": "ʊ+ə", "eə": "ɛ+ə",
    "ɑ̃": "ɑ+n a+n", "ɔ̃": "ɔ+n o+n", "ɛ̃": "ɛ+n e+n", "œ̃": "ɛ̃ œ+n", "ɐ̃": "ɐ+n a+n", "ẽ": "e+n", "ĩ": "i+n", "õ": "o+n", "ũ": "u+n",
    "n̩": "ə+n n", "l̩": "əl ə+l l", "m̩": "ə+m m", "əl": "ə+l l",
}
_STRESS = {"ˈ": 1, "ˌ": 2}
_TIED = re.compile("\\((?:_?[a-z0-9]_?){2,3}(?:-(?:_?[a-z0-9]_?)+)*\\)")     # eSpeak's (en) … (fr) switches


class Symbols:
    """A model's symbol table: the sounds it can say, and their numbers."""

    def __init__(self, symbols, extra=None):
        self.id = {unicodedata.normalize("NFD", s): k for k, s in enumerate(symbols)}
        self.extra = {unicodedata.normalize("NFD", k): v for k, v in (extra or {}).items()}   # the model's own spellings
        self._memo = {}
        self.geminates = "bː" in self.id
        self.back = "ɑ" in self.id and "ħ" in self.id
        self.longest = max(len(s) for s in self.id)

    def __contains__(self, s):
        return unicodedata.normalize("NFD", s) in self.id

    @property
    def english(self):
        """The English sounds a Chinese model names apart ("en/th"), as a table of their own, or None."""
        if "_english" not in self.__dict__:
            names = [k[3:] for k in self.id if k.startswith("en/")]
            self._english = Symbols(names) if len(names) > 30 else None
        return self._english

    def english_word(self, word):
        """[(symbol, stress)] of an English word's sounds in such a model."""
        return [("en/" + x, s if j == 0 else 0) for p, s in word for j, x in enumerate(self.english.say(p))]

    def language(self, lang):
        """The table with a language's own spellings (LANG_SOUNDS)."""
        self.extra = {unicodedata.normalize("NFD", k): v for k, v in LANG_SOUNDS.get(lang, {}).items()
                      if all(unicodedata.normalize("NFD", x) in self.id for x in v.split("+"))}
        self._memo = {}
        return self

    def say(self, sound):
        """[symbols] for one sound: its own, the nearest the model has, or its parts; [] when it has nothing near."""
        sound = unicodedata.normalize("NFD", sound)
        if sound not in self._memo:
            self._memo[sound] = self._find(sound, frozenset())
        return self._memo[sound]

    def _find(self, s, seen):
        if s in self.extra:
            return [unicodedata.normalize("NFD", x) for x in self.extra[s].split("+") if x]
        if s in self.id:
            return [s]
        if s in seen or not s:
            return []
        seen = seen | {s}
        for option in _NEAR.get(unicodedata.normalize("NFC", s), _NEAR.get(s, "")).split():
            got = []
            for part in option.split("+"):
                part = unicodedata.normalize("NFD", part)
                found = [part] if part in self.id else []
                if not found:
                    got = None
                    break
                got += found
            if got:
                return got
        # without its fine marks (length, palatalization, aspiration, nasality), then letter by letter
        plain = "".join(c for c in s if not unicodedata.combining(c) and c not in "ːʲʰˤˠʷ̯ˑ")
        if plain and plain != s:
            got = self._find(plain, seen)
            if got:
                return got
        for option in _NEAR.get(s, "").split():
            got = [x for part in option.split("+") for x in self._find(unicodedata.normalize("NFD", part), seen)]
            if got:
                return got
        if len(s) > 1:
            out, k = [], 0
            while k < len(s):
                for size in range(min(self.longest, len(s) - k, len(s) - 1), 0, -1):
                    if s[k:k + size] in self.id:
                        out.append(s[k:k + size])
                        k += size
                        break
                else:
                    if not unicodedata.combining(s[k]) and s[k] not in "ːʲʰˤˠʷˑ":
                        out += self._find(s[k], seen)
                    k += 1
            return out
        return []


def _realize(word, sy):
    """An Arabic word's sounds in this model's symbols: doubled consonants as one symbol where it has them, and the
    back a near emphatic letters where it tells them apart."""
    out, k = [], 0
    while k < len(word):
        s, st = word[k]
        if s in ("a", "aː") and sy.back:
            prev = word[k - 1][0] if k else ""
            nxt = word[k + 1][0] if k + 1 < len(word) else ""
            if prev in _BACK_AFTER or nxt in _EMPHATIC:
                s = "ɑ" if s == "a" else "ɑː"
        if s not in _VOWELS and sy.geminates and k + 1 < len(word) and word[k + 1][0] == s:
            twin = ("l" if s == "lˤ" else s) + "ː"
            if twin in sy:
                out.append((twin, 0))
                k += 2
                continue
        out += [(x, st if j == 0 else 0) for j, x in enumerate(sy.say(s))]
        k += 1
    return out


def ipa_words(ipa, sep="_"):
    """eSpeak's IPA with its sounds kept apart -> [[(sound, stress)]]"""
    words = []
    for w in _TIED.sub("", ipa).split():
        units = []
        for unit in w.split(sep):
            stress = 0
            for mark, level in _STRESS.items():
                if mark in unit:
                    stress = stress or level
                    unit = unit.replace(mark, "")
            unit = "".join(c for c in unit if unicodedata.category(c) != "Cf" and c not in "()-|‖ˑ")
            if units and units[-1][0] in ("ⁿ", "ᵐ", "ᵑ") and unit:
                unit = units.pop()[0] + unit              # a consonant that opens with a nasal is one sound (Sinhala)
            if unit:
                units.append((unit, stress))
        if units:
            words.append(units)
    return words


# --- languages whose models write their sounds their own way ----------------------------------------------------------
# eSpeak's sound -> the one the models of that language were trained with (from the models' own examples)
LANG_SOUNDS = {
    "hi": {"c": "tʃ", "cː": "tʃ", "cʰ": "tʃʰ", "ɟ": "dʒ", "ɟː": "dʒ", "ɟʰ": "dʒʱ", "t": "t̪", "tː": "t̪", "tʰ": "t̪ʰ", "d": "d̪", "dː": "d̪", "dʰ": "d̪ʱ",
           "bʰ": "bʱ", "ɡʰ": "ɡʱ", "ɖʰ": "ɖʱ", "r.": "ɽ", "r.ʰ": "ɽʱ", "ɽʰ": "ɽʱ", "h": "ɦ", "ʌ": "ə", "ɛ̃": "ɛː", "ɛ": "ɛː", "ɔ": "ɔː", "a": "aː",
           "i": "iː", "u": "uː", "cʰcʰ": "tʃ+tʃʰ", "kː": "k", "r": "ɾ"},
    "de": {"ɔø": "ɔɪ"},
    "ur": {"r.": "ɽ", "r.ʰ": "ɽʰ", "ɛ": "ɛː", "ẽ": "eː", "t̪": "t", "d̪": "d"},
    "fa": {"i": "iː", "u": "uː", "ɑ": "ɑː", "eː": "e", "oː": "o"},
    "sw": {"a": "ɐ", "e": "ɛ", "o": "ɔ", "u": "uː", "r": "ɾ", "ɟ": "dʒ", "ɲ": "n+j", "x": "h"},
    "lg": {"a": "ɐ", "e": "ɛ", "o": "ɔ", "u": "uː", "r": "ɾ", "ɟ": "dʒ", "ɲ": "n+j", "x": "h", "c": "tʃ"},
}
_UZ = {"sh": "ʃ", "ch": "tʃ", "ng": "ŋ", "o'": "o", "g'": "ɣ", "'": "ʔ", "a": "a", "b": "b", "d": "d", "e": "e", "f": "f", "g": "ɡ", "h": "h", "i": "i",
       "j": "dʒ", "k": "k", "l": "l", "m": "m", "n": "n", "o": "ɒ", "p": "p", "q": "q", "r": "r", "s": "s", "t": "t", "u": "u", "v": "v", "x": "x",
       "y": "j", "z": "z", "c": "s", "w": "v"}
_UZ_CYR = {"ш": "sh", "ч": "ch", "ў": "o'", "ғ": "g'", "ъ": "'", "ь": "", "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j",
           "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
           "х": "x", "ц": "s", "э": "e", "ю": "yu", "я": "ya", "қ": "q", "ҳ": "h"}


def uzbek_pieces(text):
    """Uzbek is written as it is said: letters straight to sounds, the stress on the last vowel (eSpeak's Uzbek is not
    what the Uzbek model was trained with). Numbers are left to eSpeak by the caller."""
    out = []
    for piece, mark in clauses(re.sub("[ʻʼ‘’`´]", "'", text)):
        for w in re.findall("[^\\W\\d_']+(?:'[^\\W\\d_]*)*", piece.lower()):
            w = "".join(_UZ_CYR.get(c, c) for c in w)
            ph, k = [], 0
            while k < len(w):
                two = w[k:k + 2]
                if two in _UZ and len(two) == 2:
                    ph.append(_UZ[two])
                    k += 2
                else:
                    if w[k] in _UZ:
                        ph.append(_UZ[w[k]])
                    k += 1
            last = max((j for j, p in enumerate(ph) if p in "aeiouɒ"), default=-1)
            if ph:
                out.append(("word", [(p, 1 if j == last else 0) for j, p in enumerate(ph)]))
        if mark:
            out.append(("mark", mark))
    return out


_zh = {}


def _zh_table():
    if not _zh:
        import json
        import os
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tinyvoca_zh.json"), encoding="utf-8") as f:
            _zh.update(json.load(f))
    return _zh


_ZH_TONE = {"55": 1, "35": 2, "214": 3, "51": 4, "11": 5}
_ZH_INITIAL = re.compile("^(zh|ch|sh|[bpmfdtnlgkhjqxrzcs])?(.*)$")


def latin_runs(text):
    """[(whether Latin, text)]: a Chinese sentence cut where Latin words begin and end."""
    out = []
    for m in re.finditer(r"[A-Za-z\u00c0-\u024f][A-Za-z\u00c0-\u024f'’\-]*(?:\s+[A-Za-z\u00c0-\u024f][A-Za-z\u00c0-\u024f'’\-]*)*|[^A-Za-z\u00c0-\u024f]+", text):
        if any(c.isalnum() for c in m.group(0)):
            out.append((m.group(0)[0].isascii() and m.group(0)[0].isalpha() or "\u00c0" <= m.group(0)[0] <= "\u024f", m.group(0).strip()))
    return out


def pinyin(names):
    """eSpeak's own names of a Chinese text's sounds ("X_@214_n_X_'Au214__|") -> [[(syllable, tone)]], a list a word."""
    table, words = _zh_table(), []
    for w in names.replace("|", " ").split():
        units = [x for x in re.sub("[',%=]", "", w).split("_") if x]
        out, onset, k = [], [], 0
        while k < len(units):
            m = re.match("^(.*?)-?(\\d+)$", units[k])
            if not m:
                onset.append(units[k])
                k += 1
                continue
            key, tone = "_".join(onset + [m.group(1)]) + "#", _ZH_TONE.get(m.group(2), 5)
            onset = []
            coda = units[k + 1] if k + 1 < len(units) and units[k + 1] in ("n", "N") else ""
            if coda and k + 2 < len(units) and re.search("\\d$", units[k + 2]) and key in table and coda == "n":
                coda = ""                                 # the n opens the next syllable
            syl = table.get(key + "_" + coda) if coda else None
            if syl:
                k += 1
            else:
                syl = table.get(key)
            if syl:
                out.append((syl, tone))
            k += 1
        if out:
            words.append(out)
    return words


def chinese_word(syllables, sy):
    """[(symbol, stress)] of a word's syllables, as this model writes pinyin: an initial, then a final with its tone in
    its name (a1) or beside it (a, the tone where other languages have the stress)."""
    toned = "a1" in sy or "zh/a1" in sy
    pre = "zh/" if "zh/a1" in sy else ""
    out = []
    for s, tone in syllables:
        s = s.replace("ü", "v")
        if s[0] == "y":
            s = {"yi": "i", "yin": "in", "ying": "ing", "yu": "v", "yue": "ve", "yuan": "van", "yun": "vn", "you": "iu", "yong": "iong"}.get(s, "i" + s[1:])
            ini, fin = "", s
        elif s[0] == "w":
            ini, fin = "", {"wu": "u", "wei": "ui", "wen": "un", "weng": "ueng"}.get(s, "u" + s[1:])
        else:
            ini, fin = _ZH_INITIAL.match(s).groups()
            ini = ini or ""
        if ini in ("j", "q", "x") and fin.startswith("u"):
            fin = "v" + fin[1:]
        if ini and pre + ini in sy:
            out.append((pre + ini, 0 if toned else tone))
        if toned:
            name = pre + fin + str(tone)
            if name in sy:
                out.append((name, 0))
        else:
            full = {"iu": "iou", "ui": "uei", "un": "uen"}.get(fin, fin).replace("v", "ü")
            if full in sy:
                out.append((full, tone))
    return out


_CLAUSE = re.compile("([,;:.?!…،؛؟。、，？！；：।॥—]+)")
_ASCII = str.maketrans("،؛؟。、，？！；：।॥", ",;?.,,?!;:..")


def clauses(text):
    """[(text, closing mark)]: a text for eSpeak, cut where a mark makes a pause (never inside 3.5, 10:30 or U.S.A)."""
    text = re.sub("\\s+", " ", unicodedata.normalize("NFC", text)).strip()
    out, start = [], 0
    for m in _CLAUSE.finditer(text):
        a, b = m.span()
        after = text[b] if b < len(text) else ""
        if len(m.group(0)) == 1 and m.group(0) in ".,:" and after and not after.isspace() and a and (
                text[a - 1].isalnum() and after.isalnum()):
            continue
        piece = text[start:a].strip(" \"'()[]{}«»“”‘")
        mark = m.group(0).translate(_ASCII)
        mark = next((c for c in ".?!" if c in mark), mark[0])
        start = b
        if any(c.isalnum() for c in piece):
            out.append((piece, "," if mark == "—" else mark))
        elif out:
            out[-1] = (out[-1][0], mark if mark in ".?!" else out[-1][1])
    piece = text[start:].strip(" \"'()[]{}«»“”‘")
    if any(c.isalnum() for c in piece):
        out.append((piece, ""))
    return out


def tokens(pieces, sy, arabic=False, end="."):
    """[("word", [(sound, stress)]) or ("mark", mark)] -> (ids, stress) as the models read them: the edges, a space symbol
    between words, a mark in its place; a text with no closing mark gets one (end: a full stop, or a comma
    when what is said goes on; with none the last word breaks off). Only as many levels of stress as the models have (0, 1, 2)."""
    ids, st = [sy.id[BOS]], [0]
    said = False
    for kind, v in pieces:
        if kind == "mark":
            wide = {",": "，", ".": "。", "?": "？", "!": "！", ";": "；", ":": "："}
            options = [v, wide.get(v)] + [x for m in {"…": ".", ";": ",", ":": ",", "!": "."}.get(v, ".") for x in (m, wide.get(m))]
            mark = next((m for m in options if m in sy.id), None)
            if mark is not None and said and ids[-1] != sy.id[mark]:
                ids.append(sy.id[mark])
                st.append(0)
            continue
        w = [(unicodedata.normalize("NFD", x), s) for x, s in v] if kind == "symbols" else _realize(v, sy) if arabic else [
            (x, s if j == 0 else 0) for p, s in v for j, x in enumerate(sy.say(p))]
        if not w:
            continue
        if said and SP in sy.id and ids[-1] not in _mark_ids(sy):
            ids.append(sy.id[SP])
            st.append(0)
        for x, s in w:
            ids.append(sy.id[x])
            st.append(s)
        said = True
    if not said:
        return [], []
    if ids[-1] not in _mark_ids(sy):
        ids.append(next((sy.id[m] for m in ((end, "，", ".", "。") if end == "," else (".", "。")) if m in sy.id), sy.id[EOS]))
        st.append(0)
    ids.append(sy.id[EOS])
    st.append(0)
    return ids, st


def _mark_ids(sy):
    m = getattr(sy, "_marks", None)
    if m is None:
        m = sy._marks = {sy.id[c] for c in ",.?!;:…，。？！；：" if c in sy.id}
    return m


def split_long(pieces, limit=MAX_TOKENS):
    """The pieces of a very long text in parts a model can read at once, cut after a mark where there is one."""
    parts, cur, size = [], [], 0
    for p in pieces:
        n = 1 if p[0] == "mark" else 1 + len(p[1])
        if cur and size + n > limit:
            k = next((j for j in range(len(cur) - 1, len(cur) // 2, -1) if cur[j][0] == "mark"), len(cur) - 1)
            parts.append(cur[:k + 1])
            cur = cur[k + 1:]
            size = sum(1 if q[0] == "mark" else 1 + len(q[1]) for q in cur)
        cur.append(p)
        size += n
    if cur:
        parts.append(cur)
    return parts


_SYLLABIC = re.compile("[aeiouyɐəɪɨʉɛæʌɑɔʊɜɚᵻøœɯɤʏɒɘɵɞãẽĩõũ]")


def syllables(pieces):
    """How many syllables a text has in its sounds (its vowels), for the measure of a voice's speed."""
    n = 0
    for kind, sounds in pieces:
        if kind == "symbols":                         # Chinese: every final has its tone (zh/ao3), English sounds beside
            n += sum(1 for x, _s in sounds if x[-1:].isdigit() or x.startswith("en/") and _SYLLABIC.search(x[3:]))
        elif kind == "word":
            n += sum(1 for x, _s in sounds if _SYLLABIC.search(unicodedata.normalize("NFC", x)))
    return n
