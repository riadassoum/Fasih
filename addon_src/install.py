# Fasih's install tasks. 2.2: removing Fasih no longer leaves its voice packs (each one an add-on of its own, with no
# menu left to remove it), its settings and, if Fasih in other programs was on, Windows' registration of a deleted
# voice behind. The user is asked once; keeping the settings is the default.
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


def _sapi_off():
	"""Fasih in other programs: hide the voices at once and unregister them (Windows asks for administrator permission)."""
	try:
		import importlib.util
		path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sapi", "fasih_sapi_setup.py")
		spec = importlib.util.spec_from_file_location("fasih_sapi_setup_uninstall", path)
		mod = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(mod)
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
