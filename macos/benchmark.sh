#!/bin/bash
# Offscreen drawing and silent output only. No microphone or gateway needed.
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
swift build -c release --product MiaOrb
release=$(swift build -c release --show-bin-path)
xcrun swiftc -O -I "$release" -I "$release/Modules" -L "$release" \
  Sources/MiaOrb/{Orb,MenuArt}.swift Benchmarks/Render.swift \
  "$release"/Presence.o -o "$work/render"
xcrun swiftc -O Sources/Presence/*.swift Benchmarks/Schedule.swift -o "$work/schedule"
"$work/render"
"$work/schedule"
