"""Neural voices (2.2): optional downloads run by neural_host, never inside NVDA.

Always checked: with nothing (or only part) downloaded no neural voice is offered; text pieces and token ids.
With FASIH_TEST_NEURAL (a neural folder laid out as the downloader leaves it, with a Linux libonnxruntime.so),
FASIH_NEURAL_HOST (addon_src/neural_host/neural_host), FASIH_TEST_RHVOICE_LIB and FASIH_TEST_ADDON: the driver lists
the neural voices tagged "neural", one speaks Arabic with its Latin text read by Fasih's English voice, a stop ends
it, and a compact voice never starts the neural host."""
import json, os, shutil, struct, sys, tempfile, threading, time, types, importlib, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DRV = os.path.join(REPO, "addon_src", "synthDrivers", "fasih")
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra)))
    fails += not ok


spec = importlib.util.spec_from_file_location("fasih_neural_test", os.path.join(DRV, "neural.py"))
neural = importlib.util.module_from_spec(spec)
spec.loader.exec_module(neural)
tmp = tempfile.mkdtemp()

# ---------- nothing neural until everything needed is downloaded ----------
base = os.path.join(tmp, "empty")
check("no download: no neural voice", neural.voices(base) == [] and neural.ready(base) is None)
os.makedirs(os.path.join(base, "text"))
os.makedirs(os.path.join(base, "models"))
for f in ("onnxruntime.dll", "text/__init__.py", "models/m.onnx"):
    open(os.path.join(base, f), "wb").close()
neural.write_manifest(base, {"runtime": {"files": ["onnxruntime.dll", "text/__init__.py"], "library": "onnxruntime.dll"},
                             "models": {"m": {"files": ["models/m.onnx"], "speaker_count": 2}}, "vocoders": {}})
check("runtime and a model but no vocoder: still no neural voice", neural.voices(base) == [])
neural.write_manifest(base, {"runtime": {"files": ["onnxruntime.dll", "text/__init__.py"], "library": "onnxruntime.dll"},
                             "models": {"m": {"files": ["models/m.onnx"], "speaker_count": 2, "short": "M"}},
                             "vocoders": {"v": {"files": ["vocoders/v.onnx"]}}})
check("a vocoder in the list but not on disk: no neural voice", neural.voices(base) == [])
check("only ids that start with neural: are neural", neural.is_neural("neural:m:1") and not neural.is_neural("Riad")
      and not neural.is_neural("Neural Riad") and neural.parse("neural:mixer128:3") == ("mixer128", 3))
p = neural.Engine.params(50, 50, 50)
check("rate, pitch and volume at 50 leave the model as it is: %s" % (p,), p == (1.0, 1.0, 1.0, 1.0))
p = neural.Engine.params(100, 50, 50, True)
check("Rate boost at 100: the model at most 1.5x, the rest by WSOLA: %s" % (p,), p[0] == 1.5 and abs(p[0] * p[1] - 4.6) < 0.01)

for src, want in (("بِٱللَّهِ", "بِللَّاهِ"), ("وَٱللَّهِ", "وَللَّاهِ"), ("لِلَّهِ", "لِلَّاهِ"), ("ٱللَّهُ أَكْبَرُ", "أَللَّاهُ أَكْبَرُ"),
                  ("سُبْحَانَ ٱللَّهِ", "سُبْحَانَ اللَّاهِ"), ("ذَهَبُوا.", "ذَهَبُو."), ("اذْهَبْ", "إِذْهَبْ"),
                  ("قَالَ، ٱلْوَلَدُ", "قَالَ، أَلْوَلَدُ"), ("مُسْتَشْفًى", "مُسْتَشْفَى"), ("اللهو", "أَللهو"),
                  ("رَأَيْتُ مُسْتَشْفًى كَبِيرًا", "رَأَيْتُ مُسْتَشْفً كَبِيرَا"), ("وَٱلرَّحْمَٰنُ", "وَالرَّحْمَانُ"),
                  ("قَالَ هَذَا ٱلرَّجُلُ", "قَالَ هَاذَا الرَّجُلُ"), ("وَلِذَلِكَ نَجَحْنَا", "وَلِذَالِكَ نَجَحْنَا"),
                  ("وَلَكِنَّهُ", "وَلَاكِنَّهُ"), ("جَاءَ عَمْرٌو", "جَاءَ عَمْر"), ("عَمْرٌو جَاءَ", "عَمْرٌ جَاءَ"), ("أُولَئِكَ هُمْ", "أُلَائِكَ هُمْ"),
                  ("ذَهَبْنَا إِلَى ٱلسُّوقِ", "ذَهَبْنَا إِلَى السُّوقِ")):
    got = neural.fix_text(src)
    nfc = lambda x: __import__("unicodedata").normalize("NFC", x)
    check("front end fix: %s -> %s" % (src, want), nfc(got) == nfc(want), got)
t = neural._long_final_naa("l a n aa _+_ m u E a l _dbl_ i m _+_ < i n _dbl_ a n aa . _+_ _eos_".split())
check("-nā inside a sentence and a long a at a pause are lengthened: %s" % " ".join(t),
      " ".join(t) == "l a n aa aa _+_ m u E a l _dbl_ i m _+_ < i n _dbl_ a n aa aa . _+_ _eos_")

# ---------- a reply the driver stops reading (speech cancelled) does not reach the next sentence ----------
# A stand-in for neural_host that speaks its protocol: one 2-sample block per token id (its samples are the id), a 'C'
# ends the reply at the next block. The driver leaves the loop over the blocks when speech is cancelled; the rest of
# that reply must not be played as the next sentence.
FAKE_HOST = r"""
import os, select, struct, sys, time
i, o = sys.stdin.buffer, sys.stdout.buffer
def rd(n):
    b = b""
    while len(b) < n:
        c = os.read(i.fileno(), n - len(b))
        if not c: sys.exit(0)
        b += c
    return b
while True:
    c = rd(1)
    if c == b"Q": break
    if c != b"S": continue
    n = struct.unpack("<I", rd(4))[0]; rd(28); ids = struct.unpack("<%dq" % n, rd(8 * n))
    for v in ids:
        time.sleep(0.05)
        if select.select([i.fileno()], [], [], 0)[0] and rd(1) == b"C": break
        o.write(struct.pack("<I", 2) + struct.pack("<2h", v, v)); o.flush()
    o.write(struct.pack("<I", 0)); o.flush()
"""
import subprocess
if os.name != "nt":
    hs = neural.Host("unused", tmp, {"files": ["m"]}, {"files": ["v"], "rate": 22050})
    hs.proc = subprocess.Popen([sys.executable, "-c", FAKE_HOST], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
    stop = threading.Event()
    for block in hs.speak([1, 2, 3, 4, 5], cancel=stop):
        stop.set()                    # speech is cancelled while the first block plays
        if stop.is_set():
            break                     # as the driver does
    got = [struct.unpack("<2h", b)[0] for b in hs.speak([9, 9, 9])]
    check("after a cancelled sentence, the next one is heard, not the rest of the old one: %s" % got, got == [9, 9, 9])
    hs.close()
nb = os.environ.get("FASIH_TEST_NEURAL")
if nb:
    ids = neural.token_ids(nb, "مَرحَبًا بِكُم")
    check("token ids for diacritized Arabic (%d)" % len(ids), len(ids) > 8)
    check("text with no Arabic gives no ids", neural.token_ids(nb, "Hello 123") == [])
    fe = neural.front_end(nb)
    check("نَشَرَتْ is not read from the irregular-word table (it was English \"nit\")",
          " ".join(fe.symbols[i] for i in neural.token_ids(nb, "نَشَرَتْ")).startswith("n a $ a r a t"))
    sym = lambda t: " ".join(fe.symbols[i] for i in neural.token_ids(nb, t))
    check("كَانَ and وَاحِدٌ keep their long a; وَٱسْتَمَعَ does not get one: " + sym("كَانَ وَاحِدٌ وَاسْتَمَعَ"),
          sym("كَانَ وَاحِدٌ وَاسْتَمَعَ").startswith("k aa n a _+_ w aa H i d u n _+_ w a s t"))

rl, ad = os.environ.get("FASIH_TEST_RHVOICE_LIB"), os.environ.get("FASIH_TEST_ADDON")
if nb and rl and ad and os.environ.get("FASIH_NEURAL_HOST"):
    cfg = os.path.join(tmp, "cfg")
    os.makedirs(os.path.join(cfg, "Fasih-config"))
    os.symlink(nb, os.path.join(cfg, "Fasih-config", "neural"))
    sys.path.insert(0, os.path.join(ad, "sapi"))
    os.environ["FASIH_NVDA_CONFIG"] = cfg
    os.environ["LOCALAPPDATA"] = tmp
    import fasih_sapi_host as h
    h.install_stand_ins()

    class Point:
        def __init__(self): self.handlers = []
        def register(self, f): self.handlers.append(f)
        def unregister(self, f): self.handlers.remove(f)
        def notify(self, **kw):
            for f in list(self.handlers): f(**kw)
    done = Point()
    sys.modules["synthDriverHandler"].synthDoneSpeaking = done
    synth_pkg = types.ModuleType("synthDrivers"); synth_pkg.__path__ = [os.path.join(ad, "synthDrivers")]
    sys.modules["synthDrivers"] = synth_pkg
    fasih = importlib.import_module("synthDrivers.fasih")
    fasih.getLibraryPaths = lambda: [rl]
    fasih._apply_quality = lambda st, packs_only=False: fasih._fill_missing_packs(st)   # 2.22: only the bundled voices' first files
    convert = importlib.import_module("synthDrivers.fasih.convert")
    t = convert.Target()
    s = convert.new_synth(t)
    vs = s._get_availableVoices()
    nv = [v for v in vs if v.startswith("neural:")]
    check("the driver lists the neural voices: %s" % nv[:4], len(nv) >= 4)
    en = [v for v in s._get_availableSecondaryvoices() if v.startswith("neural:")]
    check("English neural voices are secondary voices, not main ones: %s" % en,
          all(neural.voices(nb) and v not in vs for v in en) and (not os.path.isfile(os.path.join(nb, "models", "en-mixer128.json")) or en))
    check("each neural voice is tagged neural, and no other voice is",
          all(vs[v].displayName.endswith(", neural") for v in nv)
          and not any("neural" in vs[v].displayName for v in vs if v not in nv), [vs[v].displayName for v in vs])
    q = s._SynthDriver__tts_queue

    def speak(voice, text, rate=50):
        ev = threading.Event()
        convert.configure(s, voice, "auto", rate, 50, 50, boost=False)
        player = s._SynthDriver__player
        rates = []
        orig = player.set_sample_rate
        player.set_sample_rate = lambda r: (rates.append(r), orig(r))
        f = lambda synth=None: ev.set()
        done.register(f)
        s.speak([text])
        ev.wait(60)
        done.unregister(f)
        player.set_sample_rate = orig
        return rates

    compact = [v for v in vs if not v.startswith("neural:")][0]
    speak(compact, "ذهب الطالب إلى المدرسة.")
    check("a compact voice never starts the neural host", s._neural.hosts == {})
    rates = speak(nv[0], "ذهب الطالب إلى المدرسة، وقال: Hello my friend.")
    check("a neural voice speaks Arabic at its vocoder's rate and its Latin text with the English voice: %s" % rates,
          22050 in rates and any(r != 22050 for r in rates))
    check("the neural host stays loaded for the next sentence", len(s._neural.hosts) == 1)
    s.terminate()
else:
    print("skip the driver part (FASIH_TEST_NEURAL, FASIH_NEURAL_HOST, FASIH_TEST_RHVOICE_LIB or FASIH_TEST_ADDON missing)")

# NVDA's volume: a neural voice follows the curve of Fasih's RHVoice voices, measured through the driver (integrated
# LUFS relative to volume 50 on Riad, Aseel, Samar Premium and Jenny)
import math
for vol, want_db in [(0, -12.04), (10, -7.96), (25, -4.08), (50, 0.0), (75, 3.52), (100, 6.02)]:
    got_db = 20 * math.log10(neural.volume_gain(vol))
    check("volume_gain(%d) is %.2f dB" % (vol, want_db), abs(got_db - want_db) < 0.05, round(got_db, 2))
_g = [neural.volume_gain(v) for v in range(101)]
check("volume_gain rises with the volume", all(b > a for a, b in zip(_g, _g[1:])))
check("volume_gain clamps outside 0..100", neural.volume_gain(-5) == neural.volume_gain(0)
      and neural.volume_gain(150) == neural.volume_gain(100))
check("Engine.params uses volume_gain", neural.Engine.params(50, 50, 10)[3] == neural.volume_gain(10))

# 3.0: Khaled Neural (a model of the letters themselves) gets only the fixes it needs
for src, want in [
    ("ٱلْإِنْسَانُ كَائِنٌ ٱجْتِمَاعِيٌّ.", "أَلْإِنْسَانُ كَائِنٌ ٱجْتِمَاعِيٌّ."),
    ("ٱذْهَبُوا، ٱشْتَرَيْتُ ٱلْكِتَابَ.", "إِذْهَبُوا، إِشْتَرَيْتُ ٱلْكِتَابَ."),
    ("هَٰذَا ٱلْكِتَابُ.", "هَٰذَا ٱلْكِتَابُ."),
    ("هَؤُلَاءِ أُولَٰئِكَ ٱلنَّاسُ.", "هَاؤُلَاءِ أُلَائِكَ النَّاسُ."),
    ("وَسَائِلُ ٱلدِفَاعِ.", "وَسَائِلُ الدِّفَاعِ."),
    ("وَٱلشَّمْسُ وَٱلْقَمَرُ.", "وَالشَّمْسُ وَٱلْقَمَرُ."),
    ("ثُمَّ ٱلْتَقَى بِهِ.", "ثُمَّ ٱلْتَقَى بِهِ."),
]:
    got = neural.fix_chars(src)
    check("fix_chars %s" % src, got == want, got)

# Latin text for an English neural or Phonon voice: Arabic punctuation riding with a Latin run is given in its Latin
# form, and a dot inside a name (the next letter lowercase) becomes a space; abbreviations of single letters, numbers
# and a full stop missing its space keep their dots
for src, want in [("Save\u060c", "Save,"), ("OK\u061f", "OK?"), ("a\u061b b", "a; b"), ("3\u066b5 and 1\u066c000", "3.5 and 1,000"),
                  ("package.json", "package json"), ("www.example.com", "www example com"), ("README.md", "README md"),
                  ("Node.js", "Node js"), ("Done.Next", "Done.Next"), ("e.g. this", "e.g. this"),
                  ("the U.S. team", "the U.S. team"), ("version 2.2", "version 2.2"), ("End. Next", "End. Next"),
                  ("Hello world.", "Hello world.")]:
    got = neural.latin_text(src, "en")
    check("latin_text %r" % src, got == want, got)
# the rules are English ones: a French or German voice's Latin text is left as written
for lang in ("fr", "de", "", None):
    got = neural.latin_text("package.json\u060c", lang)
    check("latin_text leaves a %r voice's text unchanged" % lang, got == "package.json\u060c", got)
check("latin_text: an English voice with a region (en-us, en_GB) gets the rules",
      (neural.latin_text("Save\u060c", "en-us"), neural.latin_text("Save\u060c", "en_GB")) == ("Save,", "Save,"))
drv_src = open(os.path.join(DRV, "__init__.py"), encoding="utf-8").read()
_emit = drv_src[drv_src.index("def emit_latin"):][:1800]
check("the driver gives a neural or Phonon voice its Latin text through latin_text, with that voice's own language",
      "_neural_mod.latin_text(chunk, lang)" in _emit and "self._neural_voices()" in _emit)

shutil.rmtree(tmp, ignore_errors=True)
print("\n%d failure(s)" % fails)
if __name__ == "__main__":     # 2.23: pytest can import the file without it exiting
    sys.exit(1 if fails else 0)
