"""Premium voices (2.23): a removed unit is never offered as a candidate, a half-phone with few units of its own context
keeps them all next to the wide sample, and reading the recordings gives the same samples whatever was read before.
Needs a premium voice's data folder (FASIH_TEST_PREMIUM, the folder with units.bin) and the Linux engine build
(unit/bin/miniz.o and Opus in build/opus, or FASIH_OPUS_DIR); without them it says it skips."""
import os, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "unit", "src")
OPUS = os.environ.get("FASIH_OPUS_DIR", os.path.join(REPO, "build", "opus"))
MINIZ = os.path.join(REPO, "unit", "bin", "miniz.o")
VOICE = os.environ.get("FASIH_TEST_PREMIUM", "")
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not extra else "\n     " + str(extra)))
    fails += not ok


need = [os.path.join(VOICE, "units.bin"), MINIZ, os.path.join(OPUS, "bl", "libopus.a")]
if not VOICE or not all(os.path.exists(p) for p in need):
    print("skip: set FASIH_TEST_PREMIUM to a premium voice's data folder and build the Linux engine (unit/build_engine.sh)")
    sys.exit(0)

PROBE = r"""
#include "us_core.hpp"
#include <cstdio>
#include <set>
#include <vector>
using namespace fasih_us;
int main(int c,char** a)
{
  voice v(a[1]); const auto& U=v.units();
  std::set<std::pair<int,int>> ph; for(auto& x: U) ph.insert({x.phone,x.half});
  long removed=0,narrow_both=0,dup=0,lists=0;
  for(auto& p: ph)
    for(int nb=-1;nb<256;++nb)
      {
        auto P=v.candidate_pools(p.first,p.second,nb);
        for(auto* l: {P.exact,P.wide}) if(l){ ++lists; for(auto id: *l) if(U[id].quality==255) ++removed; }
        if(P.exact&&P.wide&&P.exact->size()>=8) ++narrow_both;
        if(P.exact){ std::set<uint32_t> s(P.exact->begin(),P.exact->end()); if(s.size()!=P.exact->size()) ++dup; }
      }
  std::printf("lists %ld %ld %ld %ld\n",lists,removed,narrow_both,dup);
  // three recordings read in turn, then the first again: the samples must not depend on what was read before
  std::vector<uint32_t> ids; for(uint32_t i=0;i<U.size()&&ids.size()<3;i+=U.size()/3+1) if(U[i].quality!=255) ids.push_back(i);
  auto rd=[&](uint32_t id){ const unit& x=U[id]; std::vector<float> o(x.end-x.start); v.read(x.utt,x.start,x.end,o.data()); return o; };
  auto first=rd(ids[0]); for(auto id: ids) rd(id); auto again=rd(ids[0]);
  bool nonzero=false; for(float s: first) if(s!=0) nonzero=true;
  std::printf("read %d %d\n",int(first==again),int(nonzero));
}
"""
tmp = tempfile.mkdtemp()
cpp, exe = os.path.join(tmp, "probe.cpp"), os.path.join(tmp, "probe")
open(cpp, "w").write(PROBE)
cmd = ["g++", "-O2", "-std=c++17", "-DFASIH_US_OPUS", "-I" + SRC, "-I" + os.path.join(OPUS, "include"), "-o", exe, cpp,
       os.path.join(SRC, "us_core.cpp"), os.path.join(SRC, "us_vocoder.cpp"), MINIZ,
       os.path.join(OPUS, "bl", "libopus.a"), "-lm", "-ldl", "-lpthread"]
r = subprocess.run(cmd, capture_output=True, text=True)
check("the probe builds against the engine's sources", r.returncode == 0, r.stderr[-2000:])
if r.returncode == 0:
    out = subprocess.run([exe, VOICE], capture_output=True, text=True, timeout=600)
    vals = {}
    for line in out.stdout.splitlines():
        k, *rest = line.split()
        vals[k] = [int(x) for x in rest]
    lists, removed, narrow_both, dup = vals.get("lists", [0, -1, -1, -1])
    check("the voice has candidate lists", lists > 0, out.stderr[-500:])
    check("no removed unit (pruned or in avoid.txt) is ever offered as a candidate", removed == 0, removed)
    check("a context with 8 or more usable units is not mixed with the wide sample", narrow_both == 0, narrow_both)
    check("no unit is listed twice for one context", dup == 0, dup)
    same, nonzero = vals.get("read", [0, 0])
    check("a recording read again after others gives the same samples (the reused decoder starts clean)", same == 1)
    check("the recordings read are not silent", nonzero == 1)
sys.exit(1 if fails else 0)
