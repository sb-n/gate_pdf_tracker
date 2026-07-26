#!/usr/bin/env bash
# Build a standalone executable for Linux or macOS.
# Run this ON the machine/OS you want the executable for -- PyInstaller
# does not cross-compile (a build done on Linux only runs on Linux, etc).
# For an automated build of all 3 platforms at once, see
# .github/workflows/release.yml instead.
set -e
cd "$(dirname "$0")"

pip install -r requirements.txt --break-system-packages 2>/dev/null || pip install -r requirements.txt
pip install -r requirements-build.txt --break-system-packages 2>/dev/null || pip install -r requirements-build.txt

rm -rf build dist GATE_PYQ_Viewer.spec

if [ "$(uname)" = "Darwin" ]; then
    pyinstaller --windowed --name GATE_PYQ_Viewer --icon assets/icon.icns main.py
    echo ""
    echo "Done. App bundle is at dist/GATE_PYQ_Viewer.app"
else
    pyinstaller --onefile --windowed --name GATE_PYQ_Viewer --icon assets/icon.png main.py
    echo ""
    echo "Done. Executable is at dist/GATE_PYQ_Viewer"
fi
