"""The secondary voice's own speed (3.1): 50 changes nothing, 0 is half and 100 twice the main voice's speed, at every
main speed and with Rate boost; the Arabic voice never changes. Needs FASIH_TEST_RHVOICE_LIB (a Linux libRHVoice.so) and
FASIH_TEST_ADDON (an unpacked add-on); skipped otherwise."""
import os, sys, types, threading, importlib, tempfile
rl, ad = os.environ.get("FASIH_TEST_RHVOICE_LIB"), os.environ.get("FASIH_TEST_ADDON")
if not (rl and ad):
    print("skipped (FASIH_TEST_RHVOICE_LIB or FASIH_TEST_ADDON missing)"); sys.exit(0)
fails = 0
def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra))); fails += not ok
tmp = tempfile.mkdtemp(); os.environ["FASIH_NVDA_CONFIG"] = tmp; os.environ["LOCALAPPDATA"] = tmp
sys.path.insert(0, os.path.join(ad, "sapi"))
import fasih_sapi_host as h
h.install_stand_ins()
class Point:
    def __init__(self): self.handlers = []
    def register(self, f): self.handlers.append(f)
    def unregister(self, f): self.handlers.remove(f)
    def notify(self, **kw):
        for f in list(self.handlers): f(**kw)
done = Point(); sys.modules["synthDriverHandler"].synthDoneSpeaking = done
pkg = types.ModuleType("synthDrivers"); pkg.__path__ = [os.path.join(ad, "synthDrivers")]; sys.modules["synthDrivers"] = pkg
fasih = importlib.import_module("synthDrivers.fasih"); fasih.getLibraryPaths = lambda: [rl]
fasih._apply_quality = lambda st, packs_only=False: fasih._fill_missing_packs(st)
convert = importlib.import_module("synthDrivers.fasih.convert")
t = convert.Target(); s = convert.new_synth(t)
got = [0]
player = s._SynthDriver__player; real = player.play
def play(data): got[0] += len(data); return real(data)
player.play = play
EN = "The weather is lovely today and we are going to walk along the river before dinner."
AR = "ذهب الطالب إلى المدرسة صباحا ثم عاد إلى البيت."
def length(text, rate, second, boost=False):
    ev = threading.Event(); convert.configure(s, "Aseel", "auto", rate, 50, 50, boost); s._set_secondaryRate(second)
    got[0] = 0; f = lambda synth=None: ev.set(); done.register(f); s.speak([text]); ok = ev.wait(60); done.unregister(f)
    assert ok, "speech did not end"
    return got[0]
def pace(text, rate, second, boost=False):
    """the length of the words alone: a longer text less a shorter one, so the silence at the ends is left out"""
    return length(text[:-1] + ", " + " ".join([text[:-1].lower()] * 2) + ".", rate, second, boost) - length(text, rate, second, boost)
length(EN, 50, 50); length(AR, 50, 50)          # the voices' silent first words, when they load, are not counted
check("50 is the default", s._get_secondaryRate() == 50)
for rate, boost in ((50, False), (0, False), (80, False), (100, False), (50, True), (100, True)):
    base = pace(EN, rate, 50, boost)
    seen = {x: base / pace(EN, rate, x, boost) for x in (0, 25, 75, 100)}
    want = {0: 0.5, 25: 0.71, 75: 1.41, 100: 2.0}
    check("speed %d%s: English at 0, 25, 75, 100 is %s times as fast" % (rate, " with boost" if boost else "",
          ", ".join("%.2f" % seen[x] for x in (0, 25, 75, 100))),
          all(abs(seen[x] / want[x] - 1) < 0.15 for x in want), seen)
    ar = {length(AR, rate, x, boost) for x in (0, 50, 100)}
    check("speed %d%s: the Arabic voice keeps its speed" % (rate, " with boost" if boost else ""), max(ar) - min(ar) < 0.02 * max(ar), ar)
# a neural or Phonon voice is given the same speed
calls = []
s._is_neural = lambda v: v == "neural:x"; s._neural_say = lambda v, items, final, rate, *a, **k: calls.append(rate)
s._secondary_profile = lambda neural=True: "neural:x"
s._neural_voices = lambda: [("neural:x", "X", "en")]
s._set_rate(60); s._set_secondaryRate(40); s.speak([EN]); s._SynthDriver__tts_queue.put(lambda: calls.append(None))
import time
t0 = time.time()
while None not in calls and time.time() - t0 < 20: time.sleep(0.02)
check("a neural secondary voice is given its own speed", calls[:1] == [50], calls)
print("\n%d failure(s)" % fails); sys.stdout.flush(); os._exit(1 if fails else 0)
