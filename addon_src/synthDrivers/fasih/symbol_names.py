"""3.1: which voice says NVDA's punctuation and symbol names (the «Punctuation and symbol names read by» setting).

NVDA puts a symbol's name into the text before the synthesizer gets it ("a, b" -> "a comma b"), in the language of the
text around it, and Fasih gives Arabic words to the main voice and Latin ones to the secondary voice. So the voice follows
the language of the name: to have another voice say it, the name is taken from NVDA's own list for that voice's language.
Only a name NVDA itself put there is changed, never the same word written in the text (the "at" of "at home").

Nothing in NVDA is touched while the setting is Automatic."""
import re
import unicodedata

from logHandler import log

_state = {"locale": None, "module": None, "old_repl": None, "old_symbol": None}


def _names(module, locale):
    try:
        return module._localeSpeechSymbolProcessors.fetchLocaleData(locale)
    except LookupError:
        return None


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
    keys = [identifier] if locale == "ar" else [identifier.translate(_LATIN_MARK), identifier]
    for key in keys:
        new = getattr(symbols.get(key), "replacement", None)
        if new and "\\" not in new and _is_arabic(new) == (locale == "ar"):
            return new                                  # NVDA falls back to English where a language has no name
    return (_fasih_name(identifier) if locale == "ar" and not _is_arabic(name) else None) or name


def install(locale_of):
    """locale_of() gives the language the names are wanted in, or None to leave them alone."""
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
            if want and name != symbol:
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
