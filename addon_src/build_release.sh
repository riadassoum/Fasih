#!/bin/bash
# Build the NVDA add-on from this repository alone (a clean checkout is enough).
# usage: addon_src/build_release.sh VERSION [OUT.nvda-addon]
# Needs only bash, python3 and zip. Retraining the voices is a separate process (see BUILD-NOTES.md).
set -euo pipefail
VER=${1:?version}
REPO=$(cd "$(dirname "$0")/.." && pwd)
# 2.23: a release number must be the changelog's newest heading, or the build stops (CI's "ci" builds are not checked)
if [[ "$VER" =~ ^[0-9]+(\.[0-9]+)*$ ]]; then
  TOP=$(grep -m1 '^## ' "$REPO/CHANGELOG.md" | sed 's/^## *//; s/ .*//')
  if [ "$TOP" != "$VER" ]; then echo "version $VER is not the changelog's newest heading ($TOP)" >&2; exit 1; fi
fi
OUT=$(realpath -m "${2:-$REPO/Fasih-$VER.nvda-addon}")
mkdir -p "$(dirname "$OUT")"
HERE=$REPO/addon_src; T=$REPO/third_party
B=$(mktemp -d); D=$B/synthDrivers/fasih
trap 'rm -rf "$B"' EXIT
mkdir -p "$D/lib/x64" "$D/data/languages" "$D/data/voices" "$D/data/variants" "$D/arabic/lib/vowelizers"

# driver: RHVoice's official NVDA driver, patched for Fasih
cp "$HERE/synthDrivers/fasih/__init__.py" "$D/__init__.py"
cp "$HERE/arabic_pipeline.py" "$HERE/loudness.py" "$REPO/scripts/fr_prep.py" "$REPO/scripts/fr_h_aspire.txt" "$REPO/scripts/en_prep.py" "$REPO/scripts/de_prep.py" "$REPO/scripts/nb_prep.py" "$REPO/scripts/tr_prep.py" "$REPO/scripts/en_homographs.py" "$REPO/tools/lexicons/en_homographs.tsv" "$REPO/scripts/en_homograph_model.tsv" "$D/"
cp -r "$HERE/locale" "$B/"
# 2.22: the licences of Fasih and of the work it carries (licenses/THIRD-PARTY.md lists them)
mkdir -p "$B/licenses"; cp "$REPO"/licenses/*.txt "$REPO"/licenses/*.md "$B/licenses/"; cp "$REPO/LICENSE" "$B/licenses/LICENSE"
# Tools > Fasih > Download voices (catalogue of RHVoice Voice Manager, by Alexander Linkov)
mkdir -p "$B/globalPlugins"; cp "$HERE/globalPlugins/fasihVoices.py" "$B/globalPlugins/"
# 2.1: Tools > Fasih > Train a voice: the window, the job runner, the training steps, the training scripts in the repository's
# layout (trainer/code), and the Windows tools (trainer/bin); the engine and the languages are the add-on's own
mkdir -p "$B/trainer/bin" "$B/trainer/code/scripts" "$B/trainer/code/tools" "$B/trainer/code/unit" "$B/trainer/code/engine" "$B/trainer/code/addon_src"
cp "$HERE"/trainer/fasih_trainer.py "$HERE"/trainer/corpus_scan.py "$HERE"/trainer/job.py "$HERE"/trainer/pipeline_py.py "$HERE"/trainer/pack_members.py "$HERE"/trainer/runtime.json "$B/trainer/"
cp "$HERE"/trainer/pack_members.py "$B/trainer/code/tools/"
cp "$T"/trainer-win-x64/*.exe "$B/trainer/bin/"
cp "$REPO"/scripts/*.py "$REPO/scripts/fr_h_aspire.txt" "$REPO/tools/lexicons/en_homographs.tsv" "$REPO/scripts/en_homograph_model.tsv" "$B/trainer/code/scripts/"
cp "$REPO"/tools/eval_voice.py "$REPO"/tools/ms_estimate.py "$REPO"/tools/make_packs.py "$B/trainer/code/tools/"
cp "$REPO"/unit/build_units.py "$REPO"/unit/build_models.py "$REPO"/unit/compact_voice.py "$REPO"/unit/prune_voice.py "$REPO"/unit/prune_audio.py "$REPO"/unit/vq_units.py "$B/trainer/code/unit/"
cp "$REPO/engine/bpf.txt" "$B/trainer/code/engine/"; cp "$HERE/mkpatch.py" "$B/trainer/code/addon_src/"
rm -f "$B"/trainer/code/scripts/fetch_*.py
# 2.1: Tools > Fasih > Fasih voices in other programs: the SAPI5 voice (fasih_sapi_x64/x86.dll, built by sapi/src/build.sh),
# the speech host it starts, and the setup
mkdir -p "$B/sapi"; cp "$HERE"/sapi/fasih_sapi_x64.dll "$HERE"/sapi/fasih_sapi_x86.dll "$HERE"/sapi/fasih_sapi_host.py "$HERE"/sapi/fasih_sapi_setup.py "$HERE"/sapi/fasih_sapi_elevated.py "$B/sapi/"
cp "$HERE/installTasks.py" "$B/"     # 3.2: NVDA runs only a file of this name
# 2.23: voice samples are no longer shipped: Listen plays each voice's sample from voices.json (sampleUrl), cached once
mkdir -p "$B/doc/en" "$B/doc/ar" "$B/doc/fr"         # help pages generated from the READMEs, so they never fall behind
python3 "$REPO/tools/md2html.py" "$REPO/README.md" "$B/doc/en/readme.html" en
python3 "$REPO/tools/md2html.py" "$HERE/doc/ar/readme.md" "$B/doc/ar/readme.html" ar
python3 "$REPO/tools/md2html.py" "$HERE/doc/fr/readme.md" "$B/doc/fr/readme.html" fr
cp "$T/rhvoice-win-x64/RHVoice.dll" "$T/rhvoice-win-x64/libRHVoice_core.dll" "$D/lib/x64/"
cp "$T/audio-win-x64/fasih_audio.dll" "$REPO/licenses/shine-LGPL-2.0.txt" "$D/lib/x64/"     # 2.2: MP3 and Opus for Convert text to audio (addon_src/audio/src/build.sh)
cp "$HERE"/synthDrivers/fasih/audio_out.py "$HERE"/synthDrivers/fasih/convert.py "$HERE"/synthDrivers/fasih/book_text.py "$HERE"/synthDrivers/fasih/neural.py "$HERE"/synthDrivers/fasih/cadence.py "$HERE"/synthDrivers/fasih/neural_items.py "$HERE"/synthDrivers/fasih/symbol_names.py "$D/"
# 2.2: neural voices are an optional download (Fasih menu > Neural voices); only their runner ships (neural_host/neural_host.c)
cp "$HERE/neural_host/neural_host.exe" "$D/"
# 2.23: Phonon voices are an optional download too (Fasih menu > Phonon voices); only their runner ships
# (phonon_host/phonon_host.c), with the measures of Fasih's own voices that each Phonon voice is matched to
cp "$HERE/synthDrivers/fasih/rhvoice_loudness.json" "$D/"      # 3.2: RHVoice's own voices as loud as Fasih's
cp "$HERE/synthDrivers/fasih/phonon.py" "$HERE/synthDrivers/fasih/phonon_reference.json" "$HERE/phonon_host/phonon_host.exe" "$D/"
# 3.2: Tiny-voca voices are an optional download too (Fasih menu > Tiny-voca voices); what ships is their runner
# (tiny_host/tiny_host.c), the text rules, and the list of the models Fasih was tested with
cp "$HERE/synthDrivers/fasih/tinyvoca.py" "$HERE/synthDrivers/fasih/tinyvoca_text.py" "$HERE/synthDrivers/fasih/tinyvoca_catalog.json" "$HERE/synthDrivers/fasih/tinyvoca_zh.json" "$HERE/synthDrivers/fasih/tinyvoca_dialects.json" "$HERE/synthDrivers/fasih/tinyvoca_arz.dat" "$HERE/synthDrivers/fasih/tinyvoca_msa.dat" "$HERE/synthDrivers/fasih/tinyvoca_apc.dat" "$HERE/tiny_host/tiny_host.exe" "$D/"

# languages and voices
cp -r "$REPO/lang/Arabic" "$D/data/languages/"
cp -r "$REPO/lang_fr/French" "$D/data/languages/"
cp -r "$REPO/lang_en_gb/EnglishGB" "$D/data/languages/"   # British English (RP), for Arthur and other British voices
# 2.1: the bilingual Arabic + English language, for bilingual voices (trained with the trainer, or Bassam)
cp -r "$REPO/lang/ArabicEnglish" "$D/data/languages/"
mkdir -p "$D/data/languages/English"; cp -r "$T/rhvoice-english/." "$D/data/languages/English/"
# 2.23: the bilingual voices' English dictionary is the English voices' own, byte for byte: carried once, and Fasih
# writes the bilingual copy the first time it starts (as it does the voices' working files)
for f in cmulex.fst cmulex.lts; do
  cmp -s "$D/data/languages/English/$f" "$D/data/languages/ArabicEnglish/en/$f" && rm "$D/data/languages/ArabicEnglish/en/$f"
done
cp "$REPO/lang/English/pitch-mod.dt" "$D/data/languages/English/"   # Fasih's question and exclamation intonation (lang/build_pitch_mod.sh)
# the add-on carries the core voices; the others are voice packs (tools/make_packs.py) that
# Tools > Fasih > Download voices installs. FASIH_ALL=1 puts every voice in the add-on.
CORE=${FASIH_CORE:-Riad Aseel Elise}
for V in "$REPO"/voices/*/; do
  VN=$(basename "$V")
  if [ -z "${FASIH_ALL:-}" ]; then case " $CORE " in *" $VN "*) ;; *) continue;; esac; fi
  mkdir -p "$D/data/voices/$VN/24000" "$D/data/variants/$VN"
  cp "$V/voice.info" "$V/voice.params" "$D/data/voices/$VN/"
  cp "$V/24000/bpf.txt" "$D/data/voices/$VN/24000/"
  cp "$V"/variants/* "$D/data/variants/$VN/"
  # Sharpening variants double the add-on's size: left out unless FASIH_SHARP=1 (they stay in the repository)
  [ -n "${FASIH_SHARP:-}" ] || rm -f "$D/data/variants/$VN/sharp.patch"
  # 2.23: Breathiness (b6, b12, b20) is made from the base by the driver; each patch is dropped only when the driver's
  # own computation gives exactly the same voice, so a voice it does not match keeps its patch
  python3 - "$HERE/synthDrivers/fasih/__init__.py" "$D/data/variants/$VN" <<'PY'
import re, sys, os, struct
src = open(sys.argv[1], encoding="utf-8").read(); d = sys.argv[2]
ns = {"re": re, "sys": sys}
exec(src[src.index("BREATHINESS_DB = "):src.index("def _write_voice(")], ns)
base = os.path.join(d, "base.data")
if os.path.isfile(base):
    raw = open(base, "rb").read()
    for name, db in ns["BREATHINESS_DB"].items():
        pp = os.path.join(d, name + ".patch")
        if not os.path.isfile(pp):
            continue
        pd = open(pp, "rb").read(); want = bytearray(raw); n = struct.unpack_from("<I", pd, 4)[0]; i = 8
        for _ in range(n):
            off, ln = struct.unpack_from("<QI", pd, i); i += 12; want[off:off + ln] = pd[i:i + ln]; i += ln
        got = bytearray(raw)
        if ns["_breathiness"](got, db) and got == want:
            os.remove(pp)
        else:
            print("kept %s (not computed exactly)" % pp)
PY
  # 2.22: no voice.data: Fasih writes it from variants/base.data when it first starts (the same 11 to 16 MB were shipped twice)
  # modulation postfilter, on by default (the Modulation postfilter setting removes it)
  [ -s "$V/variants/ms_gain.txt" ] && cp "$V/variants/ms_gain.txt" "$D/data/voices/$VN/24000/"
done
mkdir -p "$D/data/voices/Bdl"; cp -r "$T/rhvoice-bdl/." "$D/data/voices/Bdl/"
sed -i 's/^gain=.*/gain=0.5/' "$D/data/voices/Bdl/voice.params"
grep -q '^gain=' "$D/data/voices/Bdl/voice.params" || echo "gain=0.5" >> "$D/data/voices/Bdl/voice.params"
printf 'clarity=50\nbreathiness=b0\nsharpening=0\nrepair=0\nms=1\n' > "$D/data/quality.txt"

# Arabic text pipeline: ClaritySynth modules (Riad Assoum) with Fasih's patches, PBT components
cp "$T"/claritysynth/*.py "$D/arabic/"; cp -r "$T/claritysynth/lib_pure" "$D/arabic/"
cp "$REPO/scripts/ar_prep.py" "$REPO/scripts/quran_prep.py" "$D/arabic/"; touch "$D/arabic/__init__.py"
cp "$HERE"/arabic/*.py "$HERE"/arabic/ar_fixed.tsv "$HERE"/arabic/ar_pauses.json "$D/arabic/"      # Fasih's versions of ClaritySynth's diacritizer and letter-to-sound modules
cp -r "$HERE/pbt" "$D/pbt"; touch "$D/pbt/__init__.py"

# Rawi diacritizer: separate helper process (Fasih's native engine, rawi_host/rawi_native.c, no onnxruntime) + weights
cp "$HERE/rawi_host/rawi.dll" "$HERE/rawi_host/rawi_host.exe" "$D/arabic/lib/"     # 3.1.2: the library NVDA loads; the program is for when it cannot
# second diacritizer: Barq, PlanetBlindTech's tashkeel engine (in process, one DLL + one model)
mkdir -p "$D/arabic/lib/tashkeel_engine"
cp "$T/tashkeel_engine/bin/tashkeel_engine.dll" "$T/tashkeel_engine/bin/tashkeel_engine_base.dll" "$T/tashkeel_engine/models/tashkeel_engine.tash" "$D/arabic/lib/tashkeel_engine/"
cp "$T/rawi/rawi_fasih.rawn" "$T/rawi/vocab.json" "$D/arabic/lib/vowelizers/"   # Rawi's weights for the native engine

cp "$REPO/README.md" "$B/"
# the native files carry no folder names of the computer they were built on
python3 - "$REPO" "$B" <<'PY'
import os, sys
repo, root = sys.argv[1].encode(), sys.argv[2]
for d, _, fs in os.walk(root):
    for f in fs:
        if f.lower().endswith((".dll", ".exe")):
            p = os.path.join(d, f); b = open(p, "rb").read()
            if repo in b:
                open(p, "wb").write(b.replace(repo, b"/fasih".ljust(len(repo), b"_")[:len(repo)]))
PY
python3 "$REPO/tools/release_manifest.py" "$B"     # 2.2: the identity of every native file in this add-on
find "$B" -name "__pycache__" -prune -exec rm -rf {} +
VOICES=$(for v in "$D"/data/voices/*/; do if grep -q '^language=Arabic' "$v/voice.info"; then basename "$v"; fi; done | paste -sd, - | sed 's/,/, /g')
cat > "$B/manifest.ini" <<EOF
name = fasih
summary = "Fasih (فصيح): Arabic text-to-speech"
description = """Fasih (فصيح): Arabic text-to-speech for NVDA and other Windows programs, built on the RHVoice engine. It comes with $VOICES, Elise (French) and BDL (English); more voices download from Tools > Fasih > Download voices: compact and premium Arabic voices (premium ones are real recorded speech), bilingual Arabic-English voices, English and French voices, and optional neural voices. Diacritization by Rawi, Barq (PlanetBlindTech) or both, a voice trainer, text-to-audio conversion, and German, Norwegian and Turkish reading rules for community voices."""
author = "Riad Assoum"
url = https://github.com/riadassoum/Fasih
version = $VER
minimumNVDAVersion = 2026.1
lastTestedNVDAVersion = 2027.1
docFileName = readme.html
EOF
rm -f "$OUT"; (cd "$B" && zip -qr "$OUT" .)
python3 -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); bad=z.testzip(); print(len(z.namelist()),'files', 'zip OK' if bad is None else 'DAMAGED: '+bad); sys.exit(bad is not None)" "$OUT"
ls -la "$OUT"
