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
# 2.2: a wasla after two prefixes, or after a prefix left without its vowel (ووَٱللَّه), was left in the pronunciation; the
# engine could not say the word and dropped it, and with a comma after it the whole sentence. The article's alif after a
# prefix is silent only before the article's lam, so وَالِد and بَالِغ keep their long a.
G2P_CASES = [
    ("وَبِٱلْكِتَابِ", "w a b i l k i t aa b i"),
    ("وَبِالْكِتَابِ", "w a b i l k i t aa b i"),
    ("فَبِٱللَّهِ", "f a b i l l aa h i"),
    ("وَبِٱلشَّمْسِ", "w a b i sh sh a m s i"),
    ("وَبِالتَّالِي", "w a b i t t aa l ii"),
    ("وَكَٱلْبَيْتِ", "w a k a l b a y t i"),
    ("ووَٱللَّه", "w w a l l aa h"),
    ("وَالِدٌ", "w aa l i d u n"),
    ("بَالِغٌ", "b aa l i g u n"),
    ("وَالْكِتَابُ", "w a l k i t aa b u"),
    ("بِالشَّمْسِ", "b i sh sh a m s i"),
    ("بِالَّتِي", "b i l l a t ii"),
    # 3.0: the name of God after its prefixes, as the text normalisation writes them; يَاللَّه had three lams
    ("يَاللَّه", "y aa l l aa h"), ("وَٱللَّه", "w a l l aa h"), ("بِٱللَّه", "b i l l aa h"), ("لِلَّه", "l i l l aa h"),
    ("اللَّهُمَّ", "Q a l l aa h u m m a"), ("يَالَيْتَ", "y aa l a y t a"),
]
for lang in ("Arabic", "ArabicEnglish"):
    g2p = Fst(os.path.join(ROOT, "lang", lang, "g2p.fst"))
    for word, want in G2P_CASES:
        got = {" ".join(x) for x in g2p.apply(list(word))}
        check("%s g2p: %s is %s" % (lang, word, want), got == {want})
        check("%s g2p: %s keeps no wasla" % (lang, word), not any("ٱ" in x for x in got))
# 2.22: the English dictionary gives some vowels secondary stress (friday is f r ay1 d ey2), which the bilingual language
# does not know, so a word with one was left out: every weekday went unsaid. The engine reads a 2 as a 1 (engine patch).
d = os.path.join(ROOT, "lang", "ArabicEnglish")
lex, syl = Fst(os.path.join(d, "en", "cmulex.fst")), Fst(os.path.join(d, "syl.fst"))


def engine_phones(word):
    (ph,) = lex.apply(list(word))
    return ["e" + (p[:-1] + "1" if len(p) > 1 and p.endswith("2") else p) for p in ph]


for word in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "fridays", "today"):
    check("ArabicEnglish syllables: %s can be said" % word, bool(syl.apply(engine_phones(word))))
# 2.22: the weekdays still came out as "mon" and a strange sound, in the English voices too: the lexicon said ey2, a phone
# neither language knows. Every pronunciation now has stress 0 or 1 only, so each weekday splits into two real syllables.
import re as _re
EN = os.path.join(ROOT, "third_party", "rhvoice-english")
known = set(_re.findall(r'name="([^"]+)"', open(os.path.join(EN, "phonemes.xml"), encoding="utf-8").read()))
odd = []
for line in open(os.path.join(ROOT, "tools", "lexicons", "en_lexicon.tsv"), encoding="utf-8"):
    w, p = line.rstrip("\n").split("\t")
    odd += [(w, x) for x in p.split() if _re.sub(r"[01]$", "", x) not in known]
check("English lexicon: every phone is one the English voices know (%d odd)" % len(odd), not odd)
check("English and bilingual voices read through the same lexicon",
      open(os.path.join(EN, "cmulex.fst"), "rb").read() == open(os.path.join(d, "en", "cmulex.fst"), "rb").read())
en_lex, en_syl = Fst(os.path.join(EN, "cmulex.fst")), Fst(os.path.join(EN, "syl.fst"))
for word in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "mondays"):
    (ph,) = en_lex.apply(list(word))
    check("English: %s ends in a stressed day" % word, ph[-2:] in (("d", "ey1"), ("ey1", "z")) or ph[-3:] == ("d", "ey1", "z"))
    check("English syllables: %s splits before day" % word, any("." in s for s in en_syl.apply(list(ph))))
    check("ArabicEnglish syllables: %s splits before day" % word, any("." in s for s in syl.apply(["e" + p for p in ph])))
patch = open(os.path.join(ROOT, "engine", "rhvoice-bilingual.patch"), encoding="utf-8").read()
check("engine patch reads stress 2 as 1", "p.back()=='2'" in patch and "p.back()='1'" in patch)
fr = os.path.join(ROOT, "lang_fr", "French")
if os.path.isdir(fr):
    num, spell = Fst(os.path.join(fr, "numbers.fst")), Fst(os.path.join(fr, "spell.fst"))
    check("French numbers: 0 is zéro", num.apply(["0"]) == {("zéro",)})
    check("French numbers: 20 is vingt", num.apply(list("20")) in ({("vingt",)}, {("vingts",)}) or ("vingt",) in num.apply(list("20")))
    check("French spell: 0 is zéro", spell.apply(["0"]) == {("zéro",)})

# the intonation rules (lang/pitch-mod-ar.tree) are compiled once for every language that uses them
# (lang/build_pitch_mod.sh): all copies identical, the exclamation rule present, English shipped by the build
pm = [open(os.path.join(ROOT, "lang", l, "pitch-mod.dt"), "rb").read() for l in ("Arabic", "ArabicEnglish", "English")]
check("pitch-mod.dt identical for Arabic, ArabicEnglish and English", pm[0] == pm[1] == pm[2])
check("pitch-mod.dt has the question and exclamation rules", b"utt_type" in pm[0] and pm[0].count(b"utt_type") == 2)
check("the build adds Fasih's pitch-mod.dt to English",
      "lang/English/pitch-mod.dt" in open(os.path.join(ROOT, "addon_src", "build_release.sh"), encoding="utf-8").read())

print("\n%d failure(s)" % fails)
if __name__ == "__main__":     # 2.23: pytest can import the file without it exiting
    sys.exit(1 if fails else 0)
