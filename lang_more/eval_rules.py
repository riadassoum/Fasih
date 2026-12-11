"""eval_rules.py GENDIR WORDS.tsv [--lex]: run the letter-to-sound rules (or the whole g2p with --lex) on words with known
pronunciations and report word accuracy (stress marks aside) and phone error rate, with a few wrong words."""
import os, subprocess, sys, collections
gen, words = sys.argv[1], sys.argv[2]
whole = "--lex" in sys.argv
fst = os.path.join(gen, "eval_whole.fst" if whole else "eval_rules.fst")
src = open(os.path.join(gen, "g2p.foma"), encoding="utf-8").read()
if not os.path.exists(fst) or os.path.getmtime(fst) < os.path.getmtime(os.path.join(gen, "g2p.foma")):
    body = src.replace("regex G2P ;", "regex [%s] .o. [? 0:%%|]* ;" % ("G2P" if whole else "Rules"))
    if not whole:
        body = body.replace("read att lex.att\ndefine Lex ;\n", "").replace("define G2P Lex .P. Rules ;\n", "")
    open(os.path.join(gen, "eval.foma"), "w", encoding="utf-8").write(body)
    subprocess.run(["foma", "-e", "source eval.foma", "-e", "save stack " + os.path.basename(fst), "-s"], cwd=gen,
                   check=True, stdout=subprocess.DEVNULL)
items = [l.rstrip("\n").split("\t") for l in open(words, encoding="utf-8") if "\t" in l]
inp = "\n".join(w for w, _ in items) + "\n"
res = subprocess.run(["flookup", "-i", "-x", fst], input=inp, capture_output=True, text=True).stdout
out = collections.defaultdict(list)
cur = 0
lines = res.split("\n")
# flookup -x prints one output line per result and a blank line after each input
block, blocks = [], []
for l in lines:
    if l == "":
        blocks.append(block); block = []
    else:
        block.append(l)
def ed(a, b):
    d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        p, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (a[i - 1] != b[j - 1]))
    return d[len(b)]
ok = errs = tot = 0
bad = []
for (w, gold), blk in zip(items, blocks):
    g = [x.upper() for x in gold.split() if x != "1"]
    got = blk[0] if blk else "?"
    h = [x for x in got.split("|") if x and x not in ("1", "?", "+?")]
    ok += (h == g); errs += ed(h, g); tot += len(g)
    if h != g and len(bad) < 25:
        bad.append("%s: got %s | want %s" % (w, " ".join(h), " ".join(g)))
print("%s: %d words, word accuracy %.1f%%, phone error rate %.1f%%" % ("lexicon+rules" if whole else "rules alone", len(items), 100.0 * ok / len(items), 100.0 * errs / max(1, tot)))
print("\n".join(bad))
