# Fasih in other programs (SAPI5): Tools > Fasih > Fasih voices in other programs.
#
# Makes the Fasih voices available to SAPI5 programs (JAWS, Balabolka and other book readers, anything that lists Windows
# voices), speaking through this very add-on: fasih_sapi.dll hands the text to fasih_sapi_host.py, which runs the Fasih
# driver from the add-on folder with the user's NVDA settings and dictionaries. There is one Fasih to keep up to date.
#
# What it sets up:
#   with administrator rights (Windows asks): the folder %ProgramData%\Fasih\SAPI, which only administrators may change
#     (2.2: it used to be writable by every user, while every program that speaks with Fasih loads the DLLs from it), the
#     DLLs copied there, the two classes of fasih_sapi.dll (64-bit and 32-bit programs) and Voices\TokenEnums\Fasih,
#     which makes SAPI ask the DLL for the voice list. When an update of Fasih brings new DLLs, Windows asks once more;
#     2.2: also a copy of the speech host, of the Fasih driver and of its Python in %ProgramData%\Fasih\SAPI\host, which
#     only administrators may change, and HKLM\Software\Fasih\SAPI (Python, Host) pointing at it: a program that speaks
#     with Fasih (possibly one running as administrator) runs only that copy, never files a user could have replaced. The
#     copy follows the add-on: installing or updating Fasih refreshes it (Fasih asks after the restart), removing Fasih removes it;
#   without them: HKCU\Software\Fasih\SAPI (where NVDA's configuration is, Enabled, and Tokens: the voices). The list is rewritten each time NVDA starts, so voices installed or removed later appear in other
#     programs without any question.
#   Python: the trainer's own if it is there, otherwise python.org's embeddable Python (11 MB, checked against its
#     SHA-256) in %LOCALAPPDATA%\Fasih\Python.
#
# Copyright Riad Assoum, GPL 2 like the rest of Fasih.

import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile

import winreg

try:
	from logHandler import log
except ImportError:          # outside NVDA (tests)
	import logging
	log = logging.getLogger("fasih")

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
LOCAL = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Fasih")
PYDIR = os.path.join(LOCAL, "Python")
SHARED = os.path.join(os.environ.get("ProgramData") or "C:\\ProgramData", "Fasih", "SAPI")
RUNTIME = os.path.join(SHARED, "host")          # 2.2: the administrator-owned copy the DLL starts
KEY = r"Software\Fasih\SAPI"
CLSID_VOICE = "{E3B5A7C2-4F19-4D8B-9A6E-2C7F1D0A5B31}"
CLSID_LIST = "{E3B5A7C2-4F19-4D8B-9A6E-2C7F1D0A5B32}"
ENUM_KEY = r"SOFTWARE\Microsoft\Speech\Voices\TokenEnums\Fasih"
LCID = {"Arabic": "401", "ArabicEnglish": "401;409"}


def _config_path():
	import globalVars
	return globalVars.appArgs.configPath


# ---------- state ----------

def machine_ready():
	"""Whether the part that needs administrator rights is in place: 2.2, in both registry views (64-bit and 32-bit
	programs), both classes pointing at this DLL folder, and both DLLs there."""
	try:
		for view, dll in ((winreg.KEY_WOW64_64KEY, "fasih_sapi_x64.dll"), (winreg.KEY_WOW64_32KEY, "fasih_sapi_x86.dll")):
			with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ENUM_KEY, 0, winreg.KEY_READ | view) as k:
				if winreg.QueryValueEx(k, "CLSID")[0].upper() != CLSID_LIST:
					return False
			for clsid in (CLSID_VOICE, CLSID_LIST):
				with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\CLSID\%s\InprocServer32" % clsid, 0,
						winreg.KEY_READ | view) as k:
					if os.path.normcase(winreg.QueryValueEx(k, "")[0]) != os.path.normcase(os.path.join(SHARED, dll)):
						return False
			if not os.path.isfile(os.path.join(SHARED, dll)):
				return False
		return True
	except OSError:
		return False


def dlls_current():
	"""Whether the DLLs in the shared folder are this add-on's."""
	try:
		return all(_same(os.path.join(HERE, n), os.path.join(SHARED, n)) for n in ("fasih_sapi_x64.dll", "fasih_sapi_x86.dll"))
	except OSError:
		return False


def _stamp():
	"""What the runtime copy must match: this add-on's version and its host and driver."""
	h = hashlib.sha256()
	for f in (os.path.join(HERE, "fasih_sapi_host.py"), os.path.join(ADDON, "synthDrivers", "fasih", "__init__.py"),
	          os.path.join(ADDON, "synthDrivers", "fasih", "arabic_pipeline.py"), os.path.join(ADDON, "manifest.ini")):
		try:
			h.update(open(f, "rb").read())
		except OSError:
			pass
	return h.hexdigest()


def runtime_current():
	"""Whether the administrator-owned copy of the host is this add-on's."""
	try:
		with open(os.path.join(RUNTIME, "stamp.txt"), encoding="ascii") as f:
			return f.read().strip() == _stamp() and os.path.isfile(os.path.join(RUNTIME, "python", "python.exe"))
	except OSError:
		return False


def machine_current():
	return dlls_current() and runtime_current()


def enabled():
	try:
		with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
			return bool(winreg.QueryValueEx(k, "Enabled")[0]) and machine_ready()
	except OSError:
		return False


def python_exe():
	"""Fasih's own small Python for other programs. 2.2: never the voice trainer's, whose standard library is in a
	folder of hundreds of megabytes; the embeddable one carries it in one zip and is copied whole."""
	p = os.path.join(PYDIR, "python.exe")
	return p if os.path.isfile(p) else None


# ---------- the voices ----------

def _voice_info(path):
	out = {}
	try:
		for line in open(path, encoding="utf-8"):
			if "=" in line:
				k, v = line.split("=", 1)
				out[k.strip()] = v.strip()
	except OSError:
		pass
	return out


def fasih_voices():
	"""(name, language, gender) of every Fasih voice the driver offers (Arabic and bilingual), bundled or installed."""
	dirs = [os.path.join(ADDON, "synthDrivers", "fasih", "data", "voices")]
	addons = os.path.dirname(ADDON)
	try:
		for name in os.listdir(addons):
			p = os.path.join(addons, name)
			if "." not in name and name.lower().startswith("rhvoice-voice-fasih-") and not os.path.exists(os.path.join(p, "pendingRemove")):
				dirs.append(os.path.join(p, "data"))
	except OSError:
		pass
	out = {}
	for d in dirs:
		cands = [d] if os.path.isfile(os.path.join(d, "voice.info")) else [os.path.join(d, x) for x in (os.listdir(d) if os.path.isdir(d) else [])]
		for c in cands:
			info = _voice_info(os.path.join(c, "voice.info"))
			if info.get("name") and info.get("language") in LCID:
				out[info["name"]] = (info["name"], info["language"], info.get("gender", "female"))
	return sorted(out.values())


def write_voices():
	"""HKCU\\Software\\Fasih\\SAPI\\Tokens: one SAPI voice per Fasih voice (read by fasih_sapi.dll when a program lists voices)."""
	voices = fasih_voices()
	with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY + r"\Tokens") as tokens:
		have = []
		i = 0
		while True:
			try:
				have.append(winreg.EnumKey(tokens, i))
			except OSError:
				break
			i += 1
		want = {"Fasih-" + v[0]: v for v in voices}
		for old in have:
			if old not in want:
				_delete_tree(tokens, old)
		for key, (name, lang, gender) in want.items():
			label = "Fasih %s" % name + (" (Arabic English)" if lang == "ArabicEnglish" else " (Arabic)")
			with winreg.CreateKey(tokens, key) as k:
				winreg.SetValueEx(k, "", 0, winreg.REG_SZ, label)
				winreg.SetValueEx(k, LCID[lang].split(";")[0], 0, winreg.REG_SZ, label)
				winreg.SetValueEx(k, "CLSID", 0, winreg.REG_SZ, CLSID_VOICE)
				winreg.SetValueEx(k, "FasihVoice", 0, winreg.REG_SZ, name)
				with winreg.CreateKey(k, "Attributes") as a:
					for n, v in (("Name", "Fasih " + name), ("Gender", "Male" if gender.lower() == "male" else "Female"),
							("Age", "Adult"), ("Language", LCID[lang]), ("Vendor", "Fasih")):
						winreg.SetValueEx(a, n, 0, winreg.REG_SZ, v)
	return voices


def _delete_tree(parent, name):
	with winreg.OpenKey(parent, name, 0, winreg.KEY_ALL_ACCESS) as k:
		while True:
			try:
				sub = winreg.EnumKey(k, 0)
			except OSError:
				break
			_delete_tree(k, sub)
	winreg.DeleteKey(parent, name)


def write_settings(on=True):
	# 2.2: the Python and the host come from HKLM (the administrator-owned copy); a user's own values are not used
	with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
		for old in ("Python", "Host"):
			try:
				winreg.DeleteValue(k, old)
			except OSError:
				pass
		winreg.SetValueEx(k, "Config", 0, winreg.REG_SZ, _config_path())
		winreg.SetValueEx(k, "Enabled", 0, winreg.REG_DWORD, 1 if on else 0)


def copy_dlls():
	"""The DLLs into %ProgramData%\\Fasih\\SAPI. One a program has loaded cannot be overwritten, but it can be renamed: the new
	one takes its place for the programs started from now on."""
	os.makedirs(SHARED, exist_ok=True)
	for f in os.listdir(SHARED):
		if f.endswith(".old"):
			try:
				os.remove(os.path.join(SHARED, f))
			except OSError:
				pass
	for name in ("fasih_sapi_x64.dll", "fasih_sapi_x86.dll"):
		src, dst = os.path.join(HERE, name), os.path.join(SHARED, name)
		if os.path.isfile(dst) and _same(src, dst):
			continue
		if os.path.isfile(dst):
			try:
				os.remove(dst)
			except OSError:
				os.replace(dst, dst + ".%d.old" % os.getpid())
		shutil.copyfile(src, dst + ".part")
		os.replace(dst + ".part", dst)


def _same(a, b):
	h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
	return os.path.getsize(a) == os.path.getsize(b) and h(a) == h(b)


def refresh():
	"""When NVDA starts: if the voices are on, bring the paths and the voice list up to date (no questions). Returns
	"update" when this add-on brings DLLs the shared folder does not have yet: only an administrator may put them there
	(2.2), so the caller asks; until then the voices are hidden rather than run against a host of another version."""
	try:
		with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
			if not winreg.QueryValueEx(k, "Enabled")[0]:
				return None
	except OSError:
		return None
	if not machine_ready() or not python_exe():
		return None
	if not machine_current():
		# the DLLs or the host copy are from another version: only an administrator may replace them, so the voices
		# are hidden until then (Fasih asks, after the restart)
		write_settings(False)
		return "update"
	write_settings(True)
	write_voices()
	return None


# ---------- the part that needs administrator rights ----------

class _SHELLEXECUTEINFO(ctypes.Structure):
	_fields_ = [("cbSize", ctypes.c_ulong), ("fMask", ctypes.c_ulong), ("hwnd", ctypes.c_void_p), ("lpVerb", ctypes.c_wchar_p),
		("lpFile", ctypes.c_wchar_p), ("lpParameters", ctypes.c_wchar_p), ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int),
		("hInstApp", ctypes.c_void_p), ("lpIDList", ctypes.c_void_p), ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p),
		("dwHotKey", ctypes.c_ulong), ("hIconOrMonitor", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]


last_error = ""     # the step and reason of the last run_elevated that failed, for the message


RESULT = os.path.join(SHARED, "last-setup.json")     # written by the elevated part; users may read it
RESULT_FALLBACK = os.path.join(os.path.dirname(SHARED), "last-setup.json")


def tree_digest(root):
	"""2.22: one SHA-256 over every file under root (its path and its own SHA-256), the same as fasih_sapi_elevated's."""
	h = hashlib.sha256()
	for d, dirs, files in os.walk(root):
		dirs.sort()
		for n in sorted(files):
			p = os.path.join(d, n)
			with open(p, "rb") as f:
				fh = hashlib.sha256(f.read()).hexdigest()
			h.update(("%s\0%s\n" % (os.path.relpath(p, root).replace(os.sep, "/"), fh)).encode("utf-8"))
	return h.hexdigest()


def file_digest(path):
	with open(path, "rb") as f:
		return hashlib.sha256(f.read()).hexdigest()


# 2.22: run on the elevated command line, which nothing can change once Windows has asked: the setup script is read once,
# checked against the SHA-256 taken when the user agreed, and those same bytes are run. A script replaced in this user's
# folders in the meantime is not run as administrator.
BUILT_QUALITY = ["clarity=50", "breathiness=b0", "sharpening=0", "repair=0", "ms=1"]


def complete_voices():
	"""2.22: the add-on carries each bundled voice once, as variants/<voice>/base.data, and NVDA's Fasih writes its
	voice.data when it first starts. The machine-wide copy is made from this folder and can't write it later, so a
	voice still without one (Fasih not yet started as NVDA's voice) gets it here first. Only the settings the add-on was
	built with are written this way: any other setting means NVDA's Fasih already wrote every voice."""
	data = os.path.join(ADDON, "synthDrivers", "fasih", "data")
	# 2.23: the bilingual voices' English dictionary, carried once in the add-on (as NVDA's Fasih writes it)
	for f in ("cmulex.fst", "cmulex.lts"):
		dst = os.path.join(data, "languages", "ArabicEnglish", "en", f)
		src = os.path.join(data, "languages", "English", f)
		if not os.path.isfile(dst) and os.path.isfile(src) and os.path.isdir(os.path.dirname(dst)):
			try:
				shutil.copyfile(src, dst + ".new")
				os.replace(dst + ".new", dst)
			except OSError:
				log.error("Fasih: cannot write %s for other programs" % f, exc_info=True)
	try:
		with open(os.path.join(data, "quality.txt"), encoding="utf-8") as f:
			if [l.strip() for l in f if l.strip()] != BUILT_QUALITY:
				return
		names = os.listdir(os.path.join(data, "voices"))
	except OSError:
		return
	for name in names:
		dst = os.path.join(data, "voices", name, "24000", "voice.data")
		src = os.path.join(data, "variants", name, "base.data")
		if os.path.isfile(dst) or not os.path.isfile(src):
			continue
		tmp = dst + ".new"
		try:
			shutil.copyfile(src, tmp)
			os.replace(tmp, dst)
		except OSError:
			log.error("Fasih: cannot write the voice of %s for other programs" % name, exc_info=True)


BOOTSTRAP = ("import hashlib,sys;p=sys.argv[1];b=open(p,'rb').read();"
             "hashlib.sha256(b).hexdigest()==sys.argv[2] or sys.exit(3);"
             "sys.argv=[p]+sys.argv[3:];exec(compile(b,p,'exec'),{'__name__':'__main__','__file__':p})")


def run_elevated(install):
	"""Does the part that needs administrator rights (Windows asks the user). True when it all succeeded; otherwise
	last_error names the step and Windows' reason. 2.2: done by fasih_sapi_elevated.py in Fasih's own Python, step by
	step. Its instructions go on its command line and its result into ProgramData, never through a folder of this
	user's: Python 3.13 locks the folders tempfile makes to the user who made them, so the elevated program could not
	open them on some computers and stopped at once."""
	import base64
	global last_error
	last_error = ""
	py = python_exe()
	if not py:
		last_error = "Python is missing"
		return False
	job = {"install": bool(install), "here": HERE, "addon": ADDON, "shared": SHARED, "runtime": RUNTIME,
	       "python_dir": os.path.dirname(py), "stamp": _stamp(), "clsid_voice": CLSID_VOICE,
	       "clsid_list": CLSID_LIST, "enum_key": ENUM_KEY, "result": RESULT, "result_fallback": RESULT_FALLBACK}
	script = os.path.join(HERE, "fasih_sapi_elevated.py")
	if install:
		complete_voices()
	try:
		script_sha = file_digest(script)
		if install:
			# 2.22: what is copied must be what is here now: the elevated side checks its administrator-owned copies against
			# these before it puts them in place, so files swapped while Windows asks are not installed machine-wide
			job["digests"] = {"dlls": {dll: file_digest(os.path.join(HERE, dll)) for dll in ("fasih_sapi_x64.dll", "fasih_sapi_x86.dll")},
			                  "host": file_digest(os.path.join(HERE, "fasih_sapi_host.py")),
			                  "driver": tree_digest(os.path.join(ADDON, "synthDrivers")),
			                  "python": tree_digest(os.path.dirname(py))}
	except OSError as e:
		last_error = "reading the files to install: %s" % e
		return False
	arg = base64.b64encode(json.dumps(job).encode("utf-8")).decode("ascii")
	for r in (RESULT, RESULT_FALLBACK):
		try:
			os.remove(r)          # a result from an earlier run is not this one's (fails harmlessly when not allowed)
		except OSError:
			pass
	started = time.time()
	info = _SHELLEXECUTEINFO()
	info.cbSize = ctypes.sizeof(info)
	info.fMask = 0x40        # SEE_MASK_NOCLOSEPROCESS
	info.lpVerb = "runas"
	info.lpFile = py
	info.lpParameters = '-I -X utf8 -c "%s" "%s" %s %s' % (BOOTSTRAP, script, script_sha, arg)
	info.lpDirectory = os.path.dirname(py)
	info.nShow = 0
	if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
		err = ctypes.GetLastError()
		last_error = "" if err == 1223 else "Windows error %d" % err      # 1223: the user said no
		return False
	# up to 15 minutes (copying the driver to a slow disk, or one an antivirus scans, can take minutes)
	finished = ctypes.windll.kernel32.WaitForSingleObject(ctypes.c_void_p(info.hProcess), 900000) == 0
	code = ctypes.c_ulong(0)
	if finished:
		ctypes.windll.kernel32.GetExitCodeProcess(ctypes.c_void_p(info.hProcess), ctypes.byref(code))
	ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(info.hProcess))
	res = None
	for r in (RESULT, RESULT_FALLBACK):
		try:
			if os.path.getmtime(r) >= started - 5:
				with open(r, encoding="utf-8") as f:
					res = json.load(f)
				break
		except (OSError, ValueError):
			pass
	if res is None:
		if finished and code.value == 3:
			last_error = "the setup program was changed after Windows asked, so it was not run"
		else:
			last_error = "timed out" if not finished else "the setup program stopped with code %d and wrote no result" % code.value
		return False
	if res.get("ok"):
		return True
	last_error = "%s: %s" % (res.get("step", ""), res.get("error", ""))
	log.error("Fasih: SAPI5 setup failed at %s\n%s" % (res.get("step"), res.get("trace", "")))
	return False


# ---------- Python ----------

def get_python(progress, cancelled):
	"""The embeddable Python, when it is not there yet."""
	if python_exe():
		return python_exe()
	import requests
	spec = json.load(open(os.path.join(ADDON, "trainer", "runtime.json"), encoding="utf-8"))["python"]
	os.makedirs(LOCAL, exist_ok=True)
	part = os.path.join(LOCAL, "python-embed.zip.part")
	h = hashlib.sha256()
	done = 0
	with requests.get(spec["url"], stream=True, timeout=(15, 60)) as r:
		r.raise_for_status()
		with open(part, "wb") as out:
			for chunk in r.iter_content(1 << 16):
				if cancelled():
					raise KeyboardInterrupt
				out.write(chunk)
				h.update(chunk)
				done += len(chunk)
				progress(done, spec["size"])
	if h.hexdigest() != spec["sha256"]:
		os.remove(part)
		raise RuntimeError("python-embed.zip: checksum mismatch")
	new = PYDIR + ".new"
	shutil.rmtree(new, ignore_errors=True)
	with zipfile.ZipFile(part) as z:
		z.extractall(new)
	os.remove(part)
	shutil.rmtree(PYDIR, ignore_errors=True)
	os.replace(new, PYDIR)
	return python_exe()


def test_host(timeout=120):
	"""Starts the host as fasih_sapi.dll would and waits for it to be ready: None, or what went wrong."""
	import struct
	env = dict(os.environ, FASIH_NVDA_CONFIG=_config_path())
	for k in list(env):
		if k.upper().startswith("PYTHON"):
			env.pop(k)
	# 2.2: the copy the DLL will start, when it is there (a host check: SAPI itself is not involved)
	py, host = python_exe(), os.path.join(HERE, "fasih_sapi_host.py")
	if runtime_current():
		py, host = os.path.join(RUNTIME, "python", "python.exe"), os.path.join(RUNTIME, "addon", "sapi", "fasih_sapi_host.py")
	try:
		p = subprocess.Popen([py, "-X", "utf8", "-s", "-E", host], stdin=subprocess.PIPE,
			stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, creationflags=0x08000000)
	except OSError as e:
		return str(e)
	result = []

	def read():
		head = p.stdout.read(5)
		if len(head) == 5:
			n = struct.unpack("<I", head[1:])[0]
			# 2.22: a broken host cannot make NVDA allocate gigabytes; its answer is a short message
			result.append((head[:1], p.stdout.read(n) if n <= 1 << 20 else b"(an answer of %d bytes)" % n))
	t = threading.Thread(target=read, daemon=True)
	t.start()
	t.join(timeout)
	try:
		p.stdin.close()
		p.wait(5)
	except Exception:
		p.kill()
	if not result:
		return "no answer"
	kind, data = result[0]
	return None if kind == b"J" else data.decode("utf-8", "replace")


def remove_user_part():
	try:
		_delete_tree(winreg.HKEY_CURRENT_USER, KEY)
	except OSError:
		pass
