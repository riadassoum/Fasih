#!/bin/bash
# Compile Fasih's intonation rules (pitch-mod-ar.tree: question rise, exclamation peak and fall) into the pitch-mod.dt
# of every language that uses them: Arabic, ArabicEnglish and RHVoice's English (lang/English, copied over
# third_party/rhvoice-english by addon_src/build_release.sh). build_lang.sh and build_bilingual.sh compile the same tree
# as part of a full language build; this script only redoes the pitch rules, and needs nothing but Python 3 and an
# RHVoice checkout (unit/build_engine.sh fetches one; dtree2bin is pure Python).
# usage: lang/build_pitch_mod.sh        (RH=path/to/RHVoice to use another checkout)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
RH=${RH:-$HERE/../build/rhvoice}
[ -f "$RH/src/scripts/general/dtree2bin" ] || { echo "no RHVoice checkout at $RH (set RH)"; exit 1; }
for L in Arabic ArabicEnglish English; do
  mkdir -p "$HERE/$L"
  python3 "$RH/src/scripts/general/dtree2bin" "$HERE/pitch-mod-ar.tree" "$HERE/$L/pitch-mod.dt"
done
