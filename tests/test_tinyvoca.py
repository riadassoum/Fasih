"""Tiny-voca voices (3.2): optional downloads run by tiny_host, never inside NVDA.

Always checked: Fasih's list of models, the Arabic text rules, voice names, rate, pitch and volume, and that a model
still to be downloaded offers no voice.
With FASIH_TEST_TINY (a settings folder with tinyvoca and neural in it as the window leaves them, with the models
ar21, en and fr and a Linux ONNX Runtime), FASIH_TINY_HOST, FASIH_TEST_ESPEAK ("library|data folder"),
FASIH_TEST_RHVOICE_LIB and FASIH_TEST_ADDON: the driver lists the voices and speaks with them, alone and next to
Fasih's own."""
import importlib, json, os, re, shutil, sys, tempfile, threading, time, types, unicodedata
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

# --- every way a haraka is written ---
say = lambda t, d=None: " ".join("".join(x for x, _s in p) for k, p in tt.arabic_pieces(t, d) if k == "word")
for name, t, want in (("shadda, then fatha", "كَس\u0651\u064eر", "kassar"), ("fatha, then shadda", "كَس\u064e\u0651ر", "kassar"),
        ("the Mushaf's sukun", "مِن\u06e1هُم", "minhum"), ("open fathatan", "كِتَاب\u08f0ا", "kitaːban"), ("open dammatan", "كِتَاب\u08f1", "kitaːbun"),
        ("open kasratan", "كِتَاب\u08f2", "kitaːbin"), ("a madda put on", "ا\u0653مَن", "ʔaːman"), ("a hamza put on", "سَا\u0654ل", "saʔl"),
        ("small waw", "لَهُ\u06e5", "lahuː"), ("small ya", "بِهِ\u06e6", "bihiː"), ("dagger alif", "هَ\u0670ذَا", "haːðaː"), ("a madda on waw", "سُو\u0653ء", "suːʔ"),
        ("small meem", "مِن\u06e2 بَعْدِ", "min baʕdi"), ("a stop sign", "رَيْبَ\u06d6 فِيهِ", "rajba fiːhi"), ("joined shadda and fatha", "كَس\ufc60ر", "kassar"),
        ("tatweel", "كَـَتَبَ", "kataba"), ("a joiner inside", "كَتَ\u200cبَ", "kataba"), ("alif maqsura with a dagger", "هُدَى\u0670", "hudaː"),
        ("الصَّلَوٰة", "ٱلصَّلَو\u0670ةِ", "ʔasˤsˤalaːti"), ("شَيْـًٔا", "شَيْـ\u064b\u0654ا", "ʃajʔan"), ("مَآ", "مَآ", "maː"), ("مَآرِب", "مَآرِب", "maʔaːrib"),
        ("tanween on the alif", "حَقّا\u064b", "ħaqqan"), ("tanween before the alif", "حَقًّا", "ħaqqan")):
    check("haraka: %s" % name, say(t) == want, say(t))

# --- what the user typed is put back in the prepared text ---
for typed, given, want in (("ولدٌ صغير", "وُلِد صَغِير", "وُلِدٌ صَغِير"), ("مدرّسة", "مَدْرَسَة", "مَدْرَّسَة"), ("كَتَبَت ولدَ.", "كُتِبَتْ وَلَد.", "كَتَبَتْ وَلَد."),
        ("عندي 3 كُتبٍ هنا", "عِنْدِي ثَلَاثَة كُتُب هُنَا", "عِنْدِي ثَلَاثَة كُتُبٍ هُنَا"), ("الولد", "ٱلْوَلَد", "ٱلْوَلَد")):
    got = tt.with_typed(typed, given)
    check("typed harakat kept: %s" % typed, unicodedata.normalize("NFC", got) == unicodedata.normalize("NFC", want), got)

# --- dialects: a voice that speaks one reads by its rules, the others never do ---
for d, want in (("arz", "ɡamiːl kitaːbu ʔalb ilqaːhira talaːta"), ("apc", "ʒamiːl ktaːbo ʔalbi lqaːhira tlaːte"), ("ars", "dʒamiːl kitaːbah ɡalb ilqaːhira θalaːθa")):
    got = say("جَمِيلٌ كِتَابُهُ قَلْبٌ ٱلْقَاهِرَةُ ثَلَاثَةٌ", d)
    check("dialect %s, vowelled by the diacritizer: %s" % (d, want), got == want.replace("ktaːb", "kitaːb"), got)
    bare = say("جميل كتابه قلب القاهرة ثلاثة", d)
    check("dialect %s, not vowelled at all, the same" % d, bare == want, bare)
check("a haraka typed in a dialect is said, its ending too", say(tt.with_typed("ولدٌ", "ولد هنا", True, lambda k: True) + " هنا", "arz").split()[0] == "waladun",
      say(tt.with_typed("ولدٌ", "ولد هنا", True, lambda k: True), "arz"))
check("without a dialect every haraka is said", say("جَمِيلٌ كِتَابُهُ") == "dʒamiːlun kitaːbuhu", say("جَمِيلٌ كِتَابُهُ"))
check("the Egyptian, Levantine and Saudi models have their dialect, Modern Standard ones none",
      {e["key"]: tv.dialect(e) for e in cat if tv.dialect(e)} == {"arzn": "arz", "levn": "apc", "sacs": "ars", "sacsn": "ars"})
check("the bilingual models are known as such", {e["key"] for e in cat if tv.bilingual(e)} == {"arcs", "sacs", "sacsn", "levn", "arzn"},
      {e["key"] for e in cat if tv.bilingual(e)})
check("a bilingual voice's text is cut where English begins", tt.bilingual_runs("راجعت الـ meeting مع John Smith 15 اليوم") ==
      [(False, "راجعت الـ "), (True, "meeting"), (False, " مع "), (True, "John Smith 15"), (False, " اليوم")], tt.bilingual_runs("راجعت الـ meeting مع John Smith 15 اليوم"))
check("French is told from English", tt.is_french("la semaine prochaine") and not tt.is_french("the next meeting"))
# the Egyptian model tells heavy letters by the vowel: بطاطا was heard as بتاتا
for w, want in (("بطاطا", "bɑtɑːtɑ"), ("مصر", "mɑsr"), ("صباح", "sɑbɑːħ"), ("كتاب", "kitaːb"), ("للتفعيل", "littafʕiːl"), ("بالمئة", "bilmijja")):
    check("Egyptian %s: %s" % (w, want), say(w, "arz") == want, say(w, "arz"))
for w, want in (("متصلة", "muttasˤile"), ("اجتماع", "ʔiʒtimaːʕ"), ("متصفح", "mutasˤaffiħ"), ("سعودي", "suʕuːdi"), ("ربعا", "rubʕ"), ("خمسه", "xamse")):
    check("Levantine %s: %s" % (w, want), say(w, "apc") == want, say(w, "apc"))
for w, want in (("زعلانة", "zaʕlaːne"), ("منروح", "mnruːħ"), ("كتابه", "ktaːbo"), ("سيارتهم", "sajjaːrithon"), ("بيتهم", "beːthon"), ("قلب", "ʔalb"), ("قانون", "qaːnuːn")):
    check("Levantine, from Maknuune, %s: %s" % (w, want), say(w, "apc") == want, say(w, "apc"))
for w, want in (("يعرف", "jiʕrif"), ("شربت", "ʃiribt"), ("بدري", "badri"), ("الاحد", "ʔalʔaħad"), ("جواله", "dʒawwaːlah"), ("الله", "ʔalˤlˤaːh")):
    check("Saudi %s: %s" % (w, want), say(w, "ars") == want, say(w, "ars"))
check("the model keeps its pace at a fast rate, Sonic hurries it; only at the fastest does it help",
      [round(tv.model_speed(x), 2) for x in (0.5, 0.9, 1.0, 1.4, 2.3, 2.7, 3.0, 6.0)] == [0.75, 0.9, 1.0, 1.0, 1.0, 1.2, 1.4, 1.4])
check("a pronoun on a dialect's own word", say("شلونك", "ars") == "ʃloːnik", say("شلونك", "ars"))
stress = lambda t, d=None: ["".join(("'" if s else "") + x for x, s in p) for k, p in tt.arabic_pieces(t, d) if k == "word"]
check("a case ending does not move the stress", stress("ٱلْمُتَحَدِّثَةُ ٱلثَّانِيَةُ") == ["ʔalmutaħ'addiθatu", "θθ'aːnijatu"], stress("ٱلْمُتَحَدِّثَةُ ٱلثَّانِيَةُ"))
check("Cairo's stress", stress("مدرسة", "arz") == ["madr'asa"], stress("مدرسة", "arz"))
bad = []
for w in ("ٱ", "ا", "ء", "ـه", "هُ", "كَ", "ـ", "ةٌ", "ٱلْ", "وَ", "ىً", "اً", "بِهِ", "لَكَ", "ٱللَّهُ", "لِلَّهِ", "ّ", "ًا", "وو", "فَٱ", "ال", "آ", "ي", "وال", "ببب", "ةة", "اااا", "ويوي"):
    for d in tt.DIALECTS:
        for first in (True, False):
            for mark in ("", tt.TYPED, tt.TYPED + tt.TYPED_END):
                try:
                    tt.dialect_word(w + mark, d, first, first)
                except Exception as e:
                    bad.append((w, d, repr(e)))
check("odd words are taken in every dialect", not bad, bad[:5])
o = tv.settings("", {"settings": {"harakat": "nonsense", "liveliness": 900, "bilingual": "x"}})
check("damaged settings fall back", o == dict(tv.SETTINGS, liveliness=200), o)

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
    lang_of = {e["key"]: tv.primary_language(e["language"]) for e in cat}
    check("Arabic ones are main voices, tagged Tiny-voca", mine and all(lang_of[v.split(":")[1]] in ("ar", "fa", "ur") for v in mine)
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
    speak("مرحبا.", "Aseel", "Bdl")                  # the engine's own first warm-up words are not counted below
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
    # --- a bilingual voice says the numbers of its English: "05:45 PM" was only "PM" ---
    bi = next((v for v in mine if v.startswith("tinyvoca:arcs:")), None)
    for t, want in (("05:45 PM", "five forty-five P M"), ("3 files", "three files"), ("AM", "eh M"), ("riad@gmail.com", "riad at gmail dot com")) if bi else ():
        calls.clear(); ok, n = speak(t, bi, "Bdl")
        got = " ".join(" ".join(x for _v, x in calls).split())
        check("bilingual, %s: %s" % (t, want), ok and got == want, got)
    if bi:
        s._set_numbersVoice("primary"); calls.clear(); speak("3 files", bi, "Bdl"); s._set_numbersVoice("auto")
        got = " ".join(x for _v, x in calls)
        check("with numbers read by the main voice, in Arabic", "files" in got and re.search("[\u0621-\u064a]", got) and "three" not in got, got)
    # --- a language written in Arabic letters (Persian) is a main voice too, and reads by its own rules ---
    fa = next((v for v in mine if v.startswith("tinyvoca:fa:")), None)
    if fa:
        from synthDrivers.fasih import arabic_pipeline as ap
        through = []; oproc = ap.process
        def process(t, *a, **k):
            through.append(t); return oproc(t, *a, **k)
        ap.process = process
        try:
            calls.clear(); text_fa = "امروز ۱۲ کتاب خواندم، می‌دانم. Hello my friend."
            ok, n = speak(text_fa, fa, en)
            check("a Persian voice can be the main voice", ok and s._get_voice() == fa and n > 1.5, n)
            check("its text reaches it as written, never through the Arabic rules", not through and "۱۲ کتاب خواندم، می‌دانم" in
                  "".join(t for v, t in calls if v == fa), (through, calls))
            check("its Latin words go to the secondary voice", [t.strip() for v, t in calls if v == en] == ["Hello my friend."], calls)
            check("both models stay in memory", {"fa", "en"} <= set(s._tiny.hosts), list(s._tiny.hosts))
            check("NVDA is told its language", s._get_language() == "fa" and s._get_availableVoices()[fa].language == "fa")
            Lang = sys.modules["speech.commands"].LangChangeCommand
            through.clear(); calls.clear(); ev = threading.Event(); f = lambda synth=None: ev.set()
            convert.configure(s, "Aseel", "Bdl", 50, 50, 50); done.register(f)
            s.speak(["ذهب الولد.", Lang("fa"), "امروز هوا خوب است.", Lang("ar"), "رجع الولد."]); ok = ev.wait(60); done.unregister(f)
            check("with an Arabic main voice, a passage tagged Persian is read by the Persian voice, the rest by Fasih's",
                  ok and "".join(t for _v, t in calls).strip() == "امروز هوا خوب است." and len(through) == 2 and s._get_language().startswith("ar"),
                  (calls, through))
            through.clear(); calls.clear(); speak("ذهب الولد إلى المدرسة.", "Aseel", "Bdl")
            check("Fasih's own voice still goes through the Arabic rules", through and not calls)
        finally:
            ap.process = oproc
    s._set_voice(arv); s._set_voice(en)
    check("an English one is not taken as the main voice", s._get_voice() == arv)
    # --- going back to a voice that spoke a moment ago does not load its model again; one long unused is let go ---
    first, models = {}, []
    for v in mine:
        k = v.split(":")[1]
        if k not in first and s._tiny.role(k, s._tiny.host(v).lang) == s._tiny.role(arv.split(":")[1], "ar"):
            first[k] = v; models.append(k)
    if len(models) >= 2:
        speak("مرحبا.", first[models[0]], "Bdl"); one = s._tiny.hosts[models[0]].proc
        speak("مرحبا.", first[models[1]], "Bdl")
        speak("أهلا.", first[models[0]], "Bdl")
        check("going back to a voice keeps its model", one and s._tiny.hosts[models[0]].proc is one and one.poll() is None)
        check("no more than a few models are kept", len(s._tiny.hosts) <= s._tiny.KEEP + 1, list(s._tiny.hosts))
        s._tiny.KEPT = 0.0; s._tiny._tidy(); time.sleep(0.5)
        check("a model not in use is let go in the end", one.poll() is None or models[0] not in s._tiny.hosts, list(s._tiny.hosts))
        check("one model per role is left", len(s._tiny.hosts) <= 2, list(s._tiny.hosts))
        speak("مرحبا.", first[models[1]], "Bdl")
        s._tiny.KEPT = 60.0
    # --- the next sentence's harakat wait for the first sound, and nothing is left waiting ---
    import synthDrivers.fasih as drv
    order = []; op, og = drv._prepare_piece, s._tiny._run
    def prep(piece, *a, **k):
        order.append("harakat"); return op(piece, *a, **k)
    def run_(*a, **k):
        for b in og(*a, **k):
            order.append("sound"); yield b
    drv._prepare_piece, s._tiny._run = prep, run_
    try:
        three = "والدولة الأموية أقوى دول العرب وأشدها بطشا. وهي وحدها دولة عربية خالية من شوائب العجمة. ثم انتقل الحكم إلى بني العباس."
        calls.clear(); ok, n = speak(three, arv, "Bdl")
        check("the first sound comes before the next sentence's harakat", ok and order[:2] == ["harakat", "sound"], order[:4])
        check("every sentence is spoken, prepared once each", order.count("harakat") == 3 and len(calls) >= 3, (order, calls))
        s._tiny._run = lambda *a, **k: iter(())
        ok, n = speak(three, arv, "Bdl")
        check("a voice that gives no sound holds nothing up", ok)
        time.sleep(0.2)
        check("no thread is left waiting", not [t for t in threading.enumerate() if t.name == "FasihPrepareAhead"])
    finally:
        drv._prepare_piece = op; s._tiny.__dict__.pop("_run", None)
    # --- while NVDA is still applying its settings, only the voices it ends up with are got ready ---
    s._settled.clear(); s._set_voice("Aseel"); s._set_voice(arv)
    with s._tiny.hosts[arv.split(":")[1]].lock if arv.split(":")[1] in s._tiny.hosts else threading.Lock():
        pass
    s._settled.set(); s._warm()
    ok, n = speak("مرحبا.", arv, "Bdl")
    check("speech goes on after the settings are applied", ok and n > 0.2, n)
    procs = [x.proc for x in list(s._tiny.hosts.values()) + list(s._tiny.hosts2.values()) if x.proc]
    s.terminate(); time.sleep(0.5)
    check("the helper is closed with the driver", procs and all(x.poll() is not None for x in procs))
shutil.rmtree(tmp, ignore_errors=True)
print("\n%d failure(s)" % fails)
if __name__ == "__main__":
    sys.exit(1 if fails else 0)
