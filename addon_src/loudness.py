# Fasih output stage: DC/rumble high-pass (after PlanetBlindTech's post-filter), make-up
# gain and a look-ahead peak limiter. Pure Python (array module): NVDA never loads numpy.
#
# The limiter only turns the gain down and back up smoothly (2 ms look-ahead, about 60 ms
# release), so it never clips or reshapes the waveform. That lets Fasih play about 6 dB
# louder than before, so volume 100 is as loud as other screen-reader voices.
import array
import ctypes
import os

BLOCK = 48                 # 2 ms at 24 kHz: look-ahead and gain-update step
CEIL = 0.97 * 32767        # highest sample value the limiter lets through
RELEASE = 1.024            # gain may rise by this factor per block (about 6 dB in 60 ms)
HP_POLE = 0.9965           # DC-blocking high-pass, same as PlanetBlindTech's filter
TRIM_LEVEL = 200           # about -44 dBFS: below this, the start of an utterance counts as silence
TRIM_KEEP = 120            # 5 ms at 24 kHz kept before the first sound, so its onset is not cut


def _native():
    """fasih_audio.dll's copy of this stage (identical sound, several times faster, and it does not hold Python's
    lock, so the voices converting text to audio run truly side by side); None means the Python code below."""
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.environ.get("FASIH_AUDIO_LIB", ""), os.path.join(here, "lib", "x64", "fasih_audio.dll")):
        if p and os.path.isfile(p):
            try:
                L = ctypes.CDLL(p)
                L.fa_limit_size.restype = ctypes.c_int
                L.fa_limit_reset.argtypes = (ctypes.c_void_p, ctypes.c_double)
                L.fa_limit_process.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)
                L.fa_limit_flush.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
                return L
            except (OSError, AttributeError):
                pass
    return None


_lib = []


def _get_native():
    if not _lib:
        _lib.append(_native() if os.environ.get("FASIH_PY_LIMITER") != "1" else None)
    return _lib[0]


class Output:
    def __init__(self, gain_db=6.0, keep=TRIM_KEEP):
        self.keep = keep           # samples kept before the first sound
        self._base = self.makeup = 10 ** (gain_db / 20.0)
        self._n = _get_native()
        self._st = ctypes.create_string_buffer(self._n.fa_limit_size()) if self._n else None
        self.trim_next = False     # set when an utterance starts: drop its leading silence
        self.trim_enabled = True
        self._trim_tail = []
        self.reset()

    def _trim(self, a):
        """Drop the silence before the first sound of an utterance (keeping a few ms of it)."""
        KEEP = self.keep
        for i, v in enumerate(a):
            if v > TRIM_LEVEL or v < -TRIM_LEVEL:
                keep = (self._trim_tail + list(a[max(0, i - KEEP):i]))[-KEEP:]
                self.trim_next = False
                self._trim_tail = []
                return array.array("h", keep) + a[i:]
        self._trim_tail = (self._trim_tail + list(a[-KEEP:]))[-KEEP:]
        return array.array("h")

    def set_gain(self, gain):
        """3.2: the voice's own gain on top of the make-up gain; takes effect at the next reset (a new message)."""
        self.makeup = self._base * gain

    def reset(self):
        if self._n:
            self._n.fa_limit_reset(self._st, self.makeup)
            return
        self._x1 = 0.0
        self._y1 = 0.0
        self._held = []        # the delayed block (already high-passed and amplified)
        self._held_peak = 0.0
        self._g = 1.0          # gain at the start of the held block
        self._carry = []       # samples not yet forming a whole block

    def _prep(self, samples):
        # high-pass + make-up gain, sample by sample
        x1, y1, m, p = self._x1, self._y1, self.makeup, HP_POLE
        out = []
        ap = out.append
        for x in samples:
            y = x - x1 + p * y1
            x1, y1 = x, y
            ap(y * m)
        self._x1, self._y1 = x1, y1
        return out

    def _emit_held(self, next_peak, dst):
        """Play the held block, ramping its gain to a value safe for it and the next block."""
        blk = self._held
        if not blk:
            return
        # never enter a block with more gain than it can take (the first block of an
        # utterance used to start at full gain, so a full-scale onset clipped)
        g0 = min(self._g, CEIL / max(self._held_peak, 1e-9))
        lim = min(1.0, CEIL / max(self._held_peak, next_peak, 1e-9))
        g1 = min(lim, g0 * RELEASE, 1.0)
        n = len(blk)
        step = (g1 - g0) / n
        g = g0
        for v in blk:
            g += step
            s = int(v * g)
            dst.append(32767 if s > 32767 else (-32768 if s < -32768 else s))
        self._g = g1

    def process(self, data):
        a = array.array("h")
        a.frombytes(data[:len(data) & ~1])
        if self.trim_next and self.trim_enabled:
            a = self._trim(a)
        if not a:
            return b""
        if self._n:
            out = array.array("h", bytes(2 * (len(a) + BLOCK)))
            w = self._n.fa_limit_process(self._st, a.buffer_info()[0], len(a), out.buffer_info()[0])
            return out[:w].tobytes()
        buf = self._carry + self._prep(a)
        out = array.array("h")
        nfull = len(buf) // BLOCK * BLOCK
        for i in range(0, nfull, BLOCK):
            blk = buf[i:i + BLOCK]
            pk = max(max(blk), -min(blk))
            self._emit_held(pk, out)
            self._held, self._held_peak = blk, pk
        self._carry = buf[nfull:]
        return out.tobytes()

    def flush(self):
        """End of an utterance: play what is still held back."""
        if self._n:
            out = array.array("h", bytes(4 * BLOCK))
            w = self._n.fa_limit_flush(self._st, out.buffer_info()[0])
            return out[:w].tobytes()
        out = array.array("h")
        tail = self._carry
        self._carry = []
        pk = max(max(tail), -min(tail)) if tail else 0.0
        self._emit_held(pk, out)
        self._held, self._held_peak = tail, pk
        self._emit_held(0.0, out)
        self._held, self._held_peak = [], 0.0
        return out.tobytes()
