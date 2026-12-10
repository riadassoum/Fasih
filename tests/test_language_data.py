"""The compiled language data as it ships (lang/*, lang_fr/French): no build needed. 2.2: zero used to be read as
nothing by the number, spelling and key tables, with a loop that reads no input (a hang where a 0 is)."""
import glob, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fst import Fst
ROOT = os.path.dirname(HERE)
fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


for path in sorted(glob.glob(os.path.join(ROOT, "lang", "Arabic*", "*.fst")) + glob.glob(os.path.join(ROOT, "lang_fr", "French", "*.fst"))):
    rel = os.path.relpath(path, ROOT)
    if os.path.getsize(path) > 20_000_000:
        continue        # the French g2p: too big to walk here, and generated without digits
    check("%s has no loop that reads nothing" % rel, Fst(path).epsilon_cycle() is None)

for lang in ("Arabic", "ArabicEnglish"):
    d = os.path.join(ROOT, "lang", lang)
    num, spell, key = (Fst(os.path.join(d, f + ".fst")) for f in ("numbers", "spell", "key"))
    check("%s numbers: 0 is صفر" % lang, num.apply(["0"]) == {("صِفْر",)})
    check("%s numbers: 105 is three digits" % lang, num.apply(list("105")) == {("وَاحِد", "صِفْر", "خَمْسَة")})
    check("%s spell: 0 is صفر" % lang, spell.apply(["0"]) == {("صِفْر",)})
    check("%s key: 0 is صفر" % lang, key.apply(["0"]) == {("صِفْر",)})
fr = os.path.join(ROOT, "lang_fr", "French")
if os.path.isdir(fr):
    num, spell = Fst(os.path.join(fr, "numbers.fst")), Fst(os.path.join(fr, "spell.fst"))
    check("French numbers: 0 is zéro", num.apply(["0"]) == {("zéro",)})
    check("French numbers: 20 is vingt", num.apply(list("20")) in ({("vingt",)}, {("vingts",)}) or ("vingt",) in num.apply(list("20")))
    check("French spell: 0 is zéro", spell.apply(["0"]) == {("zéro",)})

print("\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
