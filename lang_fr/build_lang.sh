#!/bin/bash
# Build the French data-only RHVoice language into $OUT (default ../French)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
# RH: an RHVoice source checkout (for att2bin and dtree2bin)
RH=${RH:?set RH to an RHVoice source checkout}
OUT=${1:-$HERE/French}
# the pronunciation lexicon: ipa-dict (MIT) corrected and extended from Wiktionary and eSpeak NG by
# tools/lexicons/build_fr_lexicon.py (2.1); the sources are fetched once if they are not there
LEX=${LEX:-$HERE/fr_lexicon.txt}
# 2.2: the lexicon is built again whenever its corrections (fr_extra.tsv) or its builder are newer than it, not only when
# it is missing; the downloaded sources are kept in build/fr_lexsrc so that needs no network the second time
EXTRA=$HERE/../tools/lexicons/fr_extra.tsv; BUILDER=$HERE/../tools/lexicons/build_fr_lexicon.py; LEXIQUE=$HERE/../tools/lexicons/fr_lexique.tsv
if [ ! -s "$LEX" ] || [ "$EXTRA" -nt "$LEX" ] || [ "$LEXIQUE" -nt "$LEX" ] || [ "$BUILDER" -nt "$LEX" ]; then
  SRC=${LEXSRC:-$HERE/../build/fr_lexsrc}; mkdir -p "$SRC"
  [ -s "$SRC/fr_FR.txt" ] || curl -fsSL -o "$SRC/fr_FR.txt" https://raw.githubusercontent.com/open-dict-data/ipa-dict/master/data/fr_FR.txt
  [ -s "$SRC/fra.tsv" ] || curl -fsSL -o "$SRC/fra.tsv" https://raw.githubusercontent.com/CUNY-CL/wikipron/master/data/scrape/tsv/fra_latn_broad.tsv
  python3 "$BUILDER" "$SRC/fr_FR.txt" "$SRC/fra.tsv" "$EXTRA" "$LEX.new"
  mv "$LEX.new" "$LEX"
fi
GEN=$HERE/src
python3 "$HERE/gen_fr.py" "$LEX" "$GEN"
mkdir -p "$OUT"
cd "$GEN"
for f in g2p syl tok downcase gpos spell numbers key msg lseq; do
  rm -f $f.att        # 2.2: never keep an .att from an earlier run, and a failing foma stops the build
  foma -e "source $f.foma" -e "write att $f.att" -s > $f.log 2>&1 || { echo "foma failed: $f"; tail -5 $f.log; exit 1; }
  [ -s $f.att ] || { echo "foma wrote nothing: $f"; tail -5 $f.log; exit 1; }
  python3 "$RH/src/scripts/general/att2bin" $f.att "$OUT/$f.fst"
done
python3 "$RH/src/scripts/general/dtree2bin" phrasing.tree "$OUT/phrasing.dt"
python3 "$RH/src/scripts/general/dtree2bin" dur-mod.tree "$OUT/dur-mod.dt"
cp phonemes.xml "$OUT/"
cp "$HERE/../lang/Arabic/labelling.xml" "$OUT/labelling.xml"
python3 - "$OUT/graph.txt" <<'PY'
import sys
L = "abcdefghijklmnopqrstuvwxyzàâæçèéêëîïñôöùûüÿœ"
V = set("aàâæeéèêëiîïoôöuùûüyÿœ")
with open(sys.argv[1], "w", encoding="utf-8") as f:
    for ch in L + L.upper():
        f.write(f"{ch} {'v' if ch.lower() in V else 'c'}\n")
PY
printf 'name=French\ndata_only=true\nformat=1\nrevision=1\n' > "$OUT/language.info"
printf 'language2=fr\nlanguage3=fra\nms_id=1036\n' > "$OUT/locale.info"
printf 'g2p.case=false\n' > "$OUT/language.conf"
echo "built $OUT"; du -sh "$OUT"
