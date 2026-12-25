"""Tiny-voca voices (3.2): optional downloads run by tiny_host, never inside NVDA.

Always checked: Fasih's list of models, the Arabic text rules, voice names, rate, pitch and volume, and that a model
still to be downloaded offers no voice.
With FASIH_TEST_TINY (a settings folder with tinyvoca and neural in it as the window leaves them, with the models
ar21, en and fr and a Linux ONNX Runtime), FASIH_TINY_HOST, FASIH_TEST_ESPEAK ("library|data folder"),
FASIH_TEST_RHVOICE_LIB and FASIH_TEST_ADDON: the driver lists the voices and speaks with them, alone and next to
Fasih's own."""
import importlib, json, os, re, shutil, sys, tempfile, threading, time, types
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE)
DRV = os.path.join(REPO, "addon_src", "synthDrivers", "fasih")
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra)))
    fails += not ok


pkg = types.ModuleType("fasih_t"); pkg.__path__ = [DRV]; sys.modules["fasih_t"] = pkg
tv = importlib.import_module("fasih_t.tinyvoca")
tt = importlib.import_module("fasih_t.tinyvoca_text")

# --- the list ---
cat = tv.catalogue()
check("every model has a key of its own", len({e["key"] for e in cat}) == len(cat) > 30)
bad = [e["key"] for e in cat if not re.fullmatch("[0-9a-f]{64}", e["sha256"]) or not e["voices"] or not e["symbols"]
       or not tv.front_end(e) or not (e.get("url") or re.fullmatch("[0-9a-f]{40}", e["revision"]) and e["file"])]
check("every model has its hash, a fixed version or address, voices and a way to read for it", not bad, bad)
bad = [(e["key"], v["id"]) for e in cat for v in e["voices"] if set(v.get("cal") or {}) < {"gain_db", "pace"}]
check("every voice was measured against Fasih's", not bad, bad)
check("Arabic is there, and many other languages", len({tv.primary_language(e["language"]) for e in cat}) >= 20
      and sum(e["language"].startswith("ar") for e in cat) >= 8)
labels = [tv.voice_label(e, v) for e in cat for v in e["voices"]]
check("no two voices have the same name", len(set(labels)) == len(labels), sorted(x for x in labels if labels.count(x) > 1)[:6])

# --- nothing before a download ---
tmp = tempfile.mkdtemp(); base = os.path.join(tmp, "tinyvoca")
check("no download: no voice", tv.voices(base) == [])

# --- Arabic text ---
ar = next(e for e in cat if e["key"] == "ar21")
sy = tt.Symbols(ar["symbols"])
for w in ("ٱ", "ا", "ء", "ب", "ّ", "", "ـ", "ٱلْ", "ى", "ة", "آ", "ٱللَّهِ", "لِلَّهِ", "لله", "رَحْمَٰن", "وَٱشْتَرَى", "بِٱسْمِ", "وَٱلِٱنْتِبَاهُ"):
    try:
        tt.arabic_word(w); ok = True
    except Exception as e:
        ok = repr(e)
    check("the word «%s» is taken" % w, ok is True, ok)
for a, b in (("هَٰذَا", "هَاذَا"),):
    check("%s has its hidden long a" % a, tt.arabic_word(a) == tt.arabic_word(b), (tt.arabic_word(a), tt.arabic_word(b)))

check("hamzat al-wasl after a prefix is silent", tt.arabic_word("وَٱشْتَرَى")[:3] == ["w", "a", "ʃ"], tt.arabic_word("وَٱشْتَرَى"))
zh = next(e for e in cat if e["key"] == "zh"); zs = tt.Symbols(zh["symbols"])
check("a Chinese voice has English sounds for Latin words", zs.english is not None and tt.latin_runs("你好 Windows 世界") ==
      [(False, "你好"), (True, "Windows"), (False, "世界")], tt.latin_runs("你好 Windows 世界"))

check("syllables are counted", tt.syllables([("word", [("m", 0), ("aɪ", 1)]), ("mark", ","), ("symbols", [("zh/n", 0), ("zh/i3", 0), ("en/w", 0), ("en/ɪ", 1)])]) == 3)

# --- driver ---
need = {k: os.environ.get(k) for k in ("FASIH_TEST_TINY", "FASIH_TINY_HOST", "FASIH_TEST_ESPEAK", "FASIH_TEST_RHVOICE_LIB", "FASIH_TEST_ADDON")}
if not all(need.values()):
    print("driver checks skipped (missing: %s)" % ", ".join(k for k, v in need.items() if not v))
else:
    ad = need["FASIH_TEST_ADDON"]
    os.environ["FASIH_NVDA_CONFIG"] = tmp; os.environ["LOCALAPPDATA"] = tmp
    sys.path.insert(0, os.path.join(ad, "sapi"))
    import fasih_sapi_host as h
    h.install_stand_ins()

    class Point:
        def __init__(self): self.handlers = []
        def register(self, f): self.handlers.append(f)
        def unregister(self, f): self.handlers.remove(f)
        def notify(self, **kw):
            for f in list(self.handlers): f(**kw)
    done = Point(); sys.modules["synthDriverHandler"].synthDoneSpeaking = done
    p = types.ModuleType("synthDrivers"); p.__path__ = [os.path.join(ad, "synthDrivers")]; sys.modules["synthDrivers"] = p
    fasih = importlib.import_module("synthDrivers.fasih"); fasih.getLibraryPaths = lambda: [need["FASIH_TEST_RHVOICE_LIB"]]
    fasih._apply_quality = lambda st, packs_only=False: fasih._fill_missing_packs(st)
    convert = importlib.import_module("synthDrivers.fasih.convert")
    s = convert.new_synth(convert.Target())
    check("the driver has the Tiny-voca engine", s._tiny is not None)
    check("the helper does not start by itself", not s._tiny.hosts)
    s._tiny.base = os.path.join(need["FASIH_TEST_TINY"], "tinyvoca")
    s.__dict__.pop("_neural_voices_cache", None)
    vs = s._get_availableVoices(); sec = s._get_availableSecondaryvoices()
    mine = [v for v in vs if v.startswith("tinyvoca:")]; others = [v for v in sec if v.startswith("tinyvoca:")]
    check("Arabic ones are main voices, tagged Tiny-voca", mine and all(tv.primary_language(next(e for e in cat if e["key"] == v.split(":")[1])["language"]) == "ar" for v in mine)
          and "Tiny-voca" in vs[mine[0]].displayName, mine)
    check("the others are secondary voices", {v.split(":")[1] for v in others} >= {"en", "fr"}, others)

    def speak(text, voice, secondary, rate=50):
        ev = threading.Event(); convert.configure(s, voice, secondary, rate, 50, 50)
        pl = s._SynthDriver__player; heard = [0.0]; o = pl.play; r = [24000]; oset = pl.set_sample_rate
        def play(b, *a, **k):
            heard[0] += len(b) / 2 / r[0]; return o(b, *a, **k)
        def setr(x):
            r[0] = x; return oset(x)
        pl.play, pl.set_sample_rate = play, setr
        f = lambda synth=None: ev.set(); done.register(f); s.speak([text]); ok = ev.wait(60); done.unregister(f)
        pl.play, pl.set_sample_rate = o, oset
        return ok, round(heard[0], 2)
    arv = mine[0]; en = next(v for v in others if v.startswith("tinyvoca:en:")); fr = next(v for v in others if v.startswith("tinyvoca:fr:"))
    ref = speak("ذهب الطالب إلى المدرسة صباحا.", "Aseel", "Bdl")
    check("Aseel alone never starts the helper", not s._tiny.hosts)
    text = "ذهب الطالب إلى المدرسة صباحا، وقال: Hello my friend."
    calls = []; ojob = s._tiny._job
    def job(host, voice, text, *a, **k):
        calls.append((voice, text)); return ojob(host, voice, text, *a, **k)
    s._tiny._job = job
    ok, n = speak("ذهب الطالب إلى المدرسة صباحا.", arv, "Bdl")
    check("an Arabic one speaks, about as long as Aseel: %s, %s" % (n, ref[1]), ok and calls and calls[-1][0] == arv and 0.7 < n / ref[1] < 1.4, calls)
    check("it was given Fasih's diacritized text", calls and re.search("[\u064b-\u0652]", str(calls[-1][1])), calls)
    calls.clear(); ok, n = speak(text, arv, en)
    check("an Arabic and an English one share a sentence: %s" % n, ok and {c[0] for c in calls} == {arv, en}, calls)
    calls.clear(); ok, n = speak(text, "Aseel", fr)
    check("Aseel with a French one: %s" % n, ok and {c[0] for c in calls} == {fr}, calls)
    _a, slow = speak("ذهب الطالب إلى المدرسة صباحا.", arv, "Bdl", 30); _a, fast = speak("ذهب الطالب إلى المدرسة صباحا.", arv, "Bdl", 90)
    check("rate changes it: %s, %s" % (slow, fast), slow > 1.5 * fast)
    for odd in ("ٱ", "ـــ", "123", "،،،", "ا", "😀", " ", "ب" * 700):
        ok, n = speak(odd, arv, en)
        check("odd text %r ends" % odd[:5], ok)
    s._set_voice(arv); s._set_voice(en)
    check("an English one is not taken as the main voice", s._get_voice() == arv)
    procs = [x.proc for x in list(s._tiny.hosts.values()) + list(s._tiny.hosts2.values()) if x.proc]
    s.terminate(); time.sleep(0.5)
    check("the helper is closed with the driver", procs and all(x.poll() is not None for x in procs))
shutil.rmtree(tmp, ignore_errors=True)
print("\n%d failure(s)" % fails)
if __name__ == "__main__":
    sys.exit(1 if fails else 0)
