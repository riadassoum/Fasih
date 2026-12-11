"""Norwegian Bokmål (East Norwegian standard, as read aloud) for Fasih: lexicon from NB Uttale (Språkbanken, National
Library of Norway, CC0), written-style East Norwegian transcriptions with the tonal accents; letter-to-sound rules for
other words; compound words read from their parts. The accent of a word (1 or 2) is kept on its stressed syllable (the
engine's lex_tone), which the labels carry for training (labelling.xml: syl_lex_tone)."""
import csv, re
from common import Language

V = lambda h, f, r, l, **k: dict(vheight=h, vfront=f, vrnd=r, vlng=l, **k)
C = lambda p, t, v: dict(cplace=p, ctype=t, cvox=v)


class Norwegian(Language):
    name, code2, code3, ms_id = "Norwegian", "nb", "nob", 1044
    lower = "abcdefghijklmnopqrstuvwxyzæøå"
    upper = "ABCDEFGHIJKLMNOPQRSTUVWXYZÆØÅ"
    vowel_letters = "aeiouyæøå"
    tones = ["1", "2"]
    vowels = {"ii": V("h", "f", "-", "l"), "ih": V("h", "f", "-", "s"), "yy": V("h", "f", "+", "l"), "yh": V("h", "f", "+", "s"),
              "ee": V("m", "f", "-", "l"), "eh": V("m", "f", "-", "s"), "ae": V("l", "f", "-", "l"), "aeh": V("l", "f", "-", "s"),
              "oe": V("m", "f", "+", "l"), "oeh": V("m", "f", "+", "s"), "uu": V("h", "c", "+", "l"), "uh": V("h", "c", "+", "s"),
              "oo": V("h", "b", "+", "l"), "oh": V("h", "b", "+", "s"), "oa": V("m", "b", "+", "l"), "oah": V("m", "b", "+", "s"),
              "aa": V("l", "b", "-", "l"), "ah": V("l", "b", "-", "s"), "ax": V("m", "c", "-", "s", unstr=1),
              "aej": V("l", "f", "-", "d"), "oej": V("m", "f", "+", "d"), "aew": V("l", "f", "+", "d"), "aj": V("l", "b", "-", "d"),
              "oaj": V("m", "b", "+", "d"), "ou": V("m", "b", "+", "d"),
              "nx": V("m", "c", "-", "s", unstr=1, syll="n"), "lx": V("m", "c", "-", "s", unstr=1, syll="l"),
              "rnx": V("m", "c", "-", "s", unstr=1, syll="rn"), "rlx": V("m", "c", "-", "s", unstr=1, syll="rl")}
    cons = {"p": C("lab", "s", "-"), "b": C("lab", "s", "+"), "t": C("alv", "s", "-"), "d": C("alv", "s", "+"),
            "k": C("vel", "s", "-"), "g": C("vel", "s", "+"), "rt": C("ret", "s", "-"), "rd": C("ret", "s", "+"),
            "f": C("lab", "f", "-"), "v": C("lab", "f", "+"), "s": C("alv", "f", "-"), "sj": C("pal", "f", "-"),
            "rs": C("ret", "f", "-"), "kj": C("pal", "f", "-"), "h": C("glo", "f", "-"), "m": C("lab", "n", "+"),
            "n": C("alv", "n", "+"), "rn": C("ret", "n", "+"), "ng": C("vel", "n", "+"), "l": C("alv", "l", "+"),
            "rl": C("ret", "l", "+"), "r": C("alv", "r", "+"), "j": C("pal", "g", "+")}
    onsets = [[a, b] for a in ("p", "b", "t", "d", "k", "g", "f", "s") for b in ("l", "r", "j", "v")] + \
             [["s", x] for x in ("p", "t", "k", "m", "n")] + [["s", "p", "r"], ["s", "p", "l"], ["s", "t", "r"], ["s", "k", "r"],
             ["s", "k", "j"], ["k", "n"], ["g", "n"]]
    default_stress = "first"
    compound_links = ["s", "e"]
    compound_link_phones = {"s": "s", "e": "ax"}
    compound_suffixes = {"en": "ax n", "et": "ax", "a": "ah", "ene": "ax n ax", "er": "ax r", "ere": "ax r ax",
                         "est": "ax s t", "este": "ax s t ax", "e": "ax", "s": "s", "t": "t", "te": "t ax", "de": "d ax",
                         "ing": "ih ng", "ingen": "ih ng ax n", "ingene": "ih ng ax n ax", "inger": "ih ng ax r",
                         "het": "h ee t", "heten": "h ee t ax n", "else": "ax l s ax", "lig": "l ih", "lige": "l ih ax",
                         "ig": "ih", "ige": "ih ax", "ene": "ax n ax", "ens": "ax n s", "ets": "ax s"}
    compound_prefixes = {"u": "1 uu", "be": "b ax", "for": "f oh r", "gjen": "j eh n", "an": "ah n", "mis": "m ih s"}
    func = {
        "prep": "i på av til med for fra om ved under over etter mot hos uten mellom gjennom blant bak foran",
        "conj": "og eller men for at som når hvis fordi selv om enn da",
        "det": "en ei et den det de min mitt mine din ditt dine sin sitt sine vår vårt våre deres hans hennes",
        "pron": "jeg du han hun vi dere meg deg seg oss dem man hva hvem",
        "part": "ikke også bare jo nok vel da så",
    }
    letters = {"a": "a", "b": "be", "c": "se", "d": "de", "e": "e", "f": "eff", "g": "ge", "h": "hå", "i": "i", "j": "je",
               "k": "kå", "l": "ell", "m": "emm", "n": "enn", "o": "o", "p": "pe", "q": "ku", "r": "ærr", "s": "ess",
               "t": "te", "u": "u", "v": "ve", "w": "dobbeltve", "x": "eks", "y": "y", "z": "sett", "æ": "æ", "ø": "ø",
               "å": "å"}
    digits = ["null", "en", "to", "tre", "fire", "fem", "seks", "sju", "åtte", "ni"]
    punct = {",": "komma", ".": "punktum", "?": "spørsmålstegn", "!": "utropstegn", ":": "kolon", ";": "semikolon",
             "-": "bindestrek", "(": "parentes", ")": "parentes slutt", "\"": "anførselstegn", "'": "apostrof",
             "%": "prosent", "$": "dollar", "€": "euro", "@": "krøllalfa", "/": "skråstrek", "+": "pluss", "=": "er lik",
             "*": "stjerne", "#": "firkant", "&": "og", "_": "understrek", "«": "anførselstegn", "»": "anførselstegn",
             "\t": "tabulator", " ": "mellomrom"}
    keys = {"enter": "enter", "escape": "escape", "space": "mellomrom", "tab": "tabulator", "backspace": "tilbake",
            "delete": "slett", "shift": "shift", "control": "kontroll", "alt": "alt"}
    msg_character, msg_capital = "tegn", "stor"
    phrasing_before = ["(", "-", "–", "—", "«"]

    def lexicon(self, src):
        lex = {}
        okc = set(self.lower)
        f = open(src + "/nb_uttale_leksika/e_written_pronunciation_lexicon.csv", encoding="utf-8")
        r = csv.reader(f)
        next(r)
        rows = sorted(r, key=lambda x: (x[0][:1].isupper(), x[0]))      # a word written in lower case first
        for row in rows:
            word = row[0].lower()
            if not word or any(c not in okc for c in word) or word in lex:
                continue
            ph = []
            for t in row[5].split():
                m = re.match(r"([A-Z]+)(\d?)$", t)
                if not m or m.group(1) == "_":
                    ph = None; break
                base, d = m.group(1).lower(), m.group(2)
                if base not in self.vowels and base not in self.cons:
                    ph = None; break
                if d in ("1", "2"):
                    ph.append(d)            # the word's accent, before its stressed vowel
                ph.append(base)
            if ph:
                lex[word] = ph
        return lex

    def rules(self):
        R = []
        def r(g, p, L="", Rc=""):
            R.append((g, p, L, Rc))
        END = ".#."
        # endings
        r("ene", "ax n ax", "V C+", END); r("en", "ax n", "V C+", END); r("et", "ax", "V C+", END); r("er", "ax r", "V C+", END)
        r("e", "ax", "V C+", END); r("lig", "l ih", "", END); r("ig", "ih", "", END); r("ing", "ih ng", "", END)
        r("sjon", "sj oo n"); r("tion", "sj oo n")
        # consonant clusters
        r("skj", "sj"); r("sj", "sj"); r("sk", "sj", "", "[i|y|ø|ei|øy]"); r("kj", "kj"); r("tj", "kj"); r("k", "kj", "", "[i|y]")
        r("gj", "j"); r("hj", "j"); r("lj", "j", END, ""); r("hv", "v"); r("g", "j", "", "[i|y|ei|øy]")
        r("rs", "rs"); r("rt", "rt"); r("rn", "rn"); r("rd", "r"); r("rl", "rl"); r("ng", "ng"); r("nk", "ng k")
        r("ei", "aej"); r("øy", "oej"); r("au", "aew"); r("ai", "aj"); r("oi", "oaj")
        r("d", "", "V", END); r("g", "", "[i|e]", END)
        # vowels: long before one consonant and at the end, short before two
        for g, ln, sh in (("a", "aa", "ah"), ("e", "ee", "eh"), ("i", "ii", "ih"), ("o", "oo", "oah"), ("u", "uu", "uh"),
                          ("y", "yy", "yh"), ("æ", "ae", "aeh"), ("ø", "oe", "oeh"), ("å", "oa", "oah")):
            r(g, ln, "", "C V"); r(g, ln, "", END); r(g, ln, "", "C .#."); r(g, sh)
        for c, p in (("c", "s"), ("q", "k"), ("w", "v"), ("x", "k s"), ("z", "s"), ("j", "j"), ("h", "h")):
            r(c, p)
        for c in "bdfgklmnprstv":
            r(c, c); r(c + c, c)
        return R

    U = ["null", "en", "to", "tre", "fire", "fem", "seks", "sju", "åtte", "ni", "ti", "elleve", "tolv", "tretten", "fjorten",
         "femten", "seksten", "sytten", "atten", "nitten"]
    T = {2: "tjue", 3: "tretti", 4: "førti", 5: "femti", 6: "seksti", 7: "sytti", 8: "åtti", 9: "nitti"}

    def below100(self, n):
        if n < 20:
            return self.U[n]
        t, u = divmod(n, 10)
        return self.T[t] + ("" if u == 0 else " " + self.U[u])

    def below1000(self, n, et=False):
        h, r = divmod(n, 100)
        head = ("hundre" if h == 1 else self.U[h] + " hundre") if h else ""
        if not head:
            return self.below100(r)
        return head + (" og " + self.below100(r) if r else "")

    def number(self, n):
        if n == 0:
            return "null"
        parts = []
        b, n = divmod(n, 10 ** 9); m, n = divmod(n, 10 ** 6); t, n = divmod(n, 1000)
        if b: parts.append("en milliard" if b == 1 else self.below1000(b) + " milliarder")
        if m: parts.append("en million" if m == 1 else self.below1000(m) + " millioner")
        if t: parts.append("tusen" if t == 1 else self.below1000(t) + " tusen")
        if n: parts.append(("og " if parts and n < 100 else "") + self.below1000(n))
        return " ".join(parts)

    def number_tail(self, n):
        return ("og " if n < 100 else "") + self.below1000(n)
