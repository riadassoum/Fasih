"""3.1: which voice says NVDA's punctuation and symbol names (the «Punctuation and symbol names read by» setting).

NVDA puts a symbol's name into the text before the synthesizer gets it, always in its own language: "google.com" reaches
an Arabic NVDA's synthesizer as "google نقطة com". Fasih gives Arabic words to the main voice and Latin ones to the
secondary voice, so the voice follows the language of the name: to have another voice say it, the name is taken from NVDA's
own list for that voice's language. On Automatic the name is in the language of the text around the symbol.
Only a name NVDA itself put there is changed, never the same word written in the text (the "at" of "at home")."""
import re
import unicodedata

from logHandler import log

_state = {"locale": None, "module": None, "old_repl": None, "old_symbol": None}


def _by_user(processor, identifier):
    mine = getattr(getattr(processor, "userSymbols", None), "symbols", {}).get(identifier)
    return bool(getattr(mine, "replacement", None))


def _names(module, locale):
    try:
        return module._localeSpeechSymbolProcessors.fetchLocaleData(locale)
    except LookupError:
        return None


_SCRIPT = {"ar", "fa", "ur", "ps", "sd", "ug", "ckb"}         # 3.2: languages whose names of symbols are in Arabic letters


def _is_arabic(text):
    return bool(text) and any("\u0600" <= c <= "\u06ff" and c.isalpha() for c in text)


_LATIN_MARK = str.maketrans("،؛؟٪", ",;?%")


def _fasih_name(identifier):
    """Fasih's own Arabic name of a symbol NVDA's Arabic list has none for (@), without its case ending"""
    from .pbt import pbt_textnorm
    name = pbt_textnorm.get_single_char_name(identifier) if len(identifier) == 1 else identifier
    return re.sub("[\u064b-\u0650]$", "", name) if name != identifier and _is_arabic(name) else None


def translated(module, identifier, name, locale):
    """The name of a symbol in another language's list; the name it has when that list has none of its own."""
    if not name or not any(c.isalpha() for c in name) or "\\" in name:
        return name
    # an Arabic letter, haraka or sign keeps its name: only the Arabic voice knows it
    if len(identifier) == 1 and (identifier.isalnum() or "\u0600" <= identifier <= "\u06ff" and unicodedata.category(identifier) != "Po"):
        return name
    proc = _names(module, locale)
    symbols = proc.computedSymbols if proc is not None else {}
    # «،» is just a comma to another language ("arabic comma" in NVDA's English list)
    keys = [identifier] if locale in _SCRIPT else [identifier.translate(_LATIN_MARK), identifier]
    for key in keys:
        new = getattr(symbols.get(key), "replacement", None)
        if new and "\\" not in new and _is_arabic(new) == (locale in _SCRIPT):
            return new                                  # NVDA falls back to English where a language has no name
    return (_fasih_name(identifier) if locale == "ar" and not _is_arabic(name) else None) or name


_ARABIC, _LATIN = "[\u0621-\u064a\u0671-\u06d3]", "[A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f]"
_LETTER = re.compile("(%s)|(%s)" % (_ARABIC, _LATIN))
_SPACE = re.compile(r"\s")


def _scripts(text):
    return {m.lastindex for m in _LETTER.finditer(text)}


def surrounding(text, start, end, reach=200):
    """"ar" or "latin": the script of the text around the symbol at text[start:end]; None when it is not clear."""
    left, right = text[max(0, start - reach):start], text[end:end + reach]
    named = {1: "ar", 2: "latin"}
    # inside one word (google.com, a.com/12/3): the word's own script
    a, b = _SPACE.split(left)[-1], _SPACE.split(right)[0]
    if any(c.isalnum() for c in a) and any(c.isalnum() for c in b):
        word = _scripts(a + b)
        if len(word) == 1:
            return named[word.pop()]
    before = next((m.lastindex for m in (_LETTER.match(c) for c in reversed(left)) if m), None)
    after = _LETTER.search(right)
    after = after.lastindex if after else None
    if before and after:
        return named[before] if before == after else None
    # at one end of the text: its script when it has only one
    only = _scripts(left + right)
    return named[only.pop()] if len(only) == 1 else None


def install(locale_of):
    """locale_of() gives the language the names are wanted in; None to leave them alone; or, on Automatic, a pair: the
    languages of names in Arabic and in Latin text (None in either leaves those alone)."""
    _state["locale"] = locale_of
    if _state["module"] is not None:
        return True
    try:
        import characterProcessing as cp
        cls = cp.SpeechSymbolProcessor
        old_repl, old_symbol = cls._regexpRepl, cp.processSpeechSymbol
    except Exception:
        log.debugWarning("Fasih: NVDA's symbol names cannot be given to another voice", exc_info=True)
        return False

    def wanted():
        f = _state["locale"]
        try:
            return f() if f is not None else None
        except Exception:
            return None

    def _regexpRepl(self, m):
        out = old_repl(self, m)
        try:
            locale = wanted()
            group = m.lastgroup
            if locale and out.strip() and group != "rstripSpace":
                text = m.group()
                if group == "repeated":
                    sym, key = self.computedSymbols[text[0]], text[0]
                elif group == "simple":
                    sym, key = self.computedSymbols[text], text
                else:
                    sym = self._computedComplexSymbolsList[int(group[1:])]
                    key = sym.identifier
                name = sym.replacement
                if isinstance(locale, tuple):
                    where = surrounding(m.string, m.start(), m.end())
                    locale = locale[0] if where == "ar" else locale[1] if where == "latin" else None
                    # a name already in that script stays (but for the English ones that fill the gaps of NVDA's Arabic
                    # list, such as @), and so does one the user wrote in NVDA's own dialog
                    fits = _is_arabic(name) == (where == "ar") and not (
                        where == "latin" and str(getattr(self, "locale", "")).split("_")[0] in _SCRIPT)
                    if not locale or fits or _by_user(self, key):
                        return out
                if name and name in out:
                    new = translated(cp, key, name, locale)
                    if new != name:
                        out = out.replace(name, new, 1)
        except Exception:
            log.debugWarning("Fasih: a symbol's name was left as NVDA gave it", exc_info=True)
        return out

    def processSpeechSymbol(locale, symbol):
        name = old_symbol(locale, symbol)
        try:
            want = wanted()
            if want and not isinstance(want, tuple) and name != symbol:       # a symbol by itself has nothing around it
                return translated(cp, symbol, name, want)
        except Exception:
            log.debugWarning("Fasih: a symbol's name was left as NVDA gave it", exc_info=True)
        return name

    cls._regexpRepl, cp.processSpeechSymbol = _regexpRepl, processSpeechSymbol
    _state.update(module=cp, old_repl=old_repl, old_symbol=old_symbol, repl=_regexpRepl, symbol=processSpeechSymbol)
    return True


def remove():
    """Put NVDA's functions back (when nobody else has wrapped them since; otherwise ours stay and do nothing)."""
    _state["locale"] = None
    cp = _state["module"]
    if cp is None:
        return
    cls = cp.SpeechSymbolProcessor
    if cls._regexpRepl is _state["repl"] and cp.processSpeechSymbol is _state["symbol"]:
        cls._regexpRepl, cp.processSpeechSymbol = _state["old_repl"], _state["old_symbol"]
        _state["module"] = None
