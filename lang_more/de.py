"""German (Standard German, Germany) for Fasih: lexicon from ipa-dict de (MIT) and WikiPron (CC BY-SA, Wiktionary),
letter-to-sound rules for every other word, numbers, letters and keys."""
import re
from common import Language, STRESS

V = lambda h, f, r, l, **k: dict(vheight=h, vfront=f, vrnd=r, vlng=l, **k)
C = lambda p, t, v: dict(cplace=p, ctype=t, cvox=v)


class German(Language):
    name, code2, code3, ms_id = "German", "de", "deu", 1031
    lower = "abcdefghijklmnopqrstuvwxyzäöüß"
    upper = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜẞ"
    vowel_letters = "aeiouyäöü"
    vowels = {"ii": V("h", "f", "-", "l"), "i": V("h", "f", "-", "s"), "yy": V("h", "f", "+", "l"), "y": V("h", "f", "+", "s"),
              "ee": V("m", "f", "-", "l"), "e": V("m", "f", "-", "s"), "eh": V("m", "f", "-", "s"), "ehh": V("m", "f", "-", "l"),
              "oe": V("m", "f", "+", "l"), "oeh": V("m", "f", "+", "s"), "ax": V("m", "c", "-", "s", unstr=1),
              "ar": V("l", "c", "-", "s", unstr=1), "aa": V("l", "c", "-", "l"), "a": V("l", "c", "-", "s"),
              "oo": V("m", "b", "+", "l"), "o": V("m", "b", "+", "s"), "oh": V("m", "b", "+", "s"),
              "uu": V("h", "b", "+", "l"), "u": V("h", "b", "+", "s"),
              "ai": V("l", "c", "-", "d"), "au": V("l", "b", "+", "d"), "oi": V("m", "b", "+", "d")}
    cons = {"p": C("lab", "s", "-"), "b": C("lab", "s", "+"), "t": C("alv", "s", "-"), "d": C("alv", "s", "+"),
            "k": C("vel", "s", "-"), "g": C("vel", "s", "+"), "q": C("glo", "s", "-"),
            "pf": C("lab", "a", "-"), "ts": C("alv", "a", "-"), "tsh": C("pal", "a", "-"), "dzh": C("pal", "a", "+"),
            "f": C("lab", "f", "-"), "v": C("lab", "f", "+"), "s": C("alv", "f", "-"), "z": C("alv", "f", "+"),
            "sh": C("pal", "f", "-"), "zh": C("pal", "f", "+"), "c": C("pal", "f", "-"), "x": C("vel", "f", "-"),
            "h": C("glo", "f", "-"), "m": C("lab", "n", "+"), "n": C("alv", "n", "+"), "ng": C("vel", "n", "+"),
            "l": C("alv", "l", "+"), "r": C("uvu", "r", "+"), "rv": C("uvu", "g", "+"), "j": C("pal", "g", "+"),
            "w": C("lab", "g", "+")}
    onsets = [["p", "l"], ["p", "r"], ["b", "l"], ["b", "r"], ["t", "r"], ["d", "r"], ["k", "l"], ["k", "r"], ["k", "n"],
              ["k", "v"], ["g", "l"], ["g", "r"], ["g", "n"], ["f", "l"], ["f", "r"], ["sh", "l"], ["sh", "r"], ["sh", "m"],
              ["sh", "n"], ["sh", "v"], ["sh", "p"], ["sh", "t"], ["sh", "p", "r"], ["sh", "p", "l"], ["sh", "t", "r"],
              ["pf", "l"], ["pf", "r"], ["ts", "v"]]
    default_stress = "first"
    compound_links = ["s", "es", "n", "en"]
    compound_link_phones = {"s": "s", "es": "ax s", "n": "n", "en": "ax n"}
    compound_prefixes = {"ge": "g ax", "be": "b ax", "ver": "f eh rv", "zer": "ts eh rv", "ent": "eh n t", "emp": "eh m p",
                         "er": "eh rv", "miss": "m 1 i s", "un": "1 u n", "ab": "1 a p", "an": "1 a n", "auf": "1 au f",
                         "aus": "1 au s", "ein": "1 ai n", "mit": "m 1 i t", "nach": "n 1 aa x", "vor": "f 1 oo rv",
                         "zu": "ts u", "über": "yy b ar", "unter": "u n t ar", "durch": "d u r c", "um": "u m",
                         "weg": "v 1 eh k", "hin": "h i n", "her": "h ee rv", "dar": "d aa r", "fort": "f 1 oh rv t",
                         "zurück": "ts u r y k", "wieder": "v 1 ii d ar", "anzu": "1 a n ts u", "aufzu": "1 au f ts u",
                         "auszu": "1 au s ts u", "abzu": "1 a p ts u", "einzu": "1 ai n ts u"}
    compound_suffixes = {"e": "ax", "en": "ax n", "er": "ar", "em": "ax m", "es": "ax s", "n": "n", "s": "s", "st": "s t",
                         "t": "t", "te": "t ax", "ten": "t ax n", "ter": "t ar", "tes": "t ax s", "tem": "t ax m",
                         "ste": "s t ax", "sten": "s t ax n", "ster": "s t ar", "stes": "s t ax s", "stem": "s t ax m",
                         "ere": "ax r ax", "eren": "ax r ax n", "erer": "ax r ar", "erem": "ax r ax m", "eres": "ax r ax s",
                         "end": "ax n t", "ende": "ax n d ax", "enden": "ax n d ax n", "ender": "ax n d ar",
                         "endes": "ax n d ax s", "endem": "ax n d ax m", "nde": "n d ax", "nden": "n d ax n",
                         "nder": "n d ar", "ndes": "n d ax s", "ndem": "n d ax m",
                         "ung": "u ng", "ungen": "u ng ax n", "heit": "h ai t", "heiten": "h ai t ax n", "keit": "k ai t",
                         "keiten": "k ai t ax n", "lich": "l i c", "liche": "l i c ax", "lichen": "l i c ax n",
                         "licher": "l i c ar", "lichem": "l i c ax m", "liches": "l i c ax s", "ig": "i c", "ige": "i g ax",
                         "igen": "i g ax n", "iger": "i g ar", "isch": "i sh", "ische": "i sh ax", "ischen": "i sh ax n",
                         "ischer": "i sh ar", "chen": "c ax n", "lein": "l ai n", "in": "i n", "innen": "i n ax n",
                         "schaft": "sh a f t", "schaften": "sh a f t ax n", "los": "l oo s", "lose": "l oo z ax",
                         "bar": "b aa rv", "sam": "z aa m", "haft": "h a f t"}
    func = {
        "prep": "an auf aus bei bis durch für gegen hinter in mit nach neben ohne seit über um unter von vor während wegen zu zum zur zwischen am im ins vom beim",
        "conj": "und oder aber denn sondern dass weil wenn als ob obwohl damit sowie",
        "det": "der die das den dem des ein eine einen einem einer eines kein keine keinen keinem keiner mein meine dein deine sein seine ihr ihre unser unsere euer eure",
        "pron": "ich du er sie es wir ihr mich dich sich uns euch mir dir ihm ihnen man wer was",
        "part": "nicht nur auch schon noch sehr so ja nein doch mal",
    }
    letters = {"a": "a", "b": "be", "c": "ze", "d": "de", "e": "e", "f": "eff", "g": "ge", "h": "ha", "i": "i", "j": "jott",
               "k": "ka", "l": "ell", "m": "emm", "n": "enn", "o": "o", "p": "pe", "q": "ku", "r": "err", "s": "ess",
               "t": "te", "u": "u", "v": "fau", "w": "we", "x": "ix", "y": "ypsilon", "z": "zett", "ä": "ä", "ö": "ö", "ü": "ü",
               "ß": "eszett"}
    digits = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun"]
    punct = {",": "komma", ".": "punkt", "?": "fragezeichen", "!": "ausrufezeichen", ":": "doppelpunkt", ";": "semikolon",
             "-": "bindestrich", "(": "klammer auf", ")": "klammer zu", "\"": "anführungszeichen", "'": "apostroph",
             "%": "prozent", "$": "dollar", "€": "euro", "@": "at", "/": "schrägstrich", "+": "plus", "=": "gleich",
             "*": "stern", "#": "raute", "&": "und", "_": "unterstrich", "«": "anführungszeichen", "»": "anführungszeichen",
             "„": "anführungszeichen", "“": "anführungszeichen", "\t": "tabulator", " ": "leerzeichen"}
    keys = {"enter": "eingabe", "escape": "escape", "space": "leertaste", "tab": "tabulator", "backspace": "rücktaste",
            "delete": "entfernen", "shift": "umschalt", "control": "steuerung", "alt": "alt"}
    msg_character, msg_capital = "zeichen", "groß"
    phrasing_before = ["(", "-", "–", "—", "„"]

    IPA = {"iː": "ii", "i": "i", "ɪ": "i", "yː": "yy", "y": "y", "ʏ": "y", "eː": "ee", "e": "e", "ɛ": "eh", "ɛː": "ehh",
           "øː": "oe", "ø": "oe", "œ": "oeh", "ə": "ax", "ɐ": "ar", "aː": "aa", "a": "a", "ɑ": "a", "ɑː": "aa", "oː": "oo",
           "o": "o", "ɔ": "oh", "uː": "uu", "u": "u", "ʊ": "u", "aɪ̯": "ai", "aɪ": "ai", "aʊ̯": "au", "aʊ": "au",
           "ɔʏ̯": "oi", "ɔʏ": "oi", "ɔɪ̯": "oi", "ɔɪ": "oi", "ɐ̯": "rv", "æ": "eh", "ʌ": "a", "ɜ": "oeh", "ɒ": "oh",
           "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "ɡ": "g", "g": "g", "ʔ": "q", "p͡f": "pf", "pf": "pf",
           "t͡s": "ts", "ts": "ts", "t͡ʃ": "tsh", "tʃ": "tsh", "d͡ʒ": "dzh", "dʒ": "dzh", "f": "f", "v": "v", "s": "s",
           "z": "z", "ʃ": "sh", "ʒ": "zh", "ç": "c", "x": "x", "χ": "x", "h": "h", "m": "m", "n": "n", "ŋ": "ng",
           "l": "l", "ʁ": "r", "r": "r", "ɹ": "r", "ʀ": "r", "ɾ": "r", "j": "j", "w": "w", "θ": "s", "ð": "z",
           "n̩": "ax n", "l̩": "ax l", "m̩": "ax n", "ŋ̍": "ax n", "ɐ̃": "ar",
           "ɑ̃": "a ng", "ã": "a ng", "ɔ̃": "oh ng", "õ": "o ng", "ɛ̃": "eh ng", "œ̃": "oeh ng",
           "ɑ̃ː": "aa ng", "ɔ̃ː": "oo ng", "ɛ̃ː": "ehh ng", "œ̃ː": "oe ng"}
    SKIP = set("ˌ.‿|‖ˑ↗↘ -̥̺̝̞̪̑̊̚")

    def ipa2ph(self, p):
        """IPA (ipa-dict / WikiPron) to phones; STRESS before the vowel that follows a primary stress mark"""
        out, i, stress = [], 0, False
        keys = sorted(self.IPA, key=len, reverse=True)
        p = p.replace("ɡ", "g").replace("ʰ", "")
        while i < len(p):
            if p[i] == "ˈ":
                stress = True; i += 1; continue
            if p[i] in self.SKIP:
                i += 1; continue
            for k in keys:
                if p.startswith(k, i):
                    ph = self.IPA[k].split()
                    for x in ph:
                        if stress and x in self.vowels:
                            out.append(STRESS); stress = False
                        out.append(x)
                    i += len(k); break
            else:
                return None
        return out

    def lexicon(self, src):
        lex = {}
        okc = set(self.lower)
        # a word written in lower case first: "die" (the article) wins over "Die" (English loan), "sein" over "Sein"
        rows = [l.rstrip("\n").split("\t") for l in open(src + "/de.txt", encoding="utf-8")]
        rows.sort(key=lambda r: (r[0][:1].isupper(), r[0]))
        for parts in rows:
            if len(parts) != 2:
                continue
            word = parts[0].lower()
            if not word or any(c not in okc for c in word) or word in lex:
                continue
            ph = self.ipa2ph(parts[1].split(",")[0].strip().strip("/"))
            if ph:
                lex[word] = ph
        for line in open(src + "/deu.tsv", encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 2:
                continue
            word = parts[0].lower()
            if not word or any(c not in okc for c in word) or word in lex:
                continue
            ph = self.ipa2ph(parts[1].replace(" ", ""))
            if ph:
                lex[word] = ph
        return lex

    def rules(self):
        R = []
        def r(g, p, L="", Rc=""):
            R.append((g, p, L, Rc))
        END = ".#."
        # unstressed endings and prefixes first (a rule given earlier wins among rules of the same length)
        r("e", "ax", "V C+", END); r("en", "ax n", "V C+", END); r("el", "ax l", "V C+", END); r("em", "ax m", "V C+", END)
        r("es", "ax s", "V C+", END); r("et", "ax t", "V C+", END); r("er", "ar", "V C+", END); r("ern", "ar n", "V C+", END)
        r("ers", "ar s", "V C+", END); r("ens", "ax n s", "V C+", END); r("ung", "u ng", "", END); r("ungen", "u ng ax n", "", END)
        r("be", "b ax", END, "C"); r("ge", "g ax", END, "C")
        r("ver", "f eh rv", END, ""); r("zer", "ts eh rv", END, ""); r("er", "eh rv", END, "C")
        # a vowel is long before one consonant and a vowel, at the end, or before h; short before two consonants
        LONG = "C V"
        for g, ln, sh in (("a", "aa", "a"), ("e", "ee", "eh"), ("i", "ii", "i"), ("o", "oo", "oh"), ("u", "uu", "u"),
                          ("ä", "ehh", "eh"), ("ö", "oe", "oeh"), ("ü", "yy", "y"), ("y", "yy", "y")):
            r(g, ln, "", LONG); r(g, ln, "", END); r(g + "h", ln); r(g, sh)
        for g, ln in (("aa", "aa"), ("ee", "ee"), ("oo", "oo"), ("ie", "ii"), ("ieh", "ii")):
            r(g, ln)
        for g in ("ei", "ai", "ey", "ay"):
            r(g, "ai")
        for g in ("eu", "äu"):
            r(g, "oi")
        r("au", "au")
        r("r", "rv", "V", END); r("r", "rv", "V", "C")
        # consonants
        r("sch", "sh"); r("tsch", "tsh"); r("ch", "x", "[a|o|u]", ""); r("ch", "c"); r("chs", "k s")
        r("ch", "k", END, "[a|o|u|r|l]")
        r("ck", "k"); r("ph", "f"); r("th", "t"); r("tz", "ts"); r("z", "ts"); r("qu", "k v"); r("dt", "t")
        r("sp", "sh p", END, ""); r("st", "sh t", END, ""); r("s", "z", END, "V"); r("s", "z", "V", "V")
        r("ß", "s"); r("ss", "s"); r("s", "s")
        r("ng", "ng"); r("nk", "ng k"); r("ig", "i c", "C", END); r("igs", "i c s", "C", END)
        r("b", "p", "", END); r("d", "t", "", END); r("g", "k", "", END)
        r("b", "p", "", "[s|t]"); r("d", "t", "", "[s]"); r("g", "k", "", "[s|t]")
        r("v", "f"); r("w", "v"); r("j", "j"); r("x", "k s"); r("c", "ts", "", "[e|i|ä]"); r("c", "k")
        r("pf", "pf"); r("h", "h", END, ""); r("h", "h", "", "V"); r("h", "")
        r("tion", "ts j oo n")
        for c in "bdfgklmnprt":
            r(c, c); r(c + c, c)
        # a vowel at the start of a word begins with a glottal stop
        R2 = []
        for g, p, L, Rc in R:
            R2.append((g, p, L, Rc))
        return R2

    # ---------------------------------------------------------------- numbers
    U = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
         "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
    T = {2: "zwanzig", 3: "dreißig", 4: "vierzig", 5: "fünfzig", 6: "sechzig", 7: "siebzig", 8: "achtzig", 9: "neunzig"}

    def below100(self, n, ein=False):
        if n < 20:
            return ("ein" if ein else "eins") if n == 1 else self.U[n]
        t, u = divmod(n, 10)
        return self.T[t] if u == 0 else ("ein" if u == 1 else self.U[u]) + " und " + self.T[t]

    def below1000(self, n, ein=False):
        h, r = divmod(n, 100)
        head = ("ein hundert" if h == 1 else self.U[h] + " hundert") if h else ""
        tail = self.below100(r, ein) if r else ""
        return (head + " " + tail).strip()

    def number(self, n):
        if n == 0:
            return "null"
        parts = []
        b, n = divmod(n, 10 ** 9); m, n = divmod(n, 10 ** 6); t, n = divmod(n, 1000)
        if b: parts.append("eine milliarde" if b == 1 else self.below1000(b, True) + " milliarden")
        if m: parts.append("eine million" if m == 1 else self.below1000(m, True) + " millionen")
        if t: parts.append(self.below1000(t, True) + " tausend")
        if n: parts.append(self.below1000(n))
        return " ".join(parts)
