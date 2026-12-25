#!/bin/sh
# Builds tiny_host.exe (Windows x64, what the add-on ships) and tiny_host (Linux, for tests) from tiny_host.c
# with zig 0.13.0 (pip install ziglang==0.13.0). onnxruntime is not linked: the host loads the copy the user downloaded.
set -e
cd "$(dirname "$0")"
INC=../../unit/src/ort
python3 -m ziglang cc -target x86_64-windows-gnu -O2 -s -std=c99 -Wall -Wno-unused-result -Wno-unused-function -municode -I$INC -o tiny_host.exe tiny_host.c ../sonic/sonic.c
python3 -m ziglang cc -target x86_64-linux-gnu -O2 -s -std=c99 -Wall -Wno-unused-result -Wno-unused-function -I$INC -o tiny_host tiny_host.c ../sonic/sonic.c -lm -ldl
rm -f tiny_host.pdb tiny_host.lib
ls -la tiny_host.exe tiny_host
