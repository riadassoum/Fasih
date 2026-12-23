"""Learn which reading of an English homograph a sentence wants (3.1): writes scripts/en_homograph_model.tsv.

Data: Google's Wikipedia homograph data (github.com/google-research-datasets/WikipediaHomographData, Apache 2.0): about 100
sentences for each of 162 words, each labelled with the reading meant. One logistic regression for all of them, on the words
around (scripts/en_homographs.py, features): each word has its own weights, and the noun/verb pairs share a set as well, so a
pair with few verbs still knows what comes before a verb. The L1 penalty leaves under a thousand weights.
The readings are the keys of en_homographs.tsv, listed in en_homograph_keys.tsv.
usage: build_homograph_model.py WikipediaHomographData/data [--test]   (--test: learn from train only, and score on eval)"""
import collections, csv, glob, os, sys
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import en_homographs as H

DATA, TEST = sys.argv[1], "--test" in sys.argv
KEYS = {}                                      # word -> {label: key}; the commonest reading first, which is the lexicon's own
for line in open(os.path.join(HERE, "en_homograph_keys.tsv"), encoding="utf-8"):
    if line.strip() and line[0] != "#":
        w, label, key = line.split()
        KEYS.setdefault(w, {})[label] = key


def load(part):
    out = []
    for f in sorted(glob.glob(os.path.join(DATA, part, "*.tsv"))):
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
            if r["homograph"] not in KEYS or r["wordid"] not in KEYS[r["homograph"]]: continue
            b = r["sentence"].encode(); a, e = int(r["start"]), int(r["end"])       # byte offsets
            before, word, after = (x.decode("utf-8", "ignore") for x in (b[:a], b[a:e], b[e:]))
            words = lambda t: [x.lower() for x in H._WORD.findall(t)]
            out.append((r["homograph"], r["wordid"], words(before)[-3:], word, words(after)[:3]))
    return out


def vector(w, before, word, after):
    f = H.features(before, word, after)
    d = {w + "|" + x: 1.0 for x in f}
    if SHARED[w]: d.update({"|" + x: 1.0 for x in f})
    return d


POS, SHARED = {}, {}
for w, k in KEYS.items():
    verb = [l for l in k if l.endswith("_vrb")]
    SHARED[w] = len(verb) == 1 and w not in ("dove", "wound", "nestle", "wind", "winds", "tear", "buffet", "sow", "lives", "live", "use", "uses", "learned", "blessed")
    POS[w] = verb[0] if SHARED[w] else list(k)[0]

train = load("train") + ([] if TEST else load("eval"))
dv = DictVectorizer()
X = dv.fit_transform([vector(w, b, t, a) for w, _, b, t, a in train])
X.indices, X.indptr = X.indices.astype("int32"), X.indptr.astype("int32")
m = LogisticRegression(C=1, l1_ratio=1, solver="liblinear", max_iter=1000, random_state=0, fit_intercept=False)
m.fit(X, [int(l == POS[w]) for w, l, *_ in train])
weights = {f: round(float(m.coef_[0][i]), 2) for f, i in dv.vocabulary_.items() if abs(m.coef_[0][i]) >= .01}
if TEST:
    H._MODEL = ({w: (next(x for l, x in k.items() if l != POS[w]), k[POS[w]], SHARED[w]) for w, k in KEYS.items()}, weights)
    ev = load("eval"); bad = collections.Counter(w for w, l, b, t, a in ev if H.model_key(b, t, a) != KEYS[w][l])
    print("right: %.1f%% of %d sentences, %d weights" % (100 - 100 * sum(bad.values()) / len(ev), len(ev), len(weights))); print(bad.most_common(12))
else:
    with open(os.path.join(HERE, "..", "..", "scripts", "en_homograph_model.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Made by tools/lexicons/build_homograph_model.py from Google's Wikipedia homograph data (Apache 2.0).\n"
                "# W: word, key for a negative score, key for a positive one, whether the shared weights count. F: feature, weight.\n")
        for w, k in sorted(KEYS.items()):
            f.write("W\t%s\t%s\t%s\t%d\n" % (w, next(x for l, x in k.items() if l != POS[w]), k[POS[w]], SHARED[w]))
        for x, v in sorted(weights.items()): f.write("F\t%s\t%g\n" % (x, v))
    print(len(KEYS), "words,", len(weights), "weights")
