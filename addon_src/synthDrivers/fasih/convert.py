"""Fasih 2.2: Convert text to audio. A Fasih driver instance of its own speaks the text piece by piece, its sound going
to a file (audio_out) instead of the speakers, while NVDA goes on speaking with its own voice. NVDA's speech ignores
this instance's notifications, which name it rather than NVDA's synthesizer."""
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


def configure(s, voice, secondary, rate, pitch, volume):
    # through the setters themselves, which NVDA's properties call too
    if voice:
        s._set_voice(voice)
    if secondary:
        try:
            s._set_secondaryVoice(secondary)
        except Exception:
            pass
    s._set_rate(rate)
    s._set_pitch(pitch)
    s._set_volume(volume)


def run(synth, text, writer, done_point, progress=None, cancel=None, stall=120.0):
    """Speak `text` with `synth` into `writer`, piece by piece. progress(done, total) is called after each piece;
    cancel is a threading.Event. Returns the seconds of sound written."""
    items = book_text.pieces(text)
    total = len(items)
    if not total:
        raise ValueError("there is no text to convert")
    finished = threading.Event()

    def on_done(synth=None, **kw):
        if synth is target:
            finished.set()
    target = synth
    done_point.register(on_done)
    try:
        for i, (piece, para_end) in enumerate(items):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            finished.clear()
            before = writer.samples
            synth.speak([piece])
            last_change, last_samples = time.time(), writer.samples
            while not finished.wait(0.2):
                if cancel is not None and cancel.is_set():
                    synth.cancel()
                    raise Cancelled()
                if writer.samples != last_samples:
                    last_change, last_samples = time.time(), writer.samples
                elif time.time() - last_change > stall:
                    raise RuntimeError("the voice stopped answering during piece %d of %d" % (i + 1, total))
            if writer.samples > before:
                writer.silence(PARAGRAPH_PAUSE_MS if para_end else PIECE_PAUSE_MS)
            if progress:
                progress(i + 1, total)
    finally:
        done_point.unregister(on_done)
    return writer.samples / float(writer.rate or 1)
