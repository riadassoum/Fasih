"""Export voices, and RHVoice's voices at Fasih's loudness (3.2). Runs without NVDA: the functions are taken from the
plugin's source, with stand-ins for NVDA's add-on classes (python3 tests/test_export.py)."""
import json, os, re, shutil, sys, tempfile, types, zipfile
from io import BytesIO
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "addon_src"), os.path.join(REPO, "addon_src", "trainer")]
import loudness, pack_members                                           # noqa: E402
src = open(os.path.join(REPO, "addon_src", "globalPlugins", "fasihVoices.py"), encoding="utf-8").read()
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra)))
    fails += not ok


def piece(start, end):
    a = src.index(start)
    return src[a:src.index(end, a)]


def put(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


tmp = tempfile.mkdtemp()
core, trained, premium, lang, other = [os.path.join(tmp, x) for x in ("fasih", "trained", "premium", "lang", "rh")]
data = os.path.join(core, "synthDrivers", "fasih", "data")
info = lambda n: ("name=%s\nlanguage=Arabic\ngender=female\n" % n).encode()
put(os.path.join(data, "voices", "Aseel", "voice.info"), info("Aseel"))
put(os.path.join(data, "voices", "Bdl", "voice.info"), info("Bdl"))
put(os.path.join(data, "variants", "Aseel", "base.data"))
put(os.path.join(trained, "data", "voice.info"), info("Hind"))
put(os.path.join(trained, "data", "24000", "voice.data"), b"made by Fasih")
put(os.path.join(trained, "data", "24000", "bpf.txt"))
put(os.path.join(trained, "variants", "base.data"), b"B" * 3000000)
put(os.path.join(trained, "variants", "quality.txt"))
put(os.path.join(trained, "fasih-voice.json"), json.dumps({"id": "x", "name": "Hind", "name_ar": "هند", "author": "Someone", "version": "1.2"}).encode())
put(os.path.join(premium, "data", "voice.info"), info("Nada Premium"))
for f in ("units.bin", "audio.opa", "marks.bin"):
    put(os.path.join(premium, "data", f), f.encode())
put(os.path.join(lang, "data", "language.info"), b"name=German\n")
A = lambda name, path, **m: types.SimpleNamespace(name=name, path=path, manifest=m)


class Bundle:
    def __init__(self, voice):
        self._conf = types.SimpleNamespace(write=lambda outfile: outfile.write(("name = RHVoice-voice-fasih-%s\n" % voice["id"]).encode()))


ns = {"os": os, "re": re, "json": json, "zipfile": zipfile, "BytesIO": BytesIO, "FasihVoiceBundle": Bundle, "_pack_members": lambda: pack_members,
      "addonHandler": types.SimpleNamespace(MANIFEST_FILENAME="manifest.ini", getRunningAddons=lambda: [
          A("fasih", core), A("RHVoice-voice-fasih-hind", trained, version="1.0"), A("RHVoice-voice-fasih-nada-premium", premium, version="1.4", author="Riad Assoum"),
          A("RHVoice-language-fasih-german", lang), A("RHVoice-voice-English-Jenny", other)])}
exec(piece("def _safe_id(x):", "def _size(n):"), ns)
exec(piece("def _voice_info(text):", "def install_voice_file("), ns)
exec(piece("def _own_voices():", "class ExportVoicesDialog("), ns)
voices = ns["_own_voices"]()
got = [(v["voice"]["name"], v["voice"]["quality"], v["voice"]["version"]) for v in voices]
check("every Fasih voice is listed, trained and bundled ones too, and nothing else",
      got == [("Aseel", "compact", "1.0"), ("Hind", "compact", "1.2"), ("Nada Premium", "premium", "1.4")], got)
hind, nada = voices[1], voices[2]
check("the id is the installed one, and what its maker wrote is kept", (hind["voice"]["id"], hind["voice"]["name_ar"], hind["voice"]["author"]) == ("hind", "هند", "Someone"))
for as_addon in (False, True):
    for v in (hind, nada):
        out = os.path.join(tmp, "out", ns["_export_name"](v["voice"], as_addon))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        ok = ns["_export_voice"](v, out, as_addon)
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            check("%s is written whole" % os.path.basename(out), ok and z.testzip() is None and ("manifest.ini" in names) == as_addon and "data/voice.info" in names)
            check("   without what Fasih writes itself", not any("voice.data" in n or "quality.txt" in n for n in names), names)
            if not as_addon:
                check("   Install a voice from a file accepts it", pack_members.check_members(names) is None)
stop = os.path.join(tmp, "out", "stop.zip")
check("a cancelled export leaves no file", ns["_export_voice"](hind, stop, False, lambda: True) is False and not os.path.exists(stop) and not os.path.exists(stop + ".part"))
shutil.rmtree(tmp)

# RHVoice's voices at Fasih's loudness
table = json.load(open(os.path.join(REPO, "addon_src", "synthDrivers", "fasih", "rhvoice_loudness.json"), encoding="utf-8"))
check("Jenny and the other RHVoice voices have a gain that turns them down", len(table["voices"]) >= 78 and -5 < table["voices"]["Jenny"] < -3.5
      and all(-12 < g < 0 for g in table["voices"].values()))
o = loudness.Output(6.0)
first = o.makeup
o.set_gain(0.5)
check("a voice's gain comes on top of the make-up gain", abs(o.makeup - first * 0.5) < 1e-12)
o.set_gain(1.0)
check("and Fasih's own voices get exactly the make-up gain they had", o.makeup == first)
print("\n%d failure(s)" % fails)
if __name__ == "__main__":
    sys.exit(1 if fails else 0)
