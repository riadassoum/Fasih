"""split_by_pitch: a speech sequence cut into runs of one pitch (capitals on neural voices). No NVDA needed."""
import importlib.util, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRV = os.path.join(os.path.dirname(HERE), "addon_src", "synthDrivers", "fasih")
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra)))
    fails += not ok


spec = importlib.util.spec_from_file_location("fasih_neural_items_test", os.path.join(DRV, "neural_items.py"))
ni = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ni)


class IndexCommand:
    def __init__(self, index):
        self.index = index


class PitchCommand:
    """Named like NVDA's; newValue is what NVDA computes (synth pitch * multiplier + offset)."""
    def __init__(self, new_value):
        self.newValue = new_value


class OtherCommand:
    pass


i1, i2 = IndexCommand(1), IndexCommand(2)
check("no_pitch_one_run", ni.split_by_pitch(["a", i1, "b"], 50) == [(50, ["a", i1, "b"])])

runs = ni.split_by_pitch(["x ", PitchCommand(80), "A", PitchCommand(50), " y"], 50)
check("capital_raised", runs == [(50, ["x "]), (80, ["A"]), (50, [" y"])], runs)

runs = ni.split_by_pitch(["x ", PitchCommand(80), "A", i1, "B", PitchCommand(50), i2], 50)
check("index_stays_in_run", runs == [(50, ["x "]), (80, ["A", i1, "B"]), (50, [i2])], runs)

check("empty_sequence", ni.split_by_pitch([], 50) == [])
check("leading_command_no_empty_run", ni.split_by_pitch([PitchCommand(70), "a"], 50) == [(70, ["a"])])
check("same_pitch_not_split", ni.split_by_pitch(["a", PitchCommand(50), "b"], 50) == [(50, ["a", "b"])])
check("clamped", ni.split_by_pitch([PitchCommand(250), "a", PitchCommand(-20), "b"], 50) == [(100, ["a"]), (0, ["b"])])

other = OtherCommand()
check("other_commands_pass_through", ni.split_by_pitch(["a", other, PitchCommand(60), "b"], 50) == [(50, ["a", other]), (60, ["b"])])

# a command that only carries a multiplier scales the pitch in force
class PitchCommand2(PitchCommand):
    pass


PitchCommand2.__name__ = "PitchCommand"
m = PitchCommand2(0)
del m.newValue
m.multiplier = 1.5
check("multiplier_only", ni.split_by_pitch([m, "a"], 40) == [(60, ["a"])])

for exc in (AttributeError, KeyError):
    class Raising:
        multiplier = 2

        @property
        def newValue(self):
            raise exc("no synth")
    Raising.__name__ = "PitchCommand"
    try:
        r = ni.split_by_pitch(["a", Raising(), "b"], 30)
    except Exception as e:
        r = repr(e)
    check("newValue_raises_%s_falls_back" % exc.__name__, r == [(30, ["a"]), (60, ["b"])], r)

class NoMult:
    @property
    def newValue(self):
        raise KeyError("pitch")
NoMult.__name__ = "PitchCommand"
check("newValue_raises_no_multiplier_keeps_pitch", ni.split_by_pitch(["a", NoMult(), "b"], 30) == [(30, ["a", "b"])])

# in NVDA, multiplier reads the same config as newValue and raises the same KeyError, which getattr does not catch
class BothRaise:
    @property
    def newValue(self):
        raise KeyError("pitch")

    @property
    def multiplier(self):
        raise KeyError("capPitchChange")
BothRaise.__name__ = "PitchCommand"
try:
    r = ni.split_by_pitch(["a", BothRaise(), "b"], 30)
except Exception as e:
    r = repr(e)
check("newValue_and_multiplier_raise_keeps_pitch", r == [(30, ["a", "b"])], r)

print("\n%d failure(s)" % fails)
if __name__ == "__main__":     # pytest can import the file without it exiting
    sys.exit(1 if fails else 0)
