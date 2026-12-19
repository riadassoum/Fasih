"""Phonon voices (2.23): offered only once downloaded, Arabic ones as Fasih voices and the others as secondary voices; the
Arabic text keeps every haraka and says a final one Fasih keeps; NVDA's rate, pitch and volume follow Fasih's voices.
With FASIH_TEST_PHONON_LIB (a Linux libptts_ffi.so) and FASIH_TEST_PHONON_MODEL (an Arabic model folder), phonon_host
(addon_src/phonon_host/phonon_host) is also made to speak, stop and speak again."""
import json, os, shutil, struct, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "addon_src", "synthDrivers", "fasih"))
import phonon

fails = 0
import re as _re
SH = lambda t: _re.sub("([\u064b-\u0650])\u0651", "\u0651\\1", t)    # shadda first, as prep_arabic writes it


def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra)))
    fails += not ok


# --- the final haraka of a sentence, written out so Phonon says it ---
for written, said in (("فُتِحَ البَابُ.", "فُتِحَ البَابُو."), ("هَذَا كِتَابٌ.", "هَذَا كِتَابُنْ."),
                      ("مَرَرْتُ بِرَجُلٍ كَرِيمٍ.", "مَرَرْتُ بِرَجُلٍ كَرِيمِنْ."),
                      ("ذَهَبْتُ إِلَى المَدْرَسَةِ.", "ذَهَبْتُ إِلَى المَدْرَسَتِي."),
                      ("رَأَيْتُ رَجُلًا.", "رَأَيْتُ رَجُلَنْ."), ("رَأَيْتُ رَجُلاً.", "رَأَيْتُ رَجُلَنْ."),
                      ("رَبِّ العَالَمِينَ.", "رَبِّ العَالَمِينَا."), ("هَذَا رَبُّ.", "هَذَا رَبُّو."),
                      ("هَذَا ذَهَبٌ؟ نَعَمْ.", "هَذَا ذَهَبُنْ؟ نَعَمْ."),
                      ("ذَهَبَ الوَلَدُ، وَعَادَ", "ذَهَبَ الوَلَدُ، وَعَادَا")):
    got = phonon.prep_arabic(written, True)
    check("final haraka said: %s" % written, got == SH(said), got)
for written in ("فُتِحَ البَابْ.", "ذَهَبْتُ إِلَى المَدْرَسَهْ.", "عَلَى الكُرْسِي.", "هَذِهِ عَصَا.", "قَالَ نَعَمْ."):
    check("a pause form or a long vowel is left as it is: %s" % written, phonon.prep_arabic(written, True) == written,
          phonon.prep_arabic(written, True))
check("with the setting off, the last word is left as written", phonon.prep_arabic("فُتِحَ البَابُ.", False) == "فُتِحَ البَابُ.")
check("a haraka inside the sentence is never changed", phonon.prep_arabic("كُتِبَ الدَّرْسُ جَيِّدًا.", True).startswith(SH("كُتِبَ الدَّرْسُ ")))
check("alif wasla, Quranic signs and tatweel become what the model has tokens for",
      phonon.prep_arabic("ٱلْحَمْدُ لِلَّهِۖ رَبِّ ٱلْعَـٰلَمِينَ؛", False) == SH("الْحَمْدُ لِلَّهِ رَبِّ الْعَٰلَمِينَ،"),
      phonon.prep_arabic("ٱلْحَمْدُ لِلَّهِۖ رَبِّ ٱلْعَـٰلَمِينَ؛", False))
check("shadda is put before its vowel, as the model's pieces have it",
      phonon.prep_arabic("\u0631\u0628\u0650\u0651", False) == "\u0631\u0628\u0651\u0650")

# 3.0: only the end of what is said is a sentence's end; a piece that goes on keeps its last word as written
check("a piece that goes on: its last word is not given a final vowel",
      phonon.prep_arabic("\u0641\u064e\u062a\u064e\u062d\u064e \u0648\u064e\u062f\u064e\u062e\u064e\u0644\u064e", True, False).endswith("\u0644\u064e"))
check("the end of what is said: its last word is given its final vowel",
      phonon.prep_arabic("\u0641\u064e\u062a\u064e\u062d\u064e \u0648\u064e\u062f\u064e\u062e\u064e\u0644\u064e", True, True).endswith("\u0644\u064e\u0627"))
check("a full stop inside a piece that goes on still ends its sentence",
      "\u0628\u064f\u0648." in phonon.prep_arabic("\u0627\u0644\u0628\u064e\u0627\u0628\u064f. \u062b\u064f\u0645\u0651\u064e", True, False))

# --- installed voices: listed only once the runtime and a model are there ---
tmp = tempfile.mkdtemp()
check("nothing is offered before anything is downloaded", phonon.voices(tmp) == [] and not phonon.ready(tmp))
for d in ("bin", "models/ar/voices", "models/base/voices"):
    os.makedirs(os.path.join(tmp, d))
open(os.path.join(tmp, "bin", "ptts_ffi.dll"), "w").write("x"); open(os.path.join(tmp, "bin", "libunwind.dll"), "w").write("x")
for m_ in ("ar", "base"):
    for f in phonon.MODEL_FILES:
        open(os.path.join(tmp, "models", m_, f), "w").write("{}")
for v in ("Bilal", "Asma", "default"):
    open(os.path.join(tmp, "models", "ar", "voices", v + ".safetensors"), "w").write("x")
for v in ("Freya", "Coralie", "Unknown One"):
    open(os.path.join(tmp, "models", "base", "voices", v + ".safetensors"), "w").write("x")
os.makedirs(os.path.join(tmp, "models", "q8"))
for f in ("config.json", "tokenizer.json", "model.q8.gguf"):
    open(os.path.join(tmp, "models", "q8", f), "w").write("{}")
check("a model with only the 8-bit weights is complete", phonon._model_present(tmp, "models/q8") and not phonon._model_present(tmp, "models/none"))
open(os.path.join(tmp, "bin", "ptts_ffi_fast.dll"), "w").write("x")
_m = {"runtime": {"files": ["bin/ptts_ffi.dll", "bin/libunwind.dll"], "library": "bin/ptts_ffi.dll", "fast": "abc"}, "models": {}, "voices": {}, "cal": {}}
# AVX2 is asked of the processor on Windows alone: off Windows (CI's runner) the answer is no and OnjLouis's runtime is
# used; on a Windows PC the answer is the processor's, and the build follows it
_avx2, _lib = phonon.cpu_avx2(), phonon.runtime_library(tmp, _m)
check("Fasih's runtime build is used only where the processor has AVX2 (Windows)",
      isinstance(_avx2, bool) and (os.name == "nt" or not _avx2) and _lib.endswith("ptts_ffi_fast.dll" if _avx2 else "ptts_ffi.dll"),
      (_avx2, _lib))
_m["runtime"]["fast_failed"] = True
check("a build that failed to start is no longer tried", phonon.fast_library(tmp, _m) is None)
check("a model alone, without the runtime, offers nothing", phonon.voices(tmp) == [])
phonon.write_manifest(tmp, {"runtime": {"files": ["bin/ptts_ffi.dll", "bin/libunwind.dll"], "library": "bin/ptts_ffi.dll"},
    "models": {"ar": {"dir": "models/ar", "languages": ["ar"]}, "base": {"dir": "models/base", "languages": ["en", "fr", "de", "es", "pt"]}},
    "voices": {"Freya": {"language": "en", "gender": "female"}, "Coralie": {"language": "fr", "gender": "female"}}})
vs = phonon.voices(tmp)
check("Arabic voices are listed first, the default voice file is not a voice", [v for v in vs if v[2] == "ar"] ==
      [("phonon:ar:Asma", "Asma", "ar"), ("phonon:ar:Bilal", "Bilal", "ar")], vs)
check("other voices take their language from Gradium's catalogue, else the model's first",
      ("phonon:base:Coralie", "Coralie", "fr") in vs and ("phonon:base:Freya", "Freya", "en") in vs and
      ("phonon:base:Unknown One", "Unknown One", "en") in vs, vs)
check("a voice id names its model and voice", phonon.parse("phonon:base:Unknown One") == ("base", "Unknown One"))

# --- settings ---
check("settings start at their defaults", phonon.settings(tmp) == phonon.DEFAULT_SETTINGS)
phonon.save_settings(tmp, dict(phonon.DEFAULT_SETTINGS, own_diacritics=True, variation=30, bogus=1))
s = phonon.settings(tmp)
check("settings are saved, and nothing else is", s["own_diacritics"] is True and s["variation"] == 30 and "bogus" not in s)
open(os.path.join(tmp, phonon.SETTINGS), "w").write('{"gpu": "yes", "variation": 5}')
time.sleep(0.01); os.utime(os.path.join(tmp, phonon.SETTINGS), (time.time() + 5, time.time() + 5))
s = phonon.settings(tmp)
check("a setting of the wrong kind is ignored", s["gpu"] is False and s["variation"] == 5, s)

# --- rate, pitch, volume ---
P = phonon.Engine.params
cal = {"gain_db": 0.0, "pace": 1.0}
check("at 50 a voice speaks at its measured pace and level", P(50, 50, 50, False, cal)[:3] == (1.0, 1.0, 1.0))
check("rate follows Fasih's voices: twice as fast at 100, half at 0", abs(P(100, 50, 50, False, cal)[0] - 2.0) < 1e-9 and
      abs(P(0, 50, 50, False, cal)[0] - 0.5) < 1e-9)
check("Rate boost makes it 2.3 times faster again, within what the host takes", abs(P(100, 50, 50, True, cal)[0] - 4.6) < 1e-9
      and P(100, 50, 50, True, {"pace": 2.0})[0] <= 7.5)
check("a voice measured as slower is sped up at every rate", abs(P(50, 50, 50, False, {"pace": 1.1})[0] - 1.1) < 1e-9)
check("volume follows Fasih's curve", abs(P(50, 50, 100, False, cal)[2] - 2.0) < 1e-9 and abs(P(50, 50, 0, False, cal)[2] - 0.25) < 1e-9)
check("pauses inside a sentence get shorter as the rate goes up", P(100, 50, 50, False, cal)[3] < P(50, 50, 50, False, cal)[3])

# --- the measures ---
import math
sine = [0.1 * math.sin(2 * math.pi * 1000 * i / 24000) for i in range(48000)]
check("loudness of a 1 kHz sine at -20 dBFS peak is about -23 LUFS", abs(phonon.lufs(sine) - (-23.0)) < 0.7, phonon.lufs(sine))
gap = sine[:12000] + [0.0] * 4800 + sine[:12000]
check("speaking time leaves a long pause out", abs(phonon.speaking_seconds(gap) - 1.0) < 0.03, phonon.speaking_seconds(gap))
low = [0.1 * math.sin(2 * math.pi * 100 * i / 24000) for i in range(24000)]
b = phonon.bands(low)
check("a low tone lies in the low band", b[0] > -1.0 and b[2] < -30, b)

# --- the text skips Fasih's diacritizer only when asked ---
src = open(os.path.join(REPO, "addon_src", "arabic_pipeline.py"), encoding="utf-8").read()
check("the pipeline leaves the diacritizer out only for a Phonon voice set to its own diacritics",
      'own = bool(options.get("skip_diacritizer"))' in src and "if diacritize and not own and _boot():" in src)
drv = open(os.path.join(REPO, "addon_src", "synthDrivers", "fasih", "__init__.py"), encoding="utf-8").read()
check("the driver sets it per utterance, from the main voice", 'arabic_pipeline.options["skip_diacritizer"] = primary.startswith("phonon:")' in drv)
sys.path.insert(0, os.path.join(REPO, "scripts"))
import ar_prep
check("Fasih's own voices still get the spoken short vowel before hamzat al-wasl",
      ar_prep.mark_wasl("فِي الْبَيْتِ") == "فِ ٱلْبَيْتِ", ar_prep.mark_wasl("فِي الْبَيْتِ"))
check("a Phonon voice gets the word as it is written (and the helping vowel all the same)",
      ar_prep.mark_wasl("فِي الْبَيْتِ", shorten=False) == "فِي ٱلْبَيْتِ" and ar_prep.mark_wasl("مِنْ الْبَيْتِ", shorten=False) == "مِنَ ٱلْبَيْتِ")
check("the driver asks for the written spelling only for a Phonon main voice",
      'arabic_pipeline.options["standard_spelling"] = primary.startswith("phonon:")' in drv)
import ast as _ast
_src = drv[drv.index("def _neural_pieces"):]
_src = _src[:_src.index("\n\n\n")]
_g = {"re": __import__("re")}; exec(_src, _g)
_long = "كلمة " * 200 + "نهاية."
check("a long sentence is cut at the limit the user set", max(len(x) for x in _g["_neural_pieces"](_long, 400)) <= 401)
check("0 leaves every sentence whole, however long", _g["_neural_pieces"](_long + " جملة ثانية.", 0) == [_long, "جملة ثانية."],
      [len(x) for x in _g["_neural_pieces"](_long + " جملة ثانية.", 0)])
check("the setting is in Speech settings, 400 by default", 'NumericDriverSetting("pieceLimit"' in drv and "defaultVal=400" in drv)
check("compact and premium voices follow the same limit (0: none)",
      'limit = int(arabic_pipeline.options.get("piece_limit", 400))' in drv and "if limit and len(piece) > limit" in drv and "len(piece) > 400" not in drv)
shutil.rmtree(tmp, ignore_errors=True)

# --- a stop reaches the host at once, even while it holds the start of a sentence back (a stand-in host) ---
# The stand-in sends nothing for its first sentence until it gets 'C' (or, after 3 s, a block and the end); the second
# sentence gets a block at once.
FAKE = r'''
import struct, sys, threading
inp, out = sys.stdin.buffer, sys.stdout.buffer
lock, seen = threading.Lock(), threading.Event()
def reply(blocks):
    with lock:
        for b in blocks:
            out.write(struct.pack("<I", len(b) // 2) + b)
        out.write(struct.pack("<I", 0)); out.flush()
k = 0
while True:
    c = inp.read(1)
    if not c or c == b"Q":
        break
    if c == b"C":
        if k == 1 and not seen.is_set():
            seen.set(); reply([])
        continue
    n = struct.unpack("<I", inp.read(4))[0]; inp.read(n + 28); k += 1
    if k == 1:
        threading.Timer(3.0, lambda: seen.is_set() or (seen.set(), reply([b"\x10\x27" * 480]))).start()
    else:
        reply([b"\x10\x27" * 480])
'''
fh = phonon.Host("stand-in", "lib", os.path.join(tempfile.gettempdir(), "a", "b"), "ar")
fh.proc = subprocess.Popen([sys.executable, "-c", FAKE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
ev = threading.Event()
threading.Timer(0.05, ev.set).start()
t0 = time.time()
got = b"".join(fh.speak("نَعَمْ", cancel=ev))
check("a stop set while the host holds the start back ends the sentence at once, with nothing played",
      not got and time.time() - t0 < 1.0, (len(got), round(time.time() - t0, 2)))
time.sleep(0.1)       # the watcher has seen the reply end: it must not stop the next sentence
check("the next sentence is not stopped by the stop before it", len(b"".join(fh.speak("مِيم", cancel=threading.Event()))) == 960)
fh.close()

# --- phonon_host, when a runtime and a model are given ---
lib, model = os.environ.get("FASIH_TEST_PHONON_LIB"), os.environ.get("FASIH_TEST_PHONON_MODEL")
host = os.path.join(REPO, "addon_src", "phonon_host", "phonon_host")
if lib and model and os.path.isfile(host):
    h = phonon.Host(host, lib, model, "ar")
    with h.lock:
        h.prepare("Bilal", "ar", 0.0, "نَعَمْ")
        pcm = b"".join(h.speak("فُتِحَ البَابُو.", 1.0, 1.0, 1.0, (0, 0, 0), 0.3))
        check("the host speaks, with no silence left at either end", len(pcm) > 24000 and
              max(abs(v) for v in struct.unpack("<720h", pcm[:1440])) > 300, len(pcm))
        ev = threading.Event(); n = 0
        for blk in h.speak("ذَهَبَ الوَلَدُ إِلَى المَدْرَسَةِ صَبَاحًا، وَقَرَأَ كِتَابًا جَدِيدًا عَنِ التَّارِيخِ.", 1.0, 1.0, 1.0, (0, 0, 0), 0.3, ev):
            n += 1
            ev.set()
        t0 = time.time()
        pcm2 = b"".join(h.speak("مَرْحَبًا", 2.0, 1.1, 1.0, (0, 0, 0), 0.2))
        check("after a stop, the next sentence comes at once", pcm2 and time.time() - t0 < 2.0)
        fast = b"".join(h.speak("فُتِحَ البَابُو.", 4.6, 1.0, 1.0, (0, 0, 0), 0.06))
        check("at Rate boost speed the sound is about 4.6 times shorter", 3.5 < len(pcm) / max(1, len(fast)) < 6.0, len(pcm) / max(1, len(fast)))
    h.close()
else:
    print("skipped the host (FASIH_TEST_PHONON_LIB or FASIH_TEST_PHONON_MODEL missing)")
print("\n%d failure(s)" % fails)
if __name__ == "__main__":
    sys.exit(1 if fails else 0)
