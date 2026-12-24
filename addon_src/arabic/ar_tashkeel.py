import time
# Fasih's version of ClaritySynth's ar_tashkeel.py (third_party/claritysynth, Riad Assoum), edited directly since Fasih 2.0;
# it includes the Rawi client (Rawi runs in rawi_host) and Fasih's fixes.
# -*- coding: utf-8 -*-
"""Arabic diacritization (tashkeel) backends for ClaritySynth.

Two engines are offered:

  * libtashkeel - the libtashkeel engine (compiled), fast and robust
  * rawi        - the Rawi ensemble ONNX diacritizer
  * off         - no automatic diacritization

CRITICAL: listing the backends must NEVER load them. NVDA builds the
synthesizer settings (and the Tashkeel combo box) on its main GUI thread
when the user presses Ctrl+NVDA+S. Loading a 25 MB compiled extension and
ONNX sessions there froze NVDA for many seconds and could take it down
entirely. So `available()` is a pure, static list, and a backend is only
ever loaded lazily, off the GUI thread, the first time it is actually used
to speak.

libtashkeel and the Rawi model are bundled from the NabraTTS add-on by
"pbt", shared by Ilyas Dragonoid.
"""
import json
import os
import re
import threading
import unicodedata

def _import_data_paths():
    """Import the data_paths module whether we are loaded as part of the
    claritysynth package (normal NVDA) or as a loose module (tests)."""
    try:
        from . import data_paths as _dp
        return _dp
    except Exception:
        import os as _os, sys as _sys
        _d = _os.path.dirname(_os.path.abspath(__file__))
        if _d not in _sys.path:
            _sys.path.insert(0, _d)
        import data_paths as _dp
        return _dp



_here = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.join(_here, "lib")
_VOWELIZERS = os.path.join(_LIB, "vowelizers")


def _find_tashkeel_file(fname):
    """Locate a tashkeel model file, checking the persistent user data dir
    (downloads that survive updates) before the bundled locations."""
    cands = [os.path.join(_VOWELIZERS, fname), os.path.join(_LIB, "tts_arabic", "data", fname)]
    try:
        data_paths = _import_data_paths()
        for d in data_paths.search_dirs("vowelizers"):
            cands.append(os.path.join(d, fname))
        for d in data_paths.search_dirs(os.path.join("tts_arabic", "data")):
            cands.append(os.path.join(d, fname))
    except Exception:
        pass
    cands.append(os.path.join(_VOWELIZERS, fname))
    cands.append(os.path.join(_LIB, "tts_arabic", "data", fname))
    for c in cands:
        if os.path.exists(c):
            return c
    return None

BACKENDS = ("libtashkeel", "rawi", "rawi_barq", "shams", "catt", "catt_ed", "shakkelha", "shakkala", "off")
def _pick_default_backend():
    """CATT is the recommended default (bundled, high quality AND fast, never
    damages a sentence). Fall back to libtashkeel only if CATT's model file is
    somehow missing, so the add-on always has a working diacritizer."""
    try:
        if _find_tashkeel_file("catt_eo.onnx"):
            return "catt"
    except Exception:
        pass
    return "libtashkeel"


DEFAULT_BACKEND = _pick_default_backend()

_lock = threading.Lock()
_cache = {}          # backend id -> callable(text) -> str, or False if broken
_current = DEFAULT_BACKEND

_DIAC_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]|[\u0610-\u061A]"
                      r"|[\u06D6-\u06ED]")


def available():
    """The selectable backends. libtashkeel + rawi are always offered
    (bundled); CATT is offered only if its model file is present (it is an
    optional download). This does at most a cheap os.path.exists — it never
    imports an extension or starts an ONNX session, so it is safe to call
    while NVDA builds its settings dialog on the GUI thread."""
    out = ["libtashkeel", "rawi"]
    if _Shams.available():
        out.append("rawi_barq")    # Rawi + Barq: Rawi, with Barq's word wherever Rawi is unsure
        out.append("shams")
    try:
        if _find_tashkeel_file("catt_eo.onnx"):
            out.append("catt")
    except Exception:
        pass
    # CATT Encoder-Decoder: the higher-accuracy CATT model. It ships as TWO
    # files (encoder + decoder), so offer it only when BOTH are present.
    try:
        if (_find_tashkeel_file("catt_ed_encoder.onnx")
                and _find_tashkeel_file("catt_ed_decoder.onnx")):
            out.append("catt_ed")
    except Exception:
        pass
    # Shakkelha / Shakkala are optional neural diacritizer downloads
    try:
        if _find_tashkeel_file("shakkelha.onnx"):
            out.append("shakkelha")
        if _find_tashkeel_file("shakkala.onnx"):
            out.append("shakkala")
    except Exception:
        pass
    out.append("off")
    return out


def set_backend(name):
    global _current
    if name in BACKENDS:
        _current = name


def get_backend():
    return _current


def _strip(text):
    return _DIAC_RE.sub("", text)


_HAMZA_FORMS = "\u0621\u0622\u0623\u0624\u0625\u0626"   # ء آ أ إ ؤ ئ
_HAMZA_BASE = {
    "\u0622": "\u0627",   # آ -> ا
    "\u0623": "\u0627",   # أ -> ا
    "\u0625": "\u0627",   # إ -> ا
    "\u0624": "\u0648",   # ؤ -> و
    "\u0626": "\u064A",   # ئ -> ي
}


def _is_malformed_diacritization(orig_word, diac_word):
    """True when a diacritizer produced an impossible mark placement for a
    word — the tell-tale of CATT (and others) being fed too little context,
    which happens with single isolated words. Examples actually observed:
    ما -> مِاِ, هو -> هِوِ. In such cases a short vowel lands directly
    AFTER a bare alif (ا cannot carry a following short vowel), or a kasra
    lands on a final long waw. When detected we throw the diacritization away
    and let the phonemizer read the BARE word, which its own rules pronounce
    correctly. Conservative: only structurally impossible placements fire, so
    correct words are never touched."""
    if not diac_word:
        return False
    ALIF = "\u0627"
    WAW = "\u0648"
    YEH = "\u064A"
    DAMMA = "\u064F"
    KASRA = "\u0650"
    SHORT = "\u064E\u064F\u0650"
    for i, ch in enumerate(diac_word):
        nxt = diac_word[i + 1] if i + 1 < len(diac_word) else ""
        # a short vowel directly after a bare alif is impossible (مِاِ)
        if ch == ALIF and nxt and nxt in SHORT:
            return True
        # kasra on a waw — weak-letter mismatch (هِوِ)
        if ch == WAW and nxt == KASRA:
            return True
    # a final glide carrying a doubled/mismatched short vowel: هُوُ (damma on
    # the waw) or ...يِ (kasra on the yeh) — the word was mis-ended
    if len(diac_word) >= 2 and diac_word[-2] == WAW and diac_word[-1] == DAMMA:
        return True
    if len(diac_word) >= 2 and diac_word[-2] == YEH and diac_word[-1] == KASRA:
        return True
    return False


def _reject_malformed_words(original, diacritized):
    """Word-by-word: replace a malformed diacritized word with the ORIGINAL
    bare word so the phonemizer handles it. Aligned by whitespace; if word
    counts differ, the text is left unchanged."""
    if not original or not diacritized:
        return diacritized
    o = original.split(" ")
    d = diacritized.split(" ")
    if len(o) != len(d):
        return diacritized
    out = []
    for ow, dw in zip(o, d):
        out.append(ow if _is_malformed_diacritization(ow, dw) else dw)
    return " ".join(out)


def _fix_naa_pronoun(original, diacritized):
    """Fix the 1st-person-plural ـنا ending (بيتنا, صديقنا, كتابنا) when a
    diacritizer mistakes it for a tanween-bearing alif.

    Tanween-fath is written mark+alif (ـًا), which to a model can look like a
    word that ends in a bare alif. So a word whose ORIGINAL (undiacritized)
    form ends in ن+ا (nun + alif) sometimes comes back with a TANWEEN on the
    letter before the alif and the نـ swallowed — صديقنا read as صديقًا
    ('sadeeqan') or صديقٌ instead of صديقُنا ('sadeequnaa'). Every backend
    except Libtashkeel has shown this.

    The rule is safe and purely corrective: only when the raw word truly ends
    in ـنا do we (a) strip any tanween that landed on the tail, and (b)
    guarantee an explicit ن + ا with a fatha on the ن if it lost its vowel.
    Words that do not end in ـنا are left completely untouched."""
    if not original or not diacritized:
        return diacritized
    NUN = "\u0646"
    ALIF = "\u0627"
    FATHA = "\u064E"
    TANWEENS = ("\u064B", "\u064C", "\u064D")
    MARKS = set("\u064B\u064C\u064D\u064E\u064F\u0650\u0651\u0652\u0670")

    def _bare(s):
        return "".join(c for c in s if c not in MARKS)

    def fix_word(o, d):
        ob = _bare(o)
        # must end in nun + alif in the original skeleton
        if not (ob.endswith(NUN + ALIF)):
            return d
        chars = list(d)
        # find index of the last ALIF
        try:
            ai = len(chars) - 1 - chars[::-1].index(ALIF)
        except ValueError:
            return d
        # Anything AFTER that final alif is a stray mark the model misplaced
        # (e.g. عَنْدَنْاَ where a fatha landed after the alif) — drop it.
        tail_after_alif = [c for c in chars[ai + 1:] if c not in MARKS]
        # collect the marks immediately before that alif
        j = ai - 1
        marks_before_alif = []
        while j >= 0 and chars[j] in MARKS:
            marks_before_alif.append(chars[j])
            j -= 1
        if j < 0:
            return d
        if chars[j] != NUN:
            # the nun was swallowed / replaced — likely a tanween-alif.
            # Strip trailing tanweens on the tail letter and append نَا.
            head = [c for c in chars[:j + 1] if c not in TANWEENS]
            return "".join(head) + NUN + FATHA + ALIF + "".join(tail_after_alif)
        # The nun IS present. Canonicalise the ending to exactly ن + fatha +
        # alif. This fixes BOTH failure modes: a tanween mistaken for ـنا
        # (صديقًا) AND a scrambled/rogue mark order such as نْاَ (nun+sukun,
        # alif+fatha) seen in عَنْدَنْاَ / كِتَاِبِنَاِ, which made the ending
        # sound wrong or drop. The vowel on the nun must be a fatha (نَا), the
        # letter before the nun must not carry a tanween, and nothing may sit
        # on or after the alif.
        pre = [c for c in chars[:j] if c not in TANWEENS]
        new = pre + [NUN, FATHA, ALIF] + tail_after_alif
        return "".join(new)

    # apply word by word, aligning on whitespace
    o_words = original.split(" ")
    d_words = diacritized.split(" ")
    if len(o_words) != len(d_words):
        # counts differ (diacritizer merged/split) — fall back to a global
        # single-word fix only when the whole thing is one token
        if len(o_words) == 1 and len(d_words) == 1:
            return fix_word(original, diacritized)
        return diacritized
    return " ".join(fix_word(o, d) for o, d in zip(o_words, d_words))


def _restore_hamza(original, diacritized):
    """Safety net for models whose vocabulary has no composed hamza letters
    (Rawi). Given full context they reproduce hamza correctly, but a short
    or isolated word can come back flattened (سأل -> سَالْ, مؤمن -> مومن).
    Walk both strings and, wherever the original had a hamza form and the
    output has its bare base letter, restore the original letter."""
    if not original or not diacritized:
        return diacritized
    # The reverse also happens: the model writes a hamza on a bare waw or yaa
    # that the writer never wrote (البور -> البؤر, كاين -> كائن). A bare
    # و / ي / ى in the text stays bare.
    orig_letters = [c for c in original
                    if not ("\u064B" <= c <= "\u0652" or c == "\u0670")]
    out = []
    oi = 0
    bare = False                    # the last letter was a hamza we took off
    for ch in diacritized:
        if "\u064B" <= ch <= "\u0652" or ch == "\u0670":
            if not bare:
                out.append(ch)      # a diacritic: keep
            continue                # (its mark was meant for the hamza: a long vowel has none)
        if ch in ("\u0654", "\u0655") and oi and orig_letters[oi - 1] in "\u0648\u064A\u0649":
            # a hamza added on a bare waw/yaa: drop it with its vowel mark
            while out and ("\u064B" <= out[-1] <= "\u0652"):
                out.pop()
            bare = True
            continue
        if ch in ("\u0653", "\u0654", "\u0655"):
            # stray combining hamza/maddah: the composed letter is already
            # restored, so dropping this avoids a doubled hamza (مُؤَٔمِن).
            continue
        bare = False
        if oi < len(orig_letters):
            o = orig_letters[oi]
            if o in _HAMZA_FORMS and (ch == _HAMZA_BASE.get(o) or ch == o):
                out.append(o)
            elif o in "\u0648\u064A\u0649" and ch in "\u0624\u0626":
                out.append(o)
                bare = True
            else:
                out.append(ch)
            oi += 1
        else:
            out.append(ch)
    res = unicodedata.normalize("NFC", "".join(out))
    # a hamza above alif never takes kasra, one below never takes fatha/damma
    res = re.sub("\u0623\u0650", "\u0623\u064E", res)
    res = re.sub("\u0625[\u064E\u064F]", "\u0625\u0650", res)
    # مئة never has a shadda (the model sometimes writes مِئَّة)
    res = re.sub("(\u0645\u0650?\u0626\u064E?)\u0651", "\\1", res)
    res = re.sub("(\u0645\u0650\u0626)\u0652(?=\u062A)", "\\1\u064E", res)     # مِئْتان -> مِئَتان
    # الاستخدام / الانتظار: the alif after al- is a hamzat wasl with kasra, never fatha
    res = re.sub("([\u0671\u0627]\u0644)\u064E(\u0627)(?=[\u0621-\u064A]\u0652)", "\\1\u0650\\2", res)
    return res


# 2.22: what the user should hear once about the diacritizer ("rawi": Rawi is not answering and Barq stands in; "barq":
# Barq could not load and Rawi is used). The driver takes it and says it before the next Arabic speech.
_notices = []


def note(what):
    if what not in _notices:
        _notices.append(what)


def take_notice():
    return _notices.pop(0) if _notices else None


_rawi_libs = {}          # library path -> the loaded library, or None when it cannot be used


def _rawi_library(folder, model):
    """3.1.2: Rawi's own engine (rawi.dll, plain C: no numpy, no onnxruntime) loaded here, as Barq's is. A text is a call of
    one to three milliseconds, without Python's lock, instead of a conversation with a second program through pipes and
    a helper thread. None when it cannot be loaded: rawi_host.exe, the same engine as a program, is used then."""
    import ctypes
    path = os.path.join(folder, "rawi.dll" if os.name == "nt" else "librawi.so")
    if path not in _rawi_libs:
        lib = None
        try:
            if not os.environ.get("FASIH_RAWI_HOST") and os.path.exists(path):
                lib = ctypes.CDLL(path)
                lib.rawi_open.argtypes = (ctypes.c_wchar_p if os.name == "nt" else ctypes.c_char_p,)
                lib.rawi_run.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)
                lib.rawi_open.restype = lib.rawi_run.restype = ctypes.c_int
                lib.rawi_stop.argtypes, lib.rawi_stop.restype = (), None
                if not lib.rawi_open(model if os.name == "nt" else os.fsencode(model)):
                    lib = None
        except Exception:
            lib = None
        if lib is None and os.path.exists(path) and not os.environ.get("FASIH_RAWI_HOST"):
            try:
                from logHandler import log
                log.warning("Fasih: Rawi's library could not be loaded; its helper program is used")
            except Exception:
                pass
        _rawi_libs[path] = lib
    return _rawi_libs[path]


def stop_rawi():
    """Speech was stopped: what Rawi is working on is given up at once (a text someone else waits for is done again)."""
    for lib in list(_rawi_libs.values()):
        if lib is not None:
            lib.rawi_stop()


class _Rawi(object):
    """Rawi ensemble diacritizer: its library when it can be loaded (3.1.2, _rawi_library), else a separate process
    (rawi_host.exe), which is what the rest of this text is about.

    NVDA never loads numpy or onnxruntime: other add-ons ship their own copies,
    and two copies of those native libraries in one process can hang the whole
    screen reader. The helper is started on first use, every call has a time
    limit, and if the helper hangs or dies it is killed and restarted later,
    while the text is spoken without added diacritics. So speech can never block."""

    live = False             # 3.1.1: True while NVDA speaks (the driver sets it): speech does not wait for the model to load
    LOADING_PATIENCE = 0.25  # seconds; then Barq vowels the text and Rawi goes on loading
    TIMEOUT = 3.0            # first call (the model is still loading); 1 s afterwards

    def __init__(self, onnx_path, hybrid=False):
        import threading
        vocab_path = os.path.join(os.path.dirname(onnx_path), "vocab.json")
        with open(vocab_path, "r", encoding="utf-8") as f:
            vocab = json.load(f)
        self.char_to_idx = vocab["char_to_idx"]
        self.diac_to_idx = vocab["diac_to_idx"]
        self.idx_to_diac = {v: k for k, v in self.diac_to_idx.items()}
        self._unk_id = self.char_to_idx.get("<UNK>", 1)
        self._model = onnx_path
        # Rawi + Barq (the "rawi_barq" choice): where Rawi's confidence anywhere in a word is below the gate, the
        # whole word, every mark, comes from Barq (_Shams). Contributed by Riad Assoum's experiments (Dec 2026).
        self._lex = None
        self._partner = None
        self._gate = 0.75
        self._want_hybrid = bool(hybrid)
        self._conf = bool(self._lex) or self._want_hybrid
        self._proc = None
        self._lock = threading.Lock()
        self._fails = 0
        self._res_cache = None
        self._lib = _rawi_library(os.path.dirname(self._paths()[0]), self._model)
        if self._lib is None:
            self._start()

    def _paths(self):
        base = os.path.dirname(os.path.dirname(os.path.abspath(self._model)))   # arabic/lib
        # rawi_host is Fasih's native Rawi engine (plain C, no onnxruntime); its first argument is unused
        return (os.path.join(base, "rawi_host.exe" if os.name == "nt" else "rawi_host"), "-")

    def _start(self):
        import subprocess
        exe, lib = self._paths()
        flags = 0x08000000 if os.name == "nt" else 0          # CREATE_NO_WINDOW
        self._proc = subprocess.Popen(
            [exe, lib, self._model] + (["conf"] if self._conf else []), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, creationflags=flags, bufsize=0)
        self._late = None
        try:
            try:
                from . import win_speed
            except ImportError:
                import win_speed
            win_speed.process(self._proc)       # 3.1.1: Windows never runs it at power-saving speed
        except Exception:
            pass

    def _kill(self):
        # 2.2: the process is killed, its pipes closed and it is reaped (it was left a zombie with open pipes)
        self._warm = False
        p, self._proc = self._proc, None
        if p is not None:
            for step in (p.kill, lambda: p.wait(timeout=2), p.stdin.close, p.stdout.close):
                try:
                    step()
                except Exception:
                    pass

    def _exchange(self, payload, n, is_cancelled=None):
        """Send one request and read the reply on a helper thread, with a time limit. 2.2: a stop is noticed while
        waiting. 3.1.1: the process is kept then: its late reply is read and dropped by the same helper thread, and the next
        request waits for that. It used to be stopped and started again, so on a computer where it starts slowly (an
        antivirus), quick key presses kept starting it over. Returns "stopped" for a stop, None when it hung or broke."""
        import threading
        import struct
        patience = self.LOADING_PATIENCE if _Rawi.live and not getattr(self, "_warm", False) and _Shams.available() else None
        if self._late is not None:
            t, box, t0, limit = self._late
            if not self._wait(t, t0, limit, is_cancelled, patience):
                return "stopped"
            self._late = None
            if t.is_alive() or "res" not in box:
                self._kill()
                return None
            self._warm, patience = True, None
        box = {}
        proc = self._proc

        def io():
            try:
                proc.stdin.write(payload)
                proc.stdin.flush()
                head = self._read(proc.stdout, 4)
                (m,) = struct.unpack("<I", head)
                if m == 0xFFFFFFFF or m != n:
                    box["err"] = True
                    return
                cls = struct.unpack("<%di" % n, self._read(proc.stdout, 4 * n)) if n else ()
                conf = None
                if self._conf and n:
                    conf = struct.unpack("<%df" % n, self._read(proc.stdout, 4 * n))
                box["res"] = (cls, conf)
            except Exception:
                box["err"] = True
        t = threading.Thread(target=io, daemon=True)
        t.start()
        limit = self.TIMEOUT if not getattr(self, "_warm", False) else 1.0 + n / 500.0
        t0 = time.monotonic()
        if not self._wait(t, t0, limit, is_cancelled, patience):
            self._late = (t, box, t0, limit)
            return "stopped"
        if t.is_alive() or "res" not in box:
            self._kill()                  # hung or broken: drop it, the io thread ends with the pipe
            return None
        return box["res"]

    @staticmethod
    def _wait(t, t0, limit, is_cancelled, patience=None):
        """Waits for the reply until the time limit. False when speech was stopped first, or its patience ran out."""
        since = time.monotonic()
        while t.is_alive() and time.monotonic() - t0 < limit:
            t.join(0.02)
            if patience is not None and t.is_alive() and time.monotonic() - since > patience:
                return False
            if is_cancelled is not None and t.is_alive():
                try:
                    if is_cancelled():
                        return False
                except Exception:
                    pass
        return True

    @staticmethod
    def _read(f, n):
        buf = b""
        while len(buf) < n:
            chunk = f.read(n - len(buf))
            if not chunk:
                raise EOFError
            buf += chunk
        return buf

    def _run_library(self, ids, is_cancelled):
        import ctypes
        n = len(ids)
        given, cls, conf = (ctypes.c_int64 * n)(*ids), (ctypes.c_int32 * n)(), (ctypes.c_float * n)()
        for attempt in range(6):
            try:
                if is_cancelled is not None and is_cancelled():
                    return None
            except Exception:
                pass
            # a stop meant for another text (NVDA's speech, while a file is being made): done again, the last time to the end
            r = self._lib.rawi_run(given, n, cls, conf, 1 if attempt < 5 else 0)
            if r != 1:
                break
        return (cls[:], conf[:] if self._conf else None) if r == 0 else None

    def _classes(self, ids, is_cancelled=None):
        import struct
        if getattr(self, "_lib", None) is not None:
            return self._run_library(ids, is_cancelled)
        with self._lock:
            if self._proc is None or self._proc.poll() is not None:
                if self._fails >= 5:
                    # helper keeps failing: speak without added diacritics, and try again a minute later
                    if not getattr(self, "_fail_said", False):
                        self._fail_said = True      # 2.2: said once in the log, instead of a silent minute without harakat
                        try:
                            from logHandler import log
                            log.warning("Fasih: Rawi failed five times in a row; Barq vowels the text for a minute, then Rawi is tried again")
                        except Exception:
                            pass
                    if time.monotonic() - getattr(self, "_failed_at", 0) < 60:
                        return None
                    self._fails = 4
                try:
                    self._start()
                except Exception:
                    self._fails += 1
                    self._failed_at = time.monotonic()
                    return None
            res = self._exchange(struct.pack("<I%dq" % len(ids), len(ids), *ids), len(ids), is_cancelled)
            if res == "stopped":
                return None                   # speech was stopped, or Rawi is still loading: it goes on, and is not a failure
            if res is None:
                self._fails += 1
                self._failed_at = time.monotonic()
            else:
                self._fails = 0
                self._fail_said = False
                self._stand_in_said = False
                self._warm = True
            return res

    def _stand_in(self, text, stripped):
        cb = getattr(_cancel, "cb", None)
        try:
            if cb is not None and cb():
                return text
        except Exception:
            pass
        fb = self._partner
        if fb is None and not getattr(self, "_no_stand_in", False):
            try:
                fb = self._partner_fb = getattr(self, "_partner_fb", None) or (_Shams() if _Shams.available() else None)
            except Exception:
                fb = None
            if fb is None:
                self._no_stand_in = True
        if fb is None:
            return text
        try:
            out = fb(stripped)
        except Exception:
            return text
        if not isinstance(out, str) or not out:
            return text
        if self._fails >= 5 and not getattr(self, "_stand_in_said", False):
            self._stand_in_said = True              # said once until Rawi answers again
            note("rawi")
        return _restore_hamza(text, out)

    def _encode(self, text):
        ids = []
        for ch in text:
            idx = self.char_to_idx.get(ch)
            if idx is None:
                nfc = unicodedata.normalize("NFC", ch)
                idx = self.char_to_idx.get(nfc, self._unk_id)
            ids.append(idx)
        return ids

    LEX_GATE = 0.7          # use the lexicon only where the model's confidence on the word's core is below this
    _HAMZA = "\u0623\u0625\u0622\u0624\u0626\u0671"

    def _decode_hybrid(self, base, cls, conf, text):
        """Words Rawi is unsure about (confidence < gate anywhere in the word) come from the partner
        engine (Barq). If the two engines split the text into a different number of words, Rawi's
        own output is used unchanged."""
        pieces = base.split(" ")
        try:
            theirs = self._partner(_strip(text)).split(" ")
        except Exception:
            theirs = None
        if theirs is None or len(theirs) != len(pieces):
            return None
        out = []
        pos = 0
        for k, w in enumerate(pieces):
            seg = self._decode(w, cls[pos:pos + len(w)])
            if len(w) > 1 and theirs[k] and min(conf[pos:pos + len(w)]) < self._gate:
                seg = theirs[k]
            out.append(seg)
            pos += len(w) + 1
        return " ".join(out)

    def _decode_lex(self, base, cls, conf, text):
        """Like _decode, but a word's core vowelling is replaced by the lexicon form when the
        model is unsure about it. The last letter (case ending) always stays the model's.
        Words typed with hamza are skipped: the model never sees the hamza, so the key would
        be ambiguous (an / in, ana / ina ...)."""
        pieces = base.split(" ")
        owords = text.split(" ") if text is not None else None
        if owords is None or len(owords) != len(pieces):
            owords = None
        out = []
        pos = 0
        for k, w in enumerate(pieces):
            seg = self._decode(w, cls[pos:pos + len(w)])
            core = self._lex.get(w) if len(w) > 1 else None
            if (core is not None and owords is not None
                    and not any(c in self._HAMZA for c in owords[k])
                    and min(conf[pos:pos + len(w) - 1]) < self.LEX_GATE):
                last = self.idx_to_diac.get(int(cls[pos + len(w) - 1]), "") if cls[pos + len(w) - 1] else ""
                seg = core + w[-1] + last
            out.append(seg)
            pos += len(w) + 1
        return " ".join(out)

    def _decode(self, base, cls):
        out = []
        for i, ch in enumerate(base):
            out.append(ch)
            if i < len(cls):
                d = int(cls[i])
                if d:
                    s = self.idx_to_diac.get(d, "")
                    if s:
                        out.append(s)
        return "".join(out)

    def __call__(self, text):
        if not text or not text.strip():
            return text
        cache = self._res_cache
        if cache is None:
            from collections import OrderedDict
            cache = self._res_cache = OrderedDict()
        hit = cache.get(text)
        if hit is not None:
            cache.move_to_end(text)
            return hit
        stripped = _strip(unicodedata.normalize("NFD", text))
        if not stripped:
            return text
        ids = self._encode(stripped)
        if not ids:
            return text
        got = self._classes(ids, getattr(_cancel, "cb", None))
        if got is None:
            # 2.22: Rawi did not answer (still loading, hung or failing): Barq vowels the text instead of it being read
            # bare, which is a different text in Arabic. Nothing is done for a stop.
            return self._stand_in(text, stripped)
        cls, conf = got
        decoded = None
        if self._partner is not None and conf is not None:
            decoded = self._decode_hybrid(stripped, cls, conf, text)
        if decoded is None and self._lex and conf is not None:
            decoded = self._decode_lex(stripped, cls, conf, text)
        if decoded is None:
            decoded = self._decode(stripped, cls)
        result = _restore_hamza(text, decoded)
        if len(text) <= 200:
            cache[text] = result
            while len(cache) > 512:
                cache.popitem(last=False)
        return result


class _Shams(object):
    """Barq, PlanetBlindTech's tashkeel engine: lexicon + word bigrams + small trees, very fast."""
    DIR = os.path.join(_LIB, "tashkeel_engine")
    LIBNAME = "tashkeel_engine.dll" if os.name == "nt" else "libtashkeel.so"
    MODEL = "tashkeel_engine.tash"

    @classmethod
    def available(cls):
        return os.path.exists(os.path.join(cls.DIR, cls.LIBNAME)) and os.path.exists(os.path.join(cls.DIR, cls.MODEL))

    @classmethod
    def _libname(cls):
        """2.2: tashkeel_engine.dll is built for processors with AVX2; on one without (Windows says so), the baseline build,
        which runs on any 64-bit processor (the AVX2 build would stop NVDA there with an illegal instruction)."""
        if os.name == "nt":
            try:
                import ctypes
                if not ctypes.windll.kernel32.IsProcessorFeaturePresent(40):      # PF_AVX2_INSTRUCTIONS_AVAILABLE
                    base = "tashkeel_engine_base.dll"
                    if os.path.exists(os.path.join(cls.DIR, base)):
                        return base
                    raise OSError("Barq needs AVX2, which this processor does not have")
            except AttributeError:
                pass
        return cls.LIBNAME

    def __init__(self):
        import ctypes, threading
        self._ct = ctypes
        L = ctypes.CDLL(os.path.join(self.DIR, self._libname()))
        L.tashkeel_create.restype = ctypes.c_void_p
        L.tashkeel_create.argtypes = [ctypes.c_char_p]
        L.tashkeel_diacritize.restype = ctypes.c_void_p
        L.tashkeel_diacritize.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        L.tashkeel_free_str.argtypes = [ctypes.c_void_p]
        L.tashkeel_set_restore_spelling.argtypes = [ctypes.c_void_p, ctypes.c_int]
        # 2.2: the engine is destroyed when Fasih lets go of it, under the same lock as diacritization
        self._destroy = getattr(L, "tashkeel_destroy", None)
        if self._destroy is not None:
            self._destroy.argtypes = [ctypes.c_void_p]
            self._destroy.restype = None
        h = L.tashkeel_create(os.path.join(self.DIR, self.MODEL).encode("utf-8"))
        if not h:
            raise RuntimeError("tashkeel engine: model did not load")
        L.tashkeel_set_restore_spelling(h, 0)     # never change letters, only add marks
        self._L, self._h, self._lock = L, h, threading.Lock()

    def close(self):
        with self._lock:
            h, self._h = self._h, None
            if h and self._destroy is not None:
                self._destroy(h)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    def __call__(self, text):
        b = text.encode("utf-8"); n = self._ct.c_size_t()
        with self._lock:
            if not self._h:
                return text
            p = self._L.tashkeel_diacritize(self._h, b, len(b), self._ct.byref(n))
            if not p:
                return text
            try:
                return self._ct.string_at(p, n.value).decode("utf-8", "replace")
            finally:
                self._L.tashkeel_free_str(p)


def _load(name):
    """Load a backend lazily. Returns a callable, or False if unusable.
    Never called from the GUI thread."""
    try:
        # 3.1: Rawi and Barq need neither numpy nor onnxruntime; looking for them here could take another add-on's copy
        if name not in ("rawi", "shams", "rawi_barq"):
            from . import _libboot
            _libboot.boot()
    except Exception:
        pass

    if name == "libtashkeel":
        import sys as _sys
        if _LIB not in _sys.path:
            _sys.path.append(_LIB)
        if hasattr(os, "add_dll_directory") and os.path.isdir(_LIB):
            try:
                os.add_dll_directory(_LIB)
            except Exception:
                pass
        import pylibtashkeel
        model = os.path.join(_LIB, "libtashkeel_model.bin")
        if os.path.exists(model):
            for loader in ("tashkeel_load", "load", "load_model"):
                fn = getattr(pylibtashkeel, loader, None)
                if callable(fn):
                    try:
                        fn(model)
                        break
                    except Exception:
                        pass
        _fn = None
        for cand in ("tashkeel", "diacritize", "vocalize"):
            f = getattr(pylibtashkeel, cand, None)
            if callable(f):
                _fn = f
                break
        if _fn is None:
            return False

        def _run(text):
            return _fn(text)
        out = _run("نص")            # surface a failure now, not mid-speech
        if not isinstance(out, str):
            return False
        return _run

    if name == "shams":
        r = _Shams()
        r("نص")
        return r

    if name in ("rawi", "rawi_barq"):
        path = _find_tashkeel_file("rawi_fasih.rawn")
        if not path:
            return False
        r = _Rawi(path, hybrid=(name == "rawi_barq"))
        if name == "rawi_barq" and not _Shams.available():
            return False
        if r._want_hybrid:
            try:
                r._partner = _Shams()
            except Exception:
                r._partner = None
        r("نص")
        return r

    if name == "catt":
        # CATT is a transformer with its OWN tokenizer — NabraTTS broke it by
        # loading it as a Rawi model. We use the proper CATT class bundled in
        # tts_arabic, so it actually works.
        path = _find_tashkeel_file("catt_eo.onnx")
        if not path:
            return False
        try:
            import sys as _sys
            if _LIB not in _sys.path:
                _sys.path.append(_LIB)
            from tts_arabic.vocalizer.models.catt.network import CATTModel
        except Exception:
            return False
        model = CATTModel(sd_path=path)

        def _run(text):
            return model.predict(text)
        out = _run("نص")
        if not isinstance(out, str):
            return False
        return _run

    if name == "catt_ed":
        # CATT Encoder-Decoder — the higher-accuracy CATT model. Unlike the
        # encoder-only catt (a single ONNX), the ED model is a pair of ONNX
        # files (encoder + decoder) run with an autoregressive decode loop.
        # The inference is pure numpy + onnxruntime (no PyTorch), so it runs
        # in NVDA. Both files must be present (bundled or downloaded).
        enc = _find_tashkeel_file("catt_ed_encoder.onnx")
        dec = _find_tashkeel_file("catt_ed_decoder.onnx")
        if not (enc and dec):
            return False
        try:
            import sys as _sys
            if _LIB not in _sys.path:
                _sys.path.append(_LIB)
            # Import the ED runner DIRECTLY from its file rather than via
            # "tts_arabic.vocalizer.models.catt...". The dotted import
            # executes tts_arabic/__init__ -> models -> vocalizer.models ->
            # shakkelha -> numpy, so ANY failure anywhere in that chain made
            # CATT ED silently unavailable and every sentence came back
            # undiacritized. The ED code itself needs only numpy +
            # onnxruntime, so it is loaded as its own small package.
            import importlib.util as _ilu
            import os as _os
            _catt_dir = _os.path.join(_LIB, "tts_arabic", "vocalizer",
                                      "models", "catt")
            _pkg = "claritysynth_catt_ed"
            if _pkg not in _sys.modules:
                _spec = _ilu.spec_from_file_location(
                    _pkg, _os.path.join(_catt_dir, "__init__.py"),
                    submodule_search_locations=[_catt_dir])
                _mod = _ilu.module_from_spec(_spec)
                _sys.modules[_pkg] = _mod
                _spec.loader.exec_module(_mod)
            _sub = _ilu.spec_from_file_location(
                _pkg + ".catt_onnx_ed",
                _os.path.join(_catt_dir, "catt_onnx_ed.py"))
            _m = _ilu.module_from_spec(_sub)
            _sys.modules[_pkg + ".catt_onnx_ed"] = _m
            _sub.loader.exec_module(_m)
            CATTEncoderDecoder = _m.CATTEncoderDecoder
        except Exception:
            return False
        try:
            model = CATTEncoderDecoder(encoder_path=enc, decoder_path=dec)
        except Exception:
            return False

        def _run(text):
            # CATT ED decodes autoregressively: each character triggers a full
            # decoder pass over the growing sequence, so cost grows with the
            # SQUARE of the input length. A long paragraph therefore took many
            # seconds and, because the loop holds Python's GIL, NVDA appeared
            # to freeze and stopped responding even to arrow keys. Splitting
            # the text into shorter pieces (on punctuation, then by length)
            # keeps every call small and bounded, so it stays responsive. The
            # pieces are diacritized independently and rejoined; ED is robust
            # at the clause level, so quality is unaffected.
            if not text:
                return text
            import re as _re
            _LIMIT = 50          # max characters handed to one ED decode (O(n^2))
            # split on Arabic/Latin sentence punctuation, keeping delimiters
            parts = _re.split(r"([\.!\?؟؛;،\n]+)", text)
            pieces = []
            for part in parts:
                if not part:
                    continue
                if len(part) <= _LIMIT:
                    pieces.append(part)
                else:
                    # still too long (no punctuation): break on spaces so no
                    # single ED call exceeds the limit
                    words = part.split(" ")
                    buf = ""
                    for w in words:
                        if buf and len(buf) + 1 + len(w) > _LIMIT:
                            pieces.append(buf)
                            buf = w
                        else:
                            buf = (buf + " " + w) if buf else w
                    if buf:
                        pieces.append(buf)
            out = []
            for piece in pieces:
                if piece.strip() and any("\u0621" <= c <= "\u064A"
                                         for c in piece):
                    try:
                        out.append(model.do_tashkeel(piece))
                    except Exception:
                        out.append(piece)
                else:
                    out.append(piece)     # punctuation / whitespace as-is
            return "".join(out)
        try:
            probe = _run("نص")
        except Exception:
            return False
        if not isinstance(probe, str):
            return False
        return _run

    if name in ("shakkelha", "shakkala"):
        # neural diacritizers in the arabic_vocalizer package; the model file
        # must be present (bundled or downloaded)
        fname = name + ".onnx"
        if not _find_tashkeel_file(fname):
            return False
        try:
            import sys as _sys
            if _LIB not in _sys.path:
                _sys.path.append(_LIB)
            from arabic_vocalizer import vocalize as _v
        except Exception:
            return False

        def _run(text):
            return _v(text, model=name)
        try:
            probe = _run("نص")
        except Exception:
            return False
        if not isinstance(probe, str):
            return False
        return _run

    return False


_fallback_said = set()
_cancel = threading.local()


def _get(name):
    if name in _cache:
        return _cache[name]
    with _lock:
        if name in _cache:
            return _cache[name]
        try:
            _cache[name] = _load(name)
        except Exception:
            _cache[name] = False
        return _cache[name]


def preload():
    """Warm the selected backend off the GUI thread, so the first spoken
    word is not delayed by a cold model."""
    if _current != "off":
        _get(_current)


def _split_sentences(text, hard_limit=800):
    """Split Arabic text into full SENTENCES for diacritization.

    A sentence ends at . ! ? or their Arabic equivalents (؟ ! 。) plus any
    trailing quote/space. Commas and semicolons do NOT split — a whole
    sentence is diacritized together so it sounds right, which is what the
    diacritizer needs for correct case endings. Only if a single sentence is
    longer than hard_limit (a very long comma-only run with no full stop) do
    we fall back to splitting that one sentence on commas/semicolons, and if
    it is STILL too long, on spaces — so no single call is unbounded. The
    pieces reassemble into exactly the original text (all delimiters kept)."""
    import re as _re
    # keep the sentence-ending punctuation attached to its sentence
    parts = _re.split(r"([\.!\?؟。]+[\"'\u00bb\u201d\)\]]*\s*)", text)
    # re.split with one capture group yields [body, delim, body, delim, ...]
    sentences = []
    buf = ""
    for i, seg in enumerate(parts):
        if seg is None:
            continue
        buf += seg
        # odd indices are the delimiters -> a sentence just ended
        if i % 2 == 1:
            if buf:
                sentences.append(buf)
            buf = ""
    if buf:
        sentences.append(buf)
    # now enforce the hard limit on any over-long sentence
    out = []
    for sent in sentences:
        if len(sent) <= hard_limit:
            out.append(sent)
            continue
        # too long and has no full stop: fall back to comma/semicolon
        sub = _re.split(r"([،؛,;]+\s*)", sent)
        piece = ""
        for j, seg in enumerate(sub):
            if not seg:
                continue
            if len(piece) + len(seg) <= hard_limit:
                piece += seg
            else:
                if piece:
                    out.append(piece)
                # the seg itself may still be too long -> split on spaces
                if len(seg) > hard_limit:
                    p2 = ""
                    for w in _re.findall(r"\S+\s*|\s+", seg):
                        while len(w) > hard_limit:
                            if p2:
                                out.append(p2)
                                p2 = ""
                            out.append(w[:hard_limit])
                            w = w[hard_limit:]
                        if p2 and len(p2) + len(w) > hard_limit:
                            out.append(p2)
                            p2 = w
                        else:
                            p2 += w
                    piece = p2
                else:
                    piece = seg
        if piece:
            out.append(piece)
    return out


def _diac_run_chunked(fn, run_text, limit=None, is_cancelled=None):
    """Diacritize one Arabic run, one full SENTENCE at a time.

    Splitting per sentence (not per fixed character window) means each call to
    the model gets a complete sentence for correct context, the whole
    paragraph is covered start to finish (no mid-paragraph drop), and — for
    the neural voice — the first sentence is ready quickly instead of waiting
    for the entire paragraph. Very long comma-only sentences are split further
    only as a safety valve (see _split_sentences).

    is_cancelled, if given, is polled between sentences so a slow diacritizer
    (CATT ED especially) stops promptly when the user moves on — otherwise a
    burst of arrow keys would queue behind an un-abortable diacritization and
    freeze the reader."""
    if not run_text or not run_text.strip():
        return run_text
    # A short run (a single sentence or less) goes straight to the model.
    if len(run_text) <= 800 and not any(
            c in ".!?؟。" for c in run_text[:-2]):
        return fn(run_text)
    out = []
    for piece in _split_sentences(run_text, hard_limit=800):
        if is_cancelled is not None and is_cancelled():
            # stop early; return what we have plus the rest un-diacritized so
            # the text is never lost, just not vocalized
            out.append(piece)
            continue
        if piece.strip() and any("\u0621" <= c <= "\u064A" for c in piece):
            try:
                r = fn(piece)
                out.append(r if (r and r.strip()) else piece)
            except Exception:
                out.append(piece)
        else:
            out.append(piece)
    return "".join(out)


# 2.2 (O-09): Rawi reads a word from the sentence around it, and with too little sentence it guesses. Measured on 250
# sentences of the Fasih corpus (every word of three letters or more, the last letter's mark set aside): a word alone
# is right 57.9% of the time with Rawi and 93.0% with Barq; 2 words 80.9% / 95.7%, 5 words 90.4% / 96.1%, 8 words
# 94.0% / 97.7%, 12 words 97.4% / 97.9%; a whole sentence 99.5% / 97.9%. Rawi + Barq (the default): 91.9%, 94.1%,
# 95.5% at 3 words, 96.2%, 97.2%, and 99.1% for a sentence. So when Rawi or Rawi + Barq is chosen, a text of fewer
# than 8 Arabic words (a word read alone, a menu item, a short line) goes to Barq, and everything longer is unchanged.
SHORT_TEXT_WORDS = 8
_AR_WORD = re.compile("[\u0621-\u064A]{2,}")


def _short_text_backend(text, backend):
    name = backend or _current
    if name not in ("rawi", "rawi_barq") or os.environ.get("FASIH_SHORT_TEXT_BARQ") == "0":
        return backend
    if len(_AR_WORD.findall(text)) >= SHORT_TEXT_WORDS:
        return backend
    try:
        if _Shams.available():
            return "shams"
    except Exception:
        pass
    return backend


def diacritize_strict(text, backend=None, is_cancelled=None):
    """Diacritize with the chosen backend, then apply ClaritySynth's shared
    post-diacritization corrections (bracket cleanup, correct الله vowelling,
    impossible-shadda removal) so EVERY consumer — the speech engine, the
    Tools-menu window, and NVDA+J live tashkeel — produces byte-for-byte the
    same text. This is the single choke point that keeps them from diverging."""
    _g2p = None
    try:
        from . import ar_g2p as _g2p
    except Exception:
        try:
            import ar_g2p as _g2p
        except Exception:
            _g2p = None
    # pre-diacritization fixes (leading-zero digit runs) so the Tools window
    # and NVDA+J read 0404 as "صفر أربعة صفر أربعة" like the speech path
    if _g2p is not None and hasattr(_g2p, "apply_pre_diacritization_fixes"):
        try:
            text = _g2p.apply_pre_diacritization_fixes(text)
        except Exception:
            pass
    _cancel.cb = is_cancelled           # 2.2: the stop reaches Rawi's wait too, on this thread
    backend = _short_text_backend(text, backend)
    try:
        out = _diacritize_strict_raw(text, backend, is_cancelled)
    finally:
        _cancel.cb = None
    if _g2p is not None and hasattr(_g2p, "apply_post_diacritization_fixes"):
        try:
            fixed = _g2p.apply_post_diacritization_fixes(out)
            if fixed and fixed.strip():
                return fixed
        except Exception:
            pass
    return out


def _diacritize_strict_raw(text, backend=None, is_cancelled=None):
    """Fully diacritize `text` using ONLY `backend` (no fallback to a
    different library), exactly the way the speech engine would read it.

    The text is split into contiguous ARABIC runs and non-Arabic runs. Each
    Arabic run is diacritized AS A WHOLE (full sentence context — critical
    for CATT and the neural diacritizers, and the reason word-by-word gave
    incomplete/garbled output). Non-Arabic runs (English, digits, symbols)
    pass through untouched. The result matches what the chosen voice would
    pronounce, in text form. This is what the Tools-menu window uses."""
    if not text:
        return text
    # A single isolated Arabic LETTER (character navigation, "spell current
    # character", one-letter input) must NOT be diacritized — a diacritizer
    # given one letter with no context invents a random mark (ا -> اْ, ب ->
    # بَ). Leave a lone letter exactly as written; the synth reads the bare
    # letter name correctly. NOTE: this is deliberately limited to a SINGLE
    # letter. Short whole WORDS (هو, ما, نحن) are NOT skipped here — they are
    # diacritized correctly by routing short runs to Rawi below, which is the
    # root fix for the old "isolated words read without tashkeel" behaviour.
    _letters_only = [c for c in text if "\u0621" <= c <= "\u064A"]
    if len(_letters_only) <= 1 and len(text.strip()) <= 1:
        return text
    name = backend or _current
    if name == "off":
        return text
    fn = _get(name)
    if not fn and name != "rawi":
        # 2.2: the chosen diacritizer (Barq, or Rawi + Barq) cannot load: Rawi alone, rather than no harakat at all
        if name not in _fallback_said:
            _fallback_said.add(name)
            try:
                from logHandler import log
                log.warning("Fasih: the diacritizer %s cannot load; using Rawi" % name)
            except Exception:
                pass
        fn = _get("rawi")
    if not fn:
        return text

    import re
    # split into runs that are either mostly-Arabic or non-Arabic, keeping
    # everything so the output reassembles exactly. A run boundary is where
    # we cross between Arabic-script characters and non-Arabic ones (spaces
    # and Arabic punctuation stay attached to the Arabic side so context is
    # preserved).
    def _is_ar(ch):
        return ("\u0600" <= ch <= "\u06FF") or ("\u0750" <= ch <= "\u077F") \
            or ("\uFB50" <= ch <= "\uFDFF") or ("\uFE70" <= ch <= "\uFEFF")

    runs = []
    cur = []
    cur_ar = None
    for ch in text:
        # whitespace, punctuation and digits join whichever run they are in (keeps sentences whole)
        if not ch.isalpha() and unicodedata.category(ch)[0] != "M":
            cur.append(ch)
            continue
        a = _is_ar(ch)
        if cur_ar is None:
            cur_ar = a
            cur.append(ch)
        elif a == cur_ar:
            cur.append(ch)
        else:
            runs.append((cur_ar, "".join(cur)))
            cur = [ch]
            cur_ar = a
    if cur:
        runs.append((bool(cur_ar), "".join(cur)))

    out = []
    # ROOT FIX for isolated / short words: CATT (and CATT-ED) reliably mangle
    # a run of one or two words because they have no sentence context to lean
    # on — هو->هِوِ, ما->مِاِ, نحن->نْحْنَ. Rawi, by contrast, diacritizes short
    # words CORRECTLY (هو->هُوَ, ما->مَا, نحن->نَحْنَ). So rather than blank the
    # marks (the old band-aid) or feed fake context, we diacritize short Arabic
    # runs with Rawi and long runs with the user's chosen backend. This removes
    # the word-by-word-without-tashkeel behaviour at its source.
    _rawi_fn = None
    if name in ("catt", "catt_ed"):
        try:
            _rawi_fn = _get("rawi")
        except Exception:
            _rawi_fn = None

    def _word_count(s):
        return len([w for w in s.split() if w.strip()])

    for is_ar_run, chunk in runs:
        if not is_ar_run or not chunk.strip():
            out.append(chunk)             # keep non-Arabic exactly
            continue
        run_fn = fn
        # short run + a mangling backend + Rawi present -> use Rawi for it
        if _rawi_fn is not None and _word_count(chunk) <= 2:
            run_fn = _rawi_fn
        try:
            d = _diac_run_chunked(run_fn, chunk, is_cancelled=is_cancelled)
        except Exception:
            d = None
        if d and isinstance(d, str) and d.strip():
            d = _fix_naa_pronoun(chunk, d)
            # Respect the user's OWN harakat: where they marked a letter, keep
            # their mark; the model only fills in what they left bare. So
            # "أُكلت التفاحةُ" keeps the damma the user typed instead of being
            # re-read from scratch. Same behaviour as the speech path.
            try:
                try:
                    from . import ar_g2p
                except Exception:
                    import ar_g2p
                if hasattr(ar_g2p, "_merge_user_marks"):
                    merged = []
                    o_words = chunk.split(" ")
                    d_words = d.split(" ")
                    if len(o_words) == len(d_words):
                        for ow, dw in zip(o_words, d_words):
                            merged.append(
                                ar_g2p._merge_user_marks(ow, dw))
                        d = " ".join(merged)
            except Exception:
                pass
            out.append(d)
        else:
            out.append(chunk)
    return "".join(out)


def diacritize_text(text):
    """Diacritize with the selected backend, falling back to the other
    working one if it fails. Returns None if nothing works."""
    if _current == "off" or not text:
        return None
    order = [_current] + [b for b in BACKENDS if b not in (_current, "off")]
    for name in order:
        fn = _get(name)
        if not fn:
            continue
        try:
            out = fn(text)
            if out and any(("\u064B" <= c <= "\u0652") or c == "\u0670"
                           or ("\u0653" <= c <= "\u065F") for c in out):
                out = _fix_naa_pronoun(text, out)
                out = _reject_malformed_words(text, out)
                return out
        except Exception:
            _cache[name] = False      # never retry a broken backend
    return None


def reset_sessions():
    """Drop cached diacritizer backends so the next call rebuilds them with
    the current thread settings (used after speed recalibration)."""
    global _cache
    old = dict(_cache) if isinstance(_cache, dict) else {}
    try:
        _cache.clear()
    except Exception:
        _cache = {}
    # 2.2: what is dropped is closed (Barq's engine destroyed under its lock, Rawi's process reaped)
    seen = set()
    for fn in old.values():
        for obj in (fn, getattr(fn, "__self__", None), getattr(fn, "_engine", None)):
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            for m in ("close", "_kill"):
                if callable(getattr(obj, m, None)):
                    try:
                        getattr(obj, m)()
                    except Exception:
                        pass
