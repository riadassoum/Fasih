"""Windows smoke test of a built Fasih add-on, through the same speech host the SAPI5 voices use (no NVDA needed).
2.2 (L-16): the native files the add-on ships (RHVoice.dll, libRHVoice_core.dll, rawi_host.exe, Barq) are built on Linux
with zig; this runs them on Windows.

usage, in a command prompt on Windows, with any 64-bit Python 3.11+ (the one Fasih in other programs downloaded works:
%LOCALAPPDATA%\\Fasih\\Python\\python.exe):
    python tests\\windows_smoke.py "%APPDATA%\\nvda\\addons\\fasih"
Every installed voice says a few sentences; the report says which were silent, too short, or failed."""
import os, sys, threading, time, tempfile, shutil

addon = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get("APPDATA", ""), "nvda", "addons", "fasih"))
config = os.path.dirname(os.path.dirname(addon))
sys.path.insert(0, os.path.join(addon, "sapi"))
os.environ.setdefault("FASIH_NVDA_CONFIG", config)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()          # the host's log goes here, not into the user's
import fasih_sapi_host as h

audio = []
h.send = lambda k, p=b"": audio.append(p) if k == b"A" else None
t0 = time.time()
h._host.start()
print("engine and driver loaded in %.1f s" % (time.time() - t0))
h._host.current = 1
s = h._host.synth
q = s._SynthDriver__tts_queue


def say(text, timeout=60):
    audio.clear()
    s.speak([text])
    ev = threading.Event()
    q.put(ev.set)
    ev.wait(timeout)
    return len(b"".join(audio)) / 48000.0


TEXTS = [("Arabic", "مرحبا بكم في فصيح، القارئ العربي."), ("zero", "الرقم 0 والرقم 105"), ("leading colon", ": مرحبا بكم"),
         ("ellipsis", "... مرحبا بكم"), ("Latin in Arabic", "اشتريت iPhone 15 Pro أمس"), ("clock", "الساعة 5 PM"),
         ("other script", "Привет"), ("diacritized", "ذَهَبَ الطَّالِبُ إِلَى الْمَدْرَسَةِ.")]
fails = 0
for voice in s._get_availableVoices():
    s._set_voice(voice)
    say("لا")
    for name, text in TEXTS:
        try:
            secs = say(text)
            ok = secs > 0.3
        except Exception as e:
            secs, ok = 0, False
            print("  error:", e)
        fails += not ok
        print("%s %-16s %-16s %.2f s" % ("ok  " if ok else "FAIL", voice, name, secs))
# a stop in the middle of a long text
s._set_voice(next(iter(s._get_availableVoices())))
audio.clear()
s.speak(["هذا نص طويل جدا. " * 40])
time.sleep(1.0)
s.cancel()
ev = threading.Event(); q.put(ev.set); ev.wait(10)
got = len(b"".join(audio)) / 48000.0
print("%s stop in a long text: %.1f s of sound" % ("ok  " if got < 20 else "FAIL", got))
fails += got >= 20
log = os.path.join(os.environ["LOCALAPPDATA"], "Fasih", "sapi", "host.log")
if os.path.exists(log):
    print("\nhost log:\n" + open(log, encoding="utf-8").read()[-2000:])
shutil.rmtree(os.environ["LOCALAPPDATA"], ignore_errors=True)
print("\n%d failure(s)" % fails)
os._exit(1 if fails else 0)
