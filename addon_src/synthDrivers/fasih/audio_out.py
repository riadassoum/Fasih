"""Fasih 2.2: audio files for Tools > Fasih > Convert text to audio. WAV with Python's wave module; MP3 (shine) and
Ogg Opus (libopus) through fasih_audio.dll, with the Ogg pages written here. Mono 16-bit sound goes in at the voice's
own rate; a different rate later in the text (a voice for another language) is converted to the first one."""
import array
import ctypes
import os
import struct
import wave

FORMATS = (("wav", "WAV"), ("mp3", "MP3"), ("opus", "Opus (.opus)"))
MP3_BITRATES = (32, 48, 64, 96, 128, 160)        # kbps; MPEG-2 (16, 22.05 and 24 kHz) goes up to 160
OPUS_BITRATES = (16, 24, 32, 48, 64)             # kbps


def _lib():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.environ.get("FASIH_AUDIO_LIB", ""), os.path.join(here, "lib", "x64", "fasih_audio.dll")):
        if p and os.path.isfile(p):
            L = ctypes.CDLL(p)
            L.fa_mp3_open.restype = ctypes.c_void_p
            L.fa_mp3_open.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_int)
            L.fa_mp3_samples.argtypes = (ctypes.c_void_p,)
            L.fa_mp3_encode.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)
            L.fa_mp3_flush.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)
            L.fa_mp3_close.argtypes = (ctypes.c_void_p,)
            L.fa_opus_open.restype = ctypes.c_void_p
            L.fa_opus_open.argtypes = (ctypes.c_int, ctypes.c_int)
            L.fa_opus_lookahead.argtypes = (ctypes.c_void_p,)
            L.fa_opus_encode.argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int)
            L.fa_opus_close.argtypes = (ctypes.c_void_p,)
            return L
    raise OSError("fasih_audio.dll not found")


def resample(data, src, dst, state=None):
    """Linear interpolation, 16-bit mono; only used when a voice for another language has another rate."""
    a = array.array("h")
    a.frombytes(data[:len(data) & ~1])
    if src == dst or not a:
        return a.tobytes(), state
    prev = state if state is not None else a[0]
    pts = [prev] + list(a)
    n_out = int(len(a) * dst / src)
    step = src / dst
    out = array.array("h", bytes(2 * n_out))
    for i in range(n_out):
        x = i * step
        k = int(x)
        f = x - k
        v = pts[k] * (1 - f) + pts[min(k + 1, len(pts) - 1)] * f
        out[i] = int(max(-32768, min(32767, v)))
    return out.tobytes(), a[-1]


class _Base:
    rate = 0

    def __init__(self, path):
        self.path = path
        self.samples = 0
        self._src_rates = {}

    def write(self, data, rate):
        """16-bit mono at `rate`; the first rate is the file's."""
        if not data:
            return
        if not self.rate:
            self._open(rate)
        if rate != self.rate:
            data, self._src_rates[rate] = resample(data, rate, self.rate, self._src_rates.get(rate))
        self.samples += len(data) // 2
        self._write(data)

    def silence(self, ms):
        if self.rate:
            self.write(bytes(2 * (self.rate * ms // 1000)), self.rate)


class WavWriter(_Base):
    def _open(self, rate):
        self.rate = rate
        self.w = wave.open(self.path, "wb")
        self.w.setnchannels(1)
        self.w.setsampwidth(2)
        self.w.setframerate(rate)

    def _write(self, data):
        self.w.writeframes(data)

    def close(self):
        if self.rate:
            self.w.close()


class Mp3Writer(_Base):
    RATES = (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000)

    def __init__(self, path, kbps=64):
        super().__init__(path)
        self.kbps = kbps
        self.L = _lib()

    def _open(self, rate):
        if rate not in self.RATES:
            rate = 24000
        self.rate = rate
        kbps = self.kbps
        if rate < 32000:
            kbps = min(kbps, 160)
        elif kbps < 32:
            kbps = 32
        self.enc = self.L.fa_mp3_open(rate, kbps, 1)
        if not self.enc:
            raise OSError("the MP3 encoder refused %d Hz at %d kbps" % (rate, kbps))
        self.n = self.L.fa_mp3_samples(self.enc)
        self.f = open(self.path, "wb")
        self.pending = b""
        self.out = ctypes.create_string_buffer(1 << 16)

    def write(self, data, rate):
        if not self.rate:
            self._open(rate)
        super().write(data, rate)

    def _write(self, data):
        self.pending += data
        step = 2 * self.n
        k = 0
        while len(self.pending) - k >= step:
            w = self.L.fa_mp3_encode(self.enc, ctypes.c_char_p(self.pending[k:k + step]), self.out, len(self.out))
            if w < 0:
                raise OSError("the MP3 encoder failed")
            if w:
                self.f.write(self.out.raw[:w])
            k += step
        self.pending = self.pending[k:]

    def close(self):
        if not self.rate:
            return
        try:
            if self.pending:
                self._write(self.pending + bytes(2 * self.n - len(self.pending)))
            w = self.L.fa_mp3_flush(self.enc, self.out, len(self.out))
            if w > 0:
                self.f.write(self.out.raw[:w])
        finally:
            self.L.fa_mp3_close(self.enc)
            self.f.close()


def _ogg_crc_table():
    t = []
    for i in range(256):
        r = i << 24
        for _k in range(8):
            r = ((r << 1) ^ 0x04C11DB7) if r & 0x80000000 else (r << 1)
        t.append(r & 0xFFFFFFFF)
    return t


_CRC = _ogg_crc_table()


def _ogg_crc(data):
    c = 0
    for b in data:
        c = ((c << 8) & 0xFFFFFFFF) ^ _CRC[((c >> 24) & 0xFF) ^ b]
    return c


class OpusWriter(_Base):
    RATES = (8000, 12000, 16000, 24000, 48000)

    def __init__(self, path, kbps=32, title=""):
        super().__init__(path)
        self.kbps = kbps
        self.title = title
        self.L = _lib()

    def _open(self, rate):
        if rate not in self.RATES:
            rate = 24000 if rate < 32000 else 48000
        self.rate = rate
        self.enc = self.L.fa_opus_open(rate, self.kbps * 1000)
        if not self.enc:
            raise OSError("the Opus encoder refused %d Hz" % rate)
        self.frame = rate // 50                       # 20 ms
        self.pre = self.L.fa_opus_lookahead(self.enc) * 48000 // rate
        self.f = open(self.path, "wb")
        self.serial = 0x46617369                      # "Fasi"
        self.seq = 0
        self.granule = 0
        self.pending = b""
        self.packets = []
        self.out = ctypes.create_string_buffer(4000)
        head = b"OpusHead" + struct.pack("<BBHIhB", 1, 1, self.pre, rate, 0, 0)
        self._page([head], 0, bos=True)
        vendor = b"Fasih"
        tags = [b"ENCODER=Fasih"] + ([("TITLE=" + self.title).encode("utf-8")] if self.title else [])
        t = b"OpusTags" + struct.pack("<I", len(vendor)) + vendor + struct.pack("<I", len(tags))
        for x in tags:
            t += struct.pack("<I", len(x)) + x
        self._page([t], 0)

    def write(self, data, rate):
        if not self.rate:
            self._open(rate)
        super().write(data, rate)

    def _page(self, packets, granule, bos=False, eos=False):
        lacing = b""
        for p in packets:
            lacing += b"\xff" * (len(p) // 255) + bytes([len(p) % 255])
        flags = (2 if bos else 0) | (4 if eos else 0)
        hdr = b"OggS" + struct.pack("<BBqIII", 0, flags, granule, self.serial, self.seq, 0) + bytes([len(lacing)]) + lacing
        body = b"".join(packets)
        crc = _ogg_crc(hdr + body)
        hdr = hdr[:22] + struct.pack("<I", crc) + hdr[26:]
        self.f.write(hdr + body)
        self.seq += 1

    def _flush_packets(self, eos=False):
        if self.packets or eos:
            self._page(self.packets, self.granule, eos=eos)
            self.packets = []

    def _write(self, data):
        self.pending += data
        step = 2 * self.frame
        k = 0
        while len(self.pending) - k >= step:
            self._encode(self.pending[k:k + step])
            k += step
        self.pending = self.pending[k:]

    def _encode(self, pcm):
        w = self.L.fa_opus_encode(self.enc, ctypes.c_char_p(pcm), self.frame, self.out, len(self.out))
        if w < 0:
            raise OSError("the Opus encoder failed (%d)" % w)
        pkt = self.out.raw[:w]
        # a full page goes out before this packet is added, so the last packet always waits for close(), whose page
        # carries the real end
        if len(self.packets) >= 50 or sum(len(p) // 255 + 1 for p in self.packets) + len(pkt) // 255 + 1 > 255:
            self._flush_packets()
        self.packets.append(pkt)
        self.granule += 960                           # 20 ms at 48 kHz

    def close(self):
        if not self.rate:
            return
        try:
            real = self.samples * 48000 // self.rate
            if self.pending:
                self._encode(self.pending + bytes(2 * self.frame - len(self.pending)))
                self.pending = b""
            # the encoder's lookahead still to come out: one more frame of silence; the last page then says where the
            # sound really ends, so players trim the padding
            self._encode(bytes(2 * self.frame))
            self.granule = min(self.granule, real + self.pre)
            self._flush_packets(eos=True)
        finally:
            self.L.fa_opus_close(self.enc)
            self.f.close()


def open_writer(fmt, path, kbps=None, title=""):
    if fmt == "mp3":
        return Mp3Writer(path, kbps or 64)
    if fmt == "opus":
        return OpusWriter(path, kbps or 32, title)
    return WavWriter(path)


class Sink:
    """What the driver instance plays its sound to (nvwave.WavePlayer's methods): it goes to the writer."""

    def __init__(self, target, rate):
        self.target = target          # anything with a .writer, which can change from one conversion to the next
        self.rate = rate

    def feed(self, data, size=None, onDone=None):
        if size is not None:
            data = bytes(data[:size])
        w = self.target.writer
        if data and w is not None:
            w.write(bytes(data), self.rate)
        if onDone:
            onDone()

    def idle(self): pass
    def stop(self): pass
    def pause(self, switch): pass
    def close(self): pass
    def sync(self): pass
