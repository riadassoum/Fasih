"""Check for updates (2.22): versions sort the way releases are numbered, a release without a checksum is not installed,
and the downloaded file must be Fasih of the advertised version. Runs without NVDA: the functions are taken from the
plugin's source."""
import os, re, sys, tempfile, zipfile, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(REPO, "addon_src", "globalPlugins", "fasihVoices.py"), encoding="utf-8").read()
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra)))
    fails += not ok


def piece(start, end):
    a = src.index(start)
    return src[a:src.index(end, a)]


ns = {"re": re, "zipfile": zipfile, "_": lambda t: t}
exec(piece("def _vkey(v):", "def _is_prerelease_version"), ns)
exec(piece("def _newer(available, installed):", "def _sample(bundle)"), ns)
exec(piece("def _check_update_bundle(path, version):", "class _UpdateDownloader"), ns)
vkey, newer, bundle = ns["_vkey"], ns["_newer"], ns["_check_update_bundle"]

# audit H7: versions are compared as whole numbers, so after 2.21 a "2.3" would never be offered
check("2.22 is newer than 2.21", vkey("2.22") > vkey("2.21"))
check("3.0 is newer than 2.22", vkey("3.0") > vkey("2.22"))
check("2.3 sorts below 2.21 (so the release after 2.21 must be 2.22 or 3.0)", vkey("2.3") < vkey("2.21"))
vers = re.findall(r"^## *([0-9][0-9.]*)\s*$", open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8").read(), re.M)
bad = [(a, b) for a, b in zip(vers, vers[1:]) if not vkey(a) > vkey(b)]
check("every version in the changelog sorts above the one before it, so each was offered as an update", vers and not bad, bad)
check("a voice pack 1.3.0 is not newer than 1.3", not newer("1.3.0", "1.3"))
check("a voice pack 1.3.1 is newer than 1.3", newer("1.3.1", "1.3"))

# audit H4: the downloaded add-on is checked before NVDA's installer gets it
tmp = tempfile.mkdtemp()


def addon(name, manifest):
    p = os.path.join(tmp, name)
    with zipfile.ZipFile(p, "w") as z:
        if manifest is not None:
            z.writestr("manifest.ini", manifest)
    return p


check("Fasih of the advertised version is accepted", bundle(addon("a", 'name = fasih\nsummary = "x"\nversion = 2.22\n'), "2.22") is None)
check("another add-on is refused", bundle(addon("b", "name = other\nversion = 2.22\n"), "2.22") is not None)
check("Fasih of another version is refused", bundle(addon("c", "name = fasih\nversion = 2.21\n"), "2.22") is not None)
check("a zip with no manifest is refused", bundle(addon("d", None), "2.22") is not None)
open(os.path.join(tmp, "e"), "wb").write(b"not a zip")
check("a file that is not a zip is refused", bundle(os.path.join(tmp, "e"), "2.22") is not None)
shutil.rmtree(tmp)
run = piece("	def run(self):\n		import os\n		err = None", "	def _finish(")
check("a release with no SHA-256 is refused before anything is downloaded",
      run.index("this release has no checksum") < run.index("requests.get"))
check("the update is not written to a fixed name in the temp folder", "mkdtemp" in run and "gettempdir" not in run)
# 2.22: a catalogue id cannot steer the install folder; uninstalling Fasih removes its language packs too
ns2 = {"re": re}
exec(src[src.index("def _safe_id("):src.index("def _size(n):")], ns2)
check("ids of the published catalogue are kept", all(ns2["_safe_id"](x) == x for x in ("nour", "gilles-premium", "rawan-premium", "german")))
check("a path in an id is made harmless", "/" not in ns2["_safe_id"]("../../x") and ".." not in ns2["_safe_id"]("../../x") and "\\" not in ns2["_safe_id"]("a\\b"))
check("every add-on name built from a catalogue id is sanitised", len(re.findall(r'%s" % _safe_id\(', src)) == 2 and "_safe_id(lang[\"id\"])" in src)
# 3.2: NVDA runs a file named installTasks.py and no other (Fasih's was install.py, so it never ran), and runs its
# onUninstall during an update too, before it can speak or show a window
import threading, time
TASKS = os.path.join(REPO, "addon_src", "installTasks.py")
check("the install tasks have the name NVDA looks for", os.path.isfile(TASKS) and 'installTasks.py" "$B/"' in
      open(os.path.join(REPO, "addon_src", "build_release.sh"), encoding="utf-8").read())
INSTALL = open(TASKS, encoding="utf-8").read()
check("removing Fasih asks nothing", not re.search("messageBox|run_elevated", INSTALL))
t2 = tempfile.mkdtemp(); here = os.path.join(t2, "fasih"); os.makedirs(os.path.join(here, "sapi"))
open(os.path.join(here, "sapi", "fasih_sapi_setup.py"), "w").write("def remove_user_part():\n    open(%r, 'w').close()\n" % os.path.join(t2, "gone"))
tasks = {"__file__": os.path.join(here, "installTasks.py")}; exec(INSTALL, tasks)
os.makedirs(here + ".pendingInstall"); tasks["onUninstall"]()
check("an update leaves Fasih in other programs alone", not os.path.exists(os.path.join(t2, "gone")))
os.rmdir(here + ".pendingInstall"); tasks["onUninstall"]()
check("a removal takes its voices out of the other programs' list", os.path.exists(os.path.join(t2, "gone")))
shutil.rmtree(t2)


def in_worker():
    got = []
    w = threading.Thread(target=lambda: got.append(tasks["_old_updater_waits"]())); w.start(); w.join(); return got[0]


def _install_addon_file(f): return f()
def handleRemoteAddonInstall(f): return f()


check("the updater of Fasih before 3.2 is recognised, whose restart question is then asked for it", _install_addon_file(in_worker) is True)
check("NVDA's own installation is not (it asks itself)", in_worker() is False and
      _install_addon_file(lambda: handleRemoteAddonInstall(in_worker)) is False)
check("the updater goes through NVDA's installer, which offers the restart", "addonGui.handleRemoteAddonInstall(path)" in src)

# 3.2: straight to the latest version from any older one, with the news of every version in between
class R:
    def raise_for_status(self): pass
    def json(self):
        rel = lambda v, body, pre=False: {"tag_name": v, "body": body, "prerelease": pre, "assets": [{"name": "F.nvda-addon", "browser_download_url": "u" + v, "size": 1, "digest": "sha256:" + "a" * 64}]}
        return [rel("v3.1.2", "## What's new in Version 3.1.2\n\nc"), rel("v3.2", "## What's new in Version 3.2\n\nd"), {"tag_name": "voices"},
                rel("v3.3-beta1", "x", True), rel("v2.2", "a"), rel("v3.0", "b")]


ns3 = {"re": re, "requests": type("Q", (), {"get": staticmethod(lambda *a, **k: R())}), "RELEASES_API": "", "TIMEOUT": 1, "RELEASES_PAGE": ""}
exec(piece("def _vkey(v):", "def _is_prerelease_version"), ns3); exec(piece("def _latest_release(", "def _pack_updates"), ns3)
best = ns3["_latest_release"](False)
check("from any version the latest release is the one offered", best["version"] == "3.2" and best["url"] == "uv3.2")
news = ns3["_notes_since"](best, "2.2")
check("from 2.2 the news of 3.0, 3.1.2 and 3.2 are shown, newest first", [news.index(x) for x in ("3.2\n", "3.1.2\n", "## 3.0\n\nb")] ==
      sorted(news.index(x) for x in ("3.2\n", "3.1.2\n", "## 3.0\n\nb")) and news.count("Version 3.2") == 1 and "\n\na" not in news, news)
check("from the version before, its own news alone", ns3["_notes_since"](best, "3.1.2") == best["notes"])

print("\n%d failure(s)" % fails)
if __name__ == "__main__":     # 2.23: pytest can import the file without it exiting
    sys.exit(1 if fails else 0)
