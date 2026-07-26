#!/usr/bin/env bash
# Installs a clickable "GATE PDF Question Tracker" launcher into your
# application menu (and onto your Desktop, if you have one), so you can
# open the app the same way you'd open any other installed program.
#
# Run this once:  ./install_linux_shortcut.sh
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
chmod +x "$DIR/run.sh"

DESKTOP_FILE_CONTENT="[Desktop Entry]
Type=Application
Name=GATE PYQ Viewer
Comment=Track GATE exam prep progress through GATEOverflow PDFs
Exec=$DIR/run.sh
Path=$DIR
Icon=$DIR/assets/icon.png
Terminal=false
Categories=Education;Office;
"

APPS_DIR="$HOME/.local/share/applications"
mkdir -p "$APPS_DIR"
TARGET="$APPS_DIR/gate-pyq-viewer.desktop"
echo "$DESKTOP_FILE_CONTENT" > "$TARGET"
chmod +x "$TARGET"
echo "Installed: $TARGET"
echo "  -> Should now appear in your application menu under Education/Office."

if [ -d "$HOME/Desktop" ]; then
    cp "$TARGET" "$HOME/Desktop/gate-pyq-viewer.desktop"
    chmod +x "$HOME/Desktop/gate-pyq-viewer.desktop"
    # Some file managers (e.g. GNOME Files / Nautilus) require a launcher
    # to be explicitly marked "trusted" before double-click works, rather
    # than just being executable.
    if command -v gio >/dev/null 2>&1; then
        gio set "$HOME/Desktop/gate-pyq-viewer.desktop" "metadata::trusted" true 2>/dev/null || true
    fi
    echo "Also copied a shortcut to: $HOME/Desktop/gate-pyq-viewer.desktop"
    echo "  -> If double-clicking it does nothing the first time, right-click it"
    echo "     and choose 'Allow Launching' (a one-time security prompt in some"
    echo "     file managers), then double-click again."
fi

echo ""
echo "Done."
