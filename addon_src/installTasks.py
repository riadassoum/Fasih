# Fasih's install tasks: NVDA runs onInstall and onUninstall from this file, and only from a file of this name (until 3.2 it
# was called install.py, so neither ever ran).
#
# onUninstall runs while NVDA starts, before it can speak or show a window, and it runs for an update too (the old version
# is removed as the new one takes its place): it asks nothing, and during an update it does nothing.
import os


def _old_updater_waits():
	"""Whether Fasih's own updater, as it was before 3.2, is installing this on NVDA's main thread: it never offered the
	restart NVDA needs."""
	import sys
	import threading
	f = sys._current_frames().get(threading.main_thread().ident)
	names = set()
	while f is not None:
		names.add(f.f_code.co_name)
		f = f.f_back
	return "_install_addon_file" in names and "handleRemoteAddonInstall" not in names


def _offer_restart():
	"""Offers it for that updater, once its installation is over."""
	import wx

	def wait():
		if _old_updater_waits():
			wx.CallLater(300, wait)
			return
		from gui.addonGui import promptUserForRestart
		promptUserForRestart()
	wx.CallAfter(wait)


def onInstall():
	# Fasih in other programs is brought up to date by Fasih itself after the restart (_sapiUpdateNotice)
	try:
		if _old_updater_waits():
			_offer_restart()
	except Exception:
		from logHandler import log
		log.debugWarning("Fasih: the restart could not be offered", exc_info=True)


def onUninstall():
	"""Fasih in other programs: a Fasih that is gone cannot speak there, so its voices leave Windows' list (the user's own
	part of the registration, which needs no permission). The voices and settings stay for a later reinstallation."""
	here = os.path.dirname(os.path.abspath(__file__))
	if os.path.isdir(here + ".pendingInstall"):
		return                                   # an update: the new version is waiting beside this one
	try:
		import importlib.util
		path = os.path.join(here, "sapi", "fasih_sapi_setup.py")
		spec = importlib.util.spec_from_file_location("fasih_sapi_setup_uninstall", path)
		mod = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(mod)
		mod.remove_user_part()
	except Exception:
		from logHandler import log
		log.error("Fasih: hiding the SAPI5 voices while removing Fasih", exc_info=True)
