# Fasih's install tasks. 2.2: removing Fasih no longer leaves its voice packs (each one an add-on of its own, with no
# menu left to remove it), its settings and, if Fasih in other programs was on, Windows' registration of a deleted
# voice and the administrator-owned copy of its host behind. The user is asked once; keeping the settings is the default.
# Installing or updating Fasih also updates that copy (onInstall).
import os
import shutil

import addonHandler
import globalVars

addonHandler.initTranslation()


def _ask():
	"""True to remove the voice packs and settings as well."""
	try:
		import gui
		import wx
		return gui.messageBox(
			_("Fasih is being removed. Also remove the Fasih voices you downloaded and Fasih's settings and dictionary?\n\n"
			  "Choose No to keep them, so that they are there again if you reinstall Fasih."),
			_("Removing Fasih"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION) == wx.YES
	except Exception:
		return False


def _sapi_module(name):
	import importlib.util
	path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sapi", "fasih_sapi_setup.py")
	spec = importlib.util.spec_from_file_location(name, path)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


def onInstall():
	"""2.2: when Fasih is installed or updated and Fasih in other programs is set up, the administrator-owned copy of the
	speech host and the SAPI5 DLLs are brought up to this version now (Windows asks for permission), so the other programs
	keep speaking after the restart instead of waiting for the next question."""
	try:
		mod = _sapi_module("fasih_sapi_setup_install")
		if not mod.machine_ready() or mod.machine_current():
			return
	except Exception:
		return
	try:
		import gui
		import wx
		if gui.messageBox(_("Fasih's voices are also set up in other programs (JAWS, book readers...). They are updated with "
		                    "Fasih: Windows will ask for administrator permission. Update them now?"),
		                  _("Fasih in other programs"), wx.YES_NO | wx.ICON_QUESTION) != wx.YES:
			return
	except Exception:
		return
	try:
		mod.run_elevated(True)
	except Exception:
		from logHandler import log
		log.error("Fasih: updating the SAPI5 voices while installing Fasih", exc_info=True)


def _sapi_off():
	"""Fasih in other programs: hide the voices at once and unregister them (Windows asks for administrator permission)."""
	try:
		mod = _sapi_module("fasih_sapi_setup_uninstall")
	except Exception:
		return
	try:
		if not mod.machine_ready():
			mod.remove_user_part()
			return
		mod.write_settings(False)
		if mod.run_elevated(False):
			mod.remove_user_part()
			shutil.rmtree(mod.SHARED, ignore_errors=True)
	except Exception:
		from logHandler import log
		log.error("Fasih: unregistering the SAPI5 voices while removing Fasih", exc_info=True)


def onUninstall():
	_sapi_off()                     # a registration pointing at a deleted host is never useful, whatever the answer
	if not _ask():
		return
	for addon in addonHandler.getAvailableAddons():
		if addon.name.startswith("RHVoice-voice-fasih-") and not addon.isPendingRemove:
			try:
				addon.requestRemove()
			except Exception:
				pass
	shutil.rmtree(os.path.join(globalVars.appArgs.configPath, "Fasih-config"), ignore_errors=True)
	try:
		import config
		speech = config.conf["speech"]
		if "fasih" in speech:
			del speech["fasih"]
	except Exception:
		pass
