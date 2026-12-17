#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
swift build -c release --product MiaOrb
dest="../build/Mia.app"
mkdir -p "$dest/Contents/"{MacOS,Resources}
cp .build/release/MiaOrb "$dest/Contents/MacOS/"
cp Info.plist "$dest/Contents/"
cp PrivacyInfo.xcprivacy "$dest/Contents/Resources/"
icons=$(mktemp -d)
trap 'rm -rf "$icons"' EXIT
mkdir "$icons/Mia.iconset"
.build/release/MiaOrb --iconset "$icons/Mia.iconset"
iconutil -c icns "$icons/Mia.iconset" -o "$dest/Contents/Resources/Mia.icns"
plutil -lint Info.plist PrivacyInfo.xcprivacy
codesign --force --sign - "$dest"
codesign --verify --strict "$dest"
echo "Built $dest"
