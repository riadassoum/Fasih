"""3.1.2: the vocoder's own exp, log and exp*(cos, sin) agree with the C library's to the last digits, and the silence at
the start of a message is passed over without changing what follows.  run: python3 tests/test_fastmath.py (needs g++)"""
import os, shutil, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.join(REPO, "engine", "world")
cc = shutil.which("g++") or shutil.which("clang++")
if not cc: print("skipped (no C++ compiler)"); sys.exit(0)
d = tempfile.mkdtemp(); src = os.path.join(d, "t.cpp")
open(src, "w").write(r'''
#include "world/fastmath.h"
#include "world/synthesisrealtime.h"
#include <cstdio>
#include <cmath>
#include <random>
#include <vector>
#include <algorithm>
static std::vector<double> run(int silent) {      // 40 frames, the first ones next to silence; `silent` of them passed over
  const int fs = 24000, fp = 120, fft = 1024, nb = fft / 2 + 1; WorldSynthesizer s; InitializeSynthesizer(fs, 5.0, fft, fp, 4096, &s);
  static double sp[40][nb], ap[40][nb]; static double *S[40], *A[40]; double f0[1]; std::vector<double> o;
  for (int t = 0; t < 40; ++t) for (int k = 0; k < nb; ++k) { sp[t][k] = t < 12 ? 1e-20 : 1e6 / (1 + k); ap[t][k] = 0.3; }
  s.silent_until = silent * fp;
  for (int t = 0; t < 40; ++t) { f0[0] = t < 14 ? 0 : 120; S[t] = sp[t]; A[t] = ap[t]; AddParameters(f0, 1, &S[t], &A[t], &s); while (Synthesis2(&s)) o.insert(o.end(), s.buffer, s.buffer + fp); }
  DestroySynthesizer(&s); return o;
}
int main() {
  std::mt19937_64 g(1); std::uniform_real_distribution<double> u(-60, 60), v(-300, 300); double e = 0, l = 0, p = 0; const int N = 513;
  std::vector<double> x(N), y(N); static double a[N][2], b[N][2];
  for (int t = 0; t < 2000; ++t) {
    for (auto& q : x) q = u(g); fasih_math::exp_array(x.data(), 1, y.data(), N); for (int i = 0; i < N; ++i) e = std::max(e, std::fabs(y[i] / std::exp(x[i]) - 1));
    for (auto& q : x) q = std::exp(v(g)); x[0] = 1; x[1] = std::sqrt(0.5); x[2] = std::sqrt(2.0); fasih_math::half_log_array(x.data(), y.data(), N);
    for (int i = 0; i < N; ++i) l = std::max(l, std::fabs(y[i] - std::log(x[i]) / 2) / std::max(1e-3, std::fabs(std::log(x[i]) / 2)));
    for (int i = 0; i < N; ++i) { a[i][0] = u(g); a[i][1] = v(g); } fasih_math::polar_array(a, 1, b, N);
    for (int i = 0; i < N; ++i) { double r = std::exp(a[i][0]); p = std::max(p, std::max(std::fabs(b[i][0] / r - std::cos(a[i][1])), std::fabs(b[i][1] / r - std::sin(a[i][1])))); }
  }
  std::vector<double> q = run(0), r = run(9); double d = q.size() == r.size() ? 0 : 1e9, m = 0;
  for (size_t i = 0; i < std::min(q.size(), r.size()); ++i) { d = std::max(d, std::fabs(q[i] - r[i])); m = std::max(m, std::fabs(q[i])); }
  std::printf("%g %g %g %g %g\n", e, l, p, d, m);
}
''')
exe = os.path.join(d, "t")
subprocess.run([cc, "-O2", "-std=c++17", "-I" + W, "-o", exe, src] + [os.path.join(W, f) for f in ("common.cpp", "fft.cpp", "matlabfunctions.cpp", "synthesisrealtime.cpp")], check=True)
e, l, p, dif, top = map(float, subprocess.check_output([exe], text=True).split())
fails = 0
for name, ok in (("exp to 1e-15 (%.1e)" % e, e < 1e-15), ("log to 1e-15 (%.1e)" % l, l < 1e-15), ("exp*(cos, sin) to 1e-15 (%.1e)" % p, p < 1e-15),
                 ("silence passed over: what follows is the same (%.1e of %.1e)" % (dif, top), top > 100 and dif < 1e-6 * top)):
    print(("ok   " if ok else "FAIL ") + name); fails += not ok
print("%d failure(s)" % fails); sys.exit(1 if fails else 0)
