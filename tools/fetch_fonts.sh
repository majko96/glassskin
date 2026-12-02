#!/bin/bash
# Downloads the source fonts used by tools/generate_assets.py into tools/fonts-src/ (not committed)
# and (re)creates the static Roboto instances shipped in GlassSkin/fonts/.
#
#   tools/fetch_fonts.sh        (requires .venv with fonttools: .venv/bin/pip install pillow fonttools)
set -euo pipefail
cd "$(dirname "$0")/.."
SRC=tools/fonts-src
mkdir -p "$SRC" GlassSkin/fonts

MS="https://github.com/google/material-design-icons/raw/master/variablefont"
curl -sfL -o "$SRC/MaterialSymbolsRounded.ttf"        "$MS/MaterialSymbolsRounded%5BFILL,GRAD,opsz,wght%5D.ttf"
curl -sfL -o "$SRC/MaterialSymbolsRounded.codepoints" "$MS/MaterialSymbolsRounded%5BFILL,GRAD,opsz,wght%5D.codepoints"
curl -sfL -o "$SRC/Roboto-VF.ttf"  "https://github.com/google/fonts/raw/main/ofl/roboto/Roboto%5Bwdth,wght%5D.ttf"
curl -sfL -o GlassSkin/fonts/OFL-Roboto.txt "https://github.com/google/fonts/raw/main/ofl/roboto/OFL.txt"

for w in 300:Light 400:Regular 500:Medium 700:Bold; do
    .venv/bin/fonttools varLib.instancer -q "$SRC/Roboto-VF.ttf" "wght=${w%%:*}" wdth=100 \
        -o "GlassSkin/fonts/Roboto-${w##*:}.ttf" --static
done
echo "fonts ready in $SRC and GlassSkin/fonts"
