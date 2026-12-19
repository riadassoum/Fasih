"""Speech-sequence helpers for neural and Phonon voices, free of any NVDA import so they can be tested on their own.

NVDA marks a raised pitch (capitals, for one) with PitchCommand items inside the speech sequence. A neural or Phonon
voice synthesises one text piece per call with a single pitch, so the sequence has to be cut where the pitch changes."""

PITCH_MIN, PITCH_MAX = 0, 100


def _pitch_after(command, current):
    """The pitch in force after a PitchCommand, on the driver's 0..100 scale.

    NVDA works the new value out itself (`newValue`: the synth's own pitch times the command's multiplier plus its
    offset) and a reset command comes back as the synth's own pitch. A command without it falls back to scaling
    the pitch in force by `multiplier`, and one whose values cannot be read leaves the pitch in force."""
    # newValue and multiplier read NVDA's synth and its config from the speech thread; during teardown or with a
    # missing config key they raise (a KeyError, which getattr does not catch), and an exception here would stall the
    # speech queue
    try:
        value = command.newValue
    except Exception:
        value = None
    if value is None:
        try:
            value = current * (getattr(command, "multiplier", None) or 1)
        except Exception:
            value = current
    return max(PITCH_MIN, min(PITCH_MAX, int(value)))


def split_by_pitch(items, base_pitch):
    """Group a speech sequence into runs that share one pitch.

    Returns a list of (pitch, items) in order. A PitchCommand (recognised by its class name, so NVDA need not be
    importable) starts a new run and is not kept in it; strings, index commands and every other command stay in
    the run they were met in, in order. A run with nothing in it is left out, so two commands in a row cost
    nothing and an unchanged sequence comes back as one run."""
    runs = []
    pitch = base_pitch
    current = []
    for item in items:
        if type(item).__name__ == "PitchCommand":
            new = _pitch_after(item, pitch)
            if new != pitch:
                if current:
                    runs.append((pitch, current))
                    current = []
                pitch = new
            continue
        current.append(item)
    if current:
        runs.append((pitch, current))
    return runs
