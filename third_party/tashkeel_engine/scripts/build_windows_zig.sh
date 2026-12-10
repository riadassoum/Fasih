#!/bin/sh
# Cross-compile 64-bit Windows barq.dll, barq.lib, and barq.exe from Linux or macOS (zig 0.13: pip install ziglang==0.13.0).
# 2.2: two builds of the library: barq.dll for processors with AVX2 (x86-64-v3) and barq_base.dll for any 64-bit
# processor (x86-64), which Fasih uses when the processor has no AVX2 (the v3 build would stop NVDA there with an
# illegal instruction). Fasih ships them as tashkeel_engine.dll and tashkeel_engine_base.dll: install_fasih copies
# and renames them into bin/ (what addon_src/build_release.sh takes).
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/windows bin
if command -v zig >/dev/null 2>&1; then
  ZIG_CXX="zig c++"
else
  ZIG_CXX="python3 -m ziglang c++"
fi
for v in v3 base; do
  case $v in v3) MARCH=-march=x86_64_v3; SUF="";; base) MARCH=-march=x86_64; SUF=_base;; esac
  $ZIG_CXX -target x86_64-windows-gnu $MARCH -O3 -std=c++17 \
    -DTASHKEEL_EXPORTS -Icpp/include -c cpp/src/diacritizer.cpp -o build/windows/diacritizer$SUF.obj
  $ZIG_CXX -target x86_64-windows-gnu $MARCH -O3 -std=c++17 -shared \
    -DTASHKEEL_EXPORTS -Icpp/include build/windows/diacritizer$SUF.obj cpp/src/c_api.cpp \
    -Wl,--out-implib,build/windows/barq$SUF.lib -o build/windows/barq$SUF.dll
done
$ZIG_CXX -target x86_64-windows-gnu -march=x86_64_v3 -O3 -std=c++17 \
  -Icpp/include build/windows/diacritizer.obj cpp/src/cli.cpp -o build/windows/barq.exe
# install_fasih: the names the add-on loads
cp build/windows/barq.dll bin/tashkeel_engine.dll
cp build/windows/barq_base.dll bin/tashkeel_engine_base.dll
echo "Built Windows: build/windows/barq.dll, barq_base.dll, barq.lib, barq.exe; bin/tashkeel_engine.dll and tashkeel_engine_base.dll"
