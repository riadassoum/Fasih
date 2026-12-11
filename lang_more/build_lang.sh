#!/bin/bash
# build_lang.sh LANG [OUT]: build Fasih's data-only RHVoice language LANG (de, nb or tr) into OUT
# (default lang_more/<Name>). The lexicon sources are fetched once into build/lexsrc (see README.md here).
# RH: an RHVoice source checkout (unit/build_engine.sh fetches one into build/rhvoice).
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/.." && pwd)
RH=${RH:-$REPO/build/rhvoice}
CODE=$1; [ -n "$CODE" ] || { echo "usage: build_lang.sh de|nb|tr [OUT]"; exit 2; }
SRC=${LEXSRC:-$REPO/build/lexsrc}; mkdir -p "$SRC"
get() { [ -s "$SRC/$1" ] || curl -fsSL -o "$SRC/$1" "$2"; }
case $CODE in
  de) get de.txt https://raw.githubusercontent.com/open-dict-data/ipa-dict/master/data/de.txt
      get deu.tsv https://raw.githubusercontent.com/CUNY-CL/wikipron/master/data/scrape/tsv/deu_latn_broad.tsv ;;
  nb) if [ ! -s "$SRC/nb_uttale_leksika/e_written_pronunciation_lexicon.csv" ]; then
        curl -fsSL -o "$SRC/nb_uttale_leksika.zip" https://www.nb.no/sbfil/uttaleleksikon/nb_uttale_leksika.zip
        (cd "$SRC" && unzip -o -q nb_uttale_leksika.zip nb_uttale_leksika/e_written_pronunciation_lexicon.csv && rm nb_uttale_leksika.zip)
      fi ;;
  tr) get tur.tsv https://raw.githubusercontent.com/CUNY-CL/wikipron/master/data/scrape/tsv/tur_latn_broad.tsv ;;
  *) echo "unknown language $CODE"; exit 2 ;;
esac
GEN=$REPO/build/lang_$CODE; rm -rf "$GEN"; mkdir -p "$GEN"
python3 "$HERE/gen.py" "$CODE" "$SRC" "$GEN" $HELDOUT
read NAME C2 C3 MS < "$GEN/lang.txt"
OUT=${2:-$HERE/$NAME}
mkdir -p "$OUT"
cd "$GEN"
# the lexicon (lex.fst) is tried first, then compound splitting against it (compound.txt), then the rules (g2p.fst)
printf 'read att lexicon.att\nminimize net\n' > lex.foma
FILES="lex g2p syl tok downcase gpos spell numbers key msg lseq"
for f in $FILES; do
  rm -f $f.att
  foma -e "source $f.foma" -e "write att $f.att" -s > $f.log 2>&1 || { echo "foma failed: $f"; tail -5 $f.log; exit 1; }
  [ -s $f.att ] || { echo "foma wrote nothing: $f"; tail -5 $f.log; exit 1; }
  [ -n "$NOBIN" ] || python3 "$RH/src/scripts/general/att2bin" $f.att "$OUT/$f.fst"
done
python3 "$RH/src/scripts/general/dtree2bin" phrasing.tree "$OUT/phrasing.dt"
cp phonemes.xml graph.txt "$OUT/"
[ -f compound.txt ] && cp compound.txt "$OUT/"
cp labelling.xml "$OUT/labelling.xml"
printf 'name=%s\ndata_only=true\nformat=1\nrevision=1\n' "$NAME" > "$OUT/language.info"
printf 'language2=%s\nlanguage3=%s\nms_id=%s\n' "$C2" "$C3" "$MS" > "$OUT/locale.info"
printf 'g2p.case=false\n' > "$OUT/language.conf"
echo "built $OUT"; du -sh "$OUT"
