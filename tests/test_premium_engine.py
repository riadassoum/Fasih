"""3.1: the premium engine and the add-on agree on the version of a learned join network.  run: python3 tests/test_premium_engine.py"""
import os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
core = open(os.path.join(REPO, "unit", "src", "us_core.cpp"), encoding="utf-8").read()
addon = open(os.path.join(REPO, "addon_src", "globalPlugins", "fasihVoices.py"), encoding="utf-8").read()
a = re.search(r"const uint32_t VERSION=(\d+);", core).group(1)
b = re.search(r"^JOIN_NET_VERSION = (\d+)", addon, re.M).group(1)
ok = a == b and core.index("restore_pitch();        //") < core.index("build_index();\n    {")
print("ok   network versions agree, and the pitch is restored before the index is built" if ok else "FAIL versions %s and %s" % (a, b))
sys.exit(0 if ok else 1)
