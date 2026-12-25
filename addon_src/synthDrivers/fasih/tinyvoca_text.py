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
_VOWELS = {"a", "i", "u", "aː", "iː", "uː", "e", "eː", "o", "oː", "ɑ", "ɑː"}     # the last six in dialects only
_EMPHATIC = {"sˤ", "dˤ", "tˤ", "ðˤ", "zˤ", "q", "lˤ"}
_BACK_AFTER = _EMPHATIC | {"x", "ɣ", "r"}
# words said with a long a that is not written: the letter it follows (counted without marks and proclitics)
_HIDDEN = {
    "هذا": 0, "هذ": 0, "هذه": 0, "هذي": 0, "هذان": 0, "هذين": 0, "هؤلاء": 0, "هؤلا": 0, "هكذا": 0, "ههنا": 0, "هأنذا": 0,
    "ذلك": 0, "ذلكم": 0, "ذلكما": 0, "لكن": 0, "لكنه": 0, "لكنها": 0, "لكني": 0, "لكنني": 0, "لكنهم": 0, "لكنك": 0,
    "لكننا": 0, "لكنا": 0, "لكنكم": 0, "لكنهما": 0, "أولئك": 2, "أولئكم": 2, "إله": 1, "إلهي": 1, "إلهنا": 1, "إلهك": 1,
    "إلهكم": 1, "إلههم": 1, "إلها": 1, "رحمن": 2, "طه": 0, "إسحق": 2, "إبرهيم": 2, "إسمعيل": 2,
}
_SILENT = {"أولئك": 1, "أولئكم": 1, "أولو": 1, "أولي": 1, "أولات": 1, "عمرو": 3, "مائة": 1, "مائتان": 1, "مائتين": 1}


TYPED, TYPED_END = "\ue010", "\ue011"        # after a word: the user vowelled it; and its last letter too (for the dialects)


# --- every way harakat are written -----------------------------------------------------------------------------------
_JOINED = {"\ufc5e": "\u0651\u064c", "\ufc5f": "\u0651\u064d", "\ufc60": "\u0651\u064e", "\ufc61": "\u0651\u064f",
           "\ufc62": "\u0651\u0650", "\ufc63": "\u0651\u0670", "\ufcf2": "\u0651\u064e", "\ufcf3": "\u0651\u064f",
           "\ufcf4": "\u0651\u0650", "\ufd3c": "\u064b", "\ufd3d": "\u064b"}
_SAME = str.maketrans({"\u06e1": "\u0652", "\u06df": None, "\u06e0": None, "\u08f0": "\u064b", "\u08f1": "\u064c",
                       "\u08f2": "\u064d", "\u065e": "\u064e", "\u06e5": "\u0648", "\u06e6": "\u064a", "\u06e7": "\u064a", "ں": "ن",
                       "ې": "ي", "ۍ": "ي", "ێ": "ي", "ۆ": "و"})
_H = "\u064b-\u0652\u0670"
_NOTHING = re.compile("[\u0610-\u061a\u0653\u0658-\u065d\u065f\u06d6-\u06e4\u06e8-\u06ed\u08d3-\u08ef\u08f3-\u08ff\u200b-\u200f"
                      "\u202a-\u202e\u2060-\u2069\ufeff\u00ad\u034f]")


def clean(text):
    """Arabic with every form of a haraka written the one way the rules read: the Mushaf's sukun and open tanween, signs
    joined in one character, a hamza put on afterwards, small letters, marks in any order, and nothing invisible inside a
    word."""
    if not any(c > "\u0652" for c in text) and "\u0640" not in text and "\u064eآ" not in text:
        return unicodedata.normalize("NFC", text)
    text = "".join(_JOINED.get(c) or (unicodedata.normalize("NFKC", c).strip() if "\ufb50" <= c <= "\ufdff" or "\ufe70" <= c <= "\ufefc"
                                      else c) for c in text)
    text = unicodedata.normalize("NFC", text)
    # a hamza sitting on a tatweel or straight on the line: شَيْـًٔا
    text = re.sub("\u0640([%s]*)[\u0654\u0655]([%s]*)" % (_H, _H), r"ئ\1\2", text)
    text = re.sub("([اٱوىي])([%s]+)\u0654" % _H, lambda m: {"ا": "أ", "ٱ": "أ", "و": "ؤ"}.get(m[1], "ئ") + m[2], text)
    text = re.sub("([اٱ])([%s]+)\u0655" % _H, r"إ\2", text)
    text = re.sub("[\u0654\u0655]", "ء", text)
    # a long i or u shown by a sign under or over the letter: بِهٖ، لَهٗ
    text = re.sub("([%s]*)\u0656" % _H, "\u0650ي", text)
    text = re.sub("([%s]*)\u0657" % _H, "\u064fو", text)
    text = _NOTHING.sub("", text.translate(_SAME)).replace("\u0640", "")
    # the Mushaf's الصَّلَوٰة and هُدَىٰ: the small alif is the vowel, its letter is not said; مَآ and جَآءَ are long, with no hamza
    text = re.sub("\u064e?و\u0670", "\u064eا", text)
    text = re.sub("ى\u0670", "ى", text)
    text = re.sub("\u064eآ(?=ء|[^\u0621-\u0652]|$)", "\u064eا", text)
    return text


_AWORD = re.compile("[\u0621-\u063a\u0641-\u064a\u0671][\u0621-\u063a\u0641-\u064a\u0671%s]*" % _H)
_SKEL = str.maketrans("أإآٱىؤئ", "اااايوي")


def skeleton(word):
    return re.sub("[%s]" % _H, "", word).translate(_SKEL)


def _join(units):
    return "".join(c + (SHADDA if SHADDA in m else "") + "".join(sorted(m - {SHADDA})) for c, m in units)


def _merge(typed, given, pause, tell=False):
    """The word as given by Fasih's text stage, with every haraka the user typed in it."""
    t, g = _letters(typed), _letters(given)
    if len(t) != len(g):
        return given
    last, end = len(g) - 1, ""
    for i, ((_c, a), unit) in enumerate(zip(t, g)):
        if not a:
            continue
        b = unit[1]
        if i == last and pause and a & (set(SHORT) | {"\u064c", "\u064d"}):
            a = a & {SHADDA}                              # the end of a phrase is said without its case ending, as everywhere
            if not a:
                continue
        if a - {SHADDA}:
            sun = i and g[i - 1][0] == "ل" and _c in _SUN
            b = set(a) | ({SHADDA} if sun and SHADDA in b else set())
        else:
            b = b | {SHADDA}
        g[i] = [unit[0], b]
        if a - {SHADDA} and (i == last or i == last - 1 and g[last][0] in "اى" and "\u064b" in a):
            end = TYPED_END
    return _join(g) + (TYPED + end if tell else "")


def with_typed(typed, given, pausal=True, plain=None):
    """Fasih's prepared text with the harakat the user typed put back wherever they were changed or left out. plain: which
    words that the user did not vowel lose the harakat they were given (a function of the bare word), for the dialects."""
    import difflib
    typed = clean(typed)
    a = [(m.group(), skeleton(m.group())) for m in _AWORD.finditer(typed)]
    spans = [(m.start(), m.end(), m.group(), skeleton(m.group())) for m in _AWORD.finditer(given)]
    pairs = {}
    if any(re.search("[%s]" % _H, w) for w, _k in a):
        sm = difflib.SequenceMatcher(None, [k for _w, k in a], [x[3] for x in spans], autojunk=False)
        for i, j, n in sm.get_matching_blocks():
            for k in range(n):
                pairs[j + k] = a[i + k][0]
    elif plain is None:
        return given
    tell = plain is not None
    out, pos = [], 0
    for j, (st, en, w, key) in enumerate(spans):
        out.append(given[pos:st])
        t = pairs.get(j, "")
        if plain is not None and plain(key):
            w = re.sub("[%s]" % _H, "", w)
        if t and re.search("[%s]" % _H, t):
            rest = given[en:].lstrip(" ")
            w = _merge(t, w, pausal and (not rest or rest[0] in "،؛؟.,;:?!…\n"), tell)
        out.append(w)
        pos = en
    return "".join(out) + given[pos:]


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


def spoken_stress(phones, word):
    """The stressed vowel of a formal word as it is said: its case ending does not move the stress (المُتَحَدِّثَةُ is stressed on
    حَدّ, as المُتَحَدِّثَة is)."""
    end = re.search("[\u064b-\u0650]\u0651?$|\u064b[اى]$", word)
    if end and len(phones) > 4:
        cut = 2 if phones[-1] == "n" and phones[-2] in SHORT.values() else 1 if phones[-1] in SHORT.values() else 0
        stem = phones[:-cut] if cut else phones
        if word.rstrip("\u064b\u064c\u064d\u064e\u064f\u0650").endswith("ة") and cut:
            stem = stem[:-1]                              # its t is silent at a pause
        if cut and sum(p in _VOWELS for p in stem) > 1:
            return stress_at(stem)
    return stress_at(phones)


_WORD = re.compile("[\u0621-\u064a\u0671\u067e\u0686\u0698\u06a4\u06a8\u06a9\u06af\u06be\u06c1\u06cc"
                   "\u064b-\u0652\u0670\u0640%s%s]+|[،؛؟۔,;:.?!…]" % (TYPED, TYPED_END))


def arabic_pieces(text, dialect=None):
    """Fasih's text -> [("mark", ",") or ("word", [(sound, stress)])]. dialect: "arz", "apc" or "ars" for a voice that
    speaks one (DIALECTS); None for Modern Standard Arabic."""
    out, initial = [], True
    for t in _WORD.findall(clean(text)):
        if dialect not in DIALECTS:
            t = t.replace(TYPED, "").replace(TYPED_END, "")
        if t in _PAUSES:
            mark = _PAUSES[t]
            if out and out[-1][0] == "mark":
                if out[-1][1] in ",:;" and mark in ".?!":
                    out[-1] = ("mark", mark)
            elif out:
                out.append(("mark", mark))
            initial = True
            continue
        if dialect in DIALECTS:
            before = out[-1][1][-1][0] if out and out[-1][0] == "word" else ""
            ph, s = dialect_word(t, dialect, initial, before in _VOWELS)
        else:
            ph, s = arabic_word(t, initial), None
            if ph:
                s = spoken_stress(ph, t)
        if not ph:
            continue
        if ph[0] == "lˤ" or "lˤ" in ph:
            # Allah's name after an i in the word before it (بِسْمِ ٱللَّهِ): a light l
            before = next((w for k, w in reversed(out) if k == "word"), None) if not initial else None
            if before and before[-1][0] in ("i", "iː") and ph[0] == "lˤ":
                ph = ["l" if p == "lˤ" else p for p in ph]
        if s is None:
            s = stress_at(ph)
        if dialect == "apc" and not initial and ph[0] == "i" and len(ph) > 2 and ph[1] not in _VOWELS and out[-1][0] == "word":
            # «بنت الجيران»: the vowel that links the two words ends the first one, as these models learned it
            out[-1] = ("word", out[-1][1] + [("i", 0)])
            ph, s = ph[1:], s - 1 if s else s
        out.append(("word", [(p, 1 if k == s else 0) for k, p in enumerate(ph)]))
        initial = False
    return out


# --- dialects ---------------------------------------------------------------------------------------------------------
# A model trained on a dialect says that dialect's sounds, so its voices read by the dialect's rules, as the models'
# authors describe them (oddadmix/tiny-voca-neural-egyptian-, -levantine- and -saudi-code-switching): no case endings,
# the dialect's consonants and long vowels, its endings, and the everyday words whose form differs. The harakat inside a
# word stay those of Fasih's diacritizer, or the user's.
#
# The harakat of a word come from the user, wherever the user typed them. For the rest: the dialect's own words (the
# authors' lists), then a dictionary of Egyptian as it is spoken (made from the corpus of the Egyptian voice of eSpeak NG
# in oddadmix/tiny-voca-neural-egyptian-code-switching, GPL 3), whose vowels serve the two other dialects too, then the
# usual shape of an Arabic word; or, when the user asks for it, Fasih's diacritizer.
DIALECTS = {
    # sounds; the everyday ق; the article's vowel, at the start and after a consonant; «كتابه»; whether ة is said e
    "arz": {"sounds": {"dʒ": "ɡ", "θ": "s", "ð": "z", "ðˤ": "zˤ"}, "q": "ʔ", "al": "ii", "hu": ["u"], "e": False},
    "apc": {"sounds": {"dʒ": "ʒ", "θ": "s", "ð": "z", "ðˤ": "zˤ"}, "q": "ʔ", "al": "ai", "hu": ["o"], "e": True},
    "ars": {"sounds": {}, "q": "ɡ", "al": "ai", "hu": ["a", "h"], "e": False},
}
# Egyptian: words with the everyday ق that the dictionary may lack (without their proclitics and endings)
_EVERYDAY_Q = set("""قال قلت قول اقول يقول تقول نقول قالت قالو قلب قلوب قهوة قهو قبل قدام وقت اوقات دقيقة دقيق دقائق دقايق قريب قعد
قاعد يقعد قام قوم يقوم قلم اقلام سوق اسواق طريق طرق فوق قديم قصير قوي قليل ورق ورقة اوراق رقبة قميص قمر بقي بقى يبقى تبقى لقى لقي
يلقى شقة سرق يسرق حلق قطع يقطع قطة قفل يقفل قدر يقدر تقدر نقدر اقدر بقرة قرش قشر معلقة ملعقة ضيق عتيق قرد طبق فرق قلق يقلق رقص
يرقص قرب يقرب حقيبة وقف يوقف يقف واقف ساق يسوق سواق قماش عقل عرق قاس قص قلي ازرق زرقاء دق يدق صدق يصدق ذاق ذوق قمح برق مقص
احمق غرق يغرق حرق يحرق لصق""".split())
_AN_KEPT = set("""شكرا عفوا اهلا سهلا مرحبا ابدا طبعا مثلا دائما دايما جدا تقريبا فعلا احيانا غالبا حاليا اصلا حقا فورا اولا ثانيا ثالثا
اخيرا سابقا لاحقا معا تماما خصوصا عموما قريبا كثيرا قليلا يوميا مباشرة عادة صباحا مساء ليلا نهارا غدا""".split())
_ROOT_H = set("""وجه فقه شبه كره نبه اتجاه مياه انتباه رفاه شفاه اله تنزيه تشبيه توجيه ترفيه شبيه نزيه فقيه وجوه تافه الله لله
والله بالله فالله تنبيه""".split())
_SUFFIX = re.compile("(?:ات|ها|هم|نا|كم|وا|ون|ين|تي|ته|تك|تها|[ةهكيتا])$")
_PROCLITIC = re.compile("^[وف]?(?:لل|[بكل]?ال|[بلك])?")

_TOKENS = re.compile("dʒ|[bdfhjklmnpqrstvwxzħɡɣʃʒʔʕθð]ˤ?|[aeiouɑ]ː?|ː|ˈ")
_DATA = {}


def _data():
    if not _DATA:
        import json
        import os
        import zlib
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "tinyvoca_dialects.json"), encoding="utf-8") as f:
            d = json.load(f)
        lists = {}
        for name in ("arz", "msa", "apc"):
            with open(os.path.join(here, "tinyvoca_%s.dat" % name), "rb") as f:
                lists[name] = _Words(zlib.decompress(f.read()))
        _DATA.update(words=d["words"], q={k: set(v) for k, v in d["q"].items()}, **lists)
    return _DATA


class _Words:
    """A dictionary of many thousand words kept as one sorted text ("word value" a line) and searched in place: a dict
    of it would take ten times the memory inside NVDA."""

    def __init__(self, text):
        import array
        self.text = text
        self.at = array.array("I", [0] + [m.end() for m in re.finditer(b"\n", text)])

    def get(self, word):
        key, lo, hi = word.encode("utf-8") + b" ", 0, len(self.at)
        while lo < hi:
            mid = (lo + hi) // 2
            a = self.at[mid]
            got = self.text[a:self.text.find(b" ", a) + 1]
            if got == key:
                end = self.text.find(b"\n", a)
                return self.text[a + len(key):end if end >= 0 else len(self.text)].decode("utf-8")
            if got[:-1] < key[:-1]:
                lo = mid + 1
            else:
                hi = mid
        return None


def _formal_word(bare):
    """A formal word's harakat, as its letters with their marks, or None: the word itself, or without the article or a one-letter
    proclitic."""
    msa = _data()["msa"]
    for w in (bare, bare.translate(_SKEL)):
        got = msa.get(w)
        if got:
            return _letters(got)
    if len(bare) > 4 and bare[:2] in ("ال", "لل"):
        got = _formal_word(bare[2:])
        if got:
            return [[bare[0], set() if bare[0] == "ا" else {KASRA}], ["ل", set()]] + got
    if len(bare) > 3 and bare[0] in "وفبلك":
        got = _formal_word(bare[1:])
        if got:
            return [[bare[0], {KASRA if bare[0] in "بل" else FATHA}]] + got
    return None


def _put(units, marks):
    """The harakat of a dictionary's word on the letters that have none; False when the user's own say it is another word."""
    if len(units) != len(marks) or any(m - {SHADDA} and x and not m <= x | {SUKUN} for (_c, m), (_d, x) in zip(units[:-1], marks[:-1])):
        return False
    if any(SHADDA in m and SHADDA not in x for (_c, m), (_d, x) in zip(units, marks)):
        return False
    for u, (c, x) in zip(units, marks):
        if u[0] == "ا" and c in "أإآ":
            u[0] = c                                      # الاحد: the hamza left out in typing
        if not u[1] - {SHADDA}:
            u[1] |= x
    return True


_HEAVY = ("sˤ", "dˤ", "tˤ", "zˤ", "ðˤ")


def _cairene_colour(sounds):
    """The Egyptian model has no heavy consonants: what tells طار from تار is the vowel, as it learned it. One heavy letter
    darkens every a of the word, and a short i or u beside it is said e or o, as beside ح and ع."""
    heavy = any(p in _HEAVY for p in sounds)
    out, last = [], len(sounds) - 1
    for k, p in enumerate(sounds):
        near = (sounds[k - 1] if k else "", sounds[k + 1] if k < last else "")
        if heavy and p in ("a", "aː"):
            p = "ɑ" + p[1:]
        elif p in ("i", "u") and k < last and any(x in ("ħ", "ʕ") or x in _HEAVY for x in near):
            p = "e" if p == "i" else "o"
        out.append(p)
    return out


def _plain(sounds):
    """The dictionary's sounds without the Egyptian vowel colours."""
    return [{"ɑ": "a", "ɑː": "aː", "e": "i", "o": "u"}.get(p, p) for p in sounds]


def cairene_stress(sounds):
    """The index of the stressed vowel of an Egyptian word, as it is stressed in Cairo (the author's rule)."""
    at = [k for k, p in enumerate(sounds) if p in _VOWELS]
    if not at:
        return None
    n, weight = len(at), []
    for j, k in enumerate(at):
        coda = (at[j + 1] - k - 2) if j + 1 < n else len(sounds) - k - 1
        weight.append(1 + sounds[k].endswith("ː") + min(2, max(0, coda)))
    if n == 1 or weight[-1] >= 3:
        return at[-1]
    if weight[-2] >= 2 or n == 2:
        return at[-2]
    heavy = max((i for i in range(n - 2) if weight[i] >= 2), default=-1)
    return at[n - 2 if (n - 3 - heavy) % 2 == 0 else n - 3]


# digits said one by one arrive spelled with ه
_DIGIT_H = {w + "ه": w + "ة" for w in "واحد ثلاث اربع أربع خمس ست سبع ثماني تسع عشر".split()}


def _sounds(ipa):
    """(sounds, index of the stressed one or None) of a dictionary's word."""
    out, stress, mark = [], None, False
    for x in _TOKENS.findall(ipa):
        if x == "ˈ":
            mark = True
        elif x == "ː":
            if out:
                out.append(out[-1])                   # a doubled consonant
        else:
            out.append(x)
            if mark and x[0] in "aeiouɑ":
                stress, mark = len(out) - 1, False
    return out, stress


_CLITIC = {"و": ["w", "i"], "ف": ["f", "a"], "ب": ["b", "i"], "ل": ["l", "i"], "ك": ["k", "a"], "ه": ["h", "a"], "ح": ["ħ", "a"]}


def _egyptian(bare):
    """An unvowelled word's Egyptian sounds from the dictionary (with a proclitic or the article taken off if need be), or
    None: (sounds, stress)."""
    arz = _data()["arz"]
    p = arz.get(bare) or arz.get(bare.translate(_SKEL))
    if p:
        return _sounds(p)
    if len(bare) > 4 and bare.startswith("ال"):
        p = arz.get(bare[2:]) or arz.get(bare[2:].translate(_SKEL))
        if p:
            q, st = _sounds(p)
            first = q[0] if bare[2] in _SUN else "l"
            return ["i", first] + q, st + 2 if st is not None else None
    if len(bare) > 4 and bare.startswith("لل"):           # للتفعيل: to the ..., one l and the article's
        got = _egyptian(bare[2:])
        if got and got[0][0] not in _VOWELS:
            q, st = got
            return ["l", "i", q[0] if bare[2] in _SUN else "l"] + q, st + 3 if st is not None else None
    if len(bare) > 3 and bare[0] in "وفبلك":
        got = _egyptian(bare[1:])
        if got:
            q, st = got
            head = list(_CLITIC[bare[0]])
            if q[0] in _VOWELS:
                head = head[:1] + (["i"] if q[0] == "i" else [])
                if q[0] == "i":
                    q, st = q[1:], st - 1 if st else st
            return head + q, st + len(head) if st is not None else None
    return None


def _levantine(bare):
    """An unvowelled word's sounds in the towns of the Levant, from Maknuune's words (CC BY-SA 4.0): the word itself, or with
    a pronoun, the article or a proclitic taken off."""
    apc = _data()["apc"]
    p = apc.get(bare) or apc.get(bare.translate(_SKEL))
    if p:
        return _sounds(p)[0]
    if len(bare) > 4 and bare.startswith("ال"):
        q = _levantine(bare[2:])
        return ["a", q[0] if bare[2] in _SUN else "l"] + q if q and q[0] not in _VOWELS else None
    if len(bare) > 4 and bare.startswith("لل"):
        q = _levantine(bare[2:])
        return ["l", "i", q[0] if bare[2] in _SUN else "l"] + q if q and q[0] not in _VOWELS else None
    if len(bare) > 5 and bare[:3] in ("وال", "بال", "هال", "عال", "فال", "كال"):
        q = _levantine(bare[3:])
        head = {"و": ["w", "i"], "ب": ["b", "i"], "ه": ["h", "a"], "ع": ["ʕ", "a"], "ف": ["f", "a"], "ك": ["k", "a"]}[bare[0]]
        return head + [q[0] if bare[3] in _SUN else "l"] + q if q and q[0] not in _VOWELS else None
    for tail, said in _PRONOUNS["apc"] + [("ه", ("o",))]:
        stem = bare[:-len(tail)]
        if len(stem) < 3 or not bare.endswith(tail):
            continue
        q = apc.get(stem)
        if q:
            q = _sounds(q)[0]
            if q[-1] not in _VOWELS:
                return q + list(said)
        elif stem.endswith("ت"):                      # سيارتي: her ة is a t before a pronoun
            q = apc.get(stem[:-1] + "ة")
            if q:
                q = _sounds(q)[0][:-1]
                joined = said[0] in _VOWELS and len(q) > 1 and (q[-2] in _VOWELS)
                return q + (["t"] if joined else ["i", "t"]) + list(said)
    if len(bare) > 3 and bare[0] in "وفبل":
        q = _levantine(bare[1:])
        if q:
            return {"و": ["w"], "ف": ["f"], "ب": ["b"], "ل": ["l"]}[bare[0]] + ([] if q[0] in _VOWELS else ["i"] if bare[0] in "بل" else ["a"]) + (
                q[1:] if q[0] == "ʔ" and bare[1] == "ا" else q)
    return None


_SAID = {"ق": "qʔ", "ج": "ɡʒ", "ث": "θst", "ذ": "ðzd", "ظ": "zd", "ض": "dz", "ط": "t", "ص": "sz", "س": "sz", "ء": "ʔj", "أ": "ʔ", "إ": "ʔ",
         "ؤ": "ʔw", "ئ": "ʔj", "ة": "t", "ز": "zs", "ت": "t", "د": "dt"}


def _voweled(units, sounds):
    """The harakat a word's letters have in these sounds, put on the letters that have none; False when the two do not
    match."""
    k, got = 0, []
    n = len(sounds)
    for i, (c, _m) in enumerate(units):
        m = set()
        if i == 1 and c in "اٱ" and units[0][0] in "وفبلك" and len(units) > 3 and units[2][0] == "ل":
            pass                                          # the article after a proclitic
        elif c in "اٱى" and i:
            if k < n and sounds[k][0] in "aɑ":
                k += 1
            elif got and FATHA in got[-1]:
                pass
            elif not (i == len(units) - 1):
                return False
        elif c in "اٱ":
            if k < n and sounds[k] == "ʔ":
                k += 1
            if k < n and sounds[k] in ("a", "i", "u"):
                m.add({"a": FATHA, "i": KASRA, "u": DAMMA}[sounds[k]])
                k += 1
        elif c in "وي" and k < n and sounds[k] in ({"و": ("uː", "oː", "o"), "ي": ("iː", "eː", "i", "e")}[c]) and got:
            wide = sounds[k][0] in "oe" and len(sounds[k]) > 1
            got[-1].add(FATHA if wide else DAMMA if c == "و" else KASRA)
            if wide:
                m.add(SUKUN)
            k += 1
        elif c == "آ":
            if sounds[k:k + 2] != ["ʔ", "aː"]:
                return False
            k += 2
        elif c == "ة":
            if k < n and sounds[k] == "a":
                got[-1].add(FATHA)
                k += 1
            elif got and FATHA not in got[-1]:
                got[-1].add(FATHA)
        elif c == "ه" and i == len(units) - 1 and k < n and sounds[k] in ("u", "a", "o"):
            m.add(DAMMA)
            k += 1
        else:
            want = _SAID.get(c) or CONS.get(c, "")[:1]
            if c == "ل" and i in (1, 2) and units[i - 1][0] in "اٱ" and k + 1 < n and sounds[k] == sounds[k + 1]:
                got.append(m)
                k += 1                                    # the article before a sun letter
                continue
            if k >= n or sounds[k][0] not in want:
                return False
            k += 1
            if k < n and sounds[k] == sounds[k - 1]:
                m.add(SHADDA)
                k += 1
            elif SHADDA in _m:
                return False                              # the user's word is another one
            nxt = units[i + 1][0] if i + 1 < len(units) else ""
            if nxt and nxt in "اى" and k < n and sounds[k][0] in "aɑ":
                m.add(FATHA)
            elif k < n and sounds[k] in ("a", "i", "u", "e", "o", "ɑ") and not (nxt in "اىة" and nxt and sounds[k] == "a") and not (
                    nxt == "ه" and i + 2 == len(units) and k == n - 1):
                if nxt and nxt in "وي" and k + 1 <= n and (k + 1 == n or sounds[k + 1][0] not in "wj") and sounds[k] in ("u", "o", "i", "e"):
                    pass
                else:
                    m.add({"a": FATHA, "ɑ": FATHA, "i": KASRA, "e": KASRA, "u": DAMMA, "o": DAMMA}[sounds[k]])
                    k += 1
            elif nxt and nxt not in "اىةوي":
                m.add(SUKUN)
            elif nxt and k < n and sounds[k][0] not in "aeiouɑ":
                m.add(SUKUN)
        got.append(m)
    if k == n - 1 and sounds[k] == "n" and sounds[k - 1] == "a" and units[-1][0] == "ا" and len(got) > 1:
        got[-2] = (got[-2] - {FATHA}) | {"\u064b"}         # شكرا: shukran
        k += 1
    if k < n:
        return False
    for u, m in zip(units, got):
        if not u[1]:
            u[1] |= m
        elif u[1] == {SHADDA}:
            u[1] |= m - {SUKUN}
    return True


def _shape(units):
    """The likely harakat of a word no list knows, from the usual shapes of Arabic words, on the letters that have none."""
    n, i = len(units), 0
    if n > 4 and units[0][0] in "وفبلك" and units[1][0] in "اٱ" and units[2][0] == "ل":
        units[0][1] |= set() if units[0][1] else {KASRA if units[0][0] in "بل" else FATHA}
        i = 3
    elif n > 4 and units[0][0] in "اٱ" and units[1][0] == "ل":
        i = 2
    elif n > 4 and units[0][0] in "وف":
        units[0][1] |= set() if units[0][1] else {FATHA}
        i = 1
    first = i

    def long_at(j):
        if j <= first or j >= n or units[j][1]:
            return False
        c = units[j][0]
        return c in "اى" or c in "وي" and (j == n - 1 or units[j + 1][0] not in "اىةوي")

    if n - first > 4 and units[first][0] == "م" and units[first + 1][0] == "ت" and not any(units[j][1] for j in (first, first + 1)) and (
            not long_at(first + 2)):
        units[first][1].add(DAMMA)                   # متصفح، متقدم
        units[first + 1][1].add(FATHA)
        if n - first == 5 and not units[n - 2][1] and not long_at(n - 2):
            units[n - 2][1] |= {SHADDA, KASRA}
    before = None                                    # what comes before the letter: None, "short" (an open syllable) or "long"
    while i < n:
        c, m = units[i]
        if long_at(i) or c == "آ":
            before = "long"
            i += 1
            continue
        if m & (set(SHORT) | set(TANWEEN) | {DAGGER}):
            before = "short"
        elif SUKUN in m:
            before = None
        elif i == n - 1 or c == "ة":
            pass
        else:
            nxt = units[i + 1][0]
            if long_at(i + 1) or nxt in "ةآ":
                m |= {FATHA} if nxt in "اىةآ" else {DAMMA} if nxt == "و" else {KASRA}
                before = "short"
            elif before == "short" and i + 2 < n and SHADDA not in m and SHADDA not in units[i + 1][1] and (long_at(i + 2) or units[i + 2][0] == "ة" or i + 3 < n):
                m.add(SUKUN)
                before = None
            else:
                m.add(KASRA if before == "long" else DAMMA if i == first and c == "م" and n - first > 4 and not any(
                    long_at(j) and units[j][0] == "و" for j in range(n)) else KASRA if c == "إ" else FATHA)
                before = "short"
        i += 1


def _fill(units, dialect):
    """Harakat for the letters the user left bare."""
    bare = _bare(units)
    need = [i for i, (c, m) in enumerate(units[:-1]) if not m - {SHADDA} and c not in "اٱىآة" and units[i + 1][0] not in "اىآ"
            and not (c in "وي" and i) and not (c == "ل" and i and units[i - 1][0] in "اٱ")]
    if not need:
        return
    for source in {"arz": ("arz", "msa"), "apc": ("apc", "msa", "arz"), "ars": ("msa", "apc", "arz")}[dialect]:
        # each dialect's own words first; Saudi has no such list: the formal words, which its model learned, then its neighbours'
        if source == "msa":
            got = _formal_word(bare)
            if got and _put(units, got):
                if units[-1][0] == "ه" and not units[-1][1] and len(units) > 2 and bare not in _ROOT_H and units[-2][0] not in "اوي":
                    cairo = _egyptian(bare)
                    if _formal_word(bare[:-1] + "ة") and (not _formal_word(bare[:-1]) or cairo and cairo[0][-1] in ("a", "ɑ")):
                        units[:] = _letters(bare[:-1] + "ة")
                        _put(units, _formal_word(bare[:-1] + "ة"))
                        units[-1][0] = "ة"                       # مدرسه, as many write مدرسة
                    else:
                        units[-1][1].add(DAMMA)                  # كتابه: his book
                return
        elif source == "apc":
            got = _levantine(bare)
            if got and _voweled(units, _plain(got)):
                return
        else:
            got = _egyptian(bare)
            if got and _voweled(units, _plain(got[0])):
                return
    _shape(units)


def known(dialect):
    """For with_typed: whether a dialect's lists have a word (its skeleton)."""
    lex = _data()["words"][dialect]
    return lambda key: key in lex or (dialect == "apc" and bool(_levantine(key))) or bool(
        _egyptian(key)) and (dialect == "arz" or not _formal_word(key))


def in_lexicon(dialect):
    lex = _data()["words"][dialect]
    return lambda key: key in lex


def _everyday(bare):
    """Whether a word's ق is one of the everyday ones (Egyptian)."""
    stem = _PROCLITIC.sub("", bare)
    for w in (bare, stem):
        for _k in range(3):
            if w in _EVERYDAY_Q or w + "ة" in _EVERYDAY_Q:
                return True
            shorter = _SUFFIX.sub("", w)
            if shorter == w or len(shorter) < 2:
                break
            w = shorter
    return False


def _formal(bare, dialect):
    """Whether a word keeps its q in Levantine and Saudi, as the models' authors list them."""
    q = _data()["q"].get(dialect, ())
    stem = _PROCLITIC.sub("", bare)
    return any(w in q or w + "ة" in q or _SUFFIX.sub("", w) in q for w in (bare, stem))


_PRONOUNS = {
    "arz": [("ها", ("h", "a")), ("هم", ("h", "u", "m")), ("نا", ("n", "a")), ("ك", ("a", "k")), ("ي", ("i",))],
    "apc": [("ها", ("h", "a")), ("هم", ("h", "o", "n")), ("نا", ("n", "a")), ("كم", ("k", "o", "n")), ("كن", ("k", "o", "n")), ("ك", ("a", "k")), ("ي", ("i",))],
    "ars": [("ها", ("h", "a")), ("هم", ("h", "u", "m")), ("نا", ("n", "a")), ("كم", ("k", "u", "m")), ("ك", ("i", "k")), ("ي", ("i",))],
}
_SHORTENED = {"إلى": ("ʔ", "i", "l", "a"), "إل": ("ʔ", "i", "l", "a"), "عل": ("ʕ", "a", "l", "a"), "حت": ("ħ", "a", "t", "t", "a")}


def dialect_word(word, dialect, initial=True, after_vowel=False):
    """One word -> (its sounds in a dialect, the stressed one or None). Harakat the word has are kept; bare letters get the
    dialect's."""
    out, st = _dialect_word(word, dialect, initial, after_vowel)
    if dialect == "arz" and out:
        out = _cairene_colour(out)
        if st is None:
            st = cairene_stress(out)
    return out, st


def _dialect_word(word, dialect, initial, after_vowel):
    d = DIALECTS[dialect]
    typed, typed_end = TYPED in word, TYPED_END in word
    word = word.replace(TYPED, "").replace(TYPED_END, "")
    u = _letters(word)
    if not u:
        return [], None
    if _bare(u) in _DIGIT_H:
        u[-1] = ["ة", set()]
        word = "".join(c + "".join(m) for c, m in u)
    given = any(m for _c, m in u)
    bare = _bare(u).translate(_SKEL)
    exact = _bare(u)
    lex = _data()["words"][dialect]

    def article(out, st):
        """The article inside a phrase: its vowel only after a consonant."""
        if out[0] == "ʔ" and len(out) > 2 and out[1] in ("a", "i", "e"):
            out, st = out[1:], st - 1 if st else st
        if initial:
            return ["ʔ"] + out, st + 1 if st is not None else st
        if after_vowel:
            return out[1:], st - 1 if st else st
        return ["i"] + out[1:], st

    if exact in _SHORTENED or exact == "الى":                        # the pipeline writes إلى as إِلَ before the article
        return list(_SHORTENED.get(exact, ("ʔ", "i", "l", "a"))), None
    if exact == "ال":                                                 # «الـ» before a Latin word
        return (["ʔ", d["al"][0], "l"] if initial else ["l"] if after_vowel else ["i", "l"]), None
    al = exact.startswith("ال")
    if bare in lex and not typed:
        out, st = _sounds(lex[bare])
        if al and (out[0] in ("a", "e", "ʔ", "i") and "l" in out[1:3] or out[0] in ("a", "e") and out[1:2] == out[2:3]):
            return article(out, st)
        return out, st
    if not given:
        if len(bare) > 3 and bare[0] in "وفبلك" and bare[1:] in lex and not bare[1:].startswith("ال"):
            rest, _st = _sounds(lex[bare[1:]])
            head = {"و": ["w", "a"], "ف": ["f", "a"], "ك": ["k", "a"], "ب": ["b", "i"], "ل": ["l", "i"]}[bare[0]]
            if rest[0] == "ʔ" and rest[1:2] and rest[1] in ("i", "e"):
                rest = rest[1:]
            return (head[:1] if rest[0] in _VOWELS else head) + rest, None
        if len(bare) > 5 and bare.startswith("عال"):               # عالبيت: on the
            rest, st = dialect_word(word[1:], dialect, False, True)
            return ["ʕ", "a"] + rest, None
        if len(bare) > 4 and al and bare[2:] in lex and dialect != "arz":
            rest, _st = _sounds(lex[bare[2:]])
            return article(["a", rest[0] if bare[2] in _SUN else "l"] + rest, None)
        if dialect == "arz":
            got = _egyptian(exact)
            if got:
                out, st = got
                if al and (out[0] in ("i", "e") or out[0] == "ʔ" and out[1:2] and out[1] in ("i", "e")) and (exact[2:3] not in ("", "ت") or "l" not in out[:3]):
                    return article(out, st)
                if out[0] in ("i", "a", "u", "e"):
                    if initial or not after_vowel:
                        out, st = (["ʔ"] + out, st + 1 if st is not None else st) if initial else (out, st)
                return out, st
        # شلونك، عندهم: one of the dialect's own words with a pronoun
        for tail, said in _PRONOUNS[dialect]:
            stem = bare[:-len(tail)]
            if len(stem) > 2 and bare.endswith(tail) and stem in lex and stem[-1] not in "اويىةه":
                rest, _st = _sounds(lex[stem])
                if rest[-1] not in _VOWELS:
                    return rest + list(said), None
        if dialect == "apc":
            out = _levantine(exact)
            if out:
                return article(out, None) if al and out[0] == "a" else (out, None)
    _fill(u, dialect)
    # --- the ending: no case, no tanween (but in شكرًا and its like), the pronouns in the dialect's form
    allah = bare in _ROOT_H and "لل" in bare
    n, end = len(u), []
    if not typed and n > 4 and u[-2][0] + u[-1][0] in ("ها", "هم", "كم", "هن", "كن", "نا") and u[-3][0] not in "اوي" and _vowel(u[-3][1]) and (
            SHADDA not in u[-3][1]) and bare not in _ROOT_H and u[-3][1] & {DAMMA, KASRA, FATHA} and u[-2][0] != "ن":
        u[-3] = [u[-3][0], (u[-3][1] - set(SHORT)) | {SUKUN}]            # كتابُها: no case vowel before the pronoun
    if n > 1 and not allah and not typed_end:                            # an ending the user typed is said
        last, marks = u[-1]
        short = _vowel(marks)
        tan = any(t in m for t in TANWEEN for _c, m in u[-2:])
        if tan and bare in _AN_KEPT:
            pass
        elif tan and last in "اى" and any(t in u[-2][1] | marks for t in TANWEEN):
            u = u[:-1] if last == "ا" else u
            u[-1] = [u[-1][0], u[-1][1] - set(TANWEEN)]
            if last == "ى":
                u[-2] = [u[-2][0], (u[-2][1] - set(TANWEEN)) | {FATHA}]
        elif tan:
            u[-1] = [last, marks - set(TANWEEN)]
        elif last == "ه" and short and bare not in _ROOT_H and n > 2:
            if u[-2][0] in "اوي" and _vowel(u[-2][1]) is None:
                u[-1] = [last, set()]                                    # فيه، عليه، أبوه: h after a long vowel
            else:
                u = u[:-1]
                u[-1] = [u[-1][0], u[-1][1] - set(SHORT)]
                end = list(d["hu"])
        elif last == "ك" and short in ("a", "i") and n > 2 and bare not in ("ذلك", "كذلك", "لذلك", "بذلك") and u[-2][0] not in "اوي":
            before = _vowel(u[-2][1])
            if before in ("a", "u") or before is None and SUKUN in u[-2][1] or short == "i":
                u = u[:-1]
                u[-1] = [u[-1][0], u[-1][1] - set(SHORT)]
                end = [("i" if short == "i" else "a"), "k"]
            else:
                u[-1] = [last, set()]
        elif short:
            u[-1] = [last, marks - set(SHORT)]
    if not end and not typed_end and n > 2 and u[-1][0] == "ي" and SHADDA in u[-1][1]:
        u[-1] = ["ي", set()]                                             # سعودي، نصي: the last i of a dialect is short and single
        nisba = True
    else:
        nisba = False
    marbuta = u[-1][0] == "ة" and not end and not typed_end
    text = "".join(c + "".join(sorted(m)) for c, m in u)
    is_article = re.match("^[اٱ][\u064b-\u0652\u0670]*ل", text) is not None and n > 3
    out = arabic_word(text, True if is_article or initial else False)
    if not out:
        return end, None
    if is_article and not allah:
        out[1] = d["al"][0 if initial else 1]
        if not initial:
            out = out[2:] if after_vowel else out[1:]
    elif not initial and u[0][0] in "اٱ" and not after_vowel and out[0] not in _VOWELS and len(out) > 1 and out[1] not in _VOWELS:
        out = ["i"] + out                                                # استقبل after a consonant
    # --- the sounds
    if "q" in out and (_everyday(bare) if dialect == "arz" else not _formal(bare, dialect)):
        out = [d["q"] if p == "q" else p for p in out]
    out = [d["sounds"].get(p, p) for p in out]
    if bare not in ("او", "اي", "كي", "لكي", "لو"):
        # بيت، يوم: a long e and a long o; not in the double w and y of أوّل and سيّد, nor before a vowel
        k, res = 0, []
        while k < len(out):
            nxt = out[k + 1] if k + 1 < len(out) else ""
            after = out[k + 2] if k + 2 < len(out) else ""
            if out[k] == "a" and nxt in ("j", "w") and after not in _VOWELS and after != nxt and (after or not end):
                res.append("eː" if nxt == "j" else "oː")
                k += 2
            else:
                res.append(out[k])
                k += 1
        out = res
    if nisba and out[-1] in ("iː", "j"):
        out = out[:-1] + ["i"] if out[-1] == "iː" else out
    if marbuta and d["e"] and out[-1] == "a" and len(out) > 1:
        c, v = out[-2], out[-3] if len(out) > 2 else ""
        if not (c in ("ʕ", "ħ", "x", "ɣ", "h", "ʔ", "q", "sˤ", "dˤ", "tˤ", "zˤ", "w") or c == "r" and v not in ("i", "iː", "e", "eː")):
            out[-1] = "e"
    if dialect == "arz" and not end and not marbuta and not typed_end and out[-1] in ("aː", "iː", "uː") and sum(p in _VOWELS for p in out) > 1:
        out[-1] = out[-1][0]                                             # إلى، هذا، كتابي: a last long vowel is said short
    return out + end, None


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
        self.back = "ɑ" in self.id and "ħ" in self.id and "sˤ" in self.id     # the Egyptian model's are given by dialect_word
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


_LATIN_RUN = re.compile("([A-Za-z\u00c0-\u024f][A-Za-z0-9\u00c0-\u024f'’.&+/\\-]*(?:[ \u00a0]+[A-Za-z0-9\u00c0-\u024f][A-Za-z0-9\u00c0-\u024f'’.&+/\\-]*)*)")
_FRENCH = re.compile("[àâçéèêëîïôûùœæ]|\\b(?:[ldnsjmtc]|qu)['’]|\\b(?:le|la|les|des|du|un|une|et|est|pour|dans|avec|sur|au|aux|merci|bonjour|"
                     "beaucoup|je|tu|nous|vous)\\b", re.I)
_SUN_LATIN = {"t", "d", "s", "z", "n", "l", "ɹ", "r", "ʁ", "ʃ", "ʒ", "θ", "ð"}


def bilingual_runs(text):
    """[(whether Latin, text)] for an Arabic voice that also speaks English."""
    return [(k % 2 == 1, t) for k, t in enumerate(_LATIN_RUN.split(text)) if t.strip()]


def is_french(text):
    return bool(_FRENCH.search(text))


def join_article(pieces, words):
    """«الـ meeting»: the Arabic article written before a Latin word is one word with it (it-team, il-meeting)."""
    if words and pieces and pieces[-1][0] == "word" and words[0]:
        w = [p for p, _s in pieces[-1][1]]
        if w == ["l"] or len(w) >= 2 and w[-1] == "l" and w[-2] in ("a", "i", "e") and len(w) <= 5 and (len(w) == 2 or w[-3] in ("ʔ", "w", "b", "f", "k", "l", "ʕ")):
            first = words[0][0][0]
            pieces.pop()
            words[0] = [(p, 0) for p in w[:-1]] + [(first if first in _SUN_LATIN else "l", 0)] + words[0]
    return words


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
        w = [(unicodedata.normalize("NFD", x), s) for x, s in v] if kind == "symbols" else _realize(v, sy) if arabic and kind == "word" else [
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
