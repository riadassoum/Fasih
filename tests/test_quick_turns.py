"""3.1.2: from a key to the first sound Fasih's threads get quick turns from Python, and Python's own setting is always
put back: after speech, a stop, quick key presses and an error. Needs FASIH_TEST_RHVOICE_LIB and FASIH_TEST_ADDON."""
import os, sys, time, types, threading, tempfile, importlib
rl, ad = os.environ.get("FASIH_TEST_RHVOICE_LIB"), os.environ.get("FASIH_TEST_ADDON")
if not (rl and ad):
    print("skipped (FASIH_TEST_RHVOICE_LIB or FASIH_TEST_ADDON missing)"); sys.exit(0)
fails = 0
def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(extra))); fails += not ok
tmp = tempfile.mkdtemp(); os.environ["FASIH_NVDA_CONFIG"] = tmp; os.environ["LOCALAPPDATA"] = tmp
sys.path.insert(0, os.path.join(ad, "sapi"))
import fasih_sapi_host as h
h.install_stand_ins()
class Point:
    def __init__(self): self.n = 0
    def register(self, f): pass
    def unregister(self, f): pass
    def notify(self, **kw): self.n += 1
sd = sys.modules["synthDriverHandler"]; sd.synthDoneSpeaking = done = Point(); sd.synthIndexReached = Point()
first = []
class Player:
    def __init__(self, samplesPerSec=24000, **k): pass
    def feed(self, data, size=None, onDone=None): first.append((time.perf_counter(), sys.getswitchinterval()))
    def idle(self): pass
    def stop(self): pass
    def pause(self, s): pass
    def close(self): pass
sys.modules["nvwave"].WavePlayer = Player
pkg = types.ModuleType("synthDrivers"); pkg.__path__ = [os.path.join(ad, "synthDrivers")]; sys.modules["synthDrivers"] = pkg
fasih = importlib.import_module("synthDrivers.fasih"); fasih.getLibraryPaths = lambda: [rl]
fasih._apply_quality = lambda st, packs_only=False: fasih._fill_missing_packs(st)
s = fasih.SynthDriver(standalone=True); q = s._SynthDriver__tts_queue
def settle(): e = threading.Event(); q.put(e.set); return e.wait(60)
def usual(): return abs(sys.getswitchinterval() - before) < 1e-6
before = sys.getswitchinterval(); s._set_voice("Aseel"); s.speak(["نعم. Hello"]); settle()
check("Convert text to audio and other programs leave Python alone", usual() and all(abs(i - before) < 1e-6 for _t, i in first), first[:2])
s._standalone = False; first.clear(); s.speak(["Settings window"]); during = sys.getswitchinterval(); settle(); time.sleep(0.05)
check("quick turns until the first sound", during < 0.001 and first[0][1] < 0.001, (during, first[:1]))
check("then the usual ones", usual() and all(abs(i - before) < 1e-6 for _t, i in first[1:]), first)
s.speak(["Settings window"]); s.cancel(); check("the usual ones after a stop", usual()); settle()
for i in range(60):
    s.cancel(); s.speak(["قائمة %d" % i]); time.sleep(0.004 * (i % 6))
settle(); time.sleep(0.1); check("and after sixty quick key presses", usual(), sys.getswitchinterval())
s.speak([""]); settle(); check("and after nothing to say", usual())
kept = 0
for i in range(30):
    s.speak(["نافذة رقم %d" % i]); time.sleep(0.002 * (i % 8)); s.cancel(); s.speak(["Close button"]); time.sleep(0.001 if i % 2 else 0)
    kept += sys.getswitchinterval() < 0.001 or bool(first) and first[-1][0] > time.perf_counter() - 0.01; settle()
check("a message that ends does not take them from the next one", kept >= 28, kept); time.sleep(0.05); check("which gives them back", usual())
real = fasih.arabic_pipeline.process
def broken(*a, **k): raise SystemError("test")
fasih._attach_lone_numbers, keep = (lambda seq, **k: [object, broken]), fasih._attach_lone_numbers
class Bad:
    def __iter__(self): raise RuntimeError("test")
fasih._attach_lone_numbers = lambda seq, **k: type("L", (list,), {"__iter__": lambda self: (_ for _ in ()).throw(RuntimeError("test"))})(seq)
try:
    s.speak(["x"])
except RuntimeError:
    pass
settle(); check("and after an error", usual()); fasih._attach_lone_numbers = keep
sys.setswitchinterval(0.002); s.speak(["Close button"]); sys.setswitchinterval(0.003); settle(); time.sleep(0.05)
check("a setting changed by someone else meanwhile is respected", abs(sys.getswitchinterval() - 0.003) < 1e-6, sys.getswitchinterval()); sys.setswitchinterval(before)
def late(text):
    first.clear(); a = time.perf_counter(); s.speak([text])
    while time.perf_counter() - a < 0.04: pass
    settle(); return first[0][0] - a
quick = sorted(late("Close button") for _ in range(9))[4]
fasih._quick_turns.begin = lambda: 0; slow = sorted(late("Close button") for _ in range(9))[4]
check("with NVDA busy the first sound comes sooner (%.0f ms, %.0f without)" % (1000 * quick, 1000 * slow), quick < slow)
print("%d failure(s)" % fails); sys.stdout.flush(); os._exit(1 if fails else 0)
