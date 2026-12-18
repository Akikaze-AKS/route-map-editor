#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -r requirements.txt pyinstaller

# Generate macOS .icns from assets/app_icon.png if not present
if [ -f "assets/app_icon.png" ] && command -v sips >/dev/null && command -v iconutil >/dev/null; then
  ICONSET="build/AppIcon.iconset"
  rm -rf "$ICONSET"
  mkdir -p "$ICONSET"
  for sz in 16 32 128 256 512; do
    sips -z $sz $sz assets/app_icon.png --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
    sz2=$((sz * 2))
    sips -z $sz2 $sz2 assets/app_icon.png --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null
  done
  iconutil -c icns "$ICONSET" -o assets/app_icon.icns
fi

rm -rf build dist/RouteMapEditor dist/RouteMapEditor.app
pyinstaller --noconfirm --clean RouteMapEditor_macos.spec

echo "Build complete: dist/RouteMapEditor.app"
