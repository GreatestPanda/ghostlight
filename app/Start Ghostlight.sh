#!/bin/sh
# For Linux. Needs Python 3.13 or newer with venv, and Tesseract from the package manager (apt install tesseract-ocr).
set -e
cd "$(dirname "$0")"
VENV=../runtime/venv-linux
if [ ! -x "$VENV/bin/python" ]; then
  echo "Setting Ghostlight up. This happens once, and it fetches a few packages from pypi.org."
  python3 -m venv "$VENV"
  sed -n 's/^\([a-z0-9-]*==[0-9.]*\) --hash.*/\1/p' requirements.txt > "$VENV/wanted.txt"
  "$VENV/bin/python" -m pip install --quiet -r "$VENV/wanted.txt"
fi
exec "$VENV/bin/python" -m ghostlight "${1:-start}"
