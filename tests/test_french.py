"""The French front end (scripts/fr_prep.py) against the shipped lexicon: every alias it emits exists, and the
liaison cases a reader would notice."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import fr_prep
fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


keys = set()
for l in open(os.path.join(ROOT, "lang_fr", "fr_lexicon.txt"), encoding="utf-8"):
    keys.add(l.split("\t", 1)[0])
missing = sorted(w + "vb" for w in fr_prep.ENT_VERBS | fr_prep.TIONS_VERBS if w + "vb" not in keys)
check("every verb alias exists in the lexicon %s" % missing, not missing)
missing = sorted(v for v in fr_prep.NUM_SILENT.values() if v not in keys)
check("every number alias exists in the lexicon %s" % missing, not missing)
for text, want in (("les amis", "les ‿zamis"), ("les haras", "les haras"), ("les héros", "les héros"), ("A-t-elle fini ?", "A-t-elle fini ?"),
                   ("Dit-il.", "Dit-‿til."), ("Nous mentions la date.", "Nous mentions la date."), ("Ils président le comité.", "Ils présidentvb le comité.")):
    got = fr_prep.prepare(text)
    check("%s -> %s (%s)" % (text, want, got), got == want)
# 3.1: numbers, times, amounts and words with two readings
for text, want in (("−5 °C", "moins cinq degrés"), ("14:30", "quatorze heures trente"), ("1/2", "un demi"), ("1 1/2", "un et un demi"),
                   ("02.03.2003", "deux mars deux mille trois"), ("1939-1945", "mille neuf cent trente-neuf à mille neuf cent quarante-cinq"),
                   ("2,5 M€", "deux virgule cinq millions d'euros"), ("30 k€", "trente mille euros"), ("192.168.1.1", "cent quatre-vingt-douze.cent soixante-huit.un.un"),
                   ("06 12 34 56 78", "zéro six douze trente-quatre cinquante-six soixante-dixhuit"), ("1 000 000e", "millionième"),
                   ("score 3-2", "score trois-deux"), ("22 mai", "vingtt-deux mai"), ("peut-être", "peutêtre"), ("Mᵐᵉ Dupont", fr_prep.prepare("Mme Dupont")),
                   ("quant à lui", "quantt à lui"), ("La femme a eu une fille", "La femme a eu une fille")):
    got = fr_prep.prepare(text)
    check("%s -> %s (%s)" % (text, want, got), got == want)
for alias in ("quantt", "asnom", "ospl", "filsfil", "dixhuitc", "vingtt", "peutêtre"):
    check("in the lexicon: " + alias, alias in keys)
print("\n%d failure(s)" % fails)
if __name__ == "__main__":     # 2.23: pytest can import the file without it exiting
    sys.exit(1 if fails else 0)
