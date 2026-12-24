# -*- coding: utf-8 -*-
"""Optional neural voices (2.2): MixerTTS / FastPitch acoustic models with a Vocos vocoder, by nipponjo
(github.com/nipponjo/tts_arabic, huggingface.co/nipponjo/tts-arabic-onnx).

Fasih ships none of it. Fasih menu > Neural voices downloads, into the user's NVDA settings folder:
  runtime   onnxruntime (Microsoft) and the Arabic text front end (tts_arabic's text module)
  models    an acoustic model (text -> mel)
  vocoders  a vocoder (mel -> sound)
Neural voices are listed only when the runtime, at least one model and at least one vocoder are installed.

Everything runs in neural_host (a separate process), never inside NVDA. A neural voice is a voice id that starts
with "neural:"; only those ids reach this module, so a compact or premium RHVoice voice can never go through a
vocoder. Their Latin text goes to Fasih's English (secondary) voice like any Arabic voice's.

Riad Assoum (رياض أَسُّوم), with PlanetBlindTech."""

import json
import os
import struct
import subprocess
import sys
import threading
import time
import importlib.util

PREFIX = "neural:"
DEFAULT_GAIN_DB = -7.0         # a model without measured gains
# measured: the English models (LJ Speech) at pace 1 take 1.14x as long as Fasih's English voice (Bdl)
KNOWN_PACE = {"en-mixer128": 1.14, "en-mixer80": 1.15, "en-mixer384": 1.15}
# measured gains of the catalogue's models, for a folder installed before its manifest carried them
KNOWN_GAINS = {"en-mixer128": [-1.1], "en-mixer80": [-0.6], "en-mixer384": [-0.1], "mixer128": [-11.7, -6.7, -6.5, -8.2], "mixer80": [-11.7, -6.9, -6.3, -8.0], "fastpitch": [-11.8, -7.1, -6.7, -7.7]}
MANIFEST = "neural.json"


def folder(config_path=None):
    if config_path is None:
        try:
            import globalVars
            config_path = globalVars.appArgs.configPath
        except Exception:
            config_path = os.path.expanduser("~")
    return os.path.join(config_path, "Fasih-config", "neural")


OUT_RATE = 24000            # Fasih's own voices' rate (and Phonon's)
SETTINGS = "settings.json"
# 3.0: Neural voices > Settings. denoise: the vocoder's noise reduction, 0..100 (10 = 0.025, what 2.2 always used);
# max_pace: in tenths, how much faster the model itself may speak before the rest is time-scaled by WSOLA.
# wait: each piece is heard only once all of it is made (the driver then gives clauses): it can never stop inside one
DEFAULT_SETTINGS = {"denoise": 10, "max_pace": 15, "wait": True}
DENOISE_FULL = 0.25         # the vocoder's strength at 100: past it Vocos eats into the voice itself
DENOISE_DB = 14.3           # measured on Khaled and Mixer: each 1.0 of strength takes about this much loudness away
_settings_cache = {}


def settings(base):
    path = os.path.join(base, SETTINGS)
    try:
        mt = os.path.getmtime(path)
    except OSError:
        mt = None
    c = _settings_cache.get(path)
    if c and c[0] == mt:
        return c[1]
    s = dict(DEFAULT_SETTINGS)
    if mt is not None:
        try:
            with open(path, encoding="utf-8") as f:
                for k, v in json.load(f).items():
                    if k in DEFAULT_SETTINGS and type(v) is type(DEFAULT_SETTINGS[k]):
                        s[k] = v
        except (OSError, ValueError, AttributeError):
            pass
    s["denoise"] = max(0, min(100, s["denoise"]))
    s["max_pace"] = max(10, min(20, s["max_pace"]))
    _settings_cache[path] = (mt, s)
    return s


def save_settings(base, s):
    os.makedirs(base, exist_ok=True)
    clean = {k: s.get(k, v) for k, v in DEFAULT_SETTINGS.items()}
    tmp = os.path.join(base, SETTINGS + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(clean, f, indent=1)
    os.replace(tmp, os.path.join(base, SETTINGS))
    _settings_cache.pop(os.path.join(base, SETTINGS), None)


def denoise_strength(level):
    """The setting (0..100) -> (the vocoder's denoise strength, the gain that keeps the loudness where it was)."""
    d = DENOISE_FULL * max(0.0, min(100.0, float(level))) / 100.0
    return d, 10.0 ** (DENOISE_DB * (d - 0.025) / 20.0)


def read_manifest(base):
    """What is installed: {"runtime": {...}, "models": {key: {...}}, "vocoders": {key: {...}}} (written by the
    downloader; each entry names its files inside base)."""
    try:
        with open(os.path.join(base, MANIFEST), encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        m = {}
    for k in ("models", "vocoders"):
        m.setdefault(k, {})
    m.setdefault("runtime", {})
    return m


def write_manifest(base, m):
    os.makedirs(base, exist_ok=True)
    tmp = os.path.join(base, MANIFEST + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(base, MANIFEST))


def _present(base, entry):
    return bool(entry) and all(os.path.isfile(os.path.join(base, f)) for f in entry.get("files", []))


def runtime_library(base, m=None):
    m = m or read_manifest(base)
    rt = m.get("runtime") or {}
    if not _present(base, rt):
        return None
    return os.path.join(base, rt.get("library", "onnxruntime.dll" if os.name == "nt" else "libonnxruntime.so"))


def _pe_info(path):
    """(exported function names, imported DLL names) of a 64-bit Windows DLL, read from the file: the DLL is not
    loaded. None when it is not one."""
    try:
        with open(path, "rb") as f:
            d = f.read()
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[pe:pe + 4] != b"PE\0\0" or struct.unpack_from("<H", d, pe + 4)[0] != 0x8664:
            return None
        nsec = struct.unpack_from("<H", d, pe + 6)[0]
        opt = pe + 24
        if struct.unpack_from("<H", d, opt)[0] != 0x20B:          # PE32+
            return None
        secs = [struct.unpack_from("<IIII", d, opt + struct.unpack_from("<H", d, pe + 20)[0] + 40 * i + 8) for i in range(nsec)]

        def off(r):
            for vsize, vaddr, rsize, raw in secs:
                if vaddr <= r < vaddr + max(vsize, rsize):
                    return r - vaddr + raw
            raise ValueError("rva")

        def name(a):
            return d[a:d.index(b"\0", a)]
        exports, imports = set(), []
        rva = struct.unpack_from("<I", d, opt + 112)[0]            # export directory
        if rva:
            e = off(rva)
            n, names = struct.unpack_from("<I", d, e + 24)[0], off(struct.unpack_from("<I", d, e + 32)[0])
            exports = {name(off(struct.unpack_from("<I", d, names + 4 * i)[0])) for i in range(n)}
        rva = struct.unpack_from("<I", d, opt + 120)[0]            # import directory
        if rva:
            e = off(rva)
            while True:
                desc = struct.unpack_from("<IIIII", d, e)
                if not any(desc):
                    break
                imports.append(name(off(desc[3])).decode("ascii", "replace"))
                e += 20
        return exports, imports
    except (OSError, ValueError, struct.error, IndexError):
        return None


def _pe_exports(path, want):
    """True when the 64-bit Windows DLL at path exports the function named want (bytes)."""
    info = _pe_info(path)
    return bool(info) and want in info[0]


def _pe_loadable(info, here, also=None):
    """True when every DLL that a DLL (info from _pe_info, in folder here) needs is next to it, comes with Windows, or
    is in folder also (the neural voices' own folder, whose C++ runtime the host has already loaded by then)."""
    if not info:
        return False
    system = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    for dll in info[1]:
        if dll.lower().startswith(("api-ms-win-", "ext-ms-win-")):
            continue
        if not any(os.path.isfile(os.path.join(d, dll)) for d in (here, system, also) if d):
            return False
    return True


_nvda_espeak = {}


def nvda_espeak(base=None):
    """NVDA's own eSpeak NG (synthDrivers\\espeak.dll with its espeak-ng-data, English dictionary included), when it can
    turn text into IPA for the English neural voices: (library, folder holding espeak-ng-data), or None. With it, the
    English voices need no eSpeak NG download (2.2). base: the neural voices' folder."""
    if "found" not in _nvda_espeak:
        found = None
        try:
            import globalVars
            folder = os.path.join(globalVars.appDir, "synthDrivers")
            lib = os.path.join(folder, "espeak.dll")
            data = os.path.join(folder, "espeak-ng-data")
            if os.name == "nt" and all(os.path.isfile(p) for p in (lib, os.path.join(data, "phontab"), os.path.join(data, "en_dict"))):
                info = _pe_info(lib)
                if info and b"espeak_TextToPhonemes" in info[0] and b"espeak_Initialize" in info[0] and b"espeak_SetVoiceByName" in info[0]:
                    found = (lib, folder, info)
        except Exception:
            found = None
        _nvda_espeak["found"] = found
    f = _nvda_espeak["found"]
    if not f or _nvda_espeak.get("broken") or not _pe_loadable(f[2], f[1], base):
        return None
    return f[0], f[1]


def espeak_ready(base, m=None):
    """eSpeak NG, which turns English (and any other non-Arabic) text into IPA for those models, is downloaded, or
    NVDA's own can be used."""
    m = m or read_manifest(base)
    return _present(base, m.get("espeak") or {}) or nvda_espeak(base) is not None


def ready(base):
    """(manifest, installed models, installed vocoders), or None when neural voices cannot be offered yet. A model of
    a language other than Arabic counts only once eSpeak NG is there too."""
    m = read_manifest(base)
    if not runtime_library(base, m) or not os.path.isdir(os.path.join(base, "text")):
        return None
    esp = espeak_ready(base, m)
    models = {k: v for k, v in m["models"].items() if _present(base, v) and (v.get("lang", "ar") == "ar" or esp)}
    vocoders = {k: v for k, v in m["vocoders"].items() if _present(base, v)}
    if not models or not vocoders:
        return None
    return m, models, vocoders


def voices(base):
    """[(id, label, language)]: one voice per speaker of each installed model, e.g. ("neural:mixer128:0", "Mixer 1",
    "ar"). Arabic ones are main voices; the others (English) serve as secondary voices."""
    r = ready(base)
    if not r:
        return []
    _m, models, _v = r
    out = []
    for key, e in sorted(models.items(), key=lambda kv: kv[1].get("order", 50)):
        names = e.get("speakers") or ["%d" % (i + 1) for i in range(int(e.get("speaker_count", 1)))]
        for i, n in enumerate(names):
            out.append(("%s%s:%d" % (PREFIX, key, i), "%s %s" % (e.get("short", key), n), e.get("lang", "ar")))
    return out


def is_neural(voice):
    return isinstance(voice, str) and voice.startswith(PREFIX)


def parse(voice):
    """"neural:mixer128:2" -> ("mixer128", 2)"""
    try:
        _p, model, spk = voice.split(":", 2)
        return model, int(spk)
    except ValueError:
        return voice[len(PREFIX):], 0


# --- text front end (downloaded with the runtime; loaded from the neural folder as its own package) ---
_front = {}


# 2.23: the text module is Python that runs inside NVDA, so before it is loaded every .py file in its folder must be
# one of the three published files, byte for byte (the same SHA-256 the download checked); anything else is refused
TEXT_SHA256 = {
    "__init__.py": "d114c0f0b6040cfae056794e6adc801e01cdabf07c9459c7852ec616c36bf272",
    "phonetise_buckwalter.py": "f837d8303e4b76f3936b9dcdf2b354c48187a5d16b3033a14663cbb85d4b6182",
    "symbols.py": "25c1a7d8c34844e3693be03c832184f5c922d262e5bd1faeb5b3edef9ff7648d",
}


def _check_text_files(path):
    import hashlib
    names = [n for n in os.listdir(path) if n.lower().endswith((".py", ".pyc", ".pyd", ".pyw"))]
    for n in names:
        want = TEXT_SHA256.get(n)
        if want is None:
            raise RuntimeError("unexpected file in the neural text module: %s" % n)
        with open(os.path.join(path, n), "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != want:
                raise RuntimeError("the neural text module was changed after it was downloaded: %s" % n)
    if "__init__.py" not in names:
        raise RuntimeError("the neural text module is missing")


def front_end(base):
    """tts_arabic's text module, imported from base/text without touching sys.path for anything else."""
    path = os.path.join(base, "text")
    mod = _front.get(path)
    if mod is None:
        _check_text_files(path)
        name = "fasih_neural_text"
        spec = importlib.util.spec_from_file_location(name, os.path.join(path, "__init__.py"),
                                                      submodule_search_locations=[path])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        try:
            spec.loader.exec_module(mod)
        except BaseException:
            for k in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
                del sys.modules[k]          # 2.23: no half-built module is left behind for the next try
            raise
        _fix_fixed_words(sys.modules.get(name + ".phonetise_buckwalter"))
        _front[path] = mod
    return mod


def _fix_fixed_words(pb):
    """The phonetiser looks a word up in its table of irregular words (هذا، ذلك، لكن، الله...) after keeping only
    some of its letters, so other words that thin down to a key took that key's reading: نَشَرَتْ (n-t) was read
    as English "nit", نبت too. Here (in memory only; its file stays as downloaded) a word is looked up with all its
    letters, so only the words the table means are read from it."""
    if pb is None or getattr(pb, "_fasih_fixed", False):
        return
    import re

    def isFixedWord(word, results, orthography, pronunciations):
        last = word[-1:] if word else ""
        if last == "a":
            last = ["a", "A"]
        elif last == "A":
            last = ["aa"]
        elif last == "u":
            last = ["u0"]
        elif last == "i":
            last = ["i0"]
        elif last in pb.unambiguousConsonantMap:
            last = [pb.unambiguousConsonantMap[last]]
        letters = re.sub("[aiuo~FNK`]", "", word)        # the vowel marks go; every letter stays
        hit = pb.fixedWords.get(letters)
        if hit is None:
            return results
        if isinstance(hit, list):
            for pron in hit:
                if pron.split(" ")[-1] in last:
                    results += word + " " + pron + "\n"
                    pronunciations.append(pron.split(" "))
        else:
            results += word + " " + hit + "\n"
            pronunciations.append(hit.split(" "))
        return results

    pb.isFixedWord = isFixedWord
    pb._fasih_fixed = True


_AR_LETTER = None


def token_ids(base, text):
    """Diacritized Arabic -> the models' token ids. As ClaritySynth found, a sentence that ends in
    a letter gets " ." so its last word is not cut short (the host trims the silence this adds)."""
    import re
    global _AR_LETTER
    if _AR_LETTER is None:
        _AR_LETTER = re.compile("[ء-ي][ً-ْٰ]*\\s*$")
    t = fix_text(text)
    t = re.sub("[^ء-ْٰ .,;:!?،؛؟\n]", " ", t)
    t = re.sub("[،؛;:]", ",", t).replace("؟", "?")
    t = re.sub("\\s+", " ", t).strip()
    if not t:
        return []
    if _AR_LETTER.search(t):
        t += " ."
    fe = front_end(base)
    try:
        tokens = fe.arabic_to_tokens(t)
    except Exception:
        return []
    tokens = _long_after_ka_wa(t, tokens)
    tokens = _long_final_naa(tokens)
    return [fe.phon_to_id[p] for p in tokens if p in fe.phon_to_id]


def _long_final_naa(tokens):
    """-nā at the end of a word inside a sentence (لَنَا، إِنَّنَا، يُحَدِّثُنَا، وَطَنَنَا، أَخْبَرَنَا) came out so short
    that it sounded like -an or was lost (ASR heard وطنى، إن، يحدث، أخبرًا); its long vowel is given twice, which
    brought them all back for the speakers tested. A long a at a pause, which was heard as -a, is lengthened the same
    way."""
    out = []
    for k, tk in enumerate(tokens):
        out.append(tk)
        nxt = tokens[k + 1] if k + 1 < len(tokens) else ""
        if tk == "aa" and k > 0 and tokens[k - 1] == "n" and nxt == "_+_" \
                and k + 2 < len(tokens) and tokens[k + 2] != "_eos_":
            out.append("aa")
        elif tk == "aa" and nxt in (".", ",", "?", "!"):
            out.append("aa")     # a long a at a pause (مَرِيضَا، كَثِيرَا، غَدَا) was heard as -a (مريضة)
    return out


def _long_after_ka_wa(text, tokens):
    """The phonetiser takes a word that starts with ka- or wa- and an alif for ka-/wa- + the article's silent alif, and
    so reads كَانَ, كَاتِبٌ, وَاحِدٌ with a short a (kana, katib, wahid). Where the alif is a real long vowel (the
    letter after it has a vowel of its own, not a sukun), the word's first vowel is made long again."""
    import re
    words = [w for w in text.split(" ") if w and not re.fullmatch("[.,!?]+", w)]
    groups, cur = [], []
    for tk in tokens:
        if tk == "_+_":
            groups.append(cur)
            cur = []
        else:
            cur.append(tk)
    if cur:
        groups.append(cur)
    groups = [g for g in groups if [x for x in g if x not in (".", ",", "?", "!", "_eos_")]]
    if len(groups) != len(words):
        return tokens                       # not aligned: leave it as the front end made it
    fix = set()
    for k, w in enumerate(words):
        if re.match("^[كو]َ?ا[ء-ي](?![ْ])[ً-ّ]", w):
            g = groups[k]
            if len(g) > 1 and g[1] == "a":
                fix.add(k)
    if not fix:
        return tokens
    out, k, first, seg = [], 0, True, []
    for tk in tokens:
        if tk == "_+_":
            out.append(tk)
            if any(x not in (".", ",", "?", "!", "_eos_") for x in seg):
                k += 1
            first = True
            seg = []
            continue
        if first:
            seg = []
            first = False
        seg.append(tk)
        if k in fix and len(seg) == 2 and tk == "a":
            tk = "aa"
        out.append(tk)
    return out


_P = "[.,!?،؛؟;:]"
_ALLAH = None


def _allah(word, first):
    """The name of God in any of its written forms -> a spelling the front end reads right: its phonetiser knows only
    the bare word, and read بِٱللَّهِ without its bi- and وَٱللَّهِ with a short a."""
    global _ALLAH
    import re
    if _ALLAH is None:
        _ALLAH = re.compile("^([وفتب][َِ]?)?(لِ?)?[ٱا]?"
                            "لل?[َّٰ]*ا?ه([ً-ْ]*)$")
    m = _ALLAH.match(word)
    if not m:
        return word
    pre, lam, end = m.group(1) or "", m.group(2), m.group(3)
    core = word[len(pre) + len(lam or ""):]
    if lam is None and "لل" not in core:
        return word
    if lam:                                           # لِلَّهِ, وَلِلَّهِ
        return pre + "لِلَّاه" + end
    if pre:                                           # بِٱللَّهِ, وَٱللَّهِ, تَٱللَّهِ, فَٱللَّهُ
        return pre + "للَّاه" + end
    # alone: hamzat al-wasl is said only at the start of speech
    return ("أَ" if first else "ٱ") + "للَّاه" + end


_HARAKAT = "ًٌٍَُِّْٰ"
# Words whose written form hides a long vowel (or shows a letter that is not said); the neural voices' text reader
# reads them as written. Key: the bare letters (alif wasla as alif); value: the word as it is said, with its
# case ending; at a pause the ending is dropped. Prefixes (wa-, fa-, bi-, ka-, li-) are kept.
_SAID = {
    "هذا": "هَاذَا",                                  # هذا
    "هذ": "هَاذَ",                                              # هذ (هذا before al-)
    "هذه": "هَاذِهِ",                            # هذه
    "هذان": "هَاذَانِ",                # هذان
    "هذين": "هَاذَيْنِ",          # هذين
    "هؤلاء": "هَاؤُلَاءِ",  # هؤلاء
    "ذلك": "ذَالِكَ",                            # ذلك
    "ذلكم": "ذَالِكُمْ",          # ذلكم
    "ذلكما": "ذَالِكُمَا",  # ذلكما
    "أولئك": "أُلَائِكَ",    # أولئك
    "أولو": "أُلُو",                                  # أولو
    "أولي": "أُلِي",                                  # أولي
    "الرحمن": "الرَّحْمَانِ",  # الرحمن
    "رحمن": "رَحْمَانُ",          # رحمن
    "إله": "إِلَاهٌ",                            # إله
    "الإله": "الْإِلَاهُ",  # الإله
    "اللهم": "اللَّاهُمَّ",  # اللهم
    "طه": "طَاهَا",                                        # طه
    "داود": "دَاوُودُ",                # داود
    "عمرو": "عَمْرٌ",                            # عمرو
    "مائة": "مِئَةٌ",                            # مائة
}
_PREFIX = "وفبكل"


def _bare(w):
    import re
    return re.sub("[" + _HARAKAT + "]", "", w).replace("ٱ", "ا")


def _ending_dropped(w):
    """The word at a pause: its last short vowel or nunation goes (ta marbuta then reads as -a)."""
    import re
    return re.sub("[ً-ِ]+$", "", w)


def _said(w, pause):
    """A word from _SAID, with up to two one-letter prefixes, as it is said; else the word unchanged."""
    import re
    bare = _bare(w)
    if bare == "أولو" and w.startswith("أَوَ"):
        return w                                # أَوَلَوْ is "even if", not أُولُو
    hit = _SAID.get(bare)
    pre = ""
    # up to two prefixes (wa-, fa-, bi-, ka-, li-: wa-li-dhalika), each with its own vowel as written, else its usual one
    k = 0
    for n_pre in (1, 2):
        if hit is not None or len(bare) <= n_pre + 1 or bare[n_pre - 1] not in _PREFIX:
            break
        k += 1
        while k < len(w) and w[k] in _HARAKAT:
            k += 1
        hit = _SAID.get(bare[n_pre:])
        if hit is not None:
            pre = ""
            for ch, rest in re.findall("([^" + _HARAKAT + "])([" + _HARAKAT + "]*)", w[:k]):
                pre += ch + (rest or ("ِ" if ch in "بل" else "َ"))
    if hit is None:
        # لكن and its forms (لكنّ، لكنه، ولكن...): a long a after the lam
        import re
        m = re.match("^([وف][" + _HARAKAT + "]*)?(ل)[" + _HARAKAT + "]*(ك.*)$", w)
        if m and _bare(m.group(3)).startswith("كن"):
            return (m.group(1) or "") + "لَا" + m.group(3)
        return w
    out = pre + hit
    if pause and not hit.endswith("ا"):
        out = _ending_dropped(out)
    return out


def _wasl_said(w):
    """A word starting with hamzat al-wasl at the start of speech or after a pause: the hamza is said."""
    if w[:1] in ("ٱ", "ا") and len(w) > 2:
        if w[1] == "ل":
            return "أَ" + w[1:]            # ٱلْ at the start of speech: أَلْ
        if w[1] == "ُ":
            return "أ" + w[1:]             # اُنْظُرْ (3.1: marked by ar_prep): أُنْظُرْ
        if w[2] in ("ْ", "ّ"):
            return "إِ" + w[1:]            # ٱذْهَبُوا، ٱتَّصَلْتُ at the start of speech: إِذْهَبُوا، إِتَّصَلْتُ
    return w


_SUN = None


def _sun_article(w):
    """The article before a sun letter, written as Khaled was trained to read it: alif, a bare lam and the sun letter
    with its shadda (وَسَائِلُ ٱلدِفَاعِ, without the shadda that the diacritizer may leave out, was read with its
    lam said, as before a moon letter)."""
    global _SUN
    import re
    if _SUN is None:
        _SUN = re.compile("^((?:[وفبك][َِ]?)?)[ٱا]لْ?([تثدذرزسشصضطظلن])([ًٌٍَُِّْ]*)")
    m = _SUN.match(w)
    if not m:
        return w
    if "ْ" in w[:m.start(2)] and "ّ" not in m.group(3):
        return w          # ٱلْتَقَى، ٱلْتِفَاتٌ: a lam with its sukun before a letter without shadda is no article
    marks = m.group(3).replace("ّ", "").replace("ْ", "")
    return m.group(1) + "ال" + m.group(2) + marks + "ّ" + w[m.end():]   # the vowel, then the shadda, as Unicode orders them


def fix_chars(text):
    """3.0: what a model trained on the letters themselves (Khaled) needs: it reads the vowelled text as written and
    says most hidden long vowels (هَٰذَا، ٱللَّه، ٱلرَّحْمَٰن) on its own, but drops hamzat al-wasl at the start of
    speech and after a pause (ٱلْإِنْسَانُ heard لإنسان, ٱذْهَبُوا heard ذهبوا), and misreads هؤلاء and أولئك; those
    get the same treatment as for the other neural voices. Alif wasla inside a sentence stays as written."""
    import re
    toks = re.split("(\\s+)", text)
    out, first = [], True
    for tok in toks:
        if not tok.strip():
            out.append(tok)
            continue
        m = re.match("^(" + _P + "*)(.*?)(" + _P + "*)$", tok)
        a, w, z = m.group(1), m.group(2), m.group(3)
        if a:
            first = True
        if _bare(w) in ("هؤلاء", "أولئك"):
            w = _said(w, bool(z))
        w = _sun_article(w)
        if first:
            w = _wasl_said(w)
        out.append(a + w + z)
        first = bool(z)
    return "".join(out)


def fix_text(text):
    """Fasih's diacritized text -> what the neural front end reads correctly (2.2); only neural voices use this:
    - the name of God with a prefix (bi-, wa-, fa-, ta-, li-) keeps its prefix and its long a;
    - hamzat al-wasl at the start of speech, or after a pause, is said (أَل / إِ); elsewhere it is silent as written;
    - the silent alif after waw al-jama'a (ذَهَبُوا) and after fathatan (كِتَابًا) is not read;
    - -an on alif maqsura (مُسْتَشْفًى) is -an inside a sentence and -ā at a pause;
    - the dagger alif (ٱلرَّحْمَٰنُ) is a long a;
    - words whose spelling hides a long vowel or shows a silent letter (هذا، ذلك، لكن، أولئك، هؤلاء، الرحمن، إله،
      طه، داود، عمرو، مائة...) are read as they are said."""
    import re
    text = re.sub("([\u064b-\u0650])\u0651", "\u0651\\1", text)     # shadda first, as the front end expects
    t = re.sub("ُوْ?ا(?=$|\\s|" + _P + ")", "ُو", text)
    t = re.sub("(?:\u064b\u0627|\u0627\u064b)(?=$|" + _P + ")", "\u064e\u0627", t)    # -an at a pause: -ā
    t = t.replace("ًا", "ً").replace("اً", "ً")                       # inside: -an
    t = re.sub("(?:ًى|ىً)(?=$|" + _P + ")", "َى", t)       # at a pause: -ā
    t = re.sub("(?:ًى|ىً)", "ً", t)                              # inside: -an
    t = re.sub("َ?ٰ", "َا", t)                                         # dagger alif
    toks = re.split("(\\s+)", t)
    words = [k for k, tok in enumerate(toks) if tok.strip()]
    out = []
    first = True
    for k, tok in enumerate(toks):
        if not tok.strip():
            out.append(tok)
            continue
        m = re.match("^(" + _P + "*)(.*?)(" + _P + "*)$", tok)
        a, w, z = m.group(1), m.group(2), m.group(3)
        if a:
            first = True
        pause = bool(z) or k == words[-1]
        w = _allah(w, first)
        w = _said(w, pause)
        if first:
            w = _wasl_said(w)
        if pause and len(w) > 2 and w.endswith("ة"):
            w = w[:-1] + "ه"                     # ta marbuta at a pause: -ah (البيئة was heard البيئ)
        elif not pause and len(w) > 2 and w[-1] == "ه" and _bare(w)[-2:] != "له":
            # a final ha with no vowel inside a sentence (سَأَلْتُه): its vowel is said (سَأَلْتُهُ was heard سألتها)
            w += "ِ" if w[-2] in ("ِ", "ي") else "ُ"
        out.append(a + w.replace("ٱ", "ا") + z)
        first = bool(z)
    return "".join(out)


# Arabic punctuation that rides along with a Latin run (the splitter leaves punctuation with the run before it, as in
# "زر Save، مفعّل"): an English model reads it as an unknown sign. Phonon voiced the Arabic comma, doubling "Save,"
# (265 ms to 550 ms of audio, measured 2026-12-15).
_LATIN_PUNCT = str.maketrans({"\u060c": ",", "\u061b": ";", "\u061f": "?", "\u066b": ".", "\u066c": ","})
# A dot inside a name (package.json, www.example.com, README.md) is not a sentence end, yet Phonon paused there for more
# than a second. It becomes a plain space, not the word "dot": at the symbol levels that include it NVDA has already
# spoken it as "dot" before the driver sees it, so a dot still here is one the user chose not to hear. Only between two
# runs of two or more letters, the second starting lowercase: single letters (U.S.), numbers (2.2) and a full stop
# missing its space (Done.Next) keep their dots.
_NAME_DOT = r"(?<=[A-Za-z]{2})\.(?=[a-z][A-Za-z])"


def latin_text(text, lang):
    """Latin text as an English neural, Phonon or Cadence Pulse voice is given it: Arabic punctuation in its Latin form,
    and a dot inside a name made a space. lang is the voice's language: a voice of another language (a French or German
    Phonon voice) gets its text unchanged, since these rules are English ones. Fasih's RHVoice English voices have their
    own preparation (_en in the driver) and do not come here."""
    if not (lang or "").lower().startswith("en"):
        return text
    import re
    return re.sub(_NAME_DOT, " ", text.translate(_LATIN_PUNCT))


def _full_speed(p):
    """3.1.1: Windows never runs this helper at power-saving speed."""
    try:
        from .arabic import win_speed
        win_speed.process(p)
    except Exception:
        pass


class Host:
    """One neural_host process for an (acoustic model, vocoder) pair; restarted when it dies."""

    def __init__(self, exe, base, model, vocoder):
        self.exe, self.base, self.model, self.vocoder = exe, base, model, vocoder
        self.proc = None
        self.lock = threading.Lock()
        # 3.0: sent at Fasih's own 24 kHz (the host resamples): the neural voice and the Fasih voice reading its Latin text
        # then share NVDA's player, which no longer waits for one to be heard before the other starts
        self.native = int(vocoder.get("rate", 22050))
        self.rate = OUT_RATE
        self.whole = False                    # what the running host was told ('H'); a new host starts with 0

    def _start(self):
        flags = 0x08000000 if os.name == "nt" else 0          # CREATE_NO_WINDOW
        threads = max(1, min(4, (os.cpu_count() or 2) - 1))
        p = subprocess.Popen(
            [self.exe, runtime_library(self.base), os.path.join(self.base, self.model["files"][0]),
             os.path.join(self.base, self.vocoder["files"][0]), str(int(self.vocoder.get("hop", 256))), str(threads)]
            + self._espeak_args(),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags, bufsize=0,
            env=dict(os.environ, FASIH_NEURAL_OUT_RATE=str(self.rate)) if self.rate != self.native else None)
        _full_speed(p)
        # 2.23: the start is given a minute (onnxruntime and the models load; an antivirus may scan them), then the
        # process is stopped instead of NVDA's speech waiting for ever; a process that fails to start is never left behind
        try:
            with _deadline(p, 60):
                head = _read(p.stdout, 4)
            status = struct.unpack("<I", head)[0]
        except (OSError, EOFError, struct.error):
            _stop(p)
            raise RuntimeError("the neural voice could not be loaded")
        if status != 1:
            _stop(p)
            # 2.23: only the host's own eSpeak answer (0xFFFFFFFF) blames eSpeak NG; any other failure (a damaged
            # model, onnxruntime) no longer turns NVDA's eSpeak off for every English neural voice
            if status == 0xFFFFFFFF and self._uses_nvda_espeak():
                # 2.2: NVDA's own eSpeak NG would not work in the host: not used again, so the dialog offers the
                # download, as before
                try:
                    from logHandler import log
                    log.warning("Fasih: NVDA's eSpeak NG could not be used by the neural voices")
                except Exception:
                    pass
                _nvda_espeak["broken"] = True
            raise RuntimeError("the neural voice could not be loaded")
        self.proc = p
        self.whole = False                    # a new host holds nothing back whole until told

    def _uses_nvda_espeak(self):
        a = self._espeak_args()
        n = nvda_espeak(self.base)
        return bool(a) and bool(n) and a[0] == n[0]

    def _espeak_args(self):
        if self.model.get("lang", "ar") == "ar":
            return []
        e = read_manifest(self.base).get("espeak") or {}
        voice = self.model.get("espeak_voice", "en-us")
        if not _present(self.base, e) and nvda_espeak(self.base):
            # 2.2: no eSpeak NG downloaded: NVDA's own (the host only reads it; NVDA keeps using it as before)
            lib, folder = nvda_espeak(self.base)
            return [lib, folder, voice]
        return [os.path.join(self.base, e.get("library", "espeak/espeak-ng.dll")),
                os.path.join(self.base, e.get("folder", "espeak")), voice]

    def ensure(self):
        if self.proc is None or self.proc.poll() is not None:
            self._start()

    def phonemes(self, text):
        """IPA for a piece of text, from eSpeak NG in neural_host."""
        data = text.encode("utf-8")
        with self.lock:
            self.ensure()
            p = self.proc
            try:
                p.stdin.write(b"P" + struct.pack("<I", len(data)) + data)
                p.stdin.flush()
                with _deadline(p, 30):
                    (n,) = struct.unpack("<I", _read(p.stdout, 4))
                    if n == 0xFFFFFFFF:
                        return ""
                    return _read(p.stdout, n).decode("utf-8", "replace") if n else ""
            except (OSError, EOFError, struct.error):
                _stop(p)
                self.proc = None
                raise

    def set_whole(self, whole):
        """3.0: tells the host whether a piece is sent only once all of it is made."""
        whole = bool(whole)
        with self.lock:
            self.ensure()
            if self.whole == whole:
                return
            p = self.proc
            try:
                p.stdin.write(b"H" + struct.pack("<I", 1 if whole else 0))
                p.stdin.flush()
                with _deadline(p, 30):
                    _read(p.stdout, 4)
                self.whole = whole
            except (OSError, EOFError, struct.error):
                _stop(p)
                self.proc = None
                raise

    def speak(self, ids, speaker=0, pace=1.0, pitch_mul=1.0, pitch_add=0.0, denoise=0.025, gain=1.0, cancel=None, tempo=1.0):
        """Yields 16-bit mono PCM blocks at self.rate; a set cancel event ends it at the next block."""
        if not ids:
            return
        with self.lock:
            self.ensure()
            p = self.proc
            req = b"S" + struct.pack("<Ififffff", len(ids), pace, speaker, pitch_mul, pitch_add,
                                     denoise, gain, tempo) + struct.pack("<%dq" % len(ids), *ids)
            stopped = ended = False
            try:
                p.stdin.write(req)
                p.stdin.flush()
                while True:
                    if cancel is not None and cancel.is_set() and not stopped:
                        p.stdin.write(b"C")
                        p.stdin.flush()
                        stopped = True
                    with _deadline(p, 30):            # 2.23: a block that never comes stops the process
                        (n,) = struct.unpack("<I", _read(p.stdout, 4))
                        if n == 0:
                            ended = True
                            return
                        if n == 0xFFFFFFFF:
                            ended = True
                            raise RuntimeError("the neural voice could not read this text")
                        data = _read(p.stdout, 2 * n)
                    if not stopped:
                        yield data
            except (OSError, EOFError, struct.error):
                _stop(p)
                self.proc = None
                raise
            finally:
                if not ended and self.proc is p:
                    # the caller stopped reading (speech was cancelled): the rest of this reply is stopped and read
                    # here, or the next sentence would be answered with it
                    try:
                        if not stopped:
                            p.stdin.write(b"C")
                            p.stdin.flush()
                        with _deadline(p, 5):          # 2.23: the rest of a stopped reply, at most 5 seconds
                            while True:
                                (n,) = struct.unpack("<I", _read(p.stdout, 4))
                                if n in (0, 0xFFFFFFFF):
                                    break
                                _read(p.stdout, 2 * n)
                    except Exception:
                        _stop(p)
                        self.proc = None

    def close(self):
        p, self.proc = self.proc, None
        if p is not None:
            try:
                p.stdin.write(b"Q")
                p.stdin.flush()
                p.wait(timeout=2)
            except Exception:
                _stop(p)


def _read(f, n):
    buf = b""
    while len(buf) < n:
        chunk = f.read(n - len(buf))
        if not chunk:
            raise EOFError
        buf += chunk
    return buf


class _deadline:
    """2.23: within the block, the process must answer before `seconds` have passed, or it is stopped, which ends the
    read that was waiting with an error (a pipe read cannot be given a timeout on Windows)."""

    def __init__(self, p, seconds):
        self.p, self.seconds, self.t = p, seconds, None

    def __enter__(self):
        self.t = threading.Timer(self.seconds, _stop, (self.p,))
        self.t.daemon = True
        self.t.start()
        return self

    def __exit__(self, *exc):
        self.t.cancel()
        return False


def _stop(p):
    for step in (p.kill, lambda: p.wait(timeout=2), p.stdin.close, p.stdout.close):
        try:
            step()
        except Exception:
            pass


def host_exe(module_dir):
    """neural_host ships with Fasih (it is only a runner; it holds no voice)."""
    if os.environ.get("FASIH_NEURAL_HOST"):            # tests: the Linux build
        return os.environ["FASIH_NEURAL_HOST"]
    name = "neural_host.exe" if os.name == "nt" else "neural_host"
    for d in (module_dir, os.path.join(module_dir, "..", "..", "neural_host")):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


def volume_gain(volume):
    """NVDA's volume (0..100) -> linear gain, 1.0 at 50, on the curve Fasih's RHVoice voices follow, so a voice that runs
    outside RHVoice stays level with them at every volume, not only at 50. Measured through the driver (integrated LUFS
    relative to volume 50 on Riad, Aseel, Samar Premium and Jenny): -12.1 dB at 0, -8.0 at 10, -4.1 at 25, +3.5 at 75
    and +6.0 at 100, which is 0.25 + 0.015 * volume below 50 and volume / 50 above. cadence.py follows the same curve
    (tests/test_cadence.py checks that the two agree)."""
    v = max(0.0, min(100.0, float(volume)))
    return 0.25 + 0.015 * v if v < 50 else v / 50.0


class Engine:
    """The driver's handle: picks the vocoder, keeps one host, maps NVDA's rate/pitch/volume."""

    def __init__(self, module_dir, base=None):
        self.module_dir = module_dir
        self.base = base or folder()
        self.hosts = {}

    def vocoder_for(self, vocoders, wanted=None):
        if wanted in vocoders:
            return wanted
        return sorted(vocoders, key=lambda k: vocoders[k].get("order", 50))[0]

    def host(self, voice, vocoder=None):
        r = ready(self.base)
        if not r:
            raise RuntimeError("neural voices are not installed")
        _m, models, vocoders = r
        model, _spk = parse(voice)
        if model not in models:
            raise RuntimeError("this neural voice is not installed")
        vk = self.vocoder_for(vocoders, vocoder or _m.get("vocoder"))
        key = (model, vk)
        h = self.hosts.get(key)
        if h is None:
            lang = models[model].get("lang", "ar")
            for other in list(self.hosts):
                if self.hosts[other].model.get("lang", "ar") == lang:
                    self.hosts.pop(other).close()    # one model per language in memory (Arabic + its English)
            exe = host_exe(self.module_dir)
            if not exe:
                raise RuntimeError("neural_host is missing")
            h = self.hosts[key] = Host(exe, self.base, models[model], vocoders[vk])
        return h

    MAX_PACE = 1.5          # the models stay clear up to about this; faster is done by WSOLA in neural_host
    BOOST = 2.3             # Rate boost, measured on Fasih's own voices (Aseel, Riad, Khaled Premium): 2.2 to 2.4x

    @classmethod
    def params(cls, rate, pitch, volume, boost=False):
        """NVDA's 0..100 -> (pace, tempo, pitch_mul, gain). The speed is that of Fasih's other voices at the same rate:
        measured, they take 1.95x as long at 0 and 0.52x at 100 as at 50 (2 ** ((rate - 50) / 50)), and Rate boost makes
        them 2.3x faster again; at 50 the models already speak at Fasih's pace. The model's own pace goes up to 1.5x (it
        slurs beyond), the rest is time-scaled by WSOLA, which keeps the pitch and the voice."""
        speed = 2.0 ** ((rate - 50) / 50.0)
        if boost:
            speed *= cls.BOOST
        pace = min(speed, cls.MAX_PACE)
        tempo = speed / pace
        pitch_mul = 2.0 ** ((pitch - 50) / 120.0)
        return pace, tempo, pitch_mul, volume_gain(volume)

    def speak(self, voice, text, rate=50, pitch=50, volume=50, boost=False, cancel=None, vocoder=None):
        h = self.host(voice, vocoder)
        _model, spk = parse(voice)
        entry = self.host_entry(voice)
        if entry.get("char_symbols"):
            ids = self.char_ids(entry, text)
        elif entry.get("lang", "ar") == "ar":
            ids = token_ids(self.base, text)
        else:
            ids = self.ipa_ids(h, entry, text)
        pace, tempo, pm, gain = self.params(rate, pitch, volume, boost)
        # a model's own speed at pace 1 against Fasih's voices of its language (measured: the English one is slower
        # than Fasih's English voice)
        pace *= float(entry.get("pace_scale", KNOWN_PACE.get(parse(voice)[0], 1.0)))
        st = settings(self.base)
        top = st["max_pace"] / 10.0
        total = pace * tempo
        pace = min(total, top)
        tempo = total / pace
        # 2.2: as loud as Fasih's other voices (about -19.5 LUFS after the output filter): these models come out 6 to
        # 10 dB louder, by speaker, so each catalogue entry carries its speakers' measured gains
        gains = self.host_entry(voice).get("gain_db") or KNOWN_GAINS.get(parse(voice)[0], [])
        gain *= 10.0 ** ((gains[spk] if spk < len(gains) else DEFAULT_GAIN_DB) / 20.0)
        h.set_whole(st["wait"])
        denoise, keep = denoise_strength(st["denoise"])
        gain *= keep
        for block in h.speak(ids, spk, pace, pm, 0.0, denoise, gain, cancel, tempo):
            yield block

    _maps = {}

    _AR_PUNCT = {"\u060c": ",", "\u061f": "?", "\u061b": ";"}

    def char_ids(self, entry, text):
        """3.0: a model trained on the vowelled letters themselves (Khaled) -> its symbol ids, one per character; Arabic
        punctuation becomes the Latin marks it was trained with, and a character it doesn't know is left out."""
        path = os.path.join(self.base, entry["char_symbols"])
        idmap = self._maps.get(path)
        if idmap is None:
            with open(path, encoding="utf-8") as f:
                idmap = self._maps[path] = json.load(f)
        s = "".join(self._AR_PUNCT.get(c, c) for c in fix_chars(text)).strip()
        if s and s[-1] not in ".!?":
            s += "."                              # a clean ending, as for the other models
        if s:
            # the model was trained with a space before the first word: without it the first sound came cut short
            # (يَاءٌ began at the a, فَاءٌ with half its f); the silence it makes before the word is trimmed by the player
            s = " " + s
        return [idmap[c] for c in s if c in idmap]

    def ipa_ids(self, h, entry, text):
        """Non-Arabic text -> IPA from eSpeak NG, clause by clause so its punctuation (which eSpeak drops) is kept for the
        model's pauses and tunes -> the model's symbol ids (its config's phoneme_id_map)."""
        import re
        path = os.path.join(self.base, entry.get("symbols", ""))
        idmap = self._maps.get(path)
        if idmap is None:
            with open(path, encoding="utf-8") as f:
                idmap = self._maps[path] = json.load(f).get("phoneme_id_map", {})
        out = []
        for part in re.split(r"([.,!?;:]+)", text):
            if not part.strip():
                continue
            if re.fullmatch(r"[.,!?;:]+", part):
                if out:
                    out[-1] += part[0]
                continue
            ph = h.phonemes(part.strip())
            if ph:
                out.append(ph)
        s = " ".join(out).strip()
        if s and s[-1] not in ".!?":
            s += "."                              # a clean ending, as for Arabic
        return [idmap[c] for c in s if c in idmap]

    def whole_pieces(self):
        """3.0: "Wait before speaking": each piece is heard only once it is all made, so the driver gives clauses."""
        return bool(settings(self.base)["wait"])

    def short_first(self):
        return self.whole_pieces()

    def host_entry(self, voice):
        r = ready(self.base)
        return (r[1].get(parse(voice)[0]) if r else None) or {}

    def sample_rate(self, voice, vocoder=None):
        return self.host(voice, vocoder).rate

    def close(self):
        for h in self.hosts.values():
            h.close()
        self.hosts = {}
