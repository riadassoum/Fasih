"""Full-context labels with aligned times (and aligned pauses) via RHVoice's own labeller.
Uses every utterance that has a mono label in work/mono/."""
import os, sys, subprocess
from xml.sax.saxutils import escape
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ar_prep import mark_wasl
import re
FR = os.environ.get("RHV_LANG") == "French"
EN = os.environ.get("RHV_LANG") in ("English", "EnglishGB")
if EN:
    mark_wasl = lambda t: re.sub(r"[.!?]+(?=.*\w)", ",", t)
if os.environ.get("RHV_LANG") == "ArabicEnglish":
    from bi_prep import training_text as mark_wasl
if FR:
    from fr_prep import prepare
    mark_wasl = lambda t: prepare(re.sub(r"[.!?]+(?=.*\w)", ",", t))
# 2.2: German, Norwegian and Turkish
OTHER = {"German": ("de", "de_prep"), "Norwegian": ("nb", "nb_prep"), "Turkish": ("tr", "tr_prep")}.get(os.environ.get("RHV_LANG"))
if OTHER:
    _prep = __import__(OTHER[1]).prepare
    mark_wasl = lambda t: _prep(re.sub(r"[.!?]+(?=.*\w)", ",", t))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
W = os.path.join(ROOT, "work")
text = {}
for line in open(os.path.join(ROOT, "corpus", "text.tsv"), encoding="utf-8"):
    uid, _d, t = line.rstrip("\n").split("\t"); text[uid] = t
mono = sorted(n[:-4] for n in os.listdir(os.path.join(W, "mono")) if n.endswith(".lab"))
# 2.2: mono.ssml marks the alignment as done (and lets the features be skipped): it is written under another name and
# renamed only once the labeller succeeded, and a failing labeller fails this step instead of printing its exit code
SSML = os.path.join(W, "mono.ssml.part")
with open(SSML, "w", encoding="utf-8") as f:
    f.write('<speak xml:lang="%s">\n' % ("en" if EN else "fr" if FR else OTHER[0] if OTHER else "ar") + "".join("<s>" + escape(mark_wasl(text[u])) + "</s>\n" for u in mono) + "</speak>\n")
os.makedirs(os.path.join(W, "full"), exist_ok=True)
env = dict(os.environ, RHVOICE_DATA_PATH=os.path.join(ROOT, "data"), RHVOICE_CONFIG_PATH=os.environ.get("RHVOICE_LABEL_CONFIG", os.path.join(ROOT, "labelcfg")))
r = subprocess.run([os.environ.get("RHVOICE_LABELS", os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "build", "rhvoice", "b", "src", "utils", "RHVoice-make-hts-labels")), "-l", os.path.join(W, "mono"),
                    SSML, os.path.join(W, "full")], env=env, capture_output=True, text=True)
print(len(mono), "utterances; rc", r.returncode, r.stderr[-500:])
made = sum(1 for n in os.listdir(os.path.join(W, "full")) if n.endswith(".lab"))
if r.returncode != 0 or made < len(mono):
    sys.exit("the labeller failed (exit %d, %d of %d labels)" % (r.returncode, made, len(mono)))
os.replace(SSML, os.path.join(W, "mono.ssml"))
