"""English homographs for Fasih: words spelled alike but read differently (record the record, read and read,
a live show and where they live, close the door and close to home).

RHVoice's English lexicon has one reading per word, sometimes the rarer one (read is "red", live as in "live show",
use and close as nouns), so "Read more" was heard "Red more" and a Close button as "close by". Here the words
around each homograph decide, with rules about the word before and after (determiners and prepositions point
to a noun, to, modals and pronouns to a verb...), and the word is replaced by a lexicon key with the right
reading (recordverb, readpast, closeadj), which tools/lexicons/en_homographs.tsv puts in the English lexicon.
3.1: for the words of en_homograph_model.tsv, a small model learnt from example sentences decides instead when there is a
sentence to read (tools/lexicons/build_homograph_model.py); the rules keep the short texts of menus and buttons.
Only for the C++ English language (American voices); a few microseconds per sentence.
Author: Riad Assoum. License: GPL-3.0 like Fasih."""
import re

DET = set("the a an this that these those my your his her its our their no every each some any another which whose what either neither".split())
PREP = set("of in on for with by from at about into onto over under through without within between against during after before upon via per among across".split())
MODAL = set("will would can could should must may might shall cannot can't won't wouldn't couldn't shouldn't mustn't 'll 'd ll".split())
DO = set("do does did don't doesn't didn't not never please let's lets".split())
SUBJ = set("i you we they".split())
SUBJ3 = set("he she it who".split())
PERF = set("have has had having 've was were been be being is are am 's".split())
OBJ = DET | set("it them me us him her you all".split())
QUANT = set("many few several all both two three four five six seven eight nine ten most more".split())
VERBY = {"to"} | MODAL | DO
LIVE_NEXT = set("music show shows stream streams streaming broadcast broadcasts performance performances concert concerts event events "
                "wire coverage version album recording recordings chat update updates demo tv radio feed audience action bait "
                "ammunition footage blog session sessions translation captions caption preview region regions mode data on".split())
LIVE_PREV = set("go goes went gone going is are was were be been being broadcast broadcasting stream streaming streamed performed "
                "performing play played playing now still".split())
CLOSE_NEXT = set("to by friend friends call calls relationship relationships enough attention together family range contact "
                 "relative relatives second look eye behind proximity encounter encounters quarters up".split())
CLOSE_PREV = set("very so too quite is are was were be being been get gets got getting stay stayed staying come came coming more most "
                 "really pretty as remain remains a".split())
METAL_NEXT = set("poisoning pipe pipes paint pencil pencils levels level exposure contamination bullet bullets acid free shot weight weights".split())
BASS_FISH = set("fish fishing boat lake pond".split())
BASS_FISH_PREV = set("sea striped largemouth smallmouth caught catch".split())
NOUN_VERB = set("""record present object project produce permit conduct contract increase decrease import progress rebel subject
 suspect convert conflict contest insult protest refund reject survey upset update extract combat transfer transport perfect console
 compound discount digest convict defect torment segment implant insert recall reset addict ally""".split())
ATE = set("separate estimate graduate moderate alternate appropriate associate duplicate approximate advocate delegate".split())
ATE_KIND = {"separate": "adj", "moderate": "adj", "alternate": "adj", "appropriate": "adj", "approximate": "adj"}

_KEYS = None


def _keys():
    """the keys present in the lexicon (generated with it): only those are written"""
    global _KEYS
    if _KEYS is None:
        import os
        here = os.path.dirname(os.path.abspath(__file__))
        _KEYS = set()
        for p in (os.path.join(here, "en_homographs.tsv"), os.path.join(here, "..", "tools", "lexicons", "en_homographs.tsv")):  # add-on, repository
            if os.path.exists(p):
                for line in open(p, encoding="utf-8"):
                    if line.strip() and not line.startswith("#"):
                        _KEYS.add(line.split("\t")[0])
                break
    return _KEYS


_TOK = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|\s+|[^\sA-Za-z]")


def _decide(w, low, i, words, cap_mid):
    """-> key or None. words: list of (lowercase word or None at a boundary)"""
    p1 = words[i - 1] if i > 0 else None
    p2 = words[i - 2] if i > 1 else None
    n1 = words[i + 1] if i + 1 < len(words) else None
    n2 = words[i + 2] if i + 2 < len(words) else None
    nounish = p1 in DET or p1 in PREP or (p1 or "").endswith("'s") or (p1 or "").isdigit()
    verbish = p1 in VERBY or p1 in SUBJ or (p1 is None and n1 in OBJ) or (p1 in ("and", "or") and n1 in OBJ and p2 not in DET)
    base = low[:-1] if low.endswith("s") and low[:-1] in NOUN_VERB else low
    if base in NOUN_VERB:
        plural = base != low
        if plural:
            if p1 in SUBJ3 or (p1 in ("also", "often", "always", "never", "usually", "still") and p2 in SUBJ3):
                return low + "verb"
            if nounish or p1 in QUANT:
                return low + "noun"
            return None
        if nounish:
            return low + "noun"
        if verbish or (p1 in ("also", "often", "always", "never", "just", "then", "not") and p2 in VERBY | SUBJ):
            return low + "verb"
        return None
    if low in ATE:
        if p1 in VERBY or p1 in SUBJ or (p1 is None and n1 in OBJ):
            return low + "verb"
        if nounish or p1 in ("is", "are", "was", "were", "be", "very", "more", "most", "as") or n1 in ("from", "and"):
            return low + ATE_KIND.get(low, "noun")
        return None
    if low == "read":
        past = (p1 in SUBJ3 and p1 != "who") or p1 in PERF or n1 == "by" or \
               (p1 in ("already", "just", "never", "ever", "recently", "once", "also") and (p2 in PERF or p2 in SUBJ | SUBJ3)) or \
               (p1 in SUBJ and (n1 in ("it", "that", "this", "the", "a", "an", "about", "yesterday") and
                                any(x in ("yesterday", "ago", "last", "once", "already") for x in words[i + 1:i + 6] if x)))
        if p1 in VERBY: past = False
        return "readpast" if past else "readpresent"
    if low in ("live", "lives"):
        if p1 is None and n1 is None and low == "live":
            return None                       # a Live badge or button
        if low == "lives":
            return None                       # the plural noun (l ay v z) and the verb (l ih v z): left to the lexicon
        adj = n1 in LIVE_NEXT or p1 in LIVE_PREV or p1 in DET or (p1 in ("go", "went", "goes") ) or \
              (n1 is None and p1 in ("go", "went", "goes", "gone", "going", "now"))
        if p1 in VERBY or p1 in SUBJ or p1 in ("who", "where", "people", "they"):
            adj = False
        return "liveadj" if adj else "liveverb"
    if low == "close":
        if p1 == "the" and n1 == "of":
            return "closeverb"                 # the close of the day: same sound as the verb
        adj = (n1 in CLOSE_NEXT or p1 in CLOSE_PREV) and p1 not in VERBY and p1 not in SUBJ
        return "closeadj" if adj else "closeverb"
    if low == "use":
        noun = nounish or p1 in ("much", "little", "good", "great", "full", "common", "personal", "commercial", "fair") or n1 in ("of", "case", "cases")
        if p1 in VERBY or p1 in SUBJ: noun = False
        return "usenoun" if noun else "useverb"
    if low in ("excuse", "abuse"):
        if nounish or p1 in ("an", "good", "poor", "lame", "child", "drug", "substance", "verbal", "physical"):
            return low + "noun"
        if p1 in VERBY or p1 in SUBJ or n1 in ("me", "us", "him", "her", "them", "my", "the", "it", "your", "yourself"):
            return low + "verb"
        return None
    if low == "house":
        if p1 in VERBY or (p1 in SUBJ and n1 in OBJ) or (p1 is None and n1 in OBJ and n1 not in DET):
            return "houseverb"
        return None
    if low == "lead":
        if n1 in METAL_NEXT or (p1 == "of" and p2 in ("made", "full", "traces", "levels", "amounts")):
            return "leadmetal"
        return None
    if low in ("wind", "winds"):
        if low == "wind" and (p1 in VERBY or p1 in SUBJ or n1 in ("up", "down", "back", "around", "it", "them", "your", "my", "the")) and p1 not in DET:
            return "windverb"
        if low == "winds" and (p1 in SUBJ3 or n1 in ("up", "down", "around", "its", "his", "her", "through")) and p1 not in DET and p1 not in ("strong", "high", "cold", "trade"):
            return "windsverb"
        return None
    if low in ("tear", "tears"):
        nxt = ("up", "down", "apart", "off", "open", "it", "them", "the", "through", "into", "out", "away", "my", "your", "his", "her")
        if low == "tear" and (p1 in VERBY or p1 in SUBJ or n1 in nxt) and p1 not in DET:
            return "tearverb"
        if low == "tears" and p1 in SUBJ3 and n1 in nxt:
            return "tearsverb"
        return None
    if low == "wound":
        if (p1 in SUBJ | SUBJ3 or p1 in PERF) and n1 in ("up", "down", "around", "back", "the", "it", "its", "his", "her", "their", "through", "tightly", "itself"):
            return "woundpast"
        return None
    if low == "bass":
        if n1 in BASS_FISH or p1 in BASS_FISH_PREV:
            return None
        return "bassmusic"
    if low == "polish":
        if cap_mid or w[:1].isupper() and p1 is None and n1 is None or n1 in ("language", "people", "government", "president", "city", "border", "history", "food", "culture", "translation", "version", "zloty"):
            return "polishcountry"
        if p1 in VERBY or p1 in SUBJ or p1 in DET or p1 in ("nail", "shoe", "furniture"):
            return "polishverb"
        return None
    if low == "content":
        if p1 in ("is", "are", "was", "were", "be", "been", "am", "i'm", "you're", "he's", "she's", "very", "quite", "perfectly", "not", "seemed", "seems",
                  "feel", "felt", "feels") and (n1 is None or n1 in ("with", "to", "and", "just", "in")) or n1 in ("with", "to") and p1 not in DET and p1 is not None and nounish is False and p1 not in ("page", "of", "add", "access"):
            return "contentadj"
        return None
    if low == "desert":
        if p1 in VERBY or p1 in SUBJ:
            return "desertverb"
        return None
    return None


RULED = NOUN_VERB | {w + "s" for w in NOUN_VERB} | ATE | {"read", "live", "close", "use", "excuse", "abuse", "house", "lead", "wind", "content",
                                                           "winds", "tear", "tears", "wound", "bass", "polish", "desert"}

# ------------------------------------------------------------------ the model (3.1)
_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+|[.!?;:,()\[\]\"]")
_CLASS = {w: c for c, ws in (
    ("D", "the a an this that these those my your his her its our their no every each some any another which whose what either neither"),
    ("P", "of in on for with by from at about into onto over under through without within between against during after before upon via per among across as"),
    ("M", "will would can could should must may might shall cannot can't won't wouldn't couldn't shouldn't mustn't"),
    ("O", "do does did don't doesn't didn't not never please let's"), ("T", "to"), ("S", "i you we they"), ("H", "he she it who"),
    ("B", "is are was were be been being am isn't aren't wasn't weren't"), ("V", "have has had having"), ("C", "and or but nor"),
    ("Q", "many few several all both two three four five six seven eight nine ten most more other"), ("U", "them me us him"),
    ("A", "also often always usually then still now only just really")) for w in ws.split()}
_ENDINGS = ("ing", "ed", "ly", "tion", "ment", "ness", "ity", "ous", "ful", "ive", "al", "ic", "able", "er", "est", "'s")


def _class(w):
    if w is None: return "#"
    if w in ".!?;:,()[]\"": return "."
    if w in _CLASS: return _CLASS[w]
    if w[0].isdigit(): return "9"
    for e in _ENDINGS:
        if w.endswith(e) and len(w) > len(e) + 1: return "-" + e
    return "-s" if w.endswith("s") and not w.endswith("ss") else "w"


def features(before, word, after):
    """what the model looks at. before, after: the words and punctuation around the word (lowercase, nearest three)"""
    p3, p2, p1 = ([None] * 3 + before[-3:])[-3:]
    n1, n2 = (after[:2] + [None, None])[:2]
    a, b, c, d = _class(p1), _class(p2), _class(n1), _class(n2)
    f = ["", "p1=%s" % p1, "p2=%s" % p2, "n1=%s" % n1, "n2=%s" % n2, "c1" + a, "c2" + b, "d1" + c, "d2" + d, "c" + b + a, "d" + c + d,
         "x" + a + c, "y" + b + a + c, "c3" + _class(p3)]
    if word[:1].isupper(): f.append("CAP" if a not in "#." else "Cap")
    if word.isupper(): f.append("UP")
    return f


_MODEL = None


def _model():
    """-> ({word: (key when the score is negative, key when positive, whether the shared weights count)}, {feature: weight})"""
    global _MODEL
    if _MODEL is None:
        import os
        words, weights = {}, {}
        try:
            for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "en_homograph_model.tsv"), encoding="utf-8"):
                r = line.rstrip("\n").split("\t")
                if r[0] == "W": words[r[1]] = (r[2], r[3], r[4] == "1")
                elif r[0] == "F": weights[r[1]] = float(r[2])
        except (OSError, ValueError, IndexError):
            words, weights = {}, {}
        _MODEL = words, weights
    return _MODEL


def model_key(before, word, after):
    """the key to write for a word the model knows (the word itself: the lexicon's own reading)"""
    words, weights = _model()
    low = word.lower()
    neg, pos, shared = words[low]
    s = 0.0
    for f in features(before, word, after):
        s += weights.get(low + "|" + f, 0.0)
        if shared: s += weights.get("|" + f, 0.0)
    return pos if s > 0 else neg


def disambiguate(text):
    toks = _TOK.findall(text)
    model = _model()[0]
    if not any(t.lower() in RULED or t.lower() in model for t in toks if t[0].isalpha()):
        return text
    keys = _keys()
    # the word sequence, with None at a sentence or clause boundary
    words, where = [], []
    for k, t in enumerate(toks):
        if t[0].isalpha():
            words.append(t.lower()); where.append(k)
        elif not t.isspace() and t in ".!?;:,()[]\"":
            words.append(None); where.append(-1)
    seq = [(m.start(), m.group()) for m in _WORD.finditer(text)]
    low = [w.lower() for _, w in seq]
    at = {p: n for n, (p, _) in enumerate(seq)}
    offs, o = [], 0
    for t in toks:
        offs.append(o); o += len(t)
    out = list(toks)
    for i, w in enumerate(words):
        if w is None or w not in RULED and w not in model:
            continue
        t = toks[where[i]]
        sent_start = i == 0 or words[i - 1] is None
        key = None
        n = at.get(offs[where[i]])
        if w in RULED:
            key = _decide(t, w, i, words, t[0].isupper() and not sent_start)
        if w in model and n is not None and (key is None or w not in RULES_FIRST and len(seq) >= SENTENCE):
            key = model_key(low[max(0, n - 3):n], t, low[n + 1:n + 4])
        at_ = lambda j: words[j] if 0 <= j < len(words) else None
        key = _sure(w, at_(i - 2), at_(i - 1), at_(i + 1), at_(i + 2)) or key
        if key and key in keys:
            out[where[i]] = key
    return "".join(out)


def _sure(low, p2, p1, n1, n2):
    """readings that one neighbour settles, whatever the model says: it learnt from an encyclopedia, where nobody says
    "I live here", "have you read it?" or "she was upset". -> key, the word itself, or None"""
    if low == "read":
        if p1 in VERBY: return "readpresent"
        if p1 in ("have", "has", "had", "having", "'ve", "was", "were", "been", "being", "be", "he", "she") or p1 and p1.endswith(("'ve", "'s")) or \
           p1 in ("already", "just", "never", "ever", "recently", "once", "also", "you", "i", "we", "they", "not") and p2 in ("have", "has", "had", "haven't", "hasn't", "hadn't"):
            return "readpast"
    elif low == "live":
        if p1 in SUBJ or p1 in ("who", "people", "to") or p1 in MODAL or p1 in DO: return "liveverb"
    elif low == "close":
        if n1 in ("button", "window", "tab", "dialog", "menu", "app", "all", "the"): return "closeverb"
        if n1 == "to" and p1 not in VERBY: return low
    elif low == "tear":
        if n1 in ("gas", "drop", "drops", "duct", "ducts") or p2 in ("shed", "shedding", "wiped", "wipe", "single", "cry"): return "tearalt"
    elif low == "upset":
        if p1 in PERF or p1 in ("very", "so", "really", "too", "get", "gets", "got", "getting", "feel", "feels", "felt", "deeply", "quite", "visibly", "extremely") or p1 and p1.endswith("'m"):
            return low
    elif low == "bow":
        if p1 == "a" and p2 in ("take", "takes", "took", "taking", "taken"): return low if "bowribbon" in _keys() else None
    return None


SENTENCE = 6            # fewer words and marks than this: a menu, a button, a heading; the model learnt from whole sentences
RULES_FIRST = {"polish", "content", "wind", "winds", "wound", "excuse"}   # few examples of the rarer reading; the rules do as well or better
