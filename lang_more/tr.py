"""Turkish (Istanbul standard) for Fasih. Turkish spelling is nearly phonemic, so the letter-to-sound rules do the
reading: ğ lengthening the vowel before it (or a glide between front vowels), the circumflex vowels of loanwords
(â î û: long, and softening k g l before them), final stress by default. A small lexicon gives the common words whose
stress is not on the last syllable (place names, adverbs, loanwords, words that end in an unstressable suffix);
the stress mark goes before the stressed vowel."""
from common import Language, STRESS

V = lambda h, f, r, l, **k: dict(vheight=h, vfront=f, vrnd=r, vlng=l, **k)
C = lambda p, t, v: dict(cplace=p, ctype=t, cvox=v)

# words not stressed on their last syllable: the stressed syllable's vowel is written in capitals
STRESSED = """
Ankara İstanbul:istAnbul İzmir Bursa Antalya Adana Konya Trabzon Samsun Eskişehir:eskİşehir Türkiye Avrupa Asya
Afrika Amerika Almanya Fransa İngiltere İtalya İspanya Rusya Yunanistan:yunAnistan Mısır Suriye Irak İran Lübnan
Londra Paris Berlin Moskova Atina Kahire Bağdat Şam Beyrut Norveç
şimdi sonra belki çünkü hâlâ yarın nasıl nerede nereye nereden hangi kimse ama fakat lakin evet hayır yani
merhaba lütfen tabii affedersiniz:affEdersiniz efendim:efEndim yalnız aşağı yukarı dışarı içeri ileri geri öyle böyle
şöyle niye neden şayet hatta özellikle ancak sadece daima bazen hemen çoğu herkes hiç biraz akşam sabah
masa okul kitap:kitAp ekmek
"""


class Turkish(Language):
    name, code2, code3, ms_id = "Turkish", "tr", "tur", 1055
    lower = "abcçdefgğhıijklmnoöprsştuüvyzâîû"
    upper = "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZÂÎÛ"
    vowel_letters = "aeıioöuüâîû"
    vowels = {"a": V("l", "b", "-", "s"), "aa": V("l", "b", "-", "l"), "e": V("m", "f", "-", "s"), "ee": V("m", "f", "-", "l"),
              "ih": V("h", "b", "-", "s"), "i": V("h", "f", "-", "s"), "ii": V("h", "f", "-", "l"), "o": V("m", "b", "+", "s"),
              "oo": V("m", "b", "+", "l"), "oe": V("m", "f", "+", "s"), "u": V("h", "b", "+", "s"), "uu": V("h", "b", "+", "l"),
              "y": V("h", "f", "+", "s")}
    cons = {"p": C("lab", "s", "-"), "b": C("lab", "s", "+"), "t": C("alv", "s", "-"), "d": C("alv", "s", "+"),
            "k": C("vel", "s", "-"), "g": C("vel", "s", "+"), "ky": C("pal", "s", "-"), "gy": C("pal", "s", "+"),
            "tsh": C("pal", "a", "-"), "dzh": C("pal", "a", "+"), "f": C("lab", "f", "-"), "v": C("lab", "f", "+"),
            "s": C("alv", "f", "-"), "z": C("alv", "f", "+"), "sh": C("pal", "f", "-"), "zh": C("pal", "f", "+"),
            "h": C("glo", "f", "-"), "m": C("lab", "n", "+"), "n": C("alv", "n", "+"), "l": C("alv", "l", "+"),
            "ly": C("pal", "l", "+"), "r": C("alv", "r", "+"), "j": C("pal", "g", "+")}
    onsets = [[a, b] for a in ("p", "b", "t", "d", "k", "g", "f") for b in ("r", "l")] + [["s", "t"], ["s", "p"], ["s", "k"]]
    default_stress = "last"
    func = {
        "conj": "ve veya ya da ama fakat ki çünkü eğer hem ile",
        "part": "de da mi mı mu mü bile değil",
        "pron": "ben sen o biz siz onlar bu şu",
        "post": "için gibi kadar göre sonra önce",
    }
    letters = {"a": "a", "b": "be", "c": "ce", "ç": "çe", "d": "de", "e": "e", "f": "fe", "g": "ge", "ğ": "yumuşak ge",
               "h": "he", "ı": "ı", "i": "i", "j": "je", "k": "ke", "l": "le", "m": "me", "n": "ne", "o": "o", "ö": "ö",
               "p": "pe", "r": "re", "s": "se", "ş": "şe", "t": "te", "u": "u", "ü": "ü", "v": "ve", "y": "ye", "z": "ze",
               "q": "ku", "w": "dabılyu", "x": "iks", "â": "a", "î": "i", "û": "u"}
    digits = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
    punct = {",": "virgül", ".": "nokta", "?": "soru işareti", "!": "ünlem", ":": "iki nokta", ";": "noktalı virgül",
             "-": "tire", "(": "parantez aç", ")": "parantez kapat", "\"": "tırnak", "'": "kesme işareti",
             "%": "yüzde", "$": "dolar", "€": "avro", "₺": "lira", "@": "et", "/": "bölü", "+": "artı", "=": "eşittir",
             "*": "yıldız", "#": "diyez", "&": "ve", "_": "alt çizgi", "«": "tırnak", "»": "tırnak", "\t": "sekme",
             " ": "boşluk"}
    keys = {"enter": "enter", "escape": "escape", "space": "boşluk", "tab": "sekme", "backspace": "geri sil",
            "delete": "sil", "shift": "shift", "control": "kontrol", "alt": "alt"}
    msg_character, msg_capital = "karakter", "büyük"
    phrasing_before = ["(", "-", "–", "—", "«"]

    def lexicon(self, src):
        """the listed words, read as the rules read them, with the stress mark before the stressed vowel"""
        lex = {}
        for item in STRESSED.split():
            word, _, shape = item.partition(":")
            shape = shape or self._default_shape(word)
            lex[self.lower_tr(word)] = self.read(shape)
        return lex

    VMAP = {"a": "a", "e": "e", "ı": "ih", "i": "i", "o": "o", "ö": "oe", "u": "u", "ü": "y", "â": "aa", "î": "ii", "û": "uu"}
    LONG = {"a": "aa", "e": "ee", "ı": "ih", "i": "ii", "o": "oo", "ö": "oe", "u": "uu", "ü": "y"}
    CMAP = {"c": "dzh", "ç": "tsh", "ş": "sh", "j": "zh", "y": "j", "q": "k", "w": "v", "x": "k s"}

    def read(self, shape):
        """a word (its stressed vowel in capitals) to phones, as the rules read it, with the stress mark"""
        w = shape
        out, i = [], 0
        low = self.lower_tr(w)
        while i < len(low):
            c, up = low[i], w[i] != low[i] and w[i].isupper()
            nxt = low[i + 1] if i + 1 < len(low) else ""
            if c in self.VMAP:
                if up:
                    out.append(STRESS)
                if nxt == "ğ" and (i + 2 >= len(low) or low[i + 2] not in self.vowel_letters):
                    out.append(self.LONG[c]); i += 2; continue
                out.append(self.VMAP[c])
            elif c == "ğ":
                pass
            elif c in self.CMAP:
                out += self.CMAP[c].split()
            else:
                out.append(c)
            i += 1
        return out

    @staticmethod
    def lower_tr(w):
        return w.replace("I", "ı").replace("İ", "i").lower()

    def _default_shape(self, word):
        """the stressed vowel of a word listed without a shape, in capitals: Sezer's rule for a place name of three
        syllables or more, the first syllable otherwise (the list holds words stressed on their first syllable unless
        shaped)"""
        w = self.lower_tr(word)
        vs = [i for i, c in enumerate(w) if c in self.vowel_letters]
        if word[:1].isupper() and len(vs) >= 3:
            # Sezer: antepenult if it is heavy (closed) and the penult light, else the penult
            ante, pen = vs[-3], vs[-2]
            heavy = lambda i: i + 1 < len(w) and w[i + 1] not in self.vowel_letters and (i + 2 >= len(w) or w[i + 2] not in self.vowel_letters)
            k = ante if heavy(ante) and not heavy(pen) else pen
        else:
            k = vs[0] if vs else 0
        return w[:k] + (w[k].upper() if w[k] != "i" else "İ") + w[k + 1:]

    def rules(self):
        R = []
        def r(g, p, L="", Rc=""):
            R.append((g, p, L, Rc))
        END = ".#."
        FRONT = "[e|i|ö|ü|î]"
        # ğ: lengthens the vowel before it at the end of a word or before a consonant; between front vowels a glide;
        # otherwise silent
        for v, ln in (("a", "aa"), ("e", "ee"), ("ı", "ih"), ("i", "ii"), ("o", "oo"), ("ö", "oe"), ("u", "uu"), ("ü", "y")):
            r(v + "ğ", ln, "", END); r(v + "ğ", ln, "", "C")
        r("eği", "e j i"); r("iği", "i j i"); r("eğe", "e j e"); r("ğ", "")
        # circumflex vowels: long, with k g l before them soft
        r("kâ", "ky aa"); r("gâ", "gy aa"); r("lâ", "ly aa"); r("kû", "ky uu"); r("gû", "gy uu")
        r("â", "aa"); r("î", "ii"); r("û", "uu")
        for v, p in (("a", "a"), ("e", "e"), ("ı", "ih"), ("i", "i"), ("o", "o"), ("ö", "oe"), ("u", "u"), ("ü", "y")):
            r(v, p)
        for c, p in (("c", "dzh"), ("ç", "tsh"), ("ş", "sh"), ("j", "zh"), ("y", "j"), ("q", "k"), ("w", "v"), ("x", "k s")):
            r(c, p)
        for c in "bdfghklmnprstvz":
            r(c, c); r(c + c, c + " " + c)
        return R

    U = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
    T = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]

    def below1000(self, n):
        h, r = divmod(n, 100); t, u = divmod(r, 10)
        out = []
        if h: out.append("yüz" if h == 1 else self.U[h] + " yüz")
        if t: out.append(self.T[t])
        if u: out.append(self.U[u])
        return " ".join(out)

    def number(self, n):
        if n == 0:
            return "sıfır"
        parts = []
        b, n = divmod(n, 10 ** 9); m, n = divmod(n, 10 ** 6); t, n = divmod(n, 1000)
        if b: parts.append(self.below1000(b) + " milyar")
        if m: parts.append(self.below1000(m) + " milyon")
        if t: parts.append("bin" if t == 1 else self.below1000(t) + " bin")
        if n: parts.append(self.below1000(n))
        return " ".join(parts)
