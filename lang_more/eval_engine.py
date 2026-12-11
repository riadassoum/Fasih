"""eval_engine.py LANGDIR HELDOUT.tsv [N]: read N held-out words (left out of the lexicon when the language was built)
through the real engine (RHVoice-make-hts-labels) and compare with their lexicon pronunciation: word accuracy and phone
error rate, marks aside. Shows a few misread words."""
import os, re, subprocess, sys, tempfile, shutil, glob, random
lang, held = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
items = [l.rstrip("\n").split("\t") for l in open(held, encoding="utf-8") if "\t" in l]
random.seed(5); random.shuffle(items); items = items[:N]
code = [l.split("=")[1].strip() for l in open(os.path.join(lang, "locale.info")) if l.startswith("language2")][0]
tones = set("123456789")
T = tempfile.mkdtemp()
os.makedirs(os.path.join(T, "data", "languages")); os.makedirs(os.path.join(T, "cfg")); os.makedirs(os.path.join(T, "o"))
shutil.copytree(lang, os.path.join(T, "data", "languages", os.path.basename(lang)))
with open(os.path.join(T, "w.ssml"), "w", encoding="utf-8") as f:
    f.write('<speak xml:lang="%s">\n' % code)
    for w, _ in items:
        f.write("<s>%s</s>\n" % w)
    f.write("</speak>\n")
env = dict(os.environ, RHVOICE_DATA_PATH=os.path.join(T, "data"), RHVOICE_CONFIG_PATH=os.path.join(T, "cfg"))
subprocess.run([os.path.join(REPO, "build/rhvoice/b/src/utils/RHVoice-make-hts-labels"), "-p", "u", "w.ssml", "o"], cwd=T, env=env,
               capture_output=True)
def ed(a, b):
    d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        p, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (a[i - 1] != b[j - 1]))
    return d[len(b)]
ok = errs = tot = n = 0
bad = []
for k, (w, gold) in enumerate(items):
    f = os.path.join(T, "o", "u_%d.lab" % (k + 1))
    if not os.path.exists(f):
        continue
    got = [m.group(1) for m in (re.search(r"-(.+?)\+", l) for l in open(f, encoding="utf-8")) if m and m.group(1) != "pau"]
    g = [x.upper() for x in gold.split() if x not in tones]
    n += 1; ok += got == g; errs += ed(got, g); tot += len(g)
    if got != g and len(bad) < 20:
        bad.append("%s: %s | %s" % (w, " ".join(got), " ".join(g)))
shutil.rmtree(T)
print("%s: %d of %d words read; word accuracy %.1f%%, phone error rate %.1f%%" % (os.path.basename(lang), n, len(items), 100.0 * ok / max(1, n), 100.0 * errs / max(1, tot)))
print("\n".join(bad))
