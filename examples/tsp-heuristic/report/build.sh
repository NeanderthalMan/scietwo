#!/usr/bin/env bash
# Rebuild examples/tsp-heuristic/TSP-plain-summary.pdf from plain.py.
# Needs: python3 with matplotlib, Google Chrome or Chromium.
set -euo pipefail
cd "$(dirname "$0")"
python3 plain.py
CHROME=${CHROME:-$(command -v google-chrome || command -v chromium || echo "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")}
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$PWD/../TSP-plain-summary.pdf" "file://$PWD/plain.html" 2>/dev/null
echo "wrote examples/tsp-heuristic/TSP-plain-summary.pdf"
