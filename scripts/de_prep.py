"""German text front end for Fasih (2.2): what the language data cannot know from the letters alone, written out in words
before the engine reads the text: numbers with thousands dots and decimal commas, years, ordinals (3. → dritten),
dates, times (14:30 Uhr), percentages, currencies and common abbreviations. Used by the driver for German voices and by
the trainer for German training text."""
import re

U = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf", "dreizehn",
     "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
T = {2: "zwanzig", 3: "dreißig", 4: "vierzig", 5: "fünfzig", 6: "sechzig", 7: "siebzig", 8: "achtzig", 9: "neunzig"}
ORD = {1: "erst", 3: "dritt", 7: "siebt", 8: "acht"}
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
ABBR = [(r"\bz\.\s?B\.", "zum Beispiel"), (r"\busw\.", "und so weiter"), (r"\bd\.\s?h\.", "das heißt"),
        (r"\bbzw\.", "beziehungsweise"), (r"\bca\.", "circa"), (r"\bNr\.", "Nummer"), (r"\bDr\.", "Doktor"),
        (r"\bProf\.", "Professor"), (r"\bHr\.", "Herr"), (r"\bFr\.", "Frau"), (r"\bevtl\.", "eventuell"),
        (r"\bggf\.", "gegebenenfalls"), (r"\binkl\.", "inklusive"), (r"\bu\.\s?a\.", "unter anderem"), (r"\bz\.\s?T\.", "zum Teil"),
        (r"\bvgl\.", "vergleiche"), (r"\bS\.(?=\s*\d)", "Seite"), (r"\bStr\.", "Straße"), (r"\bmind\.", "mindestens"),
        (r"\bmax\.", "maximal"), (r"\bmin\.", "minimal"), (r"\bJh\.", "Jahrhundert"), (r"\bv\.\s?Chr\.", "vor Christus"),
        (r"\bn\.\s?Chr\.", "nach Christus"), (r"\bGmbH\b", "G m b H"), (r"\bAG\b", "A G"), (r"\bEU\b", "E U"),
        (r"\bkm/h\b", "Kilometer pro Stunde"), (r"\bkm\b", "Kilometer"), (r"\bkg\b", "Kilogramm"), (r"\bcm\b", "Zentimeter"),
        (r"\bmm\b", "Millimeter"), (r"\bm²", "Quadratmeter")]


def below100(n, ein=False):
    if n < 20:
        return ("ein" if ein else "eins") if n == 1 else U[n]
    t, u = divmod(n, 10)
    return T[t] if u == 0 else ("ein" if u == 1 else U[u]) + " und " + T[t]


def below1000(n, ein=False):
    h, r = divmod(n, 100)
    head = (("ein" if h == 1 else U[h]) + " hundert") if h else ""
    return (head + " " + (below100(r, ein) if r else "")).strip()


def number(n):
    """a whole number in words (its parts as separate words, which the engine reads as German says them)"""
    if n == 0:
        return "null"
    out = []
    b, n = divmod(n, 10 ** 9); m, n = divmod(n, 10 ** 6); t, n = divmod(n, 1000)
    if b: out.append("eine Milliarde" if b == 1 else number(b) + " Milliarden")
    if m: out.append("eine Million" if m == 1 else below1000(m, True) + " Millionen")
    if t or n:
        out.append((((below1000(t, True) + " tausend") if t else "") + " " + (below1000(n) if n else "")).strip())
    return " ".join(out)


def year(n):
    """1100-1999 as hundreds (neunzehnhundertneunundneunzig); other years as numbers"""
    if 1100 <= n <= 1999:
        h, r = divmod(n, 100)
        return U[h] + " hundert" + (" " + below100(r) if r else "")
    return number(n)


def ordinal(n, ending="te"):
    """3 → dritte; ending: te, ten, ter, tes, tem (the -s- of 20 and more: zwanzigste)"""
    if n < 20:
        if n in ORD:
            return ORD[n] + ending[1:]        # dritt-e, erst-en, acht-er
        return number(n) + ending
    return number(n) + "s" + ending


def _ordinal_ending(before):
    w = before.lower().split()[-1] if before.strip() else ""
    if w in ("am", "im", "zum", "vom", "beim", "den", "dem", "des", "seit", "ab", "bis"):
        return "ten"
    if w in ("der", "die", "das"):
        return "te"
    return "ter"


def _num(s):
    return int(s.replace(".", "").replace(" ", "").replace(" ", ""))


def prepare(text):
    import unicodedata
    text = unicodedata.normalize("NFC", text)
    for pat, rep in ABBR:
        text = re.sub(pat, rep, text)
    # dates: 03.10.2026, 3.10.2026
    def date(m):
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if not (1 <= d <= 31 and 1 <= mo <= 12):
            return m.group(0)
        return "%s %s %s" % (ordinal(d, _ordinal_ending(text[:m.start()])), MONTHS[mo - 1], year(int(y)) if y else "")
    text = re.sub(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})?\b", date, text)
    # ordinal before a month or a noun: 3. Oktober, am 3. Mai, der 2. Weltkrieg
    text = re.sub(r"\b(\d{1,3})\.(?=\s+(?:%s|[A-ZÄÖÜ][a-zäöüß]))" % "|".join(MONTHS),
                  lambda m: ordinal(int(m.group(1)), _ordinal_ending(text[:m.start()])), text)
    # times: 14:30 (Uhr), 9 Uhr
    text = re.sub(r"\b(\d{1,2}):(\d{2})\s*Uhr\b", lambda m: "%s Uhr %s" % (number(int(m.group(1))), "" if m.group(2) == "00" else number(int(m.group(2)))), text)
    text = re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: "%s Uhr %s" % (number(int(m.group(1))), "" if m.group(2) == "00" else number(int(m.group(2)))) if int(m.group(1)) < 25 and int(m.group(2)) < 60 else m.group(0), text)
    # years: im Jahr 1999, 1999 alone between 1100 and 1999
    text = re.sub(r"\b(1[1-9]\d\d)\b(?![.,]\d)", lambda m: year(int(m.group(1))), text)
    # money and percent: 3,50 €, 5 %, $
    text = re.sub(r"(\d[\d.]*),(\d\d)\s*(€|EUR)", lambda m: "%s Euro %s" % (number(_num(m.group(1))), number(int(m.group(2)))), text)
    text = re.sub(r"(\d[\d.]*)\s*(€|EUR)", lambda m: number(_num(m.group(1))) + " Euro", text)
    text = re.sub(r"(\d[\d.]*)\s*\$", lambda m: number(_num(m.group(1))) + " Dollar", text)
    text = re.sub(r"\s?%", " Prozent", text)
    text = re.sub(r"\b1\s+(Million|Milliarde)\b", r"eine \1", text)
    # decimal comma, thousands dots: 3,5 / 1.000.000
    text = re.sub(r"\b(\d{1,3}(?:\.\d{3})+|\d+),(\d+)\b", lambda m: "%s Komma %s" % (number(_num(m.group(1))), " ".join(U[int(c)] for c in m.group(2))), text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{3})+\b", lambda m: number(_num(m.group(0))), text)
    text = re.sub(r"\b\d{1,12}\b", lambda m: number(int(m.group(0))), text)
    return text
