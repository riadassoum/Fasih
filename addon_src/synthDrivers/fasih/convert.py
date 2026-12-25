"""Fasih 2.2: Convert text to audio. A Fasih driver instance of its own speaks the text piece by piece, its sound going
to a file (audio_out) instead of the speakers, while NVDA goes on speaking with its own voice. NVDA's speech ignores
this instance's notifications, which name it rather than NVDA's synthesizer."""
import array
import hashlib
import os
import re
import struct
import sys
import threading
import time

from . import audio_out, book_text

# 2.22: the silence between sentences and between paragraphs is chosen in the window. None leaves the pauses the voice
# makes when it speaks (its own silence at the end of a sentence, nothing added); a number of milliseconds is the whole
# silence heard there: the voice's own trailing silence is trimmed and exactly that much is put in its place.
PAUSE_CHOICES = (None, 100, 200, 300, 400, 500, 600, 750, 1000, 1500, 2000, 3000)
SENTENCE_PAUSE_MS = None
PARAGRAPH_PAUSE_MS = 600
QUIET = 96          # samples this close to zero at the end of a piece are its silence (about -50 dB)
KEEP_MS = 20        # kept of that silence, so the voice's last sound fades out as it does when it speaks


class Cancelled(Exception):
    pass


class Target:
    """Where the converter's driver instance sends its sound: the writer of the conversion under way (None between
    conversions, when nothing should be written)."""
    writer = None


def new_synth(target):
    """A Fasih driver instance of its own whose sound goes to target.writer. Its settings are never saved, so NVDA's
    own Fasih settings are not touched."""
    from synthDrivers import fasih as driver
    s = driver.SynthDriver(standalone=True)
    s.saveSettings = lambda *a, **k: None
    if getattr(driver, "_post_filter", None) is not None:
        s._post_filter = driver._loud.Output(6.0)          # its own, not the one NVDA's speech goes through
    s._audio_sink = lambda r: audio_out.Sink(target, r)
    # 3.0: a converting voice works below normal priority (its speech thread here, and a Phonon voice's helper), so it
    # takes every core that is free but gives way at once to NVDA, the browser and whatever you are doing meanwhile
    s._background = True
    try:
        s._SynthDriver__tts_queue.put(_lower_priority)
    except Exception:
        pass
    return s


def _lower_priority():
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetThreadPriority(k.GetCurrentThread(), -1)            # THREAD_PRIORITY_BELOW_NORMAL
    except Exception:
        pass


def configure(s, voice, secondary, rate, pitch, volume, boost=False):
    # through the setters themselves, which NVDA's properties call too
    if voice:
        s._set_voice(voice)
    if secondary:
        try:
            s._set_secondaryVoice(secondary)
        except Exception:
            pass
    s._set_rateBoost(bool(boost))
    s._set_rate(rate)
    s._set_pitch(pitch)
    s._set_volume(volume)


PER_WORKER_MB = 150      # one more voice converting text costs about 100 MB; kept with room to spare
MAX_WORKERS = 32


def _free_mb():
    """Memory free for programs right now, in MB; None when it cannot be told."""
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + \
                           [(n, ctypes.c_ulonglong) for n in ("tp", "ap", "tf", "af", "tv", "av", "aev")]
            m = MS()
            m.len = ctypes.sizeof(MS)
            if ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(m)):
                return m.ap // 2 ** 20
            return None
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return None


PHONON_WORKER_MB = 450   # 3.0: a Phonon voice converting carries a driver and a copy of the model


def workers_wanted(voice=None):
    """How many voices speak at once: as many as half the free memory allows, at most 32. 3.0: one for every processor
    core: they work below normal priority, so NVDA and the rest of the computer are served first and no core needs
    keeping free for them (one was kept before). A Phonon voice's model already works on every core, so one copy for
    every four (two physical cores each), and more memory each."""
    cores = os.cpu_count() or 2
    phonon = bool(voice) and str(voice).startswith("phonon:")
    tiny = bool(voice) and str(voice).startswith("tinyvoca:")          # 3.2: a driver and a small model each
    n = max(1, min(MAX_WORKERS, cores // 4 if phonon else cores // 2 if tiny else cores))
    free = _free_mb()
    if free is not None:
        n = max(1, min(n, free // 2 // (PHONON_WORKER_MB if phonon or tiny else PER_WORKER_MB)))
    return n


# --- 3.0: a conversion that stopped (a crash, a stop, a voice that failed) goes on where it stopped next time --------
def resume_key(text, settings):
    """What a conversion is: its text and everything that changes its sound."""
    h = hashlib.sha256(text.encode("utf-8"))
    h.update(repr(sorted(settings.items())).encode("utf-8"))
    return h.hexdigest()[:24]


class Journal:
    """The sound of each finished piece, in order, in a file of Fasih's settings folder, so a conversion that stopped is
    taken up again from its next piece. Removed when the conversion is saved."""

    def __init__(self, path):
        self.path = path
        self.f = None

    def done(self):
        """How many pieces are kept (a piece cut short by a crash is not counted)."""
        return sum(1 for _r in self.read())

    def read(self):
        """Each kept piece: (index, [(rate, data)], pause ms or None)."""
        try:
            f = open(self.path, "rb")
        except OSError:
            return
        with f:
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return
                i, n = struct.unpack("<II", head)
                chunks = []
                for _k in range(n):
                    h2 = f.read(8)
                    if len(h2) < 8:
                        return
                    rate, size = struct.unpack("<II", h2)
                    data = f.read(size)
                    if len(data) < size:
                        return
                    chunks.append((rate, data))
                tail = f.read(4)
                if len(tail) < 4:
                    return
                (pause,) = struct.unpack("<i", tail)
                yield i, chunks, (None if pause < 0 else pause)

    def keep(self, i, chunks, pause, good_until=None):
        if self.f is None:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            self.f = open(self.path, "r+b" if os.path.exists(self.path) else "wb", buffering=1024 * 1024)
            self.flushed = time.time()
            self.f.seek(good_until if good_until is not None else 0)
            self.f.truncate()
        self.f.write(struct.pack("<II", i, len(chunks)))
        for rate, data in chunks:
            self.f.write(struct.pack("<II", rate, len(data)))
            self.f.write(data)
        self.f.write(struct.pack("<i", -1 if pause is None else int(pause)))
        # 3.0: written in large pieces and handed to the disk every 10 s, not after every sentence: at most the last
        # few seconds are made again after a crash
        if time.time() - self.flushed > 10.0:
            self.f.flush()
            self.flushed = time.time()

    def size_kept(self):
        """Where the last whole piece ends in the file."""
        end = 0
        try:
            with open(self.path, "rb") as f:
                while True:
                    head = f.read(8)
                    if len(head) < 8:
                        break
                    _i, n = struct.unpack("<II", head)
                    ok = True
                    for _k in range(n):
                        h2 = f.read(8)
                        if len(h2) < 8:
                            ok = False
                            break
                        _rate, size = struct.unpack("<II", h2)
                        f.seek(size, 1)
                    if not ok or len(f.read(4)) < 4:
                        break
                    end = f.tell()
        except OSError:
            pass
        return end

    def close(self):
        if self.f is not None:
            self.f.close()
            self.f = None

    def remove(self):
        self.close()
        try:
            os.remove(self.path)
        except OSError:
            pass


_SENT_END = re.compile(r"(?<=[.!?\u061f\u06d4\u3002\u2026])\s+")


def _splitter(synths):
    """The driver's own sentence splitter, so each sentence is diacritized exactly as when NVDA speaks it; a plain
    split at sentence ends when the driver has none (the tests' stand-in voices)."""
    try:
        mod = sys.modules.get(type(synths[0][0]).__module__)
        split = getattr(mod, "_sentences", None)
        if split is not None:
            return split
    except Exception:
        pass
    return lambda t: [x for x in _SENT_END.split(t) if x.strip()]


def by_sentence(items, split):
    """Each piece cut into its sentences; the last one keeps the piece's end of paragraph."""
    out = []
    for text, ends_para in items:
        parts = [p.strip() for p in split(text) if p.strip()] or [text]
        out.extend((p, ends_para and k == len(parts) - 1) for k, p in enumerate(parts))
    return out


def trim_tail(chunks, keep_ms=KEEP_MS, quiet=QUIET):
    """The chunks without the silence after the voice's last sound, but for keep_ms of it."""
    chunks = list(chunks)
    removed = 0.0             # seconds of silence taken off
    while chunks:
        rate, data = chunks[-1]
        a = array.array("h")
        a.frombytes(data[:len(data) // 2 * 2])
        n = len(a)
        while n and -quiet <= a[n - 1] <= quiet:
            n -= 1
        removed += (len(a) - n) / float(rate)
        if n == 0:
            chunks.pop()          # a chunk of silence alone
            continue
        keep = int(min(removed, keep_ms / 1000.0) * rate)
        chunks[-1] = (rate, (a[:n] + a[n:n + keep]).tobytes() + bytes(2 * max(0, keep - (len(a) - n))))
        break
    return chunks


class Piece:
    """The sound of one piece, kept in memory until the pieces before it are written."""

    def __init__(self):
        self.chunks = []
        self.samples = 0

    def write(self, data, rate):
        self.chunks.append((rate, data))
        self.samples += len(data) // 2


def run(synths, text, writer, done_point, progress=None, cancel=None, stall=120.0,
        sentence_pause=SENTENCE_PAUSE_MS, paragraph_pause=PARAGRAPH_PAUSE_MS, speed=1.0, journal=None, skipped=None):
    """Speak `text` into `writer` with the driver instances in `synths` (pairs of (synth, target)), each speaking its
    own pieces at the same time; the pieces are written in order. progress(done, total) is called as they are
    written; cancel is a threading.Event. sentence_pause and paragraph_pause are milliseconds of silence, or None
    for the voice's own pauses. Returns the seconds of sound written.
    3.0: speed (how much faster than rate 50 the voice speaks) shortens the chosen pauses as much, so they keep their
    place in the speech. journal (a Journal): the pieces already made in a conversion that stopped are written from it
    and only the rest is spoken, and each new piece is kept there. A piece the voice cannot say is tried once more, then
    left out (a short silence in its place) and its text added to skipped (a list), instead of ending the conversion."""
    if speed and speed > 1.0:
        sentence_pause = None if sentence_pause is None else int(sentence_pause / speed)
        paragraph_pause = None if paragraph_pause is None else int(paragraph_pause / speed)
    items = book_text.pieces(text)
    if sentence_pause is not None:
        items = by_sentence(items, _splitter(synths))
    total = len(items)
    if not total:
        raise ValueError("there is no text to convert")
    cancel = cancel or threading.Event()
    events = {id(s): threading.Event() for s, _t in synths}

    def on_done(synth=None, **kw):
        e = events.get(id(synth))
        if e is not None:
            e.set()
    results = {}
    errors = []
    lock = threading.Condition()
    start = 0
    if journal is not None:
        good = journal.size_kept()
        for i, chunks, pause in journal.read():
            if i != start or i >= total:
                break
            for rate, data in chunks:
                writer.write(data, rate)
            if pause:
                writer.silence(pause)
            start += 1
            if progress:
                progress(start, total)
        journal_end = good
    nxt = [start]

    def work(synth, target):
        ev = events[id(synth)]
        try:
            while not cancel.is_set():
                with lock:
                    i = nxt[0]
                    if i >= total:
                        return
                    nxt[0] += 1
                for attempt in (0, 1):
                    piece = Piece()
                    target.writer = piece
                    ev.clear()
                    try:
                        synth.speak([items[i][0]])
                        last, seen = time.time(), 0
                        while not ev.wait(0.1):
                            if cancel.is_set():
                                synth.cancel()
                                return
                            if piece.samples != seen:
                                last, seen = time.time(), piece.samples
                            elif time.time() - last > stall:
                                raise RuntimeError("the voice stopped answering during piece %d of %d" % (i + 1, total))
                        break
                    except Exception:
                        try:
                            synth.cancel()
                        except Exception:
                            pass
                        if skipped is None:
                            raise
                        if attempt:
                            # tried twice: left out, so one bad sentence does not lose the whole book
                            piece = Piece()
                            piece.failed = True
                            with lock:
                                skipped.append((i + 1, items[i][0]))
                target.writer = None
                with lock:
                    results[i] = piece
                    lock.notify_all()
        except Exception as e:
            with lock:
                errors.append(e)
                lock.notify_all()
        finally:
            target.writer = None
    done_point.register(on_done)
    threads = [threading.Thread(target=work, args=st, daemon=True) for st in synths]
    try:
        for t in threads:
            t.start()
        for i in range(start, total):
            with lock:
                while i not in results and not errors and not cancel.is_set():
                    lock.wait(0.2)
                if errors:
                    raise errors[0]
                if cancel.is_set():
                    raise Cancelled()
                piece = results.pop(i)
            if i < start:
                continue
            pause = paragraph_pause if items[i][1] else sentence_pause
            chunks = piece.chunks if pause is None else trim_tail(piece.chunks)
            for rate, data in chunks:
                writer.write(data, rate)
            if piece.samples and pause:
                writer.silence(pause)
            elif getattr(piece, "failed", False):
                writer.silence(500)
            if journal is not None:
                journal.keep(i, chunks, pause if piece.samples else (500 if getattr(piece, "failed", False) else None),
                             journal_end)
                journal_end = None
            if progress:
                progress(i + 1, total)
    except BaseException:
        cancel.set()
        raise
    finally:
        for t in threads:
            t.join(5)
        done_point.unregister(on_done)
        if journal is not None:
            journal.close()
    return writer.samples / float(writer.rate or 1)
