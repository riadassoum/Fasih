"""gen.py LANG SOURCES OUT [HELDOUT]: write the foma sources of a language (de, nb, tr) into OUT.
SOURCES: the folder of downloaded lexicon sources. HELDOUT: a file to write a random 2% of the lexicon to (left out of
the lexicon, to measure the letter-to-sound rules on words they have not seen)."""
import importlib, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
code, src, out = sys.argv[1:4]
held = sys.argv[4] if len(sys.argv) > 4 else None
mod = importlib.import_module(code)
L = [v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == code][0]()
lex = L.lexicon(src)
lexfile = os.environ.get("LEXONLY")      # a pruned word list: only these words stay in the lexicon
if lexfile:
    keep = set(w.strip() for w in open(lexfile, encoding="utf-8"))
    lex = {w: p for w, p in lex.items() if w in keep}
if held:
    random.seed(11)
    words = sorted(lex)
    ho = set(random.sample(words, max(1, len(words) // 50)))
    with open(held, "w", encoding="utf-8") as f:
        for w in sorted(ho):
            f.write(w + "\t" + " ".join(lex[w]) + "\n")
    lex = {w: p for w, p in lex.items() if w not in ho}
print(L.name, "lexicon", len(lex), "words", file=sys.stderr)
L.write_all(out, lex)
with open(os.path.join(out, "lang.txt"), "w") as f:
    f.write("%s %s %s %d\n" % (L.name, L.code2, L.code3, L.ms_id))
