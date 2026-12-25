# -*- coding: utf-8 -*-
"""Optional Tiny-voca voices (3.2): very small speech models (6 to 42 MB) that people publish on Hugging Face, in the
form of Muhammed Nazeem's Tiny-voca (github.com/n4ze3m/tiny-voca, Apache 2.0).

Fasih ships none of them. Fasih menu > Tiny-voca voices lists every one Fasih can read, and what has been published
since, and downloads only what the user checks, into the NVDA settings folder (Fasih-config\\tinyvoca). They run in
tiny_host, a separate program, never inside NVDA, with the onnxruntime the Neural voices use. A voice id is
"tinyvoca:<model>:<voice>". Arabic ones are Fasih voices and read Fasih's own diacritics (tinyvoca_text); the others are
secondary voices, whose text eSpeak NG (NVDA's own copy) turns into sounds.

Every voice is as loud, as fast at the same rate, and of the same tone as Fasih's own: the tested models come with their
measurements, any other is measured the first time it speaks.

Riad Assoum (رياض أَسُّوم)."""

import json
import math
import os
import struct
import subprocess
import threading
import time

try:
    from . import neural, phonon, tinyvoca_text as tt
except ImportError:                                  # loaded on its own by the Fasih menu's window
    import importlib.util as _iu

    def _beside(name):
        spec = _iu.spec_from_file_location("fasih_tv_" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
        mod = _iu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    neural, phonon, tt = _beside("neural"), _beside("phonon"), _beside("tinyvoca_text")

PREFIX = "tinyvoca:"
RATE = 24000
MANIFEST = "tinyvoca.json"
CAL_VERSION = 1
MODEL_SPEED_MAX = 1.4        # how much faster the model itself is ever asked to speak; Sonic does the rest
# The model counts time in steps of 10.7 ms: asked to hurry, it rounds a short haraka down to almost nothing. So it keeps its own
# pace, and Sonic speeds it up, until the speed is so high that whole sounds would be dropped (letters misheard over 4 voices, the
# model hurrying / keeping its pace / WSOLA: 7.1% / 3.7% at 1.4 times, 18.6 / 14.6 / 20.7 at 2.3, 49.7 / 56.9 / 63.9 at 3.2)
MODEL_KEEPS_PACE = 2.4
MODEL_HURRIES = 3.0
MODEL_SPEED_MIN = 0.75

# languages for which a text is measured (the others are measured on a line of eSpeak's own reading of English names)
CAL_TEXT = dict(phonon.CAL_TEXT)
CAL_TEXT.update({
    "de": "Der Junge ging heute Morgen zur Schule und las ein neues Buch über die Geschichte alter Städte.",
    "es": "El niño fue a la escuela esta mañana y leyó un libro nuevo sobre la historia de las ciudades antiguas.",
    "pt": "O menino foi à escola hoje de manhã e leu um livro novo sobre a história das cidades antigas.",
    "tr": "Bugün hava çok güzel ve çocuklar bahçede oynuyor. Akşam eve dönüp yeni bir kitap okuyacaklar.",
    "ru": "Сегодня очень хорошая погода, и дети играют в саду. Вечером они вернутся домой и будут читать книгу.",
    "nl": "Het weer is vandaag erg mooi en de kinderen spelen in de tuin. Vanavond lezen ze samen een nieuw boek.",
    "da": "Vejret er meget smukt i dag, og børnene leger i haven. I aften læser de en ny bog sammen.",
    "sw": "Hali ya hewa ni nzuri sana leo, na watoto wanacheza bustanini. Jioni watasoma kitabu kipya.",
    "lg": "Leero obudde bulungi nnyo, era abaana bazannyira mu nnimiro. Akawungeezi bajja kusoma ekitabo.",
    "ms": "Cuaca hari ini sangat baik dan kanak-kanak bermain di taman. Malam ini mereka akan membaca buku baharu.",
    "si": "අද කාලගුණය ඉතා හොඳයි. ළමයි වත්තේ සෙල්ලම් කරති.",
    "zh": "今天天气很好，孩子们在花园里玩。晚上他们回家一起读一本新书。",
    "el": "Ο καιρός είναι πολύ όμορφος σήμερα και τα παιδιά παίζουν στον κήπο. Το βράδυ θα διαβάσουν ένα βιβλίο.",
    "uz": "Bugun havo juda yaxshi va bolalar bog'da o'ynashmoqda. Kechqurun ular yangi kitob o'qiydilar.",
    "fa": "امروز هوا خیلی خوب است و بچه‌ها در باغ بازی می‌کنند. شب آنها یک کتاب تازه می‌خوانند.",
    "ur": "آج موسم بہت اچھا ہے اور بچے باغ میں کھیل رہے ہیں۔ شام کو وہ ایک نئی کتاب پڑھیں گے۔",
    "hi": "आज मौसम बहुत अच्छा है और बच्चे बगीचे में खेल रहे हैं। शाम को वे एक नई किताब पढ़ेंगे।",
})
# eSpeak's name of a language, where it is not the language's own code (Luganda has no voice of its own: Swahili's
# spelling is the nearest, and the sounds are then the model's own)
ESPEAK = {"en": "en-us", "zh": "cmn", "es": "es-419", "lg": "sw"}


def folder(config_path=None):
    if config_path is None:
        try:
            import globalVars
            config_path = globalVars.appArgs.configPath
        except Exception:
            config_path = os.path.expanduser("~")
    return os.path.join(config_path, "Fasih-config", "tinyvoca")


def neural_folder(base):
    """The Neural voices' folder, beside this one: its onnxruntime is used here too."""
    return os.path.join(os.path.dirname(os.path.normpath(base)), "neural")


_catalog = {}


def catalogue():
    """The models Fasih was tested with (tinyvoca_catalog.json): [entry]."""
    if "models" not in _catalog:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tinyvoca_catalog.json"), encoding="utf-8") as f:
                _catalog["models"] = json.load(f)["models"]
        except (OSError, ValueError, KeyError):
            _catalog["models"] = []
    return _catalog["models"]


_mlock = threading.Lock()


def read_manifest(base):
    """What is installed: {"models": {key: entry}, "cal": {voice id: {...}}}."""
    try:
        with open(os.path.join(base, MANIFEST), encoding="utf-8") as f:
            m = json.load(f)
        if not isinstance(m, dict):
            m = {}
    except (OSError, ValueError):
        m = {}
    for k in ("models", "cal"):
        if not isinstance(m.get(k), dict):
            m[k] = {}
    return m


def update_manifest(base, fn):
    with _mlock:
        m = read_manifest(base)
        fn(m)
        os.makedirs(base, exist_ok=True)
        tmp = os.path.join(base, MANIFEST + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(base, MANIFEST))
        return m


def model_path(base, key):
    return os.path.join(base, "models", key + ".onnx")


def runtime_library(base):
    """onnxruntime, as the Neural voices downloaded it (it serves both), or None."""
    nb = neural_folder(base)
    try:
        return neural.runtime_library(nb, neural.read_manifest(nb))
    except Exception:
        return None


def models(base, m=None):
    """{key: entry} of the installed models whose file is there."""
    m = m or read_manifest(base)
    return {k: e for k, e in m["models"].items()
            if isinstance(e, dict) and e.get("symbols") and e.get("voices") and os.path.isfile(model_path(base, k))}


# Tiny-voca voices > Settings
SETTINGS = {"dialects": True,        # Egyptian, Levantine and Saudi voices read by their dialect's rules
            "harakat": "own",        # what vowels their words: the dialect's lists ("own"), then the diacritizer ("both"), or it alone
            "bilingual": True,       # a bilingual Arabic voice reads English itself
            "liveliness": 100}       # per cent: how much the voice rises and falls


def settings(base, m=None):
    got = (m if m is not None else read_manifest(base)).get("settings")
    out = dict(SETTINGS)
    for k, v in (got if isinstance(got, dict) else {}).items():
        if k in out and type(v) is type(out[k]):
            out[k] = v
    if out["harakat"] not in ("own", "both", "diacritizer"):
        out["harakat"] = "own"
    out["liveliness"] = max(0, min(200, out["liveliness"]))
    return out


def bilingual(entry):
    """An Arabic model that has the sounds of English beside its own."""
    sy = entry.get("symbols") or []
    return front_end(entry) == "ar" and all(x in sy for x in ("ɹ", "æ", "ɪ", "p"))


def dialect(entry):
    """The Arabic dialect a model speaks ("arz", "apc", "ars"), whose own rules its voices read by; None for Modern Standard."""
    d = entry.get("dialect")
    if d is None:                                    # a model installed before its dialect was written in the list
        d = next((e.get("dialect") for e in catalogue() if e["key"] == entry.get("key")), None)
    return d if d in tt.DIALECTS else None


# the digits of Persian, Urdu and Arabic, as eSpeak reads them in every language
_DIGITS = {ord(c): str(k % 10) for k, c in enumerate("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩")}


def primary_language(code):
    return str(code or "").lower().replace("_", "-").split("-")[0]


def front_end(entry):
    """How a model's text becomes its sounds: "ar" (Fasih's rules), "uz" (the letters), "zh" (pinyin) or "espeak"; None
    when Fasih cannot read for it."""
    lang = primary_language(entry.get("language"))
    sy = entry.get("symbols") or []
    if tt.BOS not in sy or tt.EOS not in sy:
        return None
    if lang == "ar":
        return "ar" if "ʕ" in sy and "ħ" in sy else None
    if lang == "uz":
        return "uz"
    if lang == "zh":
        return "zh" if any(x in sy for x in ("a1", "zh/a1")) else None
    if lang == "ja" or not lang:
        return None
    return "espeak" if any(x in sy for x in ("a", "aː", "ɑː", "ɐ")) else None


def espeak(base):
    """(library, folder holding espeak-ng-data): NVDA's own copy, which has every language, or the downloaded one."""
    if os.environ.get("FASIH_TEST_ESPEAK"):          # tests: library|folder
        return tuple(os.environ["FASIH_TEST_ESPEAK"].split("|"))
    nb = neural_folder(base)
    got = neural.nvda_espeak(nb)
    if got:
        return got
    e = neural.read_manifest(nb).get("espeak") or {}
    lib = os.path.join(nb, *e.get("library", "espeak/espeak-ng.dll").split("/"))
    return (lib, os.path.join(nb, *e.get("folder", "espeak").split("/"))) if os.path.isfile(lib) else None


def espeak_reads(base, lang):
    """Whether that eSpeak has the language's dictionary (the downloaded copy keeps English only)."""
    got = espeak(base)
    name = primary_language(ESPEAK.get(lang, lang))
    return bool(got) and os.path.isfile(os.path.join(got[1], "espeak-ng-data", name + "_dict"))


try:
    import addonHandler
    addonHandler.initTranslation()          # NVDA's own _ does not know the add-on's texts
except Exception:
    pass


def _tr(table, key, other=""):
    """A name from one of the tables below in NVDA's language (as it is, outside NVDA)."""
    if key not in table:
        return other
    fn = globals().get("_") or getattr(__import__("builtins"), "_", None) or (lambda t: t)
    try:
        return table[key](fn)
    except Exception:
        return other


def voice_label(entry, v):
    """"Arabic 2.1, news, man" """
    who = _tr({"M": lambda _: _("man"), "F": lambda _: _("woman")}, v.get("gender"))
    style = _tr(STYLES, v.get("style", ""), v.get("style", ""))
    both = _tr({1: lambda _: _("bilingual")}, 1, "bilingual") if entry.get("title") and "Bilingual" not in entry["title"] and bilingual(entry) else ""
    return ", ".join(x for x in (v.get("name") or title(entry), style, who, both) if x)


def title(entry):
    t = entry.get("title", "")
    return t if entry.get("untested") else _tr(TITLES, t, t)


# what the models' authors call their voices, for the translators
STYLES = {
    "assistant": lambda _: _("assistant"), "news": lambda _: _("news"), "story": lambda _: _("story"), "promo": lambda _: _("promo"),
    "calm": lambda _: _("calm"), "brisk": lambda _: _("brisk"), "second": lambda _: _("second voice"), "third": lambda _: _("third voice"),
    "neutral": lambda _: _("neutral"), "conversation": lambda _: _("conversation"), "happy": lambda _: _("happy"), "sad": lambda _: _("sad"),
    "anger": lambda _: _("angry"), "fear": lambda _: _("afraid"), "surprise": lambda _: _("surprised"), "disgust": lambda _: _("disgusted"),
}


# the titles in Fasih's list of models
TITLES = {
    "Arabic 2.1": lambda _: _("Arabic 2.1"),
    "Arabic 2.1 Prime": lambda _: _("Arabic 2.1 Prime"),
    "Arabic Narrators": lambda _: _("Arabic Narrators"),
    "Arabic 1": lambda _: _("Arabic 1"),
    "Arabic MSA": lambda _: _("Arabic MSA"),
    "Arabic Beta": lambda _: _("Arabic Beta"),
    "Arabic Saudi": lambda _: _("Arabic Saudi"),
    "Arabic Bilingual": lambda _: _("Arabic Bilingual"),
    "Saudi Bilingual": lambda _: _("Saudi Bilingual"),
    "Saudi Neural": lambda _: _("Saudi Neural"),
    "Levantine Neural": lambda _: _("Levantine Neural"),
    "Egyptian Neural": lambda _: _("Egyptian Neural"),
    "English": lambda _: _("English"),
    "English 8 voices": lambda _: _("English 8 voices"),
    "English HD": lambda _: _("English HD"),
    "English Kenosis": lambda _: _("English Kenosis"),
    "French 5 voices": lambda _: _("French 5 voices"),
    "French 5 voices, small": lambda _: _("French 5 voices, small"),
    "French": lambda _: _("French"),
    "German 4 voices": lambda _: _("German 4 voices"),
    "German 32 voices": lambda _: _("German 32 voices"),
    "Spanish": lambda _: _("Spanish"),
    "Portuguese (Brazil)": lambda _: _("Portuguese (Brazil)"),
    "Portuguese (Brazil) 2": lambda _: _("Portuguese (Brazil) 2"),
    "Portuguese (Portugal)": lambda _: _("Portuguese (Portugal)"),
    "Turkish": lambda _: _("Turkish"),
    "Russian": lambda _: _("Russian"),
    "Dutch": lambda _: _("Dutch"),
    "Danish": lambda _: _("Danish"),
    "Swahili": lambda _: _("Swahili"),
    "Malay": lambda _: _("Malay"),
    "Sinhala": lambda _: _("Sinhala"),
    "Luganda": lambda _: _("Luganda"),
    "Chinese": lambda _: _("Chinese"),
    "Greek": lambda _: _("Greek"),
    "Uzbek": lambda _: _("Uzbek"),
    "Persian": lambda _: _("Persian"),
    "Urdu": lambda _: _("Urdu"),
    "Hindi": lambda _: _("Hindi"),
}


def voices(base):
    """[(id, label, language)] of the installed voices that can speak now."""
    m = read_manifest(base)
    if not m["models"] or not runtime_library(base):
        return []
    out = []
    order = {e["key"]: i for i, e in enumerate(catalogue())}
    for key, e in sorted(models(base, m).items(), key=lambda kv: (order.get(kv[0], 999), kv[0])):
        fe, lang = front_end(e), primary_language(e.get("language"))
        if not fe or (fe in ("espeak", "zh") and not espeak_reads(base, lang)):
            continue
        for v in e["voices"]:
            out.append(("%s%s:%s" % (PREFIX, key, v["id"]), voice_label(e, v), lang))
    return out


def is_tinyvoca(voice):
    return isinstance(voice, str) and voice.startswith(PREFIX)


def parse(voice):
    """"tinyvoca:ar21:sm3" -> ("ar21", "sm3")"""
    model, _sep, name = (voice[len(PREFIX):] if is_tinyvoca(voice) else voice).partition(":")
    return model, name


def host_exe(module_dir):
    if os.environ.get("FASIH_TINY_HOST"):              # tests: the Linux build
        return os.environ["FASIH_TINY_HOST"]
    name = "tiny_host.exe" if os.name == "nt" else "tiny_host"
    for d in (module_dir, os.path.join(module_dir, "..", "..", "tiny_host")):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


class Host(phonon.Host):
    """One tiny_host process for a model; it answers as phonon_host does, so stopping and reading are phonon's."""

    def __init__(self, exe, lib, base, entry):
        super().__init__(exe, lib, model_path(base, entry["key"]), primary_language(entry.get("language")))
        self.base, self.entry = base, entry
        self.fe = front_end(entry)
        self.sy = tt.Symbols(entry["symbols"]).language(self.lang)
        self.numbers = {v["id"]: int(v["n"]) for v in entry["voices"]}
        self.dialect, self.options = dialect(entry), dict(SETTINGS)
        self.bilingual = bilingual(entry)
        self.latin = None

    def _start(self):
        flags = 0x08000000 if os.name == "nt" else 0          # CREATE_NO_WINDOW
        self.err_path = os.path.join(self.base, "tiny_host.log")
        try:
            err = open(self.err_path, "w", encoding="utf-8")
        except OSError:
            err = subprocess.DEVNULL
        cores = os.cpu_count() or 2
        threads = 1 if self.background else min(cores, max(2, min(4, cores // 2)))
        cmd = [os.path.normpath(self.exe), os.path.normpath(self.lib), os.path.normpath(self.model_dir), str(threads),
               "1" if self.background else "0"]
        self.latin = None
        if self.fe in ("espeak", "zh") or self.bilingual:
            e = espeak(self.base)
            if e:
                cmd += [os.path.normpath(e[0]), os.path.normpath(e[1]), "en-us" if self.bilingual else
                        ESPEAK.get(self.entry.get("language"), self.entry.get("language"))]
                self.latin = "en-us"
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, creationflags=flags, bufsize=0)
        finally:
            if err is not subprocess.DEVNULL:
                err.close()
        if not self.background:
            try:
                from .arabic import win_speed
                win_speed.process(p)
            except Exception:
                pass
        try:
            with phonon._deadline(p, 60):
                status = struct.unpack("<I", phonon._read(p.stdout, 4))[0]
        except (OSError, EOFError, struct.error):
            phonon._stop(p)
            raise RuntimeError("the Tiny-voca voice could not be loaded: %s" % (self._errors() or "tiny_host gave no answer"))
        if status == 2 and self.bilingual:
            self.latin = None                        # no eSpeak: its Arabic still speaks
        elif status != 1:
            phonon._stop(p)
            raise RuntimeError("the Tiny-voca voice could not be loaded: %s" % (self._errors() or "no reason given"))
        self.proc = p
        # a first short run, unheard: it readies the model, and if the model cannot run on this computer it is known now,
        # while another voice can still read in its place, not in the middle of what the user is listening to
        for _block in self.speak(payload([1, 2, 1], [0, 0, 0], 0, 1.0, 0.0)):
            pass

    def _sounds(self, cmd, text):
        data = text.encode("utf-8")[:16000]
        p = self.proc
        try:
            p.stdin.write(cmd + struct.pack("<I", len(data)) + data)
            p.stdin.flush()
            with phonon._deadline(p, 15):
                (n,) = struct.unpack("<I", phonon._read(p.stdout, 4))
                return "" if n == 0xFFFFFFFF else phonon._read(p.stdout, n).decode("utf-8", "replace") if n else ""
        except (OSError, EOFError, struct.error):
            phonon._stop(p)
            self.proc = None
            raise RuntimeError("the Tiny-voca voice stopped")

    def _latin(self, text):
        """English (or French, for a voice that has it) in an Arabic bilingual voice: its words' sounds."""
        lang = "fr" if "œ̃" in self.sy.id and tt.is_french(text) and espeak_reads(self.base, "fr") else "en-us"
        if lang != self.latin:
            data = lang.encode("ascii")
            self.proc.stdin.write(b"V" + struct.pack("<I", len(data)) + data)
            self.latin = lang
        return tt.ipa_words(self._sounds(b"P", text))

    def pieces(self, text):
        """A text's words and marks, in sounds (with the lock held: other languages are read by eSpeak in the host)."""
        if self.fe == "ar":
            d = self.dialect if self.options["dialects"] else None
            if not (self.bilingual and self.latin):
                return tt.arabic_pieces(text, d)
            out = []
            for latin, bit in tt.bilingual_runs(text):
                if latin:
                    out += [("latin", w) for w in tt.join_article(out, self._latin(bit))]
                else:
                    out += tt.arabic_pieces(bit, d)
            return out
        if self.fe == "uz":
            return tt.uzbek_pieces(text)
        out = []
        for clause, mark in tt.clauses(text.translate(_DIGITS)):
            if self.fe == "zh":
                # Latin words by the English sounds a Chinese model has beside its own, the rest by its pinyin
                for latin, bit in tt.latin_runs(clause):
                    if latin and self.sy.english:
                        out += [("symbols", w) for w in (self.sy.english_word(x) for x in tt.ipa_words(self._sounds(b"P", bit))) if w]
                    else:
                        out += [("symbols", w) for w in (tt.chinese_word(x, self.sy) for x in tt.pinyin(self._sounds(b"N", bit))) if w]
            else:
                out += [("word", w) for w in tt.ipa_words(self._sounds(b"P", clause))]
            if mark:
                out.append(("mark", mark))
        return out


class Engine(phonon.Engine):
    """The driver's handle, as Phonon's: one host per model in use."""

    def __init__(self, module_dir, base=None):
        super().__init__(module_dir, base or folder())
        self._words = {}
        self._timer = None

    def whole_pieces(self):
        return False

    def _state(self):
        try:
            st = os.stat(os.path.join(self.base, MANIFEST))
            key = (st.st_mtime_ns, st.st_size)
        except OSError:
            key = None
        if key is None or key != self._snap_key or self._snap is None:
            m = read_manifest(self.base)
            self._snap = {"m": m, "lib": runtime_library(self.base), "models": models(self.base, m)}
            self._snap_key = key
        return self._snap

    def _lang_of(self, voice):
        e = self._state()["models"].get(parse(voice)[0])
        return primary_language(e.get("language")) if e else None

    def host(self, voice, second=False):
        snap = self._state()
        if not snap["lib"]:
            self._snap = None
            raise RuntimeError("onnxruntime is not installed")
        key, name = parse(voice)
        e = snap["models"].get(key)
        if e is None or not any(v["id"] == name for v in e["voices"]):
            raise RuntimeError("this Tiny-voca voice is not installed")
        h = self.hosts.get(key)
        if h is not None and h.entry.get("sha256") != e.get("sha256"):
            self._let_go(self.hosts.pop(key))
            h = None
        if h is None:
            exe = host_exe(self.module_dir)
            if not exe:
                raise RuntimeError("tiny_host is missing")
            h = self.hosts[key] = Host(exe, snap["lib"], self.base, dict(e, key=key))
            h.background = self.background
        h.options = settings(self.base, snap["m"])
        h.used = time.monotonic()
        if len(self.hosts) > 1:
            self._tidy()
        return h

    # The main voice's model and the secondary voice's stay in memory. Others that spoke a moment ago stay too, for as long as
    # Fasih's own voices do (going back to one is then instant; loading a model takes about half a second, and it holds
    # 50 to 60 MB), but never more than a few.
    KEPT = 60.0
    KEEP = 4

    def _tidy(self):
        now, newest, old = time.monotonic(), set(), []
        try:
            order = sorted(self.hosts.items(), key=lambda x: -x[1].used)
        except RuntimeError:                              # changed meanwhile: at the next sentence
            return
        for key, h in order:
            role = self.role(key, h.lang)
            if role not in newest:
                newest.add(role)
            else:
                old.append((key, h))
        for k, (key, h) in enumerate(old):
            if now - h.used >= self.KEPT or k >= self.KEEP - 1:
                if self.hosts.pop(key, None) is h:
                    self._let_go(h)
        if any(key in self.hosts for key, _h in old) and self._timer is None:
            self._timer = threading.Timer(self.KEPT / 2, self._tick)
            self._timer.daemon = True
            self._timer.start()

    def _tick(self):
        self._timer = None
        if self.hosts:
            self._tidy()

    @staticmethod
    def _let_go(h):
        """Closes a model's helper on a thread of its own: the speech thread never waits for it to end."""
        def close():
            with h.lock:
                h.close()
        threading.Thread(target=close, name="FasihTinyClose", daemon=True).start()

    def calibration(self, voice):
        key, name = parse(voice)
        snap = self._state()
        v = next((v for v in (snap["models"].get(key) or {}).get("voices", []) if v["id"] == name), None)
        c = (v or {}).get("cal") or snap["m"]["cal"].get(voice)
        if isinstance(c, dict) and c.get("v") == CAL_VERSION:
            return c
        self._calibrate_later(voice)
        return {"gain_db": 0.0, "pace": 1.0, "eq": [0.0, 0.0, 0.0]}

    def _calibrate_bg(self, voice):
        try:
            calibrate(self.base, self.module_dir, voice)
        except Exception:
            try:
                from logHandler import log
                log.debugWarning("Fasih: Tiny-voca voice %s could not be measured" % voice, exc_info=True)
            except Exception:
                pass

    def role(self, key, lang):
        return key == parse(self.main)[0] if self.main else lang == "ar"

    def reading(self, voice):
        """How the driver is to prepare Arabic text for this voice, or None when it is not an Arabic one:
        {"dialect", "harakat": "own", "both" or "diacritizer", "bilingual"}."""
        snap = self._state()
        e = snap["models"].get(parse(voice)[0])
        if e is None or front_end(e) != "ar":
            return None
        o = settings(self.base, snap["m"])
        d = dialect(e) if o["dialects"] else None
        return {"dialect": d, "harakat": o["harakat"] if d else "diacritizer", "bilingual": o["bilingual"] and bilingual(e)}

    @staticmethod
    def fit(typed, given, reading, pausal=True):
        """Fasih's prepared text made ready for the voice: every haraka the user typed is there, and in a dialect, the words
        its own lists have lose the diacritizer's."""
        d = reading["dialect"]
        plain = None
        if d:
            plain = tt.known(d) if reading["harakat"] != "diacritizer" else tt.in_lexicon(d)
        return tt.with_typed(typed, given, pausal, plain)

    def _job(self, h, voice, text, rate, pitch, volume, boost, ends):
        text = text.strip()
        if not text:
            return None
        cal = self.calibration(voice)
        tempo, pm, gain, maxp = self.params(rate, pitch, volume, boost, cal)
        return {"voice": parse(voice)[1], "text": text, "tempo": tempo, "pitch": pm, "gain": gain,
                "eq": tuple(cal.get("eq", (0.0, 0.0, 0.0))), "pause": maxp, "ends": bool(ends),
                "dialect": bool(h.dialect and h.options["dialects"]), "range": h.options["liveliness"] / 100.0}

    def _run(self, h, job, cancel, ahead=None):
        key = None
        if phonon._letters(job["text"]) <= self.CACHE_LETTERS:
            key = (h.entry["key"], h.entry.get("sha256")) + tuple(round(v, 3) if isinstance(v, float) else v for v in job.values())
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
            h.ensure()
            for block in say(h, job, cancel):
                if key is not None:
                    kept.append(block)
                yield block
            if cancel is not None and cancel.is_set():
                whole = False
        if key is not None and whole and kept:
            with self._cache_lock:
                if key not in self._cache:
                    self._cache[key] = kept
                    self._cache_bytes += sum(len(b) for b in kept)
                    while self._cache_bytes > self.CACHE_BYTES and self._cache:
                        _k, old = self._cache.popitem(last=False)
                        self._cache_bytes -= sum(len(b) for b in old)

    def text_for(self, voice, text, lang, ends=True):
        return text


def payload(ids, stress, voice, speed, pitch_shift, pitch_range=1.0):
    n = len(ids)
    return struct.pack("<i%di%dii3f" % (n, n), n, *ids, *stress, voice, speed, pitch_shift, pitch_range)


def model_speed(tempo):
    """How fast the model speaks when the voice is to be `tempo` times its own pace; Sonic does what is left."""
    if tempo <= 1.0:
        return max(MODEL_SPEED_MIN, tempo)
    part = (tempo - MODEL_KEEPS_PACE) / (MODEL_HURRIES - MODEL_KEEPS_PACE)
    return 1.0 + (MODEL_SPEED_MAX - 1.0) * max(0.0, min(1.0, part))


def say(h, job, cancel=None):
    """Yields a job's sound (with the host's lock held and its process running)."""
    parts = tt.split_long(h.pieces(job["text"]))
    speed = model_speed(job["tempo"])
    shift, resample = (math.log(job["pitch"]), 1.0) if not h.entry.get("no_pitch") else (0.0, job["pitch"])
    for k, part in enumerate(parts):
        if cancel is not None and cancel.is_set():
            return
        ids, stress = tt.tokens(part, h.sy, h.fe == "ar", "." if job["ends"] and k == len(parts) - 1 else ",")
        if not ids or len(ids) > 512:
            continue
        for block in h.speak(payload(ids, stress, h.numbers.get(job["voice"], 0), speed, shift, job.get("range", 1.0)), job["tempo"] / speed, resample,
                             job["gain"], job["eq"], job["pause"], cancel):
            yield block


def calibrate(base, module_dir, voice, host=None):
    """Measures a voice and saves what brings it to Fasih's own voices (loudness, pace, tone), as Phonon's are. In a
    language Fasih has no voice of, the pace is that language's usual one (SYLLABLES)."""
    key, name = parse(voice)
    m = read_manifest(base)
    e = models(base, m).get(key)
    lib = runtime_library(base)
    if not e or not lib:
        return None
    lang = primary_language(e.get("language"))
    info = next((v for v in e["voices"] if v["id"] == name), {})
    own = host is None
    if own:
        exe = host_exe(module_dir)
        if not exe:
            return None
        host = Host(exe, lib, base, dict(e, key=key))
        host.background = True
    try:
        with host.lock:
            host.ensure()
            cal = measure(host, name, lang, info.get("gender"))
    finally:
        if own:
            host.close()
    if cal:
        update_manifest(base, lambda mm: mm["cal"].__setitem__(voice, cal))
    return cal


# syllables a second at rate 50: languages whose syllables are heavier are spoken with fewer of them
SYLLABLES = {"es": 6.9, "tr": 6.6, "ms": 6.6, "ru": 6.3, "pt": 6.3, "de": 5.8, "nl": 5.8, "da": 5.5, "zh": 5.0, "hi": 5.8, "ur": 5.8}
SYLLABLES_OTHER = 6.0


def measure(host, name, lang, gender=None):
    ref = phonon.REFERENCE.get(lang) or phonon.REFERENCE.get("ar")
    text = CAL_TEXT.get(lang) or CAL_TEXT["en"]
    if not ref:
        return None

    def take(eq):
        pcm = b"".join(say(host, {"voice": name, "text": text, "tempo": 1.0, "pitch": 1.0, "gain": 1.0, "eq": eq, "pause": 0.25, "ends": True}))
        n = len(pcm) // 2
        return [v / 32768.0 for v in struct.unpack("<%dh" % n, pcm[:2 * n])]
    x = take((0.0, 0.0, 0.0))
    if len(x) < RATE // 2:
        return None
    their = {"M": "male", "F": "female"}.get(gender)
    tol = phonon.TONE_TOLERANCE if not their or their == ref.get("gender") else phonon.TONE_TOLERANCE_OTHER
    eq = [0.0, 0.0, 0.0]
    for _round in range(2):
        b = phonon.bands(x)
        moved = False
        for i in range(3):
            d = ref["bands"][i] - b[i]
            excess = d - tol if d > tol else d + tol if d < -tol else 0.0
            if excess:
                eq[i] = max(-phonon.TONE_MAX, min(phonon.TONE_MAX_UP, eq[i] + 0.8 * excess))
                moved = True
        if not moved:
            break
        x = take(tuple(eq))
    pace = 1.0
    if lang in phonon.REFERENCE and ref.get("speaking_s"):
        pace = max(0.6, min(2.0, phonon.speaking_seconds(x) / ref["speaking_s"]))
    else:
        # no voice of Fasih's to compare with: the language's usual speed, beside Fasih's Arabic (6.8), English and French
        n, sec = tt.syllables(host.pieces(text)), phonon.speaking_seconds(x)
        if n >= 10 and sec > 0.5:
            pace = max(0.6, min(1.8, SYLLABLES.get(lang, SYLLABLES_OTHER) * sec / n))
    return {"v": CAL_VERSION, "gain_db": round(max(-18.0, min(18.0, ref["lufs"] - phonon.lufs(x))), 2), "pace": round(pace, 3),
            "eq": [round(v, 2) for v in eq]}
