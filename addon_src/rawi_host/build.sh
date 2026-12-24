#!/bin/sh
# Builds rawi_host.exe (Windows x64, what the add-on ships) and rawi_host (Linux, for tests) from rawi_native.c with
# zig 0.13.0 (pip install ziglang==0.13.0); no Visual Studio needed. 2.2: the checked-in binary has a recipe.
set -e
cd "$(dirname "$0")"
ZV=$(python3 -m ziglang version)
[ "$ZV" = 0.13.0 ] || { echo "zig $ZV found; rawi_host is built with zig 0.13.0"; exit 1; }
python3 -m ziglang cc -target x86_64-windows-gnu -O2 -s -std=c99 -municode -o rawi_host.exe rawi_native.c
python3 -m ziglang cc -target x86_64-linux-gnu -O2 -s -std=c99 -o rawi_host rawi_native.c -lm -lpthread
# 3.1.2: the same engine as a library NVDA loads
python3 -m ziglang cc -target x86_64-windows-gnu -O2 -s -std=c99 -DRAWI_LIBRARY -shared -o rawi.dll rawi_native.c
python3 -m ziglang cc -target x86_64-linux-gnu -O2 -s -std=c99 -DRAWI_LIBRARY -shared -fPIC -o librawi.so rawi_native.c -lm -lpthread
rm -f rawi_host.pdb rawi_host.lib rawi.pdb rawi.lib
ls -la rawi_host.exe rawi_host rawi.dll librawi.so
