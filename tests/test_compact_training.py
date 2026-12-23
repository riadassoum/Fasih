"""Tests of the compact voice's calibration (tools/calib.sh): it finds the repository through the training folder's link to
tools/, its test voice is complete, and a voice that cannot be measured stops it (python3 tests/test_compact_training.py)."""
import os, shutil, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.name == "nt":
    sys.exit(0)             # Windows trains with addon_src/trainer/pipeline_py.py
fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name)


T = tempfile.mkdtemp()
code, root = os.path.join(T, "repo"), os.path.join(T, "train")
for d in (code + "/tools", code + "/engine", root + "/scripts", root + "/data/voices", root + "/work/t"):
    os.makedirs(d)
shutil.copy(REPO + "/tools/calib.sh", code + "/tools/"); shutil.copy(REPO + "/engine/bpf.txt", code + "/engine/")
os.symlink(code + "/tools", root + "/tools")
open(root + "/scripts/train.py", "w").write("import sys; open(sys.argv[2], 'w').write('voice')\n")
open(code + "/tools/eval_voice.py", "w").write(
    "import os, sys\nv = os.path.join('data', 'voices', sys.argv[2], '24000')\n"
    "if not os.path.isfile(v + '/bpf.txt'): sys.exit('silent')\nopen(os.environ['EVAL_SAVE_GV'], 'w').write('1')\n")
env = {k: v for k, v in os.environ.items() if k != "REPO"}
run = lambda: subprocess.run(["bash", "tools/calib.sh", ".", "t"], cwd=root, env=env, capture_output=True, text=True)
r = run()
check("calibration through the link to tools/ " + r.stderr[-200:], r.returncode == 0 and os.path.isfile(root + "/work/t/vratio.npy"))
os.remove(root + "/work/t/vratio.npy"); shutil.rmtree(root + "/data/voices/Calibtrain")
os.remove(code + "/engine/bpf.txt")
check("a missing file stops it", run().returncode != 0 and not os.path.isfile(root + "/work/t/vratio.npy"))
shutil.copy(REPO + "/engine/bpf.txt", code + "/engine/")
open(code + "/tools/eval_voice.py", "w").write("import sys; sys.exit('says nothing')\n")
check("a voice that says nothing stops it", run().returncode != 0)
shutil.rmtree(T)
sys.exit(1 if fails else 0)
