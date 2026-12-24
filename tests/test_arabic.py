import re
"""Arabic regression tests for Fasih.  run: python3 tests/test_arabic.py
Tests that need no diacritizer always run. Full-pipeline tests (with Rawi) run when
RAWI_ORT_LIB points to a Linux onnxruntime library and rawi_host is built (see BUILD-NOTES.md)."""
import os, sys, re, types, unicodedata, importlib.util, subprocess, tempfile, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))
import ar_prep
fails = 0


def check(name, got, want):
    global fails
    n = lambda t: unicodedata.normalize("NFC", t) if isinstance(t, str) else t
    ok = n(got) == n(want)   # the order of shadda and its vowel does not matter to the voice
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n     got  {got}\n     want {want}"))


# pausal ending (waqf)
for src, want in [("مَرْحَبًا.", "مَرْحَبَا."), ("مَدْرَسَةٌ.", "مَدْرَسَة."), ("فَتًى.", "فَتَى."),
                  ("مَسَاءً.", "مَسَاء."), ("كِتَابٌ جَدِيدٌ.", "كِتَابٌ جَدِيد."), ("جَمِيلًا؟", "جَمِيلَا؟")]:
    check("waqf " + src, ar_prep.pausal_ending(src), want)

# waqf with shadda in either mark order, and sukun on a sun-letter lam
for src, want in [("ثُمَّ.", "ثُمّ."), ("حَقٌّ.", "حَقّ.")]:
    check("waqf shadda " + src, ar_prep.pausal_ending(src), want)
# accusative -an on a hamza after alif is read, as on an alif; other mid-phrase tanween is dropped
# 3.0: hamzat al-wasl (no test before): the article and the closed wasl list join, a sukun before them takes its
# helping vowel; an alif written without its hamza gets the hamza back where the word is known or vowelled
for src, want in [("مِنْ الصَّبْرِ", "مِنَ ٱلصَّبْرِ"), ("قال ابن خلدون", "قال ٱبن خلدون"), ("ثُمَّ اكْتُبْ", "ثُمَّ ٱكْتُبْ"),
                  ("فِي البَيْتِ", "فِ ٱلبَيْتِ"), ("قَالَ انَا احْمَد", "قَالَ أنَا أحْمَد"), ("ذهبت الى البيت", "ذهبت إلى ٱلبيت"),
                  ("قَالَ اِلَى", "قَالَ إِلَى"), ("قَالَ اَكْتُبُ", "قَالَ أَكْتُبُ"), ("انا هنا", "أنا هنا"),
                  ("وَهُوَ ٱلرَّحِيمُ", "وَهُوَ ٱلرَّحِيمُ"), ("رأيت اخر يوم", "رأيت آخر يوم")]:
    check("wasl " + src, ar_prep.mark_wasl(src), want)
check("light case keeps -an after alif and hamza", ar_prep.light_case("فَبِنَاءً عَلَى طَلَبِكُمْ"), "فَبِنَاءً عَلَى طَلَبِكُمْ")
check("light case keeps -an on a hamza over alif", ar_prep.light_case("ارْتَكَبَ خَطَأً كَبِيرًا هُنَا"), "ارْتَكَبَ خَطَأً كَبِيرًا هُنَا")
check("light case drops mid-phrase tanween", ar_prep.light_case("كِتَابٌ جَدِيدٌ هُنَا"), "كِتَاب جَدِيد هُنَا")
# a Latin island (a placeholder while the pipeline runs) is spoken apart: the word before it is pausal
check("waqf before a Latin island", ar_prep.pausal_ending("الْقِرَاءَةُ بَاءٌ \uE000 وَسِيلَةُ"), "الْقِرَاءَةُ بَاء \uE000 وَسِيلَة")
for src, want in [("الْسَّلَام", "السَّلَام"), ("لِلْتَّفَاعُل", "لِلتَّفَاعُل"), ("الْقَمَر", "الْقَمَر")]:
    check("sun lam " + src, ar_prep.normalize(src), want)

# hamzat al-wasl and helping vowels in connected speech
for src, want in [("مِنْ الْبَيْتِ", "مِنَ ٱلْبَيْتِ"), ("مِنْ الصَّبْرِ", "مِنَ ٱلصَّبْرِ"),
                  ("حُبِسَتْ السَّمَاءُ", "حُبِسَتِ ٱلسَّمَاءُ"), ("عَلَيْكُمْ السَّلَامُ", "عَلَيْكُمُ ٱلسَّلَامُ"),
                  ("فِي الْبَيْتِ", "فِ ٱلْبَيْتِ"), ("بِهَذَا الصَّوْتِ", "بِهَذَ ٱلصَّوْتِ"), ("عَلَى الْأَرْضِ", "عَلَ ٱلْأَرْضِ"), ("كِتَابًا الْيَوْمَ", "كِتَابًا ٱلْيَوْمَ"), ("فَصِيحٌ، الْأَصْوَاتُ", "فَصِيحٌ، الْأَصْوَاتُ"), ("الْبَيْتُ", "الْبَيْتُ"),
                  ("الْمُسْلِمِينَ في الدَّانِمَارْك", "الْمُسْلِمِينَ فِ ٱلدَّانِمَارْك"), ("الَّذي جَاءَ", "الَّذِي جَاءَ"), ("أي شَيْءٍ", "أي شَيْءٍ")]:
    check("wasl " + src, ar_prep.mark_wasl(src), want)

# ClaritySynth's merge of the writer's own marks with the model's (with Fasih's shadda fix)
tmp = tempfile.mkdtemp()
try:
    g2p = os.path.join(tmp, "ar_g2p.py")
    shutil.copy(os.path.join(REPO, "addon_src", "arabic", "ar_g2p.py"), g2p)
    spec = importlib.util.spec_from_file_location("ar_g2p_t", g2p); m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
        for user, model, want in [("شدّ", "شَدَّ", "شَدَّ"), ("محمّد", "مُحَمَّدٌ", "مُحَمَّدٌ"),
                                  ("أُكلت", "أَكَلَتْ", "أُكَلَتْ"), ("التفاحةُ", "التُّفَّاحَةَ", "التُّفَّاحَةُ"),
                                  ("علَم", "عَلَّمَ", "عَلَّمَ"), ("كتاب", "كِتَابٌ", "كِتَابٌ")]:
            check(f"merge {user}+{model}", m._merge_user_marks(user, model), want)
    except Exception as e:
        print("skip merge tests:", e)
finally:
    shutil.rmtree(tmp)

# script splitting (Arabic -> primary voice, other text -> secondary voice)
src = DRIVER_SRC = open(os.path.join(REPO, "addon_src", "synthDrivers", "fasih", "__init__.py"), encoding="utf-8").read()
a = src.index("_AR_RANGES = "); b = src.index("class SynthDriver(SynthDriver):", a)
_apspec = importlib.util.spec_from_file_location("fasih_ap_alone", os.path.join(REPO, "addon_src", "arabic_pipeline.py"))
_apm = importlib.util.module_from_spec(_apspec); _apspec.loader.exec_module(_apm)
ns = {"unicodedata": unicodedata, "re": re, "_": lambda t: t, "threading": __import__("threading"), "os": os, "log": types.SimpleNamespace(error=print), "arabic_pipeline": _apm}; exec(src[a:b], ns)
# 3.1: a number marked for the secondary voice is a run of its own, with the space before it and the stop after it
check("a marked number is a run of its own", ns["_split_by_voice"]("الغرفة %s5%s، والباب" % (_apm.NUM_ON, _apm.NUM_OFF)), [(True, "الغرفة "), (None, "5"), (True, "، والباب")])
check("...with its brackets", ns["_split_by_voice"]("(%s5%s)." % (_apm.NUM_ON, _apm.NUM_OFF)), [(None, "(5).")])
check("no marked number: split as before", ns["_split_by_voice"]("قال hello 5") == ns["_split_by_script"]("قال hello 5"), True)
for _t, _w in [("iPhone 15 Pro", ["15"]), ("mp3 v2.5 a.com/12 at 5:30 PM", ["5:30"]), ("$999, OK", ["$999"])]:
    check("numbers in Latin text for the main voice: " + _t, ns["_NUMBER_IN_LATIN"].findall(_t), _w)
# quality settings: a change made while another is being written is never lost
import threading, time as _time
check("quality code in slice", "_quality_worker" in ns and "_atomic_write" in ns, True)
_qd = tempfile.mkdtemp()
ns["_quality_file_state"] = lambda: dict(_disk)
_disk = {"clarity": 50, "breathiness": "b0", "sharpening": False, "repair": False}
_writes = []
def _slow_apply(st):
    _time.sleep(0.3); _writes.append(dict(st)); _disk.clear(); _disk.update(st); return True
ns["_apply_quality"] = _slow_apply
_done = threading.Event()
threading.Thread(target=ns["_quality_worker"], args=(_done.set,), daemon=True).start()
def _set(k, v):
    with ns["_quality_lock"]:
        st = dict(ns["_pending_quality"]) if ns["_pending_quality"] is not None else dict(_disk)
        st[k] = v; ns["_pending_quality"] = st; ns["_quality_version"] += 1
    ns["_quality_wake"].set()
_set("clarity", 60); _time.sleep(0.1); _set("sharpening", True)
check("pending keeps clarity 60 during a write", ns["_quality_state"]()["clarity"], 60)
_time.sleep(1.0)
check("final state on disk", (_disk["clarity"], _disk["sharpening"]), (60, True))
check("nothing pending after the last write", ns["_pending_quality"], None)
ns["_atomic_write"](os.path.join(_qd, "f"), b"abc")
check("atomic write", open(os.path.join(_qd, "f"), "rb").read(), b"abc"); shutil.rmtree(_qd)
_t = "جملة أولى طويلة. " * 30 + "سؤال؟ «اقتباس.» نهاية"
check("sentence groups lossless", "".join(ns["_sentence_groups"](_t)), _t)
for _t in [_t, "كلمة " * 2000, "سطر قصير هنا\n" * 800, "ب" * 10000, "أ، " * 3000]:
    _g = ns["_sentence_groups"](_t)
    check("speech groups lossless, at most 400 chars (%d chars)" % len(_t), "".join(_g) == _t and max(map(len, _g)) <= 400, True)
check("speech groups cut at line breaks", ns["_sentence_groups"]("سطر قصير هنا\n" * 800)[0].endswith("\n"), True)
check("split mixed", ns["_split_by_script"]("افتح ملف README الآن"), [(True, "افتح ملف "), (False, "README "), (True, "الآن")])
check("split number before Latin", ns["_split_by_script"]("السَّاعَةُ 5 PM"), [(True, "السَّاعَةُ "), (False, "5 PM")])
class _CMC:
    def __init__(self, state): self.state = state
ns.setdefault("CharacterModeCommand", _CMC)
check("list number joined to its English item (issue #3)", ns["_attach_lone_numbers"](["list", "1. ", "Open the file menu.", " Next."]), ["list", "1. Open the file menu.", " Next."])
check("list number kept apart before Arabic", ns["_attach_lone_numbers"](["1. ", "افتح الملف"]), ["1. ", "افتح الملف"])
check("list number kept apart when Arabic is chosen first", ns["_attach_lone_numbers"](["1. ", "Open"], arabic_first=True), ["1. ", "Open"])
check("lone number joined to the English text before it", ns["_attach_lone_numbers"](["Page ", "5", "افتح"]), ["Page 5", "افتح"])
check("lone number after Arabic stays apart", ns["_attach_lone_numbers"](["الصفحة ", "5"]), ["الصفحة ", "5"])
check("lone number between English pieces goes with the one after", ns["_attach_lone_numbers"](["Page", "5", " of 9"]), ["Page", "5 of 9"])
check("list number kept apart in character mode", ns["_attach_lone_numbers"]([ns["CharacterModeCommand"](True), "1", "a"])[1:], ["1", "a"])
check("split number inside Arabic", ns["_split_by_script"]("عندي 45 كتابا"), [(True, "عندي 45 كتابا")])
for _src, _want in [(': "كان أمة', ' "كان أمة'), ("... السلام عليكم", " السلام عليكم"), ("». يا", " يا"),
                     ("). قال", " قال"), ("الرجل . . ثم ذهب", "الرجل.. ثم ذهب"), ("الرجل.\n. ثم", "الرجل.. ثم"),
                     ("مرحبا، كيف حالك؟", "مرحبا، كيف حالك؟"), ("(أي العمل أفضل؟). قال", "(أي العمل أفضل؟). قال"),
                     # 2.22: a message that is only punctuation is not emptied
                     ("...", "..."), ("؟", "؟"), (" - ", " - ")]:
    check("engine tidy " + _src.replace("\n", " "), ns["_engine_tidy"](_src), _want)
check("split tashkeel stays Arabic", ns["_split_by_script"]("مَرْحَبًا"), [(True, "مَرْحَبًا")])

# invisible characters and stray marks on alif
_aps = open(os.path.join(REPO, "addon_src", "arabic_pipeline.py"), encoding="utf-8").read()
_apn = {"re": re, "unicodedata": unicodedata}; exec(_aps[_aps.index("_INVISIBLE ="):_aps.index("def _tanween_post")], _apn)
check("ZWNJ and direction marks removed", _apn["_INVISIBLE"].sub("", "مر\u200cحبا\u200f \u200dكتاب"), "مرحبا كتاب")
check("haraka on bare alif dropped", _apn["_alif_marks"]("اُكْتُبْ مَاْ"), "اكْتُبْ مَا")
check("haraka on madda dropped", _apn["_alif_marks"]("آَمَنَ"), "آمَنَ")
check("fathatan on alif kept", _apn["_alif_marks"]("كِتَاباً"), "كِتَاباً")
check("tatweel inside a word dropped", _apn["_clean_invisible"]("مـحـمـد رسول"), "محمد رسول")
check("tatweel alone named", _apn["_clean_invisible"]("ـ"), "تَطْوِيل")
check("tatweels alone named", _apn["_clean_invisible"](" ـــ "), "تَطْوِيل")
check("ZWNJ alone named", _apn["_clean_invisible"]("\u200c"), "مَانِعُ ٱلْوَصْل")
check("only invisibles: nothing sent", _apn["_clean_invisible"]("\u200c\u200f").strip(), "")
# 2.22 (audit H1, H3): Latin islands in mixed text
import time as _tm
_isl = {"re": re, "options": {}, "_SYMBOL_NAME": None}; exec(_aps[_aps.index("_LAT_WORD = "):_aps.index("def _step")], _isl)
_isl["_AR"] = re.compile("[\u0600-\u06FF]")
for _tail in (",x", ", x", " \u0628", ""):
    _s = "\u0628 " + ",".join("1" for _ in range(4000)) + _tail
    _t0 = _tm.time(); _isl["_protect"](_s, "auto"); _isl["_protect"](_s, "secondary"); _el = _tm.time() - _t0
    check("an 8 KB run of numbers joined by commas (then %r) is read in well under a second: %.3f s" % (_tail, _el), _el < 0.25, True)
for _src, _want in [("\u0661\u0662:\u0663\u0660 PM", ["PM"]), ("\u0665 PM", ["PM"]), ("\u0663.\u0665 GB", ["GB"]),
                     ("5 PM", ["5 PM"]), ("12:30 PM", ["12:30 PM"]), ("iPhone 15 Pro", ["iPhone 15 Pro"]), ("1,000 USD", ["1,000 USD"])]:
    check("island of " + _src, [m.group(0) for m in _isl["_ISLAND"].finditer(_src)], _want)
check("secondary first: an Arabic-Indic number stays with the Arabic voice", _isl["_protect"]("\u0639\u0646\u062f\u064a \u0664\u0665", "secondary")[1], [])
check("secondary first: an ASCII number goes to the other voice", _isl["_protect"]("\u0639\u0646\u062f\u064a 45", "secondary")[1], ["45"])
check("a time in Arabic-Indic digits keeps its PM in Arabic", _isl["_arabic_attached"]("\u0627\u0644\u0645\u0648\u0639\u062f \u0661\u0662:\u0663\u0660 PM"),
      "\u0627\u0644\u0645\u0648\u0639\u062f \u0661\u0662:\u0663\u0660 \u0645\u0633\u0627\u0621\u064b")
check("a bare ASCII 5 PM is left to the English voice", _isl["_arabic_attached"]("\u0627\u0644\u0645\u0648\u0639\u062f 5 PM"), "\u0627\u0644\u0645\u0648\u0639\u062f 5 PM")
# full pipeline, with Rawi (optional)
lib = os.environ.get("RAWI_ORT_LIB"); addon = os.environ.get("FASIH_ADDON_DIR")
if lib and addon:
    from unittest import mock
    for mod in ["logHandler", "globalVars", "addonHandler", "config"]:
        sys.modules[mod] = mock.MagicMock()
    pkg = types.ModuleType("fasih"); pkg.__path__ = [addon]; sys.modules["fasih"] = pkg
    import fasih.arabic_pipeline as ap
    ap.init_dictionaries(tempfile.mkdtemp())
    from fasih.arabic import ar_tashkeel as _at
    # these expectations are Rawi's on short phrases: Rawi alone, without the short-text rule (tested below)
    ap.options["diacritizer"] = "rawi"
    os.environ["FASIH_SHORT_TEXT_BARQ"] = "0"
    _at.set_backend("rawi")
    # 2.2: expectations brought to light case endings, the default since 1.x (a pause at a comma or colon, no case
    # ending mid-phrase); they only run with Rawi present, so they had not followed
    for src, want in [("أما بعد", "أَمَّا بَعْد"), ("من الصبر", "مِنَ ٱلصَّبْر"), ("شدّ الحبل", "شَدَّ ٱلحَبْل"),
                      ("مصدراً ومنبعاً،", "مَصْدَرًا وَمَنْبَعَا،"), ("السلام عليكم", "السَّلَام عَلَيْكُمْ"),
                      ("ّ", "شَدَّة"), ("ش", "شِين"), ("ل", "لَام"), ("45", "خَمْسَةٌ وَأَرْبَعُون"), ("فتًى.", "فَتَى.")]:
        check("pipeline " + src, ap.process(src), want)
    for src, want in [("لتاريخ الأمة الإسلامية، كما", "ٱلْإِسْلَامِيَّة،"), ("رأيت كتابا جميلا: كما", "جَمِيلَا:"),
                      ("هذا حق. ثم", "حَقّ."), ("قبل أن يصبحوا", "قَبْلَ"), ("السلام عليكم", "السَّلَام "),
                      ("الشاشة الرئيسية، ثم", "ثُمّ")]:
        check("context " + src, want in ap.process(src), True)
    for src, want in [("أنا أحب اللعب: I like playing", "I like playing"), ("اضغط Ctrl+C للنسخ", "Ctrl+C"),
                      ("راسلني على test@example.com", "test@example.com"), ("الفصل IV", "رَابِع")]:
        check("mixed " + src, want in ap.process(src), True)
    ap.options["mixed_priority"] = "arabic"
    check("mixed, Arabic first", "وَّل" in ap.process("أنا أحب اللعب: I like playing"), True)
    # O-09: fewer than 8 Arabic words go to Barq when Rawi or Rawi + Barq is chosen, and only then
    os.environ.pop("FASIH_SHORT_TEXT_BARQ", None)
    if _at._Shams.available():
        check("short text: one word to Barq", _at._short_text_backend("كتبت", "rawi"), "shams")
        check("short text: hybrid too", _at._short_text_backend("الواجب كتبت", "rawi_barq"), "shams")
        check("short text: 8 words stay with Rawi", _at._short_text_backend("ذهب الولد إلى المدرسة صباحا ثم عاد مساء", "rawi"), "rawi")
    check("short text: Barq chosen stays Barq", _at._short_text_backend("كتبت", "shams"), "shams")
    os.environ["FASIH_SHORT_TEXT_BARQ"] = "0"
    _polls = []
    ap.process("هذه جملة أولى. وهذه جملة ثانية. وهذه ثالثة.", is_cancelled=lambda: _polls.append(1) or False)
    check("diacritizer polls the cancel callback", len(_polls) > 0, True)
    ap.options["mixed_priority"] = "secondary"
    check("secondary first: digits alone stay digits", ap.process("123"), "123")
    check("ZWNJ inside a word", "\u200c" not in ap.process("مر\u200cحبا بكم"), True)
    check("ZWNJ alone named", ap.process("\u200c", diacritize=False), "مَانِعُ ٱلْوَصْل")
    check("tatweel alone named", ap.process("ـ", diacritize=False), "تَطْوِيل")
    check("a lone letter keeps its authored vowel", "\u064e" in ap.process("بَّ"), True)
    check("tatweel inside a word dropped", "\u0640" not in ap.process("مـحـمـد رسول الله"), True)
    ap.options["mixed_priority"] = "auto"
else:
    print("(full-pipeline tests skipped: set RAWI_ORT_LIB and FASIH_ADDON_DIR)")
# output limiter: a full-scale onset never goes above the ceiling
import array
sys.path.insert(0, os.path.join(REPO, "addon_src")); import loudness
_o = loudness.Output(); _a = array.array("h", [32767] + [0] * 2000 + [32767] * 100 + [0] * 500)
_b = array.array("h"); _b.frombytes(_o.process(_a.tobytes()) + _o.flush())
check("limiter onset under ceiling", max(_b) <= int(loudness.CEIL), True)

# long-sentence splitter: lossless, and no piece longer than the limit
_s = open(os.path.join(REPO, "addon_src", "arabic", "ar_tashkeel.py"), encoding="utf-8").read()
_ns = {}; exec(_s[_s.index("def _split_sentences"):_s.index("def _diac_run_chunked")], _ns)
for _t in ["كلمة " * 300, "ب" * 900 + " نص", "أ، " * 500]:
    _o = _ns["_split_sentences"](_t, 800)
    check("splitter lossless", "".join(_o) == _t and max(map(len, _o)) <= 800, True)
check("bundled models searched first", _s.index("cands = [os.path.join(_VOWELIZERS") < _s.index("data_paths.search_dirs(\"vowelizers\")"), True)

# 2.22: when Rawi does not answer, Barq vowels the text instead of it being read bare, and a lasting failure is said once
sys.path.insert(0, os.path.join(REPO, "addon_src", "arabic"))
import ar_tashkeel as _att
_r = object.__new__(_att._Rawi)
_r._res_cache, _r._fails, _r._lex, _r.char_to_idx, _r._unk_id = None, 0, None, {}, 1
_r._partner = lambda t: t.replace("كتب", "كَتَبَ")
_r._classes = lambda ids, cb=None: None
check("Rawi not answering: Barq vowels the text", _r("كتب"), "كَتَبَ")
check("one missed answer is not announced", _att.take_notice(), None)
_r._fails = 5
_r("كتب"); _r("كتب")
check("a lasting Rawi failure is said once", (_att.take_notice(), _att.take_notice()), ("rawi", None))
_att._cancel.cb = lambda: True
check("a stop gets no stand-in", _r("كتب"), "كتب")
_att._cancel.cb = None
_r._partner, _r._no_stand_in = None, True
check("no Barq installed: the text as it is", _r("كتب"), "كتب")
_ap4 = open(os.path.join(REPO, "addon_src", "arabic_pipeline.py"), encoding="utf-8").read()
check("Barq not loading is said once", 'ar_tashkeel.note("barq")' in _ap4 and '"barq": "' in _ap4, True)
check("the driver says the diacritizer notice", "arabic_pipeline.take_notice()" in open(os.path.join(REPO, "addon_src", "synthDrivers", "fasih", "__init__.py"), encoding="utf-8").read(), True)

# voice settings: every patch applies in the driver's order, and the repair patch changes the voice
def _apply(b, path):
    d = open(path, "rb").read(); assert d[:4] == b"FPAT"
    import struct
    i, n = 8, struct.unpack("<I", d[4:8])[0]
    b = bytearray(b)
    for _ in range(n):
        off, ln = struct.unpack("<QI", d[i:i + 12]); i += 12
        b[off:off + ln] = d[i:i + ln]; i += ln
    return bytes(b)
for _v in sorted(os.listdir(os.path.join(REPO, "voices"))):
    _w = os.path.join(REPO, "voices", _v, "variants")
    _base = open(os.path.join(_w, "base.data"), "rb").read()
    try:
        _r = _apply(_base, os.path.join(_w, "b12.patch"))
        if os.path.exists(os.path.join(_w, "sharp.patch")):
            _r = _apply(_r, os.path.join(_w, "sharp.patch"))
        _r = _apply(_r, os.path.join(_w, "repair.patch"))
        check(_v + " repair patch applies", _r != _base and b"WORLD1" in _r and b"WORLD1" not in _base, True)
    except Exception as e:
        check(_v + " repair patch applies", repr(e), "ok")

# Latin text read by the Arabic voice when no other voice is installed
_lat = {"re": re, "unicodedata": unicodedata}; exec(_aps[_aps.index("# ---------------------------------------------------------------- Latin text without"):], _lat)
check("Latin fallback: a word is spoken", _lat["latin_to_arabic"]("Hello"), "هِلُو")
check("Latin fallback: acronym spelled", _lat["latin_to_arabic"]("NVDA"), "إِن ڤِي دِي إِيه")
check("Latin fallback: digits kept", _lat["latin_to_arabic"]("file 2"), "فِيلْ 2")
_drv = DRIVER_SRC     # 2.2: not src, which the fixture loops above rebind
check("secondary voice cannot be turned off", '"none"' in _drv, False)

# French front end (liaison, numbers)
import fr_prep as _fp
for _src, _want in [("C'est un honneur.", "C'est \u203ftun \u203fnhonneur."), ("Il est 21 heures.", "Il est vingt \u203ftet une heures."),
                    ("vingt-et-une heures", "vingt-\u203ftet-une heures"), ("Les amis", "Les \u203fzamis"), ("Que dit-il ?", "Que dit-\u203ftil ?"),
                    ("Les héros et les haricots.", "Les héros et les haricots."), ("Neuf heures", "Neuve heures"),
                    ("Le 21e siècle", "Le vingt \u203ftet unième siècle"), ("de petits enfants", "de petits \u203fzenfants"), ("1 000 euros", "mille euros")]:
    check("French: " + _src, _fp.prepare(_src), _want)

# French numbers: decimals keep their zeros, long numbers are read digit by digit, agreement
for _src, _want in [("3,05", "trois virgule zéro cinq"), ("0,001", "zéro virgule zéro zéro un"),
                    ("81 heures", "quatre-vingt-une heures"), ("3,5", "trois virgule cinq")]:
    check("French number: " + _src, _fp.prepare(_src), _want)
check("French: long fraction does not fail", "virgule un deux trois" in _fp.prepare("1,123456789012345"), True)
check("French: very long number digit by digit", _fp.prepare("1234567890123456").startswith("un deux trois"), True)
check("French: no liaison before inflected aspirated h", _fp.prepare("les handicaps"), "les handicaps")
check("French: no liaison before hautes", _fp.prepare("les hautes"), "les hautes")

# voice downloader: a download cancelled before it starts sends no request
import types as _types, threading as _th
_fake = {"calls": 0}
class _R:
    def __init__(self, *a, **k): _fake["calls"] += 1; self.headers = {}
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def raise_for_status(self): pass
    def iter_content(self, chunk_size=1): return iter([])
_stubs = {}
for _m in ["wx", "addonHandler", "globalPluginHandler", "globalVars", "gui", "gui.message", "gui.addonGui", "languageHandler", "logHandler", "configobj", "requests", "ui"]:
    _stubs[_m] = sys.modules.get(_m); sys.modules[_m] = _types.ModuleType(_m)
sys.modules["gui.message"].messageBox = None; sys.modules["gui.addonGui"].promptUserForRestart = None
sys.modules["logHandler"].log = _types.SimpleNamespace(error=lambda *a, **k: None)
sys.modules["configobj"].ConfigObj = object; sys.modules["addonHandler"].AddonBundle = object
sys.modules["wx"].Dialog = object; sys.modules["globalPluginHandler"].GlobalPlugin = object
sys.modules["requests"].head = _R; sys.modules["requests"].get = _R
_fv = {}
exec(compile(open(os.path.join(REPO, "addon_src", "globalPlugins", "fasihVoices.py"), encoding="utf-8").read(), "fasihVoices", "exec"), _fv)
_w = _fv["_Downloader"]([("data", "http://x/a.zip", None), ("langdata", "http://x/b.zip", None)], "/tmp")
_w.cancel.set(); _w.run()
check("downloader: cancelled before start sends no request", _fake["calls"], 0)
check("downloader: cancelled download reports no error", _w.error, None)
check("pack update: newer version offered", _fv["_newer"]("1.3.1", "1.3.0"), True)
check("pack update: same version", _fv["_newer"]("1.3.0", "1.3.0"), False)
check("pack update: not installed", _fv["_newer"]("1.3.0", None), False)
_vb = _fv["FasihVoiceBundle"].__new__(_fv["FasihVoiceBundle"]); _vb._voice = {"name": "Sami"}
_fv["__file__"] = os.path.join(REPO, "addon_src", "globalPlugins", "fasihVoices.py")
check("sample shipped (or online) for each pack voice", all(os.path.isfile(os.path.join(REPO, "addon_src", "samples", n + ".wav"))
      or os.path.isfile(os.path.join(REPO, "samples_online", n + ".wav")) for n in ["Jamal", "Nour", "Sami", "Faris", "Huda", "Karim", "Rima", "Lamees", "Zayd", "Reem", "Amjad", "Shahrazad", "Nabil", "Evan", "Aisha", "Hadi", "Bassel", "Rana", "Haytham"]), True)
check("sample found for a Fasih voice", bool(_fv["_sample"](_vb)), True)
# the download window lists Fasih's voices under their own language (pull request #2)
_g = _fv["_fasih_groups"]([{"name": "Nour"}, {"name": "Bassam", "language": "ArabicEnglish"}, {"name": "Gilles Premium", "language": "French"},
                           {"name": "Arthur", "language": "EnglishGB"}, {"name": "Evan", "language": "English"}, {"name": "Sami", "language": "Arabic"}])
check("Fasih voices by language: Arabic first, then English, then French", [g["lang2code"] for g in _g], ["ar", "en", "fr"])
check("Fasih voices by language: no language means Arabic, bilingual voices are Arabic", [v["name"] for v in _g[0]["voices"]], ["Nour", "Bassam", "Sami"])
# 3.1: Download voices: filters, order and GitHub's download counts
_fl = [{"id": "zayd-p", "name": "Zayd Premium", "gender": "male", "quality": "premium", "size": 9, "dataUrl": "https://x/Fasih-voice-Zayd-Premium.zip"},
       {"id": "rawan-p", "name": "Rawan Premium", "gender": "female", "quality": "premium", "size": 5, "dataUrl": "https://x/Fasih-voice-Rawan-Premium.zip"},
       {"id": "nour", "name": "Nour", "gender": "female", "size": 2, "dataUrl": "https://x/Fasih-voice-Nour.zip"}, {"id": "tr", "name": "Turkish", "kind": "language"}]
_ids = lambda vs: [v["id"] for v in vs]
_fv["_add_downloads"](_fl, {"assets": [{"name": "Fasih-voice-Zayd-Premium.zip", "download_count": 7, "created_at": "2026-11-28"},
    {"name": "fasih-voice-rawan-premium.zip", "download_count": 9, "created_at": "2026-11-30"}]})
check("voice filter: none", _ids(_fv["_filter_voices"](_fl)), ["zayd-p", "rawan-p", "nour", "tr"])
check("voice filter: female", _ids(_fv["_filter_voices"](_fl, "female")), ["rawan-p", "nour"])
check("voice filter: female and premium", _ids(_fv["_filter_voices"](_fl, "female", "premium")), ["rawan-p"])
check("voice filter: compact, also when the list does not say so", _ids(_fv["_filter_voices"](_fl, "", "compact")), ["nour"])
check("voice order: most downloaded, whatever the case of the file's name; unknown counts last", _ids(_fv["_sort_voices"](_fl, "downloads")), ["rawan-p", "zayd-p", "nour", "tr"])
check("voice order: newest", _ids(_fv["_sort_voices"](_fl, "published"))[:2], ["rawan-p", "zayd-p"])
check("voice order: smallest, then name", (_ids(_fv["_sort_voices"](_fl, "size")), _ids(_fv["_sort_voices"](_fl))), (["nour", "rawan-p", "zayd-p", "tr"], ["nour", "rawan-p", "tr", "zayd-p"]))
_fv["_add_downloads"]([{"name": "Nour"}], {})
# Phonon: Fasih's runtime build and the 8-bit Arabic weights go in place, and a voice file is checked before it is added
import tempfile as _tf, json as _json
_pb = _tf.mkdtemp(); _src = os.path.join(_pb, "dl"); open(_src, "wb").write(b"NEW")
os.makedirs(os.path.join(_pb, "models", "ar")); open(os.path.join(_pb, "models", "ar", "model.safetensors"), "wb").write(b"old")
_ch = _fv["_phonon_place_extra"]({"kind": "model", "key": "ar", "extra": _fv["_PH_Q8"]["ar"]}, _src, _pb)
check("Phonon q8: placed, model.safetensors no longer needed", (open(os.path.join(_pb, "models", "ar", "model.q8.gguf"), "rb").read(),
      os.path.exists(os.path.join(_pb, "models", "ar", "model.safetensors")), _ch[2]), (b"NEW", False, "q8"))
_ch = _fv["_phonon_place_extra"]({"kind": "runtime", "key": "runtime", "extra": _fv["_PH_FAST"]}, _src, _pb)
check("Phonon runtime build: goes beside OnjLouis's, as bin/ptts_ffi_fast.dll", (open(os.path.join(_pb, "bin", "ptts_ffi_fast.dll"), "rb").read(), _ch[2]), (b"NEW", "fast"))
_hdr = _json.dumps({"x": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
open(os.path.join(_pb, "v.safetensors"), "wb").write(len(_hdr).to_bytes(8, "little") + _hdr + b"\0" * 4)
check("Phonon voice file: a safetensors file is accepted, anything else is not",
      (_fv["_safetensors_ok"](os.path.join(_pb, "v.safetensors")), _fv["_safetensors_ok"](_src)), (True, False))
# off Windows the runtime build is never offered; on a Windows PC the answer is the processor's
_avx2 = _fv["_cpu_avx2"]()
if os.name == "nt":
    check("Phonon: on Windows, whether the processor has AVX2 is a yes or no", isinstance(_avx2, bool), True)
else:
    check("Phonon: Fasih's runtime build is offered only on Windows with AVX2", _avx2, False)
check("Fasih voices by language: British and American English together", [v["name"] for v in _g[1]["voices"]], ["Arthur", "Evan"])
check("Fasih voices by language: every group is Fasih's", all(g["fasih"] for g in _g), True)
check("Fasih voices by language: a list without languages is all Arabic, as before", [g["lang2code"] for g in _fv["_fasih_groups"]([{"name": "Nour"}])], ["ar"])
# Diacritize text: a Word file's field codes and deleted text are not part of its text
import zipfile as _zf
_docx = os.path.join(tempfile.mkdtemp(), "f.docx")
with _zf.ZipFile(_docx, "w") as _z:
    _z.writestr("word/document.xml", '<w:document><w:body><w:p><w:r><w:t>صفحة </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
                '<w:r><w:t>7</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r><w:del><w:r><w:delText>محذوف</w:delText></w:r></w:del></w:p></w:body></w:document>')
check("diacritize window: a .docx without its field codes or deleted text", _fv["_read_text_file"](_docx), "صفحة 7\n")
_vb2 = _fv["FasihVoiceBundle"].__new__(_fv["FasihVoiceBundle"]); _vb2._voice = {"name": "Haytham", "sampleUrl": "https://github.com/riadassoum/Fasih/releases/download/voices/Fasih-sample-Haytham.wav"}
check("online sample used when none is bundled", _fv["_sample"](_vb2), _vb2._voice["sampleUrl"])
# a problem report says why Fasih could not start (issue #8 came without the reason)
_cfg = tempfile.mkdtemp(); sys.modules["globalVars"].appArgs = _types.SimpleNamespace(configPath=_cfg)
_plug = _types.SimpleNamespace()
check("report: nothing when Fasih started", _fv["_lastStartFailure"](_plug), "")
os.makedirs(os.path.join(_cfg, "Fasih-config"))
with open(os.path.join(_cfg, "Fasih-config", "load_failed.txt"), "w", encoding="utf-8") as _f:
    _f.write("OSError: cannot open %s\nvoice.data" % os.path.join(os.path.expanduser("~"), "x"))
check("report: the reason, on one line, without the user's folder", _fv["_lastStartFailure"](_plug),
      "OSError: cannot open %s voice.data" % os.path.join("%USERPROFILE%", "x"))
os.remove(os.path.join(_cfg, "Fasih-config", "load_failed.txt")); _plug._startFailure = "RuntimeError: RHVoice: initialization error"
check("report: the reason the start-up notice showed", _fv["_lastStartFailure"](_plug), "RuntimeError: RHVoice: initialization error")
# Check for updates: newer voice packs and language packs (installed as RHVoice-language-fasih-<id>) are both found
for _n in ("RHVoice-voice-fasih-nour", "RHVoice-language-fasih-german"):
    os.makedirs(os.path.join(_cfg, "addons", _n))
sys.modules["addonHandler"].Addon = lambda p: _types.SimpleNamespace(version="1.0")
sys.modules["requests"].get = lambda *a, **k: _types.SimpleNamespace(json=lambda: {"voices": [
    {"id": "nour", "name": "Nour", "version": "1.1"}, {"id": "german", "name": "German", "kind": "language", "version": "1.1"},
    {"id": "sami", "name": "Sami", "version": "2.0"}]})
check("updates: newer voice and language packs found", sorted(n for n, _o, _v in _fv["_pack_updates"]()), ["German", "Nour"])
# Download voices: one new Arabic voice is offered as Fasih's voice; an English or French one never is (it would read Arabic)
def _install(voice):
    _b = _fv["FasihVoiceBundle"].__new__(_fv["FasihVoiceBundle"]); _b._voice = voice
    _asked = []
    _confirm = []
    # 2.22: Install first asks, naming the voices; answered yes here, and kept apart from what follows
    _fv["messageBox"] = lambda msg, title, style=0, parent=None: (_confirm.append(msg) or _wx.YES) if title == "Install voices" else (_asked.append((msg, style)) or 0)
    _self = _types.SimpleNamespace(bundles=[_b], allBundles=[_b], targets=lambda: [(0, _b)], _installable=lambda b: True,
                                   _installOne=lambda b, n, t: True, refresh=lambda i: None,
                                   voiceList=_types.SimpleNamespace(SetFocus=lambda: None, IsItemChecked=lambda i: False))
    _fv["VoicesDialog"].onInstall(_self, None)
    check("Install asks first, naming %s" % voice["name"], len(_confirm) == 1 and voice["name"] in _confirm[0], True)
    return _asked
_wx = sys.modules["wx"]
for _k, _v in dict(YES_NO=1, ICON_QUESTION=2, OK=4, ICON_INFORMATION=8, YES=16).items():
    setattr(_wx, _k, _v)
check("one new Arabic voice: offered as Fasih's voice", [st for _m, st in _install({"name": "Nour", "id": "nour"})], [1 | 2])
for _voice in ({"name": "Arthur", "id": "arthur", "language": "EnglishGB"}, {"name": "Gilles Premium", "id": "gilles-premium", "language": "French"}):
    _a = _install(_voice)
    check("one new %s voice: not offered as Fasih's voice, said to be for other languages" % _voice["language"],
          [(st, "secondary" in m) for m, st in _a], [(4 | 8, True)])
for _m, _v in _stubs.items():
    if _v is None: sys.modules.pop(_m, None)
    else: sys.modules[_m] = _v


# --- text normalization (numbers, abbreviations): no word may be eaten or glued
sys.path.insert(0, os.path.join(REPO, "third_party", "claritysynth"))
import ar_textnorm as _tn
for src, want in [
        ("الرَّحِيْم.", "الرَّحِيْم."), ("بسم الله الرحمن الرحيم.", "بسم الله الرحمن الرحيم."), ("الرحيـم.", "الرحيـم."),
        ("وقال: م.", "وقال: م."), ("توفي سنة 632م. ثم", "توفي سنة ستمئة واثنين وثلاثين ميلادي. ثم"),
        ("سنة 1445هـ.", "سنة ألف وأربعمئة وخمسة وأربعين هجري."), ("في 15/3/1446هـ", "في الخامس عشر من ربيع الأول ألف وأربعمئة وستة وأربعين هجري"),
        ("في 1447/09/01 هـ.", "في الأول من رمضان ألف وأربعمئة وسبعة وأربعين هجري."), ("بتاريخ 10/12/1445هـ", "بتاريخ العاشر من ذي الحجة ألف وأربعمئة وخمسة وأربعين هجري"),
        ("في 15/3/2024", "في الخامس عشر من مارس ألفين وأربعة وعشرين"),
        ("في 15-3-1446هـ", "في الخامس عشر من ربيع الأول ألف وأربعمئة وستة وأربعين هجري"),
        ("في 15-3-2024", "في الخامس عشر من مارس ألفين وأربعة وعشرين"), ("من 5-10 أيام", "من خمسة إلى عشرة أيام"),
        ("في 25/3/2024", "في الخامس والعشرين من مارس ألفين وأربعة وعشرين"), ("حتى 21/3/2024", "حتى الحادي والعشرين من مارس ألفين وأربعة وعشرين"),
        ("وصل في 15-3-2024.", "وصل في الخامس عشر من مارس ألفين وأربعة وعشرين."), ("انتهى في 2024-03-25.", "انتهى في الخامس والعشرين من مارس ألفين وأربعة وعشرين."),
        ("بتاريخ 25-3-2024", "بتاريخ الخامس والعشرين من مارس ألفين وأربعة وعشرين"), ("فِي 25/3/2024", "فِي الخامس والعشرين من مارس ألفين وأربعة وعشرين"),
        ("رقم الهاتف 01-10-2030", "رقم الهاتف صِفْرْ وَاحِدْ وَاحِدْ صِفْرْ اِثْنَانْ صِفْرْ ثَلَاثَهْ صِفْرْ"), ("31-02-2024", "واحد وثلاثون ناقص صِفْرْ اِثْنَانْ إلى ألفين وأربعة وعشرين"),
        ("في 30 مايو", "في الثلاثين من مايو"), ("في 20/9/1446هـ", "في العشرين من رمضان ألف وأربعمئة وستة وأربعين هجري"),
        ("الموعد 25/3/2024", "الموعد الخامس والعشرون من مارس ألفين وأربعة وعشرين"), ("قال د. أحمد إن م. سامي وصل.", "قال دكتور أحمد إن مهندس سامي وصل."),
        ("الساعة 9:15 م", "الساعة التاسعة والربع مساء"), ("الساعة 10:30 صباحا.", "الساعة العاشرة والنصف صباحا."),
        ("عندي 3 كتب و5 سيارات.", "عندي ثلاثة كتب وخمس سيارات."), ("حضر 21 طالبة.", "حضر إحدى وعشرون طالبة."),
        ("3 ملفات و4 اجتماعات", "ثلاثة ملفات وأربعة اجتماعات"), ("5 دقائق", "خمس دقائق"), ("عددهم 13 طالبا", "عددهم ثلاثة عشر طالبا"),
        ("خلال 20 دقيقة", "خلال عشرين دقيقة"), ("في عام 2026", "في عام ألفين وستة وعشرين"),
        ("العدد 1,250,000 نسمة", "العدد مليون ومئتان وخمسون ألفا نسمة"), ("درجة الحرارة -5 درجات", "درجة الحرارة سالب خمس درجات"),
        ("الإصدار 2.5.1", "الإصدار اثنان نقطة خمسة نقطة واحد"), ("1/2 كوب", "نصف كوب"), ("3-5 أيام", "ثلاثة إلى خمسة أيام"),
        ("الدرس الـ5", "الدرس الخامس"), ("الحلقة الـ3", "الحلقة الثالثة"), ("القرن الـ21", "القرن الحادي والعشرون"),
        ("في 15/8/2024", "في الخامس عشر من أغسطس ألفين وأربعة وعشرين"), ("في 2 مايو", "في الثاني من مايو"),
        ("ص 45", "صفحة خمسة وأربعون"), ("المرتبة 1 والمرتبة 2", "المرتبة واحد والمرتبة اثنان"), ("خلال وقت", "خلال وقت"),
        # 2.22: the Arabic percent sign
        ("نسبة 50٪ من", "نسبة خمسون بالمئة من"), ("نسبة ٥٠٪ من", "نسبة خمسون بالمئة من"), ("نسبة 50% من", "نسبة خمسون بالمئة من")]:
    check("textnorm " + src, _tn.normalize(src), want)
# the diacritizer never adds a hamza the text does not have
_ts = open(os.path.join(REPO, "third_party", "claritysynth", "ar_tashkeel.py"), encoding="utf-8").read()
_tsn = {"unicodedata": unicodedata, "re": re}
exec(_ts[_ts.index("_HAMZA_FORMS ="):_ts.index("_HAMZA_BASE = {")], _tsn)
_b = _ts.index("_HAMZA_BASE = {"); exec(_ts[_b:_ts.index("}", _b) + 1], _tsn)
exec(_ts[_ts.index("def _restore_hamza"):_ts.index("\nclass ", _ts.index("def _restore_hamza"))], _tsn)
check("no hamza on bare waw", _tsn["_restore_hamza"]("البور", "البُؤَرَ"), "البُورَ")
check("no hamza on bare yaa", _tsn["_restore_hamza"]("كاين", "كَائِنٍ"), "كَاينٍ")
check("lost hamza restored", _tsn["_restore_hamza"]("سأل", "سَالَ"), "سَألَ")
check("no kasra on hamza above alif", _tsn["_restore_hamza"]("الأحداث", "ٱلْأِحْدَاث"), "ٱلْأَحْدَاث")

# 2.23 (audit): amounts, times, phone numbers, long digit runs, joined names, and the forms of the divine name
for _src, _want in [("المبلغ 1,500.75 دولار", "المبلغ ألف وخمسمئة دولار وخمسة وسبعون سِنْت"),
                    ("السعر 2.50 دولار", "السعر اثنان دولار وخمسون سِنْت"),
                    ("السعر $12.50.", "السعر اثنا عشر دولار وخمسون سِنْت."),
                    ("(3) 2020-2021", "(ثلاثة) ألفان وعشرون إلى ألفين وواحد وعشرين"), ("لدي 3 دولارات", "لدي ثلاثة دولارات"),
                    ("الساعة 13", "الساعة الواحدة مساء"), ("الساعة 0", "الساعة الثانية عشرة ليلا"),
                    ("الساعة 15:30 ص", "الساعة الثالثة والنصف مساء"),
                    ("الساعة 10:05:30", "الساعة العاشرة وخمس دقائق وثلاثون ثانية صباحا"),
                    ("من 10 - 20 صفحة", "من عشرة إلى عشرين صفحة")]:
    check("textnorm " + _src, _tn.normalize(_src), _want)
check("textnorm phone with country code", "إلى" not in _tn.normalize("اتصل على +1 (555) 123-4567"), True)
check("textnorm phone with area code", "إلى" not in _tn.normalize("(03) 123 4567"), True)
check("textnorm $12.50.75 not money", "دولار" in _tn.normalize("$12.50.75"), False)
_t0 = _tm.time(); _tn.normalize("الرقم " + "7" * 20000 + " انتهى")
check("textnorm 20,000 digits in under 3 s", _tm.time() - _t0 < 3, True)
_spec = importlib.util.spec_from_file_location("fasih_ar_g2p", os.path.join(REPO, "addon_src", "arabic", "ar_g2p.py"))
_ag = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_ag)      # the add-on's own, not ClaritySynth's copy
for _src, _want in [("لله", "لِلَّه"), ("ولله", "وَلِلَّه"), ("اللهِ", "اللَّهِ"), ("أبالله", "أَبِٱللَّه"),
                    ("اللهم.", "اللَّهُمَّ."), ("عبدالله", "عبدالله"), ("الله،", "اللَّه،"),
                    ("يالله", "يَاللَّه"), ("قُلْ هُوَ ٱللَّهُ أَحَدٌ", "قُلْ هُوَ ٱللَّهُ أَحَدٌ"), ("بِٱللَّهِ", "بِٱللَّهِ")]:
    check("divine name " + _src, _ag._fix_allah_diacritics(_src), _want)
# 3.1.3: abbreviations: news agencies are not professors, a short Hijri year, metres, the Republic, a post box
for _src, _want in [("أ.ش.أ", "أ.ش.أ"), ("وقالت أ. ف. ب. إن", "وقالت أ.ف.ب إن"), ("قال أ. د. محمد", "قال أستاذ  دكتور  محمد"),
                    ("سنة 11 هـ. ثم", "سنة أحد عشر هجري. ثم"), ("الصف 5 هـ", "الصف الخامس هـ"),
                    ("ج. م. ع.", "جمهورية مصر العربية."), ("ص. ب. 1234", "صُنْدُوق بَرِيد ألف ومئتان وأربعة وثلاثون")]:
    check("textnorm abbreviation " + _src, " ".join(_tn.normalize(_src).split()), " ".join(_want.split()))
check("textnorm 7 م. is not an engineer", "مهندس" in _tn.normalize("طوله 7 م. ثم"), False)
check("textnorm 30 كلم", "كيلومتر" in _tn.normalize("30 كلم. ثم"), True)
# 3.1.3: the long a that is said and not written, after a question's hamza, in ههنا and رحمن
for _src, _want in [("أَهَذَا كِتَابُك", "أَهَاذَا كِتَابُك"), ("أَفَهَذَا", "أَفَهَاذَا"), ("أَذَلِكَ خَيْر", "أَذَالِكَ خَيْر"), ("أَهَؤُلَاء", "أَهَاؤُلَاء"),
                    ("هَهُنَا", "هَاهُنَا"), ("يَا رَحْمَن", "يَا رَحْمَان"), ("رَحْمَنُ ٱلدُّنْيَا", "رَحْمَانُ ٱلدُّنْيَا"),
                    ("هَذَا أَذَلُّ ٱلنَّاس", "هَذَا أَذَلُّ ٱلنَّاس"), ("رَحِمَنَا", "رَحِمَنَا"), ("هَذِه أَهْدَاف", "هَذِه أَهْدَاف")]:
    check("hidden long a: " + _src, _apm._hidden_a(_src), _want)
check("textnorm honorific sign", _tn.normalize("النبي \uFDFA"), "النبي صلى الله عليه وسلم")
check("textnorm (رض)", _tn.normalize("عمر (رض) قال"), "عمر رضي الله عنه قال")
check("textnorm emoji selector dropped", "\uFE0F" in _tn.normalize("أحبك \u2764\uFE0F"), False)
check("no shadda on mi'a", _tsn["_restore_hamza"]("مئة", "مِئَّةُ"), "مِئَةُ")
_ap2 = open(os.path.join(REPO, "addon_src", "arabic_pipeline.py"), encoding="utf-8").read()
_k = "return _engine_safe(s).translate(_PUNCT) if s else s"
_apn2 = {"re": re, "unicodedata": unicodedata}; exec(_ap2[_ap2.index("_PUNCT ="):_ap2.index(_k) + len(_k)], _apn2)
check("engine thread uses the standard number format", "_use_c_numbers_in_this_thread()\n        while True" in _drv and "with _CNumbers():" in _drv, True)
check("Arabic question mark reaches the engine as ?", _apn2["_engine_punct"]("هل ذهبت؟ نعم؛ ثم"), "هل ذهبت? نعم; ثم")
check("no wasl after a bare letter reaches the engine", _apn2["_engine_punct"]("تركنا پٱلجبوب"), "تركنا پالجبوب")
# user pronunciation dictionary: whole words, also after attached prefixes
import json as _json
_pk = types.ModuleType("fpbt"); _pk.__path__ = [os.path.join(REPO, "addon_src", "pbt")]; sys.modules["fpbt"] = _pk
_dm = importlib.import_module("fpbt.dictionary_manager")
_dd = tempfile.mkdtemp()
_json.dump([{"original": "جبران", "replacement": "جُبْرَان"}, {"original": "NVDA", "replacement": "إِنْ فِي دِي إِيه"}],
           open(os.path.join(_dd, "user-dic.json"), "w", encoding="utf-8"), ensure_ascii=False)
_dm.load_user_dictionary(_dd)
check("dictionary after a prefix", _dm.apply_user_dictionary("قرأت لجبران"), "قرأت لجُبْرَان")
check("dictionary not inside a longer word", _dm.apply_user_dictionary("جبرانية"), "جبرانية")
check("dictionary Latin, any case", _dm.apply_user_dictionary("nvda"), "إِنْ فِي دِي إِيه")
shutil.rmtree(_dd, ignore_errors=True)
# a built-in phrase leaves its first word's case to the sentence (مخططي لوحة المفاتيح is لَوْحَةِ, not لَوْحَةُ);
# a fatha there is kept (mostly a built-in ending); من قبل is left to Rawi (مِنْ قِبَلِ before a noun, مِنْ قَبْلُ at the end)
check("phrase entry: first word without its case", _dm.apply_default_rules("مخططي لوحة المفاتيح"), "مخططي لَوْحَة المَفَاتِيح")
check("phrase entry: shadda kept, tanween dropped", _dm._free_first_case("حَقٌّ مَعْلُوم"), "حَقّ مَعْلُوم")
check("phrase entry: fatha kept", _dm._free_first_case("إِنَّ الْعِلْمَ نُورٌ"), "إِنَّ الْعِلْمَ نُورٌ")
for _ph in ("رَحِمَهُ الله", "عَلَيْكُمُ السَّلَامُ", "حَيَّاكُمُ الله"):
    check("phrase entry: a vowel of the word itself is kept (%s)" % _ph, _dm._free_first_case(_ph), _ph)
check("phrase entry: a case ending is still freed", _dm._free_first_case("عَدَمُ الإِزْعَاج"), "عَدَم الإِزْعَاج")
check("no fixed reading of من قبل", _dm.apply_default_rules("مستخدم من قبل تطبيق آخر"), "مستخدم من قبل تطبيق آخر")
# light case endings: no i'rab mid-phrase, but keep what carries meaning or joining
sys.path.insert(0, os.path.join(REPO, "scripts")); import ar_prep as _arp
check("light: tanween dropped mid-phrase", _arp.light_case("هَذَا كِتَابٌ جَدِيدٌ مُفِيدٌ جِدًّا."), "هَذَا كِتَاب جَدِيد مُفِيد جِدًّا.")
check("light: vowel kept before al-", _arp.light_case("ذَهَبَ ٱلْوَلَدُ إِلَى ٱلْبَيْتِ"), "ذَهَبَ ٱلْوَلَد إِلَى ٱلْبَيْتِ")
check("light: first-person and feminine endings kept", _arp.light_case("قَرَأْتُ كِتَابًا وَلَكِ هَدِيَّةٌ"), "قَرَأْتُ كِتَابًا وَلَكِ هَدِيَّةٌ")
check("light: comma is a pause", _arp.light_case("رَأَيْتُ وَلَدًا صَغِيرًا، ثُمَّ"), "رَأَيْتُ وَلَدًا صَغِيرَا، ثُمَّ")
# screen-reader text
for src, want in [("الصفحة 12 من 340", "الصفحة اثنا عشر من ثلاثمئة وأربعين"), ("النتائج 1 - 20 من 350", "النتائج واحد إلى عشرين من ثلاثمئة وخمسين"),
        ("5 - 3 = 2", "خمسة ناقص ثلاثة يساوي اثنان"), ("الطلب رقم #4521", "الطلب رقم أربعة آلاف وخمسمئة وواحد وعشرون"),
        ("بدلا من 40$", "بدلا من أربعين دولار"), ("جميع الحقوق محفوظة © 2026", "جميع الحقوق محفوظة ألفان وستة وعشرون"),
        ("تقرير_المبيعات", "تقرير المبيعات"), ("الإصدار 2026.3", "الإصدار ألفان وستة وعشرون نقطة ثلاثة"),
        ("السرعة 120 كم/س", "السرعة مئة وعشرون كيلومتر في الساعة"), ("رسالة صوتية، 0:45", "رسالة صوتية، خمس وأربعون ثانية"),
        ("مقطع فيديو، 12:34", "مقطع فيديو، اثنتا عشرة دقيقة وأربع وثلاثون ثانية"), ("المدة 1:02:03", "المدة ساعة ودقيقتان وثلاث ثوان"),
        ("الساعة 14:05", "الساعة الثانية وخمس دقائق مساء"), ("أ) صواب", "أَلِفْ، صواب")]:
    check("screen reader " + src, _tn.normalize(src), want)
check("no ellipsis name glued to a word", any(e.get("cp") == "..." and e.get("type") == "word" for e in
      _json.load(open(os.path.join(REPO, "addon_src", "pbt", "Dictionaries", "Default-dic.json"), encoding="utf-8"))), False)
check("al- + wasl alif takes kasra", _tsn["_restore_hamza"]("الاستخدام", "ٱلَاسْتِخْدَامُ"), "ٱلِاسْتِخْدَامُ")
# spelling: a letter is named with its marks; Persian letters and the lam-alef ligature are named
_pk2 = types.ModuleType("fpbt2"); _pk2.__path__ = [os.path.join(REPO, "addon_src", "pbt")]; sys.modules["fpbt2"] = _pk2
_ptn = importlib.import_module("fpbt2.pbt_textnorm")
check("spell letter with fatha", _ptn.get_single_char_name("بَ"), "بَاء فَتْحَة")
check("spell shadda before vowel", _ptn.get_single_char_name("بَّ"), "بَاء شَدَّة فَتْحَة")
check("spell Persian pe", _ptn.get_single_char_name("\u067E"), "بَاءٌ فَارِسِيَّةٌ")
check("spell lam-alef ligature", _ptn.get_single_char_name("\uFEFB"), "لَامْ أَلِف")
# a letter standing alone inside text is named, not sounded
_ll_src = open(os.path.join(REPO, "addon_src", "arabic_pipeline.py"), encoding="utf-8").read()
_lln = {"re": re}
exec(_ll_src[_ll_src.index("_AR_LETTER ="):_ll_src.index("# ---------------------------------------------------------------- fixed words")], _lln)
_lone = lambda s: _lln["_name_lone_letters"](s, _ptn.get_single_char_name)
for _src, _want in {"ش.ق.ز": "شِين قَاف زَاي", "أشرطة أخطاء المحور ص": "أشرطة أخطاء المحور صَاد",
                    "رمز (ص)": "رمز (صَاد)", "اضغط ع ثم": "اضغط عَيْن ثم", "NVDA ش": "NVDA شِين",
                    "الحرف ل": "الحرف لاَم", "و الله": "و الله", "ب 50 ريال": "ب 50 ريال", "كتب": "كتب",
                    "تع.مح": "تع.مح", "القراءة أ": "القراءة أَلِف"}.items():
    check("lone letter: " + _src, _lone(_src), _want)
# a prefix joined to a Latin word (a placeholder by now), a quotation mark or a bracket is no letter standing alone
for _src, _want in {"و\uE000": "و\uE000", "أرسلها ب\uE000": "أرسلها ب\uE000", "«نعم» و«لا»": "«نعم» و«لا»",
                    '"نعم" و"لا"': '"نعم" و"لا"', "(أ) و(ب)": "(أَلِف) و(بَاء)", "نعم و/أو لا": "نعم و/أو لا",
                    'حرف "ب" هنا': 'حرف "بَاء" هنا', "الخيار «ب»": "الخيار «بَاء»", "أ/ب/ج": "أَلِف/بَاء/جِيم"}.items():
    check("joined prefix: " + _src, _lone(_src), _want)
# ...and keeps its vowel: only a whole word before a Latin island is pausal
for _src, _want in {"وَ\uE000": "وَ\uE000", "وَبِ\uE000": "وَبِ\uE000", "بِ \uE000": "بِ \uE000", "\uE000 وَ \uE001": "\uE000 وَ \uE001",
                    "القِرَاءَةُ \uE000": "القِرَاءَة \uE000", "كِتَابِ \uE000": "كِتَاب \uE000"}.items():
    check("prefix before a Latin island: " + _src, ar_prep.pausal_ending(_src), _want)
# one letter with its marks and nothing else is a grapheme being inspected (2.2, L-23): left as written, not named
check("lone grapheme kept: بَّ", bool(_lln["_LONE_GRAPHEME"].fullmatch("بَّ")), True)
check("letter in text still named: الحرف بَ", bool(_lln["_LONE_GRAPHEME"].fullmatch("الحرف بَ")), False)
_core = _ll_src[_ll_src.index("def _arabic_core"):]
check("lone grapheme guards the naming", _core.index("_LONE_GRAPHEME.fullmatch") < _core.index("_name_lone_letters"), True)
# NVDA speaks punctuation as words before the synthesizer sees it ("b:" arrives as "b colon")
_lln["set_symbol_names"](["colon", "quote", "right paren"])
for _src, _want in {"القراءة ب colon ": "القراءة بَاء colon ",
                    "ب quote": "بَاء quote", "و right paren": "وَاو right paren",
                    "و Excel": "و Excel", "ب 50": "ب 50"}.items():
    check("lone letter before a symbol name: " + _src,
          _lone(_lln["_name_letters_before_symbols"](_src, _ptn.get_single_char_name)), _want)
_lln["set_symbol_names"]([])
# 2.1: English and French front ends
import en_prep as _ep

# 2.23 (issue 16): a clock time's AM. / p.m. that ends a sentence keeps the full stop
check("en: AM. at a sentence end", _ep.prepare("It's 9:30 AM. See you then."), "It's nine thirty A M. See you then.")
check("en: p.m. at a sentence end", _ep.prepare("The meeting is at 3:05 p.m. We will start."), "The meeting is at three oh five P M. We will start.")
check("en: a.m. inside a sentence", _ep.prepare("At 9:30 a.m. sharp."), "At nine thirty A M sharp.")
# 2.23 (issue 15): the driver never cuts at a dot after a digit (an ordinal's, a number's)
_src = open(os.path.join(REPO, "addon_src", "synthDrivers", "fasih", "__init__.py"), encoding="utf-8").read()
_ns2 = {"re": re, "_sentence_groups": lambda p: [p]}
exec(_src[_src.index("# 2.23: a dot right after a digit"):_src.index("\n\n", _src.index("_SENT_END_RUN = "))], _ns2)
exec(_src[_src.index("def _sentences"):_src.index("# 2.0.1: the engine drops")], _ns2)
check("sentences: not cut at an ordinal", len(_ns2["_sentences"]("Bu bina Osmanlı döneminde yapıldı ve 21. yüzyılın başında onarıldı.")), 1)
check("sentences: German ordinal before a month", len(_ns2["_sentences"]("Am 3. Oktober 1990 kam er nach einer langen Reise endlich heim.")), 1)
# 3.0: a sentence that ends with a number ends there, in Arabic and English (it ran into the next one in 2.23)
check("sentences: Arabic sentence ending in a number", len(_ns2["_sentences"]("بنى أهل القرية المدرسة القديمة عام 1990. ثم عاد إلى البيت بعد ذلك بسنين.")), 2)
check("sentences: English sentence ending in a number", len(_ns2["_sentences"]("He waited beside the old school, at item 4. Then he went home quietly.")), 2)
check("sentences: still cut at a sentence end", len(_ns2["_sentences"]("هذه جملة أولى طويلة بما يكفي. وهذه جملة ثانية طويلة أيضا.")), 2)
for _t, _w in [("$12.50", "12 dollars and 50 cents"), ("€20", "20 euros"), ("1990s", "nineteen nineties"),
               ("2026-12-04", "the fourth of December twenty twenty-six"), ("Ctrl+Alt+Del", "Control Alt Delete"),
               ("Alt+F4", "Alt F four"), ("e.g.", "for example"), ("Dr. Smith", "Doctor Smith"), ("A & B", "A and B"),
               ("readme.md", "readme dot M D"), ("Henry VIII", "Henry the eighth"), ("World War II", "World War two"),
               ("riad.assoum@gmail.com", "riad dot assoum at gmail dot com"), ("50%", "50 percent")]:
    check("English: " + _t, _ep.prepare(_t), _w)
# 2.22: ordinals, clock times, and short weekday and month names in dates
for _t, _w in [("21st", "twenty-first"), ("12th", "twelfth"), ("the 2st thing", "the 2st thing"), ("at 10:45", "at ten forty-five"),
               ("3:05 pm", "three oh five P M"), ("9:00 a.m.", "nine A M."), ("at 15:00", "at fifteen hundred"),
               ("10:45:30", "10:45:30"), ("Mon, Dec 16, 2026", "Monday, December sixteenth, twenty twenty-six"),
               ("Open Mon-Fri.", "Open Monday to Friday."), ("Fri, Sat and Sun", "Friday, Saturday and Sunday"),
               ("See you Fri. Bring food.", "See you Friday. Bring food."), ("Due 5 Jan.", "Due the fifth of January."),
               ("I sat in the sun", "I sat in the sun"), ("Jan Smith", "Jan Smith"), ("We wed in Jan.", "We wed in Jan.")]:
    check("English: " + _t, _ep.prepare(_t), _w)
for _t, _w in [("A", "a"), ("É", "e accent aigu"), ("ç", "cé cédille"), ("W", "double vé"), ("5", None)]:
    check("French letter name: " + _t, _fp.letter_name(_t), _w)
for _t, _w in [("PDF", "pé dé effe"), ("04/12/2026", "quatre décembre deux mille vingtt-six"), ("10 km", "dixc kilomètres"),
               ("Louis XIV", "Louis quatorze"), ("Ctrl+Alt+Suppr", "Contrôle Alt Supprimer")]:
    check("French: " + _t, _fp.prepare(_t), _w)

# 2.1: homographs and times
import en_homographs as _eh
for _t, _w in [("Read more", "readpresent more"), ("She read the book.", "She readpast the book."), ("Close", "closeverb"),
               ("You can record the record.", "You can recordverb the record."), ("I use Windows.", "I useverb Windows."),
               ("Watch the live stream.", "Watch the liveadj stream."), ("Excuse me.", "excuseverb me.")]:
    check("English homograph: " + _t, _eh.disambiguate(_t), _w)
for _t, _w in [("Les poules couvent.", "Les poules couventvb."), ("Ils président le comité.", "Ils présidentvb le comité."),
               ("Le président parle.", "Le président parle."), ("Nous portions des sacs.", "Nous portionsvb des sacs."),
               ("J'ai six livres.", "J'ai sixc livres."), ("Ils sont tous là.", "Ils sont touspron là."), ("Je n'en veux plus.", "Je n'en veux plus.")]:
    check("French homograph: " + _t, _fp.prepare(_t), _w)
sys.path.insert(0, os.path.join(REPO, "third_party", "claritysynth"))
import ar_textnorm as _atn
for _t, _w in [("01:05 م", "الساعة الواحدة وخمس دقائق مساء"), ("12:45 ص", "الساعة الواحدة إلا ربعا صباحا"),
               ("الساعة الآن 1:00", "الساعة الآن الواحدة صباحا"), ("9:20 صباحا", "الساعة التاسعة والثلث صباحا")]:
    check("time: " + _t, _atn._x_times(_t, {"times": True}), _w)

# 2.1: Uthmani marks, fixed words, ordinals
_ap3 = open(os.path.join(REPO, "addon_src", "arabic_pipeline.py"), encoding="utf-8").read()
_u = {"re": re, "os": os, "_log_error": print, "options": {}, "_MARKS_RE": re.compile("[\u064b-\u0652]")}
exec(_ap3[_ap3.index("# ---------------------------------------------------------------- fixed words"):_ap3.index("def _arabic_core")], _u)
_u["__file__"] = os.path.join(REPO, "addon_src", "arabic_pipeline.py")
exec("import os\n_FIXED=None", _u)
import quran_prep as _qp
_pkg = types.ModuleType("_uth_pkg"); _pkg.__path__ = []; sys.modules["_uth_pkg"] = _pkg
_pkg.arabic = types.ModuleType("_uth_pkg.arabic"); _pkg.arabic.quran_prep = _qp; sys.modules["_uth_pkg.arabic"] = _pkg.arabic
sys.modules["_uth_pkg.arabic.quran_prep"] = _qp; _u.update({"__name__": "_uth_pkg.pipeline", "__package__": "_uth_pkg"})
_u["_fixed_table"].__globals__["__file__"] = _u["__file__"]
for _t, _w in [("مَٰلِكِ يَوۡمِ ٱلدِّينِ", "مَالِكِ يَوْمِ ٱلدِّينِ"), ("ذَٰلِكَ ٱلۡكِتَٰبُ", "ذَالِكَ ٱلْكِتَابُ"), ("إِنَّهُۥ كَانَ", "إِنَّهُو كَانَ"), ("إِنَّهُۥ", "إِنَّهُ"),
               ("ٱلصَّلَوٰةَ", "ٱلصَّلَاةَ"), ("عَلَىٰ هُدٗى", "عَلَى هُدًى"), ("أُو۟لَٰٓئِكَ", "أُلَائِكَ"), ("رَبِّهِمۡۖ وَ", "رَبِّهِمْ وَ")]:
    check("Uthmani: " + _t, _u["_uthmani"](_t), _w)
# 3.0: a madda on a long alif only lengthens it; at a word's start the alif with madda is آ
for _t, _w in [("ٱلسَّمَا\u0653ءِ", "ٱلسَّمَاءِ"), ("ٱلضَّا\u0653لِّينَ", "ٱلضَّالِّينَ"), ("جَا\u0653ءَ", "جَاءَ"),
               ("ا\u0653لْ", "آلْ")]:
    check("Uthmani madda: " + _t, _u["_uthmani"](_t), _w)
_u["options"]["proofing"] = True
check("proofreading: a verse number is set apart", "، ٣،" in _u["_uthmani"]("ٱلدِّينِ ۝٣ إِيَّاكَ"), True)
check("proofreading: صلى is a pause", "،" in _u["_uthmani"]("رَبِّهِمۡۖ وَ"), True)
_u["options"]["proofing"] = False
for _t, _w in [("رياض", "رِيَاض"), ("وبيروت", "وبَيْرُوت"), ("شو", "شُو"), ("ٱلقاهرةِ", "ٱلْقَاهِرَةِ"), ("مُحَمَّدٌ", "مُحَمَّدٌ")]:
    check("fixed word: " + _t, _u["_fixed_words"](_t), _w)
for _t, _w in [("الفصل 3", "الفصل الثالث"), ("الصفحة 12", "الصفحة الثانية عشرة"), ("الحرب العالمية 2", "الحرب العالمية الثانية"),
               ("الغرفة 12", "الغرفة اثنا عشر"), ("الصفحة 12 من 340", "الصفحة اثنا عشر من ثلاثمئة وأربعين")]:
    check("ordinal: " + _t, _atn.normalize(_t), _w)

# 2.1: the learned pause model
_pz = {"re": re, "unicodedata": unicodedata, "os": os, "__file__": os.path.join(REPO, "addon_src", "arabic_pipeline.py"), "options": {}, "_MARKS_RE": re.compile("[\u064b-\u0652]")}
exec(_ap3[_ap3.index("_BREAK_WORDS ="):_ap3.index("# ---------------------------------------------------------------- Qur'an")], _pz)
check("pause model loads", bool(_pz["_pause_model"]()), True)
check("pause before وقال in a long sentence", "المعدية\u060c وقال" in _pz["_phrase_breaks"]("أعلنت وزارة الصحة اليوم عن إطلاق حملة وطنية جديدة للتطعيم ضد الأمراض المعدية وقال الوزير إن الحملة ستشمل جميع المحافظات خلال الأشهر المقبلة"), True)
check("no pause in a short sentence", _pz["_phrase_breaks"]("أحب القراءة والكتابة"), "أحب القراءة والكتابة")

# 2.1 bug sweep: words that only look like a prefix + a short or exact entry stay as they are
for _t in ("لدي", "لبس", "كبس", "باكو", "بسامي"):
    check("no partial fixed word: " + _t, _u["_fixed_words"](_t), _t)
check("exact entry with و", _u["_fixed_words"]("وسامي"), "وسَامِي")
# إلى typed without its hamza or with it above: أَلَى was heard as أَلَّا, and الَى lost its alif to wasl
for _t, _w in [("الِانْتِقَالُ أَلَى", "الِانْتِقَالُ إِلَى"), ("الَى الصَّفْحَةِ", "إِلَى الصَّفْحَةِ"), ("وَاِلَى", "وَإِلَى")]:
    check("misspelled ila: " + _t, _u["_fixed_words"](_t), _w)
_drv = open(os.path.join(REPO, "addon_src", "synthDrivers", "fasih", "__init__.py"), encoding="utf-8").read()
check("delete_message argtypes spelled right", ".arg_types" in _drv, False)
check("a refused message still reports done", "skip_message(self.__text" in _drv, True)
check("icon-font characters stripped", "[\\ue000-\\uf8ff]" in _ap3 or "\ue000-\uf8ff" in _ap3, True)

# 2.1: a bilingual voice is reported as ar_EN only when its language has a three-letter country code too
_loc = open(os.path.join(REPO, "lang", "ArabicEnglish", "locale.info"), encoding="utf-8").read()
check("bilingual language: country2 and country3", ("country2=EN" in _loc, "country3=ENG" in _loc), (True, True))
check("bilingual voices spell English numbers", "_en_bilingual(chunk)" in _drv, True)

# 2.1 sweep: times and durations as phones show them, counts of one and two, dates, codes, Lebanese amounts
for _src, _want in {
'رسالة صوتية 0:05': 'رسالة صوتية خمس ثوان',
'رسالة صوتية، 1:23': 'رسالة صوتية، دقيقة وثلاث وعشرون ثانية',
'مكالمة صوتية، 00:42': 'مكالمة صوتية، اثنتان وأربعون ثانية',
'رسالة صوتية، 0:05، 12:05 م': 'رسالة صوتية، خمس ثوان، الساعة الثانية عشرة وخمس دقائق مساء',
'مكالمة صوتية فائتة 12:05 م': 'مكالمة صوتية فائتة الساعة الثانية عشرة وخمس دقائق مساء',
'تسجيل 00:05': 'تسجيل خمس ثوان',
'00:00:05': 'خمس ثوان',
'الأغنية 3:21 / 4:05': 'الأغنية ثلاث دقائق وإحدى وعشرون ثانية / أربع دقائق وخمس ثوان',
'12:00:05 ص': 'الساعة الثانية عشرة وخمس ثوان صباحا',
'الساعة 1': 'الساعة الواحدة',
'الساعة 1 م': 'الساعة الواحدة مساء',
'الساعة 1:00:00': 'الساعة الواحدة صباحا',
'الساعة 12:05': 'الساعة الثانية عشرة وخمس دقائق ظهرا',
'13:45': 'الساعة الثانية إلا ربعا مساء',
'1 رسالة جديدة': 'رسالة واحدة جديدة',
'2 رسالتان': 'رسالتان', '3½': 'ثلاثة ونصف', '2¼ ساعة': 'اثنان وربع ساعة', '2 رسالتانان': 'رسالتانان', 'منذ 2 ساعتين': 'منذ ساعتين', '2 كتابان': 'كتابان', '2 ملفين': 'ملفين', '1 رسالة واحدة': 'رسالة واحدة', '2 عنوان': 'عنوانان', '2 ملف': 'ملفان',
'منذ 2 ساعة': 'منذ ساعتين',
'منذ 1 يوم': 'منذ يوم واحد',
'2 رسائل': 'رسالتان',
'المرتبة 1 والمرتبة 2': 'المرتبة واحد والمرتبة اثنان',
'الفصل 1 والفصل 2': 'الفصل الأول والفصل الثاني',
'5 نجوم': 'خمس نجوم',
'2026-12-05': 'الخامس من ديسمبر ألفين وستة وعشرين',
'05.12.2026': 'الخامس من ديسمبر ألفين وستة وعشرين',
'1.500.000 ل.ل': 'مليون وخمسمئة ألف ليرة لبنانية',
'رمز التحقق 482913': 'رمز التحقق أَرْبَعَهْ ثَمَانِيَهْ اِثْنَانْ تِسْعَهْ وَاحِدْ ثَلَاثَهْ',
'71-234567': 'سَبْعَهْ وَاحِدْ اِثْنَانْ ثَلَاثَهْ أَرْبَعَهْ خَمْسَهْ سِتَّهْ سَبْعَهْ',
'25°م': 'خمس وعشرون درجة مئوية',
'½ ساعة': 'نصف ساعة',
'1.2 ك.ب': 'واحد فاصلة اِثْنَانْ كيلوبايت',
'الدقيقة 45': 'الدقيقة الخامسة والأربعون',
'الإصدار 2.1.3': 'الإصدار اثنان نقطة واحد نقطة ثلاثة',
}.items():
    check("textnorm " + _src, _tn.normalize(_src), _want)
# a wasl alif at the start of speech or after a pause is spoken (الله أكبر, «قال: الله»); inside a sentence it stays silent
_ap_src = open(os.path.join(REPO, "addon_src", "arabic_pipeline.py"), encoding="utf-8").read()
_i = _ap_src.index("_WASL_AFTER_PAUSE ="); _ns = {"re": re, "unicodedata": unicodedata}
exec(_ap_src[_i:_ap_src.index("\n", _i)], _ns)
for _src, _want in {"ٱللَّه أَكبر": "اللَّه أَكبر", "قَال: ٱللَّه": "قَال: اللَّه", "«ٱللَّه»": "«اللَّه»", "بِسْمِ ٱللَّه": "بِسْمِ ٱللَّه"}.items():
    check("wasl after a pause: " + _src, _ns["_WASL_AFTER_PAUSE"].sub(lambda m: m.group(1) + m.group(2) + "\u0627", _src), _want)

for _src, _want in {"مدة الاجتماع من 10:00 إلى 11:30": "مدة الاجتماع من الساعة العاشرة صباحا إلى الساعة الحادية عشرة والنصف صباحا",
                    "مدة الرحلة 2:30": "مدة الرحلة ساعتان وثلاثون دقيقة", "المدة 2:30": "المدة دقيقتان وثلاثون ثانية",
                    "مدة المكالمة 2:30": "مدة المكالمة دقيقتان وثلاثون ثانية"}.items():
    check("textnorm " + _src, _tn.normalize(_src), _want)


# 2.2: the Arabic reading switches (Speech settings): each one off reads the text as written
sys.path.insert(0, os.path.join(REPO, "third_party", "claritysynth"))
import ar_textnorm as _tn
for src, opts, want in [("وصلت 2 رسالة", {}, "وصلت رسالتان"), ("وصلت 2 رسالة", {"counted": False}, "وصلت اثنان رسالة"),
                        ("منذ 2 ساعة", {"counted": False}, "منذ اثنان ساعة"), ("5 دقائق", {"counted": False}, "خمسة دقائق"),
                        ("5 دقائق", {}, "خمس دقائق"), ("1 رسالة", {"counted": False}, "واحد رسالة"),
                        ("قال (رض)", {"honorifics": False}, "قال (رض)"), ("ص 45", {"abbrev": False}, "ص خمسة وأربعون"),
                        ("الرمز 4829", {"phone": False}, "الرمز أربعة آلاف وثمانمئة وتسعة وعشرون")]:
    check("switch %s %s" % (opts, src), _tn.normalize(src, opts), want)

# 3.0 (#30): an ISO time stamp is taken whole, seconds and time zone with it, before Latin islands are protected
for _src in ("نشر في 2026-12-19T10:30", "آخر تحديث 2026-12-19T10:30:00Z من الخادم", "في 2026-12-19T10:30:00+03:00"):
    _got = _isl["_arabic_attached"](_src)
    check("ISO stamp whole: " + _src, "T" not in _got and "19/12/2026 الساعة 10:30" in _got, True)
# 3.0 (#29): د. after a line starting with ج. is a list's fourth item; a name keeps its title
_lst = _atn.normalize("أ. تفاح\nب. موز\nج. عنب\nد. رمان")
check("list: fourth item is دال", "دَالْ" in _lst and "دكتور" not in _lst and "دُكْتُور" not in _lst, True)
check("a name keeps دكتور", "دال" not in _atn.normalize("د. علي حسن").replace("دَالْ", "دال"), True)

# 3.1 (#34): tanween fath typed or added on the alif maqsura goes on the letter before it, or it was read "ma'nyan"
import importlib.util as _ilu34
_s34 = _ilu34.spec_from_file_location("ar_prep34", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "ar_prep.py"))
_p34 = _ilu34.module_from_spec(_s34)
_s34.loader.exec_module(_p34)
for _w, _want in (("مَعْنىً", "مَعْنًى"), ("هُدَىً", "هُدًى"), ("مَعْنًى", "مَعْنًى"), ("مُسَمّىً", "مُسَمًّى"), ("رَأْيًا", "رَأْيًا"),
                  ("هِىَ", "هِىَ"), ("حَىٌّ", "حَىٌّ"), ("وَلِىًّا", "وَلِىًّا")):
    check("tanween on alif maqsura: " + _w, _p34.normalize(_w), _want)


# 3.1: the Qur'an as its three main spellings write it, and ordinary vowelled text, in ordinary spelling
_Q = [("الٓمٓ", "أَلِفْ لَامْ مِيمْ"), ("كٓهيعٓصٓ", "كَافْ هَا يَا عَيْنْ صَادْ"), ("طسٓمٓ", "طَا سِيمْ مِيمْ"),
      ("الم ذَلِكَ الْكِتَابُ لَا رَيْبَ فِيهِ", "أَلِفْ لَامْ مِيمْ ذَلِكَ الْكِتَابُ لَا رَيْبَ فِيهِ"),
      ("أُو۟لَـٰٓئِكَ عَلَىٰ هُدًى مِّن رَّبِّهِمْ ۖ", "أُلَائِكَ عَلَى هُدَمْ مِرْ رَبِّهِمْ "),       # Tanzil
      ("أُوْلَٰٓئِكَ عَلَىٰ هُدࣰى مِّن رَّبِّهِمۡۖ", "أُلَائِكَ عَلَى هُدَمْ مِرْ رَبِّهِمْ"),           # King Fahd Complex
      ("اُولٰٓئِكَ عَلٰي هُدًي مِّنۡ رَّبِّهِمۡ", "أُلَائِكَ عَلَى هُدَمْ مِرْ رَبِّهِمْ"),                 # India and Pakistan
      ("\u0627\u0650\u0655\u0646\u064e\u0651 ٱللَّهَ", "إِنَّ ٱللَّهَ"), ("وَٱلَّذِينَ ءَامَنُواْ", "وَٱلَّذِينَ آمَنُوا"),
      ("ٱلۡأٓخِرَةُ", "ٱلْآخِرَةُ"), ("ٱلرِّبَوٰاْ", "ٱلرِّبَا"), ("شَيْـًٔا", "شَيْئًا"), ("سُئِلَ مِنۢ بَعْدِ", "سُئِلَ مِمْ بَعْدِ"),
      ("ٱلنَّبِىُّ إِلَىَّ فِى", "ٱلنَّبِيُّ إِلَيَّ فِي"), ("يَوْمَ ٱلْقِيَـٰمَةِ ۗ وَٱللَّهُ", "يَوْمَ ٱلْقِيَامَة، وَٱللَّهُ"),
      ("أَنَا۠ رَبُّكَ", "أَنَ رَبُّكَ"), ("مَجْر۪ىٰهَا", "مَجْرِيهَا"), ("يَبْصُۜطُ", "يَبْسُطُ"), ("لَهٗ مَا فِي السَّمٰوٰتِ", "لَهُو مَا فِي السَّمَاوَاتِ"),
      ("ٱلۡـَٰٔنَ", "ٱلْآنَ"), ("مُحَمَّدٌ الْكَرِيمُ", "مُحَمَّدُنِ الْكَرِيمُ"), ("قُلْتُ لَهُ، ثُمَّ مَضَيْتُ", "قُلْتُ لَهُ، ثُمَّ مَضَيْتُ"),
      ("وَاَلَّذِي قَالَ", "وَاَلَّذِي قَالَ"), ("هذا كتاب جديد", "هذا كتاب جديد")]
# the reading of Warsh: its text and its own signs
_Q += [("اَ۬لذِينَ يُومِنُونَ بِالْغَيْبِ وَيُقِيمُونَ اَ۬لصَّلَوٰةَ", "ٱلَّذِينَ يُومِنُونَ بِالْغَيْبِ وَيُقِيمُونَ ٱلصَّلَاةَ"),
       ("أَلَٓمِّٓۖ", "أَلِفْ لَامْ مِيمْ،"), ("ح۪مِٓ", "حَا مِيمْ"), ("طَه۪ۖ", "طَاهَا،"), ("فِے قُلُوبِهِم مَّرَضࣱۖ", "فِي قُلُوبِهِمْ مَرَض،"),
       ("قَدَ اَفْلَحَ اَ۬لْمُومِنُونَ", "قَدَفْلَحَ ٱلْمُومِنُونَ"), ("عَذَابٌ اَلِيمࣱ فِے", "عَذَابُنَلِيمٌ فِي"), ("مَنَ اٰمَنَ وَعَمِلَ صَٰلِحاࣰ فَلَهُۥ جَزَآءً", "مَنَامَنَ وَعَمِلَ صَالِحًا فَلَهُو جَزَاءَا"),
       ("خَلَوِاْ اِلَيٰ شَيَٰطِينِهِمْ", "خَلَوِلَى شَيَاطِينِهِمْ"), ("بِالَاخِرَةِ هُمْ يُوقِنُونَ فِے اِ۬لَارْضِ", "بِٱلَاخِرَةِ هُمْ يُوقِنُونَ فِي ٱلَرْضِ"),
       ("مُجْر۪يٰهَا وَمُرْس۪يٰهَآۖ", "مُجْرَاهَا وَمُرْسَاهَا،"), ("اِ۟رْكُضْ بِرِجْلِكَۖ", "أُرْكُضْ بِرِجْلِك،"), ("عَاداࣰ اَ۬لُّاول۪يٰ", "عَادَلْ لُولَى"),
       ("شَےْءࣲ عَلِيمٌۖ", "شَيْءٍ عَلِيم،"), ("كِتَاباً عَرَبِيّاً فِيهِ ٱلسَّيِّئَاتِ", "كِتَابًا عَرَبِيًّا فِيهِ ٱلسَّيِّئَاتِ")]
for _t, _w in _Q:
    check("Qur'an: " + _t, _qp.to_plain(_t), _w)
import unicodedata as _ud
for _t in ("وَمِمَّآ أُنزِلَ إِلَيْكَ سَوَآءٌ ٱلضَّآلِّينَ", "شَيْـًٔا ٱلْأٓخِرَةُ وَءَاتَيْنَٰهُ", "قُلَ آٰلذَّكَرَيْنِ فِے شَئْاً اِلَّا"):      # as NVDA's Unicode normalization gives them
    check("Qur'an, NFC as NFD: " + _t, _qp.to_plain(_ud.normalize("NFC", _t)), _qp.to_plain(_ud.normalize("NFD", _t)))
for _t, _w in _Q:
    check("read twice, as the pipeline does: " + _t, _qp.to_plain(_qp.to_plain(_t)), _qp.to_plain(_t))
check("read twice: وَآتَيْنَاهُ", _qp.to_plain("فَآمِنُوا بِٱللَّهِ وَآتُوا"), "فَآمِنُوا بِٱللَّهِ وَآتُوا")
# ordinary vowelled text with nothing of a mushaf in it: found by a review of the Qur'an rules
for _t, _w in [("سافر علىٰ متن الطائرة", "سافر على متن الطائرة"), ("يَقُوْلُ الرَّسُوْلُ إِيْمَانٌ", "يَقُوْلُ الرَّسُوْلُ إِيْمَانٌ"),
               ("الْحَمْدُ لِلهِ، قَالَ اُكْتُبْ دَرْسَكَ", "الْحَمْدُ لِلَّهِ، قَالَ اُكْتُبْ دَرْسَكَ"), ("قَالَ اُكْتُبْ هٰذَا الدَّرْسَ", "قَالَ اُكْتُبْ هَاذَا الدَّرْسَ"),
               ("هٰذِهِ مَدِينةٌ جَمِيلةٌ", "هَاذِهِ مَدِينةٌ جَمِيلةٌ"), ("حبوب المص للسعال", "حبوب المص للسعال"), ("طسم وجديس", "طسم وجديس"),
               ("بِسْمِ اللهِ الرَّحْمٰنِ الرَّحِيمِ", "بِسْمِ اللَّهِ الرَّحْمَانِ الرَّحِيمِ"), ("ٱللهُ أَكْبَرُ", "ٱللَّهُ أَكْبَرُ"),
               ("وَصَحْبِهِ وَمَنْ وَالَاهُ", "وَصَحْبِهِ وَمَنْ وَالَاهُ"), ("كِتَابٌ\nالْقَلَمُ مَكْسُورٌ", "كِتَابٌ\nالْقَلَمُ مَكْسُورٌ"),
               ("لِنفسِهِ خَيْرٌ", "لِنفسِهِ خَيْرٌ"), ("الرَّجُلَانِ بَدَآ الْعَمَلَ", "الرَّجُلَانِ بَدَآ الْعَمَلَ")]:
    check("no mushaf: " + _t, _qp.to_plain(_t), _w)
for _a, _b, _w in [("هُو صديقي", "هُوَ صَدِيقِي", "هُوَ صَدِيقِي"), ("لَقِي الرجل", "لَقِيَ ٱلرَّجُل", "لَقِيَ ٱلرَّجُل"), ("ثُمَ ذهب", "ثُمَّ ذَهَبَ", "ثُمَّ ذَهَبَ")]:
    check("not written in full: " + _a, _qp.keep_written(_a, _b), _w)
for _t, _w in [("اهْدُونِي", "اهْدُونِي"), ("ارْمُوهُ", "ارْمُوهُ"), ("ادْعُونِي", "اُدْعُونِي"), ("اكْتُبُوهُ", "اُكْتُبُوهُ"), ("فَاغْنَرْ", "فَاغْنَرْ"),
               ("وَاتْسَابِي", "وَاتْسَابِي"), ("الْتَقَاعُدُ", "التَّقَاعُدُ"), ("الْتَحَمُّلُ", "التَّحَمُّلُ"), ("الْتَحَقَ", "الْتَحَقَ"), ("الْتَقَالِيدُ", "التَّقَالِيدُ")]:
    check("wasl, reviewed: " + _t, ar_prep.mark_wasl(_t), _w)
check("Warsh keeps a long a inside words", _qp.to_plain("ا۬لْجِبَالَ بُيُوتاࣰۖ وَالِدٌ فِے وَبَالَ"), "ٱلْجِبَالَ بُيُوتَا، وَالِدٌ فِي وَبَالَ")
check("Warsh: قُلَ اَبِاللَّهِ", _qp.to_plain("قُلَ اَبِاللَّهِ وَءَايَٰتِهِۦ فِے"), "قُلَبِٱللَّهِ وَآيَاتِهِي فِي")
check("Warsh, for a voice of ordinary spelling", _qp.to_plain("قَدَ اَفْلَحَ مَنَ اٰمَنَ فِے", assimilate=False), "قَدْ أَفْلَحَ مَنْ آمَنَ فِي")
check("Qur'an, for a voice of ordinary spelling", _qp.to_plain("هُدًى مِّن رَّبِّهِمْ", assimilate=False), "هُدًى مِنْ رَبِّهِمْ")
for _a, _b, _w in [("كِتَابٌ مُبِينٌ", "كِتَابٌ مُبِيَّنٌ", "كِتَابٌ مُبِينٌ"), ("ثم قال", "ثُمَّ قَالَ", "ثُمَّ قَالَ"), ("ثُمّ قال", "ثُمَّ قَالَ", "ثُمَّ قَالَ"),
                   ("إِنْ جاء (زيد)", "إِنَّ جَاءَ زَيْدٌ", "إِنْ جَاءَ زَيْدٌ")]:
    check("words written in full are kept: " + _a, _qp.keep_written(_a, _b), _w)
for _t, _w in [("وَاسْتَمَعَ", "وَٱسْتَمَعَ"), ("فَاكْتُبْ", "فَٱكْتُبْ"), ("بِاسْمِ", "بِٱسْمِ"), ("وَاتَّفَقَ", "وَٱتَّفَقَ"), ("وَاتْسَاب", "وَاتْسَاب"),
               ("وَاحِدٌ", "وَاحِدٌ"), ("انْظُرْ", "اُنْظُرْ"), ("امْشُوا", "امْشُوا"), ("اسْمُهُ", "اسْمُهُ"), ("الْتَقَى", "الْتَقَى"), ("الْتَقْدِيمُ", "التَّقْدِيمُ"),
               ("مِائَةٌ", "مِئَةٌ")]:
    check("wasl 3.1: " + _t, ar_prep.mark_wasl(_t), _w)
from fst import Fst as _Fst
for _g in ("Arabic", "ArabicEnglish"):
    _f = _Fst(os.path.join(REPO, "lang", _g, "g2p.fst"))
    for _t, _w in [("كُلَّهُ", "k u l l a h u"), ("لَعَلَّهُ", "l a E a l l a h u"), ("ٱللَّهُ", "l l aa h u"), ("وَلِلَّهِ", "w a l i l l aa h i"),
                   ("بِيُوتٍ", "b i y uu t i n"), ("لِيُوسُفَ", "l i y uu s u f a"), ("فِيهَا", "f ii h aa")]:
        check("%s says %s" % (_g, _t), {" ".join(x) for x in _f.apply(list(_t))}, {_w})

print("\n%d failure(s)" % fails)
if __name__ == "__main__":     # 2.23: pytest can import the file without it exiting
    sys.exit(1 if fails else 0)
