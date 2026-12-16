#!/usr/bin/env bash
# Rebuild examples/submerged-features/Salmedina-Shoal-protocol-plain-language.pdf from source:
#   Part 1 = plain.py's plain-language account,
#   Part 2 = ../protocol.md, converted word for word by plain.py.
# Needs: python3 with matplotlib and numpy, and Google Chrome or Chromium.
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

python3 plain.py
OUT=../Salmedina-Shoal-protocol-plain-language.pdf
rm -f "$OUT"
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$PWD/$OUT" "file://$PWD/out/plain.html" 2>/dev/null
[ -s "$OUT" ] || { echo "build.sh: Chrome did not write $OUT" >&2; exit 1; }
echo "wrote examples/submerged-features/Salmedina-Shoal-protocol-plain-language.pdf"
