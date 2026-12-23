"""The voice catalogue (voices.json for the "voices" release). 2.22: the packer started from tools/voice_versions.json,
which knew 32 of the 54 published voices, so running it for a release dropped the other 22; and 48 entries carried
only an MD5. Now it starts from tools/voices_catalogue.json, refuses to lose a voice, and every entry has a SHA-256."""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


cat_path = os.path.join(ROOT, "tools", "voices_catalogue.json")
cat = json.load(open(cat_path, encoding="utf-8"))
names = [v["name"] for v in cat["voices"]]
check("the catalogue record lists the 54 published voices or more", len(names) >= 54)
check("no name twice", len(names) == len(set(names)))
check("every entry has a SHA-256", all(re.fullmatch(r"[0-9a-f]{64}", v.get("dataSha256", "")) for v in cat["voices"]))
check("every entry has a size and a download address", all(v.get("size", 0) > 0 and v.get("dataUrl", "").startswith("https://") for v in cat["voices"]))
check("every voice has the address of its sample (Listen)", all(v.get("sampleUrl", "").startswith("https://") for v in cat["voices"] if v.get("kind") != "language"))
for name in ("Ahmed", "Bassam", "Khaled", "Rawan Premium", "Gilles Premium", "Riad Premium", "German"):
    check("the catalogue keeps %s" % name, name in names)

tracked = {p: open(os.path.join(ROOT, "tools", p), "rb").read() for p in ("voice_versions.json", "voices_catalogue.json")}


def pack(env):
    out = tempfile.mkdtemp()
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_packs.py"), "9.9", out], capture_output=True, text=True,
                       env=dict(os.environ, FASIH_DRY="1", **env))
    path = os.path.join(out, "voices.json")
    return r, (json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None)


r, built = pack({})
check("the packer runs (%s)" % (r.stderr.strip().splitlines() or ["ok"])[-1], r.returncode == 0 and built is not None)
if built:
    got = [v["name"] for v in built["voices"]]
    check("the packer keeps every published voice", set(names) <= set(got))
    check("every entry it writes has a SHA-256", all(len(v.get("dataSha256", "")) == 64 for v in built["voices"]))
r, built = pack({"FASIH_ONLY": "Nobody,"})
check("building only some packs still lists every voice", built is not None and set(names) <= {v["name"] for v in built["voices"]})
# a catalogue that loses a voice is refused
small = dict(cat, voices=[v for v in cat["voices"] if v["name"] != "Bassam"] + [dict(cat["voices"][0], name="Gone", id="gone")])
tmp = os.path.join(tempfile.mkdtemp(), "c.json")
json.dump(small, open(tmp, "w", encoding="utf-8"))
r, built = pack({"FASIH_CATALOGUE": tmp})
check("a voice of the record that the packer did not build is carried forward", r.returncode == 0 and "Gone" in {v["name"] for v in built["voices"]})
r, built = pack({"FASIH_CATALOGUE": tmp, "FASIH_DROP": "Gone"})
check("FASIH_DROP removes a voice on purpose", r.returncode == 0 and "Gone" not in {v["name"] for v in built["voices"]})
check("a dry run leaves tools/ as it was", all(open(os.path.join(ROOT, "tools", p), "rb").read() == b for p, b in tracked.items()))

print("\n%d failure(s)" % fails)
if __name__ == "__main__":     # 2.23: pytest can import the file without it exiting
    sys.exit(1 if fails else 0)
