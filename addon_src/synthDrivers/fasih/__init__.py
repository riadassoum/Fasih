# Fasih's NVDA synthesizer driver.
# It began as RHVoice's NVDA driver (third_party/rhvoice-nvda-driver, copyright notices below kept)
# with Fasih's changes applied by a patch script; since Fasih 2.0 this file is the source itself
# and is edited directly. Riad Assoum and contributors, GPL (as the original).
# Copyright (C) 2010, 2011, 2012, 2013, 2018, 2019  Olga Yakovleva <yakovleva.o.v@gmail.com>
# Copyright (C) 2019, 2023, 2025  Beka Gozalishvili <beqaprogger@gmail.com>
# Copyright (C) 2022 Alexander Linkov <kvark128@yandex.ru>

# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 2 of the License, or
# (at your option) any later version.

# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import sys
import os.path
import shutil
import json
import queue
from collections import OrderedDict, defaultdict
import threading
import ctypes
from ctypes import c_char_p, c_wchar_p, c_void_p, c_short, c_int, c_uint, c_double, POINTER, Structure, sizeof, string_at, CFUNCTYPE, byref, cast
import re
import copy

from io import StringIO

import config
import globalVars
import nvwave
from logHandler import log
import speechXml
from synthDriverHandler import (
    SynthDriver,
    synthDoneSpeaking,
    synthIndexReached,
    VoiceInfo
)
from speech.commands import (
    CharacterModeCommand,
    IndexCommand,
    LangChangeCommand,
    PitchCommand,
    RateCommand,
    VolumeCommand
)
import languageHandler
import array
import struct
import unicodedata
from autoSettingsUtils.driverSetting import BooleanDriverSetting, DriverSetting, NumericDriverSetting
from autoSettingsUtils.utils import StringParameterInfo
import addonHandler
try:
    addonHandler.initTranslation()
except Exception:
    pass
try:
    _
except NameError:
    def _(text):
        return text

import addonAPIVersion
api_version = addonAPIVersion.CURRENT
import buildVersion

module_dir = os.path.dirname(__file__)
config_path = os.path.join(globalVars.appArgs.configPath, "Fasih-config")

# 2.23: timings for finding where a delay comes from. With a file named "profile" in Fasih-config (made by hand; NVDA
# restarted), the driver and the engine append to Fasih-config/timing.log: when the text was ready, when each piece was
# chosen and joined, and when the first sound reached NVDA. Nothing is written without that file.
_PROFILE = None
try:
    if os.path.isfile(os.path.join(config_path, "profile")):
        _PROFILE = os.path.join(config_path, "timing.log")
        os.environ["FASIH_PROFILE_FILE"] = _PROFILE
except Exception:
    _PROFILE = None


_prof_t0 = [0.0]


def _prof(line):
    if _PROFILE:
        try:
            with open(_PROFILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

_MOVED_TO_PACKS = ("Jamal", "Nour", "Sami", "Faris", "Huda", "Karim", "Rima", "Lamees", "Zayd", "Reem")


def _voice_usable(name):
    """2.2: a spectrum voice (mel.bin) with no recordings of its own speaks only through Fasih's vocoder; without the
    vocoder it is not offered (it spoke silence)."""
    try:
        for _n, vd, _v2, _pack in _voice_dirs():
            info = os.path.join(vd, "voice.info")
            if not os.path.isfile(info):
                continue
            with open(info, encoding="utf-8") as f:
                if ("name=%s" % name) not in [l.strip() for l in f]:
                    continue
            if not os.path.isfile(os.path.join(vd, "mel.bin")) or any(os.path.isfile(os.path.join(vd, a)) for a in ("audio.opa", "audio.pcm")):
                return True
            addons = os.path.dirname(os.path.dirname(os.path.dirname(module_dir)))
            if any(os.path.isfile(os.path.join(d, "vocos_core.onnx")) for d in (os.path.join(addons, "fasihVocoder", "vocoder"), os.path.join(module_dir, "vocoder"))):
                return True
            log.warning("Fasih: %s needs Fasih's vocoder, which is not installed; the voice is not offered" % name)
            return False
    except Exception:
        pass
    return True


# 2.23: a saved voice that is briefly not installed (mid-update, a disabled pack) is remembered here, so the stand-in
# NVDA saves in its place does not replace it for good: it comes back at the next start when it is installed again
_WANTED = os.path.join(config_path, "wanted_voices.json")


def _wanted_get(kind):
    try:
        with open(_WANTED, encoding="utf-8") as f:
            return (json.load(f) or {}).get(kind)
    except (OSError, ValueError):
        return None


def _wanted_set(kind, voice):
    try:
        try:
            with open(_WANTED, encoding="utf-8") as f:
                d = json.load(f) or {}
        except (OSError, ValueError):
            d = {}
        if voice:
            d[kind] = voice
        else:
            d.pop(kind, None)
        if d:
            os.makedirs(config_path, exist_ok=True)
            with open(_WANTED + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(_WANTED + ".tmp", _WANTED)
        elif os.path.exists(_WANTED):
            os.remove(_WANTED)
    except OSError:
        pass


def _note_missing_voice(voice, fallback, kind):
    """missing_voice.txt: a saved voice that is not installed, the voice used instead and which setting it was; the
    Fasih menu reads it once at start and tells the user."""
    try:
        os.makedirs(config_path, exist_ok=True)
        with open(os.path.join(config_path, "missing_voice.txt"), "w", encoding="utf-8") as f:
            f.write("%s\n%s\n%s\n" % (voice, fallback or "", kind))
    except Exception:
        pass
def _clear_missing_note(*names):
    """2.23: a voice that could not start once and now works: the note that would tell of it at next start is removed."""
    path = os.path.join(config_path, "missing_voice.txt")
    try:
        with open(path, encoding="utf-8") as f:
            first = f.readline().strip()
        if first in names:
            os.remove(path)
    except OSError:
        pass


data_dir = os.path.join(module_dir, "data")
from . import arabic_pipeline
from .neural_items import split_by_pitch
try:
    # high-pass (after PlanetBlindTech's post-filter) + make-up gain + look-ahead limiter,
    # pure Python: louder output without clipping, and no numpy inside NVDA
    from . import loudness as _loud
    _post_filter = _loud.Output(6.0, keep=48)         # 3.1.2: 2 ms before the first sound (5 in Convert text to audio)
except Exception:
    _post_filter = None


data_addon_name_pattern = re.compile("^RHVoice-.*(voice|language).*")


class RHVoice_tts_engine_struct(Structure):
    pass


RHVoice_tts_engine = POINTER(RHVoice_tts_engine_struct)


class RHVoice_message_struct(Structure):
    pass
RHVoice_message = POINTER(RHVoice_message_struct)

class RHVoice_callback_types:
    set_sample_rate = CFUNCTYPE(c_int, c_int, c_void_p)
    play_speech = CFUNCTYPE(c_int, POINTER(c_short), c_uint, c_void_p)
    process_mark = CFUNCTYPE(c_int, c_char_p, c_void_p)
    word_starts = CFUNCTYPE(c_int, c_uint, c_uint, c_void_p)
    word_ends = CFUNCTYPE(c_int, c_uint, c_uint, c_void_p)
    sentence_starts = CFUNCTYPE(c_int, c_uint, c_uint, c_void_p)
    sentence_ends = CFUNCTYPE(c_int, c_uint, c_uint, c_void_p)
    play_audio = CFUNCTYPE(c_int, c_char_p, c_void_p)
    done = CFUNCTYPE(None, c_void_p)

class RHVoice_callbacks(Structure):
    _fields_ = [
        ("set_sample_rate", RHVoice_callback_types.set_sample_rate),
        ("play_speech", RHVoice_callback_types.play_speech),
        ("process_mark", RHVoice_callback_types.process_mark),
        ("word_starts", RHVoice_callback_types.word_starts),
        ("word_ends", RHVoice_callback_types.word_ends),
        ("sentence_starts", RHVoice_callback_types.sentence_starts),
        ("sentence_ends", RHVoice_callback_types.sentence_ends),
        ("play_audio", RHVoice_callback_types.play_audio),
        ("done", RHVoice_callback_types.done)
    ]

class RHVoice_init_params(Structure):
    _fields_ = [("data_path", c_char_p),
              ("config_path", c_char_p),
              ("resource_paths", POINTER(c_char_p)),
              ("callbacks", RHVoice_callbacks),
              ("options", c_uint)]

class RHVoice_message_type:
    text = 0
    ssml = 1
    characters = 2

class RHVoice_voice_gender:
    unknown = 0
    male = 1
    female = 2

class RHVoice_voice_info(Structure):
    _fields_ = [("language", c_char_p),
              ("name", c_char_p),
              ("gender", c_int),
              ("country", c_char_p)]

class RHVoice_punctuation_mode:
    default = 0
    none = 1
    all = 2
    some = 3

class RHVoice_capitals_mode:
    default = 0
    off = 1
    word = 2
    pitch = 3
    sound = 4

class RHVoice_synth_flag:
    dont_clip_rate = 1

class RHVoice_synth_params(Structure):
    _fields_ = [("voice_profile", c_char_p),
              ("absolute_rate", c_double),
              ("absolute_pitch", c_double),
              ("absolute_volume", c_double),
              ("relative_rate", c_double),
              ("relative_pitch", c_double),
              ("relative_volume", c_double),
              ("punctuation_mode", c_int),
              ("punctuation_list", c_char_p),
              ("capitals_mode", c_int),
              ("flags", c_int)]

IMAGE_FILE_MACHINE_ARM64 = 0xAA64

def runningOnArm64():
    """Whether the host machine is ARM64, no matter what the current process is."""
    try:
        processMachine = ctypes.c_ushort()
        nativeMachine = ctypes.c_ushort()
        if not ctypes.windll.kernel32.IsWow64Process2(ctypes.windll.kernel32.GetCurrentProcess(), byref(processMachine), byref(nativeMachine)):
            return False
        return nativeMachine.value == IMAGE_FILE_MACHINE_ARM64
    except Exception:
        # IsWow64Process2 requires Windows 10 1709 or later.
        return False

def getLibraryPaths():
    """The libraries we can use, the most preferable one first."""
    if sys.maxsize > 2**32:
        # An ARM64EC library uses the x64 ABI, so a 64 bit process can load it,
        # but unlike the x64 one it is not emulated.
        archs = ["arm64ec", "x64"] if runningOnArm64() else ["x64"]
    else:
        archs = ["x86"]
    paths = [os.path.join(module_dir, "lib", arch, "RHVoice.dll") for arch in archs]
    return [path for path in paths if os.path.isfile(path)]

def load_tts_library():
    lib = None
    for path in getLibraryPaths():
        try:
            lib = ctypes.CDLL(path)
            break
        except OSError:
            log.warning("Unable to load {}, trying the next library".format(path), exc_info=True)
    if lib is None:
        raise RuntimeError("No usable RHVoice library")
    lib.RHVoice_get_version.restype = c_char_p
    lib.RHVoice_new_tts_engine.argtypes = (POINTER(RHVoice_init_params),)
    lib.RHVoice_new_tts_engine.restype = RHVoice_tts_engine
    lib.RHVoice_delete_tts_engine.argtypes = (RHVoice_tts_engine,)
    lib.RHVoice_delete_tts_engine.restype = None
    try:
        lib.RHVoice_release_voice.argtypes = (RHVoice_tts_engine, c_char_p)       # 3.1.1: Fasih's own engine only
        lib.RHVoice_release_voice.restype = c_int
    except AttributeError:
        pass
    lib.RHVoice_get_number_of_voices.argtypes = (RHVoice_tts_engine,)
    lib.RHVoice_get_number_of_voices.restype = c_uint
    lib.RHVoice_get_voices.argtypes = (RHVoice_tts_engine,)
    lib.RHVoice_get_voices.restype = POINTER(RHVoice_voice_info)
    lib.RHVoice_get_number_of_voice_profiles.argtypes = (RHVoice_tts_engine,)
    lib.RHVoice_get_number_of_voice_profiles.restype = c_uint
    lib.RHVoice_get_voice_profiles.argtypes = (RHVoice_tts_engine,)
    lib.RHVoice_get_voice_profiles.restype = POINTER(c_char_p)
    lib.RHVoice_are_languages_compatible.argtypes = (RHVoice_tts_engine, c_char_p, c_char_p)
    lib.RHVoice_are_languages_compatible.restype = c_int
    lib.RHVoice_new_message.argtypes = (RHVoice_tts_engine, c_char_p, c_uint, c_int, POINTER(RHVoice_synth_params), c_void_p)
    lib.RHVoice_new_message.restype = RHVoice_message
    lib.RHVoice_delete_message.argtypes = (RHVoice_message,)
    lib.RHVoice_delete_message.restype = None
    lib.RHVoice_speak.argtypes = (RHVoice_message,)
    lib.RHVoice_speak.restype = c_int
    return lib


class _QuickTurns:
    """3.1.2: Python runs one thread at a time, and a thread that needs a turn waits 5 ms before it asks the running one
    for it (on Windows often a whole clock tick, up to 16 ms). Between a key and the first sound Fasih's threads need
    several turns, while NVDA's main thread is still busy with that same key, so most of the delay was this waiting: 36 ms
    to the first English sound instead of 11. From speak() to the first sound they ask after half a millisecond (under
    1 ms, Windows' clock plays no part); then Python's own setting is put back. begin() gives a ticket, and only the
    latest one ends it: a message that is just finishing must not end it for the key pressed meanwhile."""
    ASK = 0.0005

    def __init__(self):
        self.lock = threading.Lock()
        self.before = None
        self.ticket = 0

    def begin(self):
        with self.lock:
            self.ticket += 1
            now = sys.getswitchinterval()
            if self.before is None and now > self.ASK * 1.5:
                self.before = now
                sys.setswitchinterval(self.ASK)
            return self.ticket

    def end(self, ticket=None):
        """ticket None: whoever began it (speech was stopped)"""
        if self.before is None:
            return
        with self.lock:
            if self.before is not None and ticket in (None, self.ticket):
                if sys.getswitchinterval() < self.ASK * 1.5:       # not when someone else has changed it since
                    sys.setswitchinterval(self.before)
                self.before = None


_quick_turns = _QuickTurns()


class AudioPlayer:
    def __init__(self, synth, cancel_flag):
        self.__synth = synth
        self.__cancel_flag = cancel_flag
        self.__sample_rate = 0
        self.__players = {}
        self.__lead = True
        self.__held = []
        self.__prev_data = None
        self.__first = True
        self.__pending = []           # index marks waiting for the next sound to be fed with
        self.__lock = threading.Lock()
        self.__closed = False
        # 2.2: sound goes to NVDA's player from a thread of its own, through a queue that may run up to AHEAD_MS ahead of
        # what is heard. NVDA's player takes only a fraction of a second before feeding waits, so the engine could never
        # get further ahead than that: a premium voice, which chooses its units a stretch at a time, then had nothing
        # left to play when a stretch took longer to choose (on a slower computer, a stop inside or between sentences)
        self.__q = []
        self.__q_bytes = 0
        self.__q_cond = threading.Condition()
        self.__q_gen = 0
        self.__q_busy = False
        self.__feeder = None

    AHEAD_MS = 3000
    turn = 0             # 3.1.2: the quick-turns ticket of the message whose sound comes now
    raw = False          # 2.2: a neural voice's sound is already levelled and limited in neural_host: no output filter

    def _pf(self):
        # 2.2: the converter's driver instance has an output filter of its own, so its state never mixes with NVDA's speech
        if self.raw:
            return None
        return getattr(self.__synth, "__dict__", {}).get("_post_filter", _post_filter)

    def do_get_player(self):
        if self.__closed:
            return None
        if self.__sample_rate == 0:
            return None
        player = self.__players.get(self.__sample_rate, None)
        sink = getattr(self.__synth, "_audio_sink", None)
        if player is None and sink is not None:
            # 2.2: Convert text to audio: an instance of the driver of its own whose sound goes to a file, not the speakers
            player = sink(self.__sample_rate)
            player._fasih_direct = True       # a file: written at once, no queue
            self.__players[self.__sample_rate] = player
        if player is None:
            player = nvwave.WavePlayer(channels=1, samplesPerSec=self.__sample_rate, bitsPerSample=16, outputDevice=self.__synth.outputDeviceSection["outputDevice"])
            self.__players[self.__sample_rate] = player
        return player

    def get_player(self):
        with self.__lock:
            return self.do_get_player()

    def close(self):
        with self.__lock:
            self.__closed = True
            players = list(self.__players.values())
        self._drop_queue()
        for p in players:
            p.close()

    def set_sample_rate(self, sr):
        with self.__lock:
            if self.__closed:
                return
            if self.__sample_rate == 0:
                self.__sample_rate = sr
                return
            if self.__sample_rate == sr:
                return
            old_player = self.__players.get(self.__sample_rate, None)
        if old_player is not None:
            if self._drain():
                old_player.idle()
        with self.__lock:
            self.__sample_rate = sr

    def do_play(self, data, index=None):
        player = self.get_player()
        if player is not None and not self.__cancel_flag.is_set():
            if self._pf() is not None and data:
                try:
                    data = self._pf().process(data)
                except Exception:
                    pass
            if index is not None:
                self.__pending.append(index)
            if not data:
                # 2.1: nothing to play yet (the output filter is still holding it back): the mark waits for the next
                # sound. It used to be sent with 1 ms of silence, which, in the middle of a word during say all,
                # cut the wave to zero and back: a click.
                return
            self._feed(player, data)
            if self.__cancel_flag.is_set():
                self._drop_queue()
                player.stop()

    def skip_message(self, text, final):
        """The engine refused a message: its index marks and, at the end, done are still reported,
        so say all moves on instead of waiting forever."""
        import re as _re
        self.__pending = []
        for m in _re.findall(rb'<mark name="(\d+)"', text):
            synthIndexReached.notify(synth=self.__synth, index=int(m))
        if final:
            synthDoneSpeaking.notify(synth=self.__synth)

    def _feed(self, player, data):
        marks, self.__pending = self.__pending, []
        done = None
        if marks:
            def done(marks=marks):
                for m in marks:
                    synthIndexReached.notify(synth=self.__synth, index=m)
        if getattr(player, "_fasih_direct", False):
            if done is None:
                player.feed(data)
            else:
                player.feed(data, onDone=done)
            return
        limit = self.__sample_rate * 2 * self.AHEAD_MS // 1000
        with self.__q_cond:
            gen = self.__q_gen
            while self.__q_bytes > limit and gen == self.__q_gen and not self.__closed and not self.__cancel_flag.is_set():
                self.__q_cond.wait(0.05)
            if gen != self.__q_gen or self.__closed or self.__cancel_flag.is_set():
                return
            self.__q.append((gen, player, data, done))
            self.__q_bytes += len(data)
            if self.__feeder is None or not self.__feeder.is_alive():
                self.__feeder = threading.Thread(target=self._feed_loop, name="FasihAudioFeed", daemon=True)
                self.__feeder.start()
            self.__q_cond.notify_all()

    def _feed_loop(self):
        while True:
            with self.__q_cond:
                while not self.__q and not self.__closed:
                    self.__q_cond.wait()
                if self.__closed:
                    return
                gen, player, data, done = self.__q.pop(0)
                self.__q_bytes -= len(data)
                live = gen == self.__q_gen and not self.__cancel_flag.is_set()
                self.__q_busy = live
                self.__q_cond.notify_all()
            if not live:
                continue
            if globals().get("_PROFILE"):
                # 3.0: what is truly heard: with the timing log on, a stretch where NVDA's player had nothing left to play
                # while speech went on (a stop the listener hears, inside a message or between two of its parts)
                now = time.time()
                end = getattr(self, "_heard_end", 0.0)
                if end and 0.03 < now - end < 3.0:
                    _prof("player: the sound ran out for %.0f ms, %.1f s into what was being said"
                          % (1000 * (now - end), end - getattr(self, "_heard_t0", end)))
                if not end or now - end >= 3.0:
                    self._heard_t0 = now
                self._heard_end = max(end, now) + len(data) / 2.0 / (self.__sample_rate or 24000)
            try:
                if done is None:
                    player.feed(data)
                else:
                    player.feed(data, onDone=done)
            except Exception:
                log.debugWarning("Error feeding audio to nvWave", exc_info=True)
            finally:
                _quick_turns.end(self.turn)    # 3.1.2: the first sound is with NVDA's player
                with self.__q_cond:
                    self.__q_busy = False
                    self.__q_cond.notify_all()

    def _drop_queue(self):
        self._heard_end = 0.0           # speech was stopped: what follows is not a stop inside it
        with self.__q_cond:
            self.__q_gen += 1
            self.__q = []
            self.__q_bytes = 0
            self.__q_cond.notify_all()

    def _drain(self):
        """Waits until everything queued has been given to NVDA's player: True, or False when speech was stopped.
        3.1.2: after a stop nothing may wait in the player. Its one wake signal frees one waiting thread, and the thread
        that feeds it can still be inside: whoever waited beside it slept on until the stopped sound would have ended
        (0.2 to 0.35 s), and the next key's text with it."""
        with self.__q_cond:
            while (self.__q or self.__q_busy) and not self.__closed and not self.__cancel_flag.is_set():
                self.__q_cond.wait(0.05)
            return not self.__closed and not self.__cancel_flag.is_set()

    final = True
    _TH = 50            # 16-bit amplitude under which a sample counts as silence

    def _gate(self, data):
        a = array.array("h")
        a.frombytes(data[:len(data) & ~1])
        if not a:
            return b""
        quiet = max(a) < self._TH and min(a) > -self._TH
        if self.__lead:
            if quiet:
                return b""
            th = self._TH
            i = next(k for k, v in enumerate(a) if v >= th or v <= -th)
            i = max(0, i - self.__sample_rate // 125)          # keep 8 ms before the first sound
            self.__lead = False
            return a[i:].tobytes()
        if quiet:
            self.__held.append(data)
            return b""
        if self.__held:
            data = b"".join(self.__held) + data
            self.__held = []
        return data

    def _tail(self):
        # what is kept of the silence that ended the message
        held, self.__held = b"".join(self.__held), []
        keep = (self.__sample_rate * (60 if self.final else 15) // 1000) * 2
        return held[:keep]

    mute = False

    def play(self, data):
        if self.mute:
            return
        try:
            data = self._gate(data)
        except Exception:
            pass
        if not data:
            return
        if self.__first and globals().get("_PROFILE"):
            _prof("first sound to NVDA's player at +%.0f ms" % (1000 * (time.time() - _prof_t0[0])))
        if self.__first:
            # 2.2: the first sound of a message is played at once. It used to wait for the engine's second block, and a
            # premium voice makes that block only once it has chosen the units of the next stretch of the sentence:
            # on a long sentence, a slower computer heard the voice start late (and stop after the sentence before)
            self.__first = False
            self.do_play(data)
            return
        if not self._direct():
            # 2.22: sound for the speakers is played as soon as it comes. The block before was kept back until the next one
            # came, so that an index mark could go with it; a premium voice makes its next block only once it has chosen the
            # next stretch of the sentence, so the voice said the first syllables, stopped while a whole block it already
            # had waited, and went on. A mark now goes with the last block that is still waiting to be given to NVDA.
            if self.__prev_data is not None:
                data, self.__prev_data = self.__prev_data + data, None
            self.do_play(data)
            return
        if self.__prev_data is None:
            self.__prev_data = data
            return
        self.do_play(self.__prev_data)
        self.__prev_data = data

    def _flush_output(self):
        player = self.get_player()
        if self._pf() is None:
            if player is not None and self.__pending and not self.__cancel_flag.is_set():
                self._feed(player, bytes(48))
            return
        if player is None or self.__cancel_flag.is_set():
            return
        try:
            rest = self._pf().flush()
        except Exception:
            rest = b""
        if not rest and self.__pending:
            rest = bytes(48)                  # the end of the utterance: silence here is harmless
        if rest:
            self._feed(player, rest)

    def stop(self):
        self.__pending = []
        self._drop_queue()
        player = self.get_player()
        if player is not None:
            player.stop()

    def pause(self, switch):
        # 2.23: every player pauses (a sentence can play at another sample rate than the current one)
        with self.__lock:
            players = list(self.__players.values())
        for player in players:
            try:
                player.pause(switch)
            except Exception:
                log.error("Fasih: pause", exc_info=True)

    def idle(self):
        if not self._drain():
            return
        player = self.get_player()
        if player is not None:
            player.idle()

    def on_new_message(self, gain=1.0):
        # 3.2: gain: what brings one of RHVoice's own voices to the loudness of Fasih's (1.0 for every other voice)
        self.__pending = []
        self.__lead = True
        self.__held = []
        self.__prev_data = None
        self.__first = True
        if self._pf() is not None:
            self._pf().set_gain(gain)
            self._pf().reset()

    def on_done(self):
        tail = self._tail()
        if self.__prev_data is not None:
            self.do_play(self.__prev_data + tail)
        elif tail:
            self.do_play(tail)          # 2.22: nothing is kept back for the speakers, so the kept silence goes alone
        self._flush_output()
        self.__prev_data = None

    def on_index(self, index):
        data = self.__prev_data
        self.__prev_data = None
        if data is None:
            data = b""
        if self.__held and not self.__lead:      # keep pauses in step with the index marks
            data += b"".join(self.__held)
            self.__held = []
        if not data and self._mark_queued(index):
            return
        self.do_play(data, index)

    def _direct(self):
        player = self.get_player()
        return player is None or getattr(player, "_fasih_direct", False)

    def _mark_queued(self, index):
        """2.22: an index mark goes with the last block of sound still waiting in the queue (the sound up to the mark),
        so it is reported when that block has been played. False when nothing is waiting: the mark then goes with the
        next sound, as before."""
        if self.__pending or self._direct() or self.__cancel_flag.is_set():
            return False
        with self.__q_cond:
            if not self.__q or self.__q[-1][0] != self.__q_gen:
                return False
            gen, player, data, done = self.__q[-1]

            def both(done=done, index=index):
                if done is not None:
                    done()
                synthIndexReached.notify(synth=self.__synth, index=index)
            self.__q[-1] = (gen, player, data, both)
        return True


class SampleRateCallback:
    def __init__(self, lib, player):
        self.__lib = lib
        self.__player = player

    def __call__(self, sample_rate, user_data):
        try:
            self.__player.set_sample_rate(sample_rate)
            return 1
        except Exception:
            log.error("RHVoice sample rate callback", exc_info=True)
            return 0


class SpeechCallback:
    def __init__(self, lib, player, cancel_flag):
        self.__lib = lib
        self.__player = player
        self.__cancel_flag = cancel_flag

    def __call__(self, samples, count, user_data):
        try:
            if self.__cancel_flag.is_set():
                return 0
            try:
                self.__player.play(string_at(samples, count*sizeof(c_short)))
            except Exception:
                log.debugWarning("Error feeding audio to nvWave", exc_info=True)
            return 1
        except Exception:
            log.error("RHVoice speech callback", exc_info=True)
            return 0


class MarkCallback:
    def __init__(self, lib, player):
        self.__lib = lib
        self.__player = player
        self.__lock = threading.Lock()
        self.__index = None

    @property
    def index(self):
        with self.__lock:
            return self.__index

    @index.setter
    def index(self, value):
        with self.__lock:
            self.__index = value

    def __call__(self, name, user_data):
        try:
            index = int(name)
            self.index = index           # 2.23: lastIndex says the last mark reached (it was always None)
            self.__player.on_index(index)
            return 1
        except Exception:
            log.error("RHVoice mark callback", exc_info=True)
            return 0


class DoneCallback:
    def __init__(self, synth, lib, player, cancel_flag):
        self.__synth = synth
        self.__lib = lib
        self.__player = player
        self.__cancel_flag = cancel_flag

    def __call__(self, user_data):
        try:
            if self.__cancel_flag.is_set():
                return
            self.__player.on_done()
            if not self.__player.final:
                return
            self.__player.idle()
            if self.__cancel_flag.is_set():
                return
            synthDoneSpeaking.notify(synth=self.__synth)
        except Exception:
            log.error("RHVoice done callback", exc_info=True)


# 2.1: what the speech thread is doing, so a stop that is not honoured can be reported
# ([phase, voice, text, since]); read by SynthDriver.cancel's check
_busy = [None, None, 0, 0.0]          # 2.22: the length of the text, not the text


def _report_if_stuck(token):
    """A second after a stop: if the same piece of speech is still running, say what it is in the log (2.2: its length,
    never the text being read)."""
    if _busy[0] is not None and _busy[3] == token:
        log.warning("Fasih: a stop was not honoured after 1 s: %s, voice %s, %.1f s in, %d bytes of text" % (
            _busy[0], _busy[1], time.time() - token, _busy[2]))


_KEEP_IN_FALLBACK = re.compile("[^\\w\\s.,!?\u060c\u061f\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")


def _fallback_ssml(ssml):
    """2.2: what is tried once when the engine refuses a message: the same SSML with every character other than letters,
    digits, harakat, spaces and plain sentence punctuation left out of the text (the marks and settings stay)."""
    return re.sub(r">([^<]*)<", lambda m: ">" + _KEEP_IN_FALLBACK.sub(" ", m.group(1)) + "<", ssml)


# 3.2: RHVoice's own voices (Download voices > English, Russian and so on) are about 4 dB louder than Fasih's, each by its
# own amount, so switching from Samar to Jenny jumped in volume. Each is brought to the level of Fasih's voices.
_rhvoice_gains = {}          # the installed ones: name -> gain, filled when the engine starts


def _find_rhvoice_gains(paths):
    """paths: (add-on name, folder) pairs of the voices installed outside Fasih's own data folder."""
    found, own = {}, set()
    try:
        with open(os.path.join(module_dir, "rhvoice_loudness.json"), encoding="utf-8") as f:
            table = json.load(f)
        for name, p in paths:
            voice = _info_value(os.path.join(p, "voice.info"), "name")
            if not voice:
                continue
            if _is_fasih_voice(name):
                own.add(voice)
            else:
                found[voice] = 10.0 ** (table["voices"].get(voice, table["default"]) / 20.0)
        own.update(os.listdir(os.path.join(data_dir, "voices")))
    except Exception:
        log.error("Fasih: cannot match the loudness of RHVoice's voices", exc_info=True)
    _rhvoice_gains.clear()
    _rhvoice_gains.update((v, g) for v, g in found.items() if v not in own)


def _voice_gain(profile):
    return _rhvoice_gains.get(profile.split("+")[0], 1.0) if _rhvoice_gains else 1.0


def _refusal_cue():
    try:
        import tones
        tones.beep(330, 40)          # a short low tone: something was not read (no text goes to the log)
    except Exception:
        pass


# English letter names, as words the bilingual voices' English dictionary knows
_EN_LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz", ("ay", "bee", "see", "dee", "ee", "ef", "gee", "aitch", "eye", "jay",
    "kay", "el", "em", "en", "oh", "pee", "cue", "ar", "ess", "tee", "you", "vee", "double you", "ex", "why", "zee")))
# 3.1: the letters in the other languages Phonon's own model speaks (French has its list in fr_prep); a voice of any other
# language is given the letter itself
_LETTERS_IN = {lang: dict(zip("abcdefghijklmnopqrstuvwxyz", names.split(","))) for lang, names in {
    "de": "a,be,ce,de,e,eff,ge,ha,i,jott,ka,ell,emm,enn,o,pe,ku,err,ess,te,u,vau,we,ix,ypsilon,zett",
    "es": "a,be,ce,de,e,efe,ge,hache,i,jota,ka,ele,eme,ene,o,pe,cu,erre,ese,te,u,uve,uve doble,equis,i griega,zeta",
    "pt": "á,bê,cê,dê,é,efe,gê,agá,i,jota,cá,ele,eme,ene,ó,pê,quê,erre,esse,tê,u,vê,dáblio,xis,ípsilon,zê",
    "it": "a,bi,ci,di,e,effe,gi,acca,i,i lunga,cappa,elle,emme,enne,o,pi,cu,erre,esse,ti,u,vu,doppia vu,ics,ipsilon,zeta",
}.items()}


def _letter_in(c, lang):
    """A Latin letter's name in a voice's language: a French or German voice was given the English name ("ee" for e)"""
    lang = lang.lower()[:2]
    if lang == "fr":
        from . import fr_prep
        return fr_prep.letter_name(c) or c
    return (_EN_LETTERS if lang == "en" else _LETTERS_IN.get(lang, {})).get(c.lower(), c)


class SpeakText:
    def __init__(self, lib, tts_engine, text, cancel_flag, player):
        self.__lib = lib
        self.__tts_engine = tts_engine
        self.__text = text.encode("utf-8", errors="ignore")
        self.__cancel_flag = cancel_flag
        self.__player = player
        self.__synth_params = RHVoice_synth_params(
            voice_profile=None,
            absolute_rate=0,
            relative_rate=1,
            absolute_pitch=0,
            relative_pitch=1,
            absolute_volume=0,
            relative_volume=1,
            punctuation_mode=RHVoice_punctuation_mode.default,
            punctuation_list=None,
            capitals_mode=RHVoice_capitals_mode.default,
            flags=0
        )

    def set_rate(self, rate):
        self.__synth_params.absolute_rate = rate/50.0-1

    def set_pitch(self, pitch):
        self.__synth_params.absolute_pitch = pitch/50.0-1

    def set_volume(self, volume):
        self.__synth_params.absolute_volume = volume/50.0-1

    def set_voice_profile(self, name):
        self.__synth_params.voice_profile = name.encode("utf-8")

    def configure_rate_boost(self, flag):
        if not flag:
            return
        self.__synth_params.relative_rate = 2.5
        self.__synth_params.flags |= RHVoice_synth_flag.dont_clip_rate

    def scale_rate(self, times):
        """3.1: faster or slower than the ends of the speed setting (a secondary voice's own speed)"""
        self.__synth_params.relative_rate *= times
        self.__synth_params.flags |= RHVoice_synth_flag.dont_clip_rate

    def _new_message(self, text):
        return self.__lib.RHVoice_new_message(self.__tts_engine, text, len(text), RHVoice_message_type.ssml,
                                              byref(self.__synth_params), None)

    def __call__(self):
        if self.__cancel_flag.is_set():
            return
        final = getattr(self, "final", True)
        if _PROFILE:
            _prof("message of %d bytes to the engine at +%.0f ms" % (len(self.__text or b""), 1000 * (time.time() - _prof_t0[0])))
        msg = self._new_message(self.__text)
        if not msg:
            # 2.2: one retry with only letters, digits and plain punctuation; then a short tone, the marks and (at the end)
            # done, so say all goes on, and the log says how long the refused text was, not what it said
            retry = _fallback_ssml(self.__text.decode("utf-8", "replace")).encode("utf-8")
            if retry != self.__text:
                msg = self._new_message(retry)
            if not msg:
                log.error("Fasih: the engine refused a message of %d bytes" % len(self.__text))
                _refusal_cue()
                self.__player.skip_message(self.__text, final)
                return
            log.warning("Fasih: the engine refused a message; read without its symbols")
        self.__player.final = final
        self.__player.raw = False
        vp = self.__synth_params.voice_profile
        self.__player.on_new_message(_voice_gain(vp.decode("utf-8", "replace") if vp else ""))
        _busy[:] = ["engine", vp.decode("utf-8", "replace") if vp else None, len(self.__text or b""), _busy[3] or time.time()]
        try:
            ok = self.__lib.RHVoice_speak(msg)
            if not ok and not self.__cancel_flag.is_set():
                log.error("Fasih: the engine could not speak a message of %d bytes" % len(self.__text))
            if final:
                _busy[0] = "playing out"
                self.__player.idle()
        finally:
            _busy[0] = None
            _busy[3] = 0.0
            self.__lib.RHVoice_delete_message(msg)      # 2.2: also when speaking raised



# NVDA sets the program's number format to the interface language, so under French (and other
# languages that write 0,5) the C library reads the engine's settings such as 0.42 as 0: the voices
# then sound high and fast ("chipmunk"). The engine's own threads get the standard number format,
# per thread, so NVDA's own formatting is left as it is.
_LC_NUMERIC = 4
_ENABLE_PER_THREAD_LOCALE = 1


def _ucrt():
    try:
        u = ctypes.cdll.ucrtbase
        u.setlocale.restype = ctypes.c_char_p
        u.setlocale.argtypes = (ctypes.c_int, ctypes.c_char_p)
        return u
    except Exception:
        return None


def _use_c_numbers_in_this_thread():
    """For a thread that only runs the engine: standard number format for the rest of its life."""
    u = _ucrt()
    if u:
        try:
            u._configthreadlocale(_ENABLE_PER_THREAD_LOCALE)
            u.setlocale(_LC_NUMERIC, b"C")
        except Exception:
            log.debugWarning("Fasih: could not set the engine thread's number format", exc_info=True)


class _CNumbers:
    """Standard number format in the current thread for the duration of a block, then restored."""

    def __enter__(self):
        self.u = _ucrt(); self.mode = None; self.old = None
        if self.u:
            try:
                self.mode = self.u._configthreadlocale(_ENABLE_PER_THREAD_LOCALE)
                self.old = self.u.setlocale(_LC_NUMERIC, None)
                self.u.setlocale(_LC_NUMERIC, b"C")
            except Exception:
                pass
        return self

    def __exit__(self, *a):
        if self.u and self.mode is not None:
            try:
                if self.old:
                    self.u.setlocale(_LC_NUMERIC, self.old)
                self.u._configthreadlocale(self.mode)
            except Exception:
                pass
        return False


class TTSThread(threading.Thread):
    def __init__(self, tts_queue):
        self.__queue = tts_queue
        threading.Thread.__init__(self)
        self.daemon = True

    def run(self):
        try:
            from .arabic import win_speed
            win_speed.this_thread()             # 3.1.1: never at power-saving speed, whatever window is in front
        except Exception:
            pass
        _use_c_numbers_in_this_thread()
        while True:
            try:
                task = self.__queue.get()
                if task is None:
                    break
                else:
                    task()
            except Exception:
                log.error("RHVoice: error while executing a tts task", exc_info=True)


class SsmlConverter(speechXml.SsmlConverter):
    """ This class removes xml:lang attribute from ssml string to make profiles work correctly."""

    def __init__(self, synth, defaultLanguage):
        self.synth = synth
        super().__init__(defaultLanguage)

    def generateBalancerCommands(self, speechSequence):
        attrs = OrderedDict((("version", "1.0"), ("xmlns", "http://www.w3.org/2001/10/synthesis")))
        yield speechXml.EncloseAllCommand("speak", attrs)
        for command in super(speechXml.SsmlConverter, self).generateBalancerCommands(speechSequence):
            yield command

    def convertLangChangeCommand(self, command):
        lang=None
        if command is None:
            return
        if not command.lang:
            return
        lang="_".join(command.lang.split("_")[:2])
        if lang not in self.synth._SynthDriver__languages:
            return
        if self.synth._SynthDriver__languages_match(lang,self.synth._SynthDriver__voice_languages[self.synth._SynthDriver__profile.split("+")[0]]):
            return speechXml.DelAttrCommand("voice", "xml:lang")
        lang = speechXml.toXmlLang(lang)
        return speechXml.SetAttrCommand("voice", "xml:lang", lang)


_AR_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))


def _is_ar(ch):
    o = ord(ch)
    return any(a <= o <= b for a, b in _AR_RANGES)


def _attach_lone_numbers(seq, arabic_first=False):
    """2.2 (issue #3, a2hsh): NVDA sends a list item's number as its own piece ('1. ', then 'Open file.'); a piece with
    no letters went to the Arabic voice, so English list items were read «واحد. Open file». A piece that is only a
    number is joined to the piece right after it when that one starts with Latin text. Left alone in character mode,
    when a command sits between them, when the next piece is Arabic, and when Arabic is chosen first for mixed text."""
    if arabic_first:
        return seq
    out, char_mode = [], False
    seq = list(seq)
    for k, item in enumerate(seq):
        nxt = seq[k + 1] if k + 1 < len(seq) else None
        if isinstance(item, CharacterModeCommand):
            char_mode = item.state
        elif isinstance(item, str) and not char_mode and out and isinstance(out[-1], str) \
                and _is_lone_number(out[-1]) and _starts_latin(item):
            prev = out.pop()
            item = prev + ("" if prev[-1:].isspace() or item[:1].isspace() else " ") + item
        elif isinstance(item, str) and not char_mode and out and isinstance(out[-1], str) \
                and _is_lone_number(item) and _ends_latin(out[-1]) and not (isinstance(nxt, str) and _starts_latin(nxt)):
            # 2.22: a number sent on its own after English text ('Page ', then '5') stays with that text; it was
            # read alone, in Arabic, in the middle of an English phrase (English text after it takes it first)
            prev = out.pop()
            item = prev + ("" if prev[-1:].isspace() or item[:1].isspace() else " ") + item
        out.append(item)
    return out


def _ends_latin(text):
    last = next((c for c in reversed(text) if c.isalpha()), None)
    return last is not None and not _is_ar(last)


def _is_lone_number(text):
    return any(c.isdigit() for c in text) and not any(c.isalpha() for c in text)


def _starts_latin(text):
    first = next((c for c in text if c.isalpha()), None)
    return first is not None and not _is_ar(first)


_SENT_END = re.compile("[.!?\u061f\u06d4]+[\"'\u00bb\u201d)\\]]*(?:\\s+|$)|\n\\s*")
_SOFT_CUT = re.compile("[,;:\u060c\u061b]\\s+|\\s+")
# 2.23: a dot right after a digit is not a place to cut: it is often an ordinal's (21. yüzyıl, 3. Oktober) or a
# number's, and each piece is prepared on its own, so the ordinal lost its ending and the sentence was broken in two
# 3.0: only when what follows is a small letter or a month (21. yüzyıl, 3. Oktober); a sentence that ends with a number
# (عام 1990. ثم عاد، item 4. Then) ends there again, in every language, as it did before 2.23
_ORD_NEXT = ("[a-z\u00df-\u00f6\u00f8-\u00ff\u0131\u011f\u015f]|(?:Januar|Februar|M\u00e4rz|April|Mai|Juni|Juli|August|"
             "September|Oktober|November|Dezember|Ocak|\u015eubat|Mart|Nisan|May\u0131s|Haziran|Temmuz|A\u011fustos|"
             "Eyl\u00fcl|Ekim|Kas\u0131m|Aral\u0131k)\\b")
_SENT_END_RUN = re.compile("(?:(?<![0-9])\\.|(?<=[0-9])\\.(?!\\s*(?:" + _ORD_NEXT + "))|[!?\u061f\u06d4])"
                           "(?:\\s*[.!?\u061f\u06d4])*[\"'\u00bb\u201d)\\]]*(?:\\s+|$)|\n\\s*")


def _sentence_groups(text, size=200, most=400):
    """Cut a long text into pieces of about `size` characters: after a sentence end or a
    line break when there is one, else at a comma or a space before `most` characters,
    else (one huge word) at `most`. Nothing is lost: joined back, the pieces are the text."""
    out, start, n = [], 0, len(text)
    while n - start > most:
        cut = None
        for m in _SENT_END.finditer(text, start + 1, start + most):
            if m.end() - start >= size:
                cut = m.end()
                break
        if cut is None:
            soft = [m.end() for m in _SOFT_CUT.finditer(text, start + 1, start + most) if m.end() - start >= size // 2]
            cut = soft[-1] if soft else start + most
        out.append(text[start:cut])
        start = cut
    out.append(text[start:])
    return [p for p in out if p]


def _sentences(text, shortest=25, limit=None):
    """1.3: one sentence per piece, so every sentence is its own utterance. The voices were
    trained one sentence per recording; deep into a long utterance some (Nabil) lose their
    pitch and voicing. A piece shorter than `shortest` characters joins the next one, and a
    sentence longer than the user's limit (Speech settings, 400 characters at first; 0: none) is cut further, at a
    sentence end, a comma or a space. Joined back, the pieces are the text."""
    if limit is None:
        try:
            limit = int(arabic_pipeline.options.get("piece_limit", 400))
        except (NameError, ValueError, TypeError):
            limit = 400
    out, start = [], 0
    for m in _SENT_END_RUN.finditer(text):
        if m.end() - start >= shortest:
            out.append(text[start:m.end()])
            start = m.end()
    if start < len(text):
        if out and len(text) - start < shortest:
            out[-1] += text[start:]
        else:
            out.append(text[start:])
    res = []
    for piece in out:
        res.extend(_sentence_groups(piece, size=max(50, limit // 2), most=limit) if limit and len(piece) > limit else [piece])
    return [x for x in res if x]


# 2.0.1: the engine drops a whole sentence, and often what follows it, when the sentence starts with
# a punctuation run standing on its own (": كان", "... السلام", or "». يا" after NVDA cut the text at
# a sentence end). Such a run is removed at the start of a message and attached to the word before
# it elsewhere, so its pause is kept and every word is spoken.
_LONE_PUNCT = "[.!?:;\u2026\u061f\u061b\u06d4,\u060c\"'\u00ab\u00bb\u201c\u201d\u2018\u2019()\\[\\]{}\\-\u2013\u2014*/\\\\|~]"
_LEAD_PUNCT = re.compile(r"^(\s*%s+)+(?=\s|$)" % _LONE_PUNCT)
_ALONE_PUNCT = re.compile(r"(?<=\S)\s+(%s+)(?=\s|$)" % _LONE_PUNCT)


def _engine_tidy(text):
    if not text:
        return text
    # 2.22: a message that is only punctuation is kept as it is; it was emptied, so nothing at all reached the engine
    m = _LEAD_PUNCT.match(text)
    if m and text[m.end():].strip():
        text = text[m.end():]
    while True:
        new = _ALONE_PUNCT.sub(r"\1", text)
        if new == text:
            return text
        text = new


def _fr(text):
    try:
        from . import fr_prep
        return fr_prep.prepare(text)
    except Exception:
        log.error("Fasih: French front end failed", exc_info=True)
        return text



def _other_prep(lang, text):
    """2.2: German, Norwegian and Turkish voices: numbers, dates, times and abbreviations in words (de_prep, nb_prep, tr_prep)"""
    code = lang.lower()[:2]
    code = {"no": "nb", "nn": "nb"}.get(code, code)
    if code not in ("de", "nb", "tr"):
        return text
    try:
        import importlib
        return importlib.import_module("." + code + "_prep", __package__).prepare(text)
    except Exception:
        log.error("Fasih: %s front end failed" % code, exc_info=True)
        return text

def _en(text, homographs=False, day_first=True):
    """2.2 (O-04): day_first follows the voice's own English: British and Arabic-accented voices read 04/12/2026 as
    4 December, an American voice as April 12."""
    try:
        from . import en_prep
        return en_prep.prepare(text, day_first=day_first, homographs=homographs)
    except Exception:
        log.error("Fasih: English front end failed", exc_info=True)
        return text


# 2.2: a word in capitals is spelled by the bilingual language whatever it is (NASA, COVID, and even IN and THE in a
# heading). A capitalised word that reads as a word (a vowel, at least four letters, never three consonants in a row:
# NASA, COVID, JAWS, UNESCO), English's short words, and every word of a heading in capitals are passed as words;
# USB, PDF, NVDA, HTML, ISBN are still spelled.
_SHORT_EN = set("a an the in on at of to for by and or but if is are was be its as so no not do my we he me up".split())   # not IT, US
_CAPS = re.compile(r"\b[A-Z]{2,}\b")


def _caps_as_word(w):
    if w.lower() in _SHORT_EN:
        return True
    return len(w) >= 4 and re.search("[AEIOUY]", w) is not None and not re.search("[^AEIOUY]{3}", w)


def _caps_words(text):
    caps = _CAPS.findall(text)
    heading = len(caps) >= 3 and len(caps) >= 0.6 * len(re.findall(r"\b[A-Za-z]+\b", text))
    return _CAPS.sub(lambda m: m.group(0).capitalize() if heading or _caps_as_word(m.group(0)) else m.group(0), text)


def _en_numbers(t):
    """Every number still written in digits, in English words."""
    try:
        from . import en_prep

        def num(m):
            whole, frac = m.group(1).replace(",", ""), m.group(2)
            out = en_prep.words(int(whole))
            if frac:
                out += " point " + " ".join(en_prep.words(int(d)) for d in frac)
            return out
        # up to three letters glued to digits are an abbreviation, spelled (mp3 = M P three, H264 = H two hundred...)
        t = re.sub(r"\b([A-Za-z]{1,3})(?=\d)", lambda m: " ".join(m.group(1).upper()) + " ", t)
        # digits glued to letters too (4K): " four", spaced so the letters stay a word of their own
        t = re.sub(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?![\d])",
                   lambda m: (" " if m.start() and t[m.start() - 1].isalpha() else "") + num(m) +
                   (" " if m.end() < len(t) and t[m.end()].isalpha() else ""), t)
    except Exception:
        log.error("Fasih: English numbers for a bilingual voice failed", exc_info=True)
    return t


def _en_tiny(text, french=False):
    """3.2: English inside a bilingual Tiny-voca voice's sentence, all in words: the voice was given "05:45 PM", "3 files" and
    "5 GB" and said only their letters. French (the Levantine voices speak it) is left as written, but for its numbers."""
    if french:
        from . import tinyvoca_text
        if tinyvoca_text.is_french(text):
            return _fr(text)
    text = _en_spell_vowelless(_en_numbers(_en(text)))
    text = re.sub(r"(?<![\w'.])([AP])M(?![\w'])", r"\1 M", text)              # AM on its own: not "am"
    # an A among spelled letters (A M, U S A) or before a number (A four) is the letter's name, not the article; eSpeak says
    # "eh" as that name ("ay" is its word aye)
    return re.sub(r"(?<![\w'])(?:A|ay)(?= (?:[A-Z]|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b)|(?<=\b[A-Z] )A(?![\w'])|"
                  r"(?<![\w'])a(?= dot )", "eh", text)


def _en_bilingual(text):
    """English for a bilingual voice: as for the English voices, plus every number still written in digits spelled in
    English words, because the bilingual language reads digits in Arabic ("3 files" said ثلاثة files)."""
    # names written joined up are read as their words (PlanetBlindTech, WhatsApp, YouTube), and a small letter before
    # capitals is spelled (iOS = i O S): the bilingual language's English dictionary knows the words, not the brands
    text = _caps_words(text)
    text = re.sub(r"\b([a-z])([A-Z]{2,})\b", lambda m: m.group(1) + " " + " ".join(m.group(2)), text)
    text = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", text)
    # 2.2: the bilingual language's English dictionary is the same CMU one as the English voices' (lang/ArabicEnglish/en),
    # with the homograph keys: "I read it yesterday" / "close the door" are read right with a bilingual voice too
    return _en_bilingual_breaks(_en_spell_vowelless(_en_numbers(_en(text, homographs=True))))


# a word of two or more letters without a vowel (https, ftp, nvm): the bilingual language said nothing for it. Spelled.
_VOWELLESS = re.compile(r"(?<![\w'])([BCDFGHJKLMNPQRSTVWXZbcdfghjklmnpqrstvwxz]{2,})(?![\w'])")
_KEEP_VOWELLESS = {"hmm", "shh", "psst", "brr", "nth", "pfft", "grr"}


def _en_spell_vowelless(t):
    return _VOWELLESS.sub(lambda m: m.group(1) if m.group(1).lower() in _KEEP_VOWELLESS else " ".join(m.group(1).upper()), t)


# Words a phrase may start with. A long English stretch without punctuation got no pause from the bilingual
# language (its phrasing was learned on Arabic) and its last words ran together; a comma before one of these, near
# the middle, gives the breath a reader would take.
_PHRASE_START = {"and", "but", "or", "so", "because", "that", "which", "who", "where", "when", "while", "if",
                 "are", "is", "was", "were", "to", "for", "with", "from", "after", "before", "until", "although"}


def _en_bilingual_breaks(t, longest=11):
    out = []
    for part in re.split(r"([.,;:!?()\[\]{}\n\u060c\u061b\u061f-]+\s*)", t):
        words = part.split(" ")
        while len([w for w in words if w]) > longest:
            real = [i for i, w in enumerate(words) if w]
            mid = len(real) // 2
            cands = [i for k, i in enumerate(real) if 4 <= k <= len(real) - 4 and words[i].lower() in _PHRASE_START]
            if not cands:
                break
            i = min(cands, key=lambda i: abs(real.index(i) - mid))
            j = real[real.index(i) - 1]
            words[j] += ","
            out.append(" ".join(words[:i]) + " ")
            words = words[i:]
        out.append(" ".join(words))
    return "".join(out)


_AR_SCRIPT = re.compile("[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


class _EitherSet:
    """2.23: set when either event is: the synthesizer's shared stop flag, or one utterance's own stop."""

    def __init__(self, a, b):
        self.a, self.b = a, b

    def is_set(self):
        return self.a.is_set() or self.b.is_set()

    def wait(self, timeout=None):
        end = None if timeout is None else time.time() + timeout
        while not self.is_set():
            if end is not None and time.time() >= end:
                return False
            self.a.wait(0.05)
        return True


_prepare_lock = threading.Lock()     # one sentence is prepared at a time, also when a stopped one is still finishing


def _fit(typed, given, reading):
    """3.2: what a Tiny-voca voice needs of Fasih's prepared text (Engine.fit); the text as it is if that fails."""
    try:
        from . import tinyvoca
        o = arabic_pipeline.options
        try:
            made = []
            typed = arabic_pipeline.dm.thaw(arabic_pipeline.dm.apply_user_dictionary(typed, made), made)   # its harakat are the user's too
        except Exception:
            log.debugWarning("Fasih: pronunciation dictionary", exc_info=True)
        return tinyvoca.Engine.fit(typed, given, reading, o.get("pausal_ending", True) and not o.get("full_case", False))
    except Exception:
        log.error("Fasih: the harakat of a Tiny-voca voice's text", exc_info=True)
        return given


def _prepare_piece(piece, cancel, numbers=True, reading=None):
    try:
        with _prepare_lock:
            new = arabic_pipeline.process(piece, diacritize=not reading or reading["harakat"] != "own",
                                          is_cancelled=cancel.is_set, mark_numbers=numbers)
        return _fit(piece, new, reading) if reading else new
    except Exception:
        log.error("Fasih: text pipeline failed", exc_info=True)
        return piece


def _prepare_ahead(piece, cancel, numbers=True, reading=None, after=None):
    """2.2: diacritizes a sentence on a thread of its own while the one before it is spoken. Returns (thread, result);
    the result list stays empty when the work was stopped or failed, and the sentence is then prepared again.
    3.2: after, an event: the work begins only once it is set (a Tiny-voca voice's first sound is out)."""
    out = []

    def work():
        while after is not None and not after.wait(0.05):
            if cancel.is_set():
                return
        if cancel.is_set():
            return
        r = _prepare_piece(piece, cancel, numbers, reading)
        if not cancel.is_set():
            out.append(r)
    t = threading.Thread(target=work, name="FasihPrepareAhead", daemon=True)
    t.start()
    return t, out


# 2.2: ids of the downloaded voices that run outside RHVoice: neural voices and Cadence Pulse voices; 2.23: Phonon voices
_EXT_PREFIXES = ("neural:", "cadence:", "phonon:", "tinyvoca:")     # 3.2: and Tiny-voca voices


_FIRST_CLAUSE = re.compile("[\u060c,\u061b;:]\\s")


def _short_first(pieces, least=60):
    """3.0 (Phonon): the first clause of a long first piece, up to its first comma, goes on its own, so a long line
    starts as soon as a short text would (the rest is made by the second copy of the model meanwhile)."""
    if not pieces or _letter_count(pieces[0]) < least:
        return pieces
    m = _FIRST_CLAUSE.search(pieces[0])
    if not m or _letter_count(pieces[0][:m.start()]) < 6 or _letter_count(pieces[0][m.end():]) < 12:
        return pieces
    return [pieces[0][:m.end()].strip(), pieces[0][m.end():].strip()] + list(pieces[1:])


_CLAUSE_END = re.compile("(?<=[،,؛;:])\\s+")


def _clauses(pieces):
    """3.0: pieces for a voice that is heard only once a piece is all made ("Wait before speaking"): a sentence's
    clauses, cut only at a comma, a semicolon or a colon, where the voices pause anyway; never between two words,
    where the last word of a piece would be read as at a pause (its case ending dropped, ta marbuta as -ah). The text
    is cut after Fasih has added its harakat to the whole message, so every word keeps the harakat it had."""
    out = []
    for p in pieces:
        out += [c.strip() for c in _CLAUSE_END.split(p) if c.strip()]
    return out


def _letter_count(t):
    return sum(1 for c in t if c.isalnum() and not ("\u064b" <= c <= "\u065f" or c == "\u0670"))


def _neural_pieces(text, limit=400):
    """2.2: a neural voice's text in pieces it reads well: whole sentences, and long ones cut at a comma or a space.
    2.23: limit is the user's (Speech settings); 0 leaves every sentence whole."""
    out = []
    for sent in re.split("(?<=[.!?؟۔])\\s+", text):
        while limit and len(sent) > limit:
            cut = max(sent.rfind("،", 0, limit), sent.rfind(",", 0, limit))
            if cut < limit // 3:
                cut = sent.rfind(" ", 0, limit)
            if cut <= 0:
                cut = limit
            out.append(sent[:cut + 1])
            sent = sent[cut + 1:]
        if sent.strip():
            out.append(sent)
    return out


# 3.1: a number in Latin text that the main voice is to read: not one inside a word, an address or a version (mp3, v2.5)
_NUMBER_IN_LATIN = re.compile("(?<![\\w./@:=&?#-])" + arabic_pipeline.NUMBER + "(?![\\w/@=&#])")


def _split_by_voice(text):
    """_split_by_script, with the numbers marked for the secondary voice as runs of their own: (None, number)"""
    if arabic_pipeline.NUM_ON not in text:
        return _split_by_script(text)
    runs = []
    for k, part in enumerate(re.split("%s([^%s]*)%s" % (arabic_pipeline.NUM_ON, arabic_pipeline.NUM_OFF, arabic_pipeline.NUM_OFF), text)):
        if k % 2:
            if runs and not any(c.isalnum() for c in runs[-1][1]):
                part = runs.pop()[1] + part             # an opening bracket or a space goes with the number
            runs.append((None, part))
        elif part and runs and not any(c.isalnum() for c in part):
            runs[-1] = (runs[-1][0], runs[-1][1] + part)      # so does the full stop after it
        elif part:
            runs += _split_by_script(part)
    return runs


def _split_by_script(text):
    # (is_arabic, chunk) runs, after ClaritySynth. Spaces and punctuation ride with the current
    # run; marks (tashkeel) always belong to Arabic. A number placed between Arabic and Latin text
    # goes with the Latin word that follows it (5 PM, 11 Pro), otherwise with the current run.
    runs, cur, cur_ar, pend = [], [], None, []
    for ch in text:
        if unicodedata.category(ch) == "Mn" and _is_ar(ch):
            want = True
        elif ch.isalpha():
            want = _is_ar(ch)
        else:
            pend.append(ch)
            continue
        if cur_ar is None:
            cur_ar = want
        if want != cur_ar:
            give = []
            if not want:
                k = next((i for i, c in enumerate(pend) if c.isdigit()), None)
                if k is not None:
                    pend, give = pend[:k], pend[k:]
            cur += pend
            runs.append((cur_ar, "".join(cur)))
            cur, cur_ar, pend = give, want, []
        cur += pend
        pend = []
        cur.append(ch)
    cur += pend
    if cur:
        runs.append((bool(cur_ar) if cur_ar is not None else True, "".join(cur)))
    return runs


import time
_reload_timer = None


def _fasih_has_sharp():
    """Sharpening variants are left out of the released add-on (they double its size); the
    setting is shown only when a build from source included them."""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "variants")
    try:
        return any(os.path.isfile(os.path.join(d, v, "sharp.patch")) for v in os.listdir(d))
    except OSError:
        return False
_MIXED = [("auto", _("Automatic: Latin text as written, by the secondary voice")),
          ("arabic", _("Arabic first: numbers, symbols and Roman numerals in Arabic")),
          ("secondary", _("Secondary voice first: numbers too"))]
# 3.1: which voice reads numbers, and which says the names of punctuation marks and symbols
_WHICH = [("auto", _("Automatic: as the text around them")), ("primary", _("Main voice")), ("secondary", _("Secondary voice"))]
# Diacritizer choices. The second engine's display name is only in this line, the translation
# list below and the .po files, so a rename is quick; "shams" is just the internal id.
_DIAC = [("rawi_barq", _("Rawi + Barq (most accurate)")), ("rawi", _("Rawi")), ("shams", _("Barq (fastest)"))]
_BREATH = [("b0", _("Natural (recommended)")), ("b6", _("Less")), ("b12", _("Low")), ("b20", _("Very low"))]


# Quality settings are written by one worker thread. _pending_quality is the complete
# wanted state; it is kept until the files really hold that exact state (a newer change
# made meanwhile keeps it pending), so a change never reads stale values from disk.
_pending_quality = None
_quality_version = 0
_quality_lock = threading.Lock()
_quality_wake = threading.Event()
_quality_thread = None


def _quality_state():
    """Current quality settings: a change waiting to be written, else what the files hold."""
    with _quality_lock:
        if _pending_quality is not None:
            return dict(_pending_quality)
    return _quality_file_state()


def _quality_worker(on_done):
    global _pending_quality
    while True:
        _quality_wake.wait()
        _quality_wake.clear()
        with _quality_lock:
            want = dict(_pending_quality) if _pending_quality is not None else None
            ver = _quality_version
        if want is None:
            continue
        try:
            ok = _apply_quality(want)
        except Exception:
            log.error("Fasih: cannot apply quality setting", exc_info=True)
            ok = False
        with _quality_lock:
            if ok and _quality_version == ver:
                _pending_quality = None          # the files now hold exactly this state
        if ok:
            on_done()


def _atomic_write(dst, data):
    """Write a file so it is either the old or the new content, never half of each.
    Windows refuses to replace a file another program has open: try again for a while,
    then give up (the old file stays whole and the change stays pending)."""
    tmp = dst + ".new"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    for _i in range(20):
        try:
            os.replace(tmp, dst)
            return
        except OSError:
            time.sleep(0.1)
    try:
        os.remove(tmp)
    except OSError:
        pass
    raise OSError("cannot replace " + dst)


def _quality_file_state():
    """Quality settings as stored in the voice files."""
    st = {"clarity": 50, "breathiness": "b0", "sharpening": False, "repair": False, "ms": True}
    try:
        with open(os.path.join(data_dir, "quality.txt"), encoding="utf-8") as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                if k == "clarity":
                    st[k] = int(v)
                elif k == "breathiness":
                    st[k] = v
                elif k in ("sharpening", "repair", "ms"):
                    st[k] = v == "1"
    except Exception:
        pass
    return st


def _stamp(st):
    return ("clarity=%d\nbreathiness=%s\nsharpening=%d\nrepair=%d\nms=%d\n" % (st["clarity"], st["breathiness"], 1 if st["sharpening"] else 0, 1 if st.get("repair") else 0, 1 if st.get("ms", True) else 0)).encode()


def _voice_dirs():
    """(name, voice dir, variants dir, is_pack): the bundled voices, then the Fasih voice packs
    installed from Tools > Fasih > Download voices (add-ons named RHVoice-voice-fasih-*)."""
    vdir = os.path.join(data_dir, "voices")
    for name in os.listdir(vdir):
        yield name, os.path.join(vdir, name), os.path.join(data_dir, "variants", name), False
    try:
        for addon in addonHandler.getRunningAddons():
            if addon.name.lower().startswith("rhvoice-voice-fasih-"):
                yield addon.name, os.path.join(addon.path, "data"), os.path.join(addon.path, "variants"), True
    except Exception:
        log.error("Fasih: cannot list the voice packs", exc_info=True)


def _patch_edits(pd, size):
    """2.22: the edits of a variant patch (FPAT: a count, then offset, length and bytes), or None when the patch does not
    fit the voice: an edit past its end appended to voice.data, and a cut patch raised, so a damaged pack made a corrupt
    voice, and on the SAPI5 path stopped the host. Every edit must lie inside the base and the patch must end exactly."""
    if len(pd) < 8 or pd[:4] != b"FPAT":
        return None
    (cnt,) = struct.unpack_from("<I", pd, 4)
    if cnt > (len(pd) - 8) // 12:
        return None
    edits, pos = [], 8
    for _i in range(cnt):
        if pos + 12 > len(pd):
            return None
        off, ln = struct.unpack_from("<QI", pd, pos)
        pos += 12
        if off + ln > size or pos + ln > len(pd):
            return None
        edits.append((off, pd[pos:pos + ln]))
        pos += ln
    return edits if pos == len(pd) else None


BREATHINESS_DB = {"b6": -6.0, "b12": -12.0, "b20": -20.0}


def _breathiness(b, db):
    """2.23: the Breathiness setting made from the base voice: every aperiodicity model's static values 1 to the last
    are lowered by db and kept at or below 0, as the voice was trained (RHV_BAP_OFFSET_DB). This is exactly what the
    b6, b12 and b20 patches held (checked byte for byte for Aseel, Elise and Riad), so they are no longer shipped.
    Pure Python (no numpy in NVDA): about 5,000 models of 42 numbers. b is changed in place; False if the file is
    not a voice this understands."""
    from array import array
    i = b.find(b"[DATA]\n")
    if i < 0:
        return False
    head = bytes(b[:i]).decode("latin1")
    m = re.search(r"VECTOR_LENGTH\[BAP\]:(\d+)", head)
    pm = re.search(r"STREAM_PDF\[BAP\]:(\d+)-(\d+)", head)
    if not m or not pm:
        return False
    D = int(m.group(1)); base = i + len(b"[DATA]\n")
    a, e = base + int(pm.group(1)) + 4 * 5, base + int(pm.group(2)) + 1      # after the 5 state counts
    n = (e - a) // 4
    if n <= 0 or n % (6 * D) or e > len(b):
        return False
    v = array("f")
    v.frombytes(bytes(b[a:e]))
    if sys.byteorder != "little":
        v.byteswap()
    for k in range(0, n, 6 * D):
        for j in range(k + 1, k + D):
            x = v[j] + db
            v[j] = x if x < 0.0 else 0.0
    if sys.byteorder != "little":
        v.byteswap()
    b[a:e] = v.tobytes()
    return True


def _write_voice(st, name, vd, vdir2):
    var = os.path.join(vdir2, "base.data")
    if not os.path.isfile(var):
        return False                      # e.g. the English voice keeps its own files
    beta = st["clarity"] * 0.6 / 100.0
    with open(var, "rb") as f:
        b = bytearray(f.read())
    patches = []
    if st["breathiness"] != "b0":
        if os.path.isfile(os.path.join(vdir2, st["breathiness"] + ".patch")):
            patches.append(st["breathiness"] + ".patch")          # a voice pack that carries its own
        elif st["breathiness"] in BREATHINESS_DB and not _breathiness(b, BREATHINESS_DB[st["breathiness"]]):
            log.error("Fasih: cannot set the breathiness of %s" % name)
    if st["sharpening"]:
        patches.append("sharp.patch")
    if st.get("repair"):
        patches.append("repair.patch")      # last: it also covers spectra Sharpening changed
    for pn in patches:
        pf = os.path.join(vdir2, pn)
        if not os.path.isfile(pf):
            continue
        with open(pf, "rb") as f:
            pd = f.read()
        edits = _patch_edits(pd, len(b))
        if edits is None:
            log.error("Fasih: %s's %s is damaged and was left out" % (name, pn))
            continue
        for off, data in edits:
            b[off:off + len(data)] = data
    os.makedirs(os.path.join(vd, "24000"), exist_ok=True)
    # every file is replaced in one step: never a half-written voice
    _atomic_write(os.path.join(vd, "24000", "voice.data"), bytes(b))
    gain = 0.7
    try:
        with open(os.path.join(vdir2, "gain.txt")) as gf:
            gain = float(gf.read().strip())
    except Exception:
        pass
    _atomic_write(os.path.join(vd, "voice.params"), ("beta=%.3f\ngain=%.3f\n" % (beta, gain)).encode())
    # modulation postfilter: the engine applies ms_gain.txt when it sits next to voice.data
    msrc = os.path.join(vdir2, "ms_gain.txt")
    mdst = os.path.join(vd, "24000", "ms_gain.txt")
    try:
        if st.get("ms", True) and os.path.isfile(msrc):
            with open(msrc, "rb") as f:
                _atomic_write(mdst, f.read())
        elif os.path.exists(mdst):
            os.remove(mdst)
    except OSError:
        log.error("Fasih: cannot update the modulation postfilter of %s" % name, exc_info=True)
    _atomic_write(os.path.join(vdir2, "quality.txt"), _stamp(st))
    return True


def _pack_state_ok(st, vd, vdir2):
    try:
        with open(os.path.join(vdir2, "quality.txt"), "rb") as f:
            return f.read() == _stamp(st) and os.path.isfile(os.path.join(vd, "24000", "voice.data"))
    except OSError:
        return False


def _apply_quality(st, packs_only=False):
    """Write the voice files for these settings. Each voice pack is checked against its own
    stamp, so a pack installed later gets the current settings. True if anything changed."""
    core = not packs_only and st != _quality_file_state()
    changed = False
    for name, vd, vdir2, is_pack in _voice_dirs():
        if is_pack:
            if not _pack_state_ok(st, vd, vdir2):
                changed = _write_voice(st, name, vd, vdir2) or changed
        elif core or not _has_voice_data(vd):
            # 2.22: the add-on carries each bundled voice once, as its base; its voice.data is written here the first
            # time Fasih starts, before the engine loads the voices
            changed = _write_voice(st, name, vd, vdir2) or changed
    if core:
        _atomic_write(os.path.join(data_dir, "quality.txt"), _stamp(st))
        changed = True
    return changed


def _info_value(path, key):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                k, _, v = line.partition("=")
                if k.strip().casefold() == key:
                    return v.strip()
    except OSError:
        pass
    return None


def _language_name(folder):
    """The name in a folder's language.info, or None when it holds no language."""
    return _info_value(os.path.join(folder, "language.info"), "name")


def _voice_languages(folder):
    """The languages of every voice in a folder (its voice.info and those a level down), casefolded."""
    out = set()
    lang = _info_value(os.path.join(folder, "voice.info"), "language")
    if lang:
        out.add(lang.casefold())
    try:
        subs = os.listdir(folder)
    except OSError:
        subs = []
    for sub in subs:
        lang = _info_value(os.path.join(folder, sub, "voice.info"), "language")
        if lang:
            out.add(lang.casefold())
    return out


# 2.2: the languages Fasih offers as language packs, whose names RHVoice may use for languages of its own
PACK_LANGUAGES = {"german", "norwegian", "turkish"}


def _is_fasih_pack(name):
    return name.casefold().startswith("rhvoice-language-fasih-")


def _is_fasih_voice(name):
    return name.casefold().startswith("rhvoice-voice-fasih-")


def _without_shadowed_languages(paths):
    """2.23 (issue 13): RHVoice keeps one language per name, the highest version, and RHVoice's own Turkish has the same
    name as Fasih's Turkish language and other sounds and labels, so with both, one side's voices were read with the
    other's language and could not be understood. While a Fasih voice of such a language is installed (with or without
    Fasih's language pack), the other add-ons' language of that name and their voices of it are not loaded; with only
    the pack, or once the Fasih voice is removed, RHVoice's language and voices load as before. paths: (add-on name,
    folder) pairs; every info file is read once."""
    info = []
    for name, p in paths:
        lang = _language_name(p)
        info.append((name, p, lang.casefold() if lang else None, _voice_languages(p)))
    fasih_packs = {lang for name, _p, lang, _v in info if _is_fasih_pack(name) and lang}
    active = set()
    for name, _p, _lang, voices in info:
        if _is_fasih_voice(name):
            active |= voices & (PACK_LANGUAGES | fasih_packs)
    others = {lang for name, _p, lang, _v in info if lang and not _is_fasih_pack(name)}
    missing = active - fasih_packs
    if missing:
        log.warning("Fasih: a Fasih %s voice is installed without Fasih's %s language (Download voices offers it)"
                    % (", ".join(sorted(missing)), ", ".join(sorted(missing))))
    out = []
    for name, p, lang, voices in info:
        fasih = _is_fasih_pack(name) or _is_fasih_voice(name)
        if not fasih and ((lang and lang in active) or (voices & active)):
            log.info("Fasih: %s is not loaded while a Fasih voice of its language is installed" % name)
            continue
        if _is_fasih_pack(name) and lang not in active and lang in others:
            continue        # only the pack, and RHVoice has the language too: RHVoice's stays, as before the pack
        out.append(p)
    return out


SHARED_LANGUAGE_FILES = (("English", "ArabicEnglish/en", "cmulex.fst"), ("English", "ArabicEnglish/en", "cmulex.lts"))


def complete_languages(data_dir):
    """2.23: the add-on carries the English dictionary once, for the English voices; the bilingual voices' copy is
    written from it here, before the engine loads the languages, the first time Fasih starts."""
    for src_lang, dst_lang, name in SHARED_LANGUAGE_FILES:
        src = os.path.join(data_dir, "languages", src_lang, name)
        dst = os.path.join(data_dir, "languages", *dst_lang.split("/"), name)
        if os.path.isfile(dst) or not os.path.isfile(src) or not os.path.isdir(os.path.dirname(dst)):
            continue
        try:
            shutil.copyfile(src, dst + ".new")
            os.replace(dst + ".new", dst)
        except OSError:
            log.error("Fasih: cannot write %s for the bilingual voices" % name, exc_info=True)


def _has_voice_data(vd):
    return os.path.isfile(os.path.join(vd, "24000", "voice.data"))


def _fill_missing_packs(st):
    """2.2: only compact voices that have no voice.data yet (a pack installed since NVDA last ran, or, from 2.22, a
    bundled voice before NVDA's Fasih first started) get one; nothing else is rewritten, and a premium (unit) voice never
    is. For the SAPI5 host, which must not touch files NVDA's Fasih may have open."""
    changed = False
    for name, vd, vdir2, is_pack in _voice_dirs():
        if os.path.isfile(os.path.join(vdir2, "base.data")) and not _has_voice_data(vd):
            changed = _write_voice(st, name, vd, vdir2) or changed
    return changed


def _migrate_diacritizer(v):
    """2.1: Rawi + Barq is the new default. Rawi was 2.0's default, so a saved "rawi" is moved to Rawi + Barq once;
    whoever picks Rawi again afterwards keeps it."""
    flag = os.path.join(config_path, "diacritizer-2.1")
    if os.path.exists(flag):
        return v
    try:
        os.makedirs(config_path, exist_ok=True)
        open(flag, "w").close()
    except OSError:
        return v
    if v != "rawi":
        return v
    try:
        import config
        config.conf["speech"]["fasih"]["diacritizer"] = "rawi_barq"   # saved with NVDA's settings
    except Exception:
        pass
    return "rawi_barq"


# 2.2: Arabic reading switches: (setting, ar_textnorm option, label, default)
_TEXTNORM_SETTINGS = (
    # Translators: a voice setting; when off, a number is read as written before its noun (2 رسالة, not رسالتان)
    ("countedNouns", "counted", _("Make numbers agree with the counted noun (2 رسالة read رسالتان)"), True),
    ("datesInWords", "dates", _("Read dates in words"), True),
    ("hijriDates", "hijri", _("Add the Hijri date after a date"), False),
    ("timesInWords", "times", _("Read times in words (14:30 as the time of day)"), True),
    ("currencyInWords", "currency", _("Read prices with their currency in words"), True),
    ("expandAbbreviations", "abbrev", _("Read abbreviations in full (د. as دكتور, ص 45 as صفحة)"), True),
    ("expandHonorifics", "honorifics", _("Read honorific signs in full (ﷺ, (ص), (رض))"), True),
    ("codesDigitByDigit", "phone", _("Read codes and phone numbers digit by digit"), True),
)


def _textnorm_get(key, default):
    return arabic_pipeline.options.setdefault("textnorm", {}).get(key, default)


def _textnorm_set(key, value):
    arabic_pipeline.options.setdefault("textnorm", {})[key] = bool(value)


def _tn_get(key, default):
    return lambda self: _textnorm_get(key, default)


def _tn_set(key):
    return lambda self, v: _textnorm_set(key, v)


class SynthDriver(SynthDriver):
    name = "fasih"
    description = "Fasih (فصيح)"          # 2.2: the name people know, without the engine's

    supportedSettings = [
        SynthDriver.VoiceSetting(),
        DriverSetting("secondaryVoice", _("&Secondary voice (for non-Arabic text)"), defaultVal="auto", availableInSettingsRing=True),
        SynthDriver.RateSetting(),
        SynthDriver.RateBoostSetting(),
        SynthDriver.PitchSetting(),
        SynthDriver.VolumeSetting(),
        # 3.1: how much faster or slower than the main voice the secondary voice reads (50: the same speed)
        NumericDriverSetting("secondaryRate", _("Secondary voice speed (50: as the main voice)"), defaultVal=50,
                             availableInSettingsRing=True, displayName=_("Secondary voice speed")),
        # 2.2: the sound-quality settings rewrite voice files and reload the synthesizer, so they are no longer in the
        # settings ring (NVDA+Control+arrows), where passing over them did that; they stay in Speech settings
        NumericDriverSetting("clarity", _("Clarity"), defaultVal=50, availableInSettingsRing=False),
        DriverSetting("breathiness", _("Breathiness"), defaultVal="b0", availableInSettingsRing=False),
        BooleanDriverSetting("sharpening", _("Sharpening (crisper sound)"), defaultVal=False, availableInSettingsRing=False),
        BooleanDriverSetting("consonantRepair", _("Consonant repair (crisper ق ط ش, may sound muffled)"), defaultVal=False, availableInSettingsRing=False),
        BooleanDriverSetting("modulationPostfilter", _("Livelier sound (modulation postfilter)"), defaultVal=True, availableInSettingsRing=False),
        BooleanDriverSetting("readEmojis", _("Read emojis and symbols by name"), defaultVal=True),
        BooleanDriverSetting("pausalEnding", _("Pausal ending (waqf) at end of sentences"), defaultVal=True),
        BooleanDriverSetting("fullCaseEndings", _("Full case endings (classical reading)"), defaultVal=False, availableInSettingsRing=True),
        # 2.2: for checking a vowelled text (a lesson, a poem, the Qur'an in Uthmani script): the harakat as written
        BooleanDriverSetting("proofreading", _("Proofreading: read the harakat exactly as written"), defaultVal=False, availableInSettingsRing=True),
        DriverSetting("mixedPriority", _("Mixed Arabic and Latin text"), defaultVal="auto", availableInSettingsRing=True),
        DriverSetting("numbersVoice", _("Numbers read by"), defaultVal="auto", availableInSettingsRing=True),
        DriverSetting("symbolsVoice", _("Punctuation and symbol names read by"), defaultVal="auto", availableInSettingsRing=True),
        DriverSetting("diacritizer", _("Diacritizer"), defaultVal="rawi_barq", availableInSettingsRing=True),
        BooleanDriverSetting("trimSilence", _("Start speaking without leading silence"), defaultVal=True),
        # 2.23: the longest piece of a long sentence given at once to any voice (compact, premium, Phonon, neural, Cadence
        # Pulse), in NVDA and in Convert text to audio; 0: a sentence always goes whole, however long (speech can then take
        # longer to start, and some compact voices lose pitch deep into a very long one)
        NumericDriverSetting("pieceLimit", _("Longest piece of a sentence (characters, 0 for no limit)"),
                             defaultVal=400, minVal=0, maxVal=4000, minStep=50, normalStep=50, largeStep=500,
                             availableInSettingsRing=False),
    ] + [
        # 2.2: how numbers, dates and the like are read in Arabic, each switchable (Speech settings only, not the ring)
        BooleanDriverSetting(sid, label, defaultVal=default, availableInSettingsRing=False) for sid, _key, label, default in _TEXTNORM_SETTINGS
    ]
    # Sharpening only when its variants were built in (they are left out of the released add-on)
    supportedSettings = [st for st in supportedSettings if st.id != "sharpening" or _fasih_has_sharp()]

    supportedCommands = {
        CharacterModeCommand,
        IndexCommand,
        LangChangeCommand,
        PitchCommand,
        RateCommand,
        VolumeCommand
	}
    supportedNotifications = {synthIndexReached, synthDoneSpeaking}

    @classmethod
    def check(cls):
        # 2.2: offered in NVDA's list only where it can speak: the engine library is there and at least one voice is
        # (it used to check the voices folder only, so a broken install was offered and then failed)
        voices = os.path.join(data_dir, "voices")
        try:
            have_voice = any(os.path.isfile(os.path.join(voices, v, "voice.info")) for v in os.listdir(voices))
        except OSError:
            have_voice = False
        return bool(getLibraryPaths()) and have_voice

    def __languages_match(self, code1, code2, full=True):
        lang1 = code1.split("_")
        lang2 = code2.split("_")
        if lang1[0] != lang2[0]:
            return False
        if len(lang1) < 2 or len(lang2) < 2:
            return True
        if not full:
            return True
        return (lang1[1] == lang2[1])

    def __get_resource_paths(self):
        # our own voices/languages come through data_path; voices installed as
        # official RHVoice voice add-ons (e.g. via RHVoice Voice Manager) are added here
        paths = [(addon.name, os.path.join(addon.path, name))
            for addon in addonHandler.getRunningAddons()
            if data_addon_name_pattern.match(addon.name)
            for name in ["data", "langdata", "lang2data"]
            if os.path.isdir(os.path.join(addon.path, name))]
        _find_rhvoice_gains(paths)
        return [p.encode("utf-8") for p in _without_shadowed_languages(paths)]

    _live = 0          # 2.23: Fasih instances open (NVDA's, and Convert text to audio's)
    _standalone = False

    def __init__(self, standalone=False):
        # 2.23: NVDA's Fasih registers with NVDA's settings as every synthesizer does (saving, profile switches), which
        # the base class does and which was skipped. Convert text to audio and the speech host for other programs make
        # Fasih instances of their own (standalone): they are kept out, or their rate and voice would be saved as yours
        self._standalone = standalone
        if not standalone:
            try:
                super().__init__()
            except Exception:
                log.error("Fasih: cannot register with NVDA's settings", exc_info=True)
        try:
            self.__init()
            SynthDriver._live += 1
            try:
                os.remove(os.path.join(config_path, "load_failed.txt"))     # it loads now: an older note is stale
            except OSError:
                pass
        except Exception as e:
            # 2.2: NVDA falls back to another synthesizer by itself; the reason used to reach only the log. The Fasih menu
            # reads this note at the next start-up check and says it in plain words.
            try:
                os.makedirs(config_path, exist_ok=True)
                with open(os.path.join(config_path, "load_failed.txt"), "w", encoding="utf-8") as f:
                    f.write("%s: %s" % (type(e).__name__, e))
            except Exception:
                pass
            raise

    def __init(self):
        self.__lib = load_tts_library()
        self.__cancel_flag = threading.Event()
        self.outputDeviceSection = config.conf["audio"]       # 2.23: Fasih needs NVDA 2026.1 or later
        self.__player = AudioPlayer(self, self.__cancel_flag)
        self.__sample_rate_callback = SampleRateCallback(self.__lib, self.__player)
        self.__c_sample_rate_callback = RHVoice_callback_types.set_sample_rate(self.__sample_rate_callback)
        self.__speech_callback = SpeechCallback(self.__lib,self.__player, self.__cancel_flag)
        self.__c_speech_callback = RHVoice_callback_types.play_speech(self.__speech_callback)
        self.__mark_callback = MarkCallback(self.__lib, self.__player)
        self.__c_mark_callback = RHVoice_callback_types.process_mark(self.__mark_callback)
        self.__done_callback = DoneCallback(self, self.__lib, self.__player, self.__cancel_flag)
        self.__c_done_callback = RHVoice_callback_types.done(self.__done_callback)
        resource_paths = self.__get_resource_paths()
        c_resource_paths = (c_char_p*(len(resource_paths)+1))(*(resource_paths+[None]))
        try:
            _apply_quality(_quality_state(), packs_only=True)   # packs installed since the last start
        except Exception:
            log.error("Fasih: cannot prepare the voice packs", exc_info=True)
        complete_languages(data_dir)
        init_params = RHVoice_init_params(
            data_dir.encode("utf-8"),
            config_path.encode("utf-8"),
            c_resource_paths,
            RHVoice_callbacks(
                self.__c_sample_rate_callback,
                self.__c_speech_callback,
                self.__c_mark_callback,
                cast(None, RHVoice_callback_types.word_starts),
                cast(None, RHVoice_callback_types.word_ends),
                cast(None, RHVoice_callback_types.sentence_starts),
                cast(None, RHVoice_callback_types.sentence_ends),
                cast(None, RHVoice_callback_types.play_audio),
                self.__c_done_callback
            ),
            0
        )
        with _CNumbers():
            self.__tts_engine = self.__lib.RHVoice_new_tts_engine(byref(init_params))
        if not self.__tts_engine:
            raise RuntimeError("RHVoice: initialization error")
        nvda_language = languageHandler.getLanguage()
        number_of_voices = self.__lib.RHVoice_get_number_of_voices(self.__tts_engine)
        native_voices = self.__lib.RHVoice_get_voices(self.__tts_engine)
        self.__voice_languages = dict()
        self.__languages = set()
        for i in range(number_of_voices):
            native_voice = native_voices[i]
            voice_language = native_voice.language.decode("utf-8")
            if native_voice.country:
                self.__languages.add(voice_language)
                voice_language = voice_language+"_"+native_voice.country.decode("utf-8")
            self.__voice_languages[native_voice.name.decode("utf-8")] = voice_language
            self.__languages.add(voice_language)
        self.__profile = None
        self.__profiles = list()
        number_of_profiles = self.__lib.RHVoice_get_number_of_voice_profiles(self.__tts_engine)
        native_profile_names = self.__lib.RHVoice_get_voice_profiles(self.__tts_engine)
        for i in range(number_of_profiles):
            name = native_profile_names[i].decode("utf-8")
            self.__profiles.append(name)
            if (self.__profile is None) and self.__languages_match(nvda_language, self.__voice_languages[name.split("+")[0]]):
                self.__profile = name
        self.__profiles = [p for p in self.__profiles if "+" not in p and _voice_usable(p)]
        ar = self._arabic_voices()
        if self.__profile not in ar:
            self.__profile = next((v for v in ("Aseel", "Riad", "Jamal") if v in ar), ar[0] if ar else self.__profiles[0])
        if not hasattr(self, "_secondary"):
            self._secondary = "auto"
        self.__rate = 50
        self.__pitch = 50
        self.__volume = 50
        self.__rate_boost = False
        self.__tts_queue = queue.Queue()
        self.__tts_thread = TTSThread(self.__tts_queue)
        self.__tts_thread.start()
        log.info("Using RHVoice version {}".format(self.__lib.RHVoice_get_version().decode()))
        arabic_pipeline.init_dictionaries(config_path)
        if not self._standalone:
            try:
                from .arabic import ar_tashkeel
                ar_tashkeel._Rawi.live = True       # 3.1.1: the first words after a start do not wait for Rawi to load
            except Exception:
                log.debugWarning("Fasih: diacritizer", exc_info=True)
        arabic_pipeline.preload()
        # 2.2: optional neural voices (downloaded; voice ids "neural:<model>:<speaker>"), run in neural_host
        try:
            from . import neural as _neural_mod
            self._neural = _neural_mod.Engine(module_dir)
        except Exception:
            log.error("Fasih: neural voices unavailable", exc_info=True)
            self._neural = None
        # 2.2: optional Cadence Pulse voices (Zakaria Belhadi's engine, downloaded; voice ids "cadence:<language>:<n>"); they
        # go wherever neural voices go: Arabic ones are Fasih voices, the others secondary voices
        try:
            from . import cadence as _cadence_mod
            self._cadence = _cadence_mod.Engine(module_dir)
        except Exception:
            log.error("Fasih: Cadence Pulse voices unavailable", exc_info=True)
            self._cadence = None
        # 2.23: optional Phonon voices (Gradium's model, downloaded; voice ids "phonon:<model>:<voice>"), run in phonon_host;
        # Arabic ones are Fasih voices, the others secondary voices
        try:
            from . import phonon as _phonon_mod
            self._phonon = _phonon_mod.Engine(module_dir)
        except Exception:
            log.error("Fasih: Phonon voices unavailable", exc_info=True)
            self._phonon = None
        # 3.2: optional Tiny-voca voices (very small models published on Hugging Face, downloaded; voice ids
        # "tinyvoca:<model>:<voice>"), run in tiny_host; Arabic ones are Fasih voices, the others secondary voices
        try:
            from . import tinyvoca as _tiny_mod
            self._tiny = _tiny_mod.Engine(module_dir)
        except Exception:
            log.error("Fasih: Tiny-voca voices unavailable", exc_info=True)
            self._tiny = None
        self._neural_seen = (0.0, [])
        if not self._standalone:          # 3.1: symbol names in the language of the text around them, also on Automatic
            from . import symbol_names
            symbol_names.install(self._symbol_locale)
        # 3.2: the voices got ready are the user's: NVDA gives Fasih the saved ones just after this, and getting Fasih's own two
        # ready first as well made the first sentence wait for four
        self._settled = threading.Event()
        if self._standalone:
            self._settled.set()
        self._warm()

    def initSettings(self):
        try:
            super().initSettings()
        finally:
            self._settled.set()
            self._warm()                              # does nothing for a voice that is ready already

    def _neural_voices(self):
        """[(id, label, language)] of the downloaded neural and Cadence Pulse voices, looked at again every few seconds (so
        a download or a removal in the Fasih menu shows without reloading Fasih)."""
        t, lst = self._neural_seen
        if time.time() - t > 3.0:
            lst = []
            if self._neural is not None:
                from . import neural as _neural_mod
                try:
                    lst += _neural_mod.voices(self._neural.base)
                except Exception:
                    pass
            if getattr(self, "_cadence", None) is not None:
                from . import cadence as _cadence_mod
                try:
                    lst += _cadence_mod.voices(self._cadence.base)
                except Exception:
                    pass
            if getattr(self, "_phonon", None) is not None:
                from . import phonon as _phonon_mod
                try:
                    lst += _phonon_mod.voices(self._phonon.base)
                except Exception:
                    pass
            if getattr(self, "_tiny", None) is not None:
                from . import tinyvoca as _tiny_mod
                try:
                    lst += _tiny_mod.voices(self._tiny.base)
                except Exception:
                    pass
            self._neural_seen = (time.time(), lst)
        return lst

    # 3.2: other languages written in Arabic letters: a downloaded voice of one can be the main voice, and reads such text by
    # its own language's rules, never through the Arabic ones (no diacritizer, no Arabic numbers, dates or dictionary)
    _ARABIC_LETTERS = {"fa", "prs", "pes", "ur", "ps", "sd", "ug", "ckb", "ks", "pnb", "azb"}

    def _own_rules(self, voice):
        """The language of a downloaded voice that is written in Arabic letters and is not Arabic, else None."""
        if not voice or not voice.startswith(_EXT_PREFIXES):
            return None
        lang = next((l for v, _n, l in self._neural_voices() if v == voice), "")
        code = lang.replace("_", "-").split("-")[0].lower()
        return code if code in self._ARABIC_LETTERS else None

    def _is_neural(self, voice):
        """2.2: a downloaded voice that runs outside RHVoice: a neural voice or a Cadence Pulse voice."""
        return bool(voice) and voice.startswith(_EXT_PREFIXES) and any(v[0] == voice for v in self._neural_voices())

    def _ext(self, voice):
        """The engine of a voice that runs outside RHVoice."""
        if voice.startswith(("phonon:", "tinyvoca:")):
            ph = getattr(self, "_phonon" if voice.startswith("phonon:") else "_tiny", None)
            if ph is not None and getattr(self, "_background", False):
                ph.background = True          # 3.0: Convert text to audio: its helpers run below normal priority
            return ph
        return getattr(self, "_cadence", None) if voice.startswith("cadence:") else self._neural

    @staticmethod
    def _ext_tag(voice):
        """What a voice that runs outside RHVoice is called after its name in the voice lists."""
        if voice.startswith("phonon:"):
            return "Phonon"
        if voice.startswith("tinyvoca:"):
            return "Tiny-voca"
        return "Cadence Pulse" if voice.startswith("cadence:") else _("neural")

    def _phonon_own_diacritics(self):
        ph = getattr(self, "_phonon", None)
        if ph is None:
            return False
        try:
            from . import phonon as _phonon_mod
            return bool(_phonon_mod.settings(ph.base)["own_diacritics"])
        except Exception:
            return False

    def _fallback_arabic_voice(self):
        """2.22: the installed Arabic voice that reads when the main voice cannot start: Aseel first."""
        ar = self._arabic_voices()
        return "Aseel" if "Aseel" in ar else (ar[0] if ar else None)

    # 2.22: said once with the stand-in voice when the main voice cannot start
    _FALLBACK_NOTICE = "تَعَذَّرَ تَشْغِيلُ ٱلصَّوْتِ ٱلْمُخْتَارِ، فَيَقْرَأُ صَوْتٌ آخَرُ. "

    def _fallback_notice(self, failed_voice, fallback):
        """The spoken line (once per failure) and the note for the Fasih menu, which names the voice at next start."""
        noticed = self.__dict__.setdefault("_fallback_noticed", set())
        if failed_voice in noticed:
            return []
        noticed.add(failed_voice)
        label = next((l for v, l, _lang in self._neural_voices() if v == failed_voice), failed_voice)
        _note_missing_voice(label, fallback, "primary")
        return [self._FALLBACK_NOTICE]

    def _neural_say(self, voice, items, final, rate, pitch, volume, boost, may_fail=False):
        """2.2: a neural voice's segment: its Arabic text through neural_host (only voices whose id starts with
        "neural:" ever come here), index marks reported as their text is reached, done at the end like the engine.
        A Cadence Pulse voice's segment ("cadence:") goes the same way, through its own engine.
        With may_fail (an English secondary voice, which another voice can stand in for), a voice that cannot start
        returns False and says nothing, so the caller reads the text with Fasih's own English voice."""
        player, cancel = self.__player, self.__cancel_flag
        if cancel.is_set():
            return
        sounding = self.__dict__.get("_sounding")      # 3.2: set at the first sound, see speak()
        failed = self.__dict__.setdefault("_neural_failed", {})
        if may_fail and time.time() - failed.get(voice, -1e9) < 60.0:
            return False                     # it failed a moment ago: not started again for every English word
        player_rate = [22050]
        engine = self._ext(voice)
        try:
            began = time.time()
            host = engine.host(voice)
            with host.lock:
                host.ensure()                    # started (or already running) before a word is given to it
            player_rate[0] = host.rate
            if _PROFILE:
                now = time.time()
                _prof("%s: text ready at +%.0f ms%s" % (voice, 1000 * (began - _prof_t0[0]),
                      ", its helper started in %.0f ms" % (1000 * (now - began)) if now - began > 0.03 else ""))
        except Exception:
            if time.time() - failed.get(voice, -1e9) > 600.0:
                log.error("Fasih: the neural voice %s could not start" % voice, exc_info=True)
            failed[voice] = time.time()
            if may_fail:
                return False
            player.skip_message(b"", final)
            return
        failed.pop(voice, None)
        self.__dict__.get("_fallback_noticed", set()).discard(voice)     # it works again: a later failure is said again
        _clear_missing_note(voice, next((l for v, l, _g in self._neural_voices() if v == voice), voice))
        player.final = final
        player.raw = getattr(engine, "RAW", True)     # Cadence Pulse's sound goes through Fasih's output stage
        player.on_new_message()
        player.set_sample_rate(player_rate[0])
        _busy[:] = ["neural", voice, 0, _busy[3] or time.time()]
        text = []
        run_pitch = [pitch]   # NVDA's PitchCommand (capitals) changes it between runs

        def pause_ms(pieces, k):
            # the model's own pause is trimmed with its trailing silence: between sentences, a pause as long as
            # the other voices make (shorter after a piece cut at a comma)
            end = pieces[k - 1].rstrip()[-1:]
            # 3.0: a piece cut between two words (a long clause) goes on with no pause
            ms = 380 if end in ".!?؟۔" else 160 if end in "،,؛;:" else 0
            ms -= getattr(engine, "TAIL_MS", 0)       # Cadence Pulse keeps about 100 ms of its own silence
            if getattr(engine, "PAUSE_FOLLOWS_RATE", False):
                # 2.23: a Phonon voice's pause between sentences shortens with the rate, as Fasih's own voices' does
                ms = int(ms / (2.0 ** ((rate - 50) / 50.0) * (2.3 if boost else 1.0)))
            return max(0, ms)

        def pause_before(pieces, k):
            player.play(bytes(2 * (player_rate[0] * pause_ms(pieces, k) // 1000)))

        def flush(last=False):
            t = "".join(text).strip()
            del text[:]
            if not t:
                return
            pieces = _neural_pieces(t, int(arabic_pipeline.options.get("piece_limit", 400)))
            if getattr(engine, "whole_pieces", lambda: False)():
                pieces = _clauses(pieces)
            if getattr(engine, "short_first", lambda: False)():
                pieces = _short_first(pieces)
            if hasattr(engine, "speak_pieces"):
                # 3.0 (Phonon): the next piece is made while this one is spoken, and only the last piece of what is
                # said ends a sentence where it has no full stop (its final haraka said; a piece cut before an index
                # mark, at a comma or at a space goes on)
                shown = -1
                # when what was given to the player so far will have been heard: kept from one piece, line and message
                # to the next (say-all gives a line at a time), forgotten at a stop
                heard = self.__dict__.setdefault("_phonon_heard", [0.0])

                def ahead():
                    return max(0.0, heard[0] - time.time())

                def give(data):
                    if sounding is not None:
                        sounding.set()
                    now = time.time()
                    heard[0] = max(heard[0], now) + len(data) / 2.0 / (player_rate[0] or 24000)
                    player.play(data)
                try:
                    for k, block in engine.speak_pieces(voice, pieces, rate, run_pitch[0], volume, boost, cancel, last, ahead):
                        if cancel.is_set():
                            break
                        if k != shown:
                            if k:
                                ms = pause_ms(pieces, k)
                                give(bytes(2 * (player_rate[0] * ms // 1000)))
                            shown = k
                        give(block)
                except Exception:
                    log.error("Fasih: the Phonon voice failed on a text of %d characters" % len(t), exc_info=True)
                return
            # 3.0: with the timing log on, each piece says how long its sound took to come and whether the sound
            # before it had already run out (a break the listener hears), so a stutter can be traced to its cause
            heard = self.__dict__.setdefault("_neural_heard", [0.0])
            prof = bool(_PROFILE)
            for k, piece in enumerate(pieces):
                if cancel.is_set():
                    return
                if k:
                    ms = pause_ms(pieces, k)
                    pause_before(pieces, k)
                    heard[0] = max(heard[0], time.time()) + ms / 1000.0
                t0 = time.time()
                ahead0 = max(0.0, heard[0] - t0)
                first, gaps, made = None, [], 0.0
                try:
                    for block in engine.speak(voice, piece, rate, run_pitch[0], volume, boost, cancel):
                        if cancel.is_set():
                            break
                        now = time.time()
                        if first is None:
                            first = now - t0
                        if prof and heard[0] and (k or made) and now > heard[0] + 0.02:   # not the start of a new message
                            gaps.append(int(1000 * (now - heard[0])))
                        heard[0] = max(heard[0], now) + len(block) / 2.0 / (player_rate[0] or 22050)
                        made += len(block) / 2.0 / (player_rate[0] or 22050)
                        player.play(block)
                    if prof:
                        _prof("neural: piece %d of %d, %d characters: first sound after %.0f ms with %.0f ms still to be "
                              "heard, %.1f s of sound in %.1f s%s" % (k + 1, len(pieces), len(piece), 1000 * (first or 0),
                              1000 * ahead0, made, time.time() - t0,
                              ", ran dry %s ms" % "+".join(map(str, gaps)) if gaps else ""))
                except Exception:
                    log.error("Fasih: the neural voice failed on a piece of %d characters" % len(piece), exc_info=True)
        try:
            for run_p, run_items in split_by_pitch(items, pitch):
                # the text before a pitch change is spoken at the old pitch, so it is flushed first; like a flush at
                # an index mark, it goes on with no pause and without ending the sentence
                flush()
                run_pitch[0] = run_p
                for x in run_items:
                    if cancel.is_set():
                        return
                    if isinstance(x, str):
                        text.append(x)
                    elif isinstance(x, IndexCommand):
                        flush()
                        player.on_index(x.index)
            flush(final)       # 3.0: the end of what is said, not of a part followed by Latin text
            if cancel.is_set():
                return
            player.on_done()
            if final:
                player.idle()
                if not cancel.is_set():
                    synthDoneSpeaking.notify(synth=self)
        finally:
            _busy[0] = None
            _busy[3] = 0.0

    # quality settings: rewrite voice files, then reload this synth so the engine reads them
    def _quality_set(self, key, value):
        # The setting is only recorded here. The voice files are rewritten once, 1.5 s after
        # the last change (several quick changes in the settings ring -> one write, one reload),
        # and the synth is reloaded only if Fasih is still the active synthesizer.
        global _pending_quality, _quality_version, _quality_thread, _reload_timer
        st = _quality_state()
        st[key] = value
        with _quality_lock:
            _pending_quality = st
            _quality_version += 1
        name = self.name
        try:
            import wx

            def reload():
                try:
                    import synthDriverHandler
                    cur = synthDriverHandler.getSynth()
                    if cur is not None and cur.name == name:
                        synthDriverHandler.setSynth(name)
                        # 2.22: the reload cuts what was being said; once Fasih is back, it says why
                        import ui
                        ui.message(_("Fasih's sound settings are applied"))
                except Exception:
                    log.error("Fasih: cannot reload after a quality setting", exc_info=True)

            if _quality_thread is None:
                # the voice files are prepared off NVDA's main thread; only the reload runs there
                _quality_thread = threading.Thread(target=_quality_worker, args=(lambda: wx.CallAfter(reload),),
                                                   name="FasihQuality", daemon=True)
                _quality_thread.start()

            def commit():
                _quality_wake.set()
            try:
                if _reload_timer is not None and _reload_timer.IsRunning():
                    _reload_timer.Stop()
            except Exception:
                pass
            _reload_timer = wx.CallLater(1500, commit)
        except Exception:
            log.error("Fasih: cannot schedule quality setting", exc_info=True)

    def _get_clarity(self):
        return _quality_state()["clarity"]

    def _set_clarity(self, v):
        self._quality_set("clarity", int(v))

    def _get_breathiness(self):
        return _quality_state()["breathiness"]

    def _set_breathiness(self, v):
        if v in dict(_BREATH):
            self._quality_set("breathiness", v)

    def _get_availableBreathinesss(self):
        return OrderedDict((k, StringParameterInfo(k, n)) for k, n in _BREATH)

    def _get_sharpening(self):
        return _quality_state()["sharpening"]

    def _set_sharpening(self, v):
        self._quality_set("sharpening", bool(v))

    def _get_consonantRepair(self):
        return _quality_state()["repair"]

    def _set_consonantRepair(self, v):
        self._quality_set("repair", bool(v))

    def _get_modulationPostfilter(self):
        return _quality_state().get("ms", True)

    def _set_modulationPostfilter(self, v):
        self._quality_set("ms", bool(v))

    # 2.2: the Arabic reading switches (_TEXTNORM_SETTINGS)
    _get_countedNouns = _tn_get("counted", True)
    _set_countedNouns = _tn_set("counted")
    _get_datesInWords = _tn_get("dates", True)
    _set_datesInWords = _tn_set("dates")
    _get_hijriDates = _tn_get("hijri", False)
    _set_hijriDates = _tn_set("hijri")
    _get_timesInWords = _tn_get("times", True)
    _set_timesInWords = _tn_set("times")
    _get_currencyInWords = _tn_get("currency", True)
    _set_currencyInWords = _tn_set("currency")
    _get_expandAbbreviations = _tn_get("abbrev", True)
    _set_expandAbbreviations = _tn_set("abbrev")
    _get_expandHonorifics = _tn_get("honorifics", True)
    _set_expandHonorifics = _tn_set("honorifics")
    _get_codesDigitByDigit = _tn_get("phone", True)
    _set_codesDigitByDigit = _tn_set("phone")

    def _get_readEmojis(self):
        return arabic_pipeline.options["read_emojis"]

    def _set_readEmojis(self, v):
        arabic_pipeline.options["read_emojis"] = bool(v)

    def _get_fullCaseEndings(self):
        return arabic_pipeline.options.get("full_case", False)

    def _set_fullCaseEndings(self, v):
        arabic_pipeline.options["full_case"] = bool(v)

    def _get_proofreading(self):
        return arabic_pipeline.options.get("proofing", False)

    def _set_proofreading(self, v):
        arabic_pipeline.options["proofing"] = bool(v)

    def _get_secondaryRate(self):
        return int(arabic_pipeline.options.get("secondary_rate", 50))

    def _set_secondaryRate(self, v):
        arabic_pipeline.options["secondary_rate"] = self.clamp(int(v))

    def _get_pieceLimit(self):
        return int(arabic_pipeline.options.get("piece_limit", 400))

    def _set_pieceLimit(self, v):
        arabic_pipeline.options["piece_limit"] = max(0, min(4000, int(v)))

    def _get_pausalEnding(self):
        return arabic_pipeline.options["pausal_ending"]

    def _set_pausalEnding(self, v):
        arabic_pipeline.options["pausal_ending"] = bool(v)

    def _get_availableMixedprioritys(self):
        return OrderedDict((k, StringParameterInfo(k, n)) for k, n in _MIXED)

    def _get_mixedPriority(self):
        return arabic_pipeline.options.get("mixed_priority", "auto")

    def _set_mixedPriority(self, v):
        if v in dict(_MIXED):
            arabic_pipeline.options["mixed_priority"] = v

    def _get_availableNumbersvoices(self):
        return OrderedDict((k, StringParameterInfo(k, n)) for k, n in _WHICH)

    _get_availableSymbolsvoices = _get_availableNumbersvoices

    def _get_numbersVoice(self):
        return arabic_pipeline.options.get("numbers_voice", "auto")

    def _set_numbersVoice(self, v):
        if v in dict(_WHICH):
            arabic_pipeline.options["numbers_voice"] = v

    def _get_symbolsVoice(self):
        return arabic_pipeline.options.get("symbols_voice", "auto")

    def _set_symbolsVoice(self, v):
        if v not in dict(_WHICH):
            return
        arabic_pipeline.options["symbols_voice"] = v
        if not self._standalone:
            from . import symbol_names
            symbol_names.install(self._symbol_locale)

    def _symbol_locale(self):
        """The language NVDA's symbol names are wanted in, or None for the one NVDA chose; on Automatic a pair, for the
        symbols in Arabic and in Latin text"""
        v = arabic_pipeline.options.get("symbols_voice", "auto")
        main = self._own_rules(self.__profile) or "ar"       # 3.2: a Persian main voice says Persian names
        if v == "primary":
            return main
        if v == "auto":
            if arabic_pipeline.options.get("mixed_priority", "auto") == "arabic":
                return main, None                      # «Arabic first»: symbols in Arabic
            bilingual = self.__voice_languages.get(self.__profile.split("+")[0], "").upper().endswith("_EN")
            try:
                r = self._tiny.reading(self.__profile) if self.__profile.startswith("tinyvoca:") else None
            except Exception:
                r = None
            return main, "en" if bilingual or r and r["bilingual"] else self._secondary_locale()
        return self._secondary_locale()

    def _secondary_locale(self):
        sec = self._secondary_profile()
        if not sec:
            return None
        lang = next((l for vid, _n, l in self._neural_voices() if vid == sec), "") if self._is_neural(sec) else self.__voice_languages.get(sec, "")
        return lang.replace("-", "_").split("_")[0].lower() or None

    def _get_trimSilence(self):
        return _post_filter is not None and _post_filter.trim_enabled

    def _set_trimSilence(self, v):
        if _post_filter is not None:
            _post_filter.trim_enabled = bool(v)

    def _get_availableDiacritizers(self):
        return OrderedDict((k, StringParameterInfo(k, n)) for k, n in _DIAC)

    def _get_diacritizer(self):
        return arabic_pipeline.options.get("diacritizer", "rawi_barq")

    def _set_diacritizer(self, v):
        v = _migrate_diacritizer(v)
        if v in dict(_DIAC):
            arabic_pipeline.set_diacritizer(v)

    def terminate(self):
        if not self._standalone:
            try:
                from . import symbol_names
                symbol_names.remove()
            except Exception:
                log.error("Fasih: NVDA's symbol names", exc_info=True)
        # 2.2: the base terminate() is now always called, as NVDA 2027.1 requires: it unregisters the driver from NVDA's
        # configuration events and, before 2027.1, saves its settings (NVDA 2027.1 saves them itself, at the right time).
        try:
            self._closing = True
            timer = self.__dict__.get("_release_timer")
            if timer is not None:
                timer.cancel()
            self.cancel()
            self.__tts_queue.put(None)
            self.__tts_thread.join(1.0)        # never hang NVDA if the worker is stuck; it is a daemon thread
            stuck = self.__tts_thread.is_alive()
            # 2.23: the neural and Cadence Pulse helpers are processes of their own: they are closed even when the speech
            # thread is stuck (which may free it), so none is left running for the next load to duplicate
            # 3.1: and the Phonon helpers, each with its model in memory (each new load of Fasih left one more behind)
            for helper in (getattr(self, "_neural", None), getattr(self, "_cadence", None), getattr(self, "_phonon", None),
                           getattr(self, "_tiny", None)):
                if helper is not None:
                    try:
                        helper.close()
                    except Exception:
                        log.error("Fasih: cannot close a speech helper", exc_info=True)
            if stuck:
                log.error("Fasih: speech thread did not stop; leaving the engine to it")
                return
            self.__player.close()
            self.__lib.RHVoice_delete_tts_engine(self.__tts_engine)
            self.__tts_engine = None
        finally:
            # 2.23: Rawi's process and Barq's engine are let go when the last Fasih closes (another synthesizer chosen);
            # Convert text to audio runs a second Fasih beside NVDA's, so they stay while one is still open
            SynthDriver._live = max(0, getattr(SynthDriver, "_live", 1) - 1)
            if SynthDriver._live == 0:
                try:
                    from .arabic import ar_tashkeel
                    ar_tashkeel.reset_sessions()
                except Exception:
                    log.error("Fasih: cannot close the diacritizers", exc_info=True)
            # 2.23: a standalone Fasih (Convert text to audio, the host for other programs) never registered, and before
            # NVDA 2027.1 the base terminate() saves the synthesizer's settings: its own would have replaced yours
            if not getattr(self, "_standalone", False):
                super().terminate()

    _symbol_source = None

    def _sync_symbol_names(self):
        """Give the text pipeline the words NVDA speaks for punctuation in the current speech language
        ("b:" arrives as "b colon"). Only the names spoken at the user's symbol level are given: the others
        never reach the driver as symbol names, and some of them are ordinary words (in Arabic, a detached و
        before such a word would otherwise be named). Recomputed when the language, NVDA's symbol data
        (NVDA builds a new processor then) or the symbol level changes; any failure leaves the previous
        names in place."""
        if getattr(self, "_standalone", False):
            return                      # Convert text to audio and the host for other programs: no NVDA to ask
        try:
            import characterProcessing
            import speech
            processors = characterProcessing._localeSpeechSymbolProcessors
            try:
                proc = processors.fetchLocaleData(speech.getCurrentLanguage())
            except LookupError:
                proc = processors.fetchLocaleData("en")  # as processSpeechSymbols falls back
            import config
            level = config.conf["speech"]["symbolLevel"]
            locale = self._symbol_locale()
            if self._symbol_source == (proc, level, locale):
                return
            # NVDA speaks a symbol's replacement when the user's level is at least the symbol's level
            names = [(k, s.replacement) for k, s in proc.computedSymbols.items()
                     if s.replacement and any(c.isalpha() for c in s.replacement)
                     and s.level is not None and level >= s.level]
            if locale:
                from . import symbol_names
                names += [(k, symbol_names.translated(characterProcessing, k, n, l))
                          for l in (locale if isinstance(locale, tuple) else (locale,)) if l for k, n in names]
            arabic_pipeline.set_symbol_names(n for _k, n in names)
            self._symbol_source = (proc, level, locale)
        except Exception:
            log.debugWarning("Fasih: could not read NVDA's symbol names", exc_info=True)

    def speak(self, speechSequence):
        if _PROFILE:
            _prof_t0[0] = time.time()
            _prof("--- speak (%d items)" % len(speechSequence))
        seq = _attach_lone_numbers(list(speechSequence),
                                   arabic_first=arabic_pipeline.options.get("mixed_priority", "auto") == "arabic"
                                   or arabic_pipeline.numbers_voice() == "primary")
        primary = self.__profile.split("+")[0]
        if primary.startswith(_EXT_PREFIXES) and not self._is_neural(primary):
            # 2.2: a downloaded voice removed while in use (Remove checked): a Fasih voice reads until another is chosen
            ar = self._arabic_voices()
            primary = "Aseel" if "Aseel" in ar else (ar[0] if ar else primary)
        own = self._own_rules(primary)            # 3.2: a main voice of Persian, Urdu...: its own rules, not Arabic's
        for engine in (getattr(self, "_phonon", None), getattr(self, "_tiny", None)):
            if engine is not None:
                engine.main = primary if own and self._ext(primary) is engine else ""
        # 3.2: how a Tiny-voca Arabic voice's text is prepared (its dialect, the harakat typed, its own English)
        reading = None
        if primary and primary.startswith("tinyvoca:") and not own:
            try:
                reading = self._tiny.reading(primary)
            except Exception:
                log.error("Fasih: Tiny-voca settings", exc_info=True)
        secondary = self._secondary_profile()
        # a French secondary voice: liaison and abbreviations written for it (fr_prep)
        arabic_pipeline.options["lone_alif_tanween"] = primary.lower().startswith("khaled") and "premium" not in primary.lower()   # 3.1: the engine fixes the premium one
        # 2.23: a Phonon voice set to read with its own diacritics: Fasih's diacritizer is left out, and only the harakat the
        # writer put (or the user's dictionary gave) reach it, kept exactly as Fasih keeps them for its own voices
        arabic_pipeline.options["skip_diacritizer"] = primary.startswith("phonon:") and self._phonon_own_diacritics()
        arabic_pipeline.options["standard_spelling"] = primary.startswith("phonon:")
        self._sync_symbol_names()
        rate, pitch, volume, boost = self.__rate, self.__pitch, self.__volume, self.__rate_boost
        second_rate = self._get_secondaryRate() - 50
        langs = self.__voice_languages

        last_index = next((x.index for x in reversed(seq) if isinstance(x, IndexCommand)), None)
        # 2.23: this utterance's own stop, set by cancel() and never cleared: its sentences prepared ahead stop for good,
        # instead of going on (and holding the preparation lock) once the shared flag is cleared for the next utterance
        token = threading.Event()
        self._utt_token = token

        turn = [0]

        def job():
            # 2.2: whatever goes wrong while preparing, say all gets its one "done" and is not left waiting
            _busy[:] = ["preparing", primary, 0, time.time()]
            self.__player.turn = turn[0]
            try:
                run()
            except Exception:
                log.error("Fasih: speech failed", exc_info=True)
                if not self.__cancel_flag.is_set():
                    # 2.23: the last index too, so say all moves on from the text that could not be spoken
                    if last_index is not None:
                        try:
                            synthIndexReached.notify(synth=self, index=last_index)
                        except Exception:
                            pass
                    synthDoneSpeaking.notify(synth=self)
            finally:
                if not self._standalone:
                    _quick_turns.end(turn[0])
                if _busy[0] == "preparing":
                    _busy[0] = None

        def run():
            # Streaming: each finished segment (one voice) is spoken at once, while the next
            # is still being prepared, and a cancel is noticed between every step.
            pf = self.__dict__.get("_post_filter", _post_filter)
            if pf is not None:
                pf.trim_next = True      # 1.3: no dead air before the first sound
                pf._trim_tail = []
            cancel = _EitherSet(self.__cancel_flag, token)
            state = {}         # last pitch/rate/volume/char-mode command, re-sent when the voice changes
            cur = [None, []]   # voice, items of the segment being built
            spoke = [False]
            char_mode = False

            def say(voice, items, final):
                if cancel.is_set():
                    return
                # 3.1: the secondary voice's own speed, on the main one's scale: 50 steps are twice as fast or half as fast
                v_rate = rate if voice == primary else rate + second_rate
                if self._is_neural(voice):
                    secondary = voice != primary and any(v == voice and lang != "ar" for v, _l, lang in self._neural_voices())
                    if self._neural_say(voice, items, final, v_rate, pitch, volume, boost, may_fail=True) is not False:
                        spoke[0] = True
                        return
                    if secondary:
                        # 2.2: an English neural voice that cannot start (its text reader or model missing or damaged):
                        # its text is read by Fasih's own English voice rather than left out
                        voice = self._secondary_profile(neural=False)
                    else:
                        # 2.22: the main voice (neural or Cadence Pulse) cannot start: an installed Arabic voice reads
                        # instead of NVDA going silent, says so once, and the Fasih menu names the voice at next start
                        failed_voice, voice = voice, self._fallback_arabic_voice()
                        if voice:
                            if own:             # an Arabic voice stands in: the text goes through the Arabic rules after all
                                items = [arabic_pipeline.process(x, diacritize=True, is_cancelled=cancel.is_set) if isinstance(x, str) else x for x in items]
                            if reading:
                                items = [re.sub("[\ue010\ue011]", "", x) if isinstance(x, str) else x for x in items]
                            items = self._fallback_notice(failed_voice, voice) + list(items)
                    if not voice:
                        self.__player.skip_message(b"", final)
                        return
                # 2.22: a change of diacritizer the user did not choose (Rawi not answering, Barq not loading) is said once
                if not self._is_neural(voice) and voice in self._arabic_voices():
                    note = arabic_pipeline.take_notice()
                    if note:
                        items = [note + " "] + list(items)
                items = [_engine_tidy(x) if isinstance(x, str) else x for x in items]
                # each segment starts speech anew (after another voice, or a pause): a wasl alif at its start is spoken
                for i, x in enumerate(items):
                    if isinstance(x, str) and x.strip():
                        items[i] = re.sub("^(\\s*)\u0671", "\\1\u0627", x)
                        break
                conv = SsmlConverter(self, langs.get(voice, "ar"))
                ssml = conv.convertToXml(items)
                if langs.get(voice, "").upper().endswith("_EN"):
                    # a bilingual voice: with xml:lang="ar-EN" (or "ar") the engine hands Latin text to the
                    # Arabic or English language instead of the voice's own ArabicEnglish one, and with an
                    # English language installed it said nothing for English (and could hang). Without a
                    # language, the voice's language reads both scripts.
                    ssml = re.sub(r'(<speak\b[^>]*?)\s+xml:lang="[^"]*"', r"\1", ssml, count=1)
                self._voice_in_use(voice)
                task = SpeakText(self.__lib, self.__tts_engine, ssml, cancel, self.__player)
                task.final = final
                task.set_voice_profile(voice)
                task.set_rate(self.clamp(v_rate))
                task.set_pitch(pitch)
                task.set_volume(volume)
                task.configure_rate_boost(boost)
                if v_rate != self.clamp(v_rate):
                    task.scale_rate(2.0 ** ((v_rate - self.clamp(v_rate)) / 50.0))
                task()
                spoke[0] = True

            def has_text(items):
                return any(isinstance(x, str) and x.strip() for x in items)

            def emit(voice, item):
                if cur[0] != voice:
                    if cur[0] is None or not has_text(cur[1]):
                        cur[0] = voice           # nothing to say yet: just relabel
                    else:
                        say(cur[0], cur[1], False)
                        cur[0], cur[1] = voice, list(state.values())
                cur[1].append(item)

            latin = [secondary]
            explicit = [None]        # the voice an explicit language tag picked, if any
            # a bilingual voice (language ArabicEnglish, shown as ar_EN) reads English itself, in the same breath
            bilingual = langs.get(primary, "").upper().endswith("_EN")
            # a long Arabic stretch without punctuation gets a forced breath only with a bilingual voice, whose
            # phrasing was learned on less Arabic and rushed the end of such a stretch
            arabic_pipeline.options["long_run_breaks"] = bilingual

            def emit_run(kind, chunk):
                if kind is None:
                    emit_latin(chunk, number=True)       # 3.1: a number for the secondary voice, in Arabic text
                elif kind:
                    emit(primary, chunk)
                else:
                    emit_latin(chunk)

            def emit_latin(chunk, number=False):
                v = latin[0]
                if reading and reading["bilingual"] and explicit[0] is None and not (
                        number and arabic_pipeline.numbers_voice() == "secondary"
                        or arabic_pipeline.options.get("symbols_voice", "auto") == "secondary" and arabic_pipeline.only_symbol_names(chunk)):
                    # 3.2: a bilingual Tiny-voca voice reads English in the same breath, as it was trained to
                    fr = reading["dialect"] == "apc"
                    if char_mode and chunk.strip():
                        chunk = " ".join(_letter_in(c, "en") for c in chunk if not c.isspace())
                    elif not number and arabic_pipeline.numbers_voice() == "primary" and _NUMBER_IN_LATIN.search(chunk):
                        # "Numbers read by: main voice": in Arabic, as in the text around them
                        pos, said = 0, []
                        for m in _NUMBER_IN_LATIN.finditer(chunk):
                            said += [_en_tiny(chunk[pos:m.start()], fr), arabic_pipeline.process(m.group(0), diacritize=True, is_cancelled=cancel.is_set)]
                            pos = m.end()
                        chunk = " ".join(x.strip() for x in said + [_en_tiny(chunk[pos:], fr)] if x.strip()) + " "
                    else:
                        chunk = _en_tiny(chunk, fr)
                    emit(primary, chunk)
                    return
                if not number and not char_mode and v and arabic_pipeline.numbers_voice() == "primary" \
                        and _NUMBER_IN_LATIN.search(chunk):
                    # 3.1: numbers in Latin text, when the main voice is to read them
                    pos = 0
                    for m in _NUMBER_IN_LATIN.finditer(chunk):
                        if chunk[pos:m.start()].strip():
                            emit_latin(chunk[pos:m.start()], number=True)
                        said = m.group(0) if own else arabic_pipeline.process(m.group(0), diacritize=True, is_cancelled=cancel.is_set)
                        emit(primary, said.strip() + " ")
                        pos = m.end()
                    if chunk[pos:].strip():
                        emit_latin(chunk[pos:], number=True)
                    return
                tagged = explicit[0] is not None and v == explicit[0]
                bi = bilingual and not tagged          # an explicit tag wins over the bilingual voice's own English
                if bi and v and (number and arabic_pipeline.numbers_voice() == "secondary"
                                 or arabic_pipeline.options.get("symbols_voice", "auto") == "secondary"
                                 and arabic_pipeline.only_symbol_names(chunk)):
                    bi = False                         # 3.1: so does a number or a symbol's name set to the secondary voice
                fr = bool(v) and not bi and self.__voice_languages.get(v, "").lower().startswith("fr")
                if v and not bi and self._is_neural(v):
                    # 2.2: an English neural secondary voice: eSpeak NG reads the text (numbers, abbreviations) as
                    # written; a spelled letter is given its English name
                    if char_mode and chunk.strip():
                        lang = next((l for vid, _n, l in self._neural_voices() if vid == v), "") or "en"
                        chunk = " ".join(_letter_in(c, lang) for c in chunk if not c.isspace())
                    else:
                        # Latin text as a neural or Phonon English voice reads it: Arabic commas, dots inside names.
                        # These voices' languages come from their own list (__voice_languages holds RHVoice's only)
                        from . import neural as _neural_mod
                        lang = next((l for vid, _n, l in self._neural_voices() if vid == v), "")
                        chunk = _neural_mod.latin_text(chunk, lang)
                    emit(v, chunk)
                    return
                if char_mode:
                    # 2.1: the French language has no letter names (it said « caractère soixante-cinq »):
                    # the letter is named here and read as a word
                    if fr and chunk.strip():
                        from . import fr_prep
                        name = fr_prep.letter_name(chunk.strip()) if len(chunk.strip()) == 1 else None
                        if name:
                            emit(v, CharacterModeCommand(False))
                            emit(v, name)
                            emit(v, CharacterModeCommand(True))
                            return
                    if bi and chunk.strip():
                        # 2.1: spelling a Latin letter with a bilingual voice sent the engine into seconds of work (and
                        # on Windows, gigabytes of memory) and said nothing: its language has no Latin letter names.
                        # Each letter is named in English and read as a word, then character mode resumes.
                        emit(primary, CharacterModeCommand(False))
                        emit(primary, " ".join(_EN_LETTERS.get(c.lower(), c) for c in chunk if not c.isspace()))
                        emit(primary, CharacterModeCommand(True))
                        return
                    emit(primary if bi or not v else v, chunk)
                elif bi:
                    emit(primary, _en_bilingual(chunk))  # its own English lexicon (with the homograph keys); numbers spelled in English
                elif not v:
                    emit(primary, chunk if own else arabic_pipeline.latin_to_arabic(chunk))
                elif fr:
                    emit(v, _fr(chunk))
                elif self.__voice_languages.get(v, "").lower().startswith("en"):
                    # homograph keys exist only in the American English lexicon (not British English's)
                    vl = self.__voice_languages.get(v, "").lower()
                    emit(v, _en(chunk, homographs="gb" not in vl, day_first="gb" in vl or vl.startswith("ar")))
                else:
                    emit(v, _other_prep(self.__voice_languages.get(v, ""), chunk))

            def emit_own(voice, text):
                """3.2: text as it is written, for a voice whose language has Arabic letters and rules of its own (Persian,
                Urdu); its Latin words go to the secondary voice."""
                if not any(c.isalpha() for c in text):
                    emit(voice, text)
                    return
                for is_ar, chunk in _split_by_script(text):
                    if is_ar:
                        emit(voice, chunk)
                    else:
                        was, latin[0] = latin[0], secondary if latin[0] == voice else latin[0]
                        emit_latin(chunk)
                        latin[0] = was

            for item in seq:
                if cancel.is_set():
                    return
                if isinstance(item, LangChangeCommand):
                    # an explicit language (a web page's lang, NVDA's automatic language switching)
                    # picks the voice for Latin text when one of that language is installed;
                    # otherwise, and for Arabic, the script decides as before. 2.2: it wins with a bilingual
                    # voice too (a French passage tagged fr reaches Elise); untagged Latin stays with the bilingual voice
                    tagged = self._voice_for_language(item.lang)
                    explicit[0] = tagged
                    latin[0] = tagged or secondary
                    continue
                if isinstance(item, str) and explicit[0] and not char_mode and not _AR_SCRIPT.search(item):
                    # 2.2: text with no Arabic letters inside a passage tagged with another language (a price, a date)
                    # goes to that language's voice as written, not to the Arabic number reader
                    emit_latin(item)
                    continue
                if isinstance(item, str) and not char_mode and cur[1] and isinstance(cur[1][-1], str) \
                        and cur[1][-1][-1:].strip() and item[:1].strip():
                    # 2.1: NVDA sends a name, a role and a position as separate pieces; joined with nothing in
                    # between, "Fasih.nvda-addon" and "1 of 4249" became "addonone of"
                    cur[1][-1] += " "
                if isinstance(item, str):
                    # the main voice's own language, or a passage tagged with one an installed voice has (a Persian page)
                    reader = explicit[0] if explicit[0] and self._own_rules(explicit[0]) else primary if own else None
                    if reader:
                        emit_own(reader, item)
                        continue
                if isinstance(item, str) and not char_mode and (len(item) > 300 or len(_sentences(item)) > 1):
                    # a long text (say all, a whole page) is prepared and spoken sentence
                    # group by sentence group: speech starts after the first one, and a
                    # cancel stops the work at the next sentence instead of after the page
                    pieces = _sentences(item)
                    ahead = None
                    for n_piece, piece in enumerate(pieces):
                        if cancel.is_set():
                            return
                        new = None
                        if ahead is not None:
                            ahead[0].join()
                            new = ahead[1][0] if ahead[1] else None
                            ahead = None
                        if new is None:
                            new = _prepare_piece(piece, cancel, bool(secondary), reading)
                        if n_piece + 1 < len(pieces):
                            # 2.2: the next sentence is diacritized while this one is spoken, so the voice goes on to
                            # it without waiting for its harakat
                            # 3.2: with a Tiny-voca voice, which makes a whole piece before its first sound, only once the
                            # message's first sound is out: the two shared the processor and the voice started later
                            after = threading.Event() if primary.startswith("tinyvoca:") and not spoke[0] else None
                            self._sounding = after
                            ahead = _prepare_ahead(pieces[n_piece + 1], cancel, bool(secondary), reading, after)
                        try:
                            for is_ar, chunk in _split_by_voice(new):
                                emit_run(is_ar, chunk)
                            if cancel.is_set():
                                return
                            if has_text(cur[1]):
                                say(cur[0], cur[1], False)
                                cur[1] = list(state.values())
                        finally:
                            if self.__dict__.get("_sounding") is not None:    # nothing waits for a sound that did not come
                                self._sounding.set()
                                self._sounding = None
                    continue
                if isinstance(item, str):
                    try:
                        # 2.2: a stop reaches the diacritizer for short text too, not only for long text
                        with _prepare_lock:
                            new = arabic_pipeline.process(item, diacritize=not char_mode and not (reading and reading["harakat"] == "own"),
                                                          is_cancelled=cancel.is_set, mark_numbers=bool(secondary))
                        if reading and not char_mode:
                            new = _fit(item, new, reading)
                    except Exception:
                        log.error("Fasih: text pipeline failed", exc_info=True)
                        new = item
                    if cancel.is_set():
                        return
                    if char_mode and new != item and arabic_pipeline.NUM_ON not in new:
                        # a letter/symbol name: read it as a word, then return to character mode. 2.2: with a space after
                        # it, so two names in one sequence are not joined into one word (أَلِفبَاء)
                        emit(primary, CharacterModeCommand(False))
                        emit(primary, new + " ")
                        emit(primary, CharacterModeCommand(True))
                        continue
                    for is_ar, chunk in _split_by_voice(new):
                        emit_run(is_ar, chunk)
                    continue
                if isinstance(item, CharacterModeCommand):
                    char_mode = item.state
                    state["char"] = item
                elif isinstance(item, PitchCommand):
                    state["pitch"] = item
                elif isinstance(item, RateCommand):
                    state["rate"] = item
                elif isinstance(item, VolumeCommand):
                    state["volume"] = item
                if cur[0] is None:
                    cur[0] = primary
                cur[1].append(item)
            if cancel.is_set():
                return
            if cur[0] is not None and (has_text(cur[1]) or any(not isinstance(x, str) for x in cur[1])):
                say(cur[0], cur[1], True)
            else:
                if spoke[0]:
                    self.__player.idle()
                synthDoneSpeaking.notify(synth=self)

        if not self._standalone:
            turn[0] = _quick_turns.begin()
        self.__tts_queue.put(job)

    def pause(self, switch):
        self.__player.pause(switch)

    def cancel(self):
        self.__dict__.get("_phonon_heard", [0.0])[0] = 0.0   # 3.0: what was waiting to be heard is dropped
        self.__dict__.get("_neural_heard", [0.0])[0] = 0.0
        try:
            while True:
                self.__tts_queue.get_nowait()
        except queue.Empty:
            _quick_turns.end()             # what was waiting for its first sound is dropped
            self.__cancel_flag.set()
            tok = getattr(self, "_utt_token", None)
            if tok is not None:
                tok.set()
            try:
                from .arabic import ar_tashkeel
                ar_tashkeel.stop_rawi()        # 3.1.2: the next text does not wait for this one's vowels
            except Exception:
                log.debugWarning("Fasih: stopping Rawi", exc_info=True)
            self.__tts_queue.put(self.__cancel_flag.clear)
            self.__player.stop()
            if _busy[0] is not None:
                t = threading.Timer(1.0, _report_if_stuck, (_busy[3],))
                t.daemon = True
                t.start()

    def clamp(self, value, minValue=0, maxValue=100):
        return max(minValue, min(maxValue, value))

    def _get_lastIndex(self):
        return self.__mark_callback.index

    def _arabic_voices(self):
        return [p for p in self.__profiles if self.__voice_languages.get(p, "").split("_")[0] == "ar"]

    def _get_availableVoices(self):
        ar = self._arabic_voices() or self.__profiles
        out = OrderedDict((p, VoiceInfo(p, self._voice_label(p), self.__voice_languages[p])) for p in ar)
        for v, label, lang in self._neural_voices():
            own = self._own_rules(v)         # 3.2: Persian, Urdu: main voices too
            if lang != "ar" and not own:
                continue                     # English neural voices are secondary voices
            # 2.2: downloaded neural and Cadence Pulse voices, tagged like compact and premium ones
            out[v] = VoiceInfo(v, "%s, %s" % (label, self._ext_tag(v)), own or "ar")
        return out

    def _voice_label(self, p):
        """2.2: "Riad, male, compact" rather than the bare name, from the voice's own files (cached)."""
        cache = self.__dict__.setdefault("_labels", {})
        if p not in cache:
            label = p
            try:
                for _name, vd, _v2, _pack in _voice_dirs():
                    try:
                        info = dict(l.strip().split("=", 1) for l in open(os.path.join(vd, "voice.info"), encoding="utf-8") if "=" in l)
                    except OSError:
                        continue
                    if info.get("name") == p:
                        gender = {"male": _("male"), "female": _("female")}.get(info.get("gender", ""), "")
                        premium = os.path.isfile(os.path.join(vd, "units.bin")) or os.path.isfile(os.path.join(vd, "audio.opa"))
                        label = ", ".join(x for x in (p, gender, _("premium") if premium else _("compact")) if x)
                        break
            except Exception:
                pass
            cache[p] = label
        return cache[p]

    def _voice_for_language(self, lang):
        """An installed non-Arabic voice of this language (a LangChangeCommand), else None. 2.2: a region is matched
        first (en-GB finds a British voice before an American one), then the language alone."""
        full = (lang or "").lower().replace("-", "_")
        code = full.split("_")[0]
        if not code or code == "ar":
            return None
        main = self.__profile or ""
        if self._own_rules(main) == code:
            return main                       # 3.2: the main voice's own language (Persian, Urdu)
        sec = self._secondary_profile()
        for v, _l, lang_n in self._neural_secondaries():
            if v == sec and lang_n.lower()[:2] == code:
                return v                          # the chosen neural secondary voice, for its language
        others = [p for p in self.__profiles if p not in self._arabic_voices()]
        others.sort(key=lambda p: p != sec)       # the chosen secondary voice first, when it fits
        if "_" in full:
            for p in others:
                if self.__voice_languages.get(p, "").lower() == full:
                    return p
        for p in others:
            if self.__voice_languages.get(p, "").lower()[:2] == code:
                return p
        # 2.23: no installed voice of that language: a downloaded one (a Phonon voice of Japanese, Italian...) reads it
        for v, _l, lang_n in self._neural_secondaries():
            if lang_n.lower()[:2] == code:
                return v
        return None

    def _neural_secondaries(self):
        """2.2: downloaded neural and Cadence Pulse voices of other languages (English), offered as secondary voices."""
        return [(v, label, lang) for v, label, lang in self._neural_voices() if lang != "ar"]

    def _secondary_profile(self, neural=True):
        sv = getattr(self, "_secondary", "auto")
        if sv in self.__profiles and sv not in self._arabic_voices():
            return sv
        if neural and sv.startswith(_EXT_PREFIXES) and any(v == sv for v, _l, _g in self._neural_secondaries()):
            return sv
        # automatic (or a saved voice that is no longer installed): a voice in NVDA's own language
        # (French NVDA -> a French voice), then an English voice, then the first non-Arabic voice found
        others = [p for p in self.__profiles if p not in self._arabic_voices()]
        others.sort(key=lambda p: p != "Bdl")      # the English voice that comes with Fasih first
        try:
            ui = (languageHandler.getLanguage() or "").lower()[:2]
        except Exception:
            ui = ""
        for want in (ui, "en"):
            for p in others:
                if want and want != "ar" and self.__voice_languages.get(p, "").lower()[:2] == want:
                    return p
        for p in others:
            return p
        return ""

    def _get_availableSecondaryvoices(self):
        out = OrderedDict()
        out["auto"] = StringParameterInfo("auto", _("Automatic (a voice in NVDA's language, else English)"))
        for p in self.__profiles:
            if p not in self._arabic_voices():
                out[p] = StringParameterInfo(p, "%s (%s)" % (p, self.__voice_languages[p]))
        for v, label, lang in self._neural_secondaries():
            out[v] = StringParameterInfo(v, "%s, %s (%s)" % (label, self._ext_tag(v), lang))
        return out

    def _get_secondaryVoice(self):
        sv = getattr(self, "_secondary", "auto")
        return sv if sv in self._get_availableSecondaryvoices() else "auto"

    def _set_secondaryVoice(self, v):
        avail = self._get_availableSecondaryvoices()
        if not getattr(self, "_secondary_restored", False) and not self._standalone:
            self._secondary_restored = True       # 2.23: as for the voice: a remembered secondary voice that is back
            w = _wanted_get("secondary")
            if w and w != v and w in avail:
                v = w
        if not self._standalone:
            _wanted_set("secondary", v if (v and v != "auto" and v not in avail) else None)
        if v and v != "auto" and v not in avail:
            _note_missing_voice(v, self._secondary_profile() or "", "secondary")      # 2.2: said once, not silent
        self._secondary = v if v in self._get_availableSecondaryvoices() else "auto"
        sv = self._secondary_profile()
        if sv:
            self._warm(sv)

    # 3.1.1: a voice that was heard once stayed in memory until Fasih closed (a Premium voice takes 50 to 260 MB), so going
    # through the voices passed 1 GB. Now a voice that is neither the main nor the secondary one is let go once it has not
    # spoken for this many seconds; it is loaded again the next time it speaks.
    VOICE_KEPT = 60.0

    def _voice_in_use(self, voice):
        used = self.__dict__.setdefault("_voices_loaded", {})
        used[voice] = time.monotonic()
        if len(used) > 1:
            self._release_later()

    def _release_later(self):
        if self.__dict__.get("_release_timer") is not None or not hasattr(self.__lib, "RHVoice_release_voice"):
            return
        t = self._release_timer = threading.Timer(self.VOICE_KEPT / 2, self._release_tick)
        t.daemon = True
        t.start()

    def _release_tick(self):
        self._release_timer = None
        if self.__dict__.get("_closing"):
            return
        self.__tts_queue.put(self._release_unused)      # on the speech thread, so never while a voice speaks

    def _release_unused(self):
        used = self.__dict__.setdefault("_voices_loaded", {})
        keep = {self.__profile, self._secondary_profile()}
        now = time.monotonic()
        for v in [v for v in used if v not in keep]:
            if now - used[v] >= self.VOICE_KEPT:
                del used[v]
                self.__lib.RHVoice_release_voice(self.__tts_engine, v.encode("utf-8"))
        if any(v not in keep for v in used):
            self._release_later()

    def _warm(self, *voices):
        """Gets voices ready before their first word; with none named, the two in use, once NVDA has applied its settings."""
        player = self.__player
        if voices and not self._settled.is_set():
            return                                    # the start's own warm-up sees to them

        def job(voices=voices):
            if not voices:
                self._settled.wait(0.5)
                voices = [v for v in (self.__profile, self._secondary_profile()) if v]
            for n, v in enumerate(voices):
                if self.__cancel_flag.is_set():
                    break
                if n:                                 # the secondary voice: behind anything already waiting to be said
                    self._warm(*voices[n:])
                    break
                if v not in (self.__profile, self._secondary_profile()) or v in self.__dict__.get("_voices_loaded", {}):
                    continue                          # another was chosen meanwhile, or it is ready
                began = time.time()
                if self._is_neural(v):
                    try:
                        host = self._ext(v).host(v)
                        with host.lock:
                            host.ensure()                    # loads the model and vocoder (or voice) before the first word
                        if _PROFILE:
                            _prof("%s made ready in %.0f ms" % (v, 1000 * (time.time() - began)))
                    except Exception:
                        log.debugWarning("Fasih: neural voice %s could not start" % v, exc_info=True)
                    continue
                player.mute = True
                try:
                    lang = self.__voice_languages.get(v, "ar")
                    self._voice_in_use(v)
                    text = "<speak>%s</speak>" % ("\u0644\u0627" if lang.startswith("ar") else "a")
                    task = SpeakText(self.__lib, self.__tts_engine, text, self.__cancel_flag, player)
                    task.final = False
                    task.set_voice_profile(v)
                    task()
                    if _PROFILE:
                        _prof("%s made ready in %.0f ms" % (v, 1000 * (time.time() - began)))
                except Exception:
                    log.debugWarning("Fasih: warm-up of %s failed" % v, exc_info=True)
                finally:
                    player.mute = False
        self.__tts_queue.put(job)

    def _get_language(self):
        if self.__profile and self.__profile.startswith(_EXT_PREFIXES):
            return self._own_rules(self.__profile) or "ar"
        return self.__voice_languages[self.__profile.split("+")[0]]

    def _get_rate(self):
        return self.__rate

    def _set_rate(self, rate):
        self.__rate = self.clamp(rate)

    def _get_pitch(self):
        return self.__pitch

    def _set_pitch(self, pitch):
        self.__pitch = self.clamp(pitch)

    def _get_volume(self):
        return self.__volume

    def _set_volume(self, volume):
        self.__volume = self.clamp(volume)

    def _get_voice(self):
        return self.__profile

    def _set_voice(self, voice):
        voice = voice.split("+")[0]          # profiles saved by earlier builds, e.g. "Jamal+SLT"
        # 2.23: the first voice set after the start (NVDA's saved one) gives way to a remembered voice that is back
        if not getattr(self, "_voice_restored", False) and not self._standalone:
            self._voice_restored = True
            w = _wanted_get("primary")
            if w and w != voice and (w in self.__profiles or self._is_neural(w)):
                log.info("Fasih: %s is installed again and is used instead of %s" % (w, voice))
                voice = w
        if voice and (voice in self.__profiles or self._is_neural(voice)):
            if not self._standalone:
                _wanted_set("primary", None)          # a voice that is installed: nothing to bring back
        elif voice and not self._standalone:
            _wanted_set("primary", voice)
        if self._is_neural(voice) and not self._own_rules(voice) and any(
                v == voice and lang != "ar" for v, _l, lang in self._neural_voices()):
            # an English neural voice reads text in other languages, as the secondary voice; Arabic is never read with it
            log.debugWarning("Fasih: %s is a secondary voice, not Fasih's voice; keeping %s" % (voice, self.__profile))
        elif self._is_neural(voice):
            changed = voice != self.__profile
            self.__profile = voice
            if changed:
                self._warm(voice)
        elif voice in self.__profiles and voice not in self._arabic_voices() and self._arabic_voices():
            # an English or French voice (Bdl, Arthur, Gilles Premium...) reads text in other languages; Arabic is never
            # read with it, even when it was saved as the voice (Download voices offered that before)
            log.debugWarning("Fasih: %s is a voice for other languages, not Fasih's voice; keeping %s" % (voice, self.__profile))
        elif voice in self.__profiles:
            changed = voice != self.__profile
            self.__profile = voice
            if changed:
                self._warm(voice)
        elif voice:
            # 2.2: any saved voice that is not installed (removed, a failed install, a disabled pack; or a 1.2 voice that
            # is now a download): speak with the voice in use and let the Fasih menu say once which one that is
            _note_missing_voice(voice, self.__profile, "moved" if voice in _MOVED_TO_PACKS else "primary")

    def _get_rateBoost(self):
        return self.__rate_boost

    def _set_rateBoost(self, flag):
        self.__rate_boost = flag

