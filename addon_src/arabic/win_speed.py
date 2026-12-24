# -*- coding: utf-8 -*-
"""3.1.1: full processor speed for what stands between a key and the voice.

Windows 11 (and 10 on battery) saves power on programs that have no window and are not in front: it runs them slower and,
on processors with two kinds of cores, on the slow ones. Fasih's helpers (Rawi, the neural and Phonon voices) have no
window, and the user waits for them on every key. Windows lets a program say that its speed must not be reduced
(PowerThrottling, "HighQoS" in Microsoft's documentation). Priorities are not changed. Never raises; does nothing where
Windows does not know the setting."""

import os


def _state():
    import ctypes

    class State(ctypes.Structure):
        _fields_ = [("Version", ctypes.c_ulong), ("ControlMask", ctypes.c_ulong), ("StateMask", ctypes.c_ulong)]
    return ctypes, State(1, 1, 0)           # EXECUTION_SPEED is ours to set, and its throttling is off


def process(popen):
    """A helper started with subprocess.Popen. True when Windows accepted it."""
    if os.name != "nt":
        return False
    try:
        ctypes, st = _state()
        f = ctypes.WinDLL("kernel32", use_last_error=True).SetProcessInformation
        f.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong)
        return bool(f(int(popen._handle), 4, ctypes.byref(st), ctypes.sizeof(st)))       # ProcessPowerThrottling
    except Exception:
        return False


def this_thread():
    """The thread that calls it."""
    if os.name != "nt":
        return False
    try:
        ctypes, st = _state()
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentThread.restype = ctypes.c_void_p
        f = k.SetThreadInformation
        f.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong)
        return bool(f(k.GetCurrentThread(), 3, ctypes.byref(st), ctypes.sizeof(st)))      # ThreadPowerThrottling
    except Exception:
        return False
