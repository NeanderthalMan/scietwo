#!/usr/bin/env bash
# Rebuild examples/lenr-sim/LENR-workpackage-analysis.pdf:
#   Part 1 = plain.py's plain-language summary, Part 2 = technical.pdf (unchanged).
# technical.pdf is the technical report as merged in PR #11. Its source (build.py,
# charts.py and their data) lives outside the repo, in ~/scietwo-runs/lenr-analysis-src/
# on the machine that wrote it; to change Part 2, rebuild it there and replace technical.pdf.
# Needs: python3 with matplotlib, Google Chrome or Chromium, ghostscript.
set -euo pipefail
cd "$(dirname "$0")"
python3 plain.py
CHROME=${CHROME:-$(command -v google-chrome || command -v chromium || echo "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")}
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$PWD/plain.pdf" "file://$PWD/plain.html" 2>/dev/null
gs -q -dBATCH -dNOPAUSE -sDEVICE=pdfwrite -o ../../LENR-workpackage-analysis.pdf plain.pdf technical.pdf
rm -f plain.pdf
echo "wrote examples/lenr-sim/LENR-workpackage-analysis.pdf"
