"""Build Fasih's English pronunciation lexicon (for the C++ English language's cmulex.fst).

Sources, in order of trust (a later source only adds words the earlier ones lack):
 1. en_extra.tsv: Fasih's own entries (computing, brands, Arabic names), which override everything;
 2. RHVoice's own English lexicon (Festival's CMU lexicon, the one the English voices were trained with), unchanged;
 3. the current CMU Pronouncing Dictionary (cmusphinx/cmudict, BSD) for the words RHVoice's lacks;
 4. Wiktionary's American pronunciations (WikiPron, CC BY-SA), with stress taken from eSpeak NG;
 5. eSpeak NG (GPL-3) for frequent words still missing (wordfreq's list), instead of RHVoice's letter-to-sound guess.
Output: word<TAB>phones, phones in RHVoice's form (lowercase ARPAbet with stress digits).
usage: build_en_lexicon.py rhvoice_cmulex.tsv cmudict.dict eng_latn_us_broad.tsv en_extra.tsv out.tsv
(rhvoice_cmulex.tsv: dump_fst.py of RHVoice English's cmulex.fst)"""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OLD, CMU, WP, EXTRA, OUT = sys.argv[1:6]
VOW = {"aa", "ae", "ah", "ao", "aw", "ay", "eh", "er", "ey", "ih", "iy", "ow", "oy", "uh", "uw", "ax"}
WORD = re.compile(r"[a-z]+(?:'[a-z]+)*")

# IPA (American) -> ARPAbet, without stress; tokens are eSpeak's or WikiPron's space-separated phonemes
IPA = {"ɑ": "aa", "ɑː": "aa", "æ": "ae", "ʌ": "ah", "ə": "ax", "ɐ": "ax", "ɔ": "ao", "ɔː": "ao", "aʊ": "aw", "aɪ": "ay",
       "ɛ": "eh", "ɝ": "er", "ɜː": "er", "ɜ": "er", "ɚ": "er", "eɪ": "ey", "ɪ": "ih", "ᵻ": "ih", "ɨ": "ih", "i": "iy",
       "iː": "iy", "oʊ": "ow", "o": "ow", "əʊ": "ow", "ɔɪ": "oy", "ʊ": "uh", "u": "uw", "uː": "uw", "e": "ey", "a": "aa",
       "ɒ": "aa", "b": "b", "tʃ": "ch", "d": "d", "ð": "dh", "f": "f", "ɡ": "g", "g": "g", "h": "hh", "dʒ": "jh",
       "k": "k", "l": "l", "ɫ": "l", "m": "m", "n": "n", "ŋ": "ng", "p": "p", "ɹ": "r", "r": "r", "s": "s", "ʃ": "sh",
       "t": "t", "ɾ": "t", "ʔ": "t", "θ": "th", "v": "v", "w": "w", "ʍ": "w", "j": "y", "z": "z", "ʒ": "zh", "x": "k",
       "ɔːɹ": "ao r", "ɔɹ": "ao r", "ɑːɹ": "aa r", "ɑɹ": "aa r", "ɛɹ": "eh r", "ɪɹ": "ih r", "ʊɹ": "uh r", "oːɹ": "ao r",
       "aɪɚ": "ay er", "aɪə": "ay ax", "iə": "iy ax", "aʊɚ": "aw er", "aʊə": "aw ax", "əl": "ax l", "l̩": "ax l",
       "n̩": "ax n", "m̩": "ax m", "oː": "ao", "eə": "eh r", "ɪə": "ih r", "ʊə": "uh r", "ɑ̃": "aa n", "ɔ̃": "ao n",
       "ɛ̃": "eh n", "æ̃": "ae n"}


# WikiPron separates every symbol, so its diphthongs come in two halves (w ɪ n d p a ɪ p): read one by one they made two
# vowels of each (windpipe: "wind-pah-ip"), 18,000 words' worth until 3.1
SPLIT = {("ɛ", "ɚ"): "ɛɹ", ("ɪ", "ɚ"): "ɪɹ", ("a", "ɪ"): "aɪ", ("a", "ʊ"): "aʊ", ("e", "ɪ"): "eɪ", ("o", "ʊ"): "oʊ", ("ə", "ʊ"): "əʊ", ("ɔ", "ɪ"): "ɔɪ", ("ɛ", "ɪ"): "eɪ", ("æ", "ʊ"): "aʊ", ("ɑ", "ɪ"): "aɪ", ("ɑ", "ʊ"): "aʊ", ("d", "ʒ"): "dʒ",
         ("t", "ʃ"): "tʃ"}


def joined(s, word=""):
    """WikiPron's symbols -> eSpeak-like phonemes: ties and length of a glide dropped, diphthongs and affricates in one piece"""
    t = [x for x in re.sub("[͜͡]", "", s).split()]
    t = [re.sub("[̯̠̟̝̞̬̈̃]", "", x) if x[0] in "ɪʊuə" and len(x) > 1 else x for x in t]
    out, i = [], 0
    while i < len(t):
        two = tuple(t[i:i + 2])
        if two in SPLIT and not (two == ("ɔ", "ɪ") and t[i + 2:i + 3] == ["ŋ"]) and not (two == ("t", "ʃ") and "tsh" in word):
            out.append(SPLIT[two]); i += 2
        else:
            out.append(t[i]); i += 1
    return " ".join(out)


def ipa_tokens(s):
    """-> list of (arpabet phone, stress) with stress 1/2 on vowels the IPA marks, else 0; None if unknown"""
    out, pending = [], 0
    for t in s.split():
        while t and t[0] in "ˈˌ":
            pending = 1 if t[0] == "ˈ" else 2; t = t[1:]
        if not t: continue
        if t in ("ˈ", "ˌ", ".", "‿"): continue
        key = t if t in IPA else t.rstrip("̥̚ʰʲ̯")
        if key not in IPA: return None
        for ph in IPA[key].split():
            if ph in VOW:
                out.append((ph, pending)); pending = 0
            else:
                out.append((ph, None))
    return out


def arpa(toks):
    """(phone, stress) list -> RHVoice phones: stress digits on vowels, unstressed ah -> ax"""
    res, has1 = [], any(s == 1 for _, s in toks)
    first = True
    for ph, s in toks:
        if s is None:
            res.append(ph); continue
        if not has1 and first: s = 1          # a word always has one main stress
        first = False
        if ph == "ax" and s: ph = "ah"          # a stressed schwa is ah; an unstressed ʌ stays ah (un- in unable)
        res.append(f"{ph}{s}")
    # as in the CMU dictionary: er holds its r (er t, er ae: not er r t), and a last l or n after a consonant has its schwa (maple)
    out = []
    for x in res:
        if x == "r" and out and (out[-1] == "r" or out[-1][:2] == "er"): continue
        out.append(x)
    if len(out) > 2 and out[-1] in ("l", "n") and out[-2][:2] not in VOW and out[-2] not in ("l", "r", "w", "y", out[-1]):
        out.insert(-1, "ax0")
    return out


def esp_word(w):
    import espeak_g2p
    s = espeak_g2p.ipa(w)
    if "(" in s: return None                   # eSpeak switched language: not a reliable English guess
    t = ipa_tokens(s)
    return arpa(t) if t else None


def wiktionary(w, p):
    """RHVoice phones of a WikiPron entry, with eSpeak's stress (the file has none); eSpeak's own reading of a word whose
    entry is British (ɒ, əʊ, an r not pronounced) or has another number of vowels. On the words that the CMU dictionary also has:
    73% as in CMU, stress included; eSpeak alone 77% of common words but 63% of rare ones, against 64% here"""
    j = joined(p, w)
    t = ipa_tokens(j)
    import espeak_g2p
    e = espeak_g2p.ipa(w)
    et = ipa_tokens(e) if "(" not in e else None
    rs = lambda x: sum(ph in ("r", "er") for ph, _ in x)
    if t and "'" in w: return arpa(t)     # eSpeak reads d'you in pieces
    if not t or "ɒ" in j or "əʊ" in j or (et and rs(et) > rs(t)):
        return arpa(et) if et else arpa(t) if t else None
    ev = [x for _, x in et if x is not None] if et else []
    wv = [i for i, (_, x) in enumerate(t) if x is not None]
    if ev and wv:
        if len(ev) == len(wv):
            for k, i in enumerate(wv): t[i] = (t[i][0], ev[k])
        else: return arpa(et)               # not the same number of vowels: the stress has nowhere sure to go
    return arpa(t)


lex, src = {}, {}
for extra in EXTRA.split(","):           # en_extra.tsv,en_homographs.tsv
    for line in open(extra, encoding="utf-8"):
        line = line.split("#")[0].strip()
        if not line: continue
        w, p = line.split("\t")
        lex[w.lower()] = p.split(); src[w.lower()] = "extra"

for line in open(OLD, encoding="utf-8"):
    w, p = line.rstrip("\n").split("\t")
    if w not in lex:
        lex[w] = p.split(); src[w] = "rhvoice"

for line in open(CMU, encoding="utf-8"):
    line = line.split("#")[0].strip()
    if not line: continue
    w, *p = line.split()
    if "(" in w or not WORD.fullmatch(w) or w in lex: continue
    # as in Festival's lexicon: an unstressed AH is the schwa ax
    lex[w] = ["ax" if x == "AH0" else x.lower() for x in p]; src[w] = "cmu"

import espeak_g2p
espeak_g2p.voice("en-us")
def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1): new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


n_wp, entries = 0, {}
for line in open(WP, encoding="utf-8"):
    w, p = line.rstrip("\n").split("\t")
    if WORD.fullmatch(w.lower()) and w.lower() not in lex: entries.setdefault(w.lower(), []).append(p)
for w, ps in entries.items():
    r = [x for x in (wiktionary(w, p) for p in ps) if x]
    if not r: continue
    if len(r) > 1:                       # several readings: the one nearest to eSpeak's
        e = esp_word(w) or r[0]
        r.sort(key=lambda x: distance(x, e))
    lex[w] = r[0]; src[w] = "wiktionary"; n_wp += 1

n_es = 0
try:
    import wordfreq
    for w in wordfreq.top_n_list("en", 200000):
        if w in lex or not WORD.fullmatch(w) or len(w) < 4 or not re.search("[aeiouy]", w): continue
        p = esp_word(w)
        if p: lex[w] = p; src[w] = "espeak"; n_es += 1
except ImportError:
    pass

with open(OUT, "w", encoding="utf-8") as f:
    for w in sorted(lex):
        # RHVoice's English (Festival's CMU lexicon) has two stress levels: secondary stress counts as stressed
        f.write(w + "\t" + " ".join(x.replace("2", "1") for x in lex[w]) + "\n")
from collections import Counter
print(len(lex), "words", dict(Counter(src.values())), file=sys.stderr)
