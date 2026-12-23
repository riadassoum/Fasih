"""English text front end for Fasih's English voices (Bdl, Evan, Arthur, and the English of bilingual voices).

RHVoice's English reads plain words and numbers well; what it misses is what screen readers meet all day:
money, dates, decades, decimals and percentages (the British language drops the point and the percent sign),
abbreviations, keyboard keys, web and e-mail addresses, file names, units and Roman numerals. This module
rewrites those into the words a person would say, before the text reaches the engine. Pure regular
expressions: no measurable latency.
Author: Riad Assoum. License: GPL-3.0 like Fasih."""
import re

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
MONTHS = "January February March April May June July August September October November December".split()
ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}


def words(n):
    """in words, for the places the engine does not handle (years, dates, ordinals, Roman numerals)."""
    n = int(n)
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000: return ONES[n // 100] + " hundred" + (" " + words(n % 100) if n % 100 else "")
    for size, name in ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size: return words(n // size) + " " + name + (" " + words(n % size) if n % size else "")


def ordinal(n):
    w = words(n)
    head, _, last = w.rpartition("-") if "-" in w else w.rpartition(" ")
    sep = "-" if "-" in w else " "
    if last in ORD: last = ORD[last]
    elif last.endswith("y"): last = last[:-1] + "ieth"
    else: last += "th"
    return (head + sep if head else "") + last


def year(n):
    """1990 -> nineteen ninety, 2026 -> twenty twenty-six, 2005 -> two thousand five, 1900 -> nineteen hundred."""
    n = int(n)
    if 2000 <= n <= 2009 or n < 1000 or n >= 10000: return words(n)
    hi, lo = divmod(n, 100)
    if lo == 0: return words(hi) + " hundred"
    return words(hi) + " " + ("oh " + ONES[lo] if lo < 10 else words(lo))


def decade(n):
    """1990 -> nineteen nineties, 2000 -> two thousands, 80 -> eighties"""
    n = int(n)
    if n < 100: return TENS[n // 10][:-1] + "ies"
    if n % 100 == 0: return year(n) + "s"
    w = year(n)
    return w + "s" if n % 100 == 10 else w[:-1] + "ies"      # 3.1: nineteen tens


ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman(s):
    total, prev = 0, 0
    for c in reversed(s):
        v = ROMAN[c]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total


LETTER_SYMBOLS = {".": "dot", "/": "slash", "\\": "backslash", "-": "dash", "_": "underscore", ":": "colon",
                  "?": "question mark", "=": "equals", "&": "and", "#": "hash", "~": "tilde", "%": "percent",
                  "+": "plus", "@": "at"}
EXT_SAY = {"zip", "exe", "jar", "rar", "pdf", "docx", "doc", "txt", "md", "html", "htm", "css", "js", "py", "json",
           "csv", "png", "jpg", "jpeg", "gif", "mp3", "mp4", "wav", "ogg", "xlsx", "pptx", "xml", "ini", "log", "srt",
           "epub", "apk", "iso", "dll", "bat", "sh", "nvda-addon"}
EXT_WORD = {"zip", "exe", "jar", "rar", "doc", "docx", "gif", "jpeg", "log", "ini", "iso", "bat"}   # said, not spelled


def _spell(s):
    return " ".join(s.upper())


def _url_part(p):
    """one piece between symbols: www and short consonant clusters are spelled, words left to the engine"""
    if p.lower() == "www": return "W W W"
    if len(p) <= 3 and p.isalpha() and not re.search("[aeiouy]", p.lower()): return _spell(p)
    return p


def say_address(s):
    out = []
    m = re.match(r"(https?|ftp|file)://", s, re.I)
    if m:
        out.append((_spell(m.group(1)) if m.group(1).lower() != "file" else "file") + " colon slash slash")
        s = s[m.end():]
    for piece in re.split(r"([./\\\-_:?=&#~%+@])", s):
        if not piece: continue
        out.append(LETTER_SYMBOLS[piece] if piece in LETTER_SYMBOLS else _url_part(piece))
    return " ".join(out)


def _ext(e):
    e = e.lower()
    if e in EXT_WORD:
        return e
    if "-" in e:
        # nvda-addon: each part on its own (N V D A addon), not one long spelling
        return " ".join(_ext(x) for x in e.split("-") if x)
    return _spell(e) if len(e) <= 4 else e      # pdf, docx: spelled; longer ones are words (addon, sqlite)


KEYS = {"ctrl": "Control", "control": "Control", "alt": "Alt", "shift": "Shift", "del": "Delete", "delete": "Delete",
        "esc": "Escape", "escape": "Escape", "ins": "Insert", "insert": "Insert", "pgup": "Page Up", "pgdn": "Page Down",
        "pageup": "Page Up", "pagedown": "Page Down", "win": "Windows", "windows": "Windows", "cmd": "Command",
        "tab": "Tab", "enter": "Enter", "space": "Space", "home": "Home", "end": "End", "backspace": "Backspace",
        "nvda": "N V D A", "capslock": "Caps Lock", "numpad": "Num Pad", "fn": "F N", "up": "Up", "down": "Down",
        "left": "Left", "right": "Right", "applications": "Applications", "apps": "Applications", "prtsc": "Print Screen"}
UNITS = {"km": "kilometres", "kg": "kilograms", "g": "grams", "mg": "milligrams", "cm": "centimetres", "mm": "millimetres",
         "km/h": "kilometres per hour", "mph": "miles per hour", "mi": "miles", "ft": "feet", "lb": "pounds", "lbs": "pounds",
         "oz": "ounces", "ml": "millilitres", "l": "litres", "kb": "kilobytes", "mb": "megabytes", "gb": "gigabytes",
         "tb": "terabytes", "kbps": "kilobits per second", "mbps": "megabits per second", "ghz": "gigahertz",
         "mhz": "megahertz", "khz": "kilohertz", "hz": "hertz", "ms": "milliseconds", "°c": "degrees Celsius",
         "°f": "degrees Fahrenheit", "mah": "milliamp hours", "w": "watts", "kw": "kilowatts", "v": "volts",
         "gbps": "gigabits per second", "kwh": "kilowatt hours", "db": "decibels", "fps": "frames per second", "px": "pixels",
         "kcal": "kilocalories", "min": "minutes", "mins": "minutes", "sec": "seconds", "secs": "seconds", "hr": "hours", "hrs": "hours",
         "m²": "square metres", "m³": "cubic metres", "km²": "square kilometres", "km³": "cubic kilometres", "cm²": "square centimetres",
         "cm³": "cubic centimetres", "ft²": "square feet", "°": "degrees", "º": "degrees"}
UNITS_ONE = {"kilometres": "kilometre", "kilograms": "kilogram", "grams": "gram", "milligrams": "milligram",
             "centimetres": "centimetre", "millimetres": "millimetre", "miles": "mile", "feet": "foot", "pounds": "pound",
             "ounces": "ounce", "millilitres": "millilitre", "litres": "litre", "kilobytes": "kilobyte", "megabytes": "megabyte",
             "gigabytes": "gigabyte", "terabytes": "terabyte", "hertz": "hertz", "milliseconds": "millisecond",
             "degrees Celsius": "degree Celsius", "degrees Fahrenheit": "degree Fahrenheit", "watts": "watt",
             "kilowatts": "kilowatt", "volts": "volt", "decibels": "decibel", "pixels": "pixel", "kilocalories": "kilocalorie",
             "minutes": "minute", "seconds": "second", "hours": "hour", "degrees": "degree", "square metres": "square metre",
             "cubic metres": "cubic metre", "square kilometres": "square kilometre", "cubic kilometres": "cubic kilometre",
             "square centimetres": "square centimetre", "cubic centimetres": "cubic centimetre", "square feet": "square foot",
             "kilobits per second": "kilobit per second", "megabits per second": "megabit per second", "gigabits per second": "gigabit per second",
             "kilowatt hours": "kilowatt hour", "frames per second": "frame per second", "milliamp hours": "milliamp hour",
             "kilometres per hour": "kilometre per hour", "miles per hour": "mile per hour"}
ABBR = [(r"\bDr\.(?=\s+[A-Z])", "Doctor"), (r"\bProf\.(?=\s+[A-Z])", "Professor"), (r"\bMrs\.", "Missus"),
        (r"\bMs\.(?=\s+[A-Z])", "Miz"), (r"\bJr\.", "Junior"), (r"\bSr\.", "Senior"), (r"\bvs\.?(?=\s)", "versus"),
        (r"\bapprox\.", "approximately"), (r"\b[Nn]o\.\s?(?=\d)", "number "), (r"\be\.g\.", "for example"),
        (r"\bi\.e\.", "that is"), (r"\bSt\.(?=\s+[A-Z])", "Saint"), (r"\bAve\.", "Avenue"), (r"\bDept\.", "Department"),
        (r"\bFig\.\s?(?=\d)", "figure "), (r"\bVol\.\s?(?=\d)", "volume "), (r"\bpp\.\s?(?=\d)", "pages "),
        (r"\bp\.\s?(?=\d)", "page "), (r"\bca\.\s?(?=\d)", "circa "), (r"\betc\.?", "et cetera")]
REGNAL = ("Henry|Louis|Elizabeth|George|Edward|Charles|James|William|Richard|John|Pope|King|Queen|Pius|Leo|Benedict|"
          "Gregory|Peter|Philip|Frederick|Napoleon|Mary|Anne|Victoria|Ramses|Mehmed|Suleiman|Selim|Murad|Alexander|Nicholas")
COUNTED = "War|Chapter|Part|Volume|Book|Act|Scene|Section|Phase|Episode|Season|Article|Appendix|Unit|Level|Grade"
CURR = {"$": ("dollar", "dollars", "cent", "cents"), "£": ("pound", "pounds", "penny", "pence"),
        "€": ("euro", "euros", "cent", "cents"), "¥": ("yen", "yen", "", ""), "₩": ("won", "won", "", ""),
        "₹": ("rupee", "rupees", "paisa", "paise"), "₺": ("lira", "lira", "", "")}
SIGN = "[$£€¥₩₹₺]"


def _money(sym, whole, frac):
    """2.2: an amount is never deleted or scaled: £0.00 is zero pounds, ¥0.50 is zero point five yen (the yen has no
    minor unit), and a comma before exactly two final digits (2,50 €) is a decimal comma, not thousands."""
    one, many, sub1, subn = CURR[sym]
    if frac is None and re.fullmatch(r"\d{1,3},\d{2}", whole):
        whole, frac = whole.split(",")
    whole = whole.replace(",", "")
    w = int(whole) if whole else 0
    if frac and len(frac.rstrip("0")) > 2:      # 3.1: a rate ($1.2345): every digit counts
        return f"{w}.{frac} {many}"
    f = int(frac.ljust(2, "0")[:2]) if frac else 0
    if not sub1:                          # no minor unit: the decimal is read as a decimal
        num = str(w) + ((" point " + " ".join(frac.rstrip("0"))) if frac and int(frac) else "")
        return f"{num} {one if (w == 1 and not f) else many}"
    out = []
    if w or not f: out.append(f"{w} {one if w == 1 else many}")
    if f:
        out.append(f"{f} {sub1 if f == 1 else subn}")
    return " and ".join(out)


_STREET = {"St": "Street", "Ave": "Avenue", "Blvd": "Boulevard", "Rd": "Road", "Dr": "Drive", "Ln": "Lane", "Hwy": "Highway",
           "Pkwy": "Parkway", "Ct": "Court", "Pl": "Place", "Sq": "Square", "Expy": "Expressway"}
_SCALE = {"k": "thousand", "m": "million", "mn": "million", "b": "billion", "bn": "billion", "tn": "trillion", "t": "trillion"}
_PER = {"mo": "month", "month": "month", "yr": "year", "year": "year", "wk": "week", "week": "week", "d": "day", "day": "day",
        "h": "hour", "hr": "hour", "hour": "hour", "min": "minute", "night": "night", "person": "person", "user": "user"}
_COUNTRY = {"US": "U S", "CA": "Canadian", "C": "Canadian", "AU": "Australian", "A": "Australian", "NZ": "New Zealand", "HK": "Hong Kong"}
_FRACTION = {"2": ("half", "halves"), "3": ("third", "thirds"), "4": ("quarter", "quarters"), "8": ("eighth", "eighths")}
_VULGAR = {"½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8"}
_TLD = "com|org|net|edu|gov|io|co|uk|info|tv|app|dev|ai|eu|biz|lb|fr|de|es|ca|au|nz|ie|sa|ae|eg"


def _said_digits(s):
    """a telephone number: every digit, a short stop between the groups"""
    return ", ".join(" ".join(ONES[int(d)] for d in g) for g in re.findall(r"\d+", s))


def _phone(m):
    s = m.group(0)
    return ("plus " if s.startswith("+") else "") + _said_digits(s)


def _long_phone(m):
    s = m.group(0)
    groups = re.findall(r"\d+", s)
    if len(groups) == 1:                       # +96170123456: threes, the last group two to four
        g = groups[0]; groups = [g[i:i + 3] for i in range(0, len(g), 3)]
        if len(groups) > 1 and len(groups[-1]) == 1: groups[-2:] = [groups[-2] + groups[-1]]
    return "plus " + _said_digits(" ".join(groups))


def _fractions(t):
    import math
    t = re.sub("(\\d)?\\s?([½⅓⅔¼¾⅛⅜⅝⅞])", lambda m: (m.group(1) + " " if m.group(1) else " " if m.group(0)[0].isspace() else "") + _VULGAR[m.group(2)], t)

    def say(m):
        whole, n, d = m.group(1), int(m.group(2)), m.group(3)
        if n >= int(d) or math.gcd(n, int(d)) > 1: return m.group(0)
        one, many = _FRACTION[d]
        if whole:
            return whole.strip() + " and " + ("a" if n == 1 else ONES[n]) + " " + (one if n == 1 else many)
        return ONES[n] + " " + (one if n == 1 else many)
    return re.sub(r"(?<![\d/.,-])(?<![Pp]age )(?<![Ss]tep )(?<![Pp]art )(?<![Ss]lide )(?<![Ll]evel )(\d{1,3}[ -])?(\d)/([2348])(?![\d/]|[.,-]\d)(?:th|rd)?\b", say, t)


def _maths(t, day_first):
    """3.1: what was dropped or read in pieces: telephone numbers, ranges, fractions, sums, amounts in millions, streets"""
    # telephone numbers: (555) 123-4567, +1 555-123-4567, 555.123.4567; +961 70 123 456; 123-45-6789
    t = re.sub(r"(?<![\w.+/-])(?:\+?1[-. ]?)?(?:\(\d{3}\)[-. ]?|\d{3}([-. ]))\d{3}(?(1)\1|[-. ])\d{4}(?:-\d{1,4})?(?![\w/-]|\.\d)", _phone, t)
    t = re.sub(r"(?<![\w.+])\+\d(?:[ -]?\d){7,14}(?![\w-])", _long_phone, t)
    t = re.sub(r"(?<![\w.+/-])\d{3}-\d{2}-\d{4}(?![\w/-])", _phone, t)
    # 1428 Elm St. and New York, NY 10001: a street, a post code
    t = re.sub(r"\b(\d+[A-Za-z]?\s+(?:[NSEW]\.?\s+)?(?:[A-Z][\w']*\s+|\d+(?:st|nd|rd|th)\s+){1,3})(" + "|".join(_STREET) + r")\b(\.?)(?=[\s,;.!?)]|$)",
               lambda m: re.sub(r"\b([NSEW])\.?(?=\s)", lambda c: {"N": "North", "S": "South", "E": "East", "W": "West"}[c.group(1)], m.group(1)) +
               _STREET[m.group(2)] + ("." if m.group(3) and re.match(r"\s*(?:$|[A-Z])", m.string[m.end():]) else ""), t)
    t = re.sub(r"(,\s*[A-Z]{2}\s+)(\d{5})(?:-(\d{4}))?\b", lambda m: m.group(1) + _said_digits(m.group(2) + " " + (m.group(3) or "")), t)
    # ranges: 1939–1945, pages 12-15, $50-$100, 5pm-7pm, 9:00-17:00
    t = re.sub(r"\b(1[1-9]\d\d|20\d\d)\s?[-–]\s?(1[1-9]\d\d|20\d\d|\d\d)\b(?![-–/.:]?\d|\s?=)",
               lambda m: year(m.group(1)) + " to " + (year(m.group(2)) if len(m.group(2)) == 4 else words(m.group(2)))
               if (len(m.group(2)) == 4 and int(m.group(1)) <= int(m.group(2))) or (len(m.group(2)) == 2 and int(m.group(1)[2:]) < int(m.group(2)) and int(m.group(2)) > 12)
               else m.group(0), t)
    t = re.sub(r"(\d{2}s)\s?[-–]\s?(?=(?:\d\d)?\d0s\b)", r"\1 to ", t)
    t = re.sub(r"(" + SIGN + r"\s?\d[\d,.]*[kKmMbB]?)\s?[-–]\s?(?=" + SIGN + r"\s?\d)", r"\1 to ", t)
    t = re.sub(r"(" + SIGN + r")\s?(\d[\d,.]*)\s?[-–]\s?(\d[\d,.]*\d|\d)(?![\w-])", r"\2 to \1\3", t)
    t = re.sub(r"(\d\s?[AaPp]\.?[Mm]\b\.?|:\d\d)\s?[-–]\s?(?=\d{1,2}(?::\d\d|\s?[AaPp]\.?[Mm]\b))", r"\1 to ", t)
    t = re.sub(r"(\d%?)\s?–\s?(?=\d)", r"\1 to ", t)

    def span(m):
        a, b = m.group(1), m.group(2)
        return m.group(0) if a[0] == "0" and "." not in a or float(a) >= float(b) or b in ("800", "888") or (a, b) in (("9", "11"), ("7", "11")) else a + " to " + b
    t = re.sub(r"(?<![\w.,:/+=–-])(\d{1,2}(?:\.\d+)?|\d{3}(?=-\d+(?:%|\s?(?:mm|cm|km|kg|mg|g|ml|ms|hz|px|w|v)\b)))-(\d{1,3}(?:\.\d+)?)(?=%|\s+[A-Za-z]|\s?(?:" + "|".join(sorted((re.escape(u) for u in UNITS), key=len, reverse=True)) + r")(?!\w))(?!\s?[-=/+])", span, t, flags=re.I)
    t = re.sub(r"\b([Pp]ages?|pp\.|[Cc]hapters?|[Vv]erses?|[Ll]ines?|[Ii]tems?|[Rr]ows?|[Ss]teps?|[Ss]ections?|[Aa]ges?|[Aa]ged)(\s+)(\d{1,4})-(\d{1,4})(?![\w-])",
               lambda m: m.group(1) + m.group(2) + m.group(3) + (" to " if int(m.group(3)) < int(m.group(4)) else "-") + m.group(4), t)
    t = _fractions(t)
    # sums
    t = re.sub(r"(?<=\d)\s*[×x]\s*(?=\d[\d.,]*\s*=)|(?<=\d)\s+×\s+(?=\d)", " times ", t)
    t = re.sub(r"(?<=\d)\s?[×x]\s?(?=\d)", " by ", t) if not re.search(r"\b0x", t) else t
    t = re.sub(r"(?<=\d)\s*÷\s*(?=\d)", " divided by ", t)
    t = re.sub(r"(?<=\d)\s*\+\s*(?=\d)|(?<=\b[a-z])\s+\+\s*(?=\d)", " plus ", t)
    t = re.sub(r"(?<=\d)\s*[-−]\s*(?=\d[\d.,]*\s*=)|(?<=\d)\s+[-−]\s+(?=\d)|(?<=\d)−(?=\d)", " minus ", t)
    t = re.sub(r"(?<=\d)\s*=\s*(?=[-−]?\d)|(?<=\b[a-z])\s*=\s*(?=[a-z]?\b)(?=\w)|(?<=\d)\s+=\s+(?=[a-z]\b)", " equals ", t)
    # a decimal without its zero (.5), a height (5'10")
    t = re.sub(r"(?<![\w.\\/$£€¥₩₹₺])\.(\d+)\b(?!\.\d)", lambda m: "point " + " ".join(ONES[int(d)] for d in m.group(1)), t)
    t = re.sub(r"\b(\d)['′]\s?(\d{1,2})(?:\"|″|'')", lambda m: "%s %s %s %s" % (m.group(1), "foot" if m.group(1) == "1" else "feet", m.group(2),
                                                                         "inch" if m.group(2) == "1" else "inches"), t)
    return t


def _amounts(t):
    """3.1: $2.5 million is 2.5 million dollars (it was "2 dollars and 50 cents million"), US$5, $20/month"""
    def big(m):
        n, scale = m.group(3), m.group(4)
        many = CURR[m.group(2)][1]
        country = _COUNTRY.get(m.group(1) or "", "")
        return "%s %s %s%s" % (n, _SCALE.get(scale.lower(), scale.lower()), country + " " if country else "", many)
    t = re.sub(r"(?:\b(US|CA|C|AU|A|NZ|HK)\s?(?=\$))?(" + SIGN + r")\s?(\d[\d,]*(?:\.\d+)?)\s?(thousand|million|billion|trillion|bn|mn|tn|[kKmMbBT])\b(?!\.\w)", big, t)
    t = re.sub(r"\b(\d[\d,]*(?:\.\d+)?)\s?(million|billion|trillion|bn|[kKM])\s?(" + SIGN + ")", lambda m: "%s %s %s" % (
        m.group(1), _SCALE.get(m.group(2).lower(), m.group(2)), CURR[m.group(3)][1]), t)
    t = re.sub(r"\b(US|CA|C|AU|A|NZ|HK)\$\s?(\d[\d,]*)(?:\.(\d+))?\b", lambda m: re.sub("dollar", _COUNTRY[m.group(1)] + " dollar", _money("$", m.group(2), m.group(3)), count=1), t)
    t = re.sub(r"(" + SIGN + r")\.(\d+)\b", r"\g<1>0.\2", t)
    # 1.5M views, 20K followers (not a 4K screen)
    return re.sub(r"\b(\d[\d,]*(?:\.\d+)?)([KMB])(?=\+?\s+[a-z]+s\b)", lambda m: m.group(0) if m.group(1) in ("4", "8") and m.group(2) == "K" else
                  m.group(1) + " " + _SCALE[m.group(2).lower()], t)


def prepare(text, day_first=True, homographs=False):
    """day_first: 04/12/2026 is 4 December (Britain, the Arab world); False for the American month first.
    homographs: write the reading of words spelled alike (en_homographs.py), only for a language whose lexicon has the keys."""
    t = text
    # web and e-mail addresses, Windows paths, file names
    t = re.sub(r"(?:(?:https?|ftp|file)://|www\.)[^\s<>\"]+[^\s<>\".,;:!?)]", lambda m: say_address(m.group(0)), t, flags=re.I)
    t = re.sub(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b", lambda m: say_address(m.group(0)), t)
    # 3.1: an address without www (nvidia.com/download): the dot was not said
    t = re.sub(r"(?<![\w@./\\-])(?:[A-Za-z0-9-]+\.)+(?:" + _TLD + r")(?:/[^\s<>\"]*[^\s<>\".,;:!?)]|/)?(?![\w-]|\.\w)", lambda m: say_address(m.group(0)), t)
    t = re.sub(r"\b([A-Za-z]):\\((?:[^\\\s]+\\?)*)", lambda m: m.group(1).upper() + " colon backslash " +
               " backslash ".join(x for x in m.group(2).split("\\") if x), t)
    t = re.sub(r"\b([\w-]+)\.(" + "|".join(sorted(EXT_SAY, key=len, reverse=True)) + r")\b",
               lambda m: m.group(1) + " dot " + _ext(m.group(2)), t, flags=re.I)
    # keyboard shortcuts: Ctrl+Alt+Del, Alt+F4, NVDA+Shift+B
    def keys(m):
        parts = re.split(r"\s*\+\s*", m.group(0))
        return " ".join(KEYS.get(p.lower(), re.sub(r"^F(\d{1,2})$", lambda f: "F " + words(f.group(1)), p)) for p in parts)
    t = re.sub(r"\b(?:[A-Za-z]+\d*\s*\+\s*)+[A-Za-z0-9]+\b", lambda m: keys(m) if any(
        p.lower() in KEYS for p in re.split(r"\s*\+\s*", m.group(0))) else m.group(0), t)
    t = re.sub(r"\bCtrl\b", "Control", t)
    t = _amounts(_maths(t, day_first))
    # abbreviations
    for pat, rep in ABBR:
        t = re.sub(pat, rep, t)
    # money: $12.50, £5, €1,000, 12.50 €
    t = re.sub(r"([$£€¥₩₹₺])\s?(\d[\d,]*)(?:\.(\d+))?\b", lambda m: _money(m.group(1), m.group(2), m.group(3)), t)
    t = re.sub(r"\b(\d[\d,]*)(?:\.(\d{1,2}))?\s?([€$£¥₩₹₺])(?!\s?\d)", lambda m: _money(m.group(3), m.group(1), m.group(2)), t)
    t = re.sub(r"\b(dollars?|pounds?|euros?|cents?|pence|yen|won|rupees?|lira)\s?/\s?(" + "|".join(sorted(_PER, key=len, reverse=True)) + r")\b",
               lambda m: m.group(1) + " per " + _PER[m.group(2)], t)
    # dates: 2026-12-04, 04/12/2026, 12/04/2026 (American)
    def date(d, mo, y):
        d, mo = int(d), int(mo)
        if not (1 <= mo <= 12 and 1 <= d <= 31): return None
        import calendar
        if d > calendar.monthrange(int(y), mo)[1]: return None      # 2.2: 31/02 and 29/02/2025 are not dates
        return f"{MONTHS[mo - 1]} {ordinal(d)}, {year(y)}" if not day_first else f"the {ordinal(d)} of {MONTHS[mo - 1]} {year(y)}"
    t = re.sub(r"(?<![\w/-])(\d{4})([-/])(\d{1,2})\2(\d{1,2})(?![\w/]|-\d)", lambda m: date(m.group(4), m.group(3), m.group(1)) or m.group(0), t)
    def slash(m):
        a, b, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if len(y) == 2: y = "20" + y if int(y) < 50 else "19" + y
        if day_first and b > 12 >= a or (not day_first and a <= 12): d, mo = (b, a)
        else: d, mo = (a, b)
        return date(d, mo, y) or m.group(0)
    t = re.sub(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4}|\d{2})\b", slash, t)
    t = re.sub(r"(?<![\w-])(\d{1,2})-(\d{1,2})-(\d{4})(?![\w-])", slash, t)
    # 2.22: ordinals (1st, 22nd, 103rd) when the ending fits the number; a bilingual voice said "one st"
    def ordnum(m):
        n, suf = int(m.group(1).replace(",", "")), m.group(2).lower()
        want = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return ordinal(n) if suf == want and n < 10 ** 15 else m.group(0)
    t = re.sub(r"(?<![\d,.])\b(\d{1,3}(?:,\d{3})+|\d{1,15})(st|nd|rd|th|ST|ND|RD|TH)\b", ordnum, t)
    # 2.22: clock times (10:45, 3:05 pm, 9:00 a.m.); a bilingual voice read them in pieces
    def clock(m):
        h, mi, ap = int(m.group(1)), int(m.group(2)), m.group(3)
        if mi == 0:
            said = words(h) + (" o'clock" if not ap and h <= 12 else " hundred" if not ap else "")
        else:
            said = words(h) + " " + ("oh " + ONES[mi] if mi < 10 else words(mi))
        # 2.23: the dot of AM. / p.m. that ends the sentence stays a full stop, or the sentence ran into the next
        end = "." if ap and m.group(0).endswith(".") and re.match(r"\s*(?:$|[A-Z\"'(\u2018\u201c])", m.string[m.end():]) else ""
        return said + (" " + ap[0].upper() + " M" if ap else "") + end
    t = re.sub(r"(?<![\d:.])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])(?:\s?([AaPp])\.?\s?[Mm]\.?(?![A-Za-z]))?", clock, t)
    t = re.sub(r"(?<![\d:.,])(\d{1,2})\s?([AaPp])(\.?)[Mm]\b(\.?)", lambda m: words(m.group(1)) + " " + m.group(2).upper() + " M" + (
        "." if m.group(4) and (not m.group(3) or re.match(r"\s*(?:$|[A-Z\"'(])", m.string[m.end():])) else ""), t)      # 5pm, 9 a.m.
    # 2.22: short weekday and month names in dates (Mon, 5 Jan; Fri. Dec 18; Mon-Fri): the dictionary said "mohn" and "deck"
    dot = r"(?:\.(?=,|\s*\d|\s+[a-z]))?"     # an abbreviation's full stop, kept where it ends a sentence
    mon = r"(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)"
    full = dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), MONTHS)); full["Sept"] = "September"
    t = re.sub(r"\b" + mon + r"\.?(?=\s+\d)", lambda m: full[m.group(1)], t)
    t = re.sub(r"\b(jan|feb|apr|jun|jul|aug|sept?|oct|nov|dec)\.?(?=\s+\d)|(?<=\d )(jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\.?(?=\s+\d{4}\b)",
               lambda m: full[m.group(0).strip(".").capitalize()], t, flags=re.I)
    t = re.sub(r"(?<=\d)(\s+)" + mon + r"\b" + dot, lambda m: m.group(1) + full[m.group(2)], t)
    days = {"Mon": "Monday", "Tue": "Tuesday", "Tues": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday", "Thur": "Thursday",
            "Thurs": "Thursday", "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}
    day = r"(Mon|Tues?|Wed|Thu(?:rs?)?|Fri|Sat|Sun)"
    t = re.sub(r"\b" + day + r"\.?(?=,?\s*(?:\d|(?:" + "|".join(MONTHS) + r")\b))", lambda m: days[m.group(1)], t)
    t = re.sub(r"\b" + day + r"\.?(\s*(?:-|\u2013|to|through)\s*)" + day + r"\b" + dot,
               lambda m: days[m.group(1)] + (" to " if m.group(2).strip() in ("-", "\u2013") else m.group(2)) + days[m.group(3)], t)
    t = re.sub(r"\b(Tues?|Thu(?:rs?)?|Fri)\b" + dot, lambda m: days[m.group(1)], t)
    for _ in range(2):      # Mon, Wed and Sat in a list of days
        t = re.sub(r"(day(?:,| and| or|, and|, or)\s+)(Mon|Wed|Sat|Sun)\b" + dot, lambda m: m.group(1) + days[m.group(2)], t)
    # 3.1: the day of a month is an ordinal (July 4: July fourth; 4 July: the fourth of July)
    months = "|".join(MONTHS)
    low = re.compile(r"\b(" + months.replace("|March", "").replace("|May", "") + r")\b(?=\s+\d)|(?<=\d)(\s+)(" + months + r")\b(?=,?\s+\d{4}\b|\W*$)", re.I)
    t = low.sub(lambda m: (m.group(1) or "").capitalize() or m.group(2) + m.group(3).capitalize(), t)
    t = re.sub(r"\b(the\s+)?(?<![\d:.,/-])(\d{1,2}|" + "|".join(ordinal(d) for d in range(31, 0, -1)) + r")\s+(" + months + r")\b",
               lambda m: ("the " if not m.group(1) else m.group(1)) + (ordinal(m.group(2)) if m.group(2).isdigit() else m.group(2)) + " of " + m.group(3)
               if not m.group(2).isdigit() or 1 <= int(m.group(2)) <= 31 else m.group(0), t)
    t = re.sub(r"\b(" + months + r")\s+(\d{1,2})\b(?![:.,/-]?\d|\s*(?:%|percent))", lambda m: m.group(1) + " " + ordinal(m.group(2))
               if 1 <= int(m.group(2)) <= 31 else m.group(0), t)
    # a year after a month (December 2026, December 16, 2026, 16 December 2026) is said as a year
    t = re.sub(r"\b(" + "|".join(MONTHS) + r")(\s+(?:\d{1,2}(?:st|nd|rd|th)?|[a-z]+(?:-[a-z]+)?(?:st|nd|rd|th)),?|,)?\s+(1[1-9]\d\d|20\d\d)\b(?![\d:.,]\d)",
               lambda m: m.group(1) + (m.group(2) or "") + " " + year(m.group(3)), t)
    # decades and years
    t = re.sub(r"\b(1[1-9]\d0|20[0-9]0)s\b", lambda m: decade(m.group(1)), t)
    t = re.sub(r"(?:'|\b)([2-9]0)s\b", lambda m: decade(m.group(1)), t)
    t = re.sub(r"\b(in|since|by|until|till|from|to|of|year|before|after|around|circa|during|early|late|mid|born|class|copyright|summer|winter|spring|autumn|fall)\s+(1[1-9]\d\d|20[1-9]\d)\b(?!\s*(?:%|percent|[a-z]))",
               lambda m: m.group(1) + " " + year(m.group(2)), t, flags=re.I)
    t = re.sub(r"(?<=\()(1[1-9]\d\d|20\d\d)(?=\))|(?<=© )(1[1-9]\d\d|20\d\d)\b", lambda m: year(m.group(0)), t)
    t = re.sub(r"\b(1[1-9]\d\d|20\d\d)\s*(BC|BCE|AD|CE)\b", lambda m: year(m.group(1)) + " " + _spell(m.group(2)), t)
    # Roman numerals: World War II, Chapter IV, Henry VIII, Louis XIV
    t = re.sub(r"\b(" + COUNTED + r")\s+([IVXLC]{1,6})\b", lambda m: m.group(1) + " " + words(roman(m.group(2))), t)
    t = re.sub(r"\b(" + REGNAL + r")\s+([IVXLC]{1,6})\b", lambda m: m.group(1) + " the " + ordinal(roman(m.group(2))), t)
    # numbers: percentages, decimals, IP-style dotted numbers
    t = re.sub(r"(\d)\s?%", r"\1 percent", t)
    # 2.2: also right after a letter (v1.12.20 is a version, not 1.12 point 2 0)
    t = re.sub(r"(?<![\d.])(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?\b", lambda m: " dot ".join(g for g in m.groups() if g), t)
    t = re.sub(r"\b(\d+)\.(\d+)\b", lambda m: m.group(1) + " point " + " ".join(m.group(2)), t)
    # units after a number
    def unit(m):
        if m.group(2) == "G": return m.group(0)                 # 5G is a network
        n, u = m.group(1), UNITS[m.group(2).lower()]
        if n.replace(",", "") == "1" and not re.search(r"(?:point(?: \d)*|and) $", m.string[:m.start()]): u = UNITS_ONE.get(u, u)
        return n + " " + u
    t = re.sub(r"\b(\d[\d,]*|\d[\d,]*\s(?:thousand|million|billion|trillion)|a half|quarters?|thirds?)\s?(km/h|°[CF]|" + "|".join(sorted((k for k in UNITS if not k.startswith(("°c", "°f", "km/"))), key=len, reverse=True)) + r")(?![\w/])",
               unit, t, flags=re.I)
    t = re.sub(r"(?<=\d) degrees ([CF])\b", lambda m: " degrees " + {"C": "Celsius", "F": "Fahrenheit"}[m.group(1)], t)      # NVDA names the ° itself
    # symbols between words
    t = re.sub(r"(?<=\w)\s*&\s*(?=\w)", " and ", t)
    t = re.sub(r"(?<![\w.])@(?=\w)", "at ", t)
    t = re.sub(r"(?<![\w&])#(?=[A-Za-z])", "hashtag ", t)
    if homographs:
        # 3.1: a letter A is not the article: nine thirty A M, N V D A, vitamin A ("ay" is its name in the American dictionary;
        # the British language already tells them apart)
        t = re.sub(r"(?<![\w'])(?<!^)A(?= [B-Z]\b(?!'))|(?<=\b[A-Z] )A\b(?!')|(?<=[a-z\d] )A(?=\s*(?:$|[,;:!?)/]|\.(?!\w))|\s+[a-z\d])", "ay", t)
        try:
            from . import en_homographs
        except ImportError:
            import en_homographs
        t = en_homographs.disambiguate(t)
    # identifiers: snake_case and camelCase are read as separate words
    t = re.sub(r"(?<=[A-Za-z])_(?=[A-Za-z])", " ", t)
    t = re.sub(r"\b([a-z]+)((?:[A-Z][a-z]+){1,})\b", lambda m: m.group(1) + re.sub(r"([A-Z])", r" \1", m.group(2)) if len(m.group(1)) > 2 else m.group(0), t)
    return t


if __name__ == "__main__":
    import sys
    for line in sys.stdin:
        print(prepare(line.rstrip("\n")))
