# -*- coding: utf-8 -*-
"""Arabic text pipeline run (on the TTS thread) before RHVoice sees the text.

Combines the best processing of three add-ons:
  * ClaritySynth 3.0 (Riad Assoum): number/date/currency reading (ar_textnorm),
    Rawi diacritization that keeps the user's own harakat (ar_tashkeel + ar_g2p).
  * PlanetBlindTech's RHVoice Arabic (GPL-3.0): user dictionary and default
    pronunciation rules, emoji/symbol names, single-character names,
    presentation-form cleanup, post-diacritization fixes and pausal sukoon.
  * This add-on: connected-speech hamzat al-wasl marking (ar_prep), matching training.
Any failure falls back to the text so far, so speech never stops.
"""
import os
import re
import unicodedata
import threading

_AR = re.compile(r"[؀-ۿ]")
_DRAWN = re.compile("[\uFB50-\uFBB1\uFBD3-\uFD3D\uFD50-\uFDF1\uFDF2\uFE80-\uFEFC]")
_lock = threading.Lock()
_boot_lock = threading.Lock()
_ready = None

# user-adjustable (set by the driver)
options = {"textnorm": {}, "read_emojis": True, "pausal_ending": True, "full_case": False, "mixed_priority": "auto"}


def _log_error(msg):
    try:
        from logHandler import log
        log.error(msg, exc_info=True)
    except Exception:
        pass


def _boot():
    """Load Rawi once; thread-safe (preload thread and TTS thread may race)."""
    global _ready
    if _ready is not None:
        return _ready
    with _boot_lock:
        if _ready is not None:
            return _ready
        try:
            from .arabic import ar_tashkeel
            ar_tashkeel.set_backend(options.get("diacritizer", "rawi_barq"))
            _ready = True
        except Exception:
            _log_error("Fasih: tashkeel unavailable")
            _ready = False
    return _ready


def init_dictionaries(config_dir):
    try:
        from .pbt import dictionary_manager as dm
        dm.load_default()
        dm.load_user_dictionary(config_dir)
    except Exception:
        _log_error("Fasih: dictionaries unavailable")


def preload():
    """Load Rawi in the background so the first utterance is not slow (and the pause model and fixed words)."""
    try:
        _pause_model(); _fixed_table()
    except Exception:
        pass
    def run():
        if _boot():
            try:
                from .arabic import ar_tashkeel
                ar_tashkeel.diacritize_strict("بسم", backend=ar_tashkeel.get_backend())
            except Exception:
                pass
    threading.Thread(target=run, daemon=True).start()


_TAN_AFTER_ALIF = re.compile("\u0627\u064b")                        # اً -> ًا (standard spelling)
_FATHA_TAN = re.compile("\u064e+(?=[\u0627\u0649]?\u064b)|(?<=\u064b)\u064e+")  # fatha next to tanween
_DUP = re.compile("([\u064b-\u0652])\\1+")                          # the same mark twice


def _tanween_pre(text):
    return _TAN_AFTER_ALIF.sub("\u064b\u0627", text)


def _alif_fatha(text):
    # a fatha written on the alif instead of the letter before it (لاَم): the voice would read
    # the alif as a hamza (لَآم). Put the fatha back on the letter: لَام.
    return re.sub("([\u0628-\u064a])\u0627\u064e", "\\1\u064e\u0627", text)


# invisible format characters (ZWNJ, ZWJ, zero-width space, direction marks, BOM, soft hyphen,
# tatweel): the voice read them as breaks inside a word
_INVISIBLE = re.compile("[\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
_TATWEEL = "\u0640"
# names said when the cursor lands on one of them alone (sent raw, they hung the engine)
_INV_NAMES = {"\u200c": "مَانِعُ ٱلْوَصْل", "\u200d": "وَاصِل", "\u200b": "مَسَافَةٌ صِفْرِيَّة",
              "\u200e": "عَلَامَةُ ٱلْيَسَار", "\u200f": "عَلَامَةُ ٱلْيَمِين", "\u061c": "عَلَامَةٌ عَرَبِيَّة",
              "\u00ad": "شَرْطَةٌ مَخْفِيَّة", "\ufeff": "رَمْزٌ خَفِيّ", _TATWEEL: "تَطْوِيل"}


def _clean_invisible(text):
    """None if the text is only invisible characters / tatweel (then it is named or skipped)."""
    s = text.strip()
    if len(s) == 1 and (s in _INV_NAMES or _INVISIBLE.match(s)):
        return _INV_NAMES.get(s, "رَمْزٌ خَفِيّ")
    text = _INVISIBLE.sub("", text)
    if _TATWEEL in text:
        # 2.2: a tatweel that carries a hamza (سُـِٔلَ, ٱلۡـَٔاخِرَة, in Qur'anic script) is kept for _uthmani, which reads
        # it as a hamza; it used to be deleted first, and سُـِٔلَ came out سِءَل
        rest = re.sub("\u0640(?![\u064B-\u0653\u0656\u0657\u065E\u0670\u06E2\u06ED\u08F0-\u08F2]*[\u0654\u0655])", "", text)
        # inside or next to words the tatweel is only stretching: dropped (Rawi never sees it);
        # tatweels on their own are named
        text = rest if rest.strip() else _INV_NAMES[_TATWEEL]
    return text if text.strip() else " "


def _alif_marks(text):
    # a haraka on a bare alif (اُ، اِ، اْ، اّ) or on آ (which already holds its vowel) was read as an
    # extra vowel or a stutter: the mark is dropped (the alif's fathatan, اً, stays)
    text = re.sub("\u0627[\u064c-\u0652]+", "\u0627", text)
    return re.sub("\u0622[\u064b-\u0652]+", "\u0622", text)


def _tanween_post(text):
    text = _alif_marks(_alif_fatha(text))
    text = re.sub("\u0625[\u064e\u064f]", "\u0625\u0650", text)   # إ always takes kasra
    text = re.sub("(?<=\u064a\u0652)\u0643\u064e(?=\u0645)", "\u0643\u064f", text)  # عَلَيْكُم
    text = re.sub("(?<=\u064a\u0652)\u0647[\u064e\u064f](?=\u0645)", "\u0647\u0650", text)  # عَلَيْهِم
    text = _TAN_AFTER_ALIF.sub("\u064b\u0627", text)
    text = _FATHA_TAN.sub("", text)
    return _DUP.sub("\\1", text)


_MARKS_RE = re.compile("[\u064b-\u0652]")


def _strip_lone_tanween(text):
    """A word whose only mark is a final tanween (e.g. منبعًا) would be kept as
    'already diacritized' and left bare. Drop that tanween so Rawi vowels the word,
    and remember which words had it. Returns (text, set of word indexes)."""
    words = text.split(" ")
    had = set()
    for i, w in enumerate(words):
        m = re.search("([\u064b-\u064d])(\u0627|\u0649)?([^\u0621-\u064a]*)$", w)
        if m and len(_MARKS_RE.findall(w)) == 1:
            words[i] = w[:m.start()] + (m.group(2) or "") + m.group(3)
            had.add((i, m.group(1)))
    return " ".join(words), had


def _restore_tanween(text, had):
    if not had:
        return text
    words = text.split(" ")
    for i, mark in had:
        if i >= len(words):
            continue
        w = words[i]
        m = re.search("[\u064b-\u0650]?(\u0627|\u0649)?([^\u0621-\u064a\u064b-\u0652]*)$", w)
        if m:
            words[i] = w[:m.start()] + mark + (m.group(1) or "") + m.group(2)
    return " ".join(words)


# --- mixed Arabic / Latin text ---------------------------------------------------------
# A Latin island is a run of Latin words with what is attached to them (Ctrl+C, e-mail
# addresses, 5 PM, v2.0). In "auto" and "secondary" modes it is hidden from the Arabic
# normalizer and diacritizer, so the secondary voice gets it exactly as written
# (before, "I like playing" became "أول like playing": I was taken for a Roman numeral).
_LAT_WORD = r"[A-Za-z\u00C0-\u024F][A-Za-z\u00C0-\u024F0-9@._+\-/'\u2019&#%]*"     # 2.2: accented letters too (café, à)
# 2.2: a web address or an e-mail is one island with everything in it (? = # : and the rest), not cut at "=" with the
# rest read in Arabic; trailing sentence punctuation stays outside
_URL = r"(?:[A-Za-z][A-Za-z0-9+.\-]*://|www\.)[^\s<>\"'\u0600-\u06FF]*[^\s<>\"'.,;:!?)\]\u0600-\u06FF\u060C\u061F]"
# 2.22: the number in front of an island is ASCII digits only (an Arabic-Indic number before Latin text is read in Arabic:
# the English voice has no rule for ١٢٣ and said nothing), and it only starts where a number starts: inside a run such as
# 1,2,3,... every position was tried again, which took time growing with the square of the run and froze NVDA
_ISLAND = re.compile(_URL + "|" + r"(?:(?<![0-9])(?<![0-9][.,:])[0-9]+(?:[.,:][0-9]+)*[ \t]*)?" + _LAT_WORD + r"(?:[ \t]*[.,:;!?]?[ \t]+(?=[A-Za-z\u00C0-\u024F0-9])(?:[0-9]+(?:[.,:][0-9]+)*|" + _LAT_WORD + r"))*")
_ROMAN_OK = re.compile(r"(?:X{0,2})(?:IX|IV|V?I{0,3})")
_PUA = 0xE000


def _protect(text, mode, mark_numbers=False):
    keep = []

    def number(m):
        num = _marked(m.group(0))
        if NUM_ON not in num:
            return num
        keep.append(num)
        return chr(_PUA + len(keep) - 1)
    if mode == "arabic":
        return (_SIGNED.sub(number, text) if mark_numbers else text), keep

    def repl(m):
        tok = m.group(0)
        if mode == "auto" and len(tok) >= 2 and _ROMAN_OK.fullmatch(tok):
            # a Roman numeral right after an Arabic word (الفصل IV) is read in Arabic
            before = text[:m.start()].rstrip()
            if before and _AR.search(before[-1]):
                return tok
        if options.get("symbols_voice", "auto") == "secondary" and _SYMBOL_NAME is not None and re.search("[0-9]", tok) \
                and not re.search(r"[^\W\d_]", _SYMBOL_NAME.sub(" ", tok)):
            # 3.1: only the names of symbols are for the secondary voice; the numbers beside them follow their own setting
            return _SYMBOL_NAME.sub(lambda n: keep.append(n.group(0)) or chr(_PUA + len(keep) - 1), tok)
        keep.append(tok)
        return chr(_PUA + len(keep) - 1)
    out = _ISLAND.sub(repl, text)
    if mark_numbers:
        out = _SIGNED.sub(number, out)
    elif mode == "secondary":
        def num(m):
            keep.append(m.group(0))
            return chr(_PUA + len(keep) - 1)
        out = re.sub(r"[0-9]+(?:[.,:/][0-9]+)*", num, out)     # 2.22: Arabic-Indic numbers stay with the Arabic voice
    return out, keep


def _unprotect(text, keep):
    if not keep:
        return text
    return re.sub("[\uE000-\uF8FF]", lambda m: keep[ord(m.group(0)) - _PUA] if ord(m.group(0)) - _PUA < len(keep) else "", text)


# 2.2: in Arabic text, a time with AM/PM after «الساعة» and an amount with a currency code (20 USD) belong to the Arabic
# sentence: «الساعة 5 PM» was read «خمسة» then an English "PM", and «الرسم 20 USD.» read the number in Arabic and the
# code in English. They are put in Arabic words here, before the Latin islands are taken out.
_CLOCK_AMPM = re.compile(r"((?:\u0627\u0644)?\u0633\u0627\u0639\u0629\s*\d{1,2}(?:[:.]\d{2})?)\s*([AaPp])\.?\s?[Mm]\.?(?![A-Za-z])")
# 2.22: a time in Arabic-Indic digits is Arabic text: its AM/PM is read in Arabic too (١٢:٣٠ PM), with or without «الساعة»
_CLOCK_AMPM_AR = re.compile(r"((?<![\u0660-\u0669])[\u0660-\u0669]{1,2}(?:[:.][\u0660-\u0669]{2})?)\s*([AaPp])\.?\s?[Mm]\.?(?![A-Za-z])")
_CODES = {"USD": "دولار", "EUR": "يورو", "GBP": "جنيه إسترليني", "SAR": "ريال", "AED": "درهم", "EGP": "جنيه مصري",
          "KWD": "دينار كويتي", "QAR": "ريال قطري", "JOD": "دينار أردني", "LBP": "ليرة لبنانية", "BHD": "دينار بحريني",
          "OMR": "ريال عماني", "IQD": "دينار عراقي", "SYP": "ليرة سورية", "MAD": "درهم مغربي", "TND": "دينار تونسي",
          "DZD": "دينار جزائري", "JPY": "ين", "CHF": "فرنك سويسري", "TRY": "ليرة تركية"}
_AMOUNT_CODE = re.compile(r"(?<=[\u0621-\u064A\u064B-\u0652]\s)(\d[\d,]*(?:\.\d+)?)\s*(" + "|".join(_CODES) + ")(?![A-Za-z])")


# 3.0: a clock time with AM/PM right after an Arabic word, without «الساعة» (موعدنا 3:30 PM), and a temperature in
# Latin letters (12°C): both were cut off as English (the C taken before the unit rule could see it)
_TIME_AMPM_AFTER_AR = re.compile(r"(?<=[\u0621-\u064A\u064B-\u0652]\s)(\d{1,2}:\d{2})\s*([AaPp])\.?\s?[Mm]\.?(?![A-Za-z])")
_TEMP_LATIN = re.compile(r"(\d)\s*\u00b0\s*([CF])(?![A-Za-z])")
# 3.0 (#30): an ISO time stamp, with its seconds and time zone, is taken whole before Latin islands are protected
_ISO_STAMP = re.compile(r"(?<![\d./-])(\d{4})-(\d{1,2})-(\d{1,2})T(\d{1,2}:\d{2})(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?(?![\dA-Za-z])")


def _arabic_attached(text):
    ampm = lambda m: m.group(1) + (" \u0635\u0628\u0627\u062d\u064b\u0627" if m.group(2) in "Aa" else " \u0645\u0633\u0627\u0621\u064b")
    text = _CLOCK_AMPM_AR.sub(ampm, _CLOCK_AMPM.sub(ampm, text))
    text = _TIME_AMPM_AFTER_AR.sub(ampm, text)
    text = _ISO_STAMP.sub(r"\3/\2/\1 الساعة \4", text)
    text = _TEMP_LATIN.sub(lambda m: m.group(1) + (" درجة مئوية" if m.group(2) == "C" else " درجة فهرنهايت"), text)
    return _AMOUNT_CODE.sub(lambda m: m.group(1) + " " + _CODES[m.group(2)], text)


def _mark_wasl(text):
    """2.23: hamzat al-wasl; for a Phonon main voice, a long vowel before it keeps its written letter (its model was
    trained on ordinary spelling and reads فِي ٱلْ as said), where Fasih's voices are given the spoken short vowel."""
    from .arabic import ar_prep
    return ar_prep.mark_wasl(text, shorten=not options.get("standard_spelling"))


def _step(fn, text):
    try:
        out = fn(text)
        return out if isinstance(out, str) and out.strip() else text
    except Exception:
        return text


# 2.2 (C-01): where the text of the last process() call came from, for the stages after it and for callers: the words
# the user's dictionary produced, the words the writer vowelled, and the Latin islands left to another voice
_provenance = threading.local()


def provenance():
    """{"user": [...], "authored": set(...), "islands": [...]} of the last process() call on this thread."""
    return getattr(_provenance, "rec", {"user": [], "authored": set(), "islands": []})


def process_spans(text, diacritize=True, is_cancelled=None):
    """2.2: process() with what it produced split by origin: [(kind, text)], kind "arabic" or "latin" (an island kept as
    written for another voice). process() itself stays str -> str for its callers."""
    out = process(text, diacritize, is_cancelled)
    islands = provenance()["islands"]
    if not islands:
        return [("arabic", out)] if _AR.search(out or "") else [("latin", out)]
    spans, pos = [], 0
    for isl in islands:
        i = out.find(isl, pos)
        if i < 0:
            continue
        if i > pos:
            spans.append(("arabic", out[pos:i]))
        spans.append(("latin", isl))
        pos = i + len(isl)
    if pos < len(out):
        spans.append(("arabic", out[pos:]))
    return spans


# 3.1: a number for the secondary voice, in what process() gives the driver (never in what other callers get)
NUM_ON, NUM_OFF = "\uf8fe", "\uf8ff"
NUMBER = "[$\u20ac\u00a3\u00a5]?[0-9\u0660-\u0669]+(?:[.,:/\u066b\u066c-][0-9\u0660-\u0669]+)*(?:[ ]?[%\u066a]|[$\u20ac\u00a3\u00a5\u00b0])?"
_SIGNED = re.compile("(?<![0-9\u0660-\u0669A-Za-z_\u00c0-\u024f.,:/\u066b\u066c-])[-\u2212]?" + NUMBER + "(?![0-9\u0660-\u0669])")
# what is said in full only beside its number (10:30 ص، 5 كم، 200 د.إ، 1446 هـ)
_UNIT = re.compile("(" + _SIGNED.pattern + ")(\\s*)((?:[\u0621-\u064a]\\.){1,3}[\u0621-\u064a]?|كغم|كجم|ملم|ملغ|هـ|م[²³]|[\u0621-\u064a]{1,2})(?![\u0621-\u0652])")
_CLOCK = re.compile("([0-9\u0660-\u0669]{1,2}:[0-9\u0660-\u0669]{2})\\s*([صم])(?![\u0621-\u0652])")
_FOLD_AR = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u066b\u066c\u066a\u2212", "0123456789.,%-")


def numbers_voice():
    """"auto", "primary" or "secondary": the setting of its own, else what «Secondary voice first» says of numbers"""
    v = options.get("numbers_voice", "auto")
    return "secondary" if v == "auto" and options.get("mixed_priority", "auto") == "secondary" else v


def _marked(num):
    if options.get("numbers_voice", "auto") == "auto" and re.search("[\u0660-\u0669]", num):
        return num          # 2.22: with «Secondary voice first», Arabic-Indic numbers stay with the Arabic voice
    return NUM_ON + num.translate(_FOLD_AR) + NUM_OFF


def _units_said(text):
    """The unit after a number in words, since the number itself will not be there for the Arabic number reader."""
    from .arabic import ar_textnorm

    def said(m):
        num, gap, unit = m.groups()
        words = ar_textnorm.normalize("%s %s" % (num, unit), options.get("textnorm")).split()
        alone = ar_textnorm.normalize(num, options.get("textnorm")).split()
        if not words or words == alone or any(len(w) == 1 or c.isdigit() for w in words for c in w):
            return m.group(0)
        k = 0
        while k < len(alone) and k < len(words) and words[k][:3] == alone[k][:3]:
            k += 1
        return num + " " + " ".join(words[k:] or words[-1:])
    text = _CLOCK.sub(lambda m: m.group(1) + (" صباحًا" if m.group(2) == "ص" else " مساءً"), text)
    return _UNIT.sub(said, text)


def process(text, diacritize=True, is_cancelled=None, mark_numbers=False):
    """is_cancelled, if given, is polled by the diacritizer between sentences. mark_numbers (the driver): numbers the
    secondary voice is to read stay digits, between NUM_ON and NUM_OFF."""
    mark_numbers = mark_numbers and numbers_voice() == "secondary"
    _provenance.rec = {"user": [], "authored": set(), "islands": []}
    if not text or not text.strip():
        return text
    from .pbt import dictionary_manager as dm
    from .pbt import pbt_textnorm as pt
    from .arabic import ar_prep
    char_request = not diacritize
    # icon-font characters (Private Use Area) would collide with the placeholders used below
    text = re.sub("[\ue000-\uf8ff]", "", text)
    if not text.strip():
        return text
    text = _fold_digits(text)
    if mark_numbers and re.fullmatch("[0-9\u0660-\u0669]", text.strip()) and NUM_ON in _marked(text.strip()):
        return _marked(text.strip())
    # 3.1: letters stored in their drawn forms (ﻣﺮﺣﺒﺎ، as some PDF files have them) are the ordinary letters, from the start:
    # a text of nothing else was not taken for Arabic, and was silent
    if _DRAWN.search(text):
        text = unicodedata.normalize("NFC", _DRAWN.sub(lambda m: unicodedata.normalize("NFKC", m.group(0)).replace("\u0640", "").strip(), text))
    # 2.2: a Latin letter followed by separate accents (e + ◌́, as some programs send é) is composed first, so the word is
    # not cut in two (l’école read "l'e" then "cole"); Arabic is left exactly as written
    text = re.sub("[A-Za-z][\u0300-\u036F]+", lambda m: unicodedata.normalize("NFC", m.group(0)), text)
    if _INVISIBLE.search(text) or _TATWEEL in text:
        new = _clean_invisible(text)
        if new != text and not new.strip():
            return new
        if new in _INV_NAMES.values():
            return _engine_safe(_step(_mark_wasl, new))
        text = new
    # 2.2: the user's entries first, then the default rules, each on the text as written: what an entry produced is not
    # rewritten by another entry or by a default rule (it still goes through the diacritizer and the rest)
    typed = text                              # 3.0: as the writer sent it, before any dictionary entry
    frozen = []
    _provenance.rec["user"] = frozen          # what the user's entries produced (filled by the call below)
    try:
        out = dm.apply_user_dictionary(text, frozen)
        if not char_request and len(out.strip()) > 1:
            out = _step(_uthmani, out)            # 3.1: before the default rules, which know ordinary spelling only
        users = len(frozen)
        ruled = dm.apply_default_rules(out, frozen)
        if ruled != out:
            from .arabic import quran_prep
            # 3.1: a word its writer vowelled in full stays so (ثُمَّ and ثَمَّ are not made ثُمّ)
            # the user's own entries stay placeholders meanwhile: no word of the text is put in their place
            held = [chr(0xF000 + i) for i in range(users)] + frozen[users:]
            out = dm.thaw(quran_prep.keep_written(out, dm.thaw(ruled, held)), frozen)
        else:
            out = dm.thaw(out, frozen)
    except Exception:
        out = text
    # single characters (cursor movement, spelling): name them
    if (char_request or len(out.strip()) == 1) and not re.fullmatch(r"\s*[A-Za-z0-9]\s*", out):
        # Arabic letters, harakat and symbols get spoken names; Latin letters stay for the English voice
        name = _step(pt.get_single_char_name, out) if out.strip() else out
        if name != out and out.strip() == "\u0627" and options.get("lone_alif_tanween"):
            # 2.1: Khaled holds the l of a lone أَلِف so long that it is heard as «اللف»; only «أَلِفٌ» comes out right
            return "\u0623\u064e\u0644\u0650\u0641\u064c"
        if name != out and len(name) > 2 and not re.search("[\u064b-\u0652]", name) and _AR.search(name):
            # 3.2: an emoji on its own: its name has no harakat of its own, and was read without any
            out, typed, diacritize = name, name, True
        elif name != out:
            # a name is said on its own, so in its pausal form (شَدَّة, not شَدَّةٌ)
            return _engine_safe(_step(_mark_wasl, _step(ar_prep.pausal_ending, _alif_fatha(name))))
    if options.get("read_emojis", True):
        out = _step(dm.replace_emojis, out)
    if not _AR.search(out):
        # numbers on their own (no Latin letters) are read as Arabic words
        # ("secondary voice first" leaves them to the secondary voice, as the setting says)
        if numbers_voice() == "secondary":
            if mark_numbers and not re.search(r"[^\W\d_]", out):
                return _SIGNED.sub(lambda m: _marked(m.group(0)), out)
            return out
        if re.search(r"[0-9\u0660-\u0669]", out) and not re.search(r"[A-Za-z]", out):
            try:
                from .arabic import ar_textnorm
                num = ar_textnorm.normalize(out, options.get("textnorm"))
            except Exception:
                num = out
            if not _AR.search(num):
                return out
            out = num  # continue: diacritize the number words like any Arabic text
            diacritize = True
        elif _OTHER_SCRIPT.search(out) and not re.search(r"[A-Za-z\u00C0-\u024F]", out):
            if char_request and len(out.strip()) == 1:
                # one such character, being spelled: its Unicode name, in English, for the secondary voice
                try:
                    return unicodedata.name(out.strip()).lower()
                except ValueError:
                    pass
            return _engine_safe(out).strip() or out
        else:
            return out  # pure Latin/other text: the English voice reads it
    if options.get("mixed_priority", "auto") == "auto":
        out = _arabic_attached(out)
    # before Latin words become placeholders: NVDA's symbol names ("b colon") must still be readable
    out = _step(lambda s: _name_letters_before_symbols(s, pt.get_single_char_name), out)
    mode = options.get("mixed_priority", "auto")
    if mark_numbers:
        out = _step(_units_said, out)
    out, keep = _protect(out, "auto" if mark_numbers and mode == "secondary" else mode, mark_numbers)
    _provenance.rec["islands"] = keep
    # 2.2: the Arabic engine's safety pass (digits to words, letters it cannot read) runs on the Arabic text before the
    # Latin islands are put back, not on them: "iPhone 15 Pro" stays one English island instead of "iPhone", Arabic
    # digit names, "Pro"
    try:
        return _unprotect(_engine_punct(_arabic_core(out, diacritize, pt, ar_prep, is_cancelled, typed)), keep)
    except Exception:
        return _unprotect(_engine_punct(out), keep)


# The engine only knows Latin ? and ; as sentence ends: with ؟ and ؛ a
# question got a comma's pause and no question intonation.
_PUNCT = str.maketrans({"\u061F": "?", "\u061B": ";", "\u2026": "..."})


# Inputs the engine cannot pronounce, which make it drop the WHOLE sentence, not just the word
# (found by trying every letter and mark pair): alef wasla straight after a letter that has no
# vowel (پٱلجبوب), tatweel next to some letters, and the rare letters U+063B-U+063F.
_RARE = str.maketrans({"\u063B": "\u0643", "\u063C": "\u0643", "\u063D": "\u064A",
                       "\u063E": "\u064A", "\u063F": "\u064A", "\u0640": None})
_BAD_WASL = re.compile("(?<=[\u0621-\u064A\u0671-\u06D3])\u0671")


# ژ and ڨ also fail after an alef and under a shadda: there, use the nearest letters the engine
# always reads (ژ -> ج, ڨ -> گ).
_BAD_ZH = re.compile("(?<=[\u0627\u0671])[\u0698\u06A8]|[\u0698\u06A8](?=\u0651)")


# A wasl alif is silent only when a word before it carries the voice on; at the start of speech or after a pause
# (punctuation, a line break, brackets, quotes) it is spoken with its vowel, so it gets back a plain alif there
# (the engine drops ٱ: "ٱللَّه أَكبر" alone was heard "llah").
_WASL_AFTER_PAUSE = re.compile("(^|[.!?\u061F:\u061B\u060C,;\n\"'\u00AB\u00BB()\\[\\]{}\u2013\u2014\u2026-])(\\s*)\u0671")


# 2.2: digits written in other forms (fullwidth ０, superscript ⁰, subscript ₀, mathematical 𝟎, circled ⓪) were not
# read as numbers and reached the engine as they were; the Arabic language has no rules for digits, and a 0 could
# freeze RHVoice (found by Abdulmajeed Almarzoqi in the Apple version). They become ordinary digits first, and any
# digit or number sign still left when the text goes to the engine is spoken as a word, never passed on.
_DIGIT_WORDS = ("صفر", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة")
_FRACTION_WORDS = {"½": "نصف", "¼": "ربع", "¾": "ثلاثة أرباع", "⅓": "ثلث", "⅔": "ثلثان", "⅛": "ثمن"}


def _fold_digits(text):
    if text.isascii():
        return text
    out = []
    for ch in text:
        if "\u2150" <= ch <= "\u218b" and ch not in _FRACTION_WORDS:
            out.append(unicodedata.normalize("NFKC", ch).replace("\u2044", "/"))   # Ⅻ -> XII, ⅕ -> 1/5
        elif ch in _FRACTION_WORDS and not (out and (out[-1].isdigit() or out[-1] == " ")) and not text.strip() != ch:
            out.append(_FRACTION_WORDS[ch])          # a fraction on its own (3½ is left to the number reader)
        elif ch.isdigit() and not ("0" <= ch <= "9" or "\u0660" <= ch <= "\u0669" or "\u06f0" <= ch <= "\u06f9"):
            d = unicodedata.digit(ch, None)
            # 2.2: a superscript number right after a word is a footnote mark: it stays a number of its own, set apart
            # (كتاب¹ read «كتاب واحد», not glued to the word), instead of becoming part of the word
            if d is not None and ch in "\u00b9\u00b2\u00b3\u2070\u2074\u2075\u2076\u2077\u2078\u2079" and out and (out[-1][-1:].isalpha() or out[-1][-1:] in ".,:;)»\"'"):
                out.append(" ")
            out.append(str(d) if d is not None else ch)
        else:
            out.append(ch)
    return "".join(out)


def _numbers_to_words(s):
    def word(m):
        ch = m.group(0)
        if ch in _FRACTION_WORDS:
            return " %s " % _FRACTION_WORDS[ch]
        d = unicodedata.digit(ch, None)
        return " %s " % _DIGIT_WORDS[d] if d is not None else " "
    return re.sub(r"[^\W_]", lambda m: word(m) if unicodedata.numeric(m.group(0), None) is not None else m.group(0), s) \
        if any(unicodedata.numeric(c, None) is not None for c in s) else s


# 2.2: letters of scripts no Fasih voice reads (Cyrillic, Greek, Hebrew, Chinese, Japanese, Korean, Hindi, Thai...) were
# dropped by the engine, or silenced the whole sentence; a short phrase now says that something was skipped there
_OTHER_SCRIPT = re.compile("[\u0370-\u03FF\u0400-\u052F\u0530-\u058F\u0590-\u05FF\u0900-\u0DFF\u0E00-\u0EFF"
                           "\u10A0-\u10FF\u1100-\u11FF\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]+"
                           "(?:[ \t\n\u0300-\u036F]*[\u0370-\u03FF\u0400-\u052F\u0530-\u058F\u0590-\u05FF\u0900-\u0DFF"
                           "\u0E00-\u0EFF\u10A0-\u10FF\u1100-\u11FF\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]+)*")
_OTHER_SAID = " \u0646\u064e\u0635\u0651\u064c \u0628\u0650\u0644\u064f\u063a\u064e\u0629\u064d \u0623\u064f\u062e\u0652\u0631\u064e\u0649 "   # نَصٌّ بِلُغَةٍ أُخْرَى


def other_script(text):
    """Runs of letters no voice reads, as the phrase نَصٌّ بِلُغَةٍ أُخْرَى."""
    return _OTHER_SCRIPT.sub(_OTHER_SAID, text) if text else text


def _engine_safe(s):
    if not s:
        return s
    s = other_script(s)
    s = _numbers_to_words(s)
    s = _WASL_AFTER_PAUSE.sub(lambda m: m.group(1) + m.group(2) + "\u0627", s)
    s = _BAD_WASL.sub("\u0627", s.translate(_RARE))
    return _BAD_ZH.sub(lambda m: "\u062C" if m.group(0) == "\u0698" else "\u06AF", s)


def _engine_punct(s):
    return _engine_safe(s).translate(_PUNCT) if s else s


# 2.23: also after a joined و، ف، ب or ل (وعبدالرحمن), which the lookbehind used to block
_ABD = re.compile("(?:(?<![\u0621-\u064a])|(?<=(?<![\u0621-\u064a])[\u0648\u0641\u0628\u0644]))(\u0639\u0628\u062f)(?=\u0627\u0644[\u0621-\u064a]{2})")


# A letter standing alone inside text, such as a braille abbreviation (ش.ق.ز) or an axis name
# (المحور ص), reached the engine as a bare letter and was heard as its sound ("sh"), not its name:
# only a speech piece that is a single character was named. Such letters are now named, and the dots
# of an abbreviation become spaces so its names are not read as sentences. The one-letter words و ف ب
# ك ل, often typed apart from the next word (و الله, ب 50 ريال), keep their sound when a word follows.
# Runs after ar_textnorm, which has already read list labels (أ) صواب), years (1445 هـ) and ق.م.
_AR_LETTER = "[\u0621-\u063a\u0641-\u064a\u066e-\u066f\u0671-\u06d3]"
_NOT_WORD_EDGE = "[\u0621-\u063a\u0640\u0641-\u064a\u066e-\u06d3\u064b-\u0652\u0670A-Za-z0-9]"
_LONE_ABBR = re.compile("(?<!%s)%s(?:\\.%s)+\\.?(?!%s)" % (_NOT_WORD_EDGE, _AR_LETTER, _AR_LETTER, _NOT_WORD_EDGE))
_LONE_LETTER = re.compile("(?<!%s)(%s)[\u064b-\u0652\u0670]*(?!%s)" % (_NOT_WORD_EDGE, _AR_LETTER, _NOT_WORD_EDGE))
_ONE_LETTER_WORDS = "\u0648\u0641\u0628\u0643\u0644"
# ...and when they are joined to what follows: a Latin word (وNVDA, a placeholder by now), an opening quotation mark or
# bracket (و«لا»)
_JOINED_TO_NEXT = re.compile("[\uE000-\uF8FF\u00ab\u201c\u2018(\\[{]")
# A lone alef with hamza above inside text is nearly always a label (as in a list or 'option A'), read as
# its abjad name; the spelling name, which also gives the hamza, stays for a character read on its own.
_LABEL_NAMES = {"\u0623": "\u0623\u064e\u0644\u0650\u0641"}
# One letter with its marks and nothing else (بَّ): a grapheme being inspected, kept as written (2.2, L-23)
_LONE_GRAPHEME = re.compile("\\s*[\u0621-\u064A][\u064B-\u0652\u0670]+\\s*")

# Words a screen reader speaks in place of punctuation: NVDA sends "b:" as "b colon" (in the language of
# its symbol names). A one-letter word followed by one of them stands alone and is named. Set by the
# driver from NVDA's symbol data; empty outside NVDA.
_LETTER_BEFORE_SYMBOL = None
_SYMBOL_NAME = None           # 3.1: one of those names, in Latin letters


def set_symbol_names(names):
    """Set the words that stand for punctuation (NVDA's symbol replacements); longest first, so
    "right paren" wins over "right"."""
    global _LETTER_BEFORE_SYMBOL, _SYMBOL_NAME
    words = sorted({n.strip() for n in names if n and n.strip()}, key=len, reverse=True)
    _LETTER_BEFORE_SYMBOL = (re.compile(
        "(?<!%s)([%s])[\u064b-\u0652\u0670]*(?=\\s+(?:%s)(?!\\w))"
        % (_NOT_WORD_EDGE, _ONE_LETTER_WORDS, "|".join(map(re.escape, words))), re.IGNORECASE)
        if words else None)
    latin = [w for w in words if re.match("[A-Za-z\u00c0-\u024f]", w)]
    _SYMBOL_NAME = re.compile("(?<!\\w)(?:%s)(?!\\w)" % "|".join(map(re.escape, latin))) if latin else None


def only_symbol_names(text):
    """The text is names of symbols and nothing else"""
    return _SYMBOL_NAME is not None and bool(_SYMBOL_NAME.search(text)) and not re.search(r"\w", _SYMBOL_NAME.sub(" ", text))


def _letter_name(letter, name_of):
    name = _LABEL_NAMES.get(letter) or name_of(letter)
    return name if name and name != letter else letter


def _name_letters_before_symbols(text, name_of):
    """Name a one-letter word followed by a symbol name. Runs before Latin words become placeholders,
    while the symbol name can still be read."""
    if _LETTER_BEFORE_SYMBOL is None:
        return text
    return _LETTER_BEFORE_SYMBOL.sub(lambda m: _letter_name(m.group(1), name_of), text)


def _name_lone_letters(text, name_of):
    """Replace Arabic letters standing alone with their names; name_of(letter) gives the name."""
    def abbr(m):
        return " ".join(_letter_name(ch, name_of) for ch in m.group(0) if ch != ".")

    def lone(m):
        letter = m.group(1)
        if letter in _ONE_LETTER_WORDS:
            after, before = text[m.end():], text[m.start() - 1:m.start()]
            # a straight quotation mark opens after the letter (و"لا") unless one opened before it ("ب")
            if (re.match(r"\s+\S", after) or _JOINED_TO_NEXT.match(after)
                    or letter == "\u0648" and after[:1] == "/"            # و/أو
                    or after[:1] in ('"', "'") and before != after[:1]):
                return m.group(0)
        return _letter_name(letter, name_of)

    text = _LONE_ABBR.sub(abbr, text)
    return _LONE_LETTER.sub(lone, text)


# ---------------------------------------------------------------- fixed words (2.1)
# Names, places, brands and dialect words the diacritizers misread (they learnt Modern Standard Arabic), with their
# vowels fixed in arabic/ar_fixed.tsv. A name keeps the diacritizer's case ending; a line marked = is used as written.
_FIXED = None
_WORD_RE = re.compile("[\u0621-\u064A\u0671][\u0621-\u0652\u0670\u0671]*")


def _fixed_table():
    global _FIXED
    if _FIXED is None:
        _FIXED = {}
        try:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arabic", "ar_fixed.tsv")
            for line in open(path, encoding="utf-8"):
                if line.startswith("#") or "\t" not in line:
                    continue
                parts = line.rstrip("\n").split("\t")
                _FIXED[parts[0]] = (parts[1], len(parts) > 2 and parts[2] == "=")
        except Exception:
            _log_error("Fasih: fixed words not loaded")
    return _FIXED


def _authored(text):
    """The words the writer vowelled (bare form): 2.2, a fixed-word entry never replaces vowels the writer typed (عُمَان
    stayed عُمَان, not عَمَّان; حَسُنَ, أَسْلِمْ likewise)."""
    out = set()
    for m in _WORD_RE.finditer(text):
        w = m.group(0)
        if re.search("[\u064B-\u0651]", w):
            out.add(_MARKS_RE.sub("", w).replace("\u0671", "\u0627").replace("\u0670", ""))
    return out


def _fixed_words(text, authored=()):
    table = _fixed_table()
    if not table:
        return text

    def repl(m):
        tok = m.group(0)
        bare = _MARKS_RE.sub("", tok).replace("\u0671", "\u0627").replace("\u0670", "")
        if bare in authored:
            return tok
        for cut in (0, 1, 2):
            pre, core = bare[:cut], bare[cut:]
            if cut and (any(c not in "\u0648\u0641\u0628\u0644\u0643" for c in pre) or len(core) < 3):
                break
            hit = table.get(core)
            if not hit:
                continue
            vowelled, exact = hit
            if cut and exact and pre != "\u0648":
                continue         # an exact entry (= in ar_fixed.tsv) never stands for part of a longer word
            # the prefix letters with the diacritizer's own marks
            i, seen = 0, 0
            while seen < cut and i < len(tok):
                if not _MARKS_RE.match(tok[i]):
                    seen += 1
                i += 1
            while i < len(tok) and _MARKS_RE.match(tok[i]):
                i += 1
            head = tok[:i]
            if exact:
                return head + vowelled
            ending = re.search("[\u064B-\u0652]*$", tok).group(0)
            return head + re.sub("[\u064B-\u0652]+$", "", vowelled) + ending
        return tok
    return _WORD_RE.sub(repl, text)


# ---------------------------------------------------------------- pauses in long sentences (2.1)
# A long stretch without punctuation was read in one breath. A short pause is put where a reader takes one:
# before a word that opens a clause (لكن، حيث، لأن، عندما، ثم...; not before الذي, which binds to its noun), or a clause opened by و (وقال، وفي، وكان...),
# once the stretch is long, and never in the last two words.
_BREAK_WORDS = set("لكن لكنّ ولكن ولكنّ لكنه لكنها لكنهم ولكنه ولكنها بل ثم حيث لأن لان لأنه لأنها كما حتى إذ إذا "
                   "عندما بينما حينما أما إلا كي لكي مما بعدما كلما وذلك فإن وإن وإذا ولكن وبينما وحيث وعندما إنما وهو وهي وهم "
                   "فهو فهي فهم وقد فقد ولذلك لذلك لذا ولذا وأما".split())
_WAW_CLAUSE = set("قال كان كانت أكد أضاف أشار أوضح يقول تقول يعتبر تعتبر في من على إن أن قد لم لا ما يمكن تم سيتم بعد قبل خلال "
                  "منذ هذا هذه ذلك تلك يجب".split())
_BREAK_EVERY = 8


_PAUSES = None


def _pause_model():
    """2.1: a small learned model of where a writer puts a comma or a full stop (logistic regression on the words
    around each gap, trained with tools/train_pauses.py on asas-ai/arabic_punctuation, CC BY 4.0, and the
    punctuated Arabic MSA 25K transcripts). At its threshold, 87% of the pauses it adds fall where the text's own
    punctuation was, against 62% for the hand rules, and it finds twice as many."""
    global _PAUSES
    if _PAUSES is None:
        try:
            import json
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arabic", "ar_pauses.json")
            with open(path, encoding="utf-8") as f:
                m = json.load(f)
            _PAUSES = (m["bias"], m["w"])
        except Exception:
            _PAUSES = False
    return _PAUSES


def _pause_norm(w):
    w = re.sub("[\u064b-\u0652\u0670\u0640]", "", w)
    w = re.sub("[\u0625\u0623\u0622\u0671]", "\u0627", w)
    return re.sub(r"[^\u0621-\u064a0-9]", "", w)


_PAUSE_THRESHOLD, _PAUSE_MIN_WORDS, _MAX_RUN = 0.7, 3, 14


def _phrase_breaks(text):
    model = _pause_model()
    tokens = re.split(r"(\s+)", text)
    idx = [k for k, t in enumerate(tokens) if t.strip()]
    if not model:
        return _phrase_breaks_rules(text)
    import math
    bias, W = model
    words = [_pause_norm(tokens[k]) or "_" for k in idx]
    since = 0
    zs = {}
    for i in range(len(idx) - 1):
        tok = tokens[idx[i]]
        if re.search(r"[\u060c,.;:!?\u061f\u061b]$", tok):
            since = 0
            continue
        w, n = words[i], words[i + 1]
        p = words[i - 1] if i > 0 else "<s>"
        n2 = words[i + 2] if i + 2 < len(words) else "</s>"
        feats = ("w=" + w, "n=" + n, "p=" + p, "wn=" + w + "|" + n, "ws=" + w[-2:], "np=" + n[:2], "np1=" + n[:1],
                 "n2p=" + n2[:2], "s=%d" % min(since, 15), "r=%d" % min(len(words) - 1 - i, 6), "nlen=%d" % min(len(n), 8))
        z = bias + sum(W.get(f, 0.0) for f in feats)
        zs[i] = z
        if z > math.log(_PAUSE_THRESHOLD / (1 - _PAUSE_THRESHOLD)) and since >= _PAUSE_MIN_WORDS and len(words) - 1 - i >= 2:
            tokens[idx[i]] = tok + "\u060c"
            since = 0
        else:
            since += 1
    # 2.1: a stretch still longer than _MAX_RUN words (a list of nouns joined by و, where a writer puts no comma) got
    # no breath at all and its end was rushed: a pause goes at the gap the model finds likeliest, not in its first or
    # last three words, until no stretch is that long
    def run_ends(i):
        return re.search(r"[\u060c,.;:!?\u061f\u061b]$", tokens[idx[i]]) is not None
    changed = options.get("long_run_breaks", False)    # only for the bilingual voices (set by the driver)
    while changed:
        changed = False
        start = 0
        for end in range(len(idx)):
            if end == len(idx) - 1 or run_ends(end):
                if end - start + 1 > _MAX_RUN:
                    cands = [i for i in range(start + 3, end - 2) if i in zs]
                    if cands:
                        best = max(cands, key=lambda i: zs[i])
                        tokens[idx[best]] += "\u060c"
                        changed = True
                        break
                start = end + 1
    return "".join(tokens)


def _phrase_breaks_rules(text):
    tokens = re.split(r"(\s+)", text)
    since, words_left = 0, sum(1 for t in tokens if t.strip())
    out = []
    for t in tokens:
        if not t.strip():
            out.append(t); continue
        bare = _MARKS_RE.sub("", t).replace("\u0671", "\u0627")
        words_left -= 1
        opens = bare in _BREAK_WORDS or (bare[:1] == "\u0648" and bare[1:] in _WAW_CLAUSE)
        if opens and since >= _BREAK_EVERY and words_left >= 2 and out:
            k = len(out) - 1
            while k >= 0 and not out[k].strip():
                k -= 1
            if k >= 0 and not re.search(r"[\u060c,.;:!?\u061f\u061b\-]$", out[k]):
                out[k] = out[k] + "\u060c"
                since = 0
        since = 0 if re.search(r"[\u060c,.;:!?\u061f\u061b]$", t) else since + 1
        out.append(t)
    return "".join(out)


# ---------------------------------------------------------------- Qur'an (Uthmani script)
# 2.1: the Mushaf's own marks, which the voices do not know, are turned into ordinary spelling:
# the dagger alif is a long a (ذَٰلِكَ, مَٰلِكِ: maaliki, not maliki), the small waw and ya after a pronoun are long
# vowels (إِنَّهُۥ, بِهِۦ), the Mushaf's sukun, tanween and madda forms become the usual marks, a letter marked as never
# pronounced is left out (أُو۟لَٰٓئِكَ), and the pause signs are pauses where stopping is required or preferred.
# 3.1: the reading itself is in quran_prep.
# 3.1.3: the long a that is said and not written. The language's own rules know it in هذا، ذلك، هكذا and after و ف ب ل ك, but
# not after the hamza of a question (أهذا كتابك؟ أذلك صحيح؟), nor in ههنا and in رحمن without its article: there it is written
# out for the voice. Said on vowelled words, the writer's or the diacritizer's.
_Q = "((?<![\u0621-\u0652\u0670\u0671])[وف]?َ?أَ(?:[وفك]َ|[بل]ِ)*)"
_HIDDEN_A = ((re.compile(_Q + "هَ(?=ذ|ؤُلَ|كَذَ)"), "\\1هَا"), (re.compile(_Q + "ذَ(?=لِك)"), "\\1ذَا"),
             (re.compile("(?<![\u0621-\u064A\u0671])((?:[وفك]َ|[بل]ِ)*)هَ(?=هُنَا)"), "\\1هَا"),
             (re.compile("(?<![\u0621-\u064A\u0671])((?:[وفك]َ|[بل]ِ|أَ)*)هَ(?=أَنَ?ذَا)"), "\\1هَا"),
             (re.compile("(?<![\u0621-\u064A\u0671])((?:[وفك]َ|[بل]ِ)*رَحْمَ)(?=ن[\u064B-\u0650\u0652]*(?![\u0621-\u0652]))"), "\\1ا"))


def _hidden_a(text):
    for rule, said in _HIDDEN_A:
        text = rule.sub(said, text)
    return text


def _uthmani(text):
    from .arabic import quran_prep
    proofing = options.get("proofing", False)
    if proofing and quran_prep.SIGNS.search(text):
        # 2.2, proofreading: every pause sign of the mushaf (صلى قلى ج م لا ∴) is a pause, and an end-of-verse sign
        # with its number is read as the number, set apart
        text = re.sub("\u06DD\\s*([0-9\u0660-\u0669\u06F0-\u06F9]+)", lambda m: "\u060c " + m.group(1) + "\u060c", text)
        text = re.sub("[\u06D6\u06D9\u06DB\u06DC]", "\u060c", text)
    return quran_prep.to_plain(
        text, waqf=options.get("pausal_ending", True) and not options.get("full_case", False) and not proofing,
        assimilate=not proofing and not options.get("standard_spelling"))


def _arabic_core(out, diacritize, pt, ar_prep, is_cancelled=None, typed=None):
    out = _step(_uthmani, out)
    out = _step(pt.normalize_presentation_forms, out)
    out = _ABD.sub("\\1 ", out)        # names written joined: عبدالله -> عبد الله
    try:
        from .arabic import ar_textnorm
        out = _step(lambda t: ar_textnorm.normalize(t, options.get("textnorm")), out)
    except Exception:
        pass
    if not _LONE_GRAPHEME.fullmatch(out):     # a grapheme being inspected (بَّ) is not named: kept as written below
        out = _step(lambda s: _name_lone_letters(s, pt.get_single_char_name), out)
    if pt.is_pre_diacritized_spelling(out):
        return _step(_mark_wasl, _step(_hidden_a, _alif_marks(_alif_fatha(out))))
    out = _step(_tanween_pre, out)
    authored = _authored(out)
    try:
        _provenance.rec["authored"] = authored
    except AttributeError:
        pass
    # 2.1: a fully vowelled text (the Qur'an, poetry, hadith, school books) keeps the case endings its author wrote
    # 3.0: judged on the text as the writer sent it. A dictionary phrase is fully vowelled (السلام عليكم ورحمة الله
    # وبركاته, بسم الله الرحمن الرحيم): judged after it, a sentence holding a greeting counted as vowelled, and lost the
    # fixed words, the phrase breaks and the light case endings (يا خالد left unfixed, السلامُ kept its -u)
    # 3.1: counted in ordinary spelling: the King Fahd Complex's text has its own sukun and tanween characters
    typed = out if typed is None else _uthmani(typed)
    letters = len(re.findall("[\u0621-\u064A]", typed))
    vowelled = letters > 3 and len(_MARKS_RE.findall(typed)) >= 0.6 * letters
    # 2.23: a Phonon voice that reads with its own diacritics: no diacritizer, and none of the words it would vowel
    own = bool(options.get("skip_diacritizer"))
    if diacritize and not own and _boot():
        try:
            from .arabic import ar_tashkeel
            from .arabic import quran_prep
            # 3.1: a word its writer vowelled in full is read as written: the diacritizer is only for the others (it made
            # ٱلَّذِينَ into ٱلَّذِّينَ, مُبِينٌ into مُبِيَّنٌ)
            bare, had = _strip_lone_tanween(out)
            with _lock:
                d = ar_tashkeel.diacritize_strict(bare, backend=ar_tashkeel.get_backend(), is_cancelled=is_cancelled)
            if d and d.strip():
                out = quran_prep.keep_written(out, _restore_tanween(d, had))
        except Exception:
            pass
        out = _step(pt.dedupe_tanween, out)
        out = _step(pt.fix_bare_hamza_vowel, out)
        out = _step(pt.swap_tanween_fatha_alif, out)
    out = _step(_tanween_post, out)
    proofing = options.get("proofing", False)     # 2.2: the writer's harakat exactly as written
    if diacritize and not vowelled and not proofing:
        if not own:
            out = _step(lambda t: _fixed_words(t, authored), out)
        out = _step(_phrase_breaks, out)
    if not options.get("full_case", False) and not vowelled and not proofing:
        out = _step(ar_prep.light_case, out)     # everyday reading: no case endings mid-phrase
    # 2.2 (L-23): one letter with its marks, said on its own (a grapheme the user is inspecting, بَّ), keeps the marks
    # the writer gave it; the pause would take its vowel away
    lone = _LONE_GRAPHEME.fullmatch(out) is not None
    if options.get("pausal_ending", True) and not options.get("full_case", False) and not proofing and not lone:
        # our own waqf (PBT's dropped teh marbuta). 2.2: not with Full case endings, which is chosen to hear every final
        # vowel, the last word's included
        out = _step(ar_prep.pausal_ending, out)
        out = _step(_tanween_post, out)
    out = _step(_hidden_a, out)
    return _step(_mark_wasl, out)


# ---------------------------------------------------------------- Latin text without a secondary voice
# Only used when no non-Arabic RHVoice voice is installed at all: the Arabic voice then reads Latin
# text in a rough Arabic transliteration (fully vowelled, so it is spoken, not left silent or garbled).
_FATHA, _KASRA, _DAMMA, _SUKUN = "َ", "ِ", "ُ", "ْ"
_LAT_DI = {"sh": "ش", "ch": "تش", "th": "ث", "ph": "ف", "gh": "غ", "kh": "خ", "ck": "ك", "qu": "كو", "wh": "و"}
_LAT_C = {"b": "ب", "c": "ك", "d": "د", "f": "ف", "g": "گ", "h": "ه", "j": "ج", "k": "ك", "l": "ل", "m": "م",
          "n": "ن", "p": "پ", "q": "ك", "r": "ر", "s": "س", "t": "ت", "v": "ڤ", "w": "و", "x": "كْس", "z": "ز"}
# vowel letter -> (harakah on the consonant before, long-vowel letter or "")
_LAT_V = {"a": (_FATHA, "ا"), "e": (_KASRA, "ي"), "i": (_KASRA, "ي"), "o": (_DAMMA, "و"), "u": (_DAMMA, "و"),
          "y": (_KASRA, "ي"), "à": (_FATHA, "ا"), "é": (_KASRA, "ي"), "è": (_KASRA, "ي"), "ê": (_KASRA, "ي")}
_LAT_START = {_FATHA: "أَ", _KASRA: "إِ", _DAMMA: "أُ"}
LATIN_NAMES = {"a": "إِيه", "b": "بِي", "c": "سِي", "d": "دِي", "e": "إِي", "f": "إِف", "g": "جِي", "h": "إِتْش",
               "i": "آي", "j": "جِيه", "k": "كِيه", "l": "إِل", "m": "إِم", "n": "إِن", "o": "أُو", "p": "پِي",
               "q": "كْيُو", "r": "آر", "s": "إِس", "t": "تِي", "u": "يُو", "v": "ڤِي", "w": "دَبْلْيُو", "x": "إِكْس",
               "y": "وَاي", "z": "زِد"}


def _latin_word(w):
    if w.isupper() and 1 < len(w) <= 5:      # an acronym (NVDA, OK, PDF): letter by letter
        return " ".join(LATIN_NAMES.get(c, "") for c in w.lower())
    w = re.sub(r"(.)\1+", r"\1", w.lower())
    if len(w) > 3 and w.endswith("e") and w[-2] not in "aeiouy":
        w = w[:-1]                            # silent final e (file, make)
    if len(w) == 1 and w in LATIN_NAMES:
        return LATIN_NAMES[w]
    out, i = [], 0
    while i < len(w):
        two = w[i:i + 2]
        if two in _LAT_DI:
            cons, i = _LAT_DI[two], i + 2
        elif w[i] in _LAT_C:
            cons, i = _LAT_C[w[i]], i + 1
            if cons == "ك" and w[i - 1] == "c" and i < len(w) and w[i] in "eiy":
                cons = "س"
        elif w[i] in _LAT_V:
            h, long_ = _LAT_V[w[i]]; i += 1
            while i < len(w) and w[i] in _LAT_V:
                i += 1                        # a vowel group is one vowel
            out.append(_LAT_START[h] + (long_ if long_ != "ا" else "ا") if not out else long_)
            continue
        else:
            i += 1; continue
        # the consonant takes the vowel that follows it, or a sukun
        if i < len(w) and w[i] in _LAT_V:
            h, long_ = _LAT_V[w[i]]; i += 1
            while i < len(w) and w[i] in _LAT_V:
                i += 1
            last = i >= len(w)
            out.append(cons + h + (long_ if (last or len(w) <= 3) else ""))
        else:
            out.append(cons + _SUKUN)
    return "".join(out)


def latin_to_arabic(text):
    return re.sub(r"[A-Za-zÀ-ÿ]+", lambda m: _latin_word(m.group(0)), text)


# 2.22: what is said once about the diacritizer, fully vowelled (the voice reads it as it is)
_NOTICES = {"rawi": "تَعَذَّرَ تَشْغِيلُ رَاوِي، فَيُشَكِّلُ بَرْق.",
            "barq": "تَعَذَّرَ تَحْمِيلُ بَرْق، فَيُشَكِّلُ رَاوِي."}


def take_notice():
    """The line to say once about the diacritizer, or None."""
    try:
        from .arabic import ar_tashkeel
        what = ar_tashkeel.take_notice() if ar_tashkeel._notices else None
    except Exception:
        return None
    return _NOTICES.get(what)


def set_diacritizer(name):
    """Switch the diacritizer; falls back to Rawi if the other one cannot load. 2.2: the loading is done on a thread of
    its own (the setting is changed on NVDA's main thread, which loading a model used to block); the previous
    diacritizer keeps working until the new one is ready."""
    threading.Thread(target=_set_diacritizer_now, args=(name,), name="FasihDiacritizer", daemon=True).start()


def _set_diacritizer_now(name):
    options["diacritizer"] = name
    if _ready:
        try:
            from .arabic import ar_tashkeel
            if name != "rawi" and not ar_tashkeel._get(name):
                raise RuntimeError(name)
            ar_tashkeel.set_backend(name)
        except Exception:
            _log_error("Fasih: diacritizer %s unavailable, using Rawi" % name)
            options["diacritizer"] = "rawi"
            try:
                ar_tashkeel.note("barq")    # 2.22: said once, so the change of diacritizer is not silent
            except Exception:
                pass
            try:
                ar_tashkeel.set_backend("rawi")
            except Exception:
                pass
