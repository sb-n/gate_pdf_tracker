#!/usr/bin/env bash
# One-click launcher for Linux (and macOS).
#
# Prefers a pre-built executable (dist/GATE_PYQ_Viewer, from build.sh) if
# one exists; otherwise runs straight from source with python3. Either
# way this can be double-clicked from a file manager once marked
# executable, or run from a terminal with ./run.sh.
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

if [ -x "dist/GATE_PYQ_Viewer" ]; then
    exec ./dist/GATE_PYQ_Viewer
fi
if [ -x "dist/GATE_PYQ_Viewer.app/Contents/MacOS/GATE_PYQ_Viewer" ]; then
    exec ./dist/GATE_PYQ_Viewer.app/Contents/MacOS/GATE_PYQ_Viewer
fi

if ! python3 -c "import PySide6, fitz" >/dev/null 2>&1; then
    echo "First run: installing dependencies (PySide6, PyMuPDF)..."
    pip install -r requirements.txt --break-system-packages 2>/dev/null || pip install -r requirements.txt
fi

exec python3 main.py
