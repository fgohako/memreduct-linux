#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${VERSION:-1.0.0}"
WORK_DIR="${ROOT_DIR}/build/appimage"
APPDIR="${WORK_DIR}/AppDir"
OUT_DIR="${ROOT_DIR}/dist"

PYTHON_STANDALONE_URL="https://github.com/astral-sh/python-build-standalone/releases/download/20241016/cpython-3.12.7+20241016-x86_64-unknown-linux-gnu-install_only.tar.gz"
APPIMAGETOOL_URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"

rm -rf "${APPDIR}"
mkdir -p "${APPDIR}/usr" "${WORK_DIR}" "${OUT_DIR}"

PYTHON_TARBALL="${WORK_DIR}/python-standalone.tar.gz"
if [ ! -f "${PYTHON_TARBALL}" ]; then
    echo "Downloading standalone Python 3.12..."
    curl -fsSL "${PYTHON_STANDALONE_URL}" -o "${PYTHON_TARBALL}"
fi

tar -xzf "${PYTHON_TARBALL}" -C "${APPDIR}/usr" --strip-components=1

"${APPDIR}/usr/bin/python3" -m pip install --no-cache-dir --upgrade pip
"${APPDIR}/usr/bin/python3" -m pip install --no-cache-dir "${ROOT_DIR}"

# Trim unnecessary files from the embedded Python runtime to keep the AppImage small
rm -rf "${APPDIR}/usr/include" "${APPDIR}/usr/lib/python3.12/test" "${APPDIR}/usr/lib/python3.12/idlelib" "${APPDIR}/usr/lib/python3.12/tkinter"
find "${APPDIR}/usr" -type d -name "__pycache__" -prune -exec rm -rf {} +

# Desktop file and icons
mkdir -p "${APPDIR}/usr/share/applications" \
         "${APPDIR}/usr/share/icons/hicolor/scalable/apps" \
         "${APPDIR}/usr/share/icons/hicolor/256x256/apps" \
         "${APPDIR}/usr/share/polkit-1/actions"

cat > "${APPDIR}/memreduct.desktop" << 'EOF'
[Desktop Entry]
Name=Mem Reduct
GenericName=Memory Cleaner
Comment=Monitor system memory and reclaim kernel caches
Exec=memreduct
Icon=memreduct
Terminal=false
Type=Application
Categories=System;Monitor;
Keywords=memory;ram;cleaner;reduct;cache;
StartupNotify=true
StartupWMClass=memreduct
EOF
cp "${APPDIR}/memreduct.desktop" "${APPDIR}/usr/share/applications/memreduct.desktop"

cp "${ROOT_DIR}/memreduct/assets/memreduct.svg" "${APPDIR}/usr/share/icons/hicolor/scalable/apps/memreduct.svg"
if [ -f "${ROOT_DIR}/packaging/icons/256x256/memreduct.png" ]; then
    cp "${ROOT_DIR}/packaging/icons/256x256/memreduct.png" "${APPDIR}/memreduct.png"
else
    rsvg-convert -w 256 -h 256 "${ROOT_DIR}/memreduct/assets/memreduct.svg" -o "${APPDIR}/memreduct.png"
fi
cp "${APPDIR}/memreduct.png" "${APPDIR}/usr/share/icons/hicolor/256x256/apps/memreduct.png"
ln -sf memreduct.png "${APPDIR}/.DirIcon"

cp "${ROOT_DIR}/bin/org.arch.memreduct.policy" "${APPDIR}/usr/share/polkit-1/actions/org.arch.memreduct.policy"

cat > "${APPDIR}/AppRun" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONHOME="${HERE}/usr"
export PATH="${HERE}/usr/bin:${PATH}"
unset QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH

if [ $# -eq 0 ]; then
    exec "${HERE}/usr/bin/python3" -m memreduct.cli gui
fi

exec "${HERE}/usr/bin/python3" -m memreduct.cli "$@"
EOF
chmod +x "${APPDIR}/AppRun"

APPIMAGETOOL="${WORK_DIR}/appimagetool-x86_64.AppImage"
if [ ! -f "${APPIMAGETOOL}" ]; then
    echo "Downloading appimagetool..."
    curl -fsSL "${APPIMAGETOOL_URL}" -o "${APPIMAGETOOL}"
    chmod +x "${APPIMAGETOOL}"
fi

ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "${APPIMAGETOOL}" "${APPDIR}" "${OUT_DIR}/MemReduct-${VERSION}-x86_64.AppImage"
chmod +x "${OUT_DIR}/MemReduct-${VERSION}-x86_64.AppImage"
echo "Built ${OUT_DIR}/MemReduct-${VERSION}-x86_64.AppImage"
