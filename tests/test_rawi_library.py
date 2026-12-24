"""3.1.2: Rawi as a library gives exactly what its helper program gives, from several threads and with stops, and the
helper is used when the library cannot be. Needs addon_src/rawi_host/build.sh to have been run (Linux build)."""
import json, os, random, shutil, sys, tempfile, threading, time
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(REPO, "addon_src", "rawi_host")
if not (os.path.exists(os.path.join(B, "librawi.so")) and os.path.exists(os.path.join(B, "rawi_host"))):
    print("skipped (run addon_src/rawi_host/build.sh first)"); sys.exit(0)
sys.path.insert(0, os.path.join(REPO, "addon_src", "arabic"))
import ar_tashkeel as t
fails = 0
def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(extra))); fails += not ok
def folder(*files):
    d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "vowelizers"))
    for f in ("rawi_fasih.rawn", "vocab.json"): shutil.copy(os.path.join(REPO, "third_party", "rawi", f), os.path.join(d, "vowelizers"))
    for f in files: shutil.copy(os.path.join(B, f), d)
    return os.path.join(d, "vowelizers", "rawi_fasih.rawn")
lib = t._Rawi(folder("librawi.so", "rawi_host"), hybrid=True); host = t._Rawi(folder("rawi_host"), hybrid=True)
check("the library is used, and no program is started", lib._lib is not None and lib._proc is None)
check("the program is used when there is no library", host._lib is None and host._proc is not None)
bad = folder("rawi_host"); open(os.path.join(os.path.dirname(os.path.dirname(bad)), "librawi.so"), "wb").write(b"not a library")
r = t._Rawi(bad); check("and when the library is damaged", r._lib is None and r._classes([1, 2]) is not None); r._kill()
random.seed(3); n = len(lib.char_to_idx)
X = [[random.randrange(n) for _ in range(random.choice((1, 3, 15, 16, 40, 120)))] for _ in range(60)]
want = [host._classes(x) for x in X]
got = [lib._classes(x) for x in X]
check("the same answers", all(list(a[0]) == list(b[0]) and list(a[1]) == list(b[1]) for a, b in zip(want, got)))
check("a letter the model does not have is refused, not a crash", lib._classes([10 ** 6]) is None and lib._classes([-1]) is None)
go, wrong = [True], []
def worker(k):
    rnd = random.Random(k)
    for _ in range(150):
        i = rnd.randrange(60); a = lib._classes(X[i], lambda: False)
        if a is None or list(a[0]) != list(want[i][0]): wrong.append(i)
def stops():
    while go[0]: t.stop_rawi(); time.sleep(0.002)
th = [threading.Thread(target=worker, args=(k,)) for k in range(4)]; s = threading.Thread(target=stops); s.start()
[x.start() for x in th]; [x.join() for x in th]; go[0] = False; s.join()
check("four threads at once, while other speech is stopped all the time", not wrong, len(wrong))
box = []; stop = [False]
x = threading.Thread(target=lambda: box.append(lib._classes([5] * 20000, lambda: stop[0]))); x.start(); time.sleep(0.15); stop[0] = True; a = time.time(); t.stop_rawi(); x.join()
check("a stop is immediate", box == [None] and time.time() - a < 0.1, time.time() - a)
check("and the next text is right", list(lib._classes(X[0])[0]) == list(want[0][0])); host._kill()
print("%d failure(s)" % fails); sys.exit(1 if fails else 0)
