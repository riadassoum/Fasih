"""The English front end (scripts/en_prep.py), the homographs (scripts/en_homographs.py) and the lexicon they write for (3.1)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import en_homographs, en_prep
fails = 0


def check(name, got, want=True):
    global fails
    ok = got == want
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "\n     got  %s\n     want %s" % (got, want)))
    fails += not ok


lex = dict(l.rstrip("\n").split("\t") for l in open(os.path.join(ROOT, "tools", "lexicons", "en_lexicon.tsv"), encoding="utf-8"))
words, weights = en_homographs._model()
check("the model is there", len(words) > 100 and len(weights) > 500)
check("every reading of the model is in the lexicon", sorted(k for neg, pos, _ in words.values() for k in (neg, pos) if k not in lex), [])
check("every key is in the lexicon", sorted(k for k in en_homographs._keys() if k not in lex), [])
check("the two readings of a word differ", sorted(w for w, (a, b, _) in words.items() if lex.get(a) == lex.get(b)), [])

for text, sounds in {
        "The wind is very strong today.": {"wind": "w ih1 n d"}, "You have to wind the clock every morning.": {"wind": "w ay1 n d"},
        "I live in Lebanon with my family.": {"live": "l ih1 v"}, "We will watch the live stream tonight at eight.": {"live": "l ay1 v"},
        "Live": {"Live": "l ay1 v"}, "Cats have nine lives.": {"lives": "l ay1 v z"}, "My uncle lives in Canada.": {"lives": "l ih1 v z"},
        "I have read the whole book.": {"read": "r eh1 d"}, "Read more": {"Read": "r iy1 d"}, "Please read the instructions carefully before you begin.": {"read": "r iy1 d"},
        "Close": {"Close": "k l ow1 z"}, "They live close to the school.": {"live": "l ih1 v", "close": "k l ow1 s"},
        "The pipes were made of lead.": {"lead": "l eh1 d"}, "Can you lead the way?": {"lead": "l iy1 d"},
        "I shed a tear when I heard the news.": {"tear": "t ih1 r"}, "Be careful not to tear the paper.": {"tear": "t eh1 r"},
        "Do you want to import your contacts?": {"import": "ih0 m p ao1 r t"}, "Page content": {"content": "k aa1 n t eh0 n t"},
        "I'm content with what I have.": {"content": "k ax0 n t eh1 n t"}, "The buffet opens at seven in the evening.": {"buffet": "b ax0 f ey1"},
        "He uses NVDA with a braille display.": {"uses": "y uw1 z ax0 z"}, "Polish": {"Polish": "p ow1 l ih0 sh"}, "Polish the shoes": {"Polish": "p aa1 l ih0 sh"}}.items():
    said = en_homographs.disambiguate(text).split()
    for w, p in sounds.items():
        i = [x.strip(".,?") for x in text.split()].index(w)
        check("%s: %s" % (text, w), lex[said[i].strip(".,?").lower()].replace("ax ", "ax0 "), p)

# the Wiktionary import no longer splits a diphthong in two (windpipe was "wind-pah-ip")
for w, p in {"windpipe": "p ay0 p", "covid": "k ow1 v ih0 d", "placeholder": "p l ey1 s hh ow0 l d er0", "dragonfly": "f l ay1", "metadata": "d ey1 t ax0",
             "playable": "p l ey1 ax0 b ax0 l", "avengers": "v eh1 n jh er0 z"}.items():
    check("lexicon: " + w, p in lex[w])

for text, want in {
        "$2.5 million": "2 point 5 million dollars", "$50-$100": "50 dollars to 100 dollars", "US$5": "5 U S dollars", "$20/month": "20 dollars per month",
        "$.99": "99 cents", "9,000,000th": "nine millionth", "1910s": "nineteen tens", "1939\u20131945": "nineteen thirty-nine to nineteen forty-five",
        "15-20 people": "15 to 20 people", "won 2-1": "won 2-1", "the 1-800 line": "the 1-800 line", "Covid-19": "Covid-19", "5pm-7 pm": "five P M to seven P M",
        "Call 555-123-4567 now": "Call five five five, one two three, four five six seven now", "+961 70 123 456": "plus nine six one, seven zero, one two three, four five six",
        "3 1/2 cups": "3 and a half cups", "3/4 of it": "three quarters of it", "page 1/3": "page 1/3", "24/7": "24/7", "3 \u00d7 4 = 12": "3 times 4 equals 12",
        "1920x1080": "1920 by 1080", "45\u00b0": "45 degrees", "1 mbps": "1 megabit per second", "5G": "5G", "nvidia.com/download": "nvidia dot com slash download",
        "1428 Elm St. It was": "1428 Elm Street. It was", "St. John": "Saint John", "July 4": "July fourth", "the 4th of July": "the fourth of July",
        "may 5": "may 5", "Ctrl+Alt+Del": "Control Alt Delete"}.items():
    check("English: " + text, en_prep.prepare(text), want)
# a letter A is not the article (American dictionary only)
for text, want in {"9:30 AM": "nine thirty ay M", "Vitamin A and C": "Vitamin ay and C", "A cat": "A cat", "Once Upon A Time": "Once Upon A Time",
                   "NVDA+Shift+B": "N V D ay Shift B", "Alt+A": "Alt ay"}.items():
    check("letter A: " + text, en_prep.prepare(text, homographs=True), want)
print("\n%d failure(s)" % fails)
if __name__ == "__main__":
    sys.exit(1 if fails else 0)
