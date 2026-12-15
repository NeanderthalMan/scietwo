#!/usr/bin/env bash
# Rebuild examples/lenr-sim/LENR-workpackage-analysis.pdf from source:
#   Part 1 = plain.py's plain-language summary,
#   Part 2 = technical/ (charts.py + build.py, over technical/data/ and the run directory).
# How the data in technical/data/ were made: ../README.md.
# Needs: python3 with matplotlib, Google Chrome or Chromium, and ghostscript or poppler.
set -euo pipefail
cd "$(dirname "$0")"

find_chrome() {
  [ -n "${CHROME:-}" ] && { echo "$CHROME"; return; }
  for c in google-chrome google-chrome-stable chromium chromium-browser; do
    command -v "$c" >/dev/null 2>&1 && { command -v "$c"; return; }
  done
  for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
           "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
    [ -x "$c" ] && { echo "$c"; return; }
  done
  echo "build.sh: no Chrome or Chromium found; set CHROME=/path/to/chrome" >&2
  exit 1
}
CHROME=$(find_chrome)
print_pdf() {  # <html> <pdf>
  "$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
    --print-to-pdf="$2" "file://$1" 2>/dev/null
  [ -s "$2" ] || { echo "build.sh: Chrome did not write $2" >&2; exit 1; }
}

# Part 2: the technical report.
python3 technical/charts.py >/dev/null
python3 technical/build.py >/dev/null
print_pdf "$PWD/technical/out/LENR-workpackage-analysis.html" "$PWD/technical/out/technical.pdf"

# Part 1: the plain-language summary.
python3 plain.py
print_pdf "$PWD/plain.html" "$PWD/plain.pdf"

OUT=../../LENR-workpackage-analysis.pdf
if command -v gs >/dev/null 2>&1; then
  gs -q -dBATCH -dNOPAUSE -sDEVICE=pdfwrite -o "$OUT" plain.pdf technical/out/technical.pdf
elif command -v pdfunite >/dev/null 2>&1; then
  pdfunite plain.pdf technical/out/technical.pdf "$OUT"
else
  echo "build.sh: need ghostscript (gs) or poppler (pdfunite) to join the parts" >&2; exit 1
fi
rm -f plain.pdf
echo "wrote examples/lenr-sim/LENR-workpackage-analysis.pdf"
