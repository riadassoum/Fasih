# Fasih (فصيح): download more RHVoice voices from NVDA's Tools menu (Tools > Fasih > Download voices).
# Author: Riad Assoum. License: GPL-3.0, like the rest of Fasih.
# The voice catalogue and the way a voice is packaged as an NVDA add-on come from Alexander Linkov's
# (kvark128) RHVoice Voice Manager (GPL): the same catalogue address and the same add-on names and
# versions, so voices installed here and there are the same add-ons and either tool sees them.
# Fasih picks the installed voices up as secondary voices.

import base64
import hashlib
import json
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
import datetime
from io import BytesIO
from pathlib import Path

import wx
import ui
import requests
from configobj import ConfigObj

import addonHandler
import globalPluginHandler
import globalVars
import gui
import languageHandler
from gui.message import messageBox
from gui.addonGui import promptUserForRestart
from logHandler import log

try:
	addonHandler.initTranslation()
except Exception:
	pass
try:
	_
except NameError:
	def _(text):
		return text

# Fasih's own voices beyond the ones bundled (Riad, Aseel, Elise): one zip each, attached to the
# "voices" release of the Fasih repository, listed in voices.json there
FASIH_URL = "https://github.com/riadassoum/Fasih/releases/download/voices/voices.json"
PKG_VERSION = "1.18"
PKG_URL = "https://rhvoice.kvark.crazedns.ru/packages-{version}.json"
NVDA_ADDON_BUILD_NUMBER = "12"
# (connect, read) timeouts: a stalled server ends the download instead of hanging it
TIMEOUT = (10, 20)

LANG_LABELS = {
	"az": _("Azerbaijani"), "be": _("Belarusian"), "cs": _("Czech"), "en": _("English"), "eo": _("Esperanto"),
	"es": _("Spanish"), "hr": _("Croatian"), "hu": _("Hungarian"), "ka": _("Georgian"), "ky": _("Kyrgyz"),
	"lb": _("Luxembourgish"), "mk": _("Macedonian"), "ne": _("Nepali"), "pl": _("Polish"),
	"pt": _("Brazilian Portuguese"), "ro": _("Romanian"), "ru": _("Russian"), "sk": _("Slovak"), "sq": _("Albanian"),
	"sr": _("Serbian"), "tk": _("Turkmen"), "tn": _("Setswana"), "tr": _("Turkish"), "tt": _("Tatar"),
	"uk": _("Ukrainian"), "uz": _("Uzbek"), "vi": _("Vietnamese"),
}
# 2.2 (pull request #2, islambenmebarekdz-collab): Fasih's own voices listed under their language, so its English and
# French voices are found under English and French
FASIH_GROUPS = (("ar", _("Arabic: Fasih voices")), ("en", _("English: Fasih voices")), ("fr", _("French: Fasih voices")),
                # 2.2: languages whose reading rules Fasih has, offered as language packs (for voices trained by the community)
                ("de", _("German: Fasih language and voices")), ("nb", _("Norwegian: Fasih language and voices")),
                ("tr", _("Turkish: Fasih language and voices")))
# voices.json's language names for the languages above that are not Arabic
FASIH_LANG_CODES = {"English": "en", "French": "fr", "German": "de", "Norwegian": "nb", "Turkish": "tr"}


def _fasih_lang_code(voice):
	"""The language of one of voices.json's voices: "ar" for an Arabic or bilingual voice, or one without a language."""
	lang = str(voice.get("language") or "Arabic")
	return next((c for name, c in FASIH_LANG_CODES.items() if lang.startswith(name)), "ar")


def _fasih_groups(voices):
	"""voices.json's voices as languages of the download window, Arabic first. Bilingual voices (ArabicEnglish)
	are Arabic, and so is a voice without a language (voices.json from before 2.2)."""
	found = {}
	for v in voices:
		found.setdefault(_fasih_lang_code(v), []).append(v)
	return [{"lang2code": code, "name": label, "fasih": True, "voices": found[code]} for code, label in FASIH_GROUPS if code in found]


VOICES_RELEASE_API = "https://api.github.com/repos/riadassoum/Fasih/releases/tags/voices"


def _add_downloads(voices, release):
	"""3.1: how often each voice was downloaded and when it was published, which GitHub tells everyone about a release's
	files: kept in the voice as "downloads" and "published"."""
	found = {str(a.get("name", "")).casefold(): a for a in release.get("assets", [])}
	for v in voices:
		a = found.get(str(v.get("dataUrl", "")).rsplit("/", 1)[-1].casefold())
		if a and isinstance(a.get("download_count"), int):
			v["downloads"] = a["download_count"]
			v["published"] = str(a.get("created_at") or "")


def _filter_voices(voices, gender="", quality=""):
	"""3.1: the voices of this gender and quality ("" for any). A language pack is not a voice: shown only without a filter."""
	return [v for v in voices if (not gender and not quality) or v.get("kind") != "language"
	        and (not gender or v.get("gender") == gender)
	        and (not quality or (v.get("quality") or "compact") == quality)]


def _sort_voices(voices, order="name"):
	"""By name, or by "downloads" or "published" (the highest first) or "size" (the smallest first), then by name."""
	voices = sorted(voices, key=lambda v: str(v.get("name", "")).casefold())
	if order in ("downloads", "published"):
		empty = -1 if order == "downloads" else ""
		return sorted(voices, key=lambda v: v.get(order, empty), reverse=True)
	if order == "size":
		return sorted(voices, key=lambda v: v.get("size") or float("inf"))
	return voices


def _safe_id(x):
	"""2.22: a catalogue id goes into the add-on's name, and so into the folder it is installed in: only letters, digits,
	dot, dash and underscore are kept, and never two dots in a row, whatever the catalogue says."""
	return re.sub(r"\.{2,}", "_", re.sub(r"[^A-Za-z0-9._-]", "_", str(x))) or "_"


def _size(n):
	if n is None:
		return _("unknown")
	for unit in (_("bytes"), _("KB"), _("MB"), _("GB")):
		if n < 1024 or unit == _("GB"):
			return ("%d %s" % (n, unit)) if unit == _("bytes") else ("%.1f %s" % (n, unit))
		n /= 1024.0


def _duration(seconds):
	if seconds is None:
		return _("unknown")
	seconds = int(seconds + 0.5)
	m, s = divmod(seconds, 60)
	h, m = divmod(m, 60)
	return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


# 2.23: what a downloaded voice or language may hold. RHVoice's catalogue is served by a third party and its zips are
# installed as NVDA add-ons, which may run Python: a member that is code, or that would land outside the folder, is
# refused, and so is a zip that unpacks to more than MAX_UNPACKED bytes
MAX_UNPACKED = 3 * 1024 ** 3
MAX_DOWNLOAD = 2 * 1024 ** 3
_CODE_EXT = (".py", ".pyc", ".pyo", ".pyw", ".pyd", ".dll", ".exe", ".so", ".dylib", ".bat", ".cmd", ".ps1", ".vbs",
             ".js", ".lnk", ".manifest")


def _check_data_zip(z):
	total = 0
	for info in z.infolist():
		n = info.filename.replace("\\", "/")
		parts = [x for x in n.split("/") if x]
		if n.startswith("/") or ":" in n or ".." in parts:
			raise _Damaged()
		if not n.endswith("/") and n.lower().endswith(_CODE_EXT):
			raise _Damaged()
		total += info.file_size
		if total > MAX_UNPACKED:
			raise _Damaged()


class VoiceBundle(addonHandler.AddonBundle):
	"""A catalogue voice as an NVDA add-on (same name and version as RHVoice Voice Manager's).
	The files are downloaded first (DownloadDialog); extract() only unpacks them."""

	def __init__(self, lang, voice):
		self._installExceptions = []
		self._lang, self._voice = lang, voice
		self.files = {}   # "data" / "langdata" -> downloaded zip path
		lang_version = str(1000 * int(lang["version"]["major"]) + int(lang["version"]["minor"]))
		voice_version = "%s.%s" % (voice["version"]["major"], voice["version"]["minor"])
		self._conf = ConfigObj(configspec=addonHandler.AddonManifest.configspec, encoding="utf-8", default_encoding="utf-8")
		self._conf["name"] = "RHVoice-voice-%s-%s" % (_safe_id(lang["id"]), _safe_id(voice["id"]))
		self._conf["summary"] = "RHVoice %s, %s voice" % (voice["name"], lang["name"])
		self._conf["description"] = self._conf["summary"]
		self._conf["author"] = "Contributors to the RHVoice project"
		self._conf["version"] = "%s.%s.%s" % (voice_version, lang_version, NVDA_ADDON_BUILD_NUMBER)
		self._conf["minimumNVDAVersion"] = "2012.2.0"
		self._conf["lastTestedNVDAVersion"] = "2099.4.0"
		buf = BytesIO()
		self._conf.write(outfile=buf)
		buf.seek(0)
		self._manifest = addonHandler.AddonManifest(buf)

	@property
	def assets(self):
		return [("data", self._voice), ("langdata", self._lang)]

	def extract(self, addonPath=None):
		path = Path(self.pendingInstallPath)
		path.mkdir(parents=True, exist_ok=True)
		with open(path.joinpath(addonHandler.MANIFEST_FILENAME), "wb") as f:
			self._conf.write(outfile=f)
		for dirName, _asset in self.assets:
			with zipfile.ZipFile(self.files[dirName], "r") as z:
				_check_data_zip(z)        # 2.23: voice and language data only, never code that NVDA would run
				z.extractall(path.joinpath(dirName))

	@property
	def manifest(self):
		return self._manifest

	def __repr__(self):
		return "RHVoice %s, %s voice" % (self._voice["name"], self._lang["name"])


def _pack_members():
	"""trainer/pack_members.py: what a voice pack may contain (shared with the packer and the trainer)."""
	import importlib.util
	p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trainer", "pack_members.py")
	spec = importlib.util.spec_from_file_location("fasih_pack_members", p)
	m = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(m)
	return m


class FasihVoiceBundle(addonHandler.AddonBundle):
	"""A Fasih voice pack as an NVDA add-on (RHVoice-voice-fasih-<id>): data/ is the voice for the
	engine, variants/ the files Fasih's quality settings are built from (Fasih writes voice.data
	from them when NVDA starts)."""

	def __init__(self, voice):
		self._installExceptions = []
		self._voice = voice
		self.files = {}
		self._conf = ConfigObj(configspec=addonHandler.AddonManifest.configspec, encoding="utf-8", default_encoding="utf-8")
		self._conf["name"] = "RHVoice-voice-fasih-%s" % _safe_id(voice["id"])
		# Translators: the summary of a downloaded voice in NVDA's add-on manager; %s is the voice's name
		self._conf["summary"] = (_("Fasih %s (premium Arabic voice)") if voice.get("quality") == "premium" else _("Fasih %s (Arabic voice)")) % _localized(voice, "name")
		if voice.get("kind") == "language":
			# 2.2: a language pack (German, Norwegian, Turkish): the reading rules its voices and the trainer need
			self._conf["name"] = "RHVoice-language-fasih-%s" % _safe_id(voice["id"])
			# Translators: the summary of a downloaded language in NVDA's add-on manager; %s is the language's name
			self._conf["summary"] = _("Fasih %s language") % _localized(voice, "name")
		self._conf["description"] = _localized(voice, "description") or self._conf["summary"]
		self._conf["author"] = voice.get("author", "Riad Assoum")
		self._conf["version"] = voice["version"]
		self._conf["minimumNVDAVersion"] = "2026.1.0"
		self._conf["lastTestedNVDAVersion"] = "2099.4.0"
		buf = BytesIO()
		self._conf.write(outfile=buf)
		buf.seek(0)
		self._manifest = addonHandler.AddonManifest(buf)

	@property
	def assets(self):
		return [("pack", self._voice)]

	def extract(self, addonPath=None):
		path = Path(self.pendingInstallPath)
		path.mkdir(parents=True, exist_ok=True)
		with open(path.joinpath(addonHandler.MANIFEST_FILENAME), "wb") as f:
			self._conf.write(outfile=f)
		with zipfile.ZipFile(self.files["pack"], "r") as z:
			_pack_members().check_members(z.namelist())     # 2.2: only voice files, never a path outside the voice folder
			z.extractall(path)
		t = path.joinpath("data", "units.bin.t")
		if t.exists():
			_untranspose_units(str(t), str(path.joinpath("data", "units.bin")))
			t.unlink()
		q = path.joinpath("data", "units.bin.q")
		if q.exists():
			_unpack_vq_units(str(q), str(path.joinpath("data", "units.bin")))
			q.unlink()

	@property
	def manifest(self):
		return self._manifest

	def __repr__(self):
		return "Fasih %s" % self._voice["name"]


def _unpack_vq_units(src, dst):
	"""Premium packs carry the unit table with its fixed fields column by column and its join features as
	codebook indices (FSUQ0003, tools/make_packs.py); this writes the engine's units.bin (FSUV0003)."""
	import struct
	with open(src, "rb") as f:
		d = f.read()
	if d[:8] != b"FSUQ0003":
		raise ValueError("not a quantized unit table")
	nu, nutt, jd, nc, sr = struct.unpack_from("<IIIII", d, 8)
	D = jd + 1
	rec = 16 + nc + 2 * D
	hl = 28 + 4 * jd + 20 * nutt + (nu + 7) // 8      # the header part copied as is
	p = hl
	M, nrest = struct.unpack_from("<II", d, p)
	p += 8
	groups = []
	for _ in range(M):
		g0, gl = struct.unpack_from("<II", d, p)
		p += 8
		w = 2 * gl
		book = [d[p + i * w:p + (i + 1) * w] for i in range(256)]
		p += 256 * w
		groups.append((g0, gl, book))
	fixed = 16 + nc
	out = bytearray(hl + nu * rec + nrest * 2 * D)
	out[:8] = b"FSUV0003"
	out[8:hl] = d[8:hl]
	mv = memoryview(d)
	for j in range(fixed):
		out[hl + j:hl + nu * rec:rec] = mv[p + j * nu:p + (j + 1) * nu]
	p += fixed * nu
	ne = nu + nrest
	rbase = hl + nu * rec
	for gi, (g0, gl, book) in enumerate(groups):
		codes = d[p + gi * ne:p + (gi + 1) * ne]
		w = 2 * gl
		piece = b"".join(map(book.__getitem__, codes))   # every edge's bytes for this group
		for j in range(w):
			col = piece[j::w]
			out[hl + fixed + 2 * g0 + j:hl + nu * rec:rec] = col[:nu]
			if nrest:
				out[rbase + 2 * g0 + j::2 * D] = col[nu:]
	with open(dst + ".tmp", "wb") as f:
		f.write(out)
	os.replace(dst + ".tmp", dst)


def _lastStartFailure(plugin):
	"""Why Fasih could not start, for Report a problem: the note the driver wrote (still there when the report is made
	in the same NVDA session), else the reason the start-up notice already showed. The user's own folder is shortened
	to %USERPROFILE%, so the report holds no user name."""
	reason = ""
	try:
		with open(os.path.join(globalVars.appArgs.configPath, "Fasih-config", "load_failed.txt"), encoding="utf-8") as f:
			reason = f.read().strip()
	except OSError:
		reason = getattr(plugin, "_startFailure", "") or ""
	home = os.path.expanduser("~")
	if reason and len(home) > 3:
		reason = reason.replace(home, "%USERPROFILE%").replace(home.replace("\\", "\\\\"), "%USERPROFILE%")
	return " ".join(reason.split())[:300]


def _ui_lang():
	return (languageHandler.getLanguage() or "").split("_")[0]


def _localized(voice, key):
	"""A catalogue field in NVDA's language when voices.json has it ("description_ar", "name_ar"...),
	otherwise the English one."""
	return voice.get("%s_%s" % (key, _ui_lang())) or voice.get(key, "")


def _untranspose_units(src, dst):
	"""Premium packs carry the unit table column by column (units.bin.t), which compresses far better;
	this rebuilds the engine's row-by-row units.bin, byte for byte (lossless, a fraction of a second)."""
	import struct
	with open(src, "rb") as f:
		d = f.read()
	if d[:8] != b"FSUT0003":
		raise ValueError("not a transposed unit table")
	nu, nutt, jd, nc, sr = struct.unpack_from("<IIIII", d, 8)
	rec = 16 + nc + 2 * (jd + 1)
	h = 28 + 4 * jd + 20 * nutt + (nu + 7) // 8
	out = bytearray(len(d))
	out[:8] = b"FSUV0003"
	out[8:h] = d[8:h]
	mv = memoryview(d)
	for j in range(rec):
		out[h + j:h + nu * rec:rec] = mv[h + j * nu:h + (j + 1) * nu]
	out[h + nu * rec:] = d[h + nu * rec:]
	with open(dst + ".tmp", "wb") as f:
		f.write(out)
	os.replace(dst + ".tmp", dst)


class _Damaged(Exception):
	pass


class _Mismatch(_Damaged):
	"""3.0: the whole file came, but it is not the one the voice list describes (the list is out of date)."""


class _NoSpace(Exception):
	def __init__(self, need):
		super().__init__(need)
		self.need = need


def _plain_download_error(e):
	"""2.2: a download failure in a sentence the user can act on; the technical detail stays in the log."""
	import errno
	# 3.0: each says what to do: retrying helps a cut-off download, never a list that describes another file
	if isinstance(e, _Mismatch):
		return _("The file on the server is not the one the voice list describes, so trying again will not help. "
			"The list is probably out of date: please tell the developer (Tools > Fasih > Report a problem).")
	if isinstance(e, _NoSpace):
		return _("There is not enough free space on the disk: about {size} is needed. Free some space and try again.").format(
			size=_size(e.need))
	if isinstance(e, _Damaged):
		return _("The download was cut off or damaged. Try again.")
	if isinstance(e, OSError) and getattr(e, "errno", None) in (errno.ENOSPC, getattr(errno, "EDQUOT", -1)):
		return _("There is not enough free space on the disk.")
	if isinstance(e, (requests.ConnectionError, requests.Timeout)):
		return _("Fasih could not reach the internet. Check your connection and try again.")
	if isinstance(e, requests.HTTPError):
		code = getattr(getattr(e, "response", None), "status_code", None)
		if code in (404, 410):
			return _("The file is no longer on the server; it may have been moved or removed. Please tell the developer "
				"(Tools > Fasih > Report a problem).")
		return _("The server did not send the file. Try again later.")
	if isinstance(e, OSError):
		return _("Fasih could not write the file to its settings folder.")
	return _("Something went wrong. Try again; if it happens again, use Tools > Fasih > Report a problem.")


class _Downloader(threading.Thread):
	"""Downloads every file of a voice in turn, checking each one; the dialog reads its state."""

	def __init__(self, items, folder):
		super().__init__(daemon=True)
		self.items, self.folder = items, folder      # items: (key, url, md5 base64, sha256 hex or None)
		self.cancel = threading.Event()
		self.total = None
		self.done = 0
		self.start_time = None
		self.speed = 0.0
		self.error = None
		self.finished = False
		self.paths = {}
		self._samples = []

	def run(self):
		try:
			self.start_time = time.monotonic()
			sizes = []
			for _key, url, *_sums in self.items:
				if self.cancel.is_set():
					return
				try:
					r = requests.head(url, allow_redirects=True, timeout=TIMEOUT)
					sizes.append(int(r.headers.get("Content-Length", "0")) or None)
				except Exception:
					sizes.append(None)
			self.total = sum(sizes) if all(sizes) else None
			# 3.0: room for the download and for unpacking it (about twice its size), checked before it starts
			if self.total:
				try:
					need = int(self.total * 2.2) + 50 * 1024 * 1024
					if shutil.disk_usage(self.folder).free < need:
						raise _NoSpace(need)
				except OSError:
					pass
			for (key, url, md5, *rest), expected in zip(self.items, sizes):
				sha = rest[0] if rest else None
				if self.cancel.is_set():
					return
				path = Path(self.folder, "%s.zip" % key)
				part = Path(self.folder, "%s.zip.part" % key)
				# 2.23: a file with no hash to check is refused, an https link may not end on http, the download is capped,
				# and it is written to a .part file that becomes the zip only once its hash matched (removed otherwise)
				if not sha and not md5:
					raise _Damaged()
				digest = hashlib.md5()
				digest256 = hashlib.sha256()
				got = 0
				try:
					with requests.get(url, stream=True, timeout=TIMEOUT) as resp:
						resp.raise_for_status()
						if url.lower().startswith("https://") and not str(resp.url).lower().startswith("https://"):
							raise _Damaged()      # a secure link redirected to an insecure one
						with open(part, "wb") as f:
							for chunk in resp.iter_content(chunk_size=64 * 1024):
								if self.cancel.is_set():
									return
								if chunk:
									got += len(chunk)
									if got > MAX_DOWNLOAD:
										raise _Damaged()
									f.write(chunk)
									digest.update(chunk)
									digest256.update(chunk)
									self._progress(len(chunk))
					# 2.2: Fasih's own voices carry a SHA-256 in voices.json; RHVoice's catalogue still gives an MD5
					if (sha and digest256.hexdigest() != sha.lower()) or (md5 and digest.digest() != base64.b64decode(md5)):
						# all of it came (as long as the server said): the list describes another file
						raise _Mismatch() if expected and got == expected else _Damaged()
					os.replace(str(part), str(path))
				finally:
					try:
						part.unlink()
					except OSError:
						pass
				self.paths[key] = str(path)
		except Exception as e:
			if not self.cancel.is_set():
				log.error("Fasih: voice download failed", exc_info=True)
				self.error = _plain_download_error(e)
		finally:
			self.finished = True

	def _progress(self, n):
		self.done += n
		now = time.monotonic()
		self._samples.append((now, self.done))
		while len(self._samples) > 2 and now - self._samples[0][0] > 3.0:
			self._samples.pop(0)
		t0, d0 = self._samples[0]
		if now > t0:
			self.speed = (self.done - d0) / (now - t0)


class _SpokenProgress(object):
	"""2.22: says when a progress line is due: every ten percent, or every fifteen seconds when the percentage moves slowly
	or is not known. NVDA does not announce a progress bar or a read-only text that changes, so a long download or
	conversion was silent from start to end, and a slow one sounded like a hung one."""
	STEP = 10
	EVERY = 15.0

	def __init__(self, clock=time.monotonic, window=None, focused=None):
		self._clock = clock
		self._step = 0
		self._said = clock()
		# 2.23: progress is said only while its window is the one in front: working in another window, you are not
		# interrupted; coming back, the next line says where it is
		self._hwnd = None
		try:
			if window is not None:
				self._hwnd = int(window.GetHandle())
		except Exception:
			self._hwnd = None
		self._focused = focused or self._in_front

	def _in_front(self):
		if not self._hwnd:
			return True
		try:
			import ctypes
			u = ctypes.windll.user32
			fg = u.GetForegroundWindow()
			# the window itself, or a window of its own (a message box it opened) is in front
			return bool(fg) and (fg == self._hwnd or u.GetAncestor(fg, 3) == self._hwnd or u.GetParent(fg) == self._hwnd)
		except Exception:
			return True

	def due(self, pct=None):
		if not self._focused():
			return False
		now = self._clock()
		step = None if pct is None else int(pct) // self.STEP
		if (step is not None and step > self._step and pct < 100) or now - self._said >= self.EVERY:
			if step is not None:
				self._step = max(self._step, step)
			self._said = now
			return True
		return False


class DownloadDialog(wx.Dialog):
	"""Progress of one voice download: size, speed, time elapsed and remaining, and a Cancel button."""

	def __init__(self, parent, title, items, folder):
		super().__init__(parent, title=title)
		self.worker = _Downloader(items, folder)
		sizer = wx.BoxSizer(wx.VERTICAL)
		self.gauge = wx.Gauge(self, range=1000, size=(400, -1))
		self.gauge.SetName(_("Download progress"))     # 2.23: NVDA says what the bar is for, not only "progress bar"
		sizer.Add(self.gauge, flag=wx.EXPAND | wx.ALL, border=8)
		label = wx.StaticText(self, label=_("&Progress:"))
		sizer.Add(label, flag=wx.LEFT | wx.RIGHT, border=8)
		self.status = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP, size=(400, 100))
		sizer.Add(self.status, flag=wx.EXPAND | wx.ALL, border=8)
		self.cancelButton = wx.Button(self, wx.ID_CANCEL, _("&Cancel"))
		sizer.Add(self.cancelButton, flag=wx.ALIGN_CENTER | wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onCancel, self.cancelButton)
		self.Bind(wx.EVT_CLOSE, self.onCancel)
		self.SetSizerAndFit(sizer)
		self.timer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self.onTimer, self.timer)
		self._lastText = ""
		self._spoken = _SpokenProgress(window=self)
		self.CentreOnScreen()
		# 2.23: focus on Cancel; the status box is rewritten every half second and was read again and again
		self.cancelButton.SetFocus()

	def ShowModal(self):
		self.worker.start()
		self.timer.Start(500)
		self.onTimer(None)
		return super().ShowModal()

	def _text(self):
		w = self.worker
		elapsed = time.monotonic() - w.start_time if w.start_time else 0.0
		remaining = None
		if w.total and w.speed > 0:
			remaining = max(w.total - w.done, 0) / w.speed
		lines = [
			_("Downloaded: {done} of {total}").format(done=_size(w.done), total=_size(w.total)),
			_("Speed: {speed}/s").format(speed=_size(int(w.speed))),
			_("Time elapsed: {t}").format(t=_duration(elapsed)),
			_("Time remaining: {t}").format(t=_duration(remaining)),
		]
		if w.total:
			lines.insert(0, _("{pct}% complete").format(pct=int(100 * w.done / w.total)))
		return "\n".join(lines)

	def onTimer(self, evt):
		w = self.worker
		if w.total:
			self.gauge.SetValue(min(1000, int(1000 * w.done / w.total)))
		else:
			self.gauge.Pulse()
		text = self._text()
		if text != self._lastText:
			pos = self.status.GetInsertionPoint()
			self.status.ChangeValue(text)
			self.status.SetInsertionPoint(min(pos, len(text)))
			self._lastText = text
		pct = int(100 * w.done / w.total) if w.total else None
		if not w.finished and evt is not None and self._spoken.due(pct):
			ui.message(self._spoken_line(pct))
		if w.finished:
			self.timer.Stop()
			self.EndModal(wx.ID_OK if not w.error and not w.cancel.is_set() else wx.ID_ABORT if w.error else wx.ID_CANCEL)

	def _spoken_line(self, pct):
		w = self.worker
		if pct is None:
			return _("{done} downloaded").format(done=_size(w.done))
		if w.speed > 0:
			return _("{pct}% downloaded, {t} left").format(pct=pct, t=_duration(max(w.total - w.done, 0) / w.speed))
		return _("{pct}% downloaded").format(pct=pct)

	def onCancel(self, evt):
		# the dialog closes at once; the worker stops at its next check (or when the network gives
		# up, at most TIMEOUT later) and its files are removed then (see VoicesDialog.onInstall)
		self.worker.cancel.set()
		self.timer.Stop()
		if self.IsModal():
			self.EndModal(wx.ID_CANCEL)


def _installed_version(bundle):
	try:
		return addonHandler.Addon(bundle.installPath).version
	except Exception:
		return None


def _newer(available, installed):
	"""True when the catalogue offers a newer version than the one installed."""
	def key(v):
		k = [int(x) if x.isdigit() else 0 for x in str(v).replace("-", ".").split(".")]
		while len(k) > 1 and k[-1] == 0:
			k.pop()              # 2.22: 1.3.0 is the same version as 1.3, not newer
		return tuple(k)
	try:
		return bool(installed) and key(available) > key(installed)
	except Exception:
		return False


def _sample(bundle):
	"""A short recording of a Fasih voice: a copy shipped with an older add-on (samples/<Name>.wav), or, from 2.23, the
	sample online next to the voice's pack (sampleUrl in voices.json)."""
	if not isinstance(bundle, FasihVoiceBundle):
		return None
	import os
	path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples", bundle._voice.get("name", "") + ".wav")
	if os.path.isfile(path):
		return path
	# 2.23: every voice's recording is online, next to its pack
	url = bundle._voice.get("sampleUrl")
	return url if url and url.startswith("https://") else None


MAX_SAMPLE = 8 * 1024 * 1024


def _play_sample(path):
	"""Plays a bundled sample, or fetches an online one (cached in the temp folder) and plays it."""
	import nvwave, os, tempfile, threading
	if not path.startswith("https://"):
		nvwave.playWaveFile(path, asynchronous=True)
		return
	# 2.23: cached in Fasih's own folder of the NVDA settings, not under a guessable name in the shared temp folder,
	# and read with a size cap (a sample is a few hundred KB)
	try:
		import globalVars
		base = os.path.join(globalVars.appArgs.configPath, "Fasih-config", "samples")
		os.makedirs(base, exist_ok=True)
	except Exception:
		base = tempfile.mkdtemp(prefix="fasih-sample-")
	cache = os.path.join(base, "%s.wav" % hashlib.sha256(path.encode("utf-8")).hexdigest()[:16])

	def run():
		try:
			if not os.path.isfile(cache):
				import urllib.request
				req = urllib.request.Request(path, headers={"User-Agent": "Fasih NVDA add-on"})
				with urllib.request.urlopen(req, timeout=20) as r:
					data = r.read(MAX_SAMPLE + 1)
				if len(data) > MAX_SAMPLE or data[:4] != b"RIFF":
					raise ValueError("not a WAV file")
				with open(cache + ".tmp", "wb") as f:
					f.write(data)
				os.replace(cache + ".tmp", cache)
			nvwave.playWaveFile(cache, asynchronous=True)
		except Exception:
			log.error("Fasih: could not fetch the online sample", exc_info=True)
			wx.CallAfter(ui.message, _("The sample could not be downloaded. Check your internet connection."))
	threading.Thread(target=run, daemon=True).start()


class SaveFormatDialog(wx.Dialog):
	"""How to save voices: voice packs or ready add-ons."""

	def __init__(self, parent, fasih):
		super().__init__(parent, title=_("Save voices"))
		s = wx.BoxSizer(wx.VERTICAL)
		self.pack = wx.RadioButton(self, label=_("Voice &pack (.zip): install it with Tools > Fasih > Install a voice from a file, or share it"), style=wx.RB_GROUP)
		self.addon = wx.RadioButton(self, label=_("Ready &add-on (.nvda-addon): installs by opening it, like any NVDA add-on"))
		for c in (self.pack, self.addon):
			s.Add(c, flag=wx.ALL, border=8)
		if not fasih:
			self.addon.SetValue(True)
			self.pack.Disable()            # RHVoice's own voices come only as add-ons (their language goes with them)
		s.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), flag=wx.ALL | wx.ALIGN_CENTER, border=8)
		self.SetSizerAndFit(s)
		self.CentreOnScreen()


def _extract_to(bundle, dest):
	"""bundle.extract() into dest instead of NVDA's pending-install folder."""
	cls = type(bundle)
	shim = type("At", (cls,), {"pendingInstallPath": property(lambda self: dest)})
	bundle.__class__ = shim
	try:
		bundle.extract()
	finally:
		bundle.__class__ = cls


def _package(bundle, folder, dest, as_addon):
	"""A voice folder (an add-on's files) -> dest/NAME.nvda-addon, or dest/Fasih-voice-NAME.zip (the pack layout)."""
	voice = bundle._voice
	safe = re.sub(r"[^\w.-]+", "-", voice["name"]).strip("-")
	if as_addon or not isinstance(bundle, FasihVoiceBundle):
		out = os.path.join(dest, "%s-%s.nvda-addon" % (bundle._conf["name"], bundle._conf["version"]))
		names = None
	else:
		out = os.path.join(dest, "Fasih-voice-%s.zip" % safe)
		names = ("data", "variants")
	tmp = out + ".part"
	with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
		has_variants = os.path.isfile(os.path.join(folder, "variants", "base.data"))
		for root, dirs, files in os.walk(folder):
			rel = os.path.relpath(root, folder).replace("\\", "/")
			top = rel.split("/")[0]
			if names and top not in names:
				continue
			for f in files:
				r = (f if rel == "." else rel + "/" + f)
				if names and rel == "." :
					continue
				# the compact voice's voice.data is written from variants/ when NVDA starts: not needed in the file
				if has_variants and r.startswith("data/24000/voice.data"):
					continue
				z.write(os.path.join(root, f), r, compress_type=zipfile.ZIP_STORED if f == "audio.opa" else zipfile.ZIP_DEFLATED)
		if names:
			meta = {k: voice.get(k, "") for k in ("id", "name", "name_ar", "gender", "quality", "version", "author",
				"description", "description_ar", "source", "license")}
			meta["language"] = "Arabic"
			info = os.path.join(folder, "data", "voice.info")
			if os.path.isfile(info):
				meta["language"] = _voice_info(open(info, encoding="utf-8").read()).get("language", "Arabic")
			z.writestr("fasih-voice.json", json.dumps(meta, ensure_ascii=False, indent=1))
	os.replace(tmp, out)
	return out


def _own_voices():
	"""3.2: every Fasih voice on this computer, compact or premium, wherever it came from (with Fasih, downloaded, from a
	file or trained here): [{"voice": what its pack says about it, "data": folder, "variants": folder}], by name."""
	found = []

	def add(vid, data, variants, manifest=None, folder=None):
		try:
			with open(os.path.join(data, "voice.info"), encoding="utf-8") as f:
				info = _voice_info(f.read())
		except (OSError, UnicodeDecodeError):
			return                     # not a voice (a language pack), or a damaged one
		get = lambda key: str((manifest or {}).get(key) or "")
		premium = os.path.isfile(os.path.join(data, "units.bin"))
		voice = {"id": vid, "name": info.get("name") or vid, "gender": info.get("gender", "male"),
			"quality": "premium" if premium else "compact", "version": get("version") or "1.0", "author": get("author") or "Riad Assoum",
			"description": get("description"), "language": info.get("language", "Arabic")}
		try:                          # a voice installed from a file keeps what its maker wrote
			with open(os.path.join(folder or "", "fasih-voice.json"), encoding="utf-8") as f:
				voice.update((k, v) for k, v in json.load(f).items() if v and k != "id")
		except (OSError, ValueError, AttributeError):
			pass
		found.append({"voice": voice, "data": data, "variants": variants})

	for addon in addonHandler.getRunningAddons():
		if addon.name == "fasih":
			root = os.path.join(addon.path, "synthDrivers", "fasih", "data")
			try:
				names = sorted(os.listdir(os.path.join(root, "variants")))        # not Bdl, which is RHVoice's
			except OSError:
				names = []
			for n in names:
				add(_safe_id(n.lower()), os.path.join(root, "voices", n), os.path.join(root, "variants", n))
		elif addon.name.lower().startswith("rhvoice-voice-fasih-"):
			add(addon.name[len("RHVoice-voice-fasih-"):], os.path.join(addon.path, "data"), os.path.join(addon.path, "variants"),
				addon.manifest, addon.path)
	return sorted(found, key=lambda v: str(v["voice"]["name"]).casefold())


def _export_name(voice, as_addon):
	if as_addon:
		return "RHVoice-voice-fasih-%s-%s.nvda-addon" % (_safe_id(voice["id"]), re.sub(r"[^\w.-]+", "-", str(voice["version"])))
	return "Fasih-voice-%s.zip" % (re.sub(r"[^\w.-]+", "-", voice["name"]).strip("-") or _safe_id(voice["id"]))


def _export_voice(entry, out, as_addon, cancelled=lambda: False):
	"""Writes one of _own_voices() to the file `out`, as a voice pack or a ready add-on. False when cancelled. The file
	appears only once it is whole."""
	voice, members = entry["voice"], []
	unsafe = _pack_members().unsafe_member
	compact = os.path.isfile(os.path.join(entry["variants"], "base.data"))
	for top in ("data", "variants"):
		for root, dirs, files in os.walk(entry[top]):
			for f in sorted(files):
				full = os.path.join(root, f)
				name = top + "/" + os.path.relpath(full, entry[top]).replace("\\", "/")
				# what Fasih writes itself when NVDA starts stays out: voice.data (made from variants/) and the settings it was made with
				if compact and (name.startswith("data/24000/voice.data") or name == "variants/quality.txt"):
					continue
				if f.endswith((".pyc", ".tmp", ".new", ".unpruned")) or unsafe(name):
					continue
				members.append((full, name))
	tmp = out + ".part"
	try:
		with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
			if as_addon:
				buf = BytesIO()
				FasihVoiceBundle(voice)._conf.write(outfile=buf)
				z.writestr(addonHandler.MANIFEST_FILENAME, buf.getvalue())
			z.writestr("fasih-voice.json", json.dumps(voice, ensure_ascii=False, indent=1))
			for full, name in members:
				info = zipfile.ZipInfo.from_file(full, name, strict_timestamps=False)
				info.compress_type = zipfile.ZIP_STORED if name.endswith("audio.opa") else zipfile.ZIP_DEFLATED
				with open(full, "rb") as src, z.open(info, "w") as dst:
					while True:
						if cancelled():
							return False
						block = src.read(1024 * 1024)
						if not block:
							break
						dst.write(block)
		os.replace(tmp, out)
		return True
	finally:
		try:
			os.remove(tmp)
		except OSError:
			pass


class ExportVoicesDialog(wx.Dialog):
	"""3.2: any Fasih voice on this computer saved as a voice pack or an add-on, where the user chooses, whether or not the
	voice can be downloaded."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Export voices"))
		self.voices = _own_voices()
		self.worker, self._cancel = None, threading.Event()
		s = wx.BoxSizer(wx.VERTICAL)
		s.Add(wx.StaticText(self, label=_("&Voices (Space checks one; with none checked, the current one is exported):")), flag=wx.LEFT | wx.TOP, border=8)
		self.list = wx.CheckListBox(self, size=(520, 220), choices=[self._label(v["voice"]) for v in self.voices])
		if self.voices:
			self.list.SetSelection(0)
		self.list.Bind(wx.EVT_CHECKLISTBOX, self.onCheck)
		s.Add(self.list, 1, wx.EXPAND | wx.ALL, 8)
		self.format = wx.RadioBox(self, label=_("Export as"), majorDimension=1, style=wx.RA_SPECIFY_COLS, choices=[
			_("Voice pack (.zip): Tools > Fasih > Install a voice from a file installs it"),
			_("Ready add-on (.nvda-addon): installs by opening it, like any NVDA add-on")])
		s.Add(self.format, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.exportButton = wx.Button(self, label=_("&Export..."))
		self.exportButton.Bind(wx.EVT_BUTTON, self.onExport)
		self.exportButton.Enable(bool(self.voices))
		self.exportButton.SetDefault()
		self.closeButton = wx.Button(self, wx.ID_CANCEL, label=_("Close"))
		self.closeButton.Bind(wx.EVT_BUTTON, self.onClose)
		row.Add(self.exportButton, 0, wx.ALL, 8)
		row.Add(self.closeButton, 0, wx.ALL, 8)
		s.Add(row, 0, wx.ALIGN_CENTER)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		self.SetSizerAndFit(s)
		self.CentreOnScreen()
		self.list.SetFocus()

	@staticmethod
	def _label(voice):
		name = _localized(voice, "name")
		return name if "premium" in str(voice["name"]).casefold() else _("{name}, {quality}").format(name=name,
			quality=_("premium") if voice["quality"] == "premium" else _("compact"))

	def onCheck(self, evt):
		i = evt.GetInt()
		self.list.SetSelection(i)
		ui.message(_("checked") if self.list.IsChecked(i) else _("not checked"))

	def onExport(self, evt):
		if self.worker is not None:
			return
		chosen = [v for i, v in enumerate(self.voices) if self.list.IsChecked(i)]
		if not chosen and self.list.GetSelection() >= 0:
			chosen = [self.voices[self.list.GetSelection()]]
		if not chosen:
			return
		as_addon = self.format.GetSelection() == 1
		if len(chosen) == 1:
			ext = ".nvda-addon" if as_addon else ".zip"
			with wx.FileDialog(self, _("Where to save the voice"), defaultFile=_export_name(chosen[0]["voice"], as_addon),
					wildcard=(_("NVDA add-ons") if as_addon else _("Voice packs")) + " (*%s)|*%s" % (ext, ext),
					style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as d:
				if d.ShowModal() != wx.ID_OK:
					return
				path = d.GetPath()
			if not path.lower().endswith(ext):
				path += ext
				if os.path.exists(path) and not self._replace([path]):
					return
			jobs = [(chosen[0], path)]
		else:
			with wx.DirDialog(self, _("Folder to save the voices in")) as d:
				if d.ShowModal() != wx.ID_OK:
					return
				jobs = [(v, os.path.join(d.GetPath(), _export_name(v["voice"], as_addon))) for v in chosen]
			there = [p for _v, p in jobs if os.path.exists(p)]
			if there and not self._replace(there):
				return
		self._cancel.clear()
		self.exportButton.Disable()
		self.closeButton.SetLabel(_("Cancel"))
		ui.message(_("Exporting..."))
		self.worker = threading.Thread(target=self._run, args=(jobs, as_addon), daemon=True)
		self.worker.start()

	def _replace(self, paths):
		return messageBox(_("Already there:\n{files}\n\nReplace?").format(files="\n".join(os.path.basename(p) for p in paths)),
			_("Export voices"), wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES

	def _run(self, jobs, as_addon):
		saved, failed = [], []
		for n, (entry, path) in enumerate(jobs, 1):
			if self._cancel.is_set():
				break
			if len(jobs) > 1:
				wx.CallAfter(ui.message, "%s (%d/%d)" % (_localized(entry["voice"], "name"), n, len(jobs)))
			try:
				if _export_voice(entry, path, as_addon, self._cancel.is_set):
					saved.append(path)
			except Exception as e:
				log.error("Fasih: exporting a voice failed", exc_info=True)
				failed.append(_("{voice} could not be saved: {error}").format(voice=_localized(entry["voice"], "name"), error=e))
		wx.CallAfter(self._done, saved, failed)

	def _done(self, saved, failed):
		self.worker = None
		if self._cancel.is_set():
			ui.message(_("Export cancelled"))
		self.exportButton.Enable()
		self.closeButton.SetLabel(_("Close"))
		if failed:
			messageBox("\n".join(failed), _("Error"), wx.OK | wx.ICON_ERROR, self)
		if saved:
			messageBox(_("Saved in {folder}:\n{files}").format(folder=os.path.dirname(saved[0]), files="\n".join(os.path.basename(f) for f in saved)),
				_("Voices saved"), wx.OK | wx.ICON_INFORMATION, self)
		self.list.SetFocus()

	def onClose(self, evt):
		if self.worker is not None:
			self._cancel.set()         # the window stays open until the half-written file is gone
			return
		self.Destroy()


class VoicesDialog(wx.Dialog):
	"""Languages and voices of the RHVoice catalogue, with Install and Remove."""

	def __init__(self, parent, pkgData):
		super().__init__(parent, title=_("Fasih: download voices"))
		self.pkgData = pkgData
		self.restart = False
		langs = pkgData.get("languages", [])
		# 2.2: the dialog opens on Fasih's own voices, whatever NVDA's language (it opened on the voices of NVDA's language)
		# Fasih's voices in NVDA's language when Fasih has some (English, French), else Fasih's Arabic voices
		ui_lang = (languageHandler.getLanguage() or "").split("_")[0]
		defIndex = next((i for i, l in enumerate(langs) if l.get("fasih") and l.get("lang2code") == ui_lang), None)
		if defIndex is None:
			defIndex = 0 if langs and langs[0].get("fasih") else next((i for i, l in enumerate(langs) if l.get("lang2code") == "en"), 0)
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(wx.StaticText(self, label=_("&Language:")), flag=wx.LEFT | wx.TOP, border=8)
		self.langChoice = wx.Choice(self, choices=[(l["name"] if l.get("fasih") else LANG_LABELS.get(l.get("lang2code"), l.get("name", "?"))) for l in langs])
		self.langChoice.SetSelection(defIndex)
		self.langChoice.Bind(wx.EVT_CHOICE, lambda e: self.onLanguage())
		sizer.Add(self.langChoice, flag=wx.EXPAND | wx.ALL, border=8)
		# 3.1: filters by gender, quality and status, and the order of the list
		self.checkedIds = set()       # voices checked by the user, checked again when a filter shows them again
		self.filling = False
		self.countTimer = None
		box = wx.StaticBoxSizer(wx.HORIZONTAL, self, _("Filter by"))
		def choice(label, options, parent, row):
			col = wx.BoxSizer(wx.VERTICAL)
			col.Add(wx.StaticText(parent, label=label), flag=wx.LEFT, border=4)
			c = wx.Choice(parent, choices=[text for _key, text in options])
			c.keys = [key for key, _text in options]
			c.SetSelection(0)
			c.Bind(wx.EVT_CHOICE, self.onFilter)
			col.Add(c, flag=wx.EXPAND | wx.ALL, border=4)
			row.Add(col, proportion=1)
			return c
		self.genderChoice = choice(_("&Gender:"), [("", _("Any gender")), ("male", _("Male voices")), ("female", _("Female voices"))], box.GetStaticBox(), box)
		self.qualityChoice = choice(_("&Quality:"), [("", _("Any quality")), ("premium", _("Premium voices")), ("compact", _("Compact voices"))], box.GetStaticBox(), box)
		self.statusChoice = choice(_("Voice s&tatus:"), [("", _("Any status")), ("absent", _("Not installed")), ("installed", _("Installed")), ("update", _("Update available"))], box.GetStaticBox(), box)
		sizer.Add(box, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=8)
		orders = [("name", _("Name"))]
		if any("downloads" in v for l in langs if l.get("fasih") for v in l.get("voices", [])):
			orders += [("downloads", _("Most downloaded")), ("published", _("Newest"))]
		orders.append(("size", _("Smallest download")))
		self.sortChoice = choice(_("Sort &by:"), orders, self, sizer)
		sizer.Add(wx.StaticText(self, label=_("&Voices:")), flag=wx.LEFT, border=8)
		self.voiceList = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, size=(540, 220))
		# 2.1: Space checks or unchecks a voice; Install, Remove and Save act on all the checked voices
		# (or on the current one when none is checked)
		try:
			self.voiceList.EnableCheckBoxes(True)
			self.voiceList.Bind(wx.EVT_LIST_ITEM_CHECKED, self.onChecked)
			self.voiceList.Bind(wx.EVT_LIST_ITEM_UNCHECKED, self.onChecked)
		except Exception:
			pass
		for label, width in ((_("Name"), 170), (_("Status"), 120), (_("Version"), 60), (_("Download size"), 90), (_("Downloads"), 80)):
			self.voiceList.AppendColumn(label, width=width)
		self.voiceList.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.updateButtons())
		sizer.Add(self.voiceList, flag=wx.EXPAND | wx.ALL, border=8)
		sizer.Add(wx.StaticText(self, label=_("&Description:")), flag=wx.LEFT, border=8)
		self.descriptionBox = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(480, 70))
		sizer.Add(self.descriptionBox, flag=wx.EXPAND | wx.ALL, border=8)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.installButton = wx.Button(self, label=_("&Install"))
		self.removeButton = wx.Button(self, label=_("&Remove"))
		self.listenButton = wx.Button(self, label=_("&Listen"))
		self.saveButton = wx.Button(self, label=_("&Save to a folder..."))
		closeButton = wx.Button(self, wx.ID_CLOSE, _("Cl&ose"))
		for b in (self.installButton, self.removeButton, self.listenButton, self.saveButton, closeButton):
			buttons.Add(b, flag=wx.ALL, border=4)
		sizer.Add(buttons, flag=wx.ALIGN_CENTER | wx.ALL, border=4)
		self.installButton.Bind(wx.EVT_BUTTON, self.onInstall)
		self.removeButton.Bind(wx.EVT_BUTTON, self.onRemove)
		self.listenButton.Bind(wx.EVT_BUTTON, self.onListen)
		self.saveButton.Bind(wx.EVT_BUTTON, self.onSave)
		closeButton.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self.Bind(wx.EVT_CLOSE, self.onClose)
		self.SetEscapeId(wx.ID_CLOSE)
		self.SetSizerAndFit(sizer)
		self.refresh()
		self.CentreOnScreen()
		self.langChoice.SetFocus()          # 2.2: the Language box first, so the user knows which list is shown

	def lang(self):
		return self.pkgData["languages"][self.langChoice.GetSelection()]

	def onLanguage(self):
		self.checkedIds.clear()
		self.refresh()

	def onFilter(self, evt):
		for i, b in enumerate(self.bundles):
			(self.checkedIds.add if self.voiceList.IsItemChecked(i) else self.checkedIds.discard)(b._voice.get("id"))
		_i, b = self.selected()
		if evt.GetEventObject() is self.sortChoice:
			self.refresh(keep=True)                 # a new order: back to its first voice
		else:
			self.refresh(b, keep=True)
			if self.countTimer is not None:
				self.countTimer.Stop()              # moving quickly through the choices: only the last count is said
			self.countTimer = wx.CallLater(300, self._sayCount)       # after NVDA has read the choice itself

	def _sayCount(self):
		if self:                          # the window may have been closed meanwhile
			import ui
			ui.message(_("Voices: {n}").format(n=len(self.bundles)) if self.bundles else _("No voices match these filters."))

	def onChecked(self, evt):
		if not self.filling:
			self.updateButtons()

	def _hasStatus(self, b, wanted):
		if wanted == "absent":
			return not b.isInstalled
		if wanted == "installed":
			return b.isInstalled
		if wanted == "update":
			return b.isInstalled and not b.requiresRestart and _newer(b.version, _installed_version(b))
		return True

	def refresh(self, select=None, keep=False):
		"""Fills the list and goes to the voice of the bundle select, else to the first. keep: voices checked before stay so."""
		lang = self.lang()
		fasih = bool(lang.get("fasih"))
		key = lambda c: c.keys[c.GetSelection()]
		for c in (self.genderChoice, self.qualityChoice, self.sortChoice):
			c.Enable(fasih)               # RHVoice's own catalogue gives neither gender, quality nor size
		if not keep:
			self.checkedIds.clear()
		# 2.1: alphabetical unless another order is chosen (a premium voice right after its compact one)
		voices = _sort_voices(lang.get("voices", []), key(self.sortChoice) if fasih else "name")
		# every voice and pack of the language, shown or not: Install finds the language pack a voice needs among them
		self.allBundles = [FasihVoiceBundle(v) if fasih else VoiceBundle(lang, v) for v in voices]
		shown = {id(v) for v in (_filter_voices(voices, key(self.genderChoice), key(self.qualityChoice)) if fasih else voices)}
		status_wanted = key(self.statusChoice)
		self.filling = True
		self.voiceList.DeleteAllItems()
		self.bundles = [b for b in self.allBundles if id(b._voice) in shown and self._hasStatus(b, status_wanted)]
		for b in self.bundles:
			voice = b._voice
			if b.isInstalled:
				status = _("Will be removed after restart") if b.isPendingRemove else _("Installed")
				if not b.isPendingRemove and not b.isPendingInstall and _newer(b.version, _installed_version(b)):
					status = _("Update available")
			else:
				status = _("Will be installed after restart") if b.isPendingInstall else _("Not installed")
			label = voice["name"]
			if lang.get("fasih") and voice.get("kind") == "language":
				# Translators: a language pack in the download window; %s is the language's name
				label = _("%s language (needed by its voices and to train one)") % _localized(voice, "name")
			elif lang.get("fasih"):
				label = "%s (%s, %s)" % (_localized(voice, "name"),
					_("premium") if voice.get("quality") == "premium" else _("compact"),
					_("female") if voice.get("gender") == "female" else _("male"))
			self.voiceList.Append((label, status, b.version, _size(voice["size"]) if voice.get("size") else "",
				str(voice["downloads"]) if "downloads" in voice else ""))
			if voice.get("id") in self.checkedIds:
				self.voiceList.CheckItem(self.voiceList.GetItemCount() - 1)
		self.filling = False
		if self.bundles:
			wanted = select._voice.get("id") if select is not None else None
			i = next((i for i, b in enumerate(self.bundles) if b._voice.get("id") == wanted), 0)
			self.voiceList.Select(i)
			self.voiceList.Focus(i)
		self.updateButtons()

	def selected(self):
		i = self.voiceList.GetFirstSelected()
		return (i, self.bundles[i]) if 0 <= i < len(self.bundles) else (None, None)

	def targets(self):
		"""The checked voices, or the current one when none is checked."""
		try:
			checked = [(i, b) for i, b in enumerate(self.bundles) if self.voiceList.IsItemChecked(i)]
		except Exception:
			checked = []
		if checked:
			return checked
		i, b = self.selected()
		return [(i, b)] if b is not None else []

	def _installable(self, b):
		return not b.requiresRestart and (not b.isInstalled or _newer(b.version, _installed_version(b)))

	def updateButtons(self):
		_i, b = self.selected()
		voice = getattr(b, "_voice", None) if b else None
		self.descriptionBox.SetValue(_localized(voice, "description") if voice else "" if self.bundles else _("No voices match these filters."))
		pending = b is None or b.requiresRestart
		update = bool(b) and b.isInstalled and not pending and _newer(b.version, _installed_version(b))
		self.installButton.SetLabel(_("&Update") if update else _("&Install"))
		targets = [t for _j, t in self.targets()]
		self.installButton.Enable(any(self._installable(t) for t in targets))
		self.removeButton.Enable(any(not t.requiresRestart and t.isInstalled for t in targets))
		self.saveButton.Enable(bool(targets))
		self.listenButton.Enable(bool(b) and _sample(b) is not None)

	def onListen(self, evt):
		_i, b = self.selected()
		path = _sample(b) if b else None
		if path:
			try:
				_play_sample(path)
			except Exception:
				log.error("Fasih: could not play the sample", exc_info=True)

	def onInstall(self, evt):
		todo = [(i, b) for i, b in self.targets() if self._installable(b)]
		# 2.2: a voice in a language Fasih offers as a pack (German, Norwegian, Turkish) needs that language: it comes along
		packs = [(j, b) for j, b in enumerate(self.allBundles) if isinstance(b, FasihVoiceBundle) and b._voice.get("kind") == "language"]
		if any(b._voice.get("kind") != "language" for _i, b in todo):
			for j, p in packs:
				if not p.isInstalled and not p.isPendingInstall and all(p is not b for _i, b in todo):
					todo.insert(0, (j, p))
		if not todo:
			return
		# 2.22: Install names what it is about to download and asks first, as Remove does: it acts on every checked
		# voice (or the current one when none is checked), and a voice checked by accident was downloaded too
		names = ", ".join(b._voice["name"] for _i, b in todo)
		try:
			size = sum(int(b._voice.get("size") or 0) for _i, b in todo)
		except Exception:
			size = 0
		try:
			checked = any(self.voiceList.IsItemChecked(i) for i in range(len(self.bundles)))
		except Exception:
			checked = False
		ask = (_("Install the checked voices: {voices}?") if checked else _("Install {voices}?")).format(voices=names)
		if size:
			ask += " " + _("About {size} to download.").format(size=_size(size))
		ask += " " + _("They will be available after NVDA restarts.")
		if messageBox(ask, _("Install voices"), style=wx.YES_NO | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		done = []
		for n, (i, bundle) in enumerate(todo, 1):
			res = self._installOne(bundle, n, len(todo))
			if res is None:
				break                      # cancelled: the rest is not installed
			if res:
				done.append(bundle._voice["name"])
		if done:
			self.restart = True
			# Fasih's main voice is an Arabic one: an English or French Fasih voice (Arthur, Gilles Premium...) is a
			# voice for other languages, never offered as the voice Fasih speaks with
			arabic = [b for _i, b in todo if isinstance(b, FasihVoiceBundle) and b._voice.get("kind") != "language"
			          and b._voice["name"] in done and _fasih_lang_code(b._voice) == "ar"]
			if len(done) == 1 and arabic:
				# 2.2: one new Fasih voice: offered at once, with the restart it needs
				profile = done[0]
				if messageBox(_("{voice} is installed. Restart NVDA now and speak with {voice}?").format(voice=profile), _("Voices installed"),
				              style=wx.YES_NO | wx.ICON_QUESTION, parent=self) == wx.YES:
					try:
						import config
						config.conf["speech"]["fasih"]["voice"] = profile
						config.conf.save()
					except Exception:
						log.error("Fasih: choosing the new voice", exc_info=True)
					import core
					core.restart()
					return
			else:
				msg = (_("Installed: {voices}. They will be available after NVDA restarts, among Fasih's voices.") if arabic
					else _("Installed: {voices}. They will be available after NVDA restarts, as secondary voices in Fasih."))
				messageBox(msg.format(voices=", ".join(done)), _("Voices installed"), style=wx.OK | wx.ICON_INFORMATION, parent=self)
		self.refresh(todo[0][1])
		self.voiceList.SetFocus()

	def _download(self, bundle, n=1, total=1):
		"""Downloads a voice's files into a new folder: (folder, ok); ok is None when cancelled."""
		base = Path(globalVars.appArgs.configPath, "Fasih-config", "downloads")
		try:          # 2.2: a read-only or full settings folder is said, not a silent Install button
			base.mkdir(parents=True, exist_ok=True)
			folder = Path(tempfile.mkdtemp(dir=str(base)))     # one folder per download
		except OSError:
			log.error("Fasih: no folder for a download", exc_info=True)
			messageBox(_("Fasih could not write to its settings folder. Check that the disk is not full, then try again."),
				_("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
			return None, False
		items = [(key, asset["dataUrl"], asset.get("dataMd5"), asset.get("dataSha256")) for key, asset in bundle.assets]
		title = _("Downloading {voice}").format(voice=bundle._voice["name"])
		if total > 1:
			title += " (%d/%d)" % (n, total)
		dlg = DownloadDialog(self, title, items, folder)
		result = dlg.ShowModal()
		worker = dlg.worker
		error = worker.error
		bundle.files = dict(worker.paths)
		dlg.Destroy()
		if result == wx.ID_CANCEL:
			def cleanup():
				worker.join(60)
				shutil.rmtree(folder, ignore_errors=True)
			threading.Thread(target=cleanup, daemon=True).start()
			return folder, None
		if result != wx.ID_OK:
			shutil.rmtree(folder, ignore_errors=True)
			messageBox(_("{voice} could not be downloaded. {error}").format(
				voice=bundle._voice["name"], error=error), _("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
			return folder, False
		return folder, True

	def _installOne(self, bundle, n, total):
		"""True when installed, False when it failed, None when the user cancelled."""
		folder, ok = self._download(bundle, n, total)
		if not ok:
			return ok
		try:
			update = bundle.isInstalled
			addon = addonHandler.installAddonBundle(bundle)
			if addon is not None and update:
				# an update: NVDA swaps the old version for the new one at restart (only once the new one is in place,
				# so a failed install never leaves the voice removed)
				addonHandler.Addon(bundle.installPath).requestRemove()
		except Exception:
			log.error("Fasih: voice installation failed", exc_info=True)
			addon = None
		shutil.rmtree(folder, ignore_errors=True)
		if addon is None:
			shutil.rmtree(bundle.pendingInstallPath, ignore_errors=True)
			messageBox(_("{voice} could not be installed.").format(voice=bundle._voice["name"]), _("Error"),
				style=wx.OK | wx.ICON_ERROR, parent=self)
			return False
		return True

	def onSave(self, evt):
		"""Saves the chosen voices in a folder, as voice packs (.zip) or ready add-ons (.nvda-addon): an installed voice is
		exported from its files, the others are downloaded."""
		todo = self.targets()
		if not todo:
			return
		with SaveFormatDialog(self, any(isinstance(b, FasihVoiceBundle) for _i, b in todo)) as d:
			if d.ShowModal() != wx.ID_OK:
				return
			as_addon = d.addon.GetValue()
		with wx.DirDialog(self, _("Folder to save the voices in")) as d:
			if d.ShowModal() != wx.ID_OK:
				return
			dest = d.GetPath()
		saved = []
		for n, (_i, bundle) in enumerate(todo, 1):
			work = Path(tempfile.mkdtemp(dir=str(Path(globalVars.appArgs.configPath, "Fasih-config"))))
			try:
				if bundle.isInstalled and not bundle.isPendingRemove:
					shutil.copytree(bundle.installPath, str(work / "voice"),
						ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.unpruned"))
				else:
					folder, ok = self._download(bundle, n, len(todo))
					if ok is None:
						break
					if not ok:
						continue
					_extract_to(bundle, str(work / "voice"))
					shutil.rmtree(folder, ignore_errors=True)
				saved.append(_package(bundle, str(work / "voice"), dest, as_addon))
			except Exception as e:
				log.error("Fasih: saving a voice failed", exc_info=True)
				messageBox(_("{voice} could not be saved: {error}").format(voice=bundle._voice["name"], error=e),
					_("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
			finally:
				shutil.rmtree(str(work), ignore_errors=True)
		if saved:
			messageBox(_("Saved in {folder}:\n{files}").format(folder=dest, files="\n".join(os.path.basename(f) for f in saved)),
				_("Voices saved"), style=wx.OK | wx.ICON_INFORMATION, parent=self)
		self.voiceList.SetFocus()

	def onRemove(self, evt):
		todo = [(i, b) for i, b in self.targets() if not b.requiresRestart and b.isInstalled]
		if not todo:
			return
		names = ", ".join(b._voice["name"] for _i, b in todo)
		if messageBox(_("Remove {voices}? They will be removed when NVDA restarts.").format(voices=names),
				_("Remove voices"), style=wx.YES_NO | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		for _i, b in todo:
			addonHandler.Addon(b.installPath).requestRemove()
		self.restart = True
		self.refresh(todo[0][1])
		self.voiceList.SetFocus()

	def onClose(self, evt):
		restart = self.restart
		self.Destroy()
		if restart:
			promptUserForRestart()


def _voice_info(text):
	return dict(l.strip().split("=", 1) for l in text.splitlines() if "=" in l)


def install_voice_file(path, parent=None):
	"""Tools > Fasih > Install a voice from a file: a voice pack from Fasih's trainer or from the voices release (official or
	not), an RHVoice voice add-on (.nvda-addon), or a zip of a voice folder (voice.info with its files). Returns True if installed."""
	parent = parent or gui.mainFrame
	title = _("Install a voice")
	try:
		z = zipfile.ZipFile(path)
	except (OSError, zipfile.BadZipFile):
		messageBox(_("This file is not a voice: it is not a zip file."), title, wx.OK | wx.ICON_ERROR, parent)
		return False
	names = z.namelist()
	# 3.2: a compact Fasih voice exported as an add-on has variants/ too, and was refused here as damaged
	if "manifest.ini" in names and (path.lower().endswith(".nvda-addon") or not any(n.startswith("variants/") for n in names)):
		# an NVDA add-on (an RHVoice voice from RHVoice's site, say): NVDA installs it itself
		z.close()
		_nvda_install(path)
		return True
	info_name = next((n for n in names if n.endswith("voice.info") and n.count("/") <= 2), None)
	if not info_name:
		messageBox(_("No voice was found in this file (it has no voice.info)."), title, wx.OK | wx.ICON_ERROR, parent)
		return False
	info = _voice_info(z.read(info_name).decode("utf-8", "replace"))
	try:
		meta = json.loads(z.read("fasih-voice.json").decode("utf-8"))
	except (KeyError, ValueError):
		meta = {}
	name = meta.get("name") or info.get("name") or os.path.splitext(os.path.basename(path))[0]
	base = info_name[:-len("voice.info")]          # "data/" in a pack, "Name/" or "" in a zipped voice folder
	premium = any(n.startswith(base) and n[len(base):] in ("units.bin", "units.bin.q", "units.bin.t", "audio.opa") for n in names)
	try:
		work = Path(tempfile.mkdtemp(dir=str(Path(globalVars.appArgs.configPath, "Fasih-config"))))
	except OSError:
		log.error("Fasih: no room for a voice file", exc_info=True)
		messageBox(_("Fasih could not write to its settings folder. Check that the disk is not full, then try again."), title, wx.OK | wx.ICON_ERROR, parent)
		return False
	pack = work.joinpath("pack.zip")
	try:
		if base == "data/":
			shutil.copy(path, str(pack))
		else:
			# a voice folder: its files go to data/, as in a pack
			with zipfile.ZipFile(str(pack), "w", zipfile.ZIP_STORED) as out:
				for n in names:
					if n.startswith(base) and not n.endswith("/"):
						out.writestr("data/" + n[len(base):], z.read(n))
		z.close()
		try:          # 2.2: refuse a damaged or unsafe file here, with a message, not halfway through installing it
			with zipfile.ZipFile(str(pack)) as pz:
				_pack_members().check_members(pz.namelist())
				if pz.testzip() is not None:
					raise ValueError("damaged")
		except (ValueError, zipfile.BadZipFile, OSError) as e:
			log.warning("Fasih: refused a voice file: %s" % e)
			messageBox(_("This voice file is damaged or contains files that are not part of a voice, so it was not installed."), title, wx.OK | wx.ICON_ERROR, parent)
			return False
		lang = info.get("language", "")
		voice = {"id": meta.get("id") or re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-"), "name": name,
		         "name_ar": meta.get("name_ar", name), "gender": meta.get("gender") or info.get("gender", "male"),
		         "quality": meta.get("quality") or ("premium" if premium else "compact"), "version": str(meta.get("version") or "1.0"),
		         "description": meta.get("description", ""), "description_ar": meta.get("description_ar", ""),
		         "author": meta.get("author") or "Riad Assoum"}
		bundle = FasihVoiceBundle(voice)
		bundle.files = {"pack": str(pack)}
		details = [_("Voice: {name}").format(name=_localized(voice, "name")), _("Language: {lang}").format(lang=lang),
		           _("Quality: {q}").format(q=_("premium") if voice["quality"] == "premium" else _("compact"))]
		if meta.get("author"):
			details.append(_("Made by: {a}").format(a=meta["author"]))
		if meta.get("source"):
			details.append(_("Source of the recordings: {s}").format(s=meta["source"]))
		if meta.get("license"):
			details.append(_("Licence: {l}").format(l=meta["license"]))
		if lang and lang not in _installed_languages():
			details.append(_("Warning: Fasih has no {lang} language, so this voice may not speak.").format(lang=lang))
		question = _("Install this voice? It will be available after NVDA restarts.")
		if bundle.isInstalled:
			question = _("A voice named {name} is already installed. Replace it? The new one is used after NVDA restarts.").format(name=name)
		if messageBox("\n".join(details) + "\n\n" + question, title, wx.YES_NO | wx.ICON_QUESTION, parent) != wx.YES:
			return False
		update = bundle.isInstalled
		try:
			addon = addonHandler.installAddonBundle(bundle)
		except Exception:
			log.error("Fasih: installing a voice from a file failed", exc_info=True)
			addon = None
		if addon is None:
			shutil.rmtree(bundle.pendingInstallPath, ignore_errors=True)
			messageBox(_("The voice could not be installed."), _("Error"), wx.OK | wx.ICON_ERROR, parent)
			return False
		if update:
			addonHandler.Addon(bundle.installPath).requestRemove()
	finally:
		shutil.rmtree(str(work), ignore_errors=True)
	if messageBox(_("{name} is installed. Restart NVDA now to use it?").format(name=name), title, wx.YES_NO | wx.ICON_QUESTION, parent) == wx.YES:
		import core
		core.restart()
	return True


def _installed_languages():
	langs = set()
	try:
		import importlib
		drv = importlib.import_module("synthDrivers.fasih")
		langs.update(os.listdir(os.path.join(drv.data_dir, "languages")))
	except Exception:
		langs.update(("Arabic", "English", "French", "EnglishGB", "ArabicEnglish"))
	for a in addonHandler.getRunningAddons():
		for sub in ("langdata", "data"):     # 2.2: Fasih's language packs keep the language in data/
			if os.path.isfile(os.path.join(a.path, sub, "language.info")):
				langs.add(_voice_info(open(os.path.join(a.path, sub, "language.info"), encoding="utf-8").read()).get("name", ""))
	return langs


def _trainer():
	"""The voice trainer (trainer/fasih_trainer.py in the add-on), loaded when first used."""
	import importlib.util
	import sys
	mod = sys.modules.get("fasih_trainer")
	if mod is None:
		path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trainer", "fasih_trainer.py")
		spec = importlib.util.spec_from_file_location("fasih_trainer", path)
		mod = importlib.util.module_from_spec(spec)
		sys.modules["fasih_trainer"] = mod
		spec.loader.exec_module(mod)
	return mod


def _sapi():
	"""Fasih in other programs (sapi/fasih_sapi_setup.py in the add-on), loaded when first used."""
	import importlib.util
	import sys
	mod = sys.modules.get("fasih_sapi_setup")
	if mod is None:
		path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sapi", "fasih_sapi_setup.py")
		spec = importlib.util.spec_from_file_location("fasih_sapi_setup", path)
		mod = importlib.util.module_from_spec(spec)
		sys.modules["fasih_sapi_setup"] = mod
		spec.loader.exec_module(mod)
	return mod


def _catalogue():
	"""The voice catalogue, cached for the time it says (shared with RHVoice Voice Manager's cache)."""
	folder = Path(globalVars.appArgs.configPath, "RHVoice-config", "packages")
	folder.mkdir(parents=True, exist_ok=True)
	path = folder.joinpath("packages-%s.json" % PKG_VERSION)
	try:
		data = json.loads(path.read_text(encoding="utf-8"))
		expires = datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.timezone.utc) + datetime.timedelta(seconds=min(max(int(data.get("ttl", 3600) or 0), 0), 86400))   # 2.22: a day at most, whatever the catalogue says
		if expires > datetime.datetime.now(datetime.timezone.utc):
			return data
	except (OSError, ValueError):
		pass
	try:
		resp = requests.get(PKG_URL.format(version=PKG_VERSION), timeout=15)
		resp.raise_for_status()
		data = resp.json()
	except Exception as e:
		# offline or server error: an expired copy still lists the voices
		try:
			return json.loads(path.read_text(encoding="utf-8"))
		except (OSError, ValueError):
			raise e
	tmp = Path(str(path) + ".tmp")
	tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
	tmp.replace(path)
	return data


# --- Neural voices (2.2): optional downloads; nothing neural ships with Fasih ---
# The models and the text front end are nipponjo's (github.com/nipponjo/tts_arabic, MIT; the phonetiser it adapts is
# Nawar Halabi's, CC BY-NC 4.0); onnxruntime is Microsoft's (MIT). They are downloaded from where their authors publish
# them, checked against these SHA-256 sums, and kept in the NVDA settings folder (Fasih-config\neural), outside any voice
# pack, so RHVoice never sees them and they survive Fasih updates. A newer model of the same kind is a new entry here.
_HF = "https://huggingface.co/nipponjo/tts-arabic-onnx/resolve/ab2743a274e5efbca8c2863dbe303ec18ee6593b/"
_GH_TEXT = "https://raw.githubusercontent.com/nipponjo/tts_arabic/main/tts_arabic/text/"
_PH = "https://huggingface.co/OpenVoiceOS-Model-Exports/mixertts-en_us-ljspeech-%s-espeak/resolve/%s/"     # 3.1: the Phoonnx copy was closed
NEURAL_CATALOGUE = [
	# (kind, key, label, size in MB, files: [(url, sha256, saved as, members to extract from a zip or None)], extra)
	("runtime", "runtime", lambda: _("Neural engine: ONNX Runtime 1.32 (Microsoft) and the Arabic text reader (nipponjo)"), 17, [
		("https://files.pythonhosted.org/packages/6f/ee/a776ccc71ba54de3739c20c7c815d9695c55db1d08e2b3c621452676c23f/onnxruntime-1.32.0-cp313-cp313-win_amd64.whl",
		 "c7f9aa98036ba2a47aa041a4a8c6d0a1f7bfe1bde44c131dcd15ce334f2f148d", "",
		 {"onnxruntime/capi/onnxruntime.dll": "onnxruntime.dll",
		  "onnxruntime/capi/onnxruntime_providers_shared.dll": "onnxruntime_providers_shared.dll",
		  "onnxruntime/LICENSE": "onnxruntime-LICENSE.txt"}),
		# the Microsoft C++ runtime onnxruntime and eSpeak NG need, beside them, for computers that lack it
		("https://files.pythonhosted.org/packages/c2/6e/7ba5696e9d8c1bcb01352f06e441497c308e84f75aba598400646ab31ca7/msvc_runtime-14.51.36231-cp313-cp313-win_amd64.whl",
		 "f3c3ac4f733a774f6ae209567e533bfde6f72dc1c10977733bfe09ce01e5b624", "",
		 {"msvc_runtime-14.51.36231.data/data/Scripts/msvcp140.dll": "msvcp140.dll",
		  "msvc_runtime-14.51.36231.data/data/Scripts/msvcp140_1.dll": "msvcp140_1.dll",
		  "msvc_runtime-14.51.36231.data/data/Scripts/vcruntime140.dll": "vcruntime140.dll",
		  "msvc_runtime-14.51.36231.data/data/Scripts/vcruntime140_1.dll": "vcruntime140_1.dll"}),
		(_GH_TEXT + "__init__.py", "d114c0f0b6040cfae056794e6adc801e01cdabf07c9459c7852ec616c36bf272", "text/__init__.py", None),
		(_GH_TEXT + "phonetise_buckwalter.py", "f837d8303e4b76f3936b9dcdf2b354c48187a5d16b3033a14663cbb85d4b6182", "text/phonetise_buckwalter.py", None),
		(_GH_TEXT + "symbols.py", "25c1a7d8c34844e3693be03c832184f5c922d262e5bd1faeb5b3edef9ff7648d", "text/symbols.py", None),
	], {"library": "onnxruntime.dll"}),
	# English (2.2): the LJ Speech MixerTTS models by nipponjo (github.com/nipponjo/mixer-tts-pytorch), from the
	# OpenVoiceOS (phoonnx) exports; they read IPA, which eSpeak NG makes from the text. They serve as secondary voices of the Arabic voices.
	("espeak", "espeak", lambda: _("English text reader: eSpeak NG (needed by the English neural voices)"), 9, [
		("https://files.pythonhosted.org/packages/9d/ed/a3d872fbad4f3a3f3db0e8c31768ab14e77cd77306de16b8b20b1e1df7ea/espeakng_loader-0.2.4-py3-none-win_amd64.whl",
		 "41f1e08ac9deda2efd1ea9de0b81dab9f5ae3c4b24284f76533d0a7b1dd7abd7", "",
		 {"espeakng_loader/espeak-ng.dll": "espeak/espeak-ng.dll",
		  "espeakng_loader/espeak-ng-data/": "espeak/espeak-ng-data/"}),
	], {"library": "espeak/espeak-ng.dll", "folder": "espeak", "files_only": ["espeak/espeak-ng.dll", "espeak/espeak-ng-data/phontab"]}),
	("models", "mixer128", lambda: _("Model: MixerTTS (4 speakers, best quality)"), 14, [
		(_HF + "mixer128.onnx", "505bc5c944d9963dd65238563edda65126b4fc09005ff3b949a78e16fbe69097", "models/mixer128.onnx", None),
	], {"short": "Mixer", "speaker_count": 4, "order": 1, "gain_db": [-11.7, -6.7, -6.5, -8.2]}),
	("models", "mixer80", lambda: _("Model: MixerTTS Lite (4 speakers, smaller and faster)"), 9, [
		(_HF + "mixer80.onnx", "70d5789997f390b337ac78cf9763e085bc222e7431133e56206456b91c05314a", "models/mixer80.onnx", None),
	], {"short": "Mixer Lite", "speaker_count": 4, "order": 2, "gain_db": [-11.7, -6.9, -6.3, -8.0]}),
	# 3.0: Khaled Neural by Riad Assoum, a MixerTTS trained on the vowelled letters themselves (one speaker); its level
	# is matched to the Mixer speakers on the calibration sentence, and its own pace already matches theirs.
	("models", "khaled", lambda: _("Model: Khaled Neural (1 speaker, by Riad Assoum)"), 11, [
		("https://github.com/riadassoum/Fasih/releases/download/voices/khaled-neural.zip",
		 "a5b89d6bcd60d38ca7829fe3420637c357c0ed44b503ba6b13c1e104504836f6", "",
		 {"khaled.onnx": "models/khaled.onnx", "khaled.json": "models/khaled.json"}),
	], {"short": "Khaled", "speakers": ["Neural"], "order": 4, "char_symbols": "models/khaled.json", "gain_db": [3.3]}),
	("models", "fastpitch", lambda: _("Model: FastPitch (4 speakers, large)"), 187, [
		(_HF + "fp_ms.onnx", "0b39f82763dfc4c99a468e8d51ecc73e6fc02a70ef8dc0d5ed25bf18b917a1ce", "models/fp_ms.onnx", None),
	], {"short": "FastPitch", "speaker_count": 4, "order": 3, "gain_db": [-11.8, -7.1, -6.7, -7.7]}),
	("models", "en-mixer128", lambda: _("English model: MixerTTS (1 speaker, secondary voice)"), 12, [
		(_PH % ("128", "9a5412409dd87b71a1e187d085f962ed27238241") + "model.onnx", "5d030f321369454374b325c8383823f2139115c2b723fd02f89b0191f3aa7686", "models/en-mixer128.onnx", None),
		(_PH % ("128", "9a5412409dd87b71a1e187d085f962ed27238241") + "config.json", "feb441c5e15797c674a5af3603cdc8a2f1bfcc645b321e663f05ef0d61b6e3be", "models/en-mixer128.json", None),
	], {"short": "Mixer English", "speakers": ["LJ"], "order": 11, "lang": "en", "symbols": "models/en-mixer128.json",
		"espeak_voice": "en-us", "gain_db": [-1.1], "pace_scale": 1.14}),
	("models", "en-mixer80", lambda: _("English model: MixerTTS Lite (1 speaker, secondary voice)"), 7, [
		(_PH % ("80", "4c335a2a1a97de56c7d0f7b2c08b9fa4f9e0eac9") + "model.onnx", "862054dc265070b5b9c01760bb6f14c317bfdeec81341a54123c6cf8ea2b98f3", "models/en-mixer80.onnx", None),
		(_PH % ("80", "4c335a2a1a97de56c7d0f7b2c08b9fa4f9e0eac9") + "config.json", "feb441c5e15797c674a5af3603cdc8a2f1bfcc645b321e663f05ef0d61b6e3be", "models/en-mixer80.json", None),
	], {"short": "Mixer English Lite", "speakers": ["LJ"], "order": 12, "lang": "en", "symbols": "models/en-mixer80.json",
		"espeak_voice": "en-us", "gain_db": [-0.6], "pace_scale": 1.15}),
	("models", "en-mixer384", lambda: _("English model: MixerTTS Large (1 speaker, secondary voice)"), 79, [
		(_PH % ("384", "b5c49b372e76eb5bb92ef69f926be34e2fd6856f") + "model.onnx", "29205fc6f8cca8f4e481b40acf992054bfb5c36d2df74042ae509fc4bc6036c7", "models/en-mixer384.onnx", None),
		(_PH % ("384", "b5c49b372e76eb5bb92ef69f926be34e2fd6856f") + "config.json", "feb441c5e15797c674a5af3603cdc8a2f1bfcc645b321e663f05ef0d61b6e3be", "models/en-mixer384.json", None),
	], {"short": "Mixer English Large", "speakers": ["LJ"], "order": 13, "lang": "en", "symbols": "models/en-mixer384.json",
		"espeak_voice": "en-us", "gain_db": [-0.1], "pace_scale": 1.15}),
	("vocoders", "vocos22", lambda: _("Vocoder: Vocos, 22 kHz (needed by every neural voice; this one or the next)"), 59, [
		(_HF + "vocos22.onnx", "c623ade03ef026870e2df1225e3865b3352af2feaa093bc7c941ad29f9aebe65", "vocoders/vocos22.onnx", None),
	], {"rate": 22050, "hop": 256, "order": 1}),
	("vocoders", "vocos44", lambda: _("Vocoder: Vocos, 44 kHz (brighter, a little slower)"), 74, [
		(_HF + "vocos44.onnx", "17b1eca6df57f5fcd72faef3f3a22e03b7dd9291758a80a2a658e452ddf97c25", "vocoders/vocos44.onnx", None),
	], {"rate": 44100, "hop": 512, "order": 2}),
]


def _neural_module():
	import sys
	for name, mod in list(sys.modules.items()):
		if name.endswith("synthDrivers.fasih.neural") and mod is not None:
			return mod
	import importlib.util
	path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "synthDrivers", "fasih", "neural.py")
	spec = importlib.util.spec_from_file_location("fasih_neural_gui", path)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


def _neural_place(entry, downloaded, base):
	"""Puts one component's downloaded files in the neural folder; returns its manifest entry."""
	kind, key, _label, _mb, files, extra = entry
	saved = []
	for i, (url, _sha, dest, members) in enumerate(files):
		src = downloaded["%s-%d" % (key, i)]
		if members:
			with zipfile.ZipFile(src) as z:
				pairs = []
				for member, name in members.items():
					if member.endswith("/"):
						# a whole folder (eSpeak NG's data): every file under it, but of its dictionaries only English's
						for zn in z.namelist():
							if zn.startswith(member) and not zn.endswith("/"):
								rel = zn[len(member):]
								if rel.endswith("_dict") and rel != "en_dict":
									continue
								pairs.append((zn, name + rel))
					else:
						pairs.append((member, name))
				for member, name in pairs:
					target = os.path.join(base, *name.split("/"))
					os.makedirs(os.path.dirname(target), exist_ok=True)
					with z.open(member) as f_in, open(target + ".part", "wb") as f_out:
						shutil.copyfileobj(f_in, f_out)
					os.replace(target + ".part", target)
					saved.append(name)
		else:
			target = os.path.join(base, *dest.split("/"))
			os.makedirs(os.path.dirname(target), exist_ok=True)
			shutil.move(src, target + ".part")
			os.replace(target + ".part", target)
			saved.append(dest)
	e = dict(extra)
	e["files"] = e.pop("files_only", None) or [f for f in saved if not f.endswith(".txt")]
	return kind, key, e


class NeuralVoicesDialog(wx.Dialog):
	"""Fasih menu > Neural voices: download or remove the neural engine, models and vocoders. Neural voices appear in
	the voice list, tagged "neural", once the engine, a model and a vocoder are all here."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Neural voices"))
		self.nm = _neural_module()
		self.base = self.nm.folder()
		sizer = wx.BoxSizer(wx.VERTICAL)
		intro = wx.StaticText(self, label=_(
			"Neural voices are optional and are not part of Fasih. A neural voice needs three downloads: the neural engine, "
			"a model (the voices) and a vocoder (the sound). Their Latin text is read by Fasih's English voice, or by an English "
			"neural voice, which needs the English text reader too and is chosen as the secondary voice. They run in a "
			"separate program, never inside NVDA."))
		intro.Wrap(520)
		sizer.Add(intro, flag=wx.ALL, border=8)
		sizer.Add(wx.StaticText(self, label=_("&Components:")), flag=wx.LEFT | wx.RIGHT, border=8)
		self.list = wx.CheckListBox(self, size=(520, 170))
		sizer.Add(self.list, flag=wx.EXPAND | wx.ALL, border=8)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.installButton = wx.Button(self, label=_("&Download checked"))
		self.removeButton = wx.Button(self, label=_("&Remove checked"))
		self.settingsButton = wx.Button(self, label=_("&Settings..."))
		close = wx.Button(self, wx.ID_CLOSE, _("&Close"))
		for b in (self.installButton, self.removeButton, self.settingsButton, close):
			buttons.Add(b, flag=wx.RIGHT, border=6)
		sizer.Add(buttons, flag=wx.ALIGN_RIGHT | wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onInstall, self.installButton)
		self.Bind(wx.EVT_BUTTON, self.onRemove, self.removeButton)
		self.Bind(wx.EVT_BUTTON, lambda e: self.Close(), close)
		self.Bind(wx.EVT_BUTTON, lambda e: NeuralSettingsDialog(self).ShowModal(), self.settingsButton)
		self.Bind(wx.EVT_CHECKLISTBOX, self.onToggle, self.list)
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.SetEscapeId(wx.ID_CLOSE)
		self.SetSizerAndFit(sizer)
		self.refresh()
		self.CentreOnScreen()
		self.list.SetFocus()

	def _installed(self, m, entry):
		kind, key = entry[0], entry[1]
		e = m.get(kind) if kind in ("runtime", "espeak") else m[kind].get(key)
		return bool(e) and all(os.path.isfile(os.path.join(self.base, f)) for f in e.get("files", []))

	def _nvda_espeak(self):
		try:
			return self.nm.nvda_espeak(self.base) is not None
		except Exception:
			return False

	def refresh(self):
		m = self.nm.read_manifest(self.base)
		self.list.Clear()
		for entry in NEURAL_CATALOGUE:
			if self._installed(m, entry):
				state = _("installed")
			elif entry[0] == "espeak" and self._nvda_espeak():
				# Translators: the English text reader need not be downloaded, NVDA's own is used
				state = _("not needed: NVDA's own eSpeak NG is used; {size} to download one anyway").format(size=_size(entry[3] * 1024 * 1024))
			else:
				state = _size(entry[3] * 1024 * 1024)
			self.list.Append("%s (%s)" % (entry[2](), state))

	def onToggle(self, evt):
		# Space on an item: its new state is said (the list does not report it)
		i = evt.GetInt()
		ui.message(_("checked") if self.list.IsChecked(i) else _("not checked"))

	def onInstall(self, evt):
		m = self.nm.read_manifest(self.base)
		chosen = [NEURAL_CATALOGUE[i] for i in self.list.GetCheckedItems() if not self._installed(m, NEURAL_CATALOGUE[i])]
		if not chosen:
			messageBox(_("Check the components to download first."), _("Neural voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		have = lambda kind: any(e[0] == kind for e in chosen) or any(self._installed(m, e) for e in NEURAL_CATALOGUE if e[0] == kind)
		added = []
		for kind, default in (("runtime", "runtime"), ("models", "mixer128"), ("vocoders", "vocos22")):
			if not have(kind):
				e = next(e for e in NEURAL_CATALOGUE if e[1] == default)
				chosen.append(e)
				added.append(e[2]())
		# 2.2: the English voices' text reader comes with NVDA itself (its eSpeak NG); it is downloaded only when NVDA's
		# cannot be used
		if any(e[0] == "models" and e[5].get("lang", "ar") != "ar" for e in chosen) and not have("espeak") and not self._nvda_espeak():
			e = next(e for e in NEURAL_CATALOGUE if e[0] == "espeak")
			chosen.append(e)
			added.append(e[2]())
		if added and messageBox(_("A neural voice needs the engine, a model and a vocoder, so these will be downloaded too:\n\n{items}\n\nContinue?").format(
				items="\n".join(added)), _("Neural voices"), wx.YES_NO | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		chosen.sort(key=lambda e: NEURAL_CATALOGUE.index(e))
		try:
			os.makedirs(self.base, exist_ok=True)
			tmp = tempfile.mkdtemp(dir=self.base)
		except OSError:
			messageBox(_("Fasih could not write to its settings folder. Check that the disk is not full, then try again."),
				_("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
			return
		items = [("%s-%d" % (e[1], i), url, None, sha) for e in chosen for i, (url, sha, _d, _m) in enumerate(e[4])]
		dlg = DownloadDialog(self, _("Downloading neural voices"), items, tmp)
		result = dlg.ShowModal()
		worker = dlg.worker
		dlg.Destroy()
		if result == wx.ID_CANCEL:
			threading.Thread(target=lambda: (worker.join(60), shutil.rmtree(tmp, ignore_errors=True)), daemon=True).start()
			return
		if result != wx.ID_OK:
			shutil.rmtree(tmp, ignore_errors=True)
			messageBox(_("The neural voices could not be downloaded. {error}").format(error=worker.error), _("Error"),
				style=wx.OK | wx.ICON_ERROR, parent=self)
			return
		try:
			m = self.nm.read_manifest(self.base)
			for e in chosen:
				kind, key, entry = _neural_place(e, worker.paths, self.base)
				if kind in ("runtime", "espeak"):
					m[kind] = entry
				else:
					m[kind][key] = entry
			self.nm.write_manifest(self.base, m)
		except Exception:
			log.error("Fasih: neural voices could not be installed", exc_info=True)
			messageBox(_("The neural voices could not be installed. See NVDA's log for details."), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
		finally:
			shutil.rmtree(tmp, ignore_errors=True)
		self.refresh()
		vs = self.nm.voices(self.base)
		if any(lang == "ar" for _v, _l, lang in vs):
			ui.message(_("Neural voices are ready. Choose one in NVDA's Speech settings; their names end in neural."))
		elif vs:
			# 2.2: English neural voices alone are not in the voice list: they read Latin text, as the secondary voice
			ui.message(_("English neural voices are ready. Choose one as the secondary voice in NVDA's Speech settings; their names end in neural."))

	def onRemove(self, evt):
		m = self.nm.read_manifest(self.base)
		chosen = [NEURAL_CATALOGUE[i] for i in self.list.GetCheckedItems() if self._installed(m, NEURAL_CATALOGUE[i])]
		if not chosen:
			messageBox(_("Check the installed components to remove first."), _("Neural voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		if messageBox(_("Remove {n} component(s)? A neural voice in use is replaced by a Fasih voice the next time NVDA starts.").format(n=len(chosen)),
				_("Neural voices"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		try:
			import synthDriverHandler
			synth = synthDriverHandler.getSynth()
			if synth is not None and synth.name == "fasih" and getattr(synth, "_neural", None) is not None:
				synth._neural.close()              # the files of a running model cannot be deleted on Windows
		except Exception:
			pass
		for e in chosen:
			kind, key = e[0], e[1]
			entry = (m.get(kind) or {}) if kind in ("runtime", "espeak") else m[kind].get(key, {})
			for f in entry.get("files", []) + (["onnxruntime_providers_shared.dll", "onnxruntime-LICENSE.txt"] if kind == "runtime" else []):
				try:
					os.remove(os.path.join(self.base, f))
				except OSError:
					pass
			if kind == "runtime":
				m["runtime"] = {}
				shutil.rmtree(os.path.join(self.base, "text"), ignore_errors=True)
				for f in ("msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
					try:
						os.remove(os.path.join(self.base, f))
					except OSError:
						pass
			elif kind == "espeak":
				m["espeak"] = {}
				shutil.rmtree(os.path.join(self.base, "espeak"), ignore_errors=True)
			else:
				m[kind].pop(key, None)
		self.nm.write_manifest(self.base, m)
		self.refresh()
		ui.message(_("Removed"))


# --- Cadence Pulse voices (2.2): optional downloads, in a window of their own ---
# Zakaria Belhadi's (Notex29) Cadence Pulse engine and voices (github.com/notex29/cadence-pulse-android-sdk, Cadence Pulse
# Binary SDK License: free to use, credited to its author). The files come from the author's repository, are checked
# against the SHA-256 sums in synthDrivers/fasih/cadence.py, and are kept in Fasih-config\cadence. Fasih's own
# diacritizer reads for the Arabic voices, so Cadence Pulse's copy of Barq is not downloaded.

def _cadence_module():
	import sys
	for name, mod in list(sys.modules.items()):
		if name.endswith("synthDrivers.fasih.cadence") and mod is not None:
			return mod
	mod = sys.modules.get("fasih_cadence_gui")
	if mod is None:
		import importlib.util
		path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "synthDrivers", "fasih", "cadence.py")
		spec = importlib.util.spec_from_file_location("fasih_cadence_gui", path)
		mod = importlib.util.module_from_spec(spec)
		sys.modules["fasih_cadence_gui"] = mod
		spec.loader.exec_module(mod)
	return mod


def _cadence_label(key):
	return {
		# Translators: a download in Fasih menu > Cadence Pulse voices
		"engine": _("Cadence Pulse engine (needed by every Cadence Pulse voice)"),
		# Translators: a download in Fasih menu > Cadence Pulse voices
		"ar": _("Arabic voices: Tariq (male) and Layla (female)"),
		# Translators: a download in Fasih menu > Cadence Pulse voices
		"en": _("English voices: Daniel (male) and Claire (female), with their earlier tunings, as secondary voices"),
	}.get(key, key)


def _cadence_place(cm, entry, downloaded, base):
	"""Puts one component's downloaded files in the Cadence Pulse folder."""
	for i, (_url, _sha, dest) in enumerate(entry[3]):
		target = os.path.join(base, *dest.split("/"))
		os.makedirs(os.path.dirname(target), exist_ok=True)
		shutil.move(downloaded["%s-%d" % (entry[1], i)], target + ".part")
		os.replace(target + ".part", target)
	return cm.manifest_entry(entry)


class CadenceVoicesDialog(wx.Dialog):
	"""Fasih menu > Cadence Pulse voices: download or remove the Cadence Pulse engine and its Arabic and English voices.
	The voices appear in NVDA's Speech settings, tagged "Cadence Pulse", once the engine and their language are here."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Cadence Pulse voices"))
		self.cm = _cadence_module()
		self.base = self.cm.folder()
		sizer = wx.BoxSizer(wx.VERTICAL)
		intro = wx.StaticText(self, label=_(
			"Cadence Pulse is a small offline speech engine by Zakaria Belhadi (Notex29). Its voices are optional and are "
			"not part of Fasih: they download from the author's own repository and are free to use under his licence. "
			"A voice needs the engine and its language. The Arabic voices read Fasih's own text, with its diacritizer, "
			"numbers and pronunciation dictionary; the English voices read text in other languages, as secondary voices."))
		intro.Wrap(520)
		sizer.Add(intro, flag=wx.ALL, border=8)
		sizer.Add(wx.StaticText(self, label=_("&Components:")), flag=wx.LEFT | wx.RIGHT, border=8)
		self.list = wx.CheckListBox(self, size=(520, 110))
		sizer.Add(self.list, flag=wx.EXPAND | wx.ALL, border=8)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.installButton = wx.Button(self, label=_("&Download checked"))
		self.removeButton = wx.Button(self, label=_("&Remove checked"))
		close = wx.Button(self, wx.ID_CLOSE, _("&Close"))
		for b in (self.installButton, self.removeButton, close):
			buttons.Add(b, flag=wx.RIGHT, border=6)
		sizer.Add(buttons, flag=wx.ALIGN_RIGHT | wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onInstall, self.installButton)
		self.Bind(wx.EVT_BUTTON, self.onRemove, self.removeButton)
		self.Bind(wx.EVT_BUTTON, lambda e: self.Close(), close)
		self.Bind(wx.EVT_CHECKLISTBOX, self.onToggle, self.list)
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.SetEscapeId(wx.ID_CLOSE)
		self.SetSizerAndFit(sizer)
		self.refresh()
		self.CentreOnScreen()
		self.list.SetFocus()

	def _installed(self, m, entry):
		e = m["engine"] if entry[0] == "engine" else m["voices"].get(entry[1])
		return bool(e) and bool(e.get("files")) and all(os.path.isfile(os.path.join(self.base, f)) for f in e["files"])

	def refresh(self):
		m = self.cm.read_manifest(self.base)
		self.list.Clear()
		for entry in self.cm.CATALOGUE:
			state = _("installed") if self._installed(m, entry) else _size(entry[2])
			self.list.Append("%s (%s)" % (_cadence_label(entry[1]), state))

	def onToggle(self, evt):
		i = evt.GetInt()
		ui.message(_("checked") if self.list.IsChecked(i) else _("not checked"))

	def _release(self):
		"""Fasih lets go of the engine, so its files can be replaced or removed (Windows keeps a loaded DLL locked)."""
		try:
			import synthDriverHandler
			synth = synthDriverHandler.getSynth()
			if synth is not None and synth.name == "fasih" and getattr(synth, "_cadence", None) is not None:
				synth._cadence.close()
		except Exception:
			pass

	def onInstall(self, evt):
		cat = self.cm.CATALOGUE
		m = self.cm.read_manifest(self.base)
		chosen = [cat[i] for i in self.list.GetCheckedItems() if not self._installed(m, cat[i])]
		if not chosen:
			messageBox(_("Check the components to download first."), _("Cadence Pulse voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		engine = next(e for e in cat if e[0] == "engine")
		if engine not in chosen and not self._installed(m, engine):
			if messageBox(_("A Cadence Pulse voice needs the engine, so this will be downloaded too:\n\n{item}\n\nContinue?").format(
					item=_cadence_label("engine")), _("Cadence Pulse voices"), wx.YES_NO | wx.ICON_QUESTION, parent=self) != wx.YES:
				return
			chosen.append(engine)
		chosen.sort(key=lambda e: cat.index(e))
		try:
			os.makedirs(self.base, exist_ok=True)
			tmp = tempfile.mkdtemp(dir=self.base)
		except OSError:
			messageBox(_("Fasih could not write to its settings folder. Check that the disk is not full, then try again."),
				_("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
			return
		items = [("%s-%d" % (e[1], i), url, None, sha) for e in chosen for i, (url, sha, _d) in enumerate(e[3])]
		dlg = DownloadDialog(self, _("Downloading Cadence Pulse voices"), items, tmp)
		result = dlg.ShowModal()
		worker = dlg.worker
		dlg.Destroy()
		if result == wx.ID_CANCEL:
			threading.Thread(target=lambda: (worker.join(60), shutil.rmtree(tmp, ignore_errors=True)), daemon=True).start()
			return
		# every component whose files all arrived is installed, even when a later one failed
		done = [e for e in chosen if all("%s-%d" % (e[1], i) in worker.paths for i in range(len(e[3])))]
		failed = [e for e in chosen if e not in done]
		if done:
			self._release()
			try:
				m = self.cm.read_manifest(self.base)
				for e in done:
					entry = _cadence_place(self.cm, e, worker.paths, self.base)
					if e[0] == "engine":
						m["engine"] = entry
					else:
						m["voices"][e[1]] = entry
				self.cm.write_manifest(self.base, m)
			except Exception:
				log.error("Fasih: Cadence Pulse voices could not be installed", exc_info=True)
				failed, done = chosen, []
				worker.error = _("Fasih could not write the file to its settings folder.")
		shutil.rmtree(tmp, ignore_errors=True)
		self.refresh()
		if failed:
			messageBox(_("These could not be downloaded: {items}. {error}").format(
				items="; ".join(_cadence_label(e[1]) for e in failed), error=worker.error or ""),
				_("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
		vs = self.cm.voices(self.base)
		if not done:
			return
		if any(lang == "ar" for _v, _l, lang in vs):
			ui.message(_("Cadence Pulse voices are ready. Choose Tariq or Layla in NVDA's Speech settings; their names end in Cadence Pulse."))
		elif vs:
			ui.message(_("English Cadence Pulse voices are ready. Choose one as the secondary voice in NVDA's Speech settings; their names end in Cadence Pulse."))

	def onRemove(self, evt):
		cat = self.cm.CATALOGUE
		m = self.cm.read_manifest(self.base)
		chosen = [cat[i] for i in self.list.GetCheckedItems() if self._installed(m, cat[i])]
		if not chosen:
			messageBox(_("Check the installed components to remove first."), _("Cadence Pulse voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		if messageBox(_("Remove {n} component(s)? A Cadence Pulse voice in use is replaced by a Fasih voice.").format(n=len(chosen)),
				_("Cadence Pulse voices"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		self._release()
		left = []
		for e in chosen:
			for _url, _sha, dest in e[3]:
				try:
					os.remove(os.path.join(self.base, *dest.split("/")))
				except FileNotFoundError:
					pass
				except OSError:
					left.append(dest)
			if e[0] == "engine":
				m["engine"] = {}
			else:
				m["voices"].pop(e[1], None)
		self.cm.write_manifest(self.base, m)
		self.refresh()
		if left:
			messageBox(_("Some files are still in use and were left in place. Restart NVDA, then remove them again."),
				_("Cadence Pulse voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
		else:
			ui.message(_("Removed"))


# --- Pronunciation dictionary (Tools > Fasih > Pronunciation dictionary) ---
# Entries are kept in Fasih-config/user-dic.json, which the driver reads; a word
# matches whatever diacritics it is written with, and only as a whole word.

def _dic_path():
	import os
	d = os.path.join(globalVars.appArgs.configPath, "Fasih-config")
	os.makedirs(d, exist_ok=True)
	return d, os.path.join(d, "user-dic.json")


def _reload_dictionary(folder):
	import sys
	for name, mod in list(sys.modules.items()):
		if name.endswith("fasih.pbt.dictionary_manager") and mod is not None:
			try:
				mod.load_user_dictionary(folder)
			except Exception:
				log.error("Fasih: dictionary reload failed", exc_info=True)


def _speak(text):
	import speech
	speech.cancelSpeech()
	speech.speakText(text)


class EntryDialog(wx.Dialog):

	def __init__(self, parent, title, original="", replacement=""):
		super().__init__(parent, title=title)
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(wx.StaticText(self, label=_("&Word or phrase as written:")), flag=wx.ALL, border=5)
		self.original = wx.TextCtrl(self, value=original)
		sizer.Add(self.original, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=5)
		sizer.Add(wx.StaticText(self, label=_("&Say it as (add diacritics where needed):")), flag=wx.ALL, border=5)
		self.replacement = wx.TextCtrl(self, value=replacement)
		sizer.Add(self.replacement, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=5)
		listen = wx.Button(self, label=_("&Listen"))
		listen.Bind(wx.EVT_BUTTON, lambda e: _speak(self.replacement.GetValue() or self.original.GetValue()))
		sizer.Add(listen, flag=wx.ALL, border=5)
		sizer.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), flag=wx.ALL | wx.ALIGN_RIGHT, border=5)
		self.SetSizerAndFit(sizer)
		self.SetSize((420, -1))
		self.original.SetFocus()


JOIN_NET_VERSION = 3     # unit/src/us_core.cpp, jnet::VERSION: a network file of another version is not used


def _premium_voices():
	"""2.2: installed Premium voices: (name, data folder), alphabetical."""
	base = os.path.join(globalVars.appArgs.configPath, "addons")
	found = []
	try:
		names = os.listdir(base)
	except OSError:
		return found
	for n in names:
		folder = os.path.join(base, n)
		data = os.path.join(folder, "data")
		if n.endswith(".pendingInstall") or os.path.exists(os.path.join(folder, "pendingRemove")):
			continue
		if not os.path.isfile(os.path.join(data, "units.bin")):
			continue
		name = n
		try:
			name = _voice_info(open(os.path.join(data, "voice.info"), encoding="utf-8").read()).get("name", n)
		except Exception:
			pass
		found.append((name, data))
	return sorted(found, key=lambda x: x[0].lower())


class LearnDialog(wx.Dialog):
	"""2.2: a Premium voice learning its network now (trainer/bin/fasih-us-learn), with a progress bar and Cancel, like
	downloading a voice. result: True when the network was learned and written."""

	def __init__(self, parent, name, data):
		super().__init__(parent, title=_("Fasih: learning {voice}").format(voice=name))
		self.name, self.data, self.result, self.proc, self.cancelled = name, data, False, None, False
		s = wx.BoxSizer(wx.VERTICAL)
		self.status = wx.StaticText(self, label=_("{voice} is learning from its recordings. This takes a few minutes; you can go on using NVDA.").format(voice=name))
		s.Add(self.status, 0, wx.ALL, 8)
		self.gauge = wx.Gauge(self, range=100, size=(360, -1))
		self.gauge.SetName(_("Learning progress"))     # 2.23: NVDA says what the bar is for, not only "progress bar"
		s.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
		cancel = wx.Button(self, wx.ID_CANCEL, _("&Cancel"))
		cancel.Bind(wx.EVT_BUTTON, self.onCancel)
		self.Bind(wx.EVT_CLOSE, self.onCancel)
		s.Add(cancel, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
		self.SetSizerAndFit(s)
		self.CentreOnScreen()
		cancel.SetFocus()
		threading.Thread(target=self._run, daemon=True).start()

	def _run(self):
		exe = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trainer", "bin", "fasih-us-learn.exe")
		reason = ""
		try:
			import subprocess
			self.proc = subprocess.Popen([exe, self.data], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
				creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), encoding="utf-8", errors="replace")
			last = -1
			for line in self.proc.stdout:
				if line.startswith("progress "):
					pct = int(float(line.split()[1]) * 100)
					if pct != last:
						last = pct
						wx.CallAfter(self._progress, pct)
				elif line.startswith("done"):
					self.result = True
				elif line.startswith("failed"):
					reason = line[7:].strip()
			self.proc.wait()
			self.result = self.result and self.proc.returncode == 0
		except Exception as e:
			log.error("Fasih: learning a voice network", exc_info=True)
			reason = str(e)
		finally:
			try:
				os.remove(os.path.join(self.data, "join.fasihnet.part"))
			except OSError:
				pass
		wx.CallAfter(self._finish, reason)

	def _progress(self, pct):
		if not self.cancelled:
			self.gauge.SetValue(min(100, pct))

	def _finish(self, reason):
		if not self.cancelled and not self.result:
			log.warning("Fasih: %s did not learn its network: %s" % (self.name, reason))
			messageBox(_("{voice} could not learn its network. See NVDA's log for details.").format(voice=self.name), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
		if self.IsModal():
			self.EndModal(wx.ID_OK if self.result else wx.ID_CANCEL)

	def onCancel(self, evt):
		self.cancelled = True
		if self.proc and self.proc.poll() is None:
			try:
				self.proc.kill()
			except Exception:
				pass
		else:
			wx.CallAfter(self._finish, "")


class VoiceNetworksDialog(wx.Dialog):
	"""2.2: which Premium voices choose their recorded pieces with their neural network. Checking a voice that has not
	learned yet learns now, in a window with a progress bar and Cancel; the voice keeps what it learned next to itself.
	Switching a voice off takes effect within two seconds and keeps what was learned."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Fasih: voice networks"))
		self.voices = _premium_voices()
		s = wx.BoxSizer(wx.VERTICAL)
		s.Add(wx.StaticText(self, label=_("Checked Premium voices use a neural network, learned from the voice's own recordings, "
			"to choose which recorded pieces to join, so joins follow the way the speaker talks. A voice learns once, when you "
			"first check it (a few minutes); what it learned is kept with the voice, and only that voice uses it. "
			"Learn again forgets what the selected voice learned and learns it anew.")), 0, wx.ALL, 8)
		s.Add(wx.StaticText(self, label=_("&Premium voices:")), 0, wx.LEFT | wx.RIGHT, 8)
		self.list = wx.CheckListBox(self, choices=[self._label(n, d) for n, d in self.voices])
		for i, (n, d) in enumerate(self.voices):
			self.list.Check(i, self._on(d))
		self.list.Bind(wx.EVT_CHECKLISTBOX, self.onCheck)
		s.Add(self.list, 1, wx.EXPAND | wx.ALL, 8)
		if not self.voices:
			s.Add(wx.StaticText(self, label=_("No Premium voice is installed. Premium voices can be downloaded from the Fasih menu, Download voices.")), 0, wx.ALL, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		again = wx.Button(self, label=_("&Learn again"))
		again.Bind(wx.EVT_BUTTON, self.onAgain)
		again.Enable(bool(self.voices))
		row.Add(again, 0, wx.ALL, 8)
		close = wx.Button(self, wx.ID_CLOSE, _("&Close"))
		close.Bind(wx.EVT_BUTTON, lambda e: self.Destroy())
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.SetEscapeId(wx.ID_CLOSE)
		row.Add(close, 0, wx.ALL, 8)
		s.Add(row, 0, wx.ALIGN_RIGHT)
		self.SetSizerAndFit(s)
		self.CentreOnScreen()
		(self.list if self.voices else close).SetFocus()

	@staticmethod
	def _state(data):
		"""2.23: what the voice's network file says: None (not learned), "old" (learned by an older Fasih: 3.1.1, not
		used until the user has the voice learn again), or (how often it picks the recording that really
		follows, how often the plain comparison does)."""
		path = os.path.join(data, "join.fasihnet")
		try:
			with open(path, "rb") as f:
				head = f.read(48)
		except OSError:
			return None
		import struct
		if len(head) < 48:
			return "old"
		magic, version = struct.unpack("<II", head[:8])
		if magic != 0x314E4A46 or version != JOIN_NET_VERSION:
			return "old"
		acc_raw, acc_net = struct.unpack("<dd", head[32:48])
		return (acc_net, acc_raw)

	@classmethod
	def _on(cls, data):
		"""3.1.1: switched on and learned. A voice whose network is missing or old is shown unchecked, since it speaks
		without it; checking it has it learn. Nothing else starts learning."""
		return os.path.isfile(os.path.join(data, "join.on")) and isinstance(cls._state(data), tuple)

	@classmethod
	def _label(cls, name, data):
		st = cls._state(data)
		if st is None:
			state = _("not learned yet")
		elif st == "old":
			state = _("learned by an older Fasih, not used until it learns again")
		else:
			# Translators: how often a voice's network picks the recorded piece that really comes next, against the plain comparison
			state = _("learned: picks the right piece {net}% of the time, {plain}% without it").format(net=int(round(100 * st[0])), plain=int(round(100 * st[1])))
		on = cls._on(data)
		return "%s (%s%s)" % (name, state, "" if on else ", " + _("off"))

	def onAgain(self, evt):
		i = self.list.GetSelection()
		if i < 0:
			i = 0
		name, data = self.voices[i]
		if messageBox(_("Forget what {voice} learned and learn it again from its recordings? This takes a few minutes.").format(voice=name),
				_("Fasih: voice networks"), wx.YES_NO | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		for f in ("join.fasihnet", "join.fasihnet.part"):
			try:
				os.remove(os.path.join(data, f))
			except FileNotFoundError:
				pass
			except OSError:
				log.error("Fasih: forgetting a voice network", exc_info=True)
				messageBox(_("The setting could not be changed: the voice's folder cannot be written."), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
				return
		d = LearnDialog(self, name, data)
		ok = d.ShowModal() == wx.ID_OK
		d.Destroy()
		if ok:
			try:
				open(os.path.join(data, "join.on"), "w").close()
			except OSError:
				pass
		self.list.SetString(i, self._label(name, data))
		self.list.Check(i, self._on(data))
		self.list.SetSelection(i)
		self.list.SetFocus()

	def onCheck(self, evt):
		i = evt.GetInt()
		name, data = self.voices[i]
		flag = os.path.join(data, "join.on")
		try:
			if self.list.IsChecked(i):
				if not isinstance(self._state(data), tuple):
					d = LearnDialog(self, name, data)
					ok = d.ShowModal() == wx.ID_OK
					d.Destroy()
					if not ok:
						self.list.Check(i, False)
						return
					self.list.SetString(i, self._label(name, data))
					self.list.Check(i, True)
				open(flag, "w").close()
				self.list.SetString(i, self._label(name, data))
				self.list.Check(i, True)
				ui.message(_("Network on for {voice}").format(voice=name))
			else:
				if os.path.exists(flag):
					os.remove(flag)
				self.list.SetString(i, self._label(name, data))
				self.list.Check(i, False)
				ui.message(_("Network off for {voice}").format(voice=name))
		except OSError:
			log.error("Fasih: voice network switch", exc_info=True)
			messageBox(_("The setting could not be changed: the voice's folder cannot be written."), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
			self.list.Check(i, self._on(data))


class DictionaryDialog(wx.Dialog):

	def __init__(self, parent):
		super().__init__(parent, title=_("Fasih pronunciation dictionary"))
		self.folder, self.path = _dic_path()
		self.damaged = False
		try:
			with open(self.path, "r", encoding="utf-8") as f:
				self.entries = [e for e in json.load(f) if e.get("original") and e.get("replacement")]
		except FileNotFoundError:
			self.entries = []
		except Exception:
			# 2.2: a dictionary file that cannot be read is kept aside and said, never replaced by an empty list on OK
			log.error("Fasih: the dictionary file cannot be read", exc_info=True)
			self.entries = []
			self.damaged = True
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(wx.StaticText(self, label=_("&Entries:")), flag=wx.ALL, border=5)
		self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, size=(460, 260))
		self.list.AppendColumn(_("Written"), width=220)
		self.list.AppendColumn(_("Said as"), width=220)
		sizer.Add(self.list, proportion=1, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=5)
		row = wx.BoxSizer(wx.HORIZONTAL)
		for label, handler in ((_("&Add..."), self.onAdd), (_("&Edit..."), self.onEdit),
		                       (_("&Remove"), self.onRemove), (_("&Listen"), self.onListen)):
			b = wx.Button(self, label=label)
			b.Bind(wx.EVT_BUTTON, handler)
			row.Add(b, flag=wx.ALL, border=5)
		sizer.Add(row)
		sizer.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), flag=wx.ALL | wx.ALIGN_RIGHT, border=5)
		self.Bind(wx.EVT_BUTTON, self.onOk, id=wx.ID_OK)
		self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.onEdit)
		self.SetSizerAndFit(sizer)
		self.refresh()
		self.list.SetFocus()
		if self.damaged:
			wx.CallAfter(messageBox, _("Your dictionary file could not be read, so the list is empty. If you save, the damaged file "
			                           "is kept beside it as user-dic.json.damaged."), _("Fasih pronunciation dictionary"),
			             wx.OK | wx.ICON_WARNING, self)

	def refresh(self, select=0):
		self.list.DeleteAllItems()
		for e in self.entries:
			self.list.Append((e["original"], e["replacement"]))
		if self.entries:
			select = max(0, min(select, len(self.entries) - 1))
			self.list.Select(select)
			self.list.Focus(select)

	def _ask(self, title, e=None):
		d = EntryDialog(self, title, *(((e["original"], e["replacement"])) if e else ()))
		try:
			if d.ShowModal() != wx.ID_OK:
				return None
			o, r = d.original.GetValue().strip(), d.replacement.GetValue().strip()
			if o and not r:
				# 2.2: said, not silently dropped
				messageBox(_("The entry was not saved: \"Said as\" is empty."), title, wx.OK | wx.ICON_WARNING, self)
			return {"original": o, "replacement": r} if o and r else None
		finally:
			d.Destroy()

	def onAdd(self, evt):
		e = self._ask(_("Add entry"))
		if e:
			self.entries = [x for x in self.entries if x["original"] != e["original"]] + [e]
			self.refresh(len(self.entries) - 1)

	def onEdit(self, evt):
		i = self.list.GetFirstSelected()
		if i < 0:
			return
		e = self._ask(_("Edit entry"), self.entries[i])
		if e:
			self.entries[i] = e
			self.refresh(i)

	def onRemove(self, evt):
		i = self.list.GetFirstSelected()
		if i >= 0 and messageBox(_("Remove {word} from the dictionary?").format(word=self.entries[i]["original"]),
		                         _("Remove entry"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self) == wx.YES:
			del self.entries[i]
			self.refresh(i)

	def onListen(self, evt):
		i = self.list.GetFirstSelected()
		if i >= 0:
			_speak(self.entries[i]["replacement"])

	def onOk(self, evt):
		try:
			import os
			if self.damaged and os.path.exists(self.path):
				os.replace(self.path, self.path + ".damaged")
				self.damaged = False
			tmp = self.path + ".tmp"
			with open(tmp, "w", encoding="utf-8") as f:
				json.dump(self.entries, f, ensure_ascii=False, indent=1)
			import os
			os.replace(tmp, self.path)
		except Exception:
			log.error("Fasih: could not save the dictionary", exc_info=True)
			messageBox(_("The dictionary could not be saved."), _("Error"), style=wx.OK | wx.ICON_ERROR)
			return
		_reload_dictionary(self.folder)
		self.EndModal(wx.ID_OK)



# --- settings shared by the text window and the update checker (NVDA config, survives updates) ---
def _settings_path():
	import os
	return os.path.join(_dic_path()[0], "settings.json")


def _setting(key, default=None):
	try:
		with open(_settings_path(), encoding="utf-8") as f:
			return json.load(f).get(key, default)
	except Exception:
		return default


def _set_setting(key, value):
	try:
		with open(_settings_path(), encoding="utf-8") as f:
			d = json.load(f)
	except Exception:
		d = {}
	d[key] = value
	try:
		with open(_settings_path(), "w", encoding="utf-8") as f:
			json.dump(d, f, ensure_ascii=False, indent=1)
	except Exception:
		log.error("Fasih: settings not saved", exc_info=True)


# --- Tools > Fasih > Diacritize text -------------------------------------------------------------
# The diacritizers' display names (keep them in step with the Diacritizer setting in the driver).
_DIACRITIZERS = [("rawi_barq", _("Rawi + Barq (most accurate)")), ("rawi", _("Rawi")), ("shams", _("Barq (fastest)"))]
_MARKS_RE = None


def _tashkeel_module():
	"""Fasih's diacritizer module, shared with the speech engine when Fasih is speaking."""
	import importlib
	return importlib.import_module("synthDrivers.fasih.arabic.ar_tashkeel")


def _split_for_progress(text, limit=1500):
	"""Paragraphs, and sentences within long paragraphs: pieces that keep whole sentences
	together (the diacritizer needs the sentence around a word) but are small enough to show
	progress and to stop quickly. Joining the pieces gives back the text exactly."""
	import re
	pieces = []
	for para in re.split(r"(?<=\n)", text):
		if len(para) <= limit:
			pieces.append(para)
			continue
		cur = ""
		for sent in re.split(r"(?<=[.!?؟؛:۔])(?=\s)", para):
			if cur and len(cur) + len(sent) > limit:
				pieces.append(cur)
				cur = ""
			cur += sent
		if cur:
			pieces.append(cur)
	return [x for x in pieces if x]


def _read_text_file(path):
	"""Text from a .txt (UTF-8, UTF-16 or Windows Arabic) or .docx file."""
	import re
	if path.lower().endswith(".docx"):
		with zipfile.ZipFile(path) as z:
			xml = z.read("word/document.xml").decode("utf-8", "replace")
		# deleted text of tracked changes, and the codes of Word's fields (TOC, PAGEREF, PAGE...), are not the document's text
		xml = re.sub(r"<w:(delText|delInstrText|instrText)\b[^>]*>.*?</w:\1>", "", xml, flags=re.S)
		xml = re.sub(r"</w:p>", "\n", xml)
		xml = re.sub(r"<w:tab/>", "\t", xml)
		xml = re.sub(r"<[^>]+>", "", xml)
		import html
		return html.unescape(xml)
	raw = open(path, "rb").read()
	for enc in ("utf-8-sig", "utf-16", "cp1256"):
		try:
			t = raw.decode(enc)
			if enc != "utf-16" or raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
				return t
		except Exception:
			continue
	return raw.decode("utf-8", "replace")


# --- Tools > Fasih > Convert text to audio (2.2) ---------------------------------------------------------------------
_BOOK_WILDCARD = None


def _book_wildcard():
	return "|".join([
		_("Books and documents") + " (*.txt;*.docx;*.doc;*.odt;*.rtf;*.epub;*.fb2;*.htm;*.html;*.md;*.pdf)|*.txt;*.docx;*.doc;*.odt;*.rtf;*.epub;*.fb2;*.htm;*.html;*.xhtml;*.md;*.markdown;*.pdf",
		_("Text files") + " (*.txt)|*.txt",
		_("Word documents") + " (*.docx;*.doc)|*.docx;*.doc",
		_("All files") + " (*.*)|*.*"])


def _pause_label(ms):
	"""A choice of the pause settings of Convert text to audio."""
	if ms is None:
		# Translators: the pause between sentences or paragraphs is the one the voice makes when it speaks
		return _("As the voice pauses when it speaks")
	return _("{n} milliseconds").format(n=ms)


def _pause_setting(key, default, choices):
	"""A saved pause: "voice" for the voice's own pauses, else milliseconds; the default when it is not a choice."""
	v = _setting(key, "voice" if default is None else default)
	v = None if v == "voice" else v
	return v if v in choices else default


class ConvertDialog(wx.Dialog):
	"""Text, pasted or from a book or document, made into an audio file (WAV, MP3 or Opus) with a Fasih voice, its rate,
	pitch and volume chosen here. Works whichever synthesizer NVDA is using: the conversion has a Fasih voice of its own,
	so NVDA keeps speaking while it runs, and NVDA's Fasih settings are not changed."""

	_open = None

	def __init__(self, parent):
		super().__init__(parent, title=_("Convert text to audio"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		from synthDrivers.fasih import audio_out, convert
		self.audio_out, self.convert = audio_out, convert
		self.pairs = []             # (driver instance, its Target): the first lists the voices, the others are added to convert
		self.synth = None
		self._cancel = threading.Event()
		self._busy = False
		self._source = ""
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label=_("&Text to convert (type or paste it here, or open a book or document):")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
		self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_RICH2, size=(640, 200))
		main.Add(self.text, 1, wx.EXPAND | wx.ALL, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		b = wx.Button(self, label=_("&Open a book or document..."))
		b.Bind(wx.EVT_BUTTON, self.onOpen)
		row.Add(b, 0, wx.RIGHT, 8)
		b = wx.Button(self, label=_("&Paste"))
		b.Bind(wx.EVT_BUTTON, self.onPaste)
		row.Add(b, 0)
		main.Add(row, 0, wx.LEFT | wx.RIGHT, 8)
		grid = wx.FlexGridSizer(cols=2, vgap=6, hgap=8)
		grid.AddGrowableCol(1)
		grid.Add(wx.StaticText(self, label=_("&Voice:")), 0, wx.ALIGN_CENTER_VERTICAL)
		self.voice = wx.Choice(self, choices=[_("Loading the voices...")])
		self.voice.SetSelection(0)
		grid.Add(self.voice, 1, wx.EXPAND)
		grid.Add(wx.StaticText(self, label=_("Voice for &other languages:")), 0, wx.ALIGN_CENTER_VERTICAL)
		self.secondary = wx.Choice(self, choices=[""])
		grid.Add(self.secondary, 1, wx.EXPAND)
		self.sliders = {}
		for key, label in (("rate", _("&Rate:")), ("pitch", _("P&itch:")), ("volume", _("Vol&ume:"))):
			grid.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
			sl = wx.Slider(self, value=int(_setting("convert_" + key, 50)), minValue=0, maxValue=100)
			self.sliders[key] = sl
			grid.Add(sl, 1, wx.EXPAND)
		grid.Add((0, 0))
		self.boost = wx.CheckBox(self, label=_("Rate &boost"))
		self.boost.SetValue(bool(_setting("convert_boost", False)))
		grid.Add(self.boost, 0)
		# 2.22: how much silence goes between sentences and between paragraphs, or the voice's own pauses
		self.pauses = {}
		for key, label, default in (("sentence_pause", _("Pause between s&entences:"), convert.SENTENCE_PAUSE_MS),
				("paragraph_pause", _("Pause between paragrap&hs:"), convert.PARAGRAPH_PAUSE_MS)):
			grid.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
			ch = wx.Choice(self, choices=[_pause_label(ms) for ms in convert.PAUSE_CHOICES])
			ch.SetSelection(convert.PAUSE_CHOICES.index(_pause_setting("convert_" + key, default, convert.PAUSE_CHOICES)))
			self.pauses[key] = ch
			grid.Add(ch, 1, wx.EXPAND)
		grid.Add(wx.StaticText(self, label=_("&Format:")), 0, wx.ALIGN_CENTER_VERTICAL)
		self.formats = [f for f, _n in audio_out.FORMATS]
		self.format = wx.Choice(self, choices=[n for _f, n in audio_out.FORMATS])
		fmt = _setting("convert_format", "mp3")
		self.format.SetSelection(self.formats.index(fmt) if fmt in self.formats else 1)
		self.format.Bind(wx.EVT_CHOICE, self.onFormat)
		grid.Add(self.format, 1, wx.EXPAND)
		grid.Add(wx.StaticText(self, label=_("&Quality:")), 0, wx.ALIGN_CENTER_VERTICAL)
		self.quality = wx.Choice(self)
		grid.Add(self.quality, 1, wx.EXPAND)
		grid.Add(wx.StaticText(self, label=_("&Save as:")), 0, wx.ALIGN_CENTER_VERTICAL)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.path = wx.TextCtrl(self, value=_setting("convert_folder", "") and os.path.join(_setting("convert_folder", ""), _("Fasih audio") + ".mp3") or "")
		row.Add(self.path, 1, wx.EXPAND | wx.RIGHT, 8)
		b = wx.Button(self, label=_("&Browse..."))
		b.Bind(wx.EVT_BUTTON, self.onBrowse)
		row.Add(b, 0)
		grid.Add(row, 1, wx.EXPAND)
		main.Add(grid, 0, wx.EXPAND | wx.ALL, 8)
		self.gauge = wx.Gauge(self, range=100)
		self.gauge.SetName(_("Conversion progress"))     # 2.23: NVDA says what the bar is for, not only "progress bar"
		main.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
		self.status = wx.StaticText(self, label="")
		main.Add(self.status, 0, wx.EXPAND | wx.ALL, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.go = wx.Button(self, label=_("&Convert"))
		self.go.Bind(wx.EVT_BUTTON, self.onGo)
		self.go.Disable()
		row.Add(self.go, 0, wx.RIGHT, 8)
		self.stop = wx.Button(self, label=_("S&top"))
		self.stop.Bind(wx.EVT_BUTTON, lambda e: self._cancel.set())
		self.stop.Disable()
		row.Add(self.stop, 0, wx.RIGHT, 8)
		b = wx.Button(self, wx.ID_CLOSE, _("Cl&ose"))
		b.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		row.Add(b, 0)
		main.Add(row, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		self.SetSizerAndFit(main)
		self.onFormat()
		self.CentreOnScreen()
		self.text.SetFocus()
		ConvertDialog._open = self
		threading.Thread(target=self._start_voice, daemon=True).start()

	def _start_voice(self):
		try:
			t = self.convert.Target()
			s = self.convert.new_synth(t)
			self.pairs.append((s, t))
			voices = [(k, v.displayName) for k, v in s._get_availableVoices().items()]
			sec = [(k, v.displayName) for k, v in s._get_availableSecondaryvoices().items()]
			wx.CallAfter(self._voices_ready, s, voices, sec, None)
		except Exception as e:
			log.error("Fasih: the converter's voice could not start", exc_info=True)
			wx.CallAfter(self._voices_ready, None, [], [], e)

	def _voices_ready(self, s, voices, sec, err):
		if not self:
			if s:
				s.terminate()
				self.pairs = []
			return
		self.synth = s
		if err:
			self.voice.SetItems([_("Fasih could not start")])
			self.voice.SetSelection(0)
			self.status.SetLabel(_("Fasih could not start: {reason}").format(reason=err))
			return
		self.voice_ids = [k for k, _n in voices]
		self.voice.SetItems([n for _k, n in voices])
		want = _setting("convert_voice")
		if want not in self.voice_ids:
			try:
				import synthDriverHandler
				cur = synthDriverHandler.getSynth()
				want = cur.voice if cur and cur.name == "fasih" else s._get_voice()
			except Exception:
				want = s._get_voice()
		self.voice.SetSelection(self.voice_ids.index(want) if want in self.voice_ids else 0)
		self.sec_ids = [k for k, _n in sec]
		self.secondary.SetItems([n for _k, n in sec])
		w2 = _setting("convert_secondary", "auto")
		self.secondary.SetSelection(self.sec_ids.index(w2) if w2 in self.sec_ids else 0)
		self.go.Enable()
		self.Layout()

	def onFormat(self, evt=None):
		fmt = self.formats[self.format.GetSelection()]
		if fmt == "mp3":
			self.rates = list(self.audio_out.MP3_BITRATES)
			default = _setting("convert_mp3_kbps", 64)
		elif fmt == "opus":
			self.rates = list(self.audio_out.OPUS_BITRATES)
			default = _setting("convert_opus_kbps", 32)
		else:
			self.rates = []
		if self.rates:
			self.quality.SetItems([_("{kbps} kbps").format(kbps=k) for k in self.rates])
			self.quality.SetSelection(self.rates.index(default) if default in self.rates else 0)
			self.quality.Enable()
		else:
			self.quality.SetItems([_("Uncompressed (largest files)")])
			self.quality.SetSelection(0)
			self.quality.Disable()
		p = self.path.GetValue().strip()
		if p:
			self.path.SetValue(os.path.splitext(p)[0] + "." + fmt)

	def onPaste(self, evt):
		import api
		try:
			t = api.getClipData()
		except Exception:
			t = ""
		if t:
			self.text.WriteText(t)
		else:
			ui.message(_("The clipboard has no text"))

	def onOpen(self, evt):
		with wx.FileDialog(self, _("Open a book or document"), wildcard=_book_wildcard(), style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as d:
			if d.ShowModal() != wx.ID_OK:
				return
			path = d.GetPath()
		self.status.SetLabel(_("Reading {name}...").format(name=os.path.basename(path)))
		ui.message(_("Reading {name}").format(name=os.path.basename(path)))

		def read():
			from synthDrivers.fasih import book_text
			try:
				t = book_text.read(path)
				wx.CallAfter(self._loaded, path, t, None)
			except Exception as e:
				wx.CallAfter(self._loaded, path, "", e)
		threading.Thread(target=read, daemon=True).start()

	def _loaded(self, path, t, err):
		if not self:
			return
		if err:
			self.status.SetLabel("")
			messageBox(_("{name} could not be read: {reason}").format(name=os.path.basename(path), reason=err), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
			return
		if not t:
			self.status.SetLabel("")
			messageBox(_("{name} has no text that can be read.").format(name=os.path.basename(path)), _("Convert text to audio"), wx.OK | wx.ICON_WARNING, parent=self)
			return
		self.text.SetValue(t)
		self._source = path
		fmt = self.formats[self.format.GetSelection()]
		folder = os.path.dirname(self.path.GetValue().strip()) or os.path.dirname(path)
		self.path.SetValue(os.path.join(folder, os.path.splitext(os.path.basename(path))[0] + "." + fmt))
		words = len(t.split())
		self.status.SetLabel(_("{name}: {words} words").format(name=os.path.basename(path), words=words))
		ui.message(_("{name} loaded, {words} words").format(name=os.path.basename(path), words=words))
		self.text.SetFocus()

	def onBrowse(self, evt):
		fmt = self.formats[self.format.GetSelection()]
		cur = self.path.GetValue().strip()
		with wx.FileDialog(self, _("Save the audio as"), defaultDir=os.path.dirname(cur), defaultFile=os.path.basename(cur) or (_("Fasih audio") + "." + fmt),
				wildcard="%s (*.%s)|*.%s" % (fmt.upper(), fmt, fmt), style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as d:
			if d.ShowModal() == wx.ID_OK:
				p = d.GetPath()
				if not p.lower().endswith("." + fmt):
					p += "." + fmt
				self.path.SetValue(p)

	def onGo(self, evt):
		text = self.text.GetValue().strip()
		if not text:
			messageBox(_("There is no text to convert. Type or paste it, or open a book or document."), _("Convert text to audio"), wx.OK | wx.ICON_WARNING, parent=self)
			self.text.SetFocus()
			return
		fmt = self.formats[self.format.GetSelection()]
		path = self.path.GetValue().strip()
		if not path:
			self.onBrowse(None)
			path = self.path.GetValue().strip()
			if not path:
				return
		if not path.lower().endswith("." + fmt):
			path += "." + fmt
			self.path.SetValue(path)
		folder = os.path.dirname(path)
		if not folder or not os.path.isdir(folder):
			messageBox(_("The folder {folder} does not exist.").format(folder=folder or path), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
			return
		if os.path.exists(path) and messageBox(_("{name} already exists. Replace it?").format(name=os.path.basename(path)), _("Convert text to audio"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		kbps = self.rates[self.quality.GetSelection()] if self.rates else None
		voice = self.voice_ids[self.voice.GetSelection()]
		sec = self.sec_ids[self.secondary.GetSelection()] if self.sec_ids else "auto"
		vals = {k: sl.GetValue() for k, sl in self.sliders.items()}
		for k, v in (("convert_format", fmt), ("convert_voice", voice), ("convert_secondary", sec), ("convert_folder", folder)):
			_set_setting(k, v)
		vals["boost"] = self.boost.GetValue()
		for k, ch in self.pauses.items():
			vals[k] = self.convert.PAUSE_CHOICES[ch.GetSelection()]
		for k, v in vals.items():
			_set_setting("convert_" + k, "voice" if v is None else v)
		if kbps:
			_set_setting("convert_%s_kbps" % fmt, kbps)
		# 3.0: the same text with the same settings, stopped before it was saved, goes on where it stopped
		what = dict(vals, voice=voice, secondary=sec)
		second = self.pairs[0][0]._get_secondaryRate() if self.pairs else 50
		if second != 50:
			what["secondary_rate"] = second      # 3.1: the secondary voice's own speed changes the sound too
		key = self.convert.resume_key(text, what)
		jpath = os.path.join(globalVars.appArgs.configPath, "Fasih-config", "convert-resume", key + ".bin")
		journal = self.convert.Journal(jpath)
		kept = journal.done() if os.path.exists(jpath) else 0
		if kept:
			ans = messageBox(_("{n} parts of this text were already converted before the conversion stopped. Go on from there?\n\n"
				"Yes goes on where it stopped; No starts again from the beginning.").format(n=kept),
				_("Convert text to audio"), wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION, parent=self)
			if ans == wx.CANCEL:
				return
			if ans != wx.YES:
				journal.remove()
		self._busy = True
		self._cancel.clear()
		self.go.Disable()
		self.stop.Enable()
		self.gauge.SetValue(0)
		self.status.SetLabel(_("Converting..."))
		ui.message(_("Converting"))
		self._spoken = _SpokenProgress(window=self)
		title = os.path.splitext(os.path.basename(self._source or path))[0]
		threading.Thread(target=self._run, args=(text, fmt, path, kbps, voice, sec, vals, title, journal), daemon=True).start()

	def _run(self, text, fmt, path, kbps, voice, sec, vals, title, journal=None):
		import synthDriverHandler
		part = path + ".part"
		err = None
		secs = 0.0
		writer = None
		try:
			# several voices speak at once: one per processor core but one (left for NVDA), as many as free memory allows
			want = self.convert.workers_wanted(voice)
			wx.CallAfter(self.status.SetLabel, _("Preparing {n} voices...").format(n=want) if want > 1 else _("Converting..."))
			extra = []

			def add():
				try:
					t = self.convert.Target()
					extra.append((self.convert.new_synth(t), t))
				except Exception:
					log.debugWarning("Fasih: one more voice for the converter could not start", exc_info=True)
			starters = [threading.Thread(target=add, daemon=True) for _i in range(want - len(self.pairs))]
			for th in starters:
				th.start()
			for th in starters:
				th.join()
			self.pairs.extend(extra)
			for s, _t in self.pairs:
				self.convert.configure(s, voice, sec, vals["rate"], vals["pitch"], vals["volume"], vals["boost"])
			writer = self.audio_out.open_writer(fmt, part, kbps, title)
			t0 = time.time()

			def progress(done, total):
				pct = done * 100 // total
				left = (time.time() - t0) / done * (total - done)
				wx.CallAfter(self._progress, pct, left)
			skipped = []
			speed = 2.0 ** ((vals["rate"] - 50) / 50.0) * (2.3 if vals.get("boost") else 1.0)
			secs = self.convert.run(self.pairs[:max(1, want)], text, writer, synthDriverHandler.synthDoneSpeaking, progress, self._cancel,
				sentence_pause=vals.get("sentence_pause"), paragraph_pause=vals.get("paragraph_pause"), speed=speed,
				journal=journal, skipped=skipped)
			writer.close()
			writer = None
			os.replace(part, path)
			if journal is not None:
				journal.remove()
			self._skipped = skipped
			if skipped:
				# 3.0: what could not be said is listed beside the audio, so nothing is lost without a word
				try:
					with open(os.path.splitext(path)[0] + " - " + _("parts not converted") + ".txt", "w", encoding="utf-8") as f:
						for n, txt in skipped:
							f.write("%d: %s\n" % (n, txt))
				except OSError:
					log.error("Fasih: the list of parts not converted could not be written", exc_info=True)
		except self.convert.Cancelled:
			err = "cancelled"
		except Exception as e:
			log.error("Fasih: converting text to audio", exc_info=True)
			err = str(e) or type(e).__name__
		finally:
			if writer is not None:
				try:
					writer.close()
				except Exception:
					pass
			if err:
				try:
					os.remove(part)
				except OSError:
					pass
		wx.CallAfter(self._finished, path, err, secs)

	def _progress(self, pct, left):
		if not self:
			return
		self.gauge.SetValue(pct)
		m = int(left // 60)
		line = _("{pct}% done, about {min} minutes left").format(pct=pct, min=m) if m else _("{pct}% done, less than a minute left").format(pct=pct)
		self.status.SetLabel(line)
		if getattr(self, "_spoken", None) and self._spoken.due(pct):          # 2.22: the label is not announced; the same line is said every ten percent
			ui.message(line)

	def _finished(self, path, err, secs):
		self._busy = False
		if not self:
			return
		self.go.Enable()
		self.stop.Disable()
		if err == "cancelled":
			self.gauge.SetValue(0)
			self.status.SetLabel(_("Stopped. Convert the same text with the same settings to go on where it stopped."))
			ui.message(_("Conversion stopped"))
			return
		if err:
			self.status.SetLabel(_("The conversion failed: {reason}").format(reason=err))
			messageBox(_("The conversion failed: {reason}").format(reason=err), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
			return
		self.gauge.SetValue(100)
		length = _("{h} h {m} min").format(h=int(secs // 3600), m=int(secs % 3600 // 60)) if secs >= 3600 else _("{m} min {s} s").format(m=int(secs // 60), s=int(secs % 60))
		self.status.SetLabel(_("Saved {name} ({length}).").format(name=os.path.basename(path), length=length))
		ui.message(_("Conversion finished"))
		skipped = getattr(self, "_skipped", None) or []
		if skipped:
			messageBox(_("{n} part(s) could not be said and were left out. They are listed in a text file beside the audio.").format(n=len(skipped)),
				_("Convert text to audio"), wx.OK | wx.ICON_WARNING, parent=self)
		if messageBox(_("{name} is saved ({length}) in {folder}.\n\nOpen the folder?").format(name=os.path.basename(path), length=length, folder=os.path.dirname(path)),
				_("Convert text to audio"), wx.YES_NO | wx.ICON_INFORMATION, parent=self) == wx.YES:
			try:
				import subprocess
				subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
			except Exception:
				pass

	def onClose(self, evt):
		if self._busy:
			if messageBox(_("A conversion is under way. Stop it and close?"), _("Convert text to audio"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent=self) != wx.YES:
				return
			self._cancel.set()
		pairs, self.pairs, self.synth = self.pairs, [], None
		if pairs:
			def end():
				for _i in range(100):           # let a stopped conversion finish its clean-up first
					if not self._busy:
						break
					time.sleep(0.1)
				for s, _t in pairs:
					try:
						s.terminate()
					except Exception:
						log.debugWarning("Fasih: a converter voice did not stop cleanly", exc_info=True)
			threading.Thread(target=end, daemon=True).start()
		ConvertDialog._open = None
		self.Destroy()


class DiacritizeDialog(wx.Dialog):
	"""Diacritize Arabic text of any length with the diacritizer chosen here. Works whichever
	synthesizer NVDA is using."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Diacritize Arabic text"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self._cancel = threading.Event()
		self._busy = False
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label=_("&Text to diacritize:")), 0, wx.LEFT | wx.TOP, 8)
		self.input = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_RICH2, size=(640, 180))
		main.Add(self.input, 1, wx.EXPAND | wx.ALL, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		b = wx.Button(self, label=_("&Paste"))
		b.Bind(wx.EVT_BUTTON, self.onPaste)
		row.Add(b, 0, wx.RIGHT, 6)
		b = wx.Button(self, label=_("&Open file..."))
		b.Bind(wx.EVT_BUTTON, self.onOpen)
		row.Add(b, 0, wx.RIGHT, 6)
		main.Add(row, 0, wx.LEFT | wx.RIGHT, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label=_("Dia&critizer:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
		self.choices = self._available()
		self.lib = wx.Choice(self, choices=[n for _k, n in self.choices])
		keys = [k for k, _n in self.choices]
		want = _setting("windowDiacritizer", "rawi")
		self.lib.SetSelection(keys.index(want) if want in keys else 0)
		row.Add(self.lib, 1)
		main.Add(row, 0, wx.EXPAND | wx.ALL, 8)
		self.keep = wx.CheckBox(self, label=_("&Keep the harakat already in the text"))
		self.keep.SetValue(bool(_setting("windowKeepMarks", True)))
		main.Add(self.keep, 0, wx.LEFT | wx.RIGHT, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.go = wx.Button(self, label=_("&Diacritize"))
		self.go.Bind(wx.EVT_BUTTON, self.onGo)
		row.Add(self.go, 0, wx.RIGHT, 6)
		self.stop = wx.Button(self, label=_("&Stop"))
		self.stop.Bind(wx.EVT_BUTTON, lambda e: self._cancel.set())
		self.stop.Disable()
		row.Add(self.stop, 0)
		main.Add(row, 0, wx.ALL, 8)
		self.gauge = wx.Gauge(self, range=100)
		self.gauge.SetName(_("Diacritization progress"))     # 2.23: NVDA says what the bar is for, not only "progress bar"
		main.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
		self.status = wx.StaticText(self, label="")
		main.Add(self.status, 0, wx.ALL, 8)
		main.Add(wx.StaticText(self, label=_("&Result:")), 0, wx.LEFT, 8)
		self.output = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(640, 180))
		main.Add(self.output, 1, wx.EXPAND | wx.ALL, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		b = wx.Button(self, label=_("C&opy result"))
		b.Bind(wx.EVT_BUTTON, self.onCopy)
		row.Add(b, 0, wx.RIGHT, 6)
		b = wx.Button(self, label=_("Sa&ve result..."))
		b.Bind(wx.EVT_BUTTON, self.onSave)
		row.Add(b, 0, wx.RIGHT, 6)
		b = wx.Button(self, wx.ID_CLOSE, label=_("Close"))
		b.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		row.Add(b, 0)
		main.Add(row, 0, wx.ALL, 8)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		self.SetSizerAndFit(main)
		self.input.SetFocus()

	def _available(self):
		try:
			have = _tashkeel_module().available()
		except Exception:
			have = ["rawi"]
		out = [(k, n) for k, n in _DIACRITIZERS if k in have]
		return out or _DIACRITIZERS[:1]

	def onPaste(self, evt):
		data = wx.TextDataObject()
		if wx.TheClipboard.Open():
			try:
				if wx.TheClipboard.GetData(data):
					self.input.SetValue(data.GetText())
			finally:
				wx.TheClipboard.Close()
		self.input.SetFocus()

	def onOpen(self, evt):
		with wx.FileDialog(self, _("Open a text file"), wildcard=_("Text and Word files") + " (*.txt;*.docx)|*.txt;*.docx", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			try:
				self.input.SetValue(_read_text_file(fd.GetPath()))
			except Exception:
				log.error("Fasih: could not read file", exc_info=True)
				messageBox(_("The file could not be read."), _("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
		self.input.SetFocus()

	def onGo(self, evt):
		import re
		text = self.input.GetValue()
		if not text.strip() or self._busy:
			return
		key = self.choices[self.lib.GetSelection()][0]
		_set_setting("windowDiacritizer", key)
		_set_setting("windowKeepMarks", self.keep.GetValue())
		if not self.keep.GetValue():
			text = re.sub("[ً-ْٰ]", "", text)
		pieces = _split_for_progress(text)
		self._busy = True
		self._cancel.clear()
		self.go.Disable()
		self.stop.Enable()
		self.output.SetValue("")
		self.gauge.SetValue(0)
		self.status.SetLabel(_("Diacritizing..."))
		ui.message(_("Diacritizing"))           # 2.22: the start and the progress are said, not only shown
		self._spoken = _SpokenProgress(window=self)
		total = sum(len(x) for x in pieces) or 1

		def work():
			out, done, last = [], 0, 0.0
			t0 = time.time()
			try:
				T = _tashkeel_module()
				for piece in pieces:
					if self._cancel.is_set():
						break
					if re.search("[ء-ي]", piece):
						try:
							d = T.diacritize_strict(piece, backend=key, is_cancelled=self._cancel.is_set)
						except TypeError:
							d = T.diacritize_strict(piece, backend=key)
						out.append(d if d and d.strip() else piece)
					else:
						out.append(piece)
					done += len(piece)
					if time.time() - last > 0.3:
						last = time.time()
						wx.CallAfter(self._progress, done * 100 // total)
				err = None
			except Exception as e:
				log.error("Fasih: diacritization failed", exc_info=True)
				err = str(e)
			wx.CallAfter(self._finished, "".join(out), self._cancel.is_set(), err, time.time() - t0, len(pieces))

		threading.Thread(target=work, daemon=True).start()

	def _progress(self, pct):
		if not self:
			return
		self.gauge.SetValue(min(pct, 100))
		self.status.SetLabel(_("{pct}% done").format(pct=pct))
		if getattr(self, "_spoken", None) and self._spoken.due(pct):
			ui.message(_("{pct}% done").format(pct=pct))

	def _finished(self, result, cancelled, err, secs, n):
		if not self:
			return
		self._busy = False
		self.go.Enable()
		self.stop.Disable()
		self.output.SetValue(result)
		if err:
			msg = _("Diacritization failed: {err}").format(err=err)
		elif cancelled:
			msg = _("Stopped. The part done so far is in the result.")
		else:
			self.gauge.SetValue(100)
			msg = _("Done in {secs:.1f} seconds.").format(secs=secs)
		self.status.SetLabel(msg)
		import ui
		ui.message(msg)
		self.output.SetFocus()
		self.output.SetInsertionPoint(0)

	def onCopy(self, evt):
		text = self.output.GetValue()
		if text and wx.TheClipboard.Open():
			try:
				wx.TheClipboard.SetData(wx.TextDataObject(text))
			finally:
				wx.TheClipboard.Close()
			import ui
			ui.message(_("Copied"))

	def onSave(self, evt):
		text = self.output.GetValue()
		if not text:
			return
		with wx.FileDialog(self, _("Save the result"), wildcard=_("Text files") + " (*.txt)|*.txt", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			path = fd.GetPath()
			if not path.lower().endswith(".txt"):
				path += ".txt"
			try:
				with open(path, "w", encoding="utf-8-sig") as f:
					f.write(text)
			except Exception:
				log.error("Fasih: could not save", exc_info=True)
				messageBox(_("The file could not be saved."), _("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)

	def onClose(self, evt):
		self._cancel.set()
		self.Destroy()


# --- Tools > Fasih > Check for updates -----------------------------------------------------------
RELEASES_API = "https://api.github.com/repos/riadassoum/Fasih/releases?per_page=30"
RELEASES_PAGE = "https://github.com/riadassoum/Fasih/releases"


def _vkey(v):
	"""Version sort key: 1.3 > 1.3-rc1 > 1.3-beta9 > 1.3-beta2 > 1.2.1; a "v" prefix is ignored."""
	import re
	m = re.match(r"\s*v?(\d+(?:\.\d+)*)(?:[-. _]?(alpha|beta|rc|a|b)[-. ]?(\d*))?", str(v).lower())
	if not m:
		return None
	nums = [int(x) for x in m.group(1).split(".")] + [0, 0]
	stage = {"alpha": 0, "a": 0, "beta": 1, "b": 1, "rc": 2}.get(m.group(2), 3)
	return tuple(nums[:3]) + (stage, int(m.group(3) or 0))


def _is_prerelease_version(v):
	k = _vkey(v)
	return bool(k) and k[3] < 3


def _current_version():
	try:
		return addonHandler.getCodeAddon().version
	except Exception:
		return "0"


def _latest_release(include_betas):
	"""The newest Fasih release (or None): version, changelog, add-on asset (url, size, sha256)."""
	r = requests.get(RELEASES_API, timeout=TIMEOUT, headers={"Accept": "application/vnd.github+json"})
	r.raise_for_status()
	best, found = None, []
	for rel in r.json():
		if rel.get("draft"):
			continue
		ver = (rel.get("tag_name") or "").strip()
		key = _vkey(ver)
		if key is None:          # the "voices" release and anything else that is not a version
			continue
		if (rel.get("prerelease") or key[3] < 3) and not include_betas:
			continue
		asset = next((a for a in rel.get("assets", []) if a.get("name", "").endswith(".nvda-addon")), None)
		if not asset:
			continue
		found.append((key, ver.lstrip("vV"), (rel.get("body") or "").strip()))
		if best is None or key > best["key"]:
			digest = asset.get("digest") or ""
			best = {"key": key, "version": ver.lstrip("vV"), "notes": rel.get("body") or "",
			        "url": asset.get("browser_download_url"), "size": asset.get("size") or 0,
			        "sha256": digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else "",
			        "page": rel.get("html_url") or RELEASES_PAGE, "name": rel.get("name") or ver}
	if best:
		best["history"] = sorted(found, reverse=True)
	return best


def _notes_since(rel, current):
	"""What is new for this user: the latest version is installed at once, however old the one they have, so the changes
	of every version in between are shown too, newest first."""
	now = _vkey(current)
	missed = [(v, body) for k, v, body in rel.get("history", []) if body and now and now < k <= rel["key"]]
	if len(missed) < 2:
		return rel["notes"]
	out = []
	for v, body in missed:
		if not re.match(r"#.*(?<![\d.])" + re.escape(v) + r"(?![\d.]*\d)", body):     # its own heading does not name it
			body = "## %s\n\n%s" % (v, body)
		out.append(body)
	return "\n\n".join(out)


def _pack_updates():
	"""Installed Fasih voice packs that have a newer version in voices.json: [(name, old, new)]."""
	import os
	out = []
	try:
		fv = requests.get(FASIH_URL, timeout=TIMEOUT).json()
	except Exception:
		return out
	base = os.path.join(globalVars.appArgs.configPath, "addons")
	for v in fv.get("voices", []):
		# a language pack (German, Norwegian, Turkish) is installed under its own name (FasihVoiceBundle)
		prefix = "RHVoice-language-fasih-" if v.get("kind") == "language" else "RHVoice-voice-fasih-"
		path = os.path.join(base, prefix + str(v.get("id", v.get("name"))))
		if not os.path.isdir(path):
			continue
		try:
			old = addonHandler.Addon(path).version
		except Exception:
			continue
		if _newer(v.get("version"), old):
			out.append((v.get("name"), old, v.get("version")))
	return out


class UpdateDialog(wx.Dialog):
	"""A new Fasih version: what changed, and what to do about it."""

	def __init__(self, parent, rel, current, packs):
		super().__init__(parent, title=_("Fasih update available"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.choice = None
		main = wx.BoxSizer(wx.VERTICAL)
		kind = _("beta version") if _is_prerelease_version(rel["version"]) else _("version")
		head = _("A new Fasih {kind} is available: {new}. You have {cur}.").format(kind=kind, new=rel["version"], cur=current)
		if packs:
			head += " " + _("Updates are also available for these voices: {names}.").format(names=", ".join(n for n, _o, _v in packs))
		main.Add(wx.StaticText(self, label=head), 0, wx.ALL, 8)
		main.Add(wx.StaticText(self, label=_("&What's new:")), 0, wx.LEFT, 8)
		notes = wx.TextCtrl(self, value=_notes_since(rel, current) or _("(no notes for this release)"), style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(600, 260))
		main.Add(notes, 1, wx.EXPAND | wx.ALL, 8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		for label, code in ((_("&Download and install"), "install"), (_("&Skip this version"), "skip"), (_("Remind me &later"), "later")):
			b = wx.Button(self, label=label)
			b.Bind(wx.EVT_BUTTON, lambda e, c=code: self._done(c))
			row.Add(b, 0, wx.RIGHT, 6)
		main.Add(row, 0, wx.ALL, 8)
		self.Bind(wx.EVT_CHAR_HOOK, lambda e: self._done("later") if e.GetKeyCode() == wx.WXK_ESCAPE else e.Skip())
		self.SetSizerAndFit(main)
		notes.SetFocus()

	def _done(self, code):
		self.choice = code
		self.EndModal(wx.ID_OK)


def _check_update_bundle(path, version):
	"""2.22: the downloaded file is a Fasih add-on of the version the release advertises, or the reason it is not."""
	try:
		with zipfile.ZipFile(path) as z:
			raw = z.read("manifest.ini").decode("utf-8", "replace")
	except Exception:
		return _("the downloaded file is not an NVDA add-on")
	fields = {}
	for line in raw.splitlines():
		if "=" in line:
			k, v = line.split("=", 1)
			fields[k.strip().lower()] = v.strip().strip('"').strip()
	if fields.get("name") != "fasih":
		return _("the downloaded file is not Fasih")
	if _vkey(fields.get("version")) is None or _vkey(fields.get("version")) != _vkey(version):
		return _("the downloaded file is Fasih {got}, not {want}").format(got=fields.get("version") or "?", want=version)
	return None


class _UpdateDownloader(threading.Thread):
	"""Download the add-on, check its size and SHA-256 against GitHub's, then install it. 2.22: a release without a
	SHA-256 is not installed, and the file must be Fasih of the advertised version."""

	def __init__(self, rel):
		super().__init__(daemon=True)
		self.rel = rel
		self.cancelled = False
		self.dlg = wx.ProgressDialog(_("Updating Fasih"), _("Downloading Fasih {v}...").format(v=rel["version"]), maximum=100, parent=gui.mainFrame, style=wx.PD_APP_MODAL | wx.PD_AUTO_HIDE | wx.PD_CAN_ABORT | wx.PD_ELAPSED_TIME | wx.PD_REMAINING_TIME)
		self._spoken = _SpokenProgress(window=self.dlg)

	def _tick(self, pct, got, total):
		try:
			cont, _skip = self.dlg.Update(min(pct, 99), _("Downloaded {got} of {total}").format(got=_size(got), total=_size(total)))
			if not cont:
				self.cancelled = True
		except Exception:
			pass
		if not self.cancelled and self._spoken.due(pct):     # 2.22: the progress dialog is not announced
			ui.message(_("{pct}% downloaded").format(pct=pct))

	def run(self):
		import os
		err = None
		path = None
		try:
			if not re.fullmatch(r"[0-9a-f]{64}", self.rel.get("sha256") or ""):
				# a release whose file has no checksum on GitHub cannot be checked, so it is not installed
				raise _UpdateRefused(_("this release has no checksum to check the download against"))
			# a fresh folder only this download uses, not a fixed name another program could have put there first
			path = os.path.join(tempfile.mkdtemp(prefix="fasih-update-"), "Fasih.nvda-addon")
			h = hashlib.sha256()
			with requests.get(self.rel["url"], stream=True, timeout=TIMEOUT) as r:
				r.raise_for_status()
				total = int(r.headers.get("Content-Length") or self.rel["size"] or 0)
				got, last = 0, 0
				with open(path, "wb") as f:
					for chunk in r.iter_content(1 << 16):
						if self.cancelled:
							break
						f.write(chunk)
						h.update(chunk)
						got += len(chunk)
						if total and time.time() - last > 0.25:
							last = time.time()
							wx.CallAfter(self._tick, got * 100 // total, got, total)
			if self.cancelled:
				err = "cancelled"
			elif self.rel["size"] and got != self.rel["size"]:
				err = _("the download is incomplete")
			elif h.hexdigest() != self.rel["sha256"]:
				err = _("the downloaded file does not match the release (checksum mismatch)")
			else:
				err = _check_update_bundle(path, self.rel["version"])
		except _UpdateRefused as e:
			err = str(e)
		except Exception as e:
			log.error("Fasih: update download failed", exc_info=True)
			err = str(e)
		wx.CallAfter(self._finish, path, err)

	def _finish(self, path, err):
		import os
		try:
			self.dlg.Destroy()
		except Exception:
			pass
		if err:
			try:
				if path:
					shutil.rmtree(os.path.dirname(path), ignore_errors=True)
			except Exception:
				pass
			if err != "cancelled":
				if messageBox(_("Fasih could not be updated: {err}. Open the download page instead?").format(err=err), _("Fasih update"), style=wx.YES_NO | wx.ICON_ERROR) == wx.YES:
					import webbrowser
					webbrowser.open(self.rel["page"])
			return
		ui.message(_("Fasih {v} is downloaded and checked; NVDA asks next whether to install it.").format(v=self.rel["version"]))
		_install_addon_file(path)


class _UpdateRefused(Exception):
	pass


def _nvda_install(path):
	"""NVDA installs an add-on file as when Windows opens one: its questions, then the offer to restart. 3.2:
	addonGui.installAddon, called before, leaves that offer to its caller, so none was ever made."""
	from gui import addonGui
	if hasattr(addonGui, "handleRemoteAddonInstall"):
		addonGui.handleRemoteAddonInstall(path)
	elif addonGui.installAddon(gui.mainFrame, path):
		wx.CallAfter(promptUserForRestart)


def _install_addon_file(path):
	"""Hand the add-on to NVDA's installer; fall back to a direct install with our own restart prompt, then to
	opening the file."""
	import os
	try:
		_nvda_install(path)
		return
	except Exception:
		log.debugWarning("Fasih: NVDA's add-on installer failed", exc_info=True)
	try:
		addonHandler.installAddonBundle(addonHandler.AddonBundle(path))
		promptUserForRestart()
		return
	except Exception:
		log.debugWarning("Fasih: direct install failed", exc_info=True)
	try:
		os.startfile(path)
	except Exception:
		log.error("Fasih: could not open the update", exc_info=True)


class _UpdateChecker(object):
	"""Checks GitHub for a newer Fasih (and newer voice packs) on request, and once a day at
	start-up when automatic checking is on."""

	def __init__(self, plugin):
		self.plugin = plugin
		self.running = False

	def check(self, manual):
		if self.running:
			if manual:            # 2.22: a second request while one runs is answered, not ignored
				ui.message(_("Fasih is already checking for updates"))
			return
		self.running = True
		include_betas = bool(_setting("updateBetas", False)) or _is_prerelease_version(_current_version())

		def work():
			res, err = None, None
			try:
				res = (_latest_release(include_betas), _pack_updates())
			except Exception as e:
				log.debugWarning("Fasih: update check failed", exc_info=True)
				err = e
			wx.CallAfter(self._result, res, err, manual)

		threading.Thread(target=work, daemon=True).start()

	def _result(self, res, err, manual):
		self.running = False
		_set_setting("lastUpdateCheck", time.time())
		current = _current_version()
		if err or res is None:
			if manual:
				messageBox(_("Could not check for updates. Check your internet connection."), _("Fasih update"), style=wx.OK | wx.ICON_WARNING)
			return
		rel, packs = res
		newer = rel is not None and (_vkey(current) is None or rel["key"] > _vkey(current))
		if newer and not manual:
			# 2.2: the automatic check no longer opens a dialog unasked over whatever the user is doing; it says so once
			if _setting("skippedVersion") != rel["version"]:
				ui.message(_("Fasih {new} is available. To see what is new and install it: NVDA menu, Tools, Fasih, Check for updates.").format(new=rel["version"]))
			return
		if newer:
			gui.mainFrame.prePopup()
			try:
				d = UpdateDialog(gui.mainFrame, rel, current, packs)
				d.ShowModal()
				choice = d.choice
				d.Destroy()
			finally:
				gui.mainFrame.postPopup()
			if choice == "install":
				_UpdateDownloader(rel).start()
			elif choice == "skip":
				_set_setting("skippedVersion", rel["version"])
			return
		if packs and not manual:
			ui.message(_("Newer versions of Fasih voices are available: NVDA menu, Tools, Fasih, Check for updates."))
			return
		if packs:
			names = ", ".join("%s %s" % (n, v) for n, _o, v in packs)
			if messageBox(_("Fasih is up to date, but newer versions of these voices are available: {names}. Open Download voices to update them?").format(names=names), _("Fasih update"), style=wx.YES_NO | wx.ICON_INFORMATION) == wx.YES:
				self.plugin.onVoices()
			return
		if manual:
			if rel is not None and _vkey(current) and rel["key"] < _vkey(current):
				msg = _("You have Fasih {cur}, newer than the latest published release ({new}).").format(cur=current, new=rel["version"])
			else:
				msg = _("Fasih {cur} is up to date, and so are your voices.").format(cur=current)
			messageBox(msg, _("Fasih update"), style=wx.OK | wx.ICON_INFORMATION)

	def maybe_auto(self):
		if not _setting("autoUpdateCheck", True):
			return
		if time.time() - float(_setting("lastUpdateCheck", 0) or 0) < 20 * 3600:
			return
		self.check(manual=False)


# --- Phonon voices (2.23): optional downloads, listed live from where their authors publish them -------------------
# The runtime (ptts_ffi.dll, libunwind.dll) and the base model come inside OnjLouis's Phonon add-on release
# (github.com/OnjLouis/phononNVDA, its latest release; only those files are kept), the other languages are his language
# packs, and the voices' languages and genders come from Gradium's voice catalogue (huggingface.co/gradium/phonon-voices).
# Opening the window reads these three lists (a few kilobytes); nothing else is downloaded until a component is checked
# and Download is pressed. Each download is checked against the SHA-256 its publisher gives for it.
_PH_REPO = "OnjLouis/phononNVDA"
_PH_RELEASE = "https://api.github.com/repos/%s/releases/latest" % _PH_REPO
_PH_DOWNLOAD = "https://github.com/%s/releases/download/" % _PH_REPO
_PH_PACKS = "https://raw.githubusercontent.com/%s/main/addon/data/phonon-language-packs.json" % _PH_REPO
_PH_VOICES = "https://huggingface.co/gradium/phonon-voices/resolve/main/voices.jsonl"
# Fasih's own files, beside its voices: a newer build of the runtime (Gradium's xn-ptts, MIT or Apache 2.0, built for
# processors with AVX2), which hands each frame over as soon as it is made and runs faster, and the 8-bit Arabic model
# Gradium publishes with phonon-40m-ar (smaller and faster than model.safetensors; same licence, CC BY-NC 4.0).
# Each comes with the component it belongs to and is checked against its SHA-256 here.
_FASIH_FILES = "https://github.com/riadassoum/Fasih/releases/download/voices/"
_PH_FAST = {"url": _FASIH_FILES + "ptts_ffi.dll", "size": 14684672,
	"sha256": "aa34b5ae6ec2532f34cc1bc592996c518ebd6cc21f31d6b9bc2b5c3cfb8dc3b5"}
_PH_Q8 = {"ar": {"url": _FASIH_FILES + "model.q8.gguf", "size": 74553568,
	"sha256": "116cf5247d91a9183950552a6f82ecfcbbec6ee1d2b10c4afce3bc9cfaa91385"}}


def _cpu_avx2():
	"""Whether this processor runs Fasih's runtime build (AVX2). Only Windows uses it."""
	if os.name != "nt":
		return False
	try:
		import ctypes
		return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))   # PF_AVX2_INSTRUCTIONS_AVAILABLE
	except Exception:
		return False


def _extra_field(kind):
	"""Where the manifest records Fasih's file of a component: the runtime build, or a model's 8-bit weights."""
	return "fast" if kind == "runtime" else "q8"
# what is kept from the Phonon add-on: its runtime, its base model, and the licences that come with them
_PH_RUNTIME_MEMBERS = {
	"synthDrivers/phononLocal/bin/ptts_ffi.dll": "bin/ptts_ffi.dll",
	"synthDrivers/phononLocal/bin/libunwind.dll": "bin/libunwind.dll",
	"data/phonon/": "models/base/",
	"doc/en/Licenses/": "licenses/",
}


def _phonon_module():
	import sys
	for name, mod in list(sys.modules.items()):
		if name.endswith("synthDrivers.fasih.phonon") and mod is not None:
			return mod
	import importlib.util
	path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "synthDrivers", "fasih", "phonon.py")
	spec = importlib.util.spec_from_file_location("fasih_phonon_gui", path)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


def _phonon_catalogue():
	"""What can be downloaded now: [{"kind": "runtime"|"model", "key", "url", "sha256", "size", "version"}] and Gradium's
	voices ({name: {language, locale, gender, description}}). Raises when the lists cannot be read."""
	items = []
	r = requests.get(_PH_RELEASE, timeout=TIMEOUT, headers={"Accept": "application/vnd.github+json"})
	r.raise_for_status()
	rel = r.json()
	asset = next((a for a in rel.get("assets", []) if a.get("name") == "phonon-update.json"), None)
	if asset:
		u = requests.get(asset["browser_download_url"], timeout=TIMEOUT)
		u.raise_for_status()
		upd = u.json()
		url = str(upd.get("url", ""))
		sha = str(upd.get("sha256", ""))
		# only a file of OnjLouis's own releases, with its hash, is taken
		if url.startswith(_PH_DOWNLOAD) and re.fullmatch("[0-9a-f]{64}", sha):
			items.append({"kind": "runtime", "key": "runtime", "url": url, "sha256": sha, "size": int(upd.get("size") or 0),
				"version": str(upd.get("version", ""))})
			if _cpu_avx2():
				items[-1]["extra"] = dict(_PH_FAST, key="runtime-fast")
	p = requests.get(_PH_PACKS, timeout=TIMEOUT)
	p.raise_for_status()
	for code, e in sorted(p.json().items()):
		if not re.fullmatch("[a-z]{2,3}", code) or not isinstance(e, dict) or not re.fullmatch("[0-9a-f]{64}", str(e.get("sha256", ""))):
			continue
		ver = str(e.get("version", "1"))
		if not re.fullmatch("[0-9A-Za-z.\\-]+", ver):
			continue
		items.append({"kind": "model", "key": code, "url": "%slanguage-packs-v%s/phonon-%s.zip" % (_PH_DOWNLOAD, ver, code),
			"sha256": e["sha256"], "size": int(e.get("size") or 0), "version": ver})
		if code in _PH_Q8:
			items[-1]["extra"] = dict(_PH_Q8[code], key=code + "-q8")
	voices = {}
	try:
		v = requests.get(_PH_VOICES, timeout=TIMEOUT)
		v.raise_for_status()
		for line in v.text.splitlines():
			try:
				d = json.loads(line)
			except ValueError:
				continue
			if isinstance(d, dict) and d.get("name"):
				voices[d["name"]] = {k: d.get(k) for k in ("language", "locale", "gender", "description")}
	except Exception:
		log.debugWarning("Fasih: Gradium's Phonon voice catalogue could not be read", exc_info=True)
	return items, voices


def _phonon_place(item, path, base):
	"""Puts one downloaded component in the Phonon folder; returns the manifest change as (kind, key, entry)."""
	saved = []
	with zipfile.ZipFile(path) as z:
		if item["kind"] == "runtime":
			pairs = []
			for member, dest in _PH_RUNTIME_MEMBERS.items():
				if member.endswith("/"):
					pairs += [(n, dest + n[len(member):]) for n in z.namelist() if n.startswith(member) and not n.endswith("/")]
				elif member in z.namelist():
					pairs.append((member, dest))
		else:
			pairs = [(n, "models/%s/%s" % (item["key"], n)) for n in z.namelist() if not n.endswith("/")]
		for member, dest in pairs:
			parts = [x for x in dest.split("/") if x]
			if any(x in ("..", ".") or ":" in x or "\\" in x for x in parts):
				continue                                  # nothing is written outside the Phonon folder
			target = os.path.join(base, *parts)
			os.makedirs(os.path.dirname(target), exist_ok=True)
			with z.open(member) as f_in, open(target + ".part", "wb") as f_out:
				shutil.copyfileobj(f_in, f_out)
			os.replace(target + ".part", target)
			saved.append("/".join(parts))
	def languages(d):
		try:
			with open(os.path.join(base, *d.split("/"), "config.json"), encoding="utf-8") as f:
				return [str(x) for x in json.load(f).get("languages", [])]
		except (OSError, ValueError):
			return []
	if item["kind"] == "runtime":
		if "bin/ptts_ffi.dll" not in saved:
			raise RuntimeError("the Phonon release holds no runtime")
		return [("runtime", None, {"files": ["bin/ptts_ffi.dll", "bin/libunwind.dll"], "library": "bin/ptts_ffi.dll",
					"version": item["version"], "sha256": item["sha256"]}),
				("models", "base", {"dir": "models/base", "languages": languages("models/base") or ["en", "fr", "de", "es", "pt"],
					"version": item["version"], "sha256": item["sha256"], "with_runtime": True})]
	d = "models/%s" % item["key"]
	return [("models", item["key"], {"dir": d, "languages": languages(d) or [item["key"]], "version": item["version"],
		"sha256": item["sha256"]})]


def _phonon_place_extra(item, path, base):
	"""Puts Fasih's file of a component in place (the runtime build over OnjLouis's, or the 8-bit Arabic weights,
	which make model.safetensors unneeded); returns the manifest change as (kind, key, field, sha256)."""
	if item["kind"] == "runtime":
		# 3.0: beside OnjLouis's, which takes over if this one cannot start on this computer
		target = os.path.join(base, "bin", "ptts_ffi_fast.dll")
	else:
		target = os.path.join(base, "models", item["key"], "model.q8.gguf")
	os.makedirs(os.path.dirname(target), exist_ok=True)
	shutil.copyfile(path, target + ".part")
	os.replace(target + ".part", target)
	if item["kind"] != "runtime":
		try:
			os.remove(os.path.join(base, "models", item["key"], "model.safetensors"))
		except OSError:
			pass
	return (item["kind"], item["key"], _extra_field(item["kind"]), item["extra"]["sha256"])


def _safetensors_ok(path):
	"""Whether a file looks like a safetensors file (an 8-byte header length, then a JSON header)."""
	try:
		with open(path, "rb") as f:
			n = int.from_bytes(f.read(8), "little")
			if not 2 <= n <= 100 * 1024 * 1024:
				return False
			return isinstance(json.loads(f.read(n).decode("utf-8")), dict)
	except (OSError, ValueError, UnicodeDecodeError):
		return False


def _phonon_engine():
	"""The running Fasih's Phonon engine (its hosts hold the files open), or None."""
	try:
		import synthDriverHandler
		synth = synthDriverHandler.getSynth()
		if synth is not None and synth.name == "fasih":
			return getattr(synth, "_phonon", None)
	except Exception:
		pass
	return None


class PhononVoicesDialog(wx.Dialog):
	"""Fasih menu > Phonon voices: Gradium's Phonon voices, as their authors publish them today. Arabic voices join
	Fasih's voices; the others are secondary voices. Settings opens Phonon's own options."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Phonon voices"))
		self.pm = _phonon_module()
		self.base = self.pm.folder()
		self.items, self.voices_info = [], {}
		sizer = wx.BoxSizer(wx.VERTICAL)
		intro = wx.StaticText(self, label=_(
			"Phonon voices are optional and are not part of Fasih: Gradium's Phonon model, with the runtime and language packs "
			"OnjLouis publishes for his Phonon add-on. The list below is what they publish today; nothing is downloaded until "
			"you check it and press Download. The engine comes with English, French, German, Spanish and Portuguese voices; "
			"Arabic and other languages are packs. Arabic Phonon voices are Fasih voices and read Fasih's diacritics and yours; "
			"the others are secondary voices, which read Latin text. They run in a separate program, never inside NVDA, and "
			"are not for commercial use (CC BY-NC 4.0). On a processor with AVX2 (most from 2013 on), Fasih adds its own faster build "
			"of the engine, and Arabic comes with Gradium's smaller 8-bit model. Add voice file adds a voice made for an "
			"installed language, such as one you cloned."))
		intro.Wrap(560)
		sizer.Add(intro, flag=wx.ALL, border=8)
		self.status = wx.StaticText(self, label=_("Looking for Phonon voices..."))
		sizer.Add(self.status, flag=wx.LEFT | wx.RIGHT, border=8)
		sizer.Add(wx.StaticText(self, label=_("&Components:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=8)
		self.list = wx.CheckListBox(self, size=(560, 200))
		sizer.Add(self.list, flag=wx.EXPAND | wx.ALL, border=8)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.installButton = wx.Button(self, label=_("&Download checked"))
		self.removeButton = wx.Button(self, label=_("&Remove checked"))
		self.addButton = wx.Button(self, label=_("&Add voice file..."))
		self.settingsButton = wx.Button(self, label=_("&Settings..."))
		close = wx.Button(self, wx.ID_CLOSE, _("&Close"))
		for b in (self.installButton, self.removeButton, self.addButton, self.settingsButton, close):
			buttons.Add(b, flag=wx.RIGHT, border=6)
		sizer.Add(buttons, flag=wx.ALIGN_RIGHT | wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onInstall, self.installButton)
		self.Bind(wx.EVT_BUTTON, self.onRemove, self.removeButton)
		self.Bind(wx.EVT_BUTTON, self.onAddVoice, self.addButton)
		self.Bind(wx.EVT_BUTTON, lambda e: PhononSettingsDialog(self).ShowModal(), self.settingsButton)
		self.Bind(wx.EVT_BUTTON, lambda e: self.Close(), close)
		self.Bind(wx.EVT_CHECKLISTBOX, self.onToggle, self.list)
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.SetEscapeId(wx.ID_CLOSE)
		self.SetSizerAndFit(sizer)
		self.installButton.Disable()
		self.refresh()
		self.CentreOnScreen()
		self.list.SetFocus()
		threading.Thread(target=self._fetch, name="FasihPhononCatalogue", daemon=True).start()

	def _fetch(self):
		try:
			items, voices = _phonon_catalogue()
			err = None
		except Exception as e:
			log.error("Fasih: the Phonon voice lists could not be read", exc_info=True)
			items, voices, err = [], {}, _plain_download_error(e)
		wx.CallAfter(self._fetched, items, voices, err)

	def _fetched(self, items, voices, err):
		if not self:
			return
		self.items, self.voices_info = items, voices
		if err:
			self.status.SetLabel(_("The list of Phonon voices could not be read. {error} Installed components are listed.").format(error=err))
		elif not items:
			self.status.SetLabel(_("No Phonon voices are published at the moment. Installed components are listed."))
		else:
			self.status.SetLabel(_("Phonon voices published today: check what you want, then press Download checked."))
		self.installButton.Enable(bool(items))
		self.refresh()
		ui.message(self.status.GetLabel())

	@staticmethod
	def _language(code):
		try:
			name = languageHandler.getLanguageDescription(code)
		except Exception:
			name = None
		return name or code

	def _rows(self):
		"""[(item or None, key, kind)]: the published components, then installed ones no longer published."""
		m = self.pm.read_manifest(self.base)
		rows = [(it, it["key"], it["kind"]) for it in self.items]
		known = {it["key"] for it in self.items}
		if m.get("runtime") and "runtime" not in known:
			rows.insert(0, (None, "runtime", "runtime"))
		for key in m["models"]:
			if key != "base" and key not in known:
				rows.append((None, key, "model"))
		return rows

	def _installed(self, m, key, kind):
		if kind == "runtime":
			return bool(self.pm.runtime_library(self.base, m))
		return key in self.pm.models(self.base, m)

	def _needs(self, m, it, key, kind):
		"""What a checked component needs: "all" (it and Fasih's file of it), "extra" (only Fasih's file), or None."""
		entry = (m.get("runtime") if kind == "runtime" else m["models"].get(key)) or {}
		if not self._installed(m, key, kind) or entry.get("sha256") != it["sha256"]:
			return "all"
		ex = it.get("extra")
		if ex and entry.get(_extra_field(kind)) != ex["sha256"]:
			return "extra"
		return None

	def refresh(self):
		m = self.pm.read_manifest(self.base)
		self.rows = self._rows()
		self.list.Clear()
		for it, key, kind in self.rows:
			if kind == "runtime":
				label = _("Phonon engine, with English, French, German, Spanish and Portuguese voices")
			else:
				label = _("{language} voices").format(language=self._language(key))
			installed = self._installed(m, key, kind)
			entry = (m.get("runtime") if kind == "runtime" else m["models"].get(key)) or {}
			if installed and it and entry.get("sha256") and entry.get("sha256") != it["sha256"]:
				state = _("installed; a newer version is published ({size}): check it to update").format(size=_size(it["size"]))
			elif installed and it and self._needs(m, it, key, kind) == "extra":
				state = _("installed; a faster version is available ({size}): check it to update").format(size=_size(it["extra"]["size"]))
			elif installed:
				state = _("installed")
			elif it:
				state = _size(it["size"]) if it["size"] else _("size not known")
			else:
				state = _("no longer published")
			self.list.Append("%s (%s)" % (label, state))

	def onToggle(self, evt):
		i = evt.GetInt()
		ui.message(_("checked") if self.list.IsChecked(i) else _("not checked"))

	def onInstall(self, evt):
		m = self.pm.read_manifest(self.base)
		chosen = []
		for i in self.list.GetCheckedItems():
			it, key, kind = self.rows[i]
			if it is None:
				continue
			need = self._needs(m, it, key, kind)
			if need:
				chosen.append(dict(it, need=need))
		if not chosen:
			messageBox(_("Check the components to download first."), _("Phonon voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		runtime = next((it for it in self.items if it["kind"] == "runtime"), None)
		if not self.pm.runtime_library(self.base, m) and runtime and not any(c["kind"] == "runtime" for c in chosen):
			if messageBox(_("Phonon voices need the Phonon engine, so it will be downloaded too ({size}). Continue?").format(
					size=_size(runtime["size"])), _("Phonon voices"), wx.YES_NO | wx.ICON_QUESTION, parent=self) != wx.YES:
				return
			chosen.insert(0, dict(runtime, need="all"))
		try:
			os.makedirs(self.base, exist_ok=True)
			tmp = tempfile.mkdtemp(dir=self.base)
		except OSError:
			messageBox(_("Fasih could not write to its settings folder. Check that the disk is not full, then try again."),
				_("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
			return
		items = []
		for it in chosen:
			if it["need"] == "all":
				items.append((it["key"], it["url"], None, it["sha256"]))
			if it.get("extra"):
				items.append((it["extra"]["key"], it["extra"]["url"], None, it["extra"]["sha256"]))
		dlg = DownloadDialog(self, _("Downloading Phonon voices"), items, tmp)
		result = dlg.ShowModal()
		worker = dlg.worker
		dlg.Destroy()
		if result == wx.ID_CANCEL:
			threading.Thread(target=lambda: (worker.join(60), shutil.rmtree(tmp, ignore_errors=True)), daemon=True).start()
			return
		if result != wx.ID_OK:
			shutil.rmtree(tmp, ignore_errors=True)
			messageBox(_("The Phonon voices could not be downloaded. {error}").format(error=worker.error), _("Error"),
				style=wx.OK | wx.ICON_ERROR, parent=self)
			return
		eng = _phonon_engine()
		if eng is not None:
			eng.close()                       # a running model's files cannot be replaced on Windows
		try:
			for it in chosen:
				changes = _phonon_place(it, worker.paths[it["key"]], self.base) if it["need"] == "all" else []
				extra = _phonon_place_extra(it, worker.paths[it["extra"]["key"]], self.base) if it.get("extra") else None

				def apply(mm, changes=changes, extra=extra):
					for kind, key, entry in changes:
						if kind == "runtime":
							mm["runtime"] = entry
						else:
							mm["models"][key] = entry
					if extra:
						target = mm["runtime"] if extra[0] == "runtime" else mm["models"].get(extra[1])
						if isinstance(target, dict):
							target[extra[2]] = extra[3]
							target.pop("fast_failed", None)
						changes = changes or [(extra[0], extra[1], None)]
					for kind, key, _entry in changes:
						# a model that changed is measured again the first time its voices speak
						mm["cal"] = {v: c for v, c in mm["cal"].items() if kind == "runtime" or self.pm.parse(v)[0] != key}
					mm["voices"].update(self.voices_info)
				self.pm.update_manifest(self.base, apply)
		except Exception:
			log.error("Fasih: Phonon voices could not be installed", exc_info=True)
			messageBox(_("The Phonon voices could not be installed. See NVDA's log for details."), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
		finally:
			shutil.rmtree(tmp, ignore_errors=True)
		self.refresh()
		vs = self.pm.voices(self.base)
		if any(lang == "ar" for _v, _l, lang in vs):
			ui.message(_("Phonon voices are ready. Choose an Arabic one in NVDA's Speech settings, and any other as the secondary voice; their names end in Phonon."))
		elif vs:
			ui.message(_("Phonon voices are ready. They read Latin text: choose one as the secondary voice in NVDA's Speech settings; their names end in Phonon."))

	def onAddVoice(self, evt):
		"""Adds a Phonon voice file (a .safetensors voice made for one of the installed models, such as a cloned voice)."""
		m = self.pm.read_manifest(self.base)
		mods = sorted(self.pm.models(self.base, m), key=lambda k: (k != "ar", k))
		if not self.pm.runtime_library(self.base, m) or not mods:
			messageBox(_("Download the Phonon engine and the language of the voice first."), _("Phonon voices"),
				wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		with wx.FileDialog(self, _("Choose a Phonon voice file"), wildcard=_("Phonon voice files") + " (*.safetensors)|*.safetensors",
				style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fd:
			if fd.ShowModal() != wx.ID_OK:
				return
			path = fd.GetPath()
		if not _safetensors_ok(path):
			messageBox(_("This is not a Phonon voice file."), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
			return

		def label(k):
			return _("English, French, German, Spanish and Portuguese") if k == "base" else self._language(k)
		key = mods[0]
		if len(mods) > 1:
			with wx.SingleChoiceDialog(self, _("Which language is this voice for?"), _("Add voice file"), [label(k) for k in mods]) as ch:
				if ch.ShowModal() != wx.ID_OK:
					return
				key = mods[ch.GetSelection()]
		name = re.sub(r"[^\w\- ]+", "", os.path.splitext(os.path.basename(path))[0], flags=re.UNICODE).strip()
		if not name or name.lower() in ("default", "default-voice"):
			name = "Voice"
		d = os.path.join(self.base, *self.pm.models(self.base, m)[key]["dir"].split("/"), "voices")
		target = os.path.join(d, name + ".safetensors")
		if os.path.exists(target) and messageBox(_("A voice named {name} is already there. Replace it?").format(name=name),
				_("Add voice file"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		eng = _phonon_engine()
		if eng is not None:
			eng.close()                       # a voice in use cannot be replaced on Windows
		try:
			os.makedirs(d, exist_ok=True)
			shutil.copyfile(path, target + ".part")
			os.replace(target + ".part", target)
		except OSError:
			log.error("Fasih: a Phonon voice file could not be added", exc_info=True)
			messageBox(_("The voice file could not be added. See NVDA's log for details."), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
			return
		ui.message(_("{name} added. Choose {name}, Phonon in NVDA's Speech settings.").format(name=name))

	def onRemove(self, evt):
		m = self.pm.read_manifest(self.base)
		chosen = [(key, kind) for i in self.list.GetCheckedItems() for _it, key, kind in [self.rows[i]] if self._installed(m, key, kind)]
		if not chosen:
			messageBox(_("Check the installed components to remove first."), _("Phonon voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		msg = _("Remove {n} component(s)? A Phonon voice in use is replaced by a Fasih voice.").format(n=len(chosen))
		if any(kind == "runtime" for _k, kind in chosen):
			msg += "\n\n" + _("Without the engine, no Phonon voice can speak: its English, French, German, Spanish and Portuguese voices go with it, and the language packs stay until you remove them.")
		if messageBox(msg, _("Phonon voices"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		eng = _phonon_engine()
		if eng is not None:
			eng.close()
		for key, kind in chosen:
			if kind == "runtime":
				for d in ("bin", os.path.join("models", "base"), "licenses"):
					shutil.rmtree(os.path.join(self.base, d), ignore_errors=True)
			else:
				shutil.rmtree(os.path.join(self.base, "models", key), ignore_errors=True)

			def apply(mm, key=key, kind=kind):
				if kind == "runtime":
					mm["runtime"] = {}
					mm["models"].pop("base", None)
					gone = "base"
				else:
					mm["models"].pop(key, None)
					gone = key
				mm["cal"] = {v: c for v, c in mm["cal"].items() if self.pm.parse(v)[0] != gone}
			self.pm.update_manifest(self.base, apply)
		self.refresh()
		ui.message(_("Removed"))


# --- Tiny-voca voices (3.2): very small speech models that people publish on Hugging Face ----------------------------
# The models Fasih was tested with come from its own list (synthDrivers/fasih/tinyvoca_catalog.json): each is fetched
# from its author's page, at the version tested, and checked against its SHA-256. A few whose authors publish only the
# training file were converted for Fasih, and come from Fasih's own release. Then Hugging Face is asked for what has been
# published since: a model in the usual form, in a language Fasih can read for, is offered too, marked as not tested.
_TV_API = "https://huggingface.co/api/models"
_TV_FILE = "https://huggingface.co/%s/resolve/%s/%s"
_TV_MAX = 200 * 1024 * 1024
# looked at and left out: copies of the models in the list, other formats of them, models no text of ours can reach
# (Japanese, whose readings eSpeak does not know), other designs, and two weaker Chinese ones
_TV_REVIEWED = {
	"autobahn247365/tiny-voca", "zahrabaran/tiny-voca", "davanstrien/tiny-voca-jobs-repro", "GhaythMahadin/tiny-voca-arabic",
	"GhaythMahadin/tiny-voca-arabic-v2.1", "vlapky/tiny-voca-ru", "steptu/tiny-voca-urdu", "ymelka/tiny-voca-english-onnx",
	"Inomjonov/tiny-voca-english-reproduction", "elsare7now/egi-tiny-voca-opt", "gachimoto/tiny-voca-ja", "Mohamad-I8/tiny-voca-arabic",
	"ayousanz/tiny-voca-ja-tsukuyomi-chan", "WariHima/Mean-Style_Tiny-VOCA", "SebastianBodza/Kartoffel-TinyVoca-Nano",
	"SebastianBodza/Kartoffel-TinyVoca-Small", "apptor/Erdapfel-TinyVoca", "Eddylin03/tiny-voca-zh-warm", "songLucasXXX/tiny-voca-zh",
	"AllenReder/tiny-voca-chinese", "batteryphil/VAULT-PRIMAL-Tiny-Voca-4.5M", "ggml-org/tiny-voca-GGUF", "prithivMLmods/tiny-voca-GGUF",
	"gowombat/tiny-voca-dk", "litert-community/tiny-voca", "loom-ai-org/tiny-voca-loom", "ngxson/tiny-voca-esp32s3",
	"mlboydaisuke/Kartoffel-TinyVoca-v0.4-LiteRT", "JaiJaya/telugu-tiny-voca", "RL10x/tiny-voca-hindi-5m", "RL10x/tiny-voca-indic-30m",
}


def _tiny_module():
	import sys
	for name, mod in list(sys.modules.items()):
		if name.endswith("synthDrivers.fasih.tinyvoca") and mod is not None:
			return mod
	import importlib.util
	path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "synthDrivers", "fasih", "tinyvoca.py")
	spec = importlib.util.spec_from_file_location("fasih_tinyvoca_gui", path)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


def _tiny_symbols(data):
	"""(sounds, voices, inputs) of a model's metadata file, or None."""
	if not isinstance(data, dict):
		return None
	sy = data.get("symbols") or (data.get("frontend") or {} if isinstance(data.get("frontend"), dict) else {}).get("symbols")
	vo = data.get("voices") or data.get("speakers")
	if isinstance(vo, dict):
		vo = sorted(vo, key=lambda k: vo[k] if isinstance(vo[k], int) else 0)
	if not (isinstance(sy, list) and isinstance(vo, list) and 10 < len(sy) < 2000 and 0 < len(vo) < 200):
		return None
	if not all(isinstance(s, str) and 0 < len(s) < 40 for s in sy + vo):
		return None
	return sy, vo, data.get("inputs")


def _tiny_new(tm, known):
	"""The Tiny-voca models published on Hugging Face that Fasih's list does not have and can be read for, newest first."""
	r = requests.get(_TV_API, params={"search": "voca", "sort": "lastModified", "direction": "-1", "limit": "200"}, timeout=TIMEOUT)
	r.raise_for_status()
	out = []
	for m in r.json():
		repo = str(m.get("id", ""))
		if not re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo) or not re.search(r"tiny[-_]?voca(?!b|l)", repo, re.I):
			continue
		if repo in known or repo in _TV_REVIEWED or m.get("private") or m.get("gated"):
			continue
		if len(out) >= 40:
			break
		try:
			e = _tiny_read(tm, repo)
		except Exception:
			log.debugWarning("Fasih: the Tiny-voca model %s could not be read" % repo, exc_info=True)
			e = None
		if e:
			out.append(e)
	return out


def _tiny_read(tm, repo):
	r = requests.get("%s/%s" % (_TV_API, repo), params={"blobs": "true"}, timeout=TIMEOUT)
	r.raise_for_status()
	info = r.json()
	sha = str(info.get("sha", ""))
	if not re.fullmatch("[0-9a-f]{40}", sha):
		return None
	files = {str(s.get("rfilename", "")): s for s in info.get("siblings", [])}
	models = [n for n, s in files.items() if n.endswith(".onnx") and re.fullmatch("[0-9a-f]{64}", str((s.get("lfs") or {}).get("sha256", "")))
		and 1024 * 1024 < int(s.get("size") or 0) < _TV_MAX and not re.search("vocoder|vocos|g2p|catt|encoder|decoder|duration", n, re.I)]
	models.sort(key=lambda n: (n != "onnx/model.onnx", "int8" in n or "q8" in n, n.count("/"), n))
	if not models:
		return None
	name = models[0]
	card = info.get("cardData") or {}
	langs = card.get("language") or [t for t in info.get("tags", []) if re.fullmatch("[a-z]{2,3}", str(t))]
	langs = [langs] if isinstance(langs, str) else [str(x) for x in langs]
	stem = name.rsplit(".", 1)[0]
	metas = sorted((n for n in files if n.endswith(".json") and int(files[n].get("size") or 0) < 2000000),
		key=lambda n: (n != stem + ".json", n.count("/"), n))
	for meta in metas[:5]:
		g = requests.get(_TV_FILE % (repo, sha, requests.utils.quote(meta)), timeout=TIMEOUT)
		if g.status_code != 200:
			continue
		try:
			got = _tiny_symbols(g.json())
		except ValueError:
			got = None
		if got is None:
			continue
		symbols, names, inputs = got
		lang = tm.primary_language(langs[0]) if langs else ""
		if len(langs) > 1 and "ʕ" in symbols and "ħ" in symbols:
			lang = "ar"
		names_of = {"arz": "arz", "apc": "apc", "ajp": "apc", "ars": "ars", "acw": "ars"}      # a dialect Fasih has the rules of
		dialect = next((names_of[x] for x in langs if x in names_of), None) or next((v for k, v in (
			("egyptian", "arz"), ("levantine", "apc"), ("syrian", "apc"), ("lebanese", "apc"), ("saudi", "ars")) if k in repo.lower()), None)
		if dialect or lang in ("arb", "ary", "acm", "afb", "aeb", "arq"):
			lang = "ar"
		entry = {"key": "x-" + re.sub(r"[^a-z0-9\-]+", "-", repo.lower()), "title": repo.split("/")[1], "language": lang, "author": repo.split("/")[0],
			"repo": repo, "revision": sha, "file": name, "license": str(card.get("license") or ""), "size": int(files[name]["size"]),
			"sha256": files[name]["lfs"]["sha256"], "symbols": symbols, "untested": True,
			"voices": [{"id": re.sub(r"[^\w\-]+", "_", v), "n": i, "style": v, "gender": ""} for i, v in enumerate(names)]}
		if isinstance(inputs, list) and "pitch_shift" not in inputs:
			entry["no_pitch"] = True
		if dialect:
			entry["dialect"] = dialect
		return entry if tm.front_end(entry) else None
	return None


def _tiny_url(e):
	return e.get("url") or _TV_FILE % (e["repo"], e["revision"], requests.utils.quote(e["file"]))


class TinySettingsDialog(wx.Dialog):
	"""Tiny-voca voices > Settings: how the Arabic ones read. Fasih's own settings (rate, pitch, the pause at the end of a
	sentence, Full case endings, the dictionary) apply to them as to every Fasih voice."""

	SOURCES = ("own", "both", "diacritizer")

	def __init__(self, parent):
		super().__init__(parent, title=_("Tiny-voca settings"))
		self.tm = _tiny_module()
		self.base = self.tm.folder()
		s = self.tm.settings(self.base)
		sizer = wx.BoxSizer(wx.VERTICAL)

		def note(text):
			t = wx.StaticText(self, label=text)
			t.Wrap(520)
			sizer.Add(t, flag=wx.LEFT | wx.RIGHT, border=8)
		self.dialects = wx.CheckBox(self, label=_("&Dialect voices speak their own dialect"))
		self.dialects.SetValue(s["dialects"])
		sizer.Add(self.dialects, flag=wx.ALL, border=8)
		note(_("Checked: the Egyptian, Levantine and Saudi voices read with the sounds, words and endings of their dialect. Not "
			"checked: they read Modern Standard Arabic, like every other Arabic voice."))
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label=_("&Harakat in a dialect come from:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=6)
		self.harakat = wx.Choice(self, choices=[_("the dialect's own words"), _("the dialect's own words, then Fasih's diacritizer"),
			_("Fasih's diacritizer")])
		self.harakat.SetSelection(self.SOURCES.index(s["harakat"]))
		row.Add(self.harakat)
		sizer.Add(row, flag=wx.ALL, border=8)
		note(_("The harakat you write, and those of your pronunciation dictionary, always come first, in every voice. The second "
			"choice vowels only the words the dialect's lists do not have."))
		self.bilingual = wx.CheckBox(self, label=_("&Bilingual voices read English themselves"))
		self.bilingual.SetValue(s["bilingual"])
		sizer.Add(self.bilingual, flag=wx.ALL, border=8)
		note(_("Not checked: the secondary voice reads it, as with the other Arabic voices. The Levantine voices read French too."))
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label=_("&Liveliness of all Tiny-voca voices:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=6)
		self.lively = wx.Slider(self, value=s["liveliness"], minValue=0, maxValue=200)
		self.lively.SetName(_("Liveliness"))
		row.Add(self.lively, proportion=1)
		sizer.Add(row, flag=wx.EXPAND | wx.ALL, border=8)
		note(_("How much the voice rises and falls; 100 is the voice as its author made it."))
		self.measure = wx.Button(self, label=_("&Measure the voices again"))
		self.measure.SetToolTip(_("Models Fasih was not tested with are matched to its voices in loudness and speed the first time they speak; this does it again."))
		self.measure.Bind(wx.EVT_BUTTON, self.onMeasure)
		sizer.Add(self.measure, flag=wx.ALL, border=8)
		sizer.Add(self.CreateButtonSizer(wx.OK | wx.CANCEL), flag=wx.ALIGN_RIGHT | wx.ALL, border=8)
		self.Bind(wx.EVT_CHECKBOX, lambda e: self.harakat.Enable(self.dialects.GetValue()), self.dialects)
		self.harakat.Enable(s["dialects"])
		self.Bind(wx.EVT_BUTTON, self.onOk, id=wx.ID_OK)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		self.dialects.SetFocus()

	def onMeasure(self, evt):
		self.tm.update_manifest(self.base, lambda m: m.__setitem__("cal", {}))
		ui.message(_("Each Tiny-voca voice Fasih was not tested with will be measured again the next time it speaks."))

	def onOk(self, evt):
		new = {"dialects": self.dialects.GetValue(), "harakat": self.SOURCES[max(0, self.harakat.GetSelection())],
			"bilingual": self.bilingual.GetValue(), "liveliness": int(self.lively.GetValue())}
		self.tm.update_manifest(self.base, lambda m: m.__setitem__("settings", new))
		self.EndModal(wx.ID_OK)


class TinyVoicesDialog(wx.Dialog):
	"""Fasih menu > Tiny-voca voices: the whole of what people publish in that form, that Fasih can read for."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Tiny-voca voices"))
		self.tm = _tiny_module()
		self.base = self.tm.folder()
		self.nm = _neural_module()
		self.new = []
		self.checked = set()
		sizer = wx.BoxSizer(wx.VERTICAL)
		intro = wx.StaticText(self, label=_(
			"Tiny-voca voices are very small neural voices (most are about 21 MB, for one voice or for many) that people publish for free in "
			"many languages. They are optional and are not part of Fasih: nothing is downloaded until you check a model and press "
			"Download checked. Arabic ones are Fasih voices and read Fasih's diacritics and yours. Persian and Urdu ones can be "
			"Fasih's voice too, and read by their own language's rules. The others are secondary voices. All of them are as loud and as fast as Fasih's own voices, and follow its rate, pitch and volume."))
		intro.Wrap(560)
		sizer.Add(intro, flag=wx.ALL, border=8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label=_("&Language:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=6)
		self.language = wx.Choice(self)
		row.Add(self.language)
		sizer.Add(row, flag=wx.LEFT | wx.RIGHT, border=8)
		sizer.Add(wx.StaticText(self, label=_("&Models:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=8)
		self.list = wx.CheckListBox(self, size=(560, 200))
		sizer.Add(self.list, flag=wx.EXPAND | wx.ALL, border=8)
		sizer.Add(wx.StaticText(self, label=_("&About this model:")), flag=wx.LEFT | wx.RIGHT, border=8)
		self.details = wx.TextCtrl(self, size=(560, 90), style=wx.TE_MULTILINE | wx.TE_READONLY)
		sizer.Add(self.details, flag=wx.EXPAND | wx.ALL, border=8)
		self.status = wx.StaticText(self, label=_("Looking for newly published models..."))
		sizer.Add(self.status, flag=wx.LEFT | wx.RIGHT, border=8)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.installButton = wx.Button(self, label=_("&Download checked"))
		self.removeButton = wx.Button(self, label=_("&Remove checked"))
		self.pageButton = wx.Button(self, label=_("Open its &web page"))
		self.settingsButton = wx.Button(self, label=_("&Settings..."))
		close = wx.Button(self, wx.ID_CLOSE, _("&Close"))
		for b in (self.installButton, self.removeButton, self.pageButton, self.settingsButton, close):
			buttons.Add(b, flag=wx.RIGHT, border=6)
		sizer.Add(buttons, flag=wx.ALIGN_RIGHT | wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onInstall, self.installButton)
		self.Bind(wx.EVT_BUTTON, self.onRemove, self.removeButton)
		self.Bind(wx.EVT_BUTTON, self.onPage, self.pageButton)
		self.Bind(wx.EVT_BUTTON, self.onSettings, self.settingsButton)
		self.Bind(wx.EVT_BUTTON, lambda e: self.Close(), close)
		self.Bind(wx.EVT_CHOICE, lambda e: self.refresh(), self.language)
		self.Bind(wx.EVT_CHECKLISTBOX, self.onToggle, self.list)
		self.Bind(wx.EVT_LISTBOX, lambda e: self.describe(), self.list)
		self.Bind(wx.EVT_CLOSE, lambda e: self.Destroy())
		self.SetEscapeId(wx.ID_CLOSE)
		self.SetSizerAndFit(sizer)
		self.codes = None
		self.refresh()
		self.CentreOnScreen()
		self.list.SetFocus()
		threading.Thread(target=self._fetch, name="FasihTinyCatalogue", daemon=True).start()

	def _fetch(self):
		try:
			new, err = _tiny_new(self.tm, {e["repo"] for e in self.tm.catalogue()}), None
		except Exception as e:
			log.debugWarning("Fasih: Hugging Face could not be asked for new Tiny-voca models", exc_info=True)
			new, err = [], _plain_download_error(e)
		wx.CallAfter(self._fetched, new, err)

	def _fetched(self, new, err):
		if not self:
			return
		self.new = new
		if err:
			self.status.SetLabel(_("Newly published models could not be looked for. {error} The models Fasih was tested with are listed.").format(error=err))
		elif new:
			self.status.SetLabel(_("{n} newly published model(s) added at the end of the list; Fasih was not tested with them.").format(n=len(new)))
			self.refresh()
		else:
			self.status.SetLabel(_("No other models have been published since this version of Fasih."))
		ui.message(self.status.GetLabel())

	@staticmethod
	def _language(code):
		full = code.replace("-", "_")
		full = "pt_BR" if full == "pt_br" else "pt_PT" if full == "pt" else full
		try:
			name = languageHandler.getLanguageDescription(full)
		except Exception:
			name = None
		return name or code

	def _all(self):
		"""Every model: Fasih's list, the new ones, then installed ones that neither has any more."""
		rows = list(self.tm.catalogue()) + self.new
		known = {e["key"] for e in rows}
		return rows + [dict(e, key=k) for k, e in self.tm.read_manifest(self.base)["models"].items() if k not in known]

	def refresh(self):
		rows = self._all()
		codes = []
		for e in rows:
			c = self.tm.primary_language(e["language"])
			if c not in codes:
				codes.append(c)
		codes.sort(key=lambda c: (c != "ar", self._language(c).lower()))
		if codes != self.codes:
			i = self.language.GetSelection()
			was = self.codes[i - 1] if self.codes and i > 0 else None
			self.codes = codes
			self.language.Set([_("All languages")] + [self._language(c) for c in codes])
			self.language.SetSelection(codes.index(was) + 1 if was in codes else 0)
		i = self.language.GetSelection()
		want = self.codes[i - 1] if i > 0 else None
		at = self.list.GetSelection()
		here = self.rows[at]["key"] if at != wx.NOT_FOUND and at < len(getattr(self, "rows", [])) else None
		self.rows = [e for e in rows if want is None or self.tm.primary_language(e["language"]) == want]
		m = self.tm.read_manifest(self.base)
		have = self.tm.models(self.base, m)
		self.list.Set([self._label(e, have.get(e["key"])) for e in self.rows])
		for k, e in enumerate(self.rows):
			self.list.Check(k, e["key"] in self.checked)
		if self.rows:
			self.list.SetSelection(next((k for k, e in enumerate(self.rows) if e["key"] == here), 0))
		self.describe()

	def _label(self, e, installed):
		n = len(e["voices"])
		title = self.tm.title(e)
		if e.get("untested"):
			title += ", " + self._language(e["language"])
		who = [sum(v.get("gender") == g for v in e["voices"]) for g in "MF"]
		if n == 1:
			voices = _("1 voice, a man") if who[0] else _("1 voice, a woman") if who[1] else _("1 voice")
		elif sum(who) == n:
			voices = (_("{n} voices, all women") if not who[0] else _("{n} voices, all men") if not who[1]
				else _("{n} voices, {men} male and {women} female")).format(n=n, men=who[0], women=who[1])
		else:
			voices = _("{n} voices").format(n=n)
		if installed and installed.get("sha256") == e.get("sha256"):
			state = _("installed")
		elif installed:
			state = _("installed; another version is available ({size}): check it to update").format(size=_size(e["size"]))
		else:
			state = _size(e["size"])
		return "%s, %s (%s%s)" % (title, voices, state, ", " + _("not tested") if e.get("untested") else "")

	def _current(self):
		i = self.list.GetSelection()
		return self.rows[i] if i != wx.NOT_FOUND and i < len(self.rows) else None

	def describe(self):
		e = self._current()
		self.pageButton.Enable(bool(e))
		if not e:
			self.details.SetValue("")
			return
		lines = [_("Published by {author} on Hugging Face.").format(author=e["author"])]
		lic = e.get("license") or ""
		lines.append(_("Its author states no licence, so ask before any use beyond your own listening.") if not lic or lic == "other"
			else _("Licence: {licence}.").format(licence=lic))
		if e.get("converted"):
			lines.append(_("Its author publishes only the training file; this copy was converted for Fasih, with nothing else changed."))
		names = [self.tm.voice_label(dict(e, title=""), v) for v in e["voices"]]
		names = [x for x in names if x]
		if len(e["voices"]) > 1 and names:
			lines.append(_("Voices: {names}.").format(names="; ".join(names[:12]) + ("…" if len(names) > 12 else "")))
		lang = self.tm.primary_language(e["language"])
		if self.tm.front_end(e) in ("espeak", "zh") and not self.tm.espeak_reads(self.base, lang):
			lines.append(_("This NVDA's eSpeak NG has no reading rules for this language, so its voices could not speak."))
		if e.get("untested"):
			lines.append(_("Fasih was not tested with this model: it may mispronounce, or not work."))
		self.details.SetValue("\n".join(lines))

	def onToggle(self, evt):
		i = evt.GetInt()
		on = self.list.IsChecked(i)
		(self.checked.add if on else self.checked.discard)(self.rows[i]["key"])
		self.list.SetSelection(i)
		self.describe()
		ui.message(_("checked") if on else _("not checked"))

	def onSettings(self, evt):
		dlg = TinySettingsDialog(self)
		dlg.ShowModal()
		dlg.Destroy()

	def onPage(self, evt):
		e = self._current()
		if e:
			import webbrowser
			webbrowser.open("https://huggingface.co/" + e["repo"])

	def onInstall(self, evt):
		have = self.tm.models(self.base)
		chosen = [e for e in self._all() if e["key"] in self.checked and (have.get(e["key"]) or {}).get("sha256") != e.get("sha256")]
		title = _("Tiny-voca voices")
		if not chosen:
			messageBox(_("Check the models to download first."), title, wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		runtime = None
		if not self.tm.runtime_library(self.base):
			runtime = next(e for e in NEURAL_CATALOGUE if e[0] == "runtime")
			if messageBox(_("These voices need the engine the Neural voices use (ONNX Runtime by Microsoft, about {size}), so it will be downloaded too. Continue?").format(
					size="%d %s" % (runtime[3], _("MB"))), title, wx.YES_NO | wx.ICON_QUESTION, parent=self) != wx.YES:
				return
		try:
			os.makedirs(os.path.join(self.base, "models"), exist_ok=True)
			tmp = tempfile.mkdtemp(dir=self.base)
		except OSError:
			messageBox(_("Fasih could not write to its settings folder. Check that the disk is not full, then try again."),
				_("Error"), style=wx.OK | wx.ICON_ERROR, parent=self)
			return
		items = [("%s-%d" % (runtime[1], i), url, None, sha) for i, (url, sha, _d, _m) in enumerate(runtime[4])] if runtime else []
		items += [(e["key"], _tiny_url(e), None, e["sha256"]) for e in chosen]
		dlg = DownloadDialog(self, _("Downloading Tiny-voca voices"), items, tmp)
		result = dlg.ShowModal()
		worker = dlg.worker
		dlg.Destroy()
		if result == wx.ID_CANCEL:
			threading.Thread(target=lambda: (worker.join(60), shutil.rmtree(tmp, ignore_errors=True)), daemon=True).start()
			return
		if result != wx.ID_OK:
			shutil.rmtree(tmp, ignore_errors=True)
			messageBox(_("The Tiny-voca voices could not be downloaded. {error}").format(error=worker.error), _("Error"),
				style=wx.OK | wx.ICON_ERROR, parent=self)
			return
		self._close_engine()                      # a running model's file cannot be replaced on Windows
		try:
			if runtime:
				nb = self.nm.folder()
				os.makedirs(nb, exist_ok=True)
				_kind, _key, entry = _neural_place(runtime, worker.paths, nb)
				nmf = self.nm.read_manifest(nb)
				nmf["runtime"] = entry
				self.nm.write_manifest(nb, nmf)
			for e in chosen:
				os.replace(str(worker.paths[e["key"]]), self.tm.model_path(self.base, e["key"]))

				def apply(mm, e=e):
					mm["models"][e["key"]] = e
					mm["cal"] = {v: c for v, c in mm["cal"].items() if self.tm.parse(v)[0] != e["key"]}
				self.tm.update_manifest(self.base, apply)
				self.checked.discard(e["key"])
		except Exception:
			log.error("Fasih: Tiny-voca voices could not be installed", exc_info=True)
			messageBox(_("The Tiny-voca voices could not be installed. See NVDA's log for details."), _("Error"), wx.OK | wx.ICON_ERROR, parent=self)
			return
		finally:
			shutil.rmtree(tmp, ignore_errors=True)
			self.refresh()
		got = {self.tm.primary_language(e["language"]) for e in chosen}
		if got & {"fa", "ur"}:
			ui.message(_("The voices are ready. Choose an Arabic, Persian or Urdu one in NVDA's Speech settings, and any other as the secondary voice; their names end in Tiny-voca."))
		elif "ar" in got:
			ui.message(_("The voices are ready. Choose an Arabic one in NVDA's Speech settings, and any other as the secondary voice; their names end in Tiny-voca."))
		else:
			ui.message(_("The voices are ready. Choose one as the secondary voice in NVDA's Speech settings; their names end in Tiny-voca."))

	@staticmethod
	def _close_engine():
		try:
			import synthDriverHandler
			synth = synthDriverHandler.getSynth()
			if synth is not None and synth.name == "fasih" and getattr(synth, "_tiny", None) is not None:
				synth._tiny.close()
		except Exception:
			log.debugWarning("Fasih: Tiny-voca", exc_info=True)

	def onRemove(self, evt):
		have = self.tm.models(self.base)
		chosen = [k for k in self.checked if k in have]
		if not chosen:
			messageBox(_("Check the installed models to remove first."), _("Tiny-voca voices"), wx.OK | wx.ICON_INFORMATION, parent=self)
			return
		if messageBox(_("Remove {n} model(s)? A Tiny-voca voice in use is replaced by a Fasih voice.").format(n=len(chosen)),
				_("Tiny-voca voices"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent=self) != wx.YES:
			return
		self._close_engine()
		for key in chosen:
			try:
				os.remove(self.tm.model_path(self.base, key))
			except OSError:
				log.debugWarning("Fasih: a Tiny-voca model could not be deleted", exc_info=True)

			def apply(mm, key=key):
				mm["models"].pop(key, None)
				mm["cal"] = {v: c for v, c in mm["cal"].items() if self.tm.parse(v)[0] != key}
			self.tm.update_manifest(self.base, apply)
			self.checked.discard(key)
		self.refresh()
		ui.message(_("Removed"))


class NeuralSettingsDialog(wx.Dialog):
	"""Neural voices > Settings (3.0): what the vocoder does with the sound, and which vocoder. Fasih's own settings
	(rate, pitch, the dictionary) apply to neural voices as to every Fasih voice."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Neural voice settings"))
		self.nm = _neural_module()
		self.base = self.nm.folder()
		s = dict(self.nm.settings(self.base))
		m = self.nm.read_manifest(self.base)
		sizer = wx.BoxSizer(wx.VERTICAL)
		self.vocoders = [e for e in NEURAL_CATALOGUE if e[0] == "vocoders" and m["vocoders"].get(e[1])
			and all(os.path.isfile(os.path.join(self.base, f)) for f in m["vocoders"][e[1]].get("files", []))]
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label=_("&Vocoder:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=6)
		self.vocoder = wx.Choice(self, choices=[e[2]().split(" (")[0] for e in self.vocoders])
		keys = [e[1] for e in self.vocoders]
		want = m.get("vocoder")
		if keys:
			self.vocoder.SetSelection(keys.index(want) if want in keys else 0)
		self.vocoder.Enable(len(keys) > 1)
		row.Add(self.vocoder, proportion=1)
		sizer.Add(row, flag=wx.EXPAND | wx.ALL, border=8)
		note = wx.StaticText(self, label=_("The vocoder turns what the model makes into sound. Vocos 22 kHz is the quickest; "
			"Vocos 44 kHz is brighter and a little slower. You can choose here once more than one is downloaded.")
			if len(keys) > 1 else _("Download a second vocoder in Neural voices to choose between them here."))
		note.Wrap(520)
		sizer.Add(note, flag=wx.LEFT | wx.RIGHT, border=8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label=_("&Noise reduction:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=6)
		self.denoise = wx.Slider(self, value=s["denoise"], minValue=0, maxValue=100)
		self.denoise.SetName(_("Noise reduction"))
		row.Add(self.denoise, proportion=1)
		sizer.Add(row, flag=wx.EXPAND | wx.ALL, border=8)
		note2 = wx.StaticText(self, label=_("How much of the vocoder's faint hiss and buzz is taken out between and under the "
			"words. 0 keeps all of it, the most natural; high values give a cleaner but flatter, more muffled voice. "
			"The loudness stays the same. 10 is how Fasih has always set it."))
		note2.Wrap(520)
		sizer.Add(note2, flag=wx.LEFT | wx.RIGHT, border=8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label=_("&Fastest the model itself speaks:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=6)
		self.pace = wx.Choice(self, choices=["%.1fx" % (v / 10.0) for v in range(10, 21)])
		self.pace.SetSelection(s["max_pace"] - 10)
		row.Add(self.pace, proportion=1)
		sizer.Add(row, flag=wx.EXPAND | wx.ALL, border=8)
		note3 = wx.StaticText(self, label=_("Beyond this speed, the sound is sped up afterwards, keeping the voice's pitch. A "
			"model speaking faster on its own sounds more natural but slurs sooner; 1.5x is the default."))
		note3.Wrap(520)
		sizer.Add(note3, flag=wx.LEFT | wx.RIGHT, border=8)
		self.wait = wx.CheckBox(self, label=_("&Wait before speaking so speech never breaks"))
		self.wait.SetValue(s["wait"])
		sizer.Add(self.wait, flag=wx.ALL, border=8)
		note4 = wx.StaticText(self, label=_("Checked: a long sentence is spoken clause by clause, and each clause is heard only "
			"once all of it is made, while the next one is being made, so speech can never stop in the middle of a word. "
			"Not checked: speech starts a little sooner, but a busy computer may stop it for a moment."))
		note4.Wrap(520)
		sizer.Add(note4, flag=wx.LEFT | wx.RIGHT, border=8)
		buttons = self.CreateButtonSizer(wx.OK | wx.CANCEL)
		sizer.Add(buttons, flag=wx.ALIGN_RIGHT | wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onOk, id=wx.ID_OK)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		(self.vocoder if len(keys) > 1 else self.denoise).SetFocus()

	def onOk(self, evt):
		i = self.vocoder.GetSelection()
		if 0 <= i < len(self.vocoders):
			m = self.nm.read_manifest(self.base)
			if m.get("vocoder") != self.vocoders[i][1]:
				m["vocoder"] = self.vocoders[i][1]
				self.nm.write_manifest(self.base, m)
		self.nm.save_settings(self.base, {"denoise": int(self.denoise.GetValue()), "max_pace": 10 + self.pace.GetSelection(),
			"wait": self.wait.GetValue()})
		self.EndModal(wx.ID_OK)


class PhononSettingsDialog(wx.Dialog):
	"""Phonon voices > Settings: how Phonon voices read. Fasih's own settings (rate, Full case endings, the pause at the
	end of a sentence, the dictionary) apply to them as to every Fasih voice."""

	def __init__(self, parent):
		super().__init__(parent, title=_("Phonon settings"))
		self.pm = _phonon_module()
		self.base = self.pm.folder()
		s = dict(self.pm.settings(self.base))
		sizer = wx.BoxSizer(wx.VERTICAL)
		self.own = wx.CheckBox(self, label=_("Use &Phonon's own diacritics"))
		self.own.SetValue(s["own_diacritics"])
		sizer.Add(self.own, flag=wx.ALL, border=8)
		note = wx.StaticText(self, label=_(
			"Checked: an Arabic Phonon voice reads the text without Fasih's diacritizer (Rawi, Barq or both), and vowels it "
			"as it was trained to. The harakat you write, and those of your pronunciation dictionary, are still read exactly "
			"as Fasih reads them. Not checked: it reads Fasih's diacritics, like every Fasih voice."))
		note.Wrap(520)
		sizer.Add(note, flag=wx.LEFT | wx.RIGHT, border=8)
		self.final = wx.CheckBox(self, label=_("Say the &final haraka of a sentence when Fasih keeps it"))
		self.final.SetValue(s["final_vowels"])
		sizer.Add(self.final, flag=wx.ALL, border=8)
		note2 = wx.StaticText(self, label=_(
			"Phonon stops on the last consonant of a sentence whatever its haraka. With Full case endings on, or the pause "
			"at the end of sentences off, this has the last word's ending said all the same (البابُ is heard bābu), "
			"without changing how the sentence ends in tune."))
		note2.Wrap(520)
		sizer.Add(note2, flag=wx.LEFT | wx.RIGHT, border=8)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.ownVar = wx.CheckBox(self, label=_("Model's own &variation"))
		self.ownVar.SetValue(s["variation"] < 0)
		row.Add(self.ownVar, flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=12)
		row.Add(wx.StaticText(self, label=_("Va&riation:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, border=6)
		self.var = wx.Slider(self, value=max(0, s["variation"]) if s["variation"] >= 0 else 60, minValue=0, maxValue=100)
		self.var.SetName(_("Variation"))
		row.Add(self.var, proportion=1)
		sizer.Add(row, flag=wx.EXPAND | wx.ALL, border=8)
		self.var.Enable(not self.ownVar.GetValue())
		self.Bind(wx.EVT_CHECKBOX, lambda e: self.var.Enable(not self.ownVar.GetValue()), self.ownVar)
		note3 = wx.StaticText(self, label=_("How much each reading may differ from the last; 0 reads a sentence the same way every time."))
		note3.Wrap(520)
		sizer.Add(note3, flag=wx.LEFT | wx.RIGHT, border=8)
		self.smooth = wx.CheckBox(self, label=_("&Wait before speaking so speech never breaks"))
		self.smooth.SetValue(s.get("smooth_start", False))
		sizer.Add(self.smooth, flag=wx.ALL, border=8)
		note4 = wx.StaticText(self, label=_("Not checked: a Phonon voice starts as soon as its first sound is made, the quickest way. "
			"Checked: a long sentence is spoken clause by clause, and each clause is heard only once all of it is made, while "
			"the next one is being made, so speech can never stop in the middle of a word, whatever the computer is doing."))
		note4.Wrap(520)
		sizer.Add(note4, flag=wx.LEFT | wx.RIGHT, border=8)
		self.overlap = wx.CheckBox(self, label=_("Make the &next sentence while this one is spoken"))
		self.overlap.SetValue(s.get("overlap", False))
		sizer.Add(self.overlap, flag=wx.ALL, border=8)
		note5 = wx.StaticText(self, label=_("A second copy of the model makes the next sentence of a long text while the "
			"current one is spoken, so sentences follow one another without waiting. It needs about 150 MB more memory."))
		note5.Wrap(520)
		sizer.Add(note5, flag=wx.LEFT | wx.RIGHT, border=8)
		self.modelSpeed = wx.CheckBox(self, label=_("At fast rates, let the &model itself speak faster"))
		self.modelSpeed.SetValue(s.get("model_speed", False))
		sizer.Add(self.modelSpeed, flag=wx.ALL, border=8)
		note6 = wx.StaticText(self, label=_("From about Rate boost on, the model speaks about a tenth faster on its own, so "
			"less of its sound is cut to reach your rate. Works only with Fasih's own build of the Phonon engine; listen "
			"whether you prefer it."))
		note6.Wrap(520)
		sizer.Add(note6, flag=wx.LEFT | wx.RIGHT, border=8)
		self.gpu = wx.CheckBox(self, label=_("Use the &graphics card when it works (Vulkan); otherwise the processor"))
		self.gpu.SetValue(s["gpu"])
		sizer.Add(self.gpu, flag=wx.ALL, border=8)
		self.log = wx.CheckBox(self, label=_("Show in NVDA's &log what each Phonon voice is given, piece by piece"))
		self.log.SetValue(s["log_input"])
		sizer.Add(self.log, flag=wx.ALL, border=8)
		self.measure = wx.Button(self, label=_("&Measure the voices again"))
		self.measure.SetToolTip(_("Every Phonon voice is matched to Fasih's own voices in loudness, speed and tone the first time it speaks; this does it again."))
		sizer.Add(self.measure, flag=wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onMeasure, self.measure)
		buttons = self.CreateButtonSizer(wx.OK | wx.CANCEL)
		sizer.Add(buttons, flag=wx.ALIGN_RIGHT | wx.ALL, border=8)
		self.Bind(wx.EVT_BUTTON, self.onOk, id=wx.ID_OK)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		self.own.SetFocus()

	def onMeasure(self, evt):
		self.pm.update_manifest(self.base, lambda m: m.__setitem__("cal", {}))
		ui.message(_("Each Phonon voice will be measured again the next time it speaks."))

	def onOk(self, evt):
		self.pm.save_settings(self.base, {
			"own_diacritics": self.own.GetValue(),
			"final_vowels": self.final.GetValue(),
			"variation": -1 if self.ownVar.GetValue() else int(self.var.GetValue()),
			"gpu": self.gpu.GetValue(),
			"log_input": self.log.GetValue(),
			"smooth_start": self.smooth.GetValue(),
			"overlap": self.overlap.GetValue(),
			"model_speed": self.modelSpeed.GetValue(),
		})
		self.EndModal(wx.ID_OK)


class GlobalPlugin(globalPluginHandler.GlobalPlugin):

	def __init__(self):
		super().__init__()
		self.menu = None
		if globalVars.appArgs.secure:
			return
		tools = gui.mainFrame.sysTrayIcon.toolsMenu
		self.menu = wx.Menu()
		item = self.menu.Append(wx.ID_ANY, _("&Download voices..."), _("Download more Fasih voices and voices in other languages"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onVoices, item)
		item = self.menu.Append(wx.ID_ANY, _("N&eural voices..."), _("Download optional neural voices (MixerTTS, FastPitch) with their vocoder"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onNeural, item)
		item = self.menu.Append(wx.ID_ANY, _("Phonon voice&s..."), _("Download optional Phonon voices (Gradium) in Arabic and other languages, and set how they read"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onPhonon, item)
		item = self.menu.Append(wx.ID_ANY, _("Tin&y-voca voices..."), _("Download very small neural voices that people publish, in Arabic and many other languages"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onTiny, item)
		item = self.menu.Append(wx.ID_ANY, _("Cadence Pu&lse voices..."), _("Download the optional Cadence Pulse voices (Arabic and English), a small offline engine by Zakaria Belhadi"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onCadence, item)
		item = self.menu.Append(wx.ID_ANY, _("Voice &networks..."), _("Choose which Premium voices use their neural network to join their recordings more naturally"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onNetworks, item)
		item = self.menu.Append(wx.ID_ANY, _("&Pronunciation dictionary..."), _("Words Fasih should say differently"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onDictionary, item)
		item = self.menu.Append(wx.ID_ANY, _("Dia&critize text..."), _("Add harakat to Arabic text of any length, with the diacritizer you choose"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onDiacritize, item)
		item = self.menu.Append(wx.ID_ANY, _("Con&vert text to audio..."), _("Make an MP3, WAV or Opus file of a book, a document or pasted text, with the Fasih voice you choose"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onConvert, item)
		item = self.menu.Append(wx.ID_ANY, _("&Train a voice..."), _("Make a new Fasih voice from your own recordings"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onTrainer, item)
		item = self.menu.Append(wx.ID_ANY, _("&Install a voice from a file..."), _("Install a voice pack (.zip), official or not"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onInstallFile, item)
		item = self.menu.Append(wx.ID_ANY, _("E&xport voices..."), _("Save any of your Fasih voices as a voice pack (.zip) or an add-on, to keep or to share"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onExportVoices, item)
		self.sapiItem = self.menu.AppendCheckItem(wx.ID_ANY, _("Fasih voices in &other programs (SAPI5)"),
			_("Lets JAWS, book readers and other programs that use Windows voices speak with Fasih"))
		try:
			self.sapiItem.Check(_sapi().enabled())
		except Exception:
			log.error("Fasih: SAPI5 state", exc_info=True)
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onSapi, self.sapiItem)
		self.menu.AppendSeparator()
		item = self.menu.Append(wx.ID_ANY, _("Check for &updates..."), _("See whether a newer Fasih or newer voices are available"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, lambda e: self.updater.check(manual=True), item)
		self.autoItem = self.menu.AppendCheckItem(wx.ID_ANY, _("Check for updates &automatically"), _("Once a day, when NVDA starts"))
		self.autoItem.Check(bool(_setting("autoUpdateCheck", True)))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, lambda e: _set_setting("autoUpdateCheck", self.autoItem.IsChecked()), self.autoItem)
		self.betaItem = self.menu.AppendCheckItem(wx.ID_ANY, _("Include &beta versions"), _("Also offer test versions of Fasih"))
		self.betaItem.Check(bool(_setting("updateBetas", False)))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, lambda e: _set_setting("updateBetas", self.betaItem.IsChecked()), self.betaItem)
		self.menu.AppendSeparator()
		item = self.menu.Append(wx.ID_ANY, _("&Help"), _("Getting started with Fasih, and what to do when something goes wrong"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onHelp, item)
		item = self.menu.Append(wx.ID_ANY, _("&Report a problem..."), _("Copy a short description of your setup and open the page where problems are reported"))
		gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onReport, item)
		self.menuItem = tools.AppendSubMenu(self.menu, _("&Fasih"))
		self.updater = _UpdateChecker(self)
		# 2.2: one start-up coordinator: at most one dialog per NVDA start, the most important first (Fasih could not load,
		# a saved voice is missing, the first start, then the daily update check), instead of four separate timers
		self._shownAtStart = False
		wx.CallLater(6000, self._startupNotice)
		wx.CallLater(20000, lambda: None if self._shownAtStart else self.updater.maybe_auto())
		wx.CallLater(15000, self._trainerMonitor)
		wx.CallLater(10000, lambda: threading.Thread(target=self._sapiRefresh, daemon=True).start())

	def _sapiRefresh(self):
		"""The SAPI5 voices follow this add-on: new DLLs, paths and voice list after an update or a voice install."""
		try:
			need = _sapi().refresh()
		except Exception:
			log.error("Fasih: SAPI5 refresh", exc_info=True)
			return
		if need == "update":
			wx.CallAfter(self._sapiUpdateNotice)

	def _sapiUpdateNotice(self):
		"""2.2: this update of Fasih brings new SAPI5 DLLs; only an administrator may put them where other programs load
		them from. Until then the voices are hidden in other programs."""
		if getattr(self, "_shownAtStart", False):
			return            # one dialog per start: asked at the next one
		self._shownAtStart = True
		mod = _sapi()
		if messageBox(_("This update of Fasih also updates its voices in other programs (JAWS, book readers...). Windows will ask "
		                "for administrator permission. Until then, Fasih's voices are hidden in other programs.\n\nUpdate them now?"),
		              _("Fasih in other programs"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION) != wx.YES:
			return

		def work():
			ok = mod.run_elevated(True)
			if ok:
				mod.write_settings(True)
				mod.write_voices()
			wx.CallAfter(messageBox, _("Fasih's voices in other programs are up to date. Programs that are already open must be restarted.")
				if ok else _("Fasih's voices in other programs were not updated (no administrator permission). They stay hidden until they are."),
				_("Fasih in other programs"), wx.OK | (wx.ICON_INFORMATION if ok else wx.ICON_WARNING))
		threading.Thread(target=work, daemon=True).start()

	def onSapi(self, evt=None):
		mod = _sapi()
		if not self.sapiItem.IsChecked():
			self._sapiOff(mod)
			return
		self.sapiItem.Check(False)          # checked again once it works
		if not mod.machine_ready() and messageBox(
				_("Fasih's voices will be listed among Windows' voices (SAPI5), for JAWS, book readers and other programs. They speak "
				  "through this add-on, with your Fasih settings and dictionary, and follow its updates.\n\n"
				  "Windows will ask once for administrator permission, to register them. Continue?"),
				_("Fasih in other programs"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION) != wx.YES:
			return
		progress = wx.ProgressDialog(_("Fasih in other programs"), _("Setting up..."), maximum=100, parent=gui.mainFrame,
			style=wx.PD_APP_MODAL | wx.PD_AUTO_HIDE | wx.PD_CAN_ABORT)
		state = {"cancel": False}

		def report(done, total):
			def upd():
				keep, _skip = progress.Update(min(99, done * 100 // max(total, 1)), _("Downloading Python ({done} of {total} MB)...").format(
					done=done >> 20, total=total >> 20))
				if not keep:
					state["cancel"] = True
			wx.CallAfter(upd)

		def work():
			try:
				mod.get_python(report, lambda: state["cancel"])
				wx.CallAfter(progress.Update, 99, _("Waiting for administrator permission..."))
				if (not mod.machine_ready() or not mod.machine_current()) and not mod.run_elevated(True):
					step = getattr(mod, "last_error", "")
					raise RuntimeError(_("Windows did not give the permission, or registering failed.") + (" (%s)" % step if step else ""))
				wx.CallAfter(progress.Update, 99, _("Checking that Fasih speaks..."))
				mod.write_settings(True)
				voices = mod.write_voices()
				err = mod.test_host()
				if err:
					raise RuntimeError(err)
				wx.CallAfter(done, None, voices)
			except KeyboardInterrupt:
				wx.CallAfter(done, "", [])
			except Exception as e:
				log.error("Fasih: SAPI5 setup", exc_info=True)
				wx.CallAfter(done, str(e), [])

		def done(err, voices):
			progress.Destroy()
			if err is None:
				self.sapiItem.Check(True)
				messageBox(_("Fasih's voices are now available in other programs: {voices}.\nPrograms that are already open must be "
					"restarted to see them. The first sentence can take a few seconds, while Fasih starts.").format(
					voices=", ".join("Fasih " + v[0] for v in voices)), _("Fasih in other programs"), wx.OK | wx.ICON_INFORMATION)
			elif err:
				messageBox(_("Fasih could not be made available to other programs: {error}").format(error=err), _("Error"), wx.OK | wx.ICON_ERROR)

		threading.Thread(target=work, daemon=True).start()

	def _sapiOff(self, mod):
		try:
			mod.write_settings(False)        # hidden at once, without administrator rights
		except Exception:
			log.error("Fasih: SAPI5 off", exc_info=True)
		if messageBox(_("Fasih's voices are hidden from other programs. Turning them on again will be instant.\n\n"
				"Also remove them from Windows completely? Windows will ask for administrator permission."),
				_("Fasih in other programs"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION) != wx.YES:
			return

		def work():
			ok = mod.run_elevated(False)
			if ok:
				mod.remove_user_part()
				shutil.rmtree(mod.SHARED, ignore_errors=True)      # a DLL still loaded by a program stays until it closes
			wx.CallAfter(messageBox, _("Fasih was removed from Windows' voices.") if ok else
				_("Fasih could not be removed from Windows' voices (no administrator permission). They stay hidden."),
				_("Fasih in other programs"), wx.OK | (wx.ICON_INFORMATION if ok else wx.ICON_WARNING))
		threading.Thread(target=work, daemon=True).start()

	def _trainerMonitor(self):
		"""Voices being trained when NVDA starts: keep the computer awake and say when they are ready."""
		try:
			if os.path.isdir(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Fasih", "Trainer", "jobs")):
				_trainer()._monitor.start()
		except Exception:
			log.error("Fasih: trainer monitor", exc_info=True)

	def onNeural(self, evt=None):
		gui.mainFrame.prePopup()
		try:
			NeuralVoicesDialog(gui.mainFrame).Show()
		except Exception:
			log.error("Fasih: neural voices", exc_info=True)
		finally:
			gui.mainFrame.postPopup()

	def onPhonon(self, evt=None):
		gui.mainFrame.prePopup()
		try:
			PhononVoicesDialog(gui.mainFrame).Show()
		except Exception:
			log.error("Fasih: Phonon voices", exc_info=True)
		finally:
			gui.mainFrame.postPopup()

	def onTiny(self, evt=None):
		gui.mainFrame.prePopup()
		try:
			TinyVoicesDialog(gui.mainFrame).Show()
		except Exception:
			log.error("Fasih: Tiny-voca voices", exc_info=True)
		finally:
			gui.mainFrame.postPopup()

	def onCadence(self, evt=None):
		gui.mainFrame.prePopup()
		try:
			CadenceVoicesDialog(gui.mainFrame).Show()
		except Exception:
			log.error("Fasih: Cadence Pulse voices", exc_info=True)
		finally:
			gui.mainFrame.postPopup()

	def onNetworks(self, evt=None):
		gui.mainFrame.prePopup()
		try:
			VoiceNetworksDialog(gui.mainFrame).Show()
		except Exception:
			log.error("Fasih: voice networks", exc_info=True)
		finally:
			gui.mainFrame.postPopup()

	def onTrainer(self, evt=None):
		try:
			_trainer().open_trainer()
		except Exception:
			log.error("Fasih: the trainer could not be opened", exc_info=True)
			messageBox(_("The voice trainer could not be opened. See NVDA's log for details."), _("Error"), wx.OK | wx.ICON_ERROR)

	def onInstallFile(self, evt=None):
		gui.mainFrame.prePopup()
		try:
			with wx.FileDialog(gui.mainFrame, _("Voice to install"), wildcard=_("Voice packs") + " (*.zip;*.nvda-addon)|*.zip;*.nvda-addon|" + _("All files") + " (*.*)|*.*",
			                   style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as d:
				if d.ShowModal() == wx.ID_OK:
					install_voice_file(d.GetPath(), gui.mainFrame)
		finally:
			gui.mainFrame.postPopup()

	def onExportVoices(self, evt=None):
		gui.mainFrame.prePopup()
		try:
			ExportVoicesDialog(gui.mainFrame).Show()
		except Exception:
			log.error("Fasih: export voices", exc_info=True)
		finally:
			gui.mainFrame.postPopup()

	def onHelp(self, evt=None):
		"""The add-on's own help page, in NVDA's language when there is one."""
		try:
			addon = next(a for a in addonHandler.getRunningAddons() if a.name == "fasih")
			path = addon.getDocFilePath()
		except Exception:
			path = None
		if path:
			os.startfile(path)
		else:
			import webbrowser
			webbrowser.open("https://github.com/riadassoum/Fasih#readme")

	def onReport(self, evt=None):
		"""2.2: what a problem report needs, copied for the user (no text that was read), then the issues page."""
		import platform, webbrowser
		import buildVersion
		lines = ["Fasih: %s" % next((a.version for a in addonHandler.getRunningAddons() if a.name == "fasih"), "?"),
		         "NVDA: %s" % buildVersion.version, "Windows: %s" % platform.platform()]
		try:
			import synthDriverHandler
			synth = synthDriverHandler.getSynth()
			lines.append("Synthesizer: %s" % synth.name)
			if synth.name == "fasih":
				lines.append("Voice: %s, other languages: %s" % (synth._get_voice(), synth._get_secondaryVoice()))
		except Exception:
			pass
		packs = sorted(a.name[len("RHVoice-voice-fasih-"):] for a in addonHandler.getRunningAddons() if a.name.startswith("RHVoice-voice-fasih-"))
		lines.append("Voice packs: %s" % (", ".join(packs) or "none"))
		failure = _lastStartFailure(self)
		if failure:
			lines.append("Fasih could not start: %s" % failure)
		text = "\n".join(lines)
		try:
			import api
			api.copyToClip(text)
		except Exception:
			log.error("Fasih: copy for a report", exc_info=True)
		messageBox(_("A short description of your setup was copied:\n\n{text}\n\nThe page where problems are reported opens now. "
		             "Paste it there, say what you did and what happened, and attach NVDA's log if you can (NVDA menu > Tools > "
		             "View log).").format(text=text), _("Report a problem"), wx.OK | wx.ICON_INFORMATION)
		webbrowser.open("https://github.com/riadassoum/Fasih/issues/new")

	def _startupNotice(self):
		for step in (self._loadFailedNotice, self._movedVoiceNotice, self._firstRunNotice):
			try:
				if step():
					self._shownAtStart = True
					return
			except Exception:
				log.error("Fasih: start-up notice", exc_info=True)

	def _loadFailedNotice(self):
		"""Fasih could not start at the last attempt: NVDA fell back to another synthesizer and said nothing about why."""
		path = os.path.join(globalVars.appArgs.configPath, "Fasih-config", "load_failed.txt")
		if not os.path.isfile(path):
			return False
		try:
			reason = open(path, encoding="utf-8").read().strip()
			os.remove(path)
		except OSError:
			return False
		try:
			import synthDriverHandler
			if synthDriverHandler.getSynth().name == "fasih":
				return False            # it loaded after all
			using = synthDriverHandler.getSynth().description
		except Exception:
			using = _("another synthesizer")
		self._startFailure = reason       # kept for Report a problem, after the note itself is gone
		log.warning("Fasih could not start: %s" % reason)
		msg = _("Fasih could not start, so NVDA is speaking with {using}. Restarting NVDA often fixes this; if it does not, "
		        "reinstall Fasih, or use Tools > Fasih > Report a problem. The details are in NVDA's log.").format(using=using)
		gui.mainFrame.prePopup()
		try:
			messageBox(msg, _("Fasih"), wx.OK | wx.ICON_WARNING)
		finally:
			gui.mainFrame.postPopup()
		return True

	def _firstRunNotice(self):
		"""Once, after Fasih is first installed: offer to make it NVDA's voice now (No is the default)."""
		flag = os.path.join(globalVars.appArgs.configPath, "Fasih-config", "welcomed")
		if os.path.exists(flag):
			return False
		try:
			os.makedirs(os.path.dirname(flag), exist_ok=True)
			open(flag, "w").close()
		except OSError:
			return False
		import synthDriverHandler
		try:
			if synthDriverHandler.getSynth().name == "fasih":
				return False            # already speaking with Fasih (an update, say): nothing to offer
		except Exception:
			pass
		gui.mainFrame.prePopup()
		try:
			answer = messageBox(_("Fasih is installed. Use it as NVDA's voice now? You can change this at any time in NVDA's "
			                      "Speech settings (NVDA+Control+S), where Fasih is in the list of synthesizers."),
			                    _("Fasih"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION)
		finally:
			gui.mainFrame.postPopup()
		if answer == wx.YES:
			if not synthDriverHandler.setSynth("fasih"):
				messageBox(_("Fasih could not be selected. See NVDA's log for details."), _("Fasih"), wx.OK | wx.ICON_ERROR)
		return True

	def _movedVoiceNotice(self):
		"""Once after updating from 1.2: the chosen voice is now a download."""
		import os
		path = os.path.join(globalVars.appArgs.configPath, "Fasih-config", "missing_voice.txt")
		try:
			with open(path, encoding="utf-8") as f:
				lines = [l.strip() for l in f.read().splitlines()] + ["", "", ""]
			os.remove(path)
		except Exception:
			return
		voice, fallback, kind = lines[0], lines[1], lines[2] or "moved"
		if not voice:
			return False
		# 2.2: the voice really in use is named (it was always "Aseel"), and any missing voice is reported, not only 1.2's
		using = fallback or _("the default voice")
		if kind == "moved":
			msg = _("{voice} is no longer part of the Fasih add-on, so Fasih is speaking with {using} for now. "
			        "{voice} and the other Arabic voices can be downloaded from Tools > Fasih > Download voices. "
			        "Open it now?").format(voice=voice, using=using)
		elif kind == "secondary":
			msg = _("The voice chosen for other languages, {voice}, is not installed, so Fasih is using {using} for them. "
			        "Open Tools > Fasih > Download voices now?").format(voice=voice, using=using)
		else:
			msg = _("The voice {voice} is not installed or could not be loaded, so Fasih is speaking with {using}. "
			        "Open Tools > Fasih > Download voices now?").format(voice=voice, using=using)
		gui.mainFrame.prePopup()
		try:
			answer = messageBox(msg, _("Fasih"), style=wx.YES_NO | wx.ICON_INFORMATION)
		finally:
			gui.mainFrame.postPopup()
		if answer == wx.YES:
			self.onVoices()
		return True

	def onDiacritize(self, evt=None):
		gui.mainFrame.prePopup()
		d = DiacritizeDialog(gui.mainFrame)
		d.Show()
		gui.mainFrame.postPopup()

	def onConvert(self, evt=None):
		if ConvertDialog._open:
			ConvertDialog._open.Raise()
			ConvertDialog._open.text.SetFocus()
			return
		gui.mainFrame.prePopup()
		d = ConvertDialog(gui.mainFrame)
		d.Show()
		gui.mainFrame.postPopup()

	def onDictionary(self, evt=None):
		gui.mainFrame.prePopup()
		d = DictionaryDialog(gui.mainFrame)
		d.ShowModal()
		d.Destroy()
		gui.mainFrame.postPopup()

	def onVoices(self, evt=None):
		import systemUtils
		def fetch():
			langs = []
			release = {}
			def counts():
				# 3.1: the download counts; without them (no answer, or GitHub's hourly limit) the window opens all the same
				try:
					r = requests.get(VOICES_RELEASE_API, timeout=(5, 6), headers={"Accept": "application/vnd.github+json"})
					r.raise_for_status()
					release.update(r.json())
				except Exception:
					log.debugWarning("Fasih: download counts unavailable", exc_info=True)
			counting = threading.Thread(target=counts, name="FasihDownloadCounts", daemon=True)
			counting.start()
			try:
				fv = requests.get(FASIH_URL, timeout=TIMEOUT).json()
				if fv.get("voices"):
					counting.join(7)
					if not counting.is_alive():
						_add_downloads(fv["voices"], release)
					langs += _fasih_groups(fv["voices"])
			except Exception:
				log.error("Fasih: Fasih voice list unavailable", exc_info=True)
			try:
				langs += _catalogue().get("languages", [])
			except Exception:
				log.error("Fasih: voice catalogue unavailable", exc_info=True)
			return {"languages": langs} if langs else None
		progress = gui.IndeterminateProgressDialog(gui.mainFrame, _("Fasih"), _("Getting the list of voices..."))
		try:
			data = systemUtils.ExecAndPump(fetch).funcRes
		finally:
			progress.done()
			progress.Destroy()
		if not data or not data.get("languages"):
			messageBox(_("The list of voices could not be retrieved. Check your internet connection."), _("Error"), style=wx.OK | wx.ICON_ERROR)
			return
		gui.mainFrame.prePopup()
		dlg = VoicesDialog(gui.mainFrame, data)
		dlg.Show()
		gui.mainFrame.postPopup()

	def terminate(self):
		if self.menu is not None:
			try:
				gui.mainFrame.sysTrayIcon.toolsMenu.Remove(self.menuItem)
			except Exception:
				pass
