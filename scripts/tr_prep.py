"""Turkish text front end for Fasih (2.2): numbers with thousands dots and decimal commas, ordinals (3. → üçüncü),
dates, times, percentages (%50 → yüzde elli), currencies (₺, TL), common abbreviations, and a case ending written
after a number with an apostrophe (2023'te → iki bin yirmi üçte), in words before the engine reads the text. Used by the
driver for Turkish voices and by the trainer."""
import re

U = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
T = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
ABBR = [(r"\bvb\.", "ve benzeri"), (r"\bvs\.", "vesaire"), (r"\bDr\.", "doktor"), (r"\bProf\.", "profesör"),
        (r"\bDoç\.", "doçent"), (r"\börn\.", "örneğin"), (r"\byy\.", "yüzyıl"), (r"\bNo\.", "numara"), (r"\bTel\.", "telefon"),
        (r"\bsn\.", "sayın"), (r"\bkm/sa\b", "kilometre saat"), (r"\bkm\b", "kilometre"), (r"\bkg\b", "kilogram"),
        (r"\bcm\b", "santimetre"), (r"\bTL\b", "lira"), (r"\bTBMM\b", "Türkiye Büyük Millet Meclisi"), (r"\bABD\b", "A B D")]
VOWELS = "aeıioöuü"


def below1000(n):
    h, r = divmod(n, 100); t, u = divmod(r, 10)
    out = []
    if h: out.append("yüz" if h == 1 else U[h] + " yüz")
    if t: out.append(T[t])
    if u: out.append(U[u])
    return " ".join(out)


def number(n):
    if n == 0:
        return "sıfır"
    out = []
    b, n = divmod(n, 10 ** 9); m, n = divmod(n, 10 ** 6); t, n = divmod(n, 1000)
    if b: out.append(below1000(b) + " milyar")
    if m: out.append(below1000(m) + " milyon")
    if t: out.append("bin" if t == 1 else below1000(t) + " bin")
    if n: out.append(below1000(n))
    return " ".join(out)


def _harmony(word, front, back):
    """the vowel of a suffix by four-way harmony: the last vowel of the word decides (i ı ü u)"""
    last = next((c for c in reversed(word) if c in VOWELS), "e")
    return {"e": "i", "i": "i", "a": "ı", "ı": "ı", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[last]


def ordinal(n):
    """3 → üçüncü: -(I)ncI after the number's last word, by vowel harmony"""
    w = number(n)
    last = w.split()[-1]
    v = _harmony(last, "", "")
    return w + ("nc" + v if last[-1] in VOWELS else v + "nc" + v)


def _num(s):
    return int(s.replace(".", ""))


def prepare(text):
    import unicodedata
    text = unicodedata.normalize("NFC", text).replace("’", "'")
    for pat, rep in ABBR:
        text = re.sub(pat, rep, text)
    def date(m):
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if not (1 <= d <= 31 and 1 <= mo <= 12):
            return m.group(0)
        return "%s %s %s" % (number(d), MONTHS[mo - 1], number(int(y)) if y else "")
    text = re.sub(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", date, text)
    text = re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: "%s %s" % (number(int(m.group(1))), number(int(m.group(2))) if m.group(2) != "00" else "") if int(m.group(1)) < 25 and int(m.group(2)) < 60 else m.group(0), text)
    # ordinal: 3. sınıf, 21. yüzyıl
    text = re.sub(r"\b(\d{1,4})\.(?=\s+\w)", lambda m: ordinal(int(m.group(1))), text)
    text = re.sub(r"%\s?(\d+(?:,\d+)?)", lambda m: "yüzde " + m.group(1), text)
    text = re.sub(r"(\d[\d.]*)\s*(₺|TL)", lambda m: number(_num(m.group(1))) + " lira", text)
    text = re.sub(r"(\d[\d.]*)\s*\$", lambda m: number(_num(m.group(1))) + " dolar", text)
    text = re.sub(r"(\d[\d.]*)\s*€", lambda m: number(_num(m.group(1))) + " avro", text)
    # a suffix after a number: 2023'te, 5'i → the number in words with the suffix on its last word
    text = re.sub(r"\b(\d{1,3}(?:\.\d{3})+|\d+)['’]([a-zçğıöşü]+)", lambda m: number(_num(m.group(1))) + m.group(2), text)
    text = re.sub(r"\b(\d{1,3}(?:\.\d{3})+|\d+),(\d+)\b", lambda m: "%s virgül %s" % (number(_num(m.group(1))), number(int(m.group(2)))), text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{3})+\b", lambda m: number(_num(m.group(0))), text)
    text = re.sub(r"\b\d{1,12}\b", lambda m: number(int(m.group(0))), text)
    return text
