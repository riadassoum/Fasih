"""Norwegian (Bokmål) text front end for Fasih (2.2): numbers with thousands spaces or dots and decimal commas, years
(1999 → nitten nittini), ordinals (3. → tredje), dates, times (kl. 14.30), percentages, currencies (kr) and common
abbreviations, in words before the engine reads the text. Used by the driver for Norwegian voices and by the trainer."""
import re

U = ["null", "en", "to", "tre", "fire", "fem", "seks", "sju", "åtte", "ni", "ti", "elleve", "tolv", "tretten", "fjorten",
     "femten", "seksten", "sytten", "atten", "nitten"]
T = {2: "tjue", 3: "tretti", 4: "førti", 5: "femti", 6: "seksti", 7: "sytti", 8: "åtti", 9: "nitti"}
ORD = ["nullte", "første", "andre", "tredje", "fjerde", "femte", "sjette", "sjuende", "åttende", "niende", "tiende",
       "ellevte", "tolvte", "trettende", "fjortende", "femtende", "sekstende", "syttende", "attende", "nittende"]
ORDT = {2: "tjuende", 3: "trettiende", 4: "førtiende", 5: "femtiende", 6: "sekstiende", 7: "syttiende", 8: "åttiende", 9: "nittiende"}
MONTHS = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"]
ABBR = [(r"\bf\.\s?eks\.", "for eksempel"), (r"\bosv\.", "og så videre"), (r"\bdvs\.", "det vil si"),
        (r"\bbl\.\s?a\.", "blant annet"), (r"\bnr\.", "nummer"), (r"\bkl\.", "klokka"), (r"\bca\.", "cirka"),
        (r"\bmv\.", "med videre"), (r"\bpga\.", "på grunn av"), (r"\bevt\.", "eventuelt"), (r"\biflg\.", "ifølge"),
        (r"\bDr\.", "doktor"), (r"\bProf\.", "professor"), (r"\bkm/t\b", "kilometer i timen"), (r"\bkm\b", "kilometer"),
        (r"\bkg\b", "kilo"), (r"\bcm\b", "centimeter"), (r"\bmm\b", "millimeter")]


def below100(n):
    if n < 20:
        return U[n]
    t, u = divmod(n, 10)
    return T[t] + (U[u] if u else "")


def below1000(n):
    h, r = divmod(n, 100)
    if not h:
        return below100(r)
    head = "hundre" if h == 1 else U[h] + " hundre"
    return head + (" og " + below100(r) if r else "")


def number(n):
    if n == 0:
        return "null"
    out = []
    b, n = divmod(n, 10 ** 9); m, n = divmod(n, 10 ** 6); t, n = divmod(n, 1000)
    if b: out.append("en milliard" if b == 1 else below1000(b) + " milliarder")
    if m: out.append("en million" if m == 1 else below1000(m) + " millioner")
    if t: out.append("tusen" if t == 1 else below1000(t) + " tusen")
    if n: out.append(("og " if out and n < 100 else "") + below1000(n))
    return " ".join(out)


def year(n):
    """1100-1999 in hundreds (nitten nittini); 2000 and later as numbers (to tusen og tjueseks)"""
    if 1100 <= n <= 1999:
        h, r = divmod(n, 100)
        return below100(h) + (" " + below100(r) if r else " hundre")
    return number(n)


def ordinal(n):
    if n < 20:
        return ORD[n]
    t, u = divmod(n, 10)
    if n < 100:
        return ORDT[t] if u == 0 else T[t] + ORD[u]
    return number(n) + "de"


def _num(s):
    return int(re.sub(r"[ .  ]", "", s))


def prepare(text):
    import unicodedata
    text = unicodedata.normalize("NFC", text)
    for pat, rep in ABBR:
        text = re.sub(pat, rep, text)
    def date(m):
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if not (1 <= d <= 31 and 1 <= mo <= 12):
            return m.group(0)
        return "%s %s %s" % (ordinal(d), MONTHS[mo - 1], year(int(y)) if y else "")
    text = re.sub(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})?\b", date, text)
    text = re.sub(r"\b(\d{1,3})\.(?=\s+(?:%s)\b)" % "|".join(MONTHS), lambda m: ordinal(int(m.group(1))), text)
    text = re.sub(r"\b(\d{1,2})[.:](\d{2})\b(?!\.\d)", lambda m: "%s %s" % (number(int(m.group(1))), number(int(m.group(2))) if m.group(2) != "00" else "") if int(m.group(1)) < 25 and int(m.group(2)) < 60 else m.group(0), text)
    text = re.sub(r"\b(1[1-9]\d\d)\b(?![.,]\d)", lambda m: year(int(m.group(1))), text)
    text = re.sub(r"(\d[\d .]*?),(\d\d)\s*(kr|NOK)\b", lambda m: "%s kroner og %s øre" % (number(_num(m.group(1))), number(int(m.group(2)))), text)
    text = re.sub(r"(\d[\d .]*?)\s*(kr|NOK)\b", lambda m: number(_num(m.group(1))) + " kroner", text)
    text = re.sub(r"(\d[\d .]*?)\s*€", lambda m: number(_num(m.group(1))) + " euro", text)
    text = re.sub(r"\s?%", " prosent", text)
    text = re.sub(r"\b(\d{1,3}(?:[ . ]\d{3})+|\d+),(\d+)\b", lambda m: "%s komma %s" % (number(_num(m.group(1))), " ".join(U[int(c)] for c in m.group(2))), text)
    text = re.sub(r"\b\d{1,3}(?:[ . ]\d{3})+\b", lambda m: number(_num(m.group(0))), text)
    text = re.sub(r"\b\d{1,12}\b", lambda m: number(int(m.group(0))), text)
    return text
