#!/usr/bin/env bash
# Installation script for Mem Reduct on Arch Linux

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
APPS_DIR="${HOME}/.local/share/applications"
ICON_DIR="${HOME}/.local/share/icons/hicolor"

echo "Installing Mem Reduct for Arch Linux..."

mkdir -p "$BIN_DIR" "$APPS_DIR" "${ICON_DIR}/scalable/apps"

ln -sf "${SCRIPT_DIR}/memreduct-bin" "${BIN_DIR}/memreduct"
chmod +x "${BIN_DIR}/memreduct"
echo "[OK] Installed executable: ${BIN_DIR}/memreduct"

cp "${SCRIPT_DIR}/memreduct/assets/memreduct.svg" "${ICON_DIR}/scalable/apps/memreduct.svg"
if command -v rsvg-convert >/dev/null 2>&1; then
    for sz in 16 24 32 48 64 128 256 512; do
        mkdir -p "${ICON_DIR}/${sz}x${sz}/apps"
        rsvg-convert -w "$sz" -h "$sz" "${SCRIPT_DIR}/memreduct/assets/memreduct.svg" -o "${ICON_DIR}/${sz}x${sz}/apps/memreduct.png"
    done
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$ICON_DIR" >/dev/null 2>&1 || true
fi
echo "[OK] Installed icon: ${ICON_DIR}/scalable/apps/memreduct.svg"

sed "s|memreduct gui|${BIN_DIR}/memreduct gui|g" "${SCRIPT_DIR}/memreduct.desktop" > "${APPS_DIR}/memreduct.desktop"
chmod +x "${APPS_DIR}/memreduct.desktop"
echo "[OK] Installed desktop launcher: ${APPS_DIR}/memreduct.desktop"

echo ""
echo "Privileged helper setup (optional, avoids password prompts on clean):"
echo "  sudo cp \"${SCRIPT_DIR}/bin/memreduct-helper\" /usr/bin/"
echo "  sudo cp \"${SCRIPT_DIR}/bin/org.arch.memreduct.policy\" /usr/share/polkit-1/actions/"
echo "Or add a sudoers rule:"
echo "  echo \"$(whoami) ALL=(ALL) NOPASSWD: /usr/bin/memreduct-helper\" | sudo tee /etc/sudoers.d/memreduct"
