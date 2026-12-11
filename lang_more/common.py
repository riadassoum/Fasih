"""Shared generator for Fasih's data-only RHVoice languages added in 2.2: German, Norwegian (Bokmål) and Turkish.

Each language module (de.py, nb.py, tr.py) describes its phones, its pronunciation lexicon, its letter-to-sound rules,
how it says numbers, letters, keys and punctuation; this module writes the foma sources, phonemes.xml and graph.txt the
same way lang_fr/gen_fr.py does for French. A lexicon word's pronunciation carries "1" before the vowel of its stressed
syllable; syl.foma turns that into RHVoice's stress mark (or applies the language's default stress when a word has
none). Author: Riad Assoum project (written with Claude). License: LGPL-2.1+ like RHVoice; each lexicon keeps its own
license (see the language's README).
"""
import os

STRESS = "1"          # in a pronunciation: the next vowel carries the word's stress


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def fq(words):
    """a phrase as a foma output: its words in sequence"""
    return "[" + " ".join(q(x) for x in words.split()) + "]" if words else "0"


def fsym(c):
    return q(c) if c.isalnum() or ord(c) > 127 else "%" + c


class Language(object):
    name = code2 = code3 = ""
    ms_id = 0
    lower = upper = ""            # letters, in pairs
    vowel_letters = ""
    vowels = {}                   # phone -> dict of phoneme features (vheight, vfront, vrnd, vlng, ...)
    cons = {}                     # phone -> dict (cplace, ctype, cvox)
    default_stress = "first"      # or "last": the syllable stressed when a word has no "1"
    compound_links = None         # letters allowed between compound parts (German s, es, n, en); None: no splitting
    compound_link_phones = {}     # their pronunciation
    compound_min = 4              # shortest word used as a compound part
    compound_prefixes = {}        # prefixes before a word of the lexicon (German ge-, ver-; "1" marks a stressed one)
    compound_suffixes = {}        # endings after one
    onsets = []                   # consonant clusters (as phone lists) allowed at the start of a syllable
    func = {}                     # gpos tag -> function words
    letters = {}                  # letter -> its name (spelling)
    digits = []                   # 0..9
    punct = {}
    keys = {}
    msg_character = msg_capital = ""
    phrasing_before = ["(", "-", "–", "—"]
    phrasing_after = [",", ":", ";", ")", ".", "?", "!", "-", "–", "—"]

    # ---------------------------------------------------------------- to be given by the language
    def lexicon(self):
        """word -> list of phones, with STRESS before a stressed vowel"""
        raise NotImplementedError

    def rules(self):
        """letter-to-sound rules: (graphemes, phones, left context, right context), as in gen_fr.py; applied
        longest spelling first, every rule seeing the original spelling; "#" = word boundary"""
        raise NotImplementedError

    def number(self, n):
        """0 <= n < 10**12 in words"""
        raise NotImplementedError

    # ---------------------------------------------------------------- writers
    def write_all(self, out, lex):
        os.makedirs(out, exist_ok=True)
        self.out = out
        # phone names are upper case, so none is spelt like a run of (lower-case, downcased) letters
        up = lambda ph: ph if ph == STRESS else ph.upper()
        self.vowels = {k.upper(): v for k, v in self.vowels.items()}
        self.cons = {k.upper(): v for k, v in self.cons.items()}
        self.onsets = [[x.upper() for x in o] for o in self.onsets]
        lex = {w: [up(x) for x in p] for w, p in lex.items()}
        rules = self.rules()
        self.rules = lambda: [(g, " ".join(up(x) for x in p.split()), L, Rc) for g, p, L, Rc in rules]
        self.write_lexicon(lex)
        self.write_alphabet()
        self.write_g2p()
        if self.compound_links is not None:
            self.write_compounds()
        self.write_syl()
        self.write_tok()
        self.write_gpos()
        self.write_numbers()
        self.write_spell()
        self.write_phonemes()
        self.write_labelling(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lang", "Arabic", "labelling.xml"))

    def w(self, name, text):
        with open(os.path.join(self.out, name), "w", encoding="utf-8") as f:
            f.write(text)

    @property
    def phones(self):
        return list(self.vowels) + list(self.cons)

    def write_lexicon(self, lex, name="lexicon.att"):
        """the lexicon as letter:phone pairs aligned from the end of the word (the shorter side padded with nothing at
        its start), in a trie; foma then minimises it, so words that end alike (-ungen, -lichkeit) share their states"""
        states, arcs, finals, trie = 1, [], [], {}
        for word in sorted(lex):
            ph = lex[word]
            n = max(len(word), len(ph))
            a = ["@0@"] * (n - len(word)) + list(word)
            b = ["@0@"] * (n - len(ph)) + list(ph)
            node, s = trie, 0
            for pair in zip(a, b):
                if pair not in node:
                    node[pair] = [states, {}]; arcs.append((s, states) + pair); states += 1
                s, node = node[pair][0], node[pair][1]
            finals.append(s)
        with open(os.path.join(self.out, name), "w", encoding="utf-8") as f:
            for x in arcs:
                f.write("%d\t%d\t%s\t%s\n" % x)
            for s in sorted(set(finals)):
                f.write("%d\n" % s)

    def write_compounds(self):
        """compound.txt: the engine (Fasih's compounds patch) cuts a word missing from the lexicon into lexicon words of
        compound_min letters or more, longest first, with these linking elements between them, before the rules"""
        lines = ["min %d" % self.compound_min]
        for kind, d in (("prefix", self.compound_prefixes), ("suffix", self.compound_suffixes)):
            for k, v in d.items():
                lines.append("%s %s %s" % (kind, k, " ".join(x if x == STRESS else x.upper() for x in v.split())))
        for k in self.compound_links:
            lines.append("link %s %s" % (k, " ".join(x.upper() for x in self.compound_link_phones[k].split())))
        self.w("compound.txt", "\n".join(lines) + "\n")

    def write_alphabet(self):
        self.w("alphabet.foma", "define Letter [" + " | ".join(q(c) for c in self.lower) + "] ;\n"
               "define Upper [" + " | ".join(q(c) for c in self.upper) + "] ;\n"
               "define Grapheme Letter | Upper ;\n"
               "define V [" + " | ".join(q(c) for c in self.vowel_letters) + "] ;\n"
               "define C [Letter - V] ;\n"
               "define Apos %' | %’ ;\n")

    def write_g2p(self):
        R = self.rules()

        def grs(g):
            return "{" + g + "}" if len(g) > 1 else q(g)

        def phs(p):
            return "[" + " ".join(q("#" + x) for x in p.split()) + "]" if p else "0"

        def ctx(s):
            return s.replace("V", " VX ").replace("C", " CX ")

        order = sorted(range(len(R)), key=lambda i: (-len(R[i][0]), 0 if (R[i][2] or R[i][3]) else 1, i))
        parts = []
        for i in order:
            g, p, L, Rc = R[i]
            rule = "[%s @-> %s" % (grs(g), phs(p))
            if L or Rc:
                rule += " || %s _ %s" % (ctx(L) if L else "", ctx(Rc) if Rc else "")
            parts.append(rule + "]")
        vph = [x for x in self.vowels]
        cph = [x for x in self.cons]
        self.w("g2p.foma", """source alphabet.foma
define VPh [%s] ;
define CPh [%s] ;
define VX V | VPh ;
define CX C | CPh ;
define LTS %s ;
define Ren [%s] ;
define Clean [[Letter | %%'] -> 0] .o. Ren* ;
define Rules LTS .o. Clean ;
regex Rules ;
""" % (" | ".join(q("#" + x) for x in vph), " | ".join(q("#" + x) for x in cph), " .o.\n  ".join(parts),
       " | ".join("%s:%s" % (q("#" + x), q(x)) for x in self.phones + [STRESS])))

    tones = [STRESS]              # the marks a lexicon writes before a stressed vowel (Norwegian: "1" and "2", its accents)

    def write_syl(self):
        """syllables, maximal onsets. A mark ("1", or a Norwegian accent "2") before a vowel stays where it is (the engine
        takes it out and records it as the syllable's tone) and the syllable that holds it is stressed; a word without a
        mark gets the language's default stress."""
        QV = " | ".join(q(v) for v in self.vowels)
        QC = " | ".join(q(c) for c in self.cons)
        QT = " | ".join(q(t) for t in self.tones)
        on = " | ".join("[" + " ".join(q(p) for p in o) + "]" for o in self.onsets) or "C"
        unstressable = [v for v, f in self.vowels.items() if f.get("unstr")]
        US = " | ".join(q(v) for v in unstressable) or "\"__none__\""
        if self.default_stress == "first":
            default = ("define Default [..] -> \"_stress\" || .#. [C* [%s] C* \".\"]* C* [V - [%s]] C* _ [\".\" | .#.] ;\n"
                       "define Default2 [~$\"_stress\" .o. [..] -> \"_stress\" || .#. C* V C* _ [\".\" | .#.]] | $\"_stress\" ;\n" % (US, US))
        else:
            default = "define Default [..] -> \"_stress\" || _ .#. ;\ndefine Default2 ?* ;\n"
        self.w("syl.foma", """define V [%s] ;
define C [%s] ;
define T [%s] ;
define Onset C | %s ;
define MarkSyl [T^<2 V C*] @> ... "." || _ Onset T^<2 V ;
define Mark [..] -> "_stress" || T V C* _ ["." | .#.] ;
%s
define WithMark [$T .o. Mark] ;
define WithoutMark [~$T .o. Default .o. Default2] ;
regex [[C | [T^<2 V]]+ .o. MarkSyl .o. [WithMark | WithoutMark]] ;
""" % (QV, QC, QT, on, default))

    def write_tok(self):
        self.w("tok.foma", """source alphabet.foma
define NZDigit 1|2|3|4|5|6|7|8|9 ;
define Digit %0|NZDigit ;
define Number %0 | [NZDigit Digit*] ;
define L Grapheme ;
define Word L+ [Apos L+]* ;
define Stage1 Number @-> ... num || _ ,,
Word @-> ... word || _ .#. | \\L ,,
\\[L | Digit] @-> ... sym || _ ;
define Stage2 num -> dig || Digit^13 _ ;
regex Stage1 .o. Stage2 ;
""")
        self.w("downcase.foma", "source alphabet.foma\ndefine Map [" + " | ".join("%s:%s" % (q(u), q(l)) for u, l in zip(self.upper, self.lower) if u != l) +
               " | %’:%'] ;\nregex [Map | Letter | %']* ;\n")

    def write_gpos(self):
        lines, seen = [], set()
        for tag, words in self.func.items():
            fs = [x for x in words.split() if x not in seen]; seen.update(fs)
            if fs:
                lines.append("define %s [" % tag.capitalize() + " | ".join("{" + x + "}" if len(x) > 1 else q(x) for x in fs) + "] ;")
        tags = [t for t in self.func if any(True for _ in self.func[t].split())]
        self.w("gpos.foma", "\n".join(lines) + "\ndefine FunctionWord " + " | ".join(t.capitalize() for t in tags) + " ;\n"
               "regex [ " + " | ".join("%s:%s" % (t.capitalize(), t) for t in tags) + " | [? - FunctionWord]:content ]* ;\n")

    def number_tail(self, n):
        """a lower group (1..999) said after a higher one; Norwegian adds "og" before a group under 100"""
        return self.number(n)

    def write_numbers(self):
        """numbers up to 999 999 999 999: the first group (1..999, no leading zero) with its multiplier word as the
        language's number() says it, then each lower group of three digits (000 says nothing)"""
        def key(n, width=0):
            t = ("%0" + str(width) + "d") % n if width else str(n)
            return "{" + t + "}" if len(t) > 1 else "%" + t
        N3 = " |\n".join("%s:%s" % (key(n), fq(self.number(n))) for n in range(1000))
        def head(mult):
            return " |\n".join("%s:%s" % (key(n), fq(self.number(n * mult))) for n in range(1, 1000))
        def mid(mult):
            return "{000}:0 | " + " |\n".join("%s:%s" % (key(n, 3), fq(self.number(n * mult))) for n in range(1, 1000))
        Z3 = "{000}:0 | " + " |\n".join("%s:%s" % (key(n, 3), fq(self.number_tail(n))) for n in range(1, 1000))
        self.w("numbers.foma", "define N3 %s ;\ndefine Z3 %s ;\n" % (N3, Z3) +
               "define H1 %s ;\ndefine H2 %s ;\ndefine H3 %s ;\n" % (head(1000), head(10 ** 6), head(10 ** 9)) +
               "define M1 %s ;\ndefine M2 %s ;\n" % (mid(1000), mid(10 ** 6)) +
               "regex N3 | [H1 Z3] | [H2 M1 Z3] | [H3 M2 M1 Z3] ;\n")

    def write_spell(self):
        L = self.letters
        self.w("spell.foma", "define Letter " + " |\n".join("%s:%s" % (q(k), fq(v)) for k, v in L.items()) + " ;\n"
               "define Digit " + " | ".join("%%%s:%s" % (d, fq(n)) for d, n in zip("0123456789", self.digits)) + " ;\n"
               'define Whitespace tab:%s | sp:%s ;\n' % (fq(self.punct.get("\t", "tab")), fq(self.punct.get(" ", "space"))) +
               "define Punctuation " + " |\n".join("%s:%s" % (fsym(k), fq(v)) for k, v in self.punct.items() if k not in ("\t", " ")) + " ;\n"
               "regex Letter | Digit | Whitespace | Punctuation ;\n")
        self.w("key.foma", "define D " + " | ".join("%%%s:%s" % (d, fq(n)) for d, n in zip("0123456789", self.digits)) + " ;\n"
               "define K " + " | ".join("{%s}:%s" % (k, fq(v)) for k, v in self.keys.items()) + " ;\nregex D | K ;\n")
        self.w("msg.foma", 'regex character:%s %%d | capital:%s %%c ;\n' % (fq(self.msg_character), fq(self.msg_capital)))
        names = [k for k, v in L.items() if " " not in v and "'" not in v]
        # a letter name read as a word: from the lexicon when it is there, otherwise by the rules
        self.w("lseq.foma", "source g2p.foma\ndefine Names [" + " | ".join("[%s:{%s}]" % (q(k), L[k]) for k in names) +
               "] ;\nread att lexicon.att\ndefine Lex ;\ndefine LexN [Names].l .o. Lex ;\n"
               "regex [Names .o. [LexN .P. Rules]]+ ;\n")
        aft = " ".join(q(x) for x in self.phrasing_after)
        bef = " ".join(q(x) for x in self.phrasing_before)
        self.w("phrasing.tree", """((R:Word.n.name is 0)
 ((B))
 ((R:Token.n.name is 0)
  ((R:TokStructure.parent.parent.daughtern.name in (%s))
   ((B))
   ((R:TokStructure.parent.parent.n.daughter1.name in (%s))
    ((B))
    ((NB))))
  ((NB))))
""" % (aft, bef))

    def write_labelling(self, template):
        """Arabic's label layout; a language with accents (Norwegian) puts each syllable's accent (the engine's lex_tone)
        in the spare fields next to its stress, for this, the previous and the next syllable"""
        x = open(template, encoding="utf-8").read()
        if len(self.tones) > 1:
            for key, feat in (("prev_syl_stress", "prev_syl_lex_tone"), ("syl_stress", "syl_lex_tone"),
                              ("next_syl_stress", "next_syl_lex_tone")):
                a = '<feature name="%s"/>' % key
                i = x.index(a) + len(a)
                j = x.index('<feature name="none"/>', i)
                x = x[:j] + '<feature name="%s"/>' % feat + x[j + len('<feature name="none"/>'):]
        self.w("labelling.xml", x)

    def write_phonemes(self):
        x = ['<?xml version="1.0" encoding="utf-8"?>', "<phonemes>"]
        for v, f in self.vowels.items():
            attrs = " ".join('%s="%s"' % (k, val) for k, val in f.items() if k != "unstr")
            x.append('<phoneme name="%s" vc="+" cons="-" %s/>' % (v, attrs))
        for c, f in self.cons.items():
            attrs = " ".join('%s="%s"' % (k, val) for k, val in f.items())
            x.append('<phoneme name="%s" vc="-" cons="+" emph="-" %s/>' % (c, attrs))
        x.append('<phoneme name="pau" vc="-" cons="-"/>')
        for t in self.tones:
            x.append('<phoneme name="%s" vc="-" cons="-"/>' % t)
        x.append("</phonemes>")
        self.w("phonemes.xml", "\n".join(x) + "\n")
        self.w("phones.txt", " ".join(self.phones) + "\n")
        with open(os.path.join(self.out, "graph.txt"), "w", encoding="utf-8") as f:
            for ch in self.lower + self.upper:
                f.write("%s %s\n" % (ch, "v" if ch.lower() in self.vowel_letters else "c"))
