"""3.1: numbers and symbol names given to the main or the secondary voice.  run: python3 tests/test_number_voice.py"""
import importlib.util, os, re, sys, types
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def check(name, got, want):
    global fails
    fails += got != want
    print(("ok   " if got == want else "FAIL ") + name + ("" if got == want else "\n     got  %r\n     want %r" % (got, want)))


def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, *path))
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    return m


# ---- the text side: which numbers are marked for the secondary voice
pkg = types.ModuleType("fnv"); pkg.__path__ = [os.path.join(REPO, "addon_src")]; sys.modules["fnv"] = pkg
ap = load("fnv.arabic_pipeline", "addon_src", "arabic_pipeline.py")
show = lambda t: t.replace(ap.NUM_ON, "<").replace(ap.NUM_OFF, ">")


def marked(text, mark=True, **options):
    old = dict(ap.options); ap.options.update(options)
    try:
        out, keep = ap._protect(text, "auto", mark)
        return show(ap._unprotect(out, keep))
    finally:
        ap.options.clear(); ap.options.update(old)


for text, want in [("الغرفة 5، والباب", "الغرفة <5>، والباب"), ("عنده و5 كتب و٥ أقلام", "عنده و<5> كتب و<5> أقلام"),
                   ("في 2024/12/19", "في <2024/12/19>"), ("و12.5 و٥٪", "و<12.5> و<5%>"), ("أحب iPhone 15 Pro", "أحب iPhone 15 Pro"),
                   ("ملف mp3 و v2.5", "ملف mp3 و v2.5"), ("سعره $15.", "سعره <$15>.")]:
    check("secondary: " + text, marked(text, numbers_voice="secondary"), want)
check("automatic marks nothing", marked("الغرفة 5", False), "الغرفة 5")
check("Secondary voice first gives numbers to it", marked("الغرفة 5", mixed_priority="secondary"), "الغرفة <5>")
check("...but not Arabic-Indic ones (2.22)", marked("الغرفة ٥", mixed_priority="secondary"), "الغرفة ٥")
for opts, want in [({}, "auto"), ({"mixed_priority": "secondary"}, "secondary"),
                   ({"mixed_priority": "secondary", "numbers_voice": "primary"}, "primary")]:
    old = dict(ap.options); ap.options.update(opts); check("numbers_voice %s" % opts, ap.numbers_voice(), want)
    ap.options.clear(); ap.options.update(old)
import time
for name, text in [("digits", "ن " + "1" * 30000), ("a dotted number", "ن " + "1." * 15000 + "س"), ("spaces", "5" + " " * 30000 + "!"), ("signs", "-" * 30000)]:
    t = time.time(); marked(text, numbers_voice="secondary"); ap._UNIT.sub("", text); ap._CLOCK.sub("", text)
    check("no freeze on many " + name, time.time() - t < 1, True)
ap.set_symbol_names(["comma", "left paren", "فاصلة"])
islands = lambda t, **o: (ap.options.update(o), ap._protect(t, "auto")[1])[1]
check("a number beside a symbol's name stays with the Arabic text", islands("الغرفة 5 comma والباب", symbols_voice="secondary"), ["comma"])
check("...as before on automatic", islands("الغرفة 5 comma والباب", symbols_voice="auto"), ["5 comma"])
check("only symbol names", [ap.only_symbol_names(t) for t in ("comma left paren", "a comma", "5")], [True, False, False])

# ---- NVDA's side: symbol names, with a small stand-in for characterProcessing
log = types.SimpleNamespace(debugWarning=lambda *a, **k: print("LOG", a, sys.exc_info()[1]))
sys.modules["logHandler"] = types.SimpleNamespace(log=log)
cp = types.ModuleType("characterProcessing"); sys.modules["characterProcessing"] = cp
S = lambda r: types.SimpleNamespace(replacement=r)
DATA = {"en": {",": S("comma"), "،": S("arabic comma"), "-": S("dash"), "@": S("at")}, "ar": {",": S("فاصلة"), "،": S("فاصلة"), "-": S("شرطة"), "@": S("at")}}


class Processor:
    def __init__(self, locale): self.computedSymbols = DATA[locale]

    def _regexpRepl(self, m):
        return " %s " % self.computedSymbols[m.group()].replacement

    def say(self, text):
        return re.sub("(?P<simple>[,،@-])", self._regexpRepl, text)


class Names:
    def fetchLocaleData(self, locale):
        if locale not in DATA:
            raise LookupError(locale)
        return Processor(locale)


cp.SpeechSymbolProcessor, cp._localeSpeechSymbolProcessors = Processor, Names()
cp.processSpeechSymbol = lambda locale, s: DATA[locale][s].replacement if s in DATA[locale] else s
before = (Processor._regexpRepl, cp.processSpeechSymbol)
drv = types.ModuleType("fdrv"); drv.__path__ = [os.path.join(REPO, "addon_src")]; sys.modules["fdrv"] = drv
sn = load("fdrv.symbol_names", "addon_src", "synthDrivers", "fasih", "symbol_names.py")
want = ["en"]
sn.install(lambda: want[0])
check("Arabic NVDA, English voice", Processor("ar").say("لا، نعم"), "لا comma  نعم")
check("a character by itself", cp.processSpeechSymbol("ar", ","), "comma")
check("a letter is left alone", cp.processSpeechSymbol("ar", "ب"), "ب")
want[0] = "ar"
check("English NVDA, Arabic voice", Processor("en").say("comma, b"), "comma فاصلة  b")
check("a language NVDA has no list for", (want.__setitem__(0, "xx"), Processor("ar").say("a-b"))[1], "a شرطة b")
# Automatic: the name is in the language of the text around the symbol
want[0] = ("ar", "en")
for loc, text, out in [("ar", "google-com", "google dash com"), ("ar", "نعم google-com نعم", "نعم google dash com نعم"), ("ar", "نعم، لا", "نعم فاصلة  لا"),
                       ("ar", "google، نعم", "google فاصلة  نعم"), ("ar", "a.com/12-3 نعم", "a.com/12 dash 3 نعم"), ("ar", "3-4", "3 شرطة 4"),
                       ("en", "نعم-لا", "نعم شرطة لا"), ("en", "a-b", "a dash b"), ("en", "3-4", "3 dash 4"), ("ar", "ab-", "ab dash ")]:
    check("automatic, %s NVDA: %s" % (loc, text), Processor(loc).say(text), out)
check("automatic: a character by itself stays as NVDA names it", cp.processSpeechSymbol("ar", ","), "فاصلة")
want[0] = ("ar", None)
check("automatic without a secondary voice", Processor("ar").say("a-b"), "a شرطة b")
want[0] = ("ar", "en")
_mine = Processor("ar"); _mine.userSymbols = types.SimpleNamespace(symbols={"-": S("واصلة")}); _mine.computedSymbols = {"-": S("واصلة")}
check("automatic: a name written by the user stays", _mine.say("a-b"), "a واصلة b")
want[0] = None
check("nothing wanted", Processor("en").say("a, b"), "a comma  b")
sn.remove()
check("NVDA's functions are put back", (Processor._regexpRepl, cp.processSpeechSymbol) == before, True)
sn.remove()

print("\n%d failure(s)" % fails)
if __name__ == "__main__":
    sys.exit(1 if fails else 0)
