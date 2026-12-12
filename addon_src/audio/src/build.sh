#!/bin/sh
# Builds fasih_audio.dll (Windows x64) and libfasih_audio.so (Linux, for the tests): the MP3 and Opus encoders of
# Tools > Fasih > Convert text to audio. Needs zig 0.13.0 (pip install ziglang==0.13.0), shine (fetched at a fixed
# commit) and Opus (fetched and built by unit/build_engine.sh into build/opus).
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
SHINE="$REPO/build/shine"; SHINE_COMMIT=1fbbe00843feece1166cc06b6599b91c5401edfa
[ -d "$SHINE" ] || git clone -q https://github.com/toots/shine "$SHINE"
git -C "$SHINE" checkout -q "$SHINE_COMMIT"
OPUS="$REPO/build/opus"
[ -f "$OPUS/bwin/libopus.a" ] || { echo "build the Windows engine first (unit/build_engine.sh \"\" windows): it builds Opus"; exit 1; }
SRC="$(ls "$SHINE"/src/lib/*.c | grep -v "kernels_arm\|kernels_x86") $HERE/shine_kernels_stub.c"
python3 -m ziglang cc -target x86_64-windows-gnu -shared -O2 -s -I"$SHINE/src/lib" -I"$OPUS/include" \
  -o "$REPO/third_party/audio-win-x64/fasih_audio.dll" "$HERE/fasih_audio.c" $SRC "$OPUS/bwin/libopus.a"
rm -f "$REPO"/third_party/audio-win-x64/*.lib "$REPO"/third_party/audio-win-x64/*.pdb
if [ -f "$OPUS/bl/libopus.a" ]; then
  mkdir -p "$REPO/build/audio"
  cc -shared -fPIC -O2 -I"$SHINE/src/lib" -I"$OPUS/include" -o "$REPO/build/audio/libfasih_audio.so" "$HERE/fasih_audio.c" $SRC "$OPUS/bl/libopus.a" -lm
fi
