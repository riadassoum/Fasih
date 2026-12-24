"""3.1.1: a stop never restarts Rawi's helper, speech does not wait for Rawi to load, and voices no longer used are let go.
The first part runs anywhere; the last needs FASIH_TEST_RHVOICE_LIB and FASIH_TEST_ADDON."""
import os, sys, struct, threading, time, types, tempfile, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "addon_src", "arabic"))
import ar_tashkeel as t
fails = 0
def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(extra))); fails += not ok

class Proc:
    """a helper that answers each request after `delay` seconds with classes equal to the ids"""
    made = 0
    def __init__(self, delay):
        Proc.made += 1; self.delay, self.out, self.dead = delay, b"", False; self.stdin = self.stdout = self
    def write(self, b):
        n, = struct.unpack("<I", b[:4]); ids = struct.unpack("<%dq" % n, b[4:]); time.sleep(self.delay)
        self.out += struct.pack("<I%di" % n, n, *ids)
    def flush(self): pass
    def read(self, n): r, self.out = self.out[:n], self.out[n:]; return r
    def poll(self): return None
    def kill(self): self.dead = True
    def wait(self, timeout=None): pass
    def close(self): pass

def rawi(delay):
    r = t._Rawi.__new__(t._Rawi); r._conf = False; r._fails = 0; r._late = None; r._lock = threading.Lock(); r._proc = None
    def start(): r._proc = Proc(delay); r._late = None
    r._start = start; return r
Proc.made = 0; r = rawi(0.4); a = time.time()
check("a stop is noticed at once", r._classes([1, 2], lambda: time.time() - a > 0.05) is None and time.time() - a < 0.3)
check("the next text gets its own answer, not the late one", r._classes([7, 8, 9])[0] == (7, 8, 9))
check("the helper was started once, and a stop is no failure", Proc.made == 1 and r._fails == 0, (Proc.made, r._fails))
t._Rawi.live = True; av = t._Shams.available; t._Shams.available = classmethod(lambda c: True)
r = rawi(0.8); a = time.time(); got = r._classes([1])
check("while NVDA speaks, a loading Rawi is not waited for", got is None and time.time() - a < 0.6, time.time() - a)
time.sleep(0.8); check("and it answers once loaded", r._classes([5])[0] == (5,) and Proc.made == 4 - 2, Proc.made)
t._Rawi.live = False; r = rawi(0.5)
check("elsewhere (Convert text to audio) Rawi is waited for", r._classes([4])[0] == (4,))
t._Shams.available = av
r = rawi(0.6); r.TIMEOUT = 0.1
check("a helper that hangs is still stopped", r._classes([4]) is None and r._proc is None and r._fails == 1)

rl, ad = os.environ.get("FASIH_TEST_RHVOICE_LIB"), os.environ.get("FASIH_TEST_ADDON")
if not (rl and ad):
    print("the rest skipped (FASIH_TEST_RHVOICE_LIB or FASIH_TEST_ADDON missing)"); print("%d failure(s)" % fails); sys.exit(1 if fails else 0)
tmp = tempfile.mkdtemp(); os.environ["FASIH_NVDA_CONFIG"] = tmp; os.environ["LOCALAPPDATA"] = tmp
sys.path.insert(0, os.path.join(ad, "sapi"))
import fasih_sapi_host as h
h.install_stand_ins()
pkg = types.ModuleType("synthDrivers"); pkg.__path__ = [os.path.join(ad, "synthDrivers")]; sys.modules["synthDrivers"] = pkg
fasih = importlib.import_module("synthDrivers.fasih"); fasih.getLibraryPaths = lambda: [rl]
fasih._apply_quality = lambda st, packs_only=False: fasih._fill_missing_packs(st)
convert = importlib.import_module("synthDrivers.fasih.convert")
s = convert.new_synth(convert.Target()); lib = s._SynthDriver__lib; q = s._SynthDriver__tts_queue
s.VOICE_KEPT = 0.4; freed = []; real = lib.RHVoice_release_voice
class Lib:
    def __getattr__(self, n): return getattr(lib, n)
    def RHVoice_release_voice(self, e, name): x = real(e, name); freed.append((name.decode(), x)); return x
s._SynthDriver__lib = Lib()
def settle(): e = threading.Event(); q.put(e.set); return e.wait(60)
def speak(v): s._set_voice(v); s.speak(["نعم"]); settle(); settle()
speak("Riad"); speak("Aseel"); time.sleep(1.5); settle()
check("the voice no longer chosen is let go, once", freed.count(("Riad", 1)) == 1 and freed[-1] == ("Riad", 1), freed)
check("the main and the secondary voice stay", {"Aseel", s._secondary_profile()} == set(s._voices_loaded), s._voices_loaded)
got = [0]; pl = s._SynthDriver__player; play = pl.play
def count(d): got[0] += len(d); return play(d)
pl.play = count; speak("Riad"); check("it speaks again when chosen again", got[0] > 5000, got)
print("%d failure(s)" % fails); sys.stdout.flush(); os._exit(1 if fails else 0)
