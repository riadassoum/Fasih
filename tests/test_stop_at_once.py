"""3.1.2: a key pressed while Fasih is still speaking is answered at once. NVDA's player has one wake signal, which lets one
waiting thread go (wasapi.cpp: CreateEvent with no manual reset): when a thread that feeds sound and one that waits for its end
were both inside the player, a stop freed only the first, and the next text waited up to 0.4 s for the other.
The player here works like NVDA's. Needs FASIH_TEST_RHVOICE_LIB and FASIH_TEST_ADDON."""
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

class AutoEvent:                         # Win32 auto-reset event: SetEvent lets ONE waiter through, first come first served
    def __init__(s): s.l=threading.Lock(); s.w=[]; s.on=False
    def set(s):
        with s.l:
            if s.w: s.w.pop(0).set()
            else: s.on=True
    def wait(s,ms):
        with s.l:
            if s.on: s.on=False; return
            e=threading.Event(); s.w.append(e)
        if not e.wait(int(ms)/1000):
            with s.l:
                if e in s.w: s.w.remove(e)
STOP = float(os.environ.get("FASIH_TEST_STOP_MS", "1")) / 1000
class Player:
    BUF=400
    def __init__(s,channels=1,samplesPerSec=24000,bitsPerSample=16,outputDevice=None,**k):
        s.r=samplesPerSec; s.ev=AutoEvent(); s.st="stopped"; s.sent=0.0; s.base=0.0; s.t=None; s.ends=[]; s.syncs=[]; s.buf=bytearray()
    def pos(s):                          # ms played; it runs only while the client is started and has sound
        if s.t is not None: n=time.perf_counter(); s.base=min(s.sent,s.base+(n-s.t)*1000); s.t=n
        return s.base
    def fire(s):
        p=s.pos()
        while s.ends and p>=s.ends[0][0]: s.ends.pop(0)[1]()
    def need(s,ms):
        if s.ends: ms=min(ms,max(0,s.ends[0][0]-s.pos()))
        s.ev.wait(ms)
    def complete(s): s.sent=s.base=0.0; s.t=None; s.ends=[]; s.st="stopped"
    def feed(s,data,size=None,onDone=None):
        if s.st=="stopping": s.complete()
        rem=len(data)/2/s.r*1000; s.buf+=data
        while rem>1e-6:
            if s.st=="stopping": return s.complete()
            pad=s.sent-s.pos()
            if pad>s.BUF/2:
                s.need(pad-s.BUF/2)
                if s.st=="stopping": return s.complete()
                pad=s.sent-s.pos()
            n=min(rem,s.BUF-pad)
            if s.st=="stopped": s.t=time.perf_counter(); s.st="playing"
            s.fire(); rem-=n; s.sent+=n
        if onDone: s.ends.append((s.sent,onDone))
    def sync(s):
        t=time.perf_counter(); sent=s.sent
        while s.pos()<sent:
            if s.st!="playing": break
            s.fire(); s.need(sent-s.pos())
        else:
            if s.st=="playing": s.fire()
        s.syncs.append((time.perf_counter()-t)*1000)
    idle=sync
    def stop(s):
        s.pos(); s.t=None; time.sleep(STOP)            # IAudioClient::Stop(): Python's other threads run meanwhile
        s.st="stopping"; s.ev.set()
    def pause(s,sw): pass
    def close(s): s.stop()

sys.modules["nvwave"].WavePlayer = Player
pkg = types.ModuleType("synthDrivers"); pkg.__path__ = [os.path.join(ad, "synthDrivers")]; sys.modules["synthDrivers"] = pkg
fasih = importlib.import_module("synthDrivers.fasih"); fasih.getLibraryPaths = lambda: [rl]
fasih._apply_quality = lambda st, packs_only=False: fasih._fill_missing_packs(st)
s = fasih.SynthDriver(standalone=True); s._standalone = False; q = s._SynthDriver__tts_queue
def settle(): e = threading.Event(); q.put(e.set); return e.wait(60)
s._set_voice("Aseel"); s.speak(["نعم. Hello"]); settle()
real = fasih.SpeakText.__call__; at = []
def called(self): at.append(time.perf_counter()); return real(self)
fasih.SpeakText.__call__ = called
waits = []
for text in ("سلة المحذوفات زر واحد من أربعة وعشرين", "Documents folder, not selected, 3 of 24"):
    for i in range(30):
        s.speak([text]); time.sleep(0.03 + 0.03 * (i % 20)); s.cancel(); at.clear(); a = time.perf_counter(); s.speak(["Close button"])
        while not at and time.perf_counter() - a < 3: time.sleep(0.0005)
        waits.append(1000 * (at[0] - a) if at else 3000); s.cancel(); settle()
late = [round(w) for w in waits if w > 50]
check("a key pressed while speaking: the next text goes to the engine at once (worst %.0f ms)" % max(waits), not late, "%d of %d late: %s" % (len(late), len(waits), late))
n = done.n; a = time.perf_counter(); s.speak(["Documents folder, not selected, 3 of 24"]); settle(); t = time.perf_counter() - a
check("without a stop, a message is heard to its end before it is done (%.1f s)" % t, done.n == n + 1 and t > 1, (done.n - n, t))
print("%d failure(s)" % fails); sys.stdout.flush(); os._exit(1 if fails else 0)
