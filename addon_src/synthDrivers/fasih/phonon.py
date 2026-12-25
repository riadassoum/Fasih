# -*- coding: utf-8 -*-
"""Optional Phonon voices (2.23): Gradium's streaming speech model (github.com/gradium-ai/xn-ptts), with the Windows
runtime and language packs that OnjLouis publishes for his Phonon add-on (github.com/OnjLouis/phononNVDA).

Fasih ships none of it. Fasih menu > Phonon voices lists what their authors publish at the moment it is opened, and
downloads only what the user checks, into the user's NVDA settings folder (Fasih-config\\phonon):
  runtime   ptts_ffi.dll and libunwind.dll (MIT or Apache 2.0), with the base model (English, French, German, Spanish
            and Portuguese voices)
  models    a language pack each (Arabic, Italian, Japanese...), as OnjLouis publishes them
Phonon voices run in phonon_host (a separate process), never inside NVDA. A Phonon voice is a voice id that starts
with "phonon:". Arabic ones are Fasih voices; the others are secondary voices, which read Latin text.

Every voice is brought to Fasih's own voices before it is used: as loud, as fast at the same rate, with the same tonal
balance (measured on a few sentences the first time the voice is used, then remembered).

Riad Assoum (رياض أَسُّوم)."""

import json
import math
import os
import re
import struct
import subprocess
import sys
import threading
import time
from collections import OrderedDict

PREFIX = "phonon:"
RATE = 24000
MANIFEST = "phonon.json"
SETTINGS = "settings.json"
CAL_VERSION = 1
TONE_TOLERANCE = 3.0         # dB from Fasih's balance that a voice of the reference's gender keeps as its own
TONE_TOLERANCE_OTHER = 5.0   # the same for a voice of the other gender
TONE_MAX = 4.0               # the largest tone cut
TONE_MAX_UP = 2.0            # the largest boost: more would bring out the model's hiss

DEFAULT_SETTINGS = {
    "own_diacritics": False,   # Phonon reads the text without Fasih's diacritizer (the user's own harakat still kept)
    "final_vowels": True,      # a final haraka Fasih keeps (Full case endings, no waqf) is said, not dropped
    "variation": 30,           # sampling temperature x 100; -1: the model's own. 2.23: 30 by default, as Phonon's own
                               # add-on reads (the model's 0.8 leaves a silence of chance before the first sound)
    "gpu": False,              # the graphics card (Vulkan), when there is one that works
    "log_input": False,        # NVDA's log shows what each Phonon voice was given, piece by piece
    "smooth_start": False,     # 2.23: a sentence waits until the computer can keep up with it (never breaks, starts later)
    "model_speed": False,      # 3.0: at fast rates the model itself speaks a little faster, so less is cut by Sonic
    "overlap": False,          # 3.0: the next piece of a long text is made by a second copy while this one is spoken (off:
                               # on two cores the two copies slowed each other and broke the speech; for computers with cores to spare)
}

# --- Fasih's own voices, measured (tools/phonon_reference.py): what every Phonon voice is matched to -------------------
# per language: the text measured, its loudness (LUFS, at volume 50, as Fasih plays it), the time spent speaking at
# rate 50 (pauses left out) and the share of the sound in three bands (dB): below 250 Hz, around 2.5 kHz, above 6 kHz
CAL_TEXT = {
    "ar": "ذَهَبَ الوَلَدُ إِلَى المَدْرَسَةِ صَبَاحًا، وَقَرَأَ كِتَابًا جَدِيدًا عَنْ تَارِيخِ المُدُنِ القَدِيمَةِ. "
          "ثُمَّ عَادَ إِلَى البَيْتِ وَسَاعَدَ أُمَّهُ فِي تَرْتِيبِ الحَدِيقَةِ قَبْلَ غُرُوبِ الشَّمْسِ.",
    "en": "The boy walked to school this morning and read a new book about the history of old cities. "
          "Then he came home and helped his mother tidy the garden before the sun went down.",
    "fr": "Le garçon est allé à l'école ce matin et a lu un nouveau livre sur l'histoire des villes anciennes. "
          "Ensuite, il est rentré à la maison et a aidé sa mère à ranger le jardin avant le coucher du soleil.",
}
REFERENCE = {}    # filled from phonon_reference.json beside this file (written by tools/phonon_reference.py)


def _load_reference():
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "phonon_reference.json"), encoding="utf-8") as f:
            REFERENCE.update(json.load(f))
    except (OSError, ValueError):
        pass


_load_reference()


def folder(config_path=None):
    if config_path is None:
        try:
            import globalVars
            config_path = globalVars.appArgs.configPath
        except Exception:
            config_path = os.path.expanduser("~")
    return os.path.join(config_path, "Fasih-config", "phonon")


_mlock = threading.Lock()


def read_manifest(base):
    """What is installed: {"runtime": {...}, "models": {key: {...}}, "voices": {name: {...}}, "cal": {id: {...}}}."""
    try:
        with open(os.path.join(base, MANIFEST), encoding="utf-8") as f:
            m = json.load(f)
        if not isinstance(m, dict):
            m = {}
    except (OSError, ValueError):
        m = {}
    for k in ("models", "voices", "cal"):
        if not isinstance(m.get(k), dict):
            m[k] = {}
    if not isinstance(m.get("runtime"), dict):
        m["runtime"] = {}
    return m


def write_manifest(base, m):
    os.makedirs(base, exist_ok=True)
    tmp = os.path.join(base, MANIFEST + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(base, MANIFEST))


def update_manifest(base, fn):
    """Reads, changes (fn(m)) and writes the manifest under one lock, so calibrations and downloads never lose each
    other's entries."""
    with _mlock:
        m = read_manifest(base)
        fn(m)
        write_manifest(base, m)
        return m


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
                got = json.load(f)
            for k, v in got.items():
                if k in DEFAULT_SETTINGS and type(v) is type(DEFAULT_SETTINGS[k]):
                    s[k] = v
        except (OSError, ValueError):
            pass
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


def _present(base, files):
    return bool(files) and all(os.path.isfile(os.path.join(base, f)) for f in files)


FAST_LIBRARY = "bin/ptts_ffi_fast.dll"


def cpu_avx2():
    """Whether this processor runs Fasih's runtime build (AVX2). Only Windows uses it."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))   # PF_AVX2_INSTRUCTIONS_AVAILABLE
    except Exception:
        return False


def plain_library(base, m=None):
    """OnjLouis's runtime, which every computer runs."""
    m = m or read_manifest(base)
    rt = m.get("runtime") or {}
    if not _present(base, rt.get("files")):
        return None
    # a path with backslashes only: Windows loads a DLL by its full path that way (with a forward slash in it, the
    # runtime was not found and no Phonon voice could start)
    lib = rt.get("library", "bin/ptts_ffi.dll" if os.name == "nt" else "bin/libptts_ffi.so")
    return os.path.normpath(os.path.join(base, *lib.split("/")))


def fast_library(base, m=None):
    """3.0: Fasih's own build of the runtime (newer, faster, AVX2), when it is installed, this processor runs it, and it
    has not failed to start here (then OnjLouis's is used and this one no longer tried)."""
    m = m or read_manifest(base)
    rt = m.get("runtime") or {}
    if not rt.get("fast") or rt.get("fast_failed") or not _present(base, [FAST_LIBRARY]) or not cpu_avx2():
        return None
    return os.path.normpath(os.path.join(base, *FAST_LIBRARY.split("/")))


def runtime_library(base, m=None):
    m = m or read_manifest(base)
    plain = plain_library(base, m)
    return plain and (fast_library(base, m) or plain)


MODEL_FILES = ("config.json", "tokenizer.json", "model.safetensors")
# the weights: either file is enough (the runtime prefers the 8-bit model.q8.gguf when it is there)
WEIGHTS = ("model.safetensors", "model.q8.gguf")


def _model_present(base, d):
    return _present(base, ["%s/%s" % (d, f) for f in MODEL_FILES if f not in WEIGHTS]) and \
        any(_present(base, ["%s/%s" % (d, w)]) for w in WEIGHTS)


def models(base, m=None):
    """{key: entry} of the installed models (base, ar, it...): each holds its folder and languages."""
    m = m or read_manifest(base)
    out = {}
    for key, e in m["models"].items():
        d = e.get("dir", "models/" + key)
        if _model_present(base, d):
            out[key] = dict(e, dir=d)
    return out


def ready(base):
    m = read_manifest(base)
    return bool(runtime_library(base, m)) and bool(models(base, m))


def _model_voices(base, entry):
    vd = os.path.join(base, *entry["dir"].split("/"), "voices")
    try:
        names = sorted(n[:-12] for n in os.listdir(vd) if n.endswith(".safetensors"))
    except OSError:
        return []
    return [n for n in names if n.lower() not in ("default", "default-voice")]


def voices(base):
    """[(id, label, language)]: one entry per voice of each installed model, e.g. ("phonon:ar:Bilal", "Bilal", "ar").
    The language comes from Gradium's voice catalogue (saved at download), else from the model."""
    m = read_manifest(base)
    if not runtime_library(base, m):
        return []
    out = []
    for key, e in sorted(models(base, m).items(), key=lambda kv: (kv[0] != "ar", kv[0])):
        langs = e.get("languages") or ["en"]
        for name in _model_voices(base, e):
            info = m["voices"].get(name) or {}
            lang = info.get("language") or langs[0]
            if lang not in langs and len(langs) == 1:
                lang = langs[0]
            out.append(("%s%s:%s" % (PREFIX, key, name), name, lang))
    return out


def voice_info(base, voice):
    """Gradium's catalogue entry for a voice (language, locale, gender, description), or {}."""
    return read_manifest(base)["voices"].get(parse(voice)[1]) or {}


def is_phonon(voice):
    return isinstance(voice, str) and voice.startswith(PREFIX)


def parse(voice):
    """"phonon:ar:Bilal" -> ("ar", "Bilal")"""
    rest = voice[len(PREFIX):] if is_phonon(voice) else voice
    model, _sep, name = rest.partition(":")
    return model, name


# --- Arabic text: what the model reads well, and nothing of what the writer vowelled is lost ----------------------
_MARKS = "\u064b-\u0652"
_SENT_END = re.compile("([^\\s.!?\u061f\u060c,:\"]+)([\"')\\]\u00bb]*)(\\s*)([.!?\u061f]+)")
# 3.0: the end of the text counts only when it is the end of what is said (ends=True): a piece cut at an index mark,
# at a change to Latin text or at a space in a long sentence goes on, and its last word is read as it is written there
_TEXT_END = re.compile("([^\\s.!?\u061f\u060c,:\"]+)([\"')\\]\u00bb]*)(\\s*)$")


def _say_final(word):
    """A word that ends a sentence with a haraka Fasih kept (Full case endings, or no waqf): Phonon stops on the last
    consonant there whatever the marks say, so the vowel is written out as a letter (البَابُ -> البَابُو,
    كِتَابٌ -> كِتَابُنْ, المَدْرَسَةِ -> المَدْرَسَتِي). The model is never told the sentence goes on, so its falling
    tune at the end stays as it is."""
    m = re.match("^(.*?)([\u0621-\u064a])([\u064b-\u0652]*)([\u0627\u0649]?)([\u064b-\u0652]*)$", word)
    if not m:
        return word
    head, letter, marks, alif, marks2 = m.groups()
    marks += marks2
    shadda = "\u0651" if "\u0651" in marks else ""
    vowel = next((c for c in marks if c in "\u064b\u064c\u064d\u064e\u064f\u0650"), "")
    if not vowel or (alif and vowel != "\u064b"):
        return word                                  # a long vowel, a sukun, or no mark: nothing to say out
    if letter == "\u0629":
        letter = "\u062a"                            # ta marbuta that is read: ت
    said = {"\u064f": "\u064f\u0648", "\u0650": "\u0650\u064a", "\u064e": "\u064e\u0627",
            "\u064c": "\u064f\u0646\u0652", "\u064d": "\u0650\u0646\u0652", "\u064b": "\u064e\u0646\u0652"}[vowel]
    return head + letter + shadda + said


def prep_arabic(text, final_vowels=True, ends=True):
    """Fasih's text (diacritized by Fasih, or as the user wrote it) -> what Phonon's Arabic model is given. ends: the text
    ends what is said (or a sentence), so its last word is a sentence's last word."""
    t = text.replace("\u0640", "")                                  # tatweel
    t = t.replace("\u0671", "\u0627")                               # alif wasla: no token of its own
    t = re.sub("[\u06d6-\u06ed\u08d3-\u08ff]", "", t)              # Quranic pause signs and small marks
    t = t.replace("\u061b", "\u060c").replace(";", ",")             # ؛ and ; have no token: a comma's pause
    t = re.sub("[\u00ab\u00bb\u201c\u201d]", '"', t)
    t = re.sub("([\u064b-\u0650])\u0651", "\u0651\\1", t)           # shadda first, as the tokenizer's pieces have it
    if final_vowels:
        t = _SENT_END.sub(lambda mm: _say_final(mm.group(1)) + mm.group(2) + mm.group(3) + mm.group(4), t)
        if ends:
            t = _TEXT_END.sub(lambda mm: _say_final(mm.group(1)) + mm.group(2) + mm.group(3), t.rstrip())
    return re.sub("[ \t]+", " ", t).strip()


# --- what the model reads: its own tokenizer, for the log (Settings > Show in NVDA's log what Phonon is given) -----
_vocab = {}


def pieces(tokenizer_path, text):
    """The pieces Phonon's tokenizer (a SentencePiece unigram model) cuts text into, best path first, as the model
    receives them; a character it has no piece for is marked [byte]."""
    v = _vocab.get(tokenizer_path)
    if v is None:
        with open(tokenizer_path, encoding="utf-8") as f:
            voc = json.load(f)["model"]["vocab"]
        v = _vocab[tokenizer_path] = ({p: s for p, s in voc}, max(len(p) for p, _s in voc))
    scores, longest = v
    out = []
    for word in text.split():
        w = "\u2581" + word
        n = len(w)
        best = [(-1e18, -1)] * (n + 1)
        best[0] = (0.0, -1)
        for i in range(n):
            if best[i][0] <= -1e17:
                continue
            for j in range(i + 1, min(n, i + longest) + 1):
                s = scores.get(w[i:j])
                if s is None and j == i + 1:
                    s = -100.0                      # no piece: the tokenizer falls back to bytes
                if s is not None and best[i][0] + s > best[j][0]:
                    best[j] = (best[i][0] + s, i)
        cut, j = [], n
        while j > 0:
            i = best[j][1]
            p = w[i:j]
            cut.append(p if p in scores else "[byte %s]" % p)
            j = i
        out.extend(reversed(cut))
    return out


# --- measuring a voice: loudness (ITU-R BS.1770), time spent speaking, tonal balance (pure Python) -----------------
def _biquad(kind, fc, q=0.707, db=0.0, rate=RATE):
    w = 2 * math.pi * fc / rate
    cw, sw = math.cos(w), math.sin(w)
    al = sw / (2 * q)
    A = 10 ** (db / 40.0)
    if kind == "lp":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    elif kind == "hp":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    elif kind == "bp":
        b = [al, 0.0, -al]
        a = [1 + al, -2 * cw, 1 - al]
    else:                                                     # high shelf (K-weighting's first stage)
        sA = 2 * math.sqrt(A) * al
        b = [A * ((A + 1) + (A - 1) * cw + sA), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sA)]
        a = [(A + 1) - (A - 1) * cw + sA, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sA]
    return [x / a[0] for x in b], [x / a[0] for x in a[1:]]


def _filt(x, coef):
    (b0, b1, b2), (a1, a2) = coef
    z1 = z2 = 0.0
    y = [0.0] * len(x)
    for i, v in enumerate(x):
        o = b0 * v + z1
        z1 = b1 * v - a1 * o + z2
        z2 = b2 * v - a2 * o
        y[i] = o
    return y


def lufs(x, rate=RATE):
    """Integrated loudness of samples x (floats, 1.0 = full scale), gated as BS.1770-4 says."""
    k = _filt(_filt(x, _biquad("hs", 1500.0, 0.707, 4.0, rate)), _biquad("hp", 38.0, 0.5, 0.0, rate))
    blk, hop = int(0.4 * rate), int(0.1 * rate)
    ms = []
    for s in range(0, max(0, len(k) - blk) + 1, hop):
        seg = k[s:s + blk]
        ms.append(sum(v * v for v in seg) / blk)
    if not ms:
        return -70.0
    loud = [m for m in ms if m > 0 and -0.691 + 10 * math.log10(m) > -70]
    if not loud:
        return -70.0
    rel = -0.691 + 10 * math.log10(sum(loud) / len(loud)) - 10
    gated = [m for m in loud if -0.691 + 10 * math.log10(m) > rel]
    return -0.691 + 10 * math.log10(sum(gated) / len(gated))


def speaking_seconds(x, rate=RATE, thr=0.006):
    """Seconds of x that are speech: 10 ms blocks above about -44 dBFS, with gaps under 60 ms counted as speech."""
    blk = rate // 100
    on = []
    for s in range(0, len(x) - blk + 1, blk):
        seg = x[s:s + blk]
        on.append(math.sqrt(sum(v * v for v in seg) / blk) > thr)
    total, gap = 0, 0
    started = False
    for o in on:
        if o:
            if started:
                total += gap if gap < 6 else 0
            total += 1
            gap = 0
            started = True
        elif started:
            gap += 1
    return total / 100.0


def bands(x, rate=RATE):
    """The share of the sound below 250 Hz, around 2.5 kHz and above 6 kHz, in dB of the whole."""
    whole = sum(v * v for v in x) or 1e-12
    out = []
    for coef in (_biquad("lp", 250.0, 0.707, 0, rate), _biquad("bp", 2500.0, 0.9, 0, rate), _biquad("hp", 6000.0, 0.707, 0, rate)):
        y = _filt(x, coef)
        out.append(10 * math.log10((sum(v * v for v in y) or 1e-12) / whole))
    return out


# --- phonon_host -----------------------------------------------------------------------------------------------
SHORT_LETTERS = 12        # a text this short (letters, not marks or spaces) is a letter, a word or two
SHORT_VARIATION = 0.3


def _letters(text):
    """Letters and digits of a text, its marks, spaces and punctuation not counted (as phonon_host counts them)."""
    return sum(1 for c in text if c.isalnum() and not ("\u064b" <= c <= "\u065f" or c == "\u0670"))


class Host:
    """One phonon_host process for a model; restarted when it dies."""

    def __init__(self, exe, lib, model_dir, lang, gpu=False, fallback=None, on_fallback=None):
        self.exe, self.lib, self.model_dir, self.lang, self.gpu = exe, lib, model_dir, lang, gpu
        self.fallback, self.on_fallback = fallback, on_fallback
        self.duration = 0.0
        self.duration_ok = None
        self.background = False   # 3.0: converting: the helper runs below normal priority
        self.proc = None
        self.lock = threading.Lock()
        self.rate = RATE
        self.voice = self.language = None
        self.temperature = None
        self.hold = None
        self.on_gpu = False

    def _errors(self):
        """What phonon_host last wrote about a failure (it writes to phonon_host.log in the Phonon folder), for NVDA's log."""
        try:
            with open(self.err_path, encoding="utf-8", errors="replace") as f:
                return f.read()[-600:].strip()
        except (OSError, AttributeError):
            return ""

    def _start(self):
        flags = 0x08000000 if os.name == "nt" else 0          # CREATE_NO_WINDOW
        self.err_path = os.path.join(os.path.dirname(os.path.dirname(self.model_dir)), "phonon_host.log")
        try:
            err = open(self.err_path, "w", encoding="utf-8")
        except OSError:
            err = subprocess.DEVNULL
        try:
            p = subprocess.Popen([os.path.normpath(self.exe), os.path.normpath(self.lib), os.path.normpath(self.model_dir),
                                  self.lang, "1" if self.gpu else "0", "1" if self.background else "0"],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, creationflags=flags, bufsize=0)
        finally:
            if err is not subprocess.DEVNULL:
                err.close()
        if not self.background:
            try:
                from .arabic import win_speed
                win_speed.process(p)            # 3.1.1: Windows never runs it at power-saving speed
            except Exception:
                pass
        try:
            with _deadline(p, 60):                              # the model loads (an antivirus may scan it first)
                status = struct.unpack("<I", _read(p.stdout, 4))[0]
        except (OSError, EOFError, struct.error):
            _stop(p)
            raise RuntimeError("the Phonon voice could not be loaded: %s" % (self._errors() or "phonon_host gave no answer"))
        if status not in (1, 2):
            _stop(p)
            raise RuntimeError("the Phonon voice could not be loaded: %s" % (self._errors() or "no reason given"))
        self.proc, self.on_gpu = p, status == 2
        self.voice = self.language = self.temperature = None
        self.hold = None
        self.duration, self.duration_ok = 0.0, None

    def ensure(self):
        if self.proc is None or self.proc.poll() is not None:
            try:
                self._start()
            except RuntimeError:
                # 3.0: Fasih's runtime build could not start here (a processor or a virtual machine without AVX2, a
                # copy moved to another computer): OnjLouis's runtime takes over, now and from then on
                if not self.fallback or self.fallback == self.lib:
                    raise
                failed, self.lib, self.fallback = self.lib, self.fallback, None
                if self.on_fallback:
                    self.on_fallback(failed, self._errors())
                self._start()

    def _ask(self, cmd, payload):
        p = self.proc
        try:
            p.stdin.write(cmd + payload)
            p.stdin.flush()
            with _deadline(p, 30):
                return struct.unpack("<I", _read(p.stdout, 4))[0] == 1
        except (OSError, EOFError, struct.error):
            _stop(p)
            self.proc = None
            raise

    def _str(self, cmd, s):
        d = s.encode("utf-8")
        return self._ask(cmd, struct.pack("<I", len(d)) + d)

    def prepare(self, voice_name, language, temperature, warm=None, hold=None):
        """The voice, the language and the variation, sent only when they change (with the lock held). A new voice
        says a word first, unheard, so its first sentence starts as fast as the rest."""
        self.ensure()
        if language != self.language:
            if not self._str(b"L", language):
                raise RuntimeError("Phonon cannot read this language")
            self.language = language
        if voice_name != self.voice:
            if not self._str(b"V", voice_name):
                raise RuntimeError("this Phonon voice is not installed")
            self.voice = voice_name
            if warm:
                self._str(b"W", warm)
        if temperature != self.temperature and temperature is not None:
            self._ask(b"T", struct.pack("<f", temperature))
            self.temperature = temperature
        if hold is not None and hold != self.hold:
            self._ask(b"H", struct.pack("<I", 1 if hold else 0))
            self.hold = hold

    def set_duration(self, d):
        """3.0: the model's own speed (duration_delta; below 0 faster); False when the runtime has no such control."""
        if self.duration_ok is False:
            return False
        if d != self.duration:
            ok = self._ask(b"D", struct.pack("<f", d))
            if not ok:
                self.duration_ok = False
                return False
            self.duration, self.duration_ok = d, True
        return True

    def speak(self, text, tempo=1.0, pitch=1.0, gain=1.0, eq=(0.0, 0.0, 0.0), max_pause=0.3, cancel=None, ahead=0.0):
        """Yields 16-bit mono PCM blocks at 24 kHz (with the lock held by the caller's generator use); a set cancel event
        ends it at the host's next frame.

        2.23: the stop ('C') goes out from a watcher thread as soon as cancel is set. It used to go out only when the
        next block came, and none comes while the host holds the start of a sentence back, so a stop waited for that
        (a quarter to half a second at Rate boost) and the next thing NVDA said waited behind it. Both sides take a
        lock and nothing is sent once the reply has ended, so a late 'C' never stops the next sentence (the host also
        ignores a 'C' that comes while it is idle)."""
        data = text if isinstance(text, bytes) else text.encode("utf-8")       # bytes: Tiny-voca's sounds (3.2)
        if not data:
            return
        p = self.proc
        req = b"S" + struct.pack("<I", len(data)) + data + struct.pack("<7f", tempo, pitch, gain, eq[0], eq[1], eq[2], max_pause)
        if ahead > 0.05:
            # 3.0: the sound before this piece that is still to be heard: the start hold keeps back only the rest
            req = b"A" + struct.pack("<f", min(ahead, 30.0)) + req
        lock = threading.Lock()
        state = {"ended": False, "stopped": False}
        finished = threading.Event()

        def stop():
            with lock:
                if state["ended"] or state["stopped"]:
                    return
                state["stopped"] = True
                try:
                    p.stdin.write(b"C")
                    p.stdin.flush()
                except (OSError, ValueError):
                    pass                                # the host is gone: the read below says so

        def watch():
            while not finished.is_set():
                if cancel.wait(0.02):
                    stop()
                    return

        def end():
            with lock:
                state["ended"] = True

        try:
            p.stdin.write(req)
            p.stdin.flush()
            if cancel is not None:
                threading.Thread(target=watch, name="FasihPhononStop", daemon=True).start()
            while True:
                with _deadline(p, 30):
                    (n,) = struct.unpack("<I", _read(p.stdout, 4))
                    if n == 0:
                        end()
                        return
                    if n == 0xFFFFFFFF:
                        end()
                        raise RuntimeError("the Phonon voice could not read this text")
                    block = _read(p.stdout, 2 * n)
                if cancel is not None and cancel.is_set():
                    stop()
                elif not state["stopped"]:
                    yield block
        except (OSError, EOFError, struct.error, ValueError):
            _stop(p)
            self.proc = None
            raise RuntimeError("the Phonon voice stopped")
        finally:
            finished.set()
            if not state["ended"] and self.proc is p:
                # the caller stopped reading: the rest of this reply is stopped and read here, or the next sentence
                # would be answered with it
                try:
                    stop()
                    with _deadline(p, 5):
                        while True:
                            (n,) = struct.unpack("<I", _read(p.stdout, 4))
                            if n in (0, 0xFFFFFFFF):
                                break
                            _read(p.stdout, 2 * n)
                    end()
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
    """Within the block, the process must answer before `seconds` have passed, or it is stopped (a pipe read cannot be
    given a timeout on Windows)."""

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
    """phonon_host ships with Fasih (it is only a runner; it holds no voice)."""
    if os.environ.get("FASIH_PHONON_HOST"):            # tests: the Linux build
        return os.environ["FASIH_PHONON_HOST"]
    name = "phonon_host.exe" if os.name == "nt" else "phonon_host"
    for d in (module_dir, os.path.join(module_dir, "..", "..", "phonon_host")):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


def volume_gain(volume):
    """NVDA's volume -> linear gain on the curve Fasih's voices follow (neural.volume_gain, the same curve)."""
    v = max(0.0, min(100.0, float(volume)))
    return 0.25 + 0.015 * v if v < 50 else v / 50.0


WARM = {"ar": "نَعَمْ", "en": "Yes", "fr": "Oui", "de": "Ja", "es": "Sí", "pt": "Sim", "it": "Sì", "nl": "Ja",
        "pl": "Tak", "sv": "Ja", "no": "Ja", "fi": "Kyllä", "hi": "हाँ", "ja": "はい", "ko": "네"}


class Engine:
    """The driver's handle: one host per model in use (an Arabic voice and its secondary voice can both be running),
    NVDA's rate/pitch/volume mapped to Fasih's, each voice matched to Fasih's own."""

    RAW = True          # the host levels and limits the sound itself: no output filter after it
    PAUSE_FOLLOWS_RATE = True   # the driver's pause between sentences shortens with the rate
    TAIL_MS = 0
    BOOST = 2.3         # Rate boost, as for Fasih's other voices
    PAUSE = 0.30        # the longest pause inside a sentence at rate 50, as Fasih's voices make it (seconds)

    # 3.0: what the model's own speed control gives: speech about a tenth faster at duration_delta -0.3 (measured on
    # Bilal; -0.6 was no faster and is less sure), used from this speed up, the rest left to Sonic
    DURATION = -0.3
    DURATION_GAIN = 1.1
    DURATION_FROM = 1.3
    CACHE_LETTERS = 20             # 3.0: texts this short are kept once made ("زر", "رابط", a letter, a menu item)
    CACHE_BYTES = 16 * 1024 * 1024
    def short_first(self):
        """3.0: the driver sends the first clause of a long piece on its own, so it starts sooner (with "Wait before
        speaking", the next clause is made while it is heard)."""
        return True

    def whole_pieces(self):
        """3.0: "Wait before speaking": each piece is heard only once it is all made, so the driver gives clauses."""
        return bool(settings(self.base)["smooth_start"])

    def __init__(self, module_dir, base=None):
        self.module_dir = module_dir
        self.base = base or folder()
        self.hosts = {}
        self.hosts2 = {}
        self._cache = OrderedDict()
        self._cache_bytes = 0
        self._cache_lock = threading.Lock()
        self._calibrating = set()
        self._cal_lock = threading.Lock()
        self._snap_key = None
        self._snap = None

    def _state(self):
        """What is installed (runtime, models, each voice's language, calibrations), read again only when the manifest
        changes (every download and calibration rewrites it). 2.23: it was read and its folders listed several times
        for every sentence, about 10 ms each time before a Phonon voice could start."""
        try:
            st = os.stat(os.path.join(self.base, MANIFEST))
            key = (st.st_mtime_ns, st.st_size)
        except OSError:
            key = None
        if key is None or key != self._snap_key or self._snap is None:
            m = read_manifest(self.base)
            self._snap = {"m": m, "lib": runtime_library(self.base, m), "plain": plain_library(self.base, m),
                          "models": models(self.base, m),
                          "langs": {v: lang for v, _l, lang in voices(self.base)}}
            self._snap_key = key
        return self._snap

    def _lang_of(self, voice):
        return self._state()["langs"].get(voice)

    def _runtime_failed(self, lib, errors):
        """Fasih's runtime build did not start here: OnjLouis's is used from now on, and NVDA's log says why."""
        try:
            from logHandler import log
            log.warning("Fasih: Fasih's Phonon runtime build could not start here, OnjLouis's runtime is used: %s" % errors)
        except Exception:
            pass

        def mark(m):
            if isinstance(m.get("runtime"), dict):
                m["runtime"]["fast_failed"] = True
        try:
            update_manifest(self.base, mark)
        except Exception:
            pass

    background = False   # 3.0: the Convert text to audio window's engine: its helpers run below normal priority

    main = ""            # 3.2: the main voice when it is not an Arabic one (Persian, Urdu)

    def role(self, key, lang):
        """Whether a model is the main voice's: Fasih's Arabic voice, or the voice of a language written in Arabic letters
        when one is the main voice."""
        return key == parse(self.main)[0] if self.main else lang == "ar"

    def host(self, voice, second=False):
        """The voice's model's host; second: another copy of it, which makes the next piece of a long text."""
        if second:
            first = self.host(voice)
            key = parse(voice)[0]
            h = self.hosts2.get(key)
            if h is None or h.lib != first.lib or h.gpu != first.gpu:
                if h is not None:
                    h.close()
                for other in list(self.hosts2):
                    if other not in self.hosts:
                        self.hosts2.pop(other).close()
                h = self.hosts2[key] = Host(first.exe, first.lib, first.model_dir, first.lang, first.gpu)
                h.background = self.background
            return h
        snap = self._state()
        lib = snap["lib"]
        if not lib:
            raise RuntimeError("the Phonon runtime is not installed")
        key, _name = parse(voice)
        ms = snap["models"]
        if key not in ms:
            raise RuntimeError("this Phonon voice is not installed")
        lang = self._lang_of(voice) or (ms[key].get("languages") or ["en"])[0]
        gpu = bool(settings(self.base)["gpu"])
        if gpu and snap.get("plain"):
            # 3.0: the graphics card is reached only through OnjLouis's runtime (Vulkan); Fasih's build is CPU-only, so
            # with "use the graphics card" on, his is used, and Fasih's again when it is off
            lib = snap["plain"]
        h = self.hosts.get(key)
        if h is not None and h.lib != lib:
            self.hosts.pop(key).close()
            h = None
            if key in self.hosts2:
                self.hosts2.pop(key).close()
        if h is not None and h.gpu != gpu:
            self.hosts.pop(key).close()
            h = None
            if key in self.hosts2:
                self.hosts2.pop(key).close()
        if h is None:
            role = self.role(key, lang)
            for other in list(self.hosts):
                # one model per role in memory: the main voice's and the secondary voice's
                if self.role(other, self.hosts[other].lang) == role:
                    self.hosts.pop(other).close()
                    if other in self.hosts2:
                        self.hosts2.pop(other).close()
            exe = host_exe(self.module_dir)
            if not exe:
                raise RuntimeError("phonon_host is missing")
            model_dir = os.path.join(self.base, *ms[key]["dir"].split("/"))
            plain = snap.get("plain")
            h = self.hosts[key] = Host(exe, lib, model_dir, lang, gpu, fallback=plain if plain != lib else None,
                                       on_fallback=self._runtime_failed)
            h.background = self.background
        return h

    def calibration(self, voice):
        """{"gain_db", "pace", "eq"} of a voice, measured once; until then (it is measured in the background the first
        time the voice speaks), values that are near for most voices."""
        c = self._state()["m"]["cal"].get(voice)
        if isinstance(c, dict) and c.get("v") == CAL_VERSION:
            return c
        self._calibrate_later(voice)
        return {"gain_db": 0.0, "pace": 1.0, "eq": [0.0, 0.0, 0.0]}

    def _calibrate_later(self, voice):
        with self._cal_lock:
            if voice in self._calibrating:
                return
            self._calibrating.add(voice)
        threading.Thread(target=self._calibrate_bg, args=(voice,), name="FasihPhononCalibrate", daemon=True).start()

    def _calibrate_bg(self, voice):
        try:
            calibrate(self.base, self.module_dir, voice)
        except Exception:
            try:
                from logHandler import log
                log.debugWarning("Fasih: Phonon voice %s could not be measured" % voice, exc_info=True)
            except Exception:
                pass

    @classmethod
    def params(cls, rate, pitch, volume, boost, cal):
        """NVDA's 0..100 -> (tempo, pitch factor, gain, longest pause). The speed is that of Fasih's other voices at the
        same rate: 2 ** ((rate - 50) / 50), times 2.3 with Rate boost, times the voice's own measured pace."""
        speed = 2.0 ** ((rate - 50) / 50.0) * (cls.BOOST if boost else 1.0)
        tempo = max(0.4, min(7.5, speed * float(cal.get("pace", 1.0))))
        pm = max(0.6, min(1.6, 2.0 ** ((pitch - 50) / 120.0)))
        gain = volume_gain(volume) * 10.0 ** (float(cal.get("gain_db", 0.0)) / 20.0)
        return tempo, pm, min(gain, 15.0), max(0.06, cls.PAUSE / speed)

    def text_for(self, voice, text, lang, ends=True):
        s = settings(self.base)
        if lang == "ar":
            return prep_arabic(text, s["final_vowels"], ends)
        return re.sub("\\s+", " ", text).strip()

    def speak(self, voice, text, rate=50, pitch=50, volume=50, boost=False, cancel=None, ends=True, ahead=None):
        h = self.host(voice)
        job = self._job(h, voice, text, rate, pitch, volume, boost, ends)
        if job is not None:
            for block in self._run(h, job, cancel, ahead):
                yield block

    def speak_pieces(self, voice, pieces, rate=50, pitch=50, volume=50, boost=False, cancel=None, ends=True, ahead=None):
        """3.0: the pieces of a text, as (k, block): while piece k is spoken, piece k+1 is made by a second copy of the
        model, so the next sentence of a long text no longer waits for the model's start-up. Two pieces at most are
        made at once; with one piece, or the setting off, it is speak() piece after piece. ahead(): the seconds of sound
        already given to the player and not yet heard, so the start hold of a piece keeps back only what is missing."""
        last = len(pieces) - 1
        if len(pieces) < 2 or not settings(self.base)["overlap"]:
            for k, piece in enumerate(pieces):
                for block in self.speak(voice, piece, rate, pitch, volume, boost, cancel, ends and k == last, ahead):
                    yield k, block
            return
        import queue
        hosts = [self.host(voice), self.host(voice, second=True)]
        jobs = [self._job(hosts[k % 2], voice, piece, rate, pitch, volume, boost, ends and k == last)
                for k, piece in enumerate(pieces)]
        stop = threading.Event()
        begun = [threading.Event() for _p in pieces]      # the listener has reached piece k: piece k+1 may be made
        qs = [queue.Queue() for _p in pieces]
        done = threading.Event()

        def mirror():                                     # a stop from NVDA stops both copies
            while not done.is_set():
                if cancel is not None and cancel.wait(0.02):
                    stop.set()
                    return
                if cancel is None and done.wait(0.05):
                    return

        def make(which):
            for k in range(which, len(pieces), 2):
                if k:
                    while not begun[k - 1].wait(0.05):
                        if stop.is_set():
                            return
                if stop.is_set():
                    return
                try:
                    if jobs[k] is not None:
                        for block in self._run(hosts[which], jobs[k], stop):
                            qs[k].put(block)
                except Exception as e:
                    qs[k].put(e)
                finally:
                    qs[k].put(None)

        threading.Thread(target=mirror, name="FasihPhononStopBoth", daemon=True).start()
        makers = [threading.Thread(target=make, args=(w,), name="FasihPhononMake%d" % w, daemon=True) for w in (0, 1)]
        for t in makers:
            t.start()
        try:
            for k in range(len(pieces)):
                begun[k].set()
                while True:
                    try:
                        block = qs[k].get(timeout=0.05)
                    except queue.Empty:
                        if stop.is_set():
                            return
                        continue
                    if block is None:
                        break
                    if isinstance(block, Exception):
                        raise block
                    if stop.is_set():
                        return
                    yield k, block
        finally:
            stop.set()
            done.set()
            for b in begun:
                b.set()

    def _job(self, h, voice, text, rate, pitch, volume, boost, ends):
        """What one piece is spoken with, or None when nothing is left of it to say."""
        lang = self._lang_of(voice) or h.lang
        s = settings(self.base)
        t = self.text_for(voice, text, lang, ends)
        if not t:
            return None
        if s["log_input"]:
            self._log_input(voice, t)
        cal = self.calibration(voice)
        tempo, pm, gain, maxp = self.params(rate, pitch, volume, boost, cal)
        temp = None if s["variation"] < 0 else s["variation"] / 100.0
        if temp is None:
            # 2.23: a letter or a short word, with the variation left as the model's: less of it. At the model's own
            # variation, how long it stays silent before the first sound is a matter of chance (0 to 5 frames, 80 ms of
            # speech each, made before anything can be heard); with less, it nearly always starts on the first frame
            # (measured: 4.0 frames on average before the first sound, 1.6 with this). A long sentence keeps the
            # model's own variation, which gives it its life.
            temp = SHORT_VARIATION if _letters(t) <= SHORT_LETTERS else self._model_temp(h)
        dur = self.DURATION if s["model_speed"] and tempo >= self.DURATION_FROM else 0.0
        return {"voice": parse(voice)[1], "lang": lang, "text": t, "temp": temp, "hold": bool(s["smooth_start"]),
                "tempo": tempo, "pitch": pm, "gain": gain, "eq": tuple(cal.get("eq", (0.0, 0.0, 0.0))), "pause": maxp,
                "dur": dur}

    def _run(self, h, job, cancel, ahead=None):
        """One piece on one host: from the cache when this short text was made before with the same settings."""
        key = None
        if _letters(job["text"]) <= self.CACHE_LETTERS:
            key = (job["voice"], job["lang"], job["text"], job["temp"], round(job["tempo"], 3), round(job["pitch"], 3),
                   round(job["gain"], 3), job["eq"], round(job["pause"], 3), job["dur"], h.lib)
            with self._cache_lock:
                got = self._cache.get(key)
                if got is not None:
                    self._cache.move_to_end(key)
            if got is not None:
                for block in got:
                    if cancel is not None and cancel.is_set():
                        return
                    yield block
                return
        kept, whole = [], True
        with h.lock:
            h.prepare(job["voice"], job["lang"], job["temp"], WARM.get(job["lang"]), hold=job["hold"])
            tempo = job["tempo"]
            if h.set_duration(job["dur"]) and job["dur"]:
                tempo = max(0.4, tempo / self.DURATION_GAIN)
            left = ahead() if (ahead is not None and job["hold"]) else 0.0
            for block in h.speak(job["text"], tempo, job["pitch"], job["gain"], job["eq"], job["pause"], cancel, left):
                if key is not None:
                    kept.append(block)
                yield block
            if cancel is not None and cancel.is_set():
                whole = False
        if key is not None and whole and kept:
            size = sum(len(b) for b in kept)
            with self._cache_lock:
                if key not in self._cache:
                    self._cache[key] = kept
                    self._cache_bytes += size
                    while self._cache_bytes > self.CACHE_BYTES and self._cache:
                        _k, old = self._cache.popitem(last=False)
                        self._cache_bytes -= sum(len(b) for b in old)

    def _model_temp(self, h):
        """The model's own variation (its config.json), sent back after a short text used less."""
        t = getattr(h, "model_temp", None)
        if t is None:
            t = 0.8
            try:
                with open(os.path.join(h.model_dir, "config.json"), encoding="utf-8") as f:
                    c = json.load(f)
                v = c.get("temp", c.get("temperature", 0.8))
                if isinstance(v, (int, float)) and 0 <= v <= 2:
                    t = float(v)
            except (OSError, ValueError, AttributeError):
                pass
            h.model_temp = t
        return t

    def _log_input(self, voice, text):
        try:
            from logHandler import log
            key = parse(voice)[0]
            tok = os.path.join(self.base, *models(self.base)[key]["dir"].split("/"), "tokenizer.json")
            log.info("Fasih Phonon (%s): %s\n  pieces: %s" % (voice, text, " | ".join(pieces(tok, text))))
        except Exception:
            pass

    def sample_rate(self, voice):
        return RATE

    def close(self):
        for h in list(self.hosts.values()) + list(self.hosts2.values()):
            # 3.0: not in the middle of a request from the speech thread, unless it holds on for more than a second
            got = h.lock.acquire(timeout=1.0)
            try:
                h.close()
            finally:
                if got:
                    h.lock.release()
        self.hosts = {}
        self.hosts2 = {}
        with self._cache_lock:
            self._cache.clear()
            self._cache_bytes = 0


def _measure(host, text, eq=(0.0, 0.0, 0.0), gain=1.0):
    pcm = b"".join(host.speak(text, 1.0, 1.0, gain, eq, 0.25))
    n = len(pcm) // 2
    return [v / 32768.0 for v in struct.unpack("<%dh" % n, pcm[:2 * n])]


def calibrate(base, module_dir, voice, host=None):
    """Measures a voice on the calibration text of its language and saves what brings it to Fasih's voices: its gain,
    its pace (how much faster or slower it speaks at rate 50) and three tone corrections. A language Fasih has no voice
    of is matched in loudness and tone to Fasih's Arabic voices, and keeps its own pace."""
    key, name = parse(voice)
    m = read_manifest(base)
    ms = models(base, m)
    lib = runtime_library(base, m)
    if key not in ms or not lib:
        return None
    lang = (m["voices"].get(name) or {}).get("language") or (ms[key].get("languages") or ["en"])[0]
    ref = REFERENCE.get(lang) or REFERENCE.get("ar")
    if lang not in REFERENCE and ref:
        ref = dict(ref, speaking_s=None)              # loudness and tone of Fasih's Arabic voices; its own pace
    if not ref:
        return None
    text = CAL_TEXT.get(lang if lang in REFERENCE else "ar") if lang in CAL_TEXT else None
    own = host is None
    if own:
        exe = host_exe(module_dir)
        if not exe:
            return None
        host = Host(exe, lib, os.path.join(base, *ms[key]["dir"].split("/")), lang, False)
    try:
        with host.lock:
            host.prepare(name, lang, 0.0)              # no variation: the same take every time it is measured
            if text is None:
                # a language with no calibration text: its own pace is kept, loudness and tone are measured on a short
                # line of its own
                text = {"de": "Der Junge ging heute Morgen zur Schule und las ein neues Buch über die Geschichte alter Städte.",
                        "es": "El niño fue a la escuela esta mañana y leyó un libro nuevo sobre la historia de las ciudades antiguas.",
                        "pt": "O menino foi à escola hoje de manhã e leu um livro novo sobre a história das cidades antigas.",
                        "it": "Il ragazzo è andato a scuola stamattina e ha letto un libro nuovo sulla storia delle città antiche."}.get(lang)
                if text is None:
                    text = CAL_TEXT["en"] if lang not in ("ja", "ko", "hi") else {"ja": "おはようございます。今日はとても良い天気です。",
                                                                               "ko": "안녕하세요. 오늘은 날씨가 아주 좋습니다.",
                                                                               "hi": "नमस्ते। आज मौसम बहुत अच्छा है।"}[lang]
                same_text = False
            else:
                same_text = True
            if lang == "ar":
                text = prep_arabic(text, True)
            x = _measure(host, text)
            if not x:
                return None
            # tone: only a voice clearly out of line with Fasih's is corrected (boomy, dull, harsh), and only by what
            # lies beyond the tolerance, so each voice keeps its own character; a voice of the other gender than the
            # reference is given more room
            gender = (m["voices"].get(name) or {}).get("gender")
            tol = TONE_TOLERANCE if not gender or gender == ref.get("gender") else TONE_TOLERANCE_OTHER
            eq = [0.0, 0.0, 0.0]
            for _round in range(2):                   # two rounds: a shelf moves the other bands a little
                b = bands(x)
                moved = False
                for i in range(3):
                    d = ref["bands"][i] - b[i]          # measured with the corrections so far
                    excess = d - tol if d > tol else d + tol if d < -tol else 0.0
                    if excess:
                        eq[i] = max(-TONE_MAX, min(TONE_MAX_UP, eq[i] + 0.8 * excess))
                        moved = True
                if not moved:
                    break
                x = _measure(host, text, tuple(eq))
            loud = lufs(x)
            pace = 1.0
            if same_text and ref.get("speaking_s"):
                pace = max(0.7, min(1.45, speaking_seconds(x) / ref["speaking_s"]))
    finally:
        if own:
            host.close()
    cal = {"v": CAL_VERSION, "gain_db": round(max(-18.0, min(18.0, ref["lufs"] - loud)), 2), "pace": round(pace, 3),
           "eq": [round(e, 2) for e in eq]}
    update_manifest(base, lambda mm: mm["cal"].__setitem__(voice, cal))
    return cal
