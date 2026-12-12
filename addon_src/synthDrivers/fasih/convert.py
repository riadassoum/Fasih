"""Fasih 2.2: Convert text to audio. A Fasih driver instance of its own speaks the text piece by piece, its sound going
to a file (audio_out) instead of the speakers, while NVDA goes on speaking with its own voice. NVDA's speech ignores
this instance's notifications, which name it rather than NVDA's synthesizer."""
import os
import threading
import time

from . import audio_out, book_text

PARAGRAPH_PAUSE_MS = 450
PIECE_PAUSE_MS = 120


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
    s = driver.SynthDriver()
    s.saveSettings = lambda *a, **k: None
    if getattr(driver, "_post_filter", None) is not None:
        s._post_filter = driver._loud.Output(6.0)          # its own, not the one NVDA's speech goes through
    s._audio_sink = lambda r: audio_out.Sink(target, r)
    return s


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


def workers_wanted():
    """How many voices speak at once: the processor's cores less one for NVDA, at most 6."""
    return max(1, min(6, (os.cpu_count() or 2) - 1))


class Piece:
    """The sound of one piece, kept in memory until the pieces before it are written."""

    def __init__(self):
        self.chunks = []
        self.samples = 0

    def write(self, data, rate):
        self.chunks.append((rate, data))
        self.samples += len(data) // 2


def run(synths, text, writer, done_point, progress=None, cancel=None, stall=120.0):
    """Speak `text` into `writer` with the driver instances in `synths` (pairs of (synth, target)), each speaking its
    own pieces at the same time; the pieces are written in order. progress(done, total) is called as they are
    written; cancel is a threading.Event. Returns the seconds of sound written."""
    items = book_text.pieces(text)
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
    nxt = [0]

    def work(synth, target):
        ev = events[id(synth)]
        try:
            while not cancel.is_set():
                with lock:
                    i = nxt[0]
                    if i >= total:
                        return
                    nxt[0] += 1
                piece = Piece()
                target.writer = piece
                ev.clear()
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
        for i in range(total):
            with lock:
                while i not in results and not errors and not cancel.is_set():
                    lock.wait(0.2)
                if errors:
                    raise errors[0]
                if cancel.is_set():
                    raise Cancelled()
                piece = results.pop(i)
            for rate, data in piece.chunks:
                writer.write(data, rate)
            if piece.samples:
                writer.silence(PARAGRAPH_PAUSE_MS if items[i][1] else PIECE_PAUSE_MS)
            if progress:
                progress(i + 1, total)
    except BaseException:
        cancel.set()
        raise
    finally:
        for t in threads:
            t.join(5)
        done_point.unregister(on_done)
    return writer.samples / float(writer.rate or 1)
