"""release_manifest.py ADDON_DIR : writes ADDON_DIR/manifest-native.json, the identity of every native file the add-on
ships (path, size, SHA-256) with the inputs they come from: the repository commit, RHVoice's base commit, the engine
patches' hashes and the zig version. 2.2 (P-08): a release names exactly what is in it."""
import hashlib, json, os, subprocess, sys

addon = sys.argv[1]
repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIVE = (".dll", ".exe", ".so", ".pyd", ".fst", ".dt", ".tash", ".rawn", ".onnx")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git(*a):
    try:
        return subprocess.run(["git", "-C", repo] + list(a), capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return ""


files = []
for root, dirs, names in os.walk(addon):
    dirs.sort()
    for n in sorted(names):
        if n.lower().endswith(NATIVE):
            p = os.path.join(root, n)
            files.append({"path": os.path.relpath(p, addon).replace(os.sep, "/"), "size": os.path.getsize(p), "sha256": sha(p)})
engine = os.path.join(repo, "engine")
try:
    zig = subprocess.run([sys.executable, "-m", "ziglang", "version"], capture_output=True, text=True).stdout.strip()
except Exception:
    zig = ""
m = {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain")),
     "rhvoice_base": open(os.path.join(engine, "RHVOICE_BASE_COMMIT")).read().strip(),
     "patches": {n: sha(os.path.join(engine, n)) for n in sorted(os.listdir(engine)) if n.endswith(".patch")},
     "zig": zig, "files": files}
with open(os.path.join(addon, "manifest-native.json"), "w", encoding="utf-8") as f:
    json.dump(m, f, indent=1)
print("manifest-native.json: %d native files, commit %s%s" % (len(files), m["commit"][:10], " (uncommitted changes)" if m["dirty"] else ""))
