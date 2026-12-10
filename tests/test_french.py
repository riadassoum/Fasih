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
print("\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
